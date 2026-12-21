"""Collect IPv4 inventory and metrics on one directly attached lab subnet."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import time
import xml.etree.ElementTree as ET

from outputs import export_round, write_status

DEFAULT_DATA = Path(__file__).resolve().parent / "data"
MISSES_FOR_OFFLINE = 3
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, interface TEXT NOT NULL,
    subnet TEXT NOT NULL, gateway TEXT, local_ip TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS devices (
    ip TEXT PRIMARY KEY, mac TEXT, vendor TEXT, name TEXT NOT NULL, role TEXT NOT NULL,
    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, misses INTEGER NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS samples (
    run_id INTEGER NOT NULL REFERENCES runs(id), ip TEXT NOT NULL,
    rtt_ms REAL, jitter_ms REAL, loss_pct REAL, throughput_mbps REAL,
    icmp TEXT NOT NULL, hops TEXT, PRIMARY KEY (run_id, ip)
);
CREATE TABLE IF NOT EXISTS alerts (
    run_id INTEGER NOT NULL REFERENCES runs(id), ip TEXT NOT NULL,
    code TEXT NOT NULL, message TEXT NOT NULL, PRIMARY KEY (run_id, ip, code)
);
"""


def run_program(*args, timeout, check=True):
    return subprocess.run(
        args, check=check, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env={**os.environ, "LC_ALL": "C"},
    )


def local_network(interface, requested):
    interfaces = json.loads(run_program(
        "ip", "-j", "-4", "addr", "show", "dev", interface, timeout=5
    ).stdout)
    if not interfaces or "UP" not in interfaces[0].get("flags", []):
        raise ValueError(f"{interface} is down or has no IPv4 address.")
    link = interfaces[0]
    addresses = [
        ipaddress.IPv4Interface(f"{a['local']}/{a['prefixlen']}")
        for a in link.get("addr_info", []) if a.get("scope") == "global"
    ]
    net = ipaddress.IPv4Network(requested)
    if net.prefixlen < 24 or net.is_multicast or net.is_loopback or net.is_link_local:
        raise ValueError("Use a directly connected IPv4 test subnet of /24 or smaller.")
    local = next((a for a in addresses if a.ip in net and net.subnet_of(a.network)), None)
    if local is None:
        raise ValueError(f"{net} must be inside the subnet configured on {interface} and contain its IPv4 address.")
    routes = json.loads(run_program(
        "ip", "-j", "-4", "route", "show", "default", "dev", interface, timeout=5
    ).stdout)
    routes.sort(key=lambda route: route.get("metric", 0))
    gateway = next((r["gateway"] for r in routes if r.get("gateway")), None)
    if gateway and ipaddress.IPv4Address(gateway) not in net:
        gateway = None
    return net, str(local.ip), link.get("address"), gateway


def parse_discovery(xml, network):
    result = {}
    for host in ET.fromstring(xml).findall("host"):
        status = host.find("status")
        if status is None or status.get("state") != "up":
            continue
        addresses = {item.get("addrtype"): item for item in host.findall("address")}
        if "ipv4" not in addresses:
            continue
        address = ipaddress.IPv4Address(addresses["ipv4"].attrib["addr"])
        if address not in network:
            continue
        hardware = addresses.get("mac")
        result[str(address)] = {
            "mac": hardware.get("addr") if hardware is not None else None,
            "vendor": hardware.get("vendor") if hardware is not None else None,
        }
    return result


def discover(interface, network, local_ip, local_mac):
    """
    自动适配 Root 和普通用户权限。

    Root:
        使用 ARP 发现设备。

    普通用户:
        使用非特权 TCP Connect 主机发现，
        并通过系统邻居表补充 MAC 地址。
    """

    if os.geteuid() == 0:
        logging.info("Discovery mode: privileged ARP")

        command = [
            "nmap", "-sn", "-PR", "-n",
            "-e", interface,
            "-oX", "-", str(network),
        ]

    else:
        logging.info("Discovery mode: unprivileged TCP Connect")

        command = [
            "nmap",
            "--unprivileged",
            "-sn",
            "-n",
            "-oX", "-",
            str(network),
        ]

    result = run_program(
        *command,
        timeout=120,
    )

    devices = parse_discovery(result.stdout, network)

    # 补充本机信息
    local = devices.setdefault(
        local_ip,
        {"mac": local_mac, "vendor": None},
    )
    local["mac"] = local["mac"] or local_mac

    # 从系统邻居表补充已发现设备的 MAC 地址
    try:
        neighbor_result = run_program(
            "ip", "-j", "neigh", "show",
            "dev", interface,
            timeout=5,
        )

        neighbors = json.loads(neighbor_result.stdout)

        for neighbor in neighbors:
            address = neighbor.get("dst")
            mac = neighbor.get("lladdr")

            if address in devices and mac:
                if not devices[address].get("mac"):
                    devices[address]["mac"] = mac

    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
    ) as exc:
        logging.warning(
            "Unable to read neighbor table: %s", exc
        )

    logging.info(
        "Discovered %d devices", len(devices)
    )

    return devices

