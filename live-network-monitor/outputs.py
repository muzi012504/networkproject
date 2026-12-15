"""Publish one consistent dashboard snapshot and portable report files."""

from datetime import datetime, timezone
import csv
from html import escape
import io
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import xml.etree.ElementTree as ET


def atomic_write(path, content):
    if isinstance(content, str):
        content = content.encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(content)
            file.close()
            temporary.chmod(0o644)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def write_status(directory, error=None):
    status = {"updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": error}
    atomic_write(directory / "status.json", json.dumps(status, ensure_ascii=False))


def save_csv(path, columns, rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    atomic_write(path, buffer.getvalue())


def snapshot_for(db, run_id):
    db.row_factory = sqlite3.Row
    run = dict(db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
    devices = [dict(row) for row in db.execute("SELECT * FROM devices ORDER BY role, ip")]
    samples = [dict(row) for row in db.execute(
        """SELECT s.*, r.timestamp FROM samples s JOIN runs r ON r.id=s.run_id
           WHERE s.run_id>? AND s.run_id<=? ORDER BY s.run_id, s.ip""", (run_id - 60, run_id)
    )]
    alerts = [dict(row) for row in db.execute(
        "SELECT ip, code, message FROM alerts WHERE run_id=? ORDER BY ip, code", (run_id,)
    )]
    summary = [dict(row) for row in db.execute(
        """SELECT ip, count(*) AS samples, count(rtt_ms) AS icmp_replies,
                  round(avg(rtt_ms), 2) AS avg_rtt_ms, round(avg(jitter_ms), 2) AS avg_jitter_ms,
                  round(avg(loss_pct), 2) AS avg_loss_pct,
                  round(avg(throughput_mbps), 2) AS avg_throughput_mbps,
                  round(avg(CASE WHEN loss_pct=100 THEN 0
                      WHEN rtt_ms IS NOT NULL AND loss_pct IS NOT NULL
                      THEN 100 - 0.7*loss_pct - 0.3*min(100, rtt_ms/1.5)
                      END), 1) AS health_score
           FROM samples WHERE run_id <= ? GROUP BY ip ORDER BY ip""", (run_id,)
    )]
    return {"run": run, "devices": devices, "samples": samples, "alerts": alerts, "summary": summary}


def make_topology(snapshot):
    run = snapshot["run"]
    nodes = [{
        "id": device["ip"], "label": device["name"], "status": device["status"],
        "role": device["role"], "mac": device["mac"],
    } for device in snapshot["devices"] if device["status"] == "online"]
    center = run["gateway"] or run["local_ip"]
    if not any(n["id"] == center for n in nodes):
        nodes.insert(0, {"id": center, "label": "配置的网关", "status": "unconfirmed", "role": "网关", "mac": None})
    edges = [
        {"source": center, "target": n["id"], "kind": "logical"}
        for n in nodes if n["id"] != center
    ]
    return {"kind": "logical", "center": center, "nodes": nodes, "edges": edges}


def dot_text(topology):
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    lines = ['graph topology {', '  graph [overlap=false];', '  node [shape=box];']
    for node in topology["nodes"]:
        label = node["label"] if node["label"] == node["id"] else f"{node['label']}\n{node['id']}"
        lines.append(f"  {quote(node['id'])} [label={quote(label)}];")
    for edge in topology["edges"]:
        lines.append(f"  {quote(edge['source'])} -- {quote(edge['target'])};")
    return "\n".join([*lines, "}"]) + "\n"


def graphml(topology):
    root = ET.Element("graphml", xmlns="http://graphml.graphdrawing.org/xmlns")
    for key in ("label", "role", "status", "mac"):
        ET.SubElement(root, "key", {
            "id": key, "for": "node", "attr.name": key, "attr.type": "string"
        })
    graph = ET.SubElement(root, "graph", id="topology", edgedefault="undirected")
    for node in topology["nodes"]:
        element = ET.SubElement(graph, "node", id=node["id"])
        for key in ("label", "role", "status", "mac"):
            if node[key] is not None:
                ET.SubElement(element, "data", key=key).text = node[key]
    for edge in topology["edges"]:
        ET.SubElement(graph, "edge", source=edge["source"], target=edge["target"])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def topology_html(topology):
    center = topology["center"]
    outer = [node for node in topology["nodes"] if node["id"] != center]
    per_ring = 16
    ring_count = max(1, math.ceil(len(outer) / per_ring))
    radius = max(170, ring_count * 105)
    middle = radius + 75
    positions = {center: (middle, middle)}
    for index, node in enumerate(outer):
        ring, slot = divmod(index, per_ring)
        count = min(per_ring, len(outer) - ring * per_ring)
        angle = 2 * math.pi * slot / count - math.pi / 2
        distance = radius - ring * 105
        positions[node["id"]] = (middle + math.cos(angle) * distance, middle + math.sin(angle) * distance)
    lines, circles, details = [], [], []
    for edge in topology["edges"]:
        x1, y1 = positions[edge["source"]]
        x2, y2 = positions[edge["target"]]
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
    for index, node in enumerate(topology["nodes"]):
        ip, name = escape(node["id"]), escape(node["label"])
        mac, role = escape(node["mac"] or "未知"), escape(node["role"])
        status = {"online": "已发现", "unconfirmed": "未确认"}.get(node["status"], node["status"])
        x, y = positions[node["id"]]
        color = "#1d4ed8" if node["id"] == center else "#0f766e"
        circles.append(
            f'<a href="#node-{index}"><title>{name} {ip}</title>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{color}"/>'
            f'<text x="{x:.1f}" y="{y+22:.1f}">{ip}</text></a>'
        )
        details.append(f'<li id="node-{index}">{name} · {ip} · {mac} · {role} · {escape(status)}</li>')
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><title>局域网逻辑拓扑</title>
<style>body{{font:15px system-ui;color:#172033;margin:24px}} svg{{display:block;width:100%;max-width:1050px}}
line{{stroke:#cbd5e1;stroke-width:1.5}} text{{text-anchor:middle;fill:#172033;font-size:12px}}
li{{padding:5px}} li:target{{background:#dbeafe}}</style>
<h1>局域网逻辑拓扑</h1><p>点击节点查看设备信息。连线表示逻辑分组。</p>
<svg viewBox="0 0 {middle*2} {middle*2}" aria-label="局域网逻辑拓扑">{''.join(lines)}{''.join(circles)}</svg>
<ul>{''.join(details)}</ul></html>"""


def export_round(db, directory, run_id):
    snapshot = snapshot_for(db, run_id)
    topology = make_topology(snapshot)
    snapshot["topology"] = topology
    current = [sample for sample in snapshot["samples"] if sample["run_id"] == run_id]
    snapshot["paths"] = {sample["ip"]: json.loads(sample["hops"]) for sample in current if sample["hops"]}
    save_csv(directory / "discovered_devices.csv",
             ["ip", "mac", "vendor", "name", "role", "first_seen", "last_seen", "misses", "status"],
             snapshot["devices"])
    save_csv(directory / "network_metrics.csv",
             ["run_id", "ip", "rtt_ms", "jitter_ms", "loss_pct", "throughput_mbps", "icmp", "hops", "timestamp"],
             current)
    save_csv(directory / "alerts.csv", ["ip", "code", "message"], snapshot["alerts"])
    save_csv(directory / "historical_summary.csv",
             ["ip", "samples", "icmp_replies", "avg_rtt_ms", "avg_jitter_ms", "avg_loss_pct",
              "avg_throughput_mbps", "health_score"],
             snapshot["summary"])
    atomic_write(directory / "topology.json", json.dumps(topology, ensure_ascii=False, indent=2) + "\n")
    atomic_write(directory / "topology.graphml", graphml(topology))
    dot = dot_text(topology)
    atomic_write(directory / "topology.dot", dot)
    atomic_write(directory / "interactive_topology.html", topology_html(topology))
    if shutil.which("dot"):
        try:
            png = subprocess.run(
                ["dot", "-Kneato", "-Tpng"], input=dot.encode("utf-8"), capture_output=True,
                check=True, timeout=15,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            snapshot["export_warning"] = f"静态 PNG 生成失败：{exc}"
        else:
            atomic_write(directory / "topology.png", png)
    atomic_write(directory / "snapshot.json", json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")
