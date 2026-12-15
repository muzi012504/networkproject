# Quickstart

```bash
cd network_project_interactive_final
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

For a hotspot or small LAN:

```bash
./scripts/reset_outputs.sh
./scripts/run_hotspot.sh
```

For a larger enterprise/university network:

```bash
./scripts/reset_outputs.sh
./scripts/run_enterprise.sh
```

Open results:

```bash
xdg-open network_graphs/topology.png
firefox network_graphs/interactive_topology.html
```
