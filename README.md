# 局域网设备发现与监控

这是可独立运行的 Ubuntu 项目。先由采集器对指定的同网段实验网络采集，再由 Streamlit 读取真实快照。首次采集前页面显示等待状态。

## 1. 安装依赖

把 ZIP 解压到 Ubuntu，进入包含 `collector.py` 的目录。

```bash
sudo apt update
sudo apt install -y iproute2 iputils-ping nmap
```

仪表盘使用 Python 3.10 或以上。如果之前项目的 `.venv312` 还在，可以直接复用：

```bash
source "$HOME/Desktop/python-based-network-discovery-monitoring-main/.venv312/bin/activate"
python -c "import streamlit, pandas; print(streamlit.__version__, pandas.__version__)"
```

如果导入报错，用已经安装的 uv 补齐依赖：

```bash
"$HOME/.local/bin/uv" pip install -r requirements.txt
```

如果旧环境已经能导入 `streamlit` 和 `pandas`，可以直接进入第 2 步。若已经有系统 Python 3.10+，也可新建环境：

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

可按需要装 Graphviz、traceroute 和 iPerf3：

```bash
sudo apt install -y graphviz traceroute iperf3
```

## 2. 确认网卡和运行第一轮

```bash
ip -4 -br addr
ip -4 route show default
```

你先前的 Ubuntu 地址是 `192.168.29.128/24`，位于 VMware 的 NAT 实验网。如果仍显示这个地址，可以用下面命令先跑一轮。网卡和网段若变化，请替换命令中的值。只使用你有权限测试的直连 IPv4 网段，程序接受 /24 或更小的地址范围（前缀长度至少为 24）。

```bash
sudo "$(command -v python)" collector.py --interface ens33 --subnet 192.168.29.0/24 --once
```

出现 `Run 1: ... devices observed` 表示写出了第一轮数据。VMware NAT 内看到的是 VMnet8 的设备。要发现物理局域网的同网段设备，把虚拟网卡接到相应实验网络，并用新的网卡地址确定 CIDR。若实验网的 DHCP 地址段变化，建议使用新的 `--data-dir`。

## 3. 循环采集与 Windows 浏览器查看

Ubuntu 终端一运行采集器：

```bash
sudo "$(command -v python)" collector.py --interface ens33 --subnet 192.168.29.0/24 --interval 60
```

Ubuntu 终端二进入同一个项目目录，激活同一个 Python 环境，再运行：

```bash
python -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501
```

虚拟机里可用 `http://127.0.0.1:8501/`。Windows 浏览器使用 `http://虚拟机IPv4地址:8501/`。同一端口如果还在运行旧仪表盘，先在对应终端用 Ctrl+C 停止旧进程，或为新仪表盘选择另一个端口。请将仪表盘端口限定在可信的实验网络使用。

更换数据目录时，采集器用 `--data-dir /path/to/data`，Streamlit 命令末尾加 `-- --data-dir /path/to/data`。页面每 10 秒重新读取一次快照，可在页面顶部核对最后成功轮次。采集器和仪表盘分别用 Ctrl+C 停止。目录可长期保留，重启后会继续写入历史。

## 4. 可选测量与设备备注

- `--labels labels.json` 可标注设备名称和类型。文件内容例如 `{"192.168.29.10": {"name": "测试终端", "type": "笔记本"}}`。网关来自接口默认路由，MAC 厂商由发现结果提供。普通设备只有明确标注时才显示类型。
- `--trace-target 目标IP` 记录到一台指定的直连测试设备的路由跳点，星形拓扑表示逻辑分组。若中间设备没有应答，页面用 `*` 标记该跳。
- `--iperf-target 目标IP` 对一台指定设备测 TCP 吞吐量。先在该设备启动 `iperf3 -s`。采集端每轮测 3 秒并将发送速率限制为 10 Mbps。该值用于低负载连通性和吞吐观察，评估线路峰值容量需要另行测量。
- RTT 是 ICMP 往返时间，波动采用 Linux ping 的 RTT 标准差。丢包统计基于 3 次探测。ARP 发现成功时仍可能遇到 ICMP 被过滤，所以发现状态与 ICMP 状态分别保存。连续三轮没有发现同一 IP 后生成相应告警。默认阈值为 RTT 80 ms、波动 30 ms、丢包率 30%，可通过 `--help` 查看参数。
- 历史汇总中的健康分只反映 ICMP 测量。每轮从 100 分起计，丢包率最多扣 70 分，RTT 达到 150 ms 时扣满 30 分。全部丢包记 0 分，探测错误等缺失样本不参与平均。网络阻止 ICMP 时，应结合设备发现状态阅读这个分数。

## 5. 文件与验收

| 文件 | 用途 |
| --- | --- |
| `collector.py` | 校验实验网段、ARP 发现、并发 ICMP 探测、可选测量、SQLite 历史和告警 |
| `outputs.py` | 导出 CSV、JSON、GraphML、DOT、可独立打开的 HTML，以及安装 Graphviz 时的 PNG |
| `dashboard.py` | 实时读取成功快照并展示设备、图、历史曲线与告警 |
| `data/monitor.sqlite3` | 历史数据库，以 IPv4 地址跟踪实验网中的设备 |
| `data/snapshot.json` | 仪表盘输入，包含最近 60 轮样本及历史汇总 |

用两台处于同一实验网的设备验证。先让测试设备接入，确认页面出现它的实际 IP；再断开这台测试设备，检查一轮后显示“本轮未发现”，三轮后出现告警。测试结束后恢复设备网络。

参考 [Nmap 主机发现文档](https://nmap.org/book/man-host-discovery.html)、[Streamlit 定时片段文档](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)。


## 6. 中文界面说明

仪表盘包含系统概览、设备列表、网络拓扑、性能监测、历史分析和告警中心六个页面。表格字段、性能指标、图表工具栏、列菜单、提示和状态均采用中文；网络接口名、设备地址、硬件地址、实际设备名称保持原值。设备列表不展示厂商字段，性能监测及历史分析仅提供往返时延、时延标准差和丢包率，不展示吞吐量。设备最近发现时间和历史曲线均按北京时间展示。原始技术错误保留在可展开的诊断信息中。

本版默认使用中文交互表格（搜索、排序、列统计、固定或隐藏列、恢复和下载）以及中文图表工具栏（查看数据、下载图表、下载数据、复制和全屏）。不再提供带英文菜单的原生表格/图表切换。采集代码、快照格式、SQLite 数据库结构和原有数据文件未改变。已有采集环境只需替换 `dashboard.py` 与 `.streamlit/config.toml`，再启动仪表盘，无需重新采集。
