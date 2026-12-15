#!/usr/bin/env bash
set -euo pipefail
sudo venv/bin/python3 network_discovery.py --topology-mode hybrid --tr-public --limit 150 --tr-targets 10
sudo chown -R "$USER:$USER" .
venv/bin/python3 device_fingerprinting.py
venv/bin/python3 network_metrics.py
venv/bin/python3 historical_monitor.py
venv/bin/python3 alert_engine.py
venv/bin/python3 network_visualization.py
venv/bin/python3 interactive_topology.py
