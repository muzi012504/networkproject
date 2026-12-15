"""
Network Alert Engine

Reads:
- network_metrics.csv
- discovered_devices.csv or discovered_devices_enriched.csv
- historical_summary.csv if available

Creates:
- alerts.csv

Run:
    python3 alert_engine.py
"""

import argparse
import os
from datetime import datetime
from typing import Dict, List

import pandas as pd

METRICS_FILE = "network_metrics.csv"
DISCOVERY_FILE = "discovered_devices.csv"
ENRICHED_DISCOVERY_FILE = "discovered_devices_enriched.csv"
SUMMARY_FILE = "historical_summary.csv"
ALERTS_FILE = "alerts.csv"

COLUMN_ALIASES: Dict[str, str] = {
    "Latency (ms)": "Latency",
    "Jitter (ms)": "Jitter",
    "Delay (ms)": "Delay",
    "Throughput (Mbps)": "Throughput",
    "Bandwidth (Mbps)": "Bandwidth",
    "Hop Count": "Hops",
}


def read_csv_safe(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame()
    try:
        return pd.read_csv(path, low_memory=False)
    except Exception:
        return pd.DataFrame()


def load_metrics(path: str) -> pd.DataFrame:
    df = read_csv_safe(path).rename(columns=COLUMN_ALIASES)
    if df.empty:
        return df
    for col in ["Latency", "Jitter", "Delay", "Throughput", "Bandwidth", "Hops"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        else:
            df[col] = 0
    df["Timestamp"] = pd.to_datetime(df.get("Timestamp"), errors="coerce")
    df["IP"] = df["IP"].astype(str)
    return df


def add_alert(alerts: List[Dict[str, str]], ip: str, alert_type: str, severity: str, message: str):
    alerts.append(
        {
            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "IP": ip,
            "AlertType": alert_type,
            "Severity": severity,
            "Message": message,
        }
    )


def latest_per_ip(df: pd.DataFrame) -> pd.DataFrame:
    if "Timestamp" in df.columns:
        df = df.sort_values("Timestamp")
    return df.groupby("IP", as_index=False).tail(1)


def generate_metric_alerts(df: pd.DataFrame, args) -> List[Dict[str, str]]:
    alerts: List[Dict[str, str]] = []
    if df.empty:
        return alerts

    latest = latest_per_ip(df)
    for _, row in latest.iterrows():
        ip = str(row["IP"])
        latency = float(row.get("Latency", 0))
        jitter = float(row.get("Jitter", 0))
        throughput = float(row.get("Throughput", 0))
        hops = float(row.get("Hops", 0))

        if latency > args.latency_warning:
            add_alert(alerts, ip, "High Latency", "Warning", f"Latency is {latency:.2f} ms, above {args.latency_warning} ms")
        if latency > args.latency_critical:
            add_alert(alerts, ip, "Critical Latency", "Critical", f"Latency is {latency:.2f} ms, above {args.latency_critical} ms")
        if jitter > args.jitter_warning:
            add_alert(alerts, ip, "High Jitter", "Warning", f"Jitter is {jitter:.2f} ms, above {args.jitter_warning} ms")
        if throughput == 0:
            add_alert(alerts, ip, "No Throughput Data", "Info", "Throughput is zero. This may mean no iperf3 server is running on the target.")
        if hops > args.hops_warning:
            add_alert(alerts, ip, "High Hop Count", "Info", f"Hop count is {hops:.0f}, above {args.hops_warning}")

    return alerts


def generate_device_alerts(args) -> List[Dict[str, str]]:
    alerts: List[Dict[str, str]] = []
    discovery_path = ENRICHED_DISCOVERY_FILE if os.path.exists(ENRICHED_DISCOVERY_FILE) else DISCOVERY_FILE
    df = read_csv_safe(discovery_path)
    if df.empty or "IP" not in df.columns:
        return alerts

    for _, row in df.iterrows():
        ip = str(row.get("IP", "Unknown"))
        dtype = str(row.get("Type", row.get("FingerprintType", "Unknown")))
        confidence = pd.to_numeric(row.get("FingerprintConfidence", 0), errors="coerce")
        mac = str(row.get("MAC", "Unknown"))

        if dtype.lower() in {"unknown", "nan", ""}:
            add_alert(alerts, ip, "Unknown Device", "Info", "Device type is unknown. Run fingerprinting or perform deeper service scan.")
        if confidence and confidence < args.fingerprint_confidence_warning:
            add_alert(alerts, ip, "Low Fingerprint Confidence", "Info", f"Device classification confidence is only {confidence:.0f}%")
        if mac.lower() in {"unknown", "nan", ""}:
            add_alert(alerts, ip, "Missing MAC", "Info", "MAC address could not be resolved.")

    return alerts


def generate_historical_alerts(args) -> List[Dict[str, str]]:
    alerts: List[Dict[str, str]] = []
    df = read_csv_safe(SUMMARY_FILE)
    if df.empty:
        return alerts

    for _, row in df.iterrows():
        ip = str(row.get("IP", "Unknown"))
        health = pd.to_numeric(row.get("health_score", 100), errors="coerce")
        status = str(row.get("stability_status", ""))
        if health < args.health_warning:
            add_alert(alerts, ip, "Poor Health Score", "Warning", f"Historical health score is {health:.0f}. Status: {status}")
        if status.lower() == "poor":
            add_alert(alerts, ip, "Poor Stability", "Critical", "Historical latency/jitter indicates unstable performance.")
    return alerts


def save_alerts(alerts: List[Dict[str, str]], output: str):
    cols = ["Timestamp", "IP", "AlertType", "Severity", "Message"]
    new_df = pd.DataFrame(alerts, columns=cols)

    if os.path.exists(output):
        old = read_csv_safe(output)
        combined = pd.concat([old, new_df], ignore_index=True)
    else:
        combined = new_df

    if not combined.empty:
        combined = combined.drop_duplicates(subset=["IP", "AlertType", "Severity", "Message"], keep="last")
    combined.to_csv(output, index=False)


def main():
    parser = argparse.ArgumentParser(description="Generate network alerts from metrics, history, and fingerprinting")
    parser.add_argument("--metrics", default=METRICS_FILE)
    parser.add_argument("--output", default=ALERTS_FILE)
    parser.add_argument("--latency-warning", type=float, default=100)
    parser.add_argument("--latency-critical", type=float, default=200)
    parser.add_argument("--jitter-warning", type=float, default=30)
    parser.add_argument("--hops-warning", type=float, default=10)
    parser.add_argument("--health-warning", type=float, default=60)
    parser.add_argument("--fingerprint-confidence-warning", type=float, default=50)
    args = parser.parse_args()

    metrics = load_metrics(args.metrics)
    alerts = []
    alerts.extend(generate_metric_alerts(metrics, args))
    alerts.extend(generate_device_alerts(args))
    alerts.extend(generate_historical_alerts(args))

    save_alerts(alerts, args.output)

    if alerts:
        print(f"✅ {len(alerts)} alerts generated/updated in {args.output}")
        print(pd.DataFrame(alerts).to_string(index=False))
    else:
        print(f"✅ No alerts generated. {args.output} is clean.")


if __name__ == "__main__":
    main()
