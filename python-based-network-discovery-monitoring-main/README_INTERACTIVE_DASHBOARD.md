# Interactive Topology + Live Dashboard Upgrade

This upgraded version adds:

- Interactive clickable topology
- Live node status
- Real-time metrics panel
- Auto-refresh dashboard
- Alert summary
- Device fingerprinting table
- Historical trend charts
- Machine-readable topology JSON viewer

## 1. Install requirements

```bash
cd ~/Downloads/network_project_final
source venv/bin/activate
pip install -r requirements.txt
```

If you did not create a virtual environment yet:

```bash
sudo apt update
sudo apt install -y python3-pip python3-venv nmap traceroute iperf3 graphviz
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Run the full pipeline once

```bash
sudo venv/bin/python3 monitoring_runner.py --topology-mode hybrid --tr-public --limit 150 --tr-targets 10
```

This generates:

- `discovered_devices.csv`
- `discovered_devices_enriched.csv`
- `network_metrics.csv`
- `historical_summary.csv`
- `alerts.csv`
- `topology.json`
- `topology.graphml`
- `topology.dot`
- `network_graphs/topology.png`
- `network_graphs/interactive_topology.html`

## 3. Run continuous monitoring

Use this in one terminal:

```bash
sudo venv/bin/python3 monitoring_runner.py --loop --interval 60 --topology-mode hybrid --tr-public --limit 150 --tr-targets 10
```

## 4. Open live dashboard

Use another terminal:

```bash
cd ~/Downloads/network_project_final
source venv/bin/activate
streamlit run dashboard.py
```

## 5. Generate only the interactive topology

```bash
venv/bin/python3 interactive_topology.py
```

Then open:

```bash
network_graphs/interactive_topology.html
```

## Important note

This project creates a logical/inferred topology and traceroute-based L3 topology. It does not claim to reconstruct true physical switch-port topology unless SNMP/LLDP/CDP/controller data is available.