def measure_ping(ip, interface=None):
    command = ["ping", "-n", "-c", "3", "-W", "1"]
    if interface:
        command.extend(["-I", interface])
    try:
        result = run_program(*command, ip, timeout=7, check=False)
    except subprocess.TimeoutExpired:
        return None, None, None, "timeout"
    if result.returncode not in (0, 1):
        logging.warning("ping %s: %s", ip, result.stderr.strip())
        return None, None, None, "error"
    loss = re.search(r"(\d+(?:\.\d+)?)% packet loss", result.stdout)
    rtt = re.search(r"= [\d.]+/([\d.]+)/[\d.]+/([\d.]+) ms", result.stdout)
    received = re.search(r"(\d+) (?:packets? )?received", result.stdout)
    return (
        float(rtt[1]) if rtt else None,
        float(rtt[2]) if rtt and received and int(received[1]) >= 2 else None,
        float(loss[1]) if loss else None, "reply" if rtt else "no_reply",
    )


def measure_throughput(ip, local_ip):
    try:
        raw = run_program(
            "iperf3", "-J", "-B", local_ip, "-c", ip, "-t", "3", "-b", "10M", timeout=12
        ).stdout
        return round(json.loads(raw)["end"]["sum_received"]["bits_per_second"] / 1e6, 3)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError) as exc:
        logging.warning("iperf3 %s: %s", ip, exc)
        return None


def trace_path(ip, interface):
    try:
        output = run_program(
            "traceroute", "-n", "-i", interface, "-q", "1", "-w", "1",
            "-m", "8", ip, timeout=12,
        ).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        logging.warning("traceroute %s: %s", ip, exc)
        return None
    hops = []
    for line in output.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 2 and fields[0].isdigit():
            hops.append(None if fields[1] == "*" else fields[1])
    if hops and hops[-1] != ip:
        logging.info("traceroute %s did not reach its destination", ip)
    return hops or None


def record_round(db, args, local_ip, gateway, devices, measurements):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db:
        run_id = db.execute(
            "INSERT INTO runs(timestamp, interface, subnet, local_ip, gateway) VALUES (?, ?, ?, ?, ?)",
            (now, args.interface, args.subnet, local_ip, gateway),
        ).lastrowid
        db.execute("UPDATE devices SET misses = misses + 1")
        for ip, device in devices.items():
            role = "采集机" if ip == local_ip else "网关" if ip == gateway else "未知"
            label = args.labels.get(ip, {})
            if isinstance(label, str):
                label = {"name": label}
            name = label.get("name", role if role != "未知" else ip)
            if role == "未知":
                role = label.get("type", role)
            db.execute(
                """INSERT INTO devices VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'online')
                   ON CONFLICT(ip) DO UPDATE SET mac=coalesce(excluded.mac, devices.mac),
                   vendor=CASE WHEN excluded.mac IS NOT NULL AND
                   excluded.mac IS NOT devices.mac THEN excluded.vendor
                   ELSE coalesce(excluded.vendor, devices.vendor) END,
                   name=excluded.name,
                   role=excluded.role, last_seen=excluded.last_seen, misses=0, status='online'""",
                (ip, device["mac"], device["vendor"], name, role, now, now),
            )
            rtt, jitter, loss, throughput, icmp, hops = measurements[ip]
            db.execute("INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
                run_id, ip, rtt, jitter, loss, throughput, icmp,
                json.dumps(hops) if hops is not None else None,
            ))
            conditions = [
                (rtt is not None and rtt >= args.latency_ms, "high_rtt", "往返时延超过阈值"),
                (jitter is not None and jitter >= args.jitter_ms, "high_jitter", "往返时延波动超过阈值"),
                (loss is not None and loss >= args.loss_pct, "high_loss", "ICMP 丢包率超过阈值"),
                (icmp in {"no_reply", "timeout"}, "icmp_unanswered", "ARP 已发现，ICMP 未取得应答"),
            ]
            db.executemany("INSERT INTO alerts VALUES (?, ?, ?, ?)", [
                (run_id, ip, code, message) for condition, code, message in conditions if condition
            ])
        db.execute(
            """UPDATE devices SET status=CASE WHEN misses>=? THEN 'not_detected'
               ELSE 'not_seen' END WHERE misses>0""", (MISSES_FOR_OFFLINE,),
        )
        db.execute(
            """INSERT INTO alerts SELECT ?, ip, 'not_detected', '连续三轮未发现设备'
               FROM devices WHERE misses >= ?""", (run_id, MISSES_FOR_OFFLINE),
        )
    return run_id


