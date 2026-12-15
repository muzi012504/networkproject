
# 🌐 Python-Based Network Discovery & Monitoring Platform

<p align="center">
  <img src="docs/diagrams/01_overall_system_architecture.png" width="700">
</p>

<p align="center">
  <b>Automated Network Discovery • Device Fingerprinting • Metrics Monitoring • Alerting • Topology Visualization</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue">
  <img src="https://img.shields.io/badge/Platform-Linux-green">
  <img src="https://img.shields.io/badge/Tools-Nmap%20%7C%20Scapy%20%7C%20NetworkX-orange">
  <img src="https://img.shields.io/badge/Status-Active-success">
</p>

---

## 📌 Project Overview

This project is a Python-based network discovery, monitoring, and topology visualization platform. It automatically discovers devices on a network, fingerprints hosts, collects performance metrics, performs historical analysis, generates alerts, and produces both machine-readable and visual network topologies.

The project is designed as a lightweight educational and research-oriented network monitoring system. It combines practical networking techniques such as ARP scanning, Nmap host discovery, traceroute analysis, device fingerprinting, performance monitoring, alert generation, and topology visualization into one modular Python workflow.

---

## ✨ Features

| Area | Capability |
|---|---|
| 🔍 Discovery | ARP and Nmap-based host discovery |
| 🧠 Fingerprinting | Device classification using hostname, MAC address, open ports, and heuristics |
| 📊 Metrics | Latency, jitter, delay, throughput, bandwidth, and hop count |
| 🕒 History | Historical health scoring and stability tracking |
| 🚨 Alerts | High latency, high jitter, missing MAC, poor health score, and no throughput alerts |
| 🗺️ Topology | JSON, GraphML, DOT, PNG, and interactive HTML topology outputs |
| ⚙️ Automation | Modular scripts and one-line execution pipeline |
| 📁 Documentation | Technical report, user manual, diagrams, references, and presentation slides |

---

## 🧩 Architecture Overview

```mermaid
flowchart TD
    A[👤 User] --> B[⚙️ monitoring_runner.py]

    B --> C[🔍 network_discovery.py]
    B --> D[🧠 device_fingerprinting.py]
    B --> E[📊 network_metrics.py]

    C --> F[🗺️ topology_builder.py]
    D --> G[📄 discovered_devices_enriched.csv]
    E --> H[📄 network_metrics.csv]

    H --> I[🕒 historical_monitor.py]
    I --> J[🚨 alert_engine.py]

    F --> K[🖼️ network_visualization.py]
    F --> L[🌐 interactive_topology.py]

    K --> M[📌 topology.png]
    L --> N[🖱️ interactive_topology.html]
````

---

## 🚀 Workflow

```mermaid
flowchart LR
    A[🧹 Clean old results] --> B[🔍 Discover devices]
    B --> C[🔐 Fix ownership]
    C --> D[🧠 Fingerprint devices]
    D --> E[📊 Collect metrics]
    E --> F[🕒 Historical monitoring]
    F --> G[🚨 Generate alerts]
    G --> H[🗺️ Create topology]
    H --> I[🌐 Open interactive graph]
