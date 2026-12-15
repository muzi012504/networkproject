"""Read the last successful collection round and render it in Streamlit."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.components.v1 import html

from outputs import topology_html

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent / "data")
DATA = parser.parse_args().data_dir.resolve()
STATES = {"online": "已发现", "not_seen": "本轮未发现", "not_detected": "连续未发现"}
ICMP = {"reply": "有应答", "no_reply": "无应答", "timeout": "超时", "error": "探测错误"}

st.set_page_config(page_title="局域网设备监控", layout="wide")
st.title("局域网设备监控")


def load_json(name):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


@st.fragment(run_every="10s")
def show_live():
    status = load_json("status.json")
    snapshot = load_json("snapshot.json")
    if status and status["error"]:
        st.warning("最近一轮采集或导出失败。")
        st.code(status["error"], language=None)
    if not snapshot:
        st.info("等待首轮采集完成。请在 Ubuntu 的另一个终端启动采集器。")
        return
    run = snapshot["run"]
    age = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(run["timestamp"])).total_seconds()))
    st.caption(f"{run['interface']} · {run['subnet']} · 第 {run['id']} 轮 · 快照生成于 {age} 秒前")
    devices = pd.DataFrame(snapshot["devices"])
    cols = st.columns(3)
    cols[0].metric("本轮发现", int((devices["status"] == "online").sum()))
    cols[1].metric("历史发现", len(devices))
    cols[2].metric("本轮告警", len(snapshot["alerts"]))

    table, graph, trends, alerts = st.tabs(["设备", "逻辑拓扑", "测量与历史", "告警"])
    with table:
        display = devices[["ip", "mac", "vendor", "name", "role", "status", "last_seen"]].copy()
        display["status"] = display["status"].map(STATES)
        st.dataframe(display.rename(columns={
            "ip": "IP", "mac": "MAC", "vendor": "厂商", "name": "设备名称", "role": "角色",
            "status": "发现状态", "last_seen": "最近发现（UTC）",
        }), hide_index=True)
    with graph:
        html(topology_html(snapshot["topology"]), height=560, scrolling=True)
        if snapshot.get("paths"):
            st.markdown("**路由跳点**")
            for target, hops in snapshot["paths"].items():
                st.text(f"{target}  " + " → ".join(hop or "*" for hop in hops))
        if snapshot.get("export_warning"):
            st.warning(snapshot["export_warning"])
    with trends:
        metrics = pd.DataFrame(snapshot["samples"])
        latest = metrics[metrics["run_id"] == run["id"]].copy()
        latest["icmp"] = latest["icmp"].map(ICMP)
        mapping = {
            "ip": "IP", "rtt_ms": "平均 RTT（ms）", "jitter_ms": "RTT 标准差（ms）",
            "loss_pct": "丢包率（%）", "throughput_mbps": "实测吞吐量（Mbps）", "icmp": "ICMP",
        }
        st.dataframe(latest[list(mapping)].rename(columns=mapping), hide_index=True)
        target = st.selectbox("选择设备查看近 60 轮 RTT", sorted(metrics["ip"].unique()))
        series = metrics[metrics["ip"] == target][["timestamp", "rtt_ms"]].copy()
        series["timestamp"] = pd.to_datetime(series["timestamp"], utc=True)
        series["rtt_ms"] = pd.to_numeric(series["rtt_ms"])
        if series["rtt_ms"].notna().any():
            st.line_chart(series, x="timestamp", y="rtt_ms", x_label="时间（UTC）", y_label="平均 RTT（ms）")
        else:
            st.info("该设备暂时没有可用的 RTT 数据。")
        with st.expander("历史汇总"):
            st.dataframe(pd.DataFrame(snapshot["summary"]), hide_index=True)
    with alerts:
        if snapshot["alerts"]:
            st.dataframe(pd.DataFrame(snapshot["alerts"]).rename(columns={
                "ip": "IP", "code": "类型", "message": "告警",
            }), hide_index=True)
        else:
            st.success("本轮没有告警。")


show_live()