def collect(db, args):
    network, local_ip, mac, gateway = local_network(args.interface, args.subnet)
    for target in (args.iperf_target, args.trace_target):
        if target and (ipaddress.IPv4Address(target) not in network or target == local_ip):
            raise ValueError(f"Optional measurement target must be another host in {network}.")
    previous = db.execute("SELECT interface, subnet FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    if previous and tuple(previous) != (args.interface, args.subnet):
        raise ValueError("This data directory belongs to another interface/subnet. Choose a new --data-dir.")
    devices = discover(args.interface, network, local_ip, mac)

    def probe(ip):
        rtt, jitter, loss, icmp = measure_ping(ip, None if ip == local_ip else args.interface)
        throughput = measure_throughput(ip, local_ip) if ip == args.iperf_target else None
        hops = trace_path(ip, args.interface) if ip == args.trace_target else None
        return rtt, jitter, loss, throughput, icmp, hops

    with ThreadPoolExecutor(max_workers=8) as pool:
        measurements = dict(zip(devices, pool.map(probe, devices)))
    run_id = record_round(db, args, local_ip, gateway, devices, measurements)
    export_round(db, args.data_dir, run_id)
    logging.info("Run %d: %d devices observed on %s.", run_id, len(devices), network)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", required=True)
    parser.add_argument("--subnet", required=True, help="Directly connected IPv4 CIDR, /24 or longer")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--interval", type=int, default=60, help="Seconds between rounds")
    parser.add_argument("--once", action="store_true", help="Collect one round and exit")
    parser.add_argument("--labels", type=Path, help="JSON object mapping IPs to display names")
    parser.add_argument("--latency-ms", type=float, default=80)
    parser.add_argument("--jitter-ms", type=float, default=30)
    parser.add_argument("--loss-pct", type=float, default=30)
    parser.add_argument("--iperf-target", type=ipaddress.IPv4Address)
    parser.add_argument("--trace-target", type=ipaddress.IPv4Address)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    import fcntl
    if os.name != "posix":
        parser.error("This collector requires Linux.")

    if os.geteuid() != 0:
        logging.warning(
            "Running without root privileges. "
            "Using unprivileged network discovery."
        )
    if args.interval < 15 or not (0 < args.loss_pct <= 100 and args.latency_ms > 0 and args.jitter_ms > 0):
        parser.error("Use interval >= 15 seconds and positive thresholds (loss <= 100).")
    try:
        args.subnet = str(ipaddress.IPv4Network(args.subnet))
        args.labels = json.loads(args.labels.read_text(encoding="utf-8")) if args.labels else {}
        if not isinstance(args.labels, dict):
            raise ValueError("Labels must be a JSON object keyed by IPv4 address.")
        for address, label in args.labels.items():
            ipaddress.IPv4Address(address)
            if isinstance(label, str):
                continue
            if not isinstance(label, dict) or not all(
                key in {"name", "type"} and isinstance(value, str) for key, value in label.items()
            ):
                raise ValueError("Use a name string, or an object with string fields name and type.")
        args.iperf_target = str(args.iperf_target) if args.iperf_target else None
        args.trace_target = str(args.trace_target) if args.trace_target else None
        required = ["ip", "ping", "nmap"]
        if args.iperf_target:
            required.append("iperf3")
        if args.trace_target:
            required.append("traceroute")
        for tool in required:
            if not shutil.which(tool):
                raise ValueError(f"Missing executable: {tool}")
        args.data_dir = args.data_dir.resolve()
        args.data_dir.mkdir(parents=True, exist_ok=True)
        with (args.data_dir / ".collector.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                parser.error("A collector is already running in this data directory.")
            with closing(sqlite3.connect(args.data_dir / "monitor.sqlite3")) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.executescript(SCHEMA)
                while True:
                    try:
                        collect(db, args)
                    except (OSError, ValueError, subprocess.SubprocessError, ET.ParseError, sqlite3.Error) as exc:
                        detail = (exc.stderr or "").strip() if isinstance(exc, subprocess.CalledProcessError) else ""
                        message = f"{exc} {detail}".strip()
                        logging.error("%s", message)
                        write_status(args.data_dir, error=message)
                        if args.once or isinstance(exc, ValueError):
                            return 1
                    else:
                        write_status(args.data_dir)
                        if args.once:
                            return 0
                    time.sleep(args.interval)
    except (OSError, ValueError, sqlite3.Error) as exc:
        logging.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