```

---

## 📂 Project Folder Structure

```text
network_project_interactive_final/
├── network_discovery.py
├── topology_builder.py
├── device_fingerprinting.py
├── network_metrics.py
├── historical_monitor.py
├── alert_engine.py
├── network_visualization.py
├── interactive_topology.py
├── monitoring_runner.py
├── dashboard.py
├── requirements.txt
├── docs/
│   ├── diagrams/
│   ├── references/
│   └── slides/
├── examples/
│   ├── sample_outputs/
│   └── screenshots/
├── scripts/
│   ├── reset_outputs.sh
│   ├── run_hotspot.sh
│   └── run_enterprise.sh
└── network_graphs/
```

---

## 🧠 Main Files

| File                       | Purpose                                                                     |
| -------------------------- | --------------------------------------------------------------------------- |
| `network_discovery.py`     | Discovers devices using ARP and Nmap, then generates topology files.        |
| `topology_builder.py`      | Builds machine-readable network topology in JSON, GraphML, and DOT formats. |
| `device_fingerprinting.py` | Classifies discovered devices and produces an enriched inventory.           |
| `network_metrics.py`       | Measures latency, jitter, delay, throughput, bandwidth, and hop count.      |
| `historical_monitor.py`    | Aggregates historical metrics and calculates health/stability scores.       |
| `alert_engine.py`          | Generates alerts from metrics, fingerprints, and historical behavior.       |
| `network_visualization.py` | Generates the static topology image.                                        |
| `interactive_topology.py`  | Generates the interactive HTML topology.                                    |
| `monitoring_runner.py`     | Runs the full workflow automatically.                                       |
| `dashboard.py`             | Provides dashboard-style visibility if Streamlit is used.                   |

---

## 📸 Screenshots

### Static Gateway-Centered Topology

<p align="center">
  <img src="examples/screenshots/static_topology_gateway_centered.png" width="650">
</p>

### Hybrid / Routing Topology Example

<p align="center">
  <img src="examples/screenshots/hybrid_topology_example.png" width="650">
</p>

---

## 📦 Requirements

### System Packages

Install required Linux tools:

```bash
sudo apt update
sudo apt install -y python3-full python3-venv python3-pip nmap traceroute iperf3 graphviz
```

### Python Environment

Create and activate the virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install Python packages:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

If `requirements.txt` is missing or incomplete, install manually:

```bash
pip install pandas matplotlib networkx scapy pydot speedtest-cli streamlit pyvis
```

---

## ▶️ How to Run the Project

### Step 1 — Open the Project Folder

```bash
cd network_project_interactive_final
source venv/bin/activate
```

### Step 2 — Remove Old Results

Always start from a clean state before a new experiment:

```bash
rm -f *.csv *.json *.graphml *.dot && rm -rf network_graphs reports topology_html
```

### Step 3 — Run Discovery

For hotspot or small networks:

```bash
sudo venv/bin/python3 network_discovery.py --topology-mode star
```

For enterprise or university networks:

```bash
sudo venv/bin/python3 network_discovery.py --topology-mode hybrid --tr-public --limit 150 --tr-targets 10
```

### Step 4 — Fix File Ownership

Discovery uses `sudo`, so generated files may be owned by root. Fix ownership before running the other modules:

```bash
sudo chown -R $USER:$USER .
```

### Step 5 — Run Remaining Modules

```bash
venv/bin/python3 device_fingerprinting.py
venv/bin/python3 network_metrics.py
venv/bin/python3 historical_monitor.py
venv/bin/python3 alert_engine.py
venv/bin/python3 network_visualization.py
venv/bin/python3 interactive_topology.py
```

---

## ⚡ One-Line Execution

For a hotspot or small network:

```bash
sudo venv/bin/python3 network_discovery.py --topology-mode star && sudo chown -R $USER:$USER . && venv/bin/python3 device_fingerprinting.py && venv/bin/python3 network_metrics.py && venv/bin/python3 historical_monitor.py && venv/bin/python3 alert_engine.py && venv/bin/python3 network_visualization.py && venv/bin/python3 interactive_topology.py
```

For an enterprise or university network:

```bash
sudo venv/bin/python3 network_discovery.py --topology-mode hybrid --tr-public --limit 150 --tr-targets 10 && sudo chown -R $USER:$USER . && venv/bin/python3 device_fingerprinting.py && venv/bin/python3 network_metrics.py && venv/bin/python3 historical_monitor.py && venv/bin/python3 alert_engine.py && venv/bin/python3 network_visualization.py && venv/bin/python3 interactive_topology.py
```

---

## 📁 Output Files

| Output File                                | Description                                                              |
| ------------------------------------------ | ------------------------------------------------------------------------ |
| `discovered_devices.csv`                   | Raw discovered devices from ARP and Nmap.                                |
| `discovered_devices_enriched.csv`          | Fingerprinted device inventory with type and confidence score.           |
| `network_metrics.csv`                      | Per-device latency, jitter, delay, throughput, bandwidth, and hop count. |
| `historical_summary.csv`                   | Aggregated health score and stability information.                       |
| `alerts.csv`                               | Generated alerts and warnings.                                           |
| `topology.json`                            | Machine-readable topology.                                               |
| `topology.graphml`                         | GraphML topology for graph tools such as Gephi or yEd.                   |
| `topology.dot`                             | DOT topology for Graphviz-compatible tools.                              |
| `network_graphs/topology.png`              | Static visual topology.                                                  |
| `network_graphs/interactive_topology.html` | Interactive topology graph.                                              |

---

## 🖼️ Opening the Results

Open the static topology image:

```bash
xdg-open network_graphs/topology.png
```

Open the interactive topology:

```bash
firefox network_graphs/interactive_topology.html
```

---

## 🧪 Algorithmic Overview

### 🔍 ARP Discovery

ARP discovery is used to identify devices on the same local network segment. The scanner sends ARP requests and records replies containing IP and MAC address information.

```text
ARP Request → Broadcast → Device Reply → IP/MAC Mapping
```

### 🔎 Nmap Discovery

Nmap is used to improve host discovery by scanning the detected subnet and identifying active hosts. This is especially useful when ARP visibility is limited or when additional host discovery is needed.

### 🧠 Device Fingerprinting

Device fingerprinting uses simple heuristics such as:

* Hostname
* MAC address availability
* Open ports
* Gateway identification
* Known service behavior

The output includes a device type and confidence score.

### 📊 Metrics Collection

The metrics module measures:

* Latency using ping
* Jitter based on latency variation
* Delay estimation
* Hop count using traceroute
* Throughput when an `iperf3` server is available

### 🕒 Historical Monitoring

Historical monitoring aggregates repeated measurements and produces:

* Average latency
* Average jitter
* Average throughput
* Health score
* Stability status

### 🚨 Alert Logic

The alert engine checks collected data against thresholds, including:

* High latency
* High jitter
* Missing MAC address
* No throughput data
* Low fingerprint confidence
* Poor health score

### 🗺️ Topology Generation

The topology builder creates a graph representation of discovered devices. The graph can be exported as JSON, GraphML, and DOT, allowing both visualization and machine-readable processing.

---

## 🧪 Example Demonstration

A typical hotspot test may discover:

```text
172.20.10.1  Gateway
172.20.10.4  ThinkPad laptop
172.20.10.5  External device
```

The resulting visual topology shows the gateway as the central node and connected clients around it.

---

## 🧯 Troubleshooting

### `ModuleNotFoundError`

Activate the virtual environment and install dependencies:

```bash
source venv/bin/activate
pip install -r requirements.txt
```

### `Permission denied` when deleting files

Some files were created with `sudo`. Fix ownership:

```bash
sudo chown -R $USER:$USER .
```

Then remove outputs:

```bash
rm -f *.csv *.json *.graphml *.dot && rm -rf network_graphs reports topology_html
```

### `No module named scapy`

Install Scapy inside the virtual environment:

```bash
pip install scapy
```

### `No Throughput Data`

This is normal unless the target device is running an `iperf3` server:

```bash
iperf3 -s
```

Then add that target IP to `IPERF_DEVICES` inside `network_metrics.py`.

### Terminal stops responding

Try:

```text
Ctrl + Q
```

This unfreezes the terminal if it was paused using `Ctrl + S`.

Also check resource usage:

```bash
htop
```

---

## ⚖️ Design Decisions

* The project uses a modular design so each stage can be tested independently.
* Discovery requires `sudo` because ARP scanning uses raw packets.
* Output files are stored in CSV and JSON formats for transparency and easy inspection.
* The topology is exported in multiple graph formats for interoperability.
* Visual topology and interactive topology are generated separately.
* Throughput testing is optional because it requires a target running `iperf3 -s`.
* Local logical topology and routing topology should be interpreted differently.
* The system is designed to be extended with LLDP, SNMP, dashboards, and databases.

---

## ⚠️ Limitations

* Physical switch-level topology cannot be guaranteed without LLDP, CDP, SNMP, or controller APIs.
* Wi-Fi and hotspot networks often do not expose LLDP neighbors.
* Some enterprise networks block ICMP, traceroute, or ARP visibility.
* Throughput values remain zero unless an `iperf3` server is available.
* Fingerprinting uses heuristic logic and may classify some devices as unknown.
* Large enterprise networks may require grouping or filtering to avoid cluttered topology graphs.
* The project should be used ethically and only on networks where scanning is permitted.

---

## 🚀 Future Work

* SNMP-based device discovery
* LLDP/CDP neighbor discovery
* Vendor lookup using MAC OUI databases
* Real-time dashboard
* Database backend
* REST API
* AI-based anomaly detection
* Device grouping for large enterprise networks
* VLAN-aware topology generation
* PDF report generation
* Docker-based deployment
* Web-based configuration interface

---

## 🧰 Related Tools and Inspiration

The project is inspired by open-source and enterprise-style network discovery and monitoring systems such as:

* Nmap
* Scapy
* NetworkX
* LibreNMS
* Netdisco
* Natlas
* Secure Cartography
* lldpd

The goal is not to replicate these platforms, but to implement a lightweight educational version that demonstrates similar concepts using Python automation.

---

## 📚 References

[1] D. C. Plummer, “An Ethernet Address Resolution Protocol,” RFC 826, Internet Engineering Task Force, Nov. 1982.

[2] J. Postel, “Internet Control Message Protocol,” RFC 792, Internet Engineering Task Force, Sept. 1981.

[3] J. Case, M. Fedor, M. Schoffstall, and J. Davin, “Simple Network Management Protocol,” RFC 1157, Internet Engineering Task Force, May 1990.

[4] IEEE Standard for Local and Metropolitan Area Networks — Station and Media Access Control Connectivity Discovery, IEEE Std 802.1AB-2016.

[5] G. F. Lyon, *Nmap Network Scanning: The Official Nmap Project Guide to Network Discovery and Security Scanning*. Insecure.Com LLC, 2009.

[6] J. F. Kurose and K. W. Ross, *Computer Networking: A Top-Down Approach*, 8th ed. Pearson, 2021.

[7] A. Hagberg, D. Schult, and P. Swart, “Exploring Network Structure, Dynamics, and Function using NetworkX,” in *Proceedings of the 7th Python in Science Conference*, 2008.

[8] Scapy Project, “Scapy,” GitHub repository.

[9] lldpd Project, “lldpd: Implementation of IEEE 802.1AB LLDP,” GitHub repository.

[10] LibreNMS Project, “LibreNMS Network Monitoring System.”

[11] Netdisco Project, “Netdisco Network Discovery and Management.”

[12] Natlas Project, “Natlas Network Discovery and Diagramming,” GitHub repository.

---

## 📄 License

This project is intended for educational and research use.

Recommended license:

```text
MIT License
```

---

## 👤 Author

**Awais Ahmad**
Network Discovery, Monitoring & Topology Analysis Project

GitHub: [Aw1is](https://github.com/Aw1is)

---

## ⭐ Project Value

This project demonstrates practical skills in:

* Python automation
* Linux networking
* ARP and Nmap-based discovery
* Network monitoring
* Device fingerprinting
* Alerting systems
* Data processing with Pandas
* Graph modeling with NetworkX
* Technical documentation
* GitHub project publishing


```
```
