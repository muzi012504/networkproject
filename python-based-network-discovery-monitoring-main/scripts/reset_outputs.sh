#!/usr/bin/env bash
set -euo pipefail
rm -f *.csv *.json *.graphml *.dot
rm -rf network_graphs reports topology_html
printf "Cleaned generated outputs.\n"
