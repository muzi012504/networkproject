"""
One-command runner for the upgraded project.

Run full pipeline once:
    sudo python3 monitoring_runner.py --topology-mode hybrid --tr-public

Run repeated monitoring every 60 seconds:
    sudo python3 monitoring_runner.py --loop --interval 60 --topology-mode hybrid --tr-public
"""

import argparse
import subprocess
import sys
import time
from typing import List


def run_step(cmd: List[str], sudo_note: bool = False):
    print("\n" + "=" * 80)
    print("▶ Running:", " ".join(cmd))
    print("=" * 80)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"⚠️ Step failed with return code {result.returncode}: {' '.join(cmd)}")
        if sudo_note:
            print("   Tip: discovery may require sudo because ARP scanning uses raw packets.")


def run_pipeline(args):
    discovery_cmd = [
        sys.executable,
        "network_discovery.py",
        "--topology-mode",
        args.topology_mode,
        "--limit",
        str(args.limit),
        "--tr-targets",
        str(args.tr_targets),
    ]
    if args.tr_public:
        discovery_cmd.append("--tr-public")

    run_step(discovery_cmd, sudo_note=True)
    run_step([sys.executable, "device_fingerprinting.py"])
    run_step([sys.executable, "network_metrics.py"])
    run_step([sys.executable, "historical_monitor.py"])
    run_step([sys.executable, "alert_engine.py"])
    run_step([sys.executable, "network_visualization.py"])
    run_step([sys.executable, "interactive_topology.py"])



def main():
    parser = argparse.ArgumentParser(description="Run the complete network monitoring pipeline")
    parser.add_argument("--loop", action="store_true", help="Run monitoring repeatedly")
    parser.add_argument("--interval", type=int, default=60, help="Seconds between repeated runs")
    parser.add_argument("--topology-mode", choices=["star", "traceroute", "hybrid"], default="hybrid")
    parser.add_argument("--tr-public", action="store_true")
    parser.add_argument("--tr-targets", type=int, default=3)
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()

    if args.loop:
        while True:
            run_pipeline(args)
            print(f"\n⏳ Sleeping {args.interval} seconds before next monitoring cycle...")
            time.sleep(args.interval)
    else:
        run_pipeline(args)


if __name__ == "__main__":
    main()
