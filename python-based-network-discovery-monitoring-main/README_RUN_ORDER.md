# Final Network Monitoring Project - Run Order

## 1. Install dependencies

```bash
sudo apt update
sudo apt install -y nmap traceroute iperf3 graphviz
python3 -m pip install pandas matplotlib networkx scapy pydot speedtest-cli streamlit plotly
```

If Ubuntu shows externally-managed-environment, create a venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pandas matplotlib networkx scapy pydot speedtest-cli streamlit plotly
```

## 2. Run full pipeline once

```bash
sudo python3 monitoring_runner.py --topology-mode hybrid --tr-public
```

## 3. Run continuous monitoring

```bash
sudo python3 monitoring_runner.py --loop --interval 60 --topology-mode hybrid --tr-public
```

## 4. Run dashboard

```bash
streamlit run dashboard.py
```

## Generated files

- discovered_devices.csv
- discovered_devices_enriched.csv
- topology.json
- topology.graphml
- topology.dot
- network_metrics.csv
- historical_summary.csv
- alerts.csv
- network_graphs/*.png

## Manual run order

```bash
sudo python3 network_discovery.py --topology-mode hybrid --tr-public
python3 device_fingerprinting.py
python3 network_metrics.py
python3 historical_monitor.py
python3 alert_engine.py
python3 network_visualization.py
streamlit run dashboard.py
```
