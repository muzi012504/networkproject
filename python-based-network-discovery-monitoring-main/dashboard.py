"""
Live Interactive Network Monitoring Dashboard

Features:
- Interactive clickable topology
- Live node status
- Real-time metrics tables
- Alerts panel
- Auto-refresh
- Device details filter

Install:
    pip install streamlit pandas plotly pyvis

Run:
    streamlit run dashboard.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from interactive_topology import generate_interactive_topology

st.set_page_config(page_title="Network Monitoring Dashboard", layout="wide")

METRICS_CSV = "network_metrics.csv"
DISCOVERY_ENRICHED = "discovered_devices_enriched.csv"
DISCOVERY_RAW = "discovered_devices.csv"
ALERTS_CSV = "alerts.csv"
SUMMARY_CSV = "historical_summary.csv"
TOPOLOGY_JSON = "topology.json"
INTERACTIVE_HTML = Path("network_graphs/interactive_topology.html")


def read_csv(path: str) -> pd.DataFrame:
    if os.path.exists(path):
        try:
            return pd.read_csv(path, low_memory=False)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()


def metric_col(df: pd.DataFrame, candidates: list[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def normalize_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    if "Timestamp" in out.columns:
        out["Timestamp"] = pd.to_datetime(out["Timestamp"], errors="coerce")
    for col in [
        "Latency (ms)", "Latency", "Jitter (ms)", "Jitter", "Delay (ms)", "Delay",
        "Throughput (Mbps)", "Throughput", "Bandwidth (Mbps)", "Bandwidth", "Hop Count", "Hops"
    ]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)
    return out


def latest_metrics(metrics: pd.DataFrame) -> pd.DataFrame:
    if metrics.empty or "IP" not in metrics.columns:
        return pd.DataFrame()
    m = metrics.copy()
    if "Timestamp" in m.columns:
        m = m.sort_values("Timestamp")
    return m.groupby("IP", as_index=False).tail(1)


def calculate_status(row: pd.Series, alerts_by_ip: dict) -> str:
    ip = str(row.get("IP", ""))
    if alerts_by_ip.get(ip, 0) > 0:
        return "ALERT"
    latency = row.get("Latency (ms)", row.get("Latency", 0))
    jitter = row.get("Jitter (ms)", row.get("Jitter", 0))
    throughput = row.get("Throughput (Mbps)", row.get("Throughput", 0))
    try:
        latency = float(latency)
        jitter = float(jitter)
        throughput = float(throughput)
    except Exception:
        return "UNKNOWN"
    if latency >= 150 or jitter >= 50:
        return "CRITICAL"
    if latency >= 80 or jitter >= 30 or throughput == 0:
        return "WARNING"
    return "HEALTHY"


st.title("Live Network Monitoring Dashboard")
st.caption("Interactive topology • Clickable nodes • Live node status • Real-time metrics • Alerts")

with st.sidebar:
    st.header("Controls")
    auto_refresh = st.checkbox("Auto-refresh dashboard", value=True)
    refresh_seconds = st.slider("Refresh interval", min_value=10, max_value=300, value=30, step=10)
    regenerate_topology = st.button("Regenerate interactive topology")
    st.markdown("---")
    st.markdown("Run data collection in another terminal:")
    st.code("sudo venv/bin/python3 monitoring_runner.py --loop --interval 60 --topology-mode hybrid --tr-public", language="bash")

if auto_refresh:
    components.html(
        f"""
        <script>
        setTimeout(function() {{
            window.parent.location.reload();
        }}, {refresh_seconds * 1000});
        </script>
        """,
        height=0,
    )

metrics = normalize_metrics(read_csv(METRICS_CSV))
discovery = read_csv(DISCOVERY_ENRICHED)
if discovery.empty:
    discovery = read_csv(DISCOVERY_RAW)
alerts = read_csv(ALERTS_CSV)
summary = read_csv(SUMMARY_CSV)
latest = latest_metrics(metrics)
alerts_by_ip = alerts.groupby("IP").size().astype(int).to_dict() if not alerts.empty and "IP" in alerts.columns else {}

if not latest.empty:
    latest["Status"] = latest.apply(lambda row: calculate_status(row, alerts_by_ip), axis=1)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Discovered Devices", len(discovery) if not discovery.empty else 0)
c2.metric("Metric Samples", len(metrics) if not metrics.empty else 0)
c3.metric("Active Alerts", len(alerts) if not alerts.empty else 0)
c4.metric("Latest Devices Tested", len(latest) if not latest.empty else 0)
if not summary.empty and "health_score" in summary.columns:
    c5.metric("Avg Health Score", round(pd.to_numeric(summary["health_score"], errors="coerce").mean(), 1))
else:
    c5.metric("Avg Health Score", "N/A")

st.markdown("---")

if regenerate_topology or not INTERACTIVE_HTML.exists():
    generate_interactive_topology(INTERACTIVE_HTML)

st.subheader("Interactive Clickable Topology")
if INTERACTIVE_HTML.exists():
    html = INTERACTIVE_HTML.read_text(encoding="utf-8")
    components.html(html, height=820, scrolling=True)
else:
    st.info("Run network_discovery.py first, then interactive_topology.py.")

st.markdown("---")

left, right = st.columns([2, 1])

with left:
    st.subheader("Live Node Status")
    if not latest.empty:
        display_cols = [c for c in [
            "Timestamp", "IP", "Status", "Latency (ms)", "Jitter (ms)", "Delay (ms)",
            "Throughput (Mbps)", "Bandwidth (Mbps)", "Hop Count"
        ] if c in latest.columns]
        st.dataframe(latest[display_cols].sort_values("Status"), use_container_width=True)
    else:
        st.info("Run network_metrics.py first.")

with right:
    st.subheader("Alert Summary")
    if not alerts.empty:
        st.dataframe(alerts.tail(20), use_container_width=True)
    else:
        st.success("No alerts found.")

st.markdown("---")

st.subheader("Real-Time Metric Trends")
if not metrics.empty and "Timestamp" in metrics.columns and "IP" in metrics.columns:
    selected_ips = st.multiselect(
        "Choose devices/IPs",
        options=sorted(metrics["IP"].astype(str).unique().tolist()),
        default=sorted(metrics["IP"].astype(str).unique().tolist())[:5],
    )
    filtered = metrics[metrics["IP"].astype(str).isin(selected_ips)] if selected_ips else metrics

    latency = metric_col(filtered, ["Latency (ms)", "Latency"])
    jitter = metric_col(filtered, ["Jitter (ms)", "Jitter"])
    throughput = metric_col(filtered, ["Throughput (Mbps)", "Throughput"])

    if latency:
        fig = px.line(filtered, x="Timestamp", y=latency, color="IP", markers=True, title="Latency Over Time")
        st.plotly_chart(fig, use_container_width=True)
    if jitter:
        fig = px.line(filtered, x="Timestamp", y=jitter, color="IP", markers=True, title="Jitter Over Time")
        st.plotly_chart(fig, use_container_width=True)
    if throughput:
        fig = px.line(filtered, x="Timestamp", y=throughput, color="IP", markers=True, title="Throughput Over Time")
        st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No metrics history available yet.")

st.markdown("---")

with st.expander("Devices / Fingerprinting Table", expanded=False):
    if not discovery.empty:
        st.dataframe(discovery, use_container_width=True)
    else:
        st.info("Run device_fingerprinting.py after discovery.")

with st.expander("Historical Summary", expanded=False):
    if not summary.empty:
        st.dataframe(summary, use_container_width=True)
    else:
        st.info("Run historical_monitor.py first.")

with st.expander("Machine-Readable Topology JSON", expanded=False):
    if os.path.exists(TOPOLOGY_JSON):
        with open(TOPOLOGY_JSON, "r", encoding="utf-8") as f:
            st.json(json.load(f))
    else:
        st.info("topology.json not found.")
