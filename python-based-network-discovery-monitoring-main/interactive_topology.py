"""
Interactive Topology Generator

Creates clickable interactive topology HTML from topology.json, discovered_devices_enriched.csv,
network_metrics.csv and alerts.csv.

Install:
    pip install pyvis pandas networkx

Run:
    python3 interactive_topology.py

Output:
    network_graphs/interactive_topology.html
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

TOPOLOGY_JSON = "topology.json"
DISCOVERY_ENRICHED = "discovered_devices_enriched.csv"
DISCOVERY_RAW = "discovered_devices.csv"
METRICS_CSV = "network_metrics.csv"
ALERTS_CSV = "alerts.csv"
OUTPUT_DIR = Path("network_graphs")
OUTPUT_HTML = OUTPUT_DIR / "interactive_topology.html"


def safe_read_csv(path: str) -> pd.DataFrame:
    if os.path.exists(path):
        try:
            return pd.read_csv(path, low_memory=False)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()


def metric_column(df: pd.DataFrame, candidates: list[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def latest_metrics_by_ip(metrics: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    if metrics.empty or "IP" not in metrics.columns:
        return {}

    metrics = metrics.copy()
    if "Timestamp" in metrics.columns:
        metrics["Timestamp"] = pd.to_datetime(metrics["Timestamp"], errors="coerce")
        metrics = metrics.sort_values("Timestamp")

    latest = metrics.groupby("IP", as_index=False).tail(1)
    return {str(row.get("IP")): row.to_dict() for _, row in latest.iterrows()}


def alert_count_by_ip(alerts: pd.DataFrame) -> Dict[str, int]:
    if alerts.empty or "IP" not in alerts.columns:
        return {}
    return alerts.groupby("IP").size().astype(int).to_dict()


def discovery_by_ip(discovery: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    if discovery.empty or "IP" not in discovery.columns:
        return {}
    return {str(row.get("IP")): row.to_dict() for _, row in discovery.iterrows()}


def node_status(metric: Dict[str, Any], alert_count: int) -> str:
    if alert_count > 0:
        return "alert"
    if not metric:
        return "unknown"

    latency_col = None
    jitter_col = None
    throughput_col = None
    for c in ["Latency (ms)", "Latency"]:
        if c in metric:
            latency_col = c
            break
    for c in ["Jitter (ms)", "Jitter"]:
        if c in metric:
            jitter_col = c
            break
    for c in ["Throughput (Mbps)", "Throughput"]:
        if c in metric:
            throughput_col = c
            break

    try:
        latency = float(metric.get(latency_col, 0)) if latency_col else 0
        jitter = float(metric.get(jitter_col, 0)) if jitter_col else 0
        throughput = float(metric.get(throughput_col, 0)) if throughput_col else 0
    except Exception:
        return "unknown"

    if latency >= 150 or jitter >= 50:
        return "critical"
    if latency >= 80 or jitter >= 30 or throughput == 0:
        return "warning"
    return "healthy"


def color_for_status(status: str, role: str) -> str:
    if role == "gateway":
        return "#8e44ad"
    if status == "healthy":
        return "#2ecc71"
    if status == "warning":
        return "#f39c12"
    if status == "critical":
        return "#e74c3c"
    if status == "alert":
        return "#c0392b"
    return "#95a5a6"


def shape_for_role(role: str) -> str:
    if role == "gateway":
        return "diamond"
    if role == "router":
        return "triangle"
    if role == "target":
        return "box"
    return "dot"


def make_tooltip(node: Dict[str, Any], discovery: Dict[str, Any], metric: Dict[str, Any], alerts: int, status: str) -> str:
    ip = node.get("ip", "N/A")
    hostname = node.get("hostname") or discovery.get("Device") or discovery.get("Hostname") or "Unknown"
    mac = node.get("mac") or discovery.get("MAC") or "Unknown"
    device_type = discovery.get("Type") or discovery.get("Device Type") or node.get("role") or "Unknown"
    vendor = discovery.get("Vendor", "Unknown")

    def val(*names: str, default="N/A"):
        for name in names:
            if name in metric and pd.notna(metric[name]):
                return metric[name]
        return default

    latency = val("Latency (ms)", "Latency")
    jitter = val("Jitter (ms)", "Jitter")
    delay = val("Delay (ms)", "Delay")
    throughput = val("Throughput (Mbps)", "Throughput")
    bandwidth = val("Bandwidth (Mbps)", "Bandwidth")
    hops = val("Hop Count", "Hops")

    return f"""
    <b>{hostname}</b><br>
    <b>Status:</b> {status}<br>
    <b>IP:</b> {ip}<br>
    <b>MAC:</b> {mac}<br>
    <b>Type:</b> {device_type}<br>
    <b>Vendor:</b> {vendor}<br>
    <hr>
    <b>Latency:</b> {latency} ms<br>
    <b>Jitter:</b> {jitter} ms<br>
    <b>Delay:</b> {delay} ms<br>
    <b>Throughput:</b> {throughput} Mbps<br>
    <b>Bandwidth:</b> {bandwidth} Mbps<br>
    <b>Hop Count:</b> {hops}<br>
    <b>Alerts:</b> {alerts}
    """


def generate_interactive_topology(output_html: Path = OUTPUT_HTML, notebook: bool = False) -> Optional[Path]:
    try:
        from pyvis.network import Network
    except ImportError:
        print("❌ Missing pyvis. Install it with: pip install pyvis")
        return None

    if not os.path.exists(TOPOLOGY_JSON):
        print("❌ topology.json not found. Run network_discovery.py first.")
        return None

    with open(TOPOLOGY_JSON, "r", encoding="utf-8") as f:
        topology = json.load(f)

    discovery = safe_read_csv(DISCOVERY_ENRICHED)
    if discovery.empty:
        discovery = safe_read_csv(DISCOVERY_RAW)
    metrics = safe_read_csv(METRICS_CSV)
    alerts = safe_read_csv(ALERTS_CSV)

    latest_metrics = latest_metrics_by_ip(metrics)
    alerts_by_ip = alert_count_by_ip(alerts)
    discovery_map = discovery_by_ip(discovery)

    net = Network(height="760px", width="100%", bgcolor="#111827", font_color="white", notebook=notebook, directed=False)
    net.barnes_hut(gravity=-18000, central_gravity=0.25, spring_length=160, spring_strength=0.04, damping=0.09)

    for node in topology.get("nodes", []):
        node_id = str(node.get("id", ""))
        if not node_id:
            continue
        ip = str(node.get("ip", "")) if node.get("ip") is not None else ""
        role = str(node.get("role", "host"))
        label = node.get("hostname") if node.get("hostname") not in [None, "Unknown"] else ip or node_id
        metric = latest_metrics.get(ip, {})
        alert_count = int(alerts_by_ip.get(ip, 0))
        status = node_status(metric, alert_count)
        disc = discovery_map.get(ip, {})
        title = make_tooltip(node, disc, metric, alert_count, status)
        value = 25 if role == "gateway" else 15 if role == "router" else 10
        net.add_node(
            node_id,
            label=str(label),
            title=title,
            color=color_for_status(status, role),
            shape=shape_for_role(role),
            value=value,
            group=role,
        )

    for link in topology.get("links", []):
        source = link.get("source")
        target = link.get("target")
        if not source or not target:
            continue
        link_type = link.get("type", "link")
        confidence = link.get("confidence", "N/A")
        color = "#60a5fa" if link_type == "l3-hop" else "#9ca3af"
        net.add_edge(
            str(source),
            str(target),
            title=f"Type: {link_type}<br>Confidence: {confidence}",
            color=color,
            width=2 if link_type == "l3-hop" else 1,
        )

    net.set_options(
        """
        var options = {
          "nodes": {
            "borderWidth": 2,
            "font": {"size": 14, "face": "arial"}
          },
          "edges": {
            "smooth": {"type": "dynamic"},
            "font": {"size": 10}
          },
          "interaction": {
            "hover": true,
            "navigationButtons": true,
            "keyboard": true,
            "tooltipDelay": 100
          },
          "physics": {
            "enabled": true,
            "stabilization": {"iterations": 200}
          }
        }
        """
    )

    output_html.parent.mkdir(parents=True, exist_ok=True)
    net.write_html(str(output_html), notebook=notebook, open_browser=False)
    print(f"✅ Interactive topology saved: {output_html}")
    return output_html


def main():
    parser = argparse.ArgumentParser(description="Generate clickable interactive network topology")
    parser.add_argument("--output", default=str(OUTPUT_HTML), help="Output HTML file path")
    args = parser.parse_args()
    generate_interactive_topology(Path(args.output))


if __name__ == "__main__":
    main()
