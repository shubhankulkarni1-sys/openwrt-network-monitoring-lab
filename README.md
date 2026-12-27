# OpenWrt Network Monitoring and Diagnostics Lab

A practical network monitoring and diagnostics project built using OpenWrt, QEMU, Alpine Linux, Python and Streamlit.

The project provides real-time interface monitoring, router health checks, automated diagnostics and network traffic analysis in a virtual networking environment.

## Project Overview

The objective is to build a network monitoring system around an OpenWrt router and analyse network behaviour using traffic generators and packet captures.

### Key Features

- OpenWrt router running inside QEMU.
- Virtual LAN and WAN network configuration.
- Alpine Linux clients for traffic generation and connectivity testing.
- Python-based SSH interface statistics collector.
- Streamlit dashboard for network monitoring.
- Interface throughput and packet-rate monitoring.
- Router health monitoring.
- Automated network diagnostics.
- JSON and Markdown diagnostic reports.
- iperf3-based network performance testing.
- UDP traffic generation and DSCP/QoS analysis experiments.

## Network Architecture

The lab consists of an OpenWrt virtual router, two Alpine Linux clients and a WSL2 Ubuntu host.

```mermaid
flowchart TB
    subgraph WSL["WSL2 Ubuntu Host"]
        Dashboard["Python / Streamlit Dashboard"]
        Collector["SSH Metrics Collector"]
        WAN["QEMU User Network"]
    end

    subgraph Router["OpenWrt 25.12.6 - QEMU"]
        LAN["br-lan - 192.168.1.1/24"]
        WANIF["eth1 - WAN"]
        Firewall["Firewall / NAT"]
        LAN --- Firewall
        Firewall --- WANIF
    end

    C1["Alpine Client 1<br/>192.168.1.204"]
    C2["Alpine Client 2<br/>192.168.1.220"]

    C1 --- LAN
    C2 --- LAN
    WANIF --- WAN
    Collector -->|"SSH metrics"| Router
    Dashboard --> Collector
```

### Network Configuration

| Component | Interface | IP address |
|---|---|---|
| OpenWrt | br-lan | 192.168.1.1/24 |
| OpenWrt | eth1 | 10.20.0.15/24 |
| Alpine Client 1 | eth0 | 192.168.1.204 |
| Alpine Client 2 | eth0 | 192.168.1.220 |
| QEMU WAN gateway | - | 10.20.0.2 |

Note: Client-to-client traffic may use the shared QEMU virtual LAN directly rather than traverse the OpenWrt bridge.

## Technology Stack

| Technology | Purpose |
|---|---|
| OpenWrt | Virtual router and network forwarding |
| QEMU | Network and VM virtualization |
| Alpine Linux | Lightweight client VMs |
| Python | Metrics collection and diagnostics |
| Streamlit | Monitoring dashboard |
| Paramiko / SSH | Remote router statistics collection |
| iperf3 | Network performance testing |
| Wireshark | Packet inspection and analysis |
| Linux networking tools | Interface and connectivity diagnostics |

## Project Structure

```text
openwrt-network-monitoring-lab/
├── dashboard/
│   ├── app.py
│   ├── collector.py
│   ├── health_panel.py
│   ├── diagnostics.py
│   └── requirements.txt
├── scripts/
│   ├── run-router.sh
│   ├── run-client1.sh
│   ├── run-client2.sh
│   └── run-diagnostics.sh
├── reports/
├── captures/
├── docs/
│   └── assets/
├── README.md
└── .gitignore
```

## Monitoring Dashboard

The Streamlit dashboard collects OpenWrt interface statistics over SSH.

The monitored metrics include:

- Received and transmitted bytes.
- Received and transmitted packets.
- RX and TX throughput.
- Packet rate (PPS).
- RX and TX errors.
- RX and TX dropped packets.

The dashboard supports monitoring of:

- `br-lan`
- `eth1`

### Start the Dashboard

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate

pip install -r dashboard/requirements.txt

streamlit run dashboard/app.py \
    --server.address 127.0.0.1 \
    --server.port 8501
```

Open:

http://localhost:8501

## Router Health Monitoring

The health monitoring module collects:

- Interface state and carrier status.
- Interface MAC addresses.
- Router uptime.
- System load average.
- Default route information.
- External HTTP connectivity status.

## Automated Diagnostics

Run:

```bash
./scripts/run-diagnostics.sh 5
```

The diagnostic utility checks:

1. LAN interface link status.
2. WAN interface link status.
3. Default route configuration.
4. External HTTP connectivity.
5. Interface error counter changes.
6. Interface drop counter changes.

Reports are generated in both Markdown and JSON formats under `reports/`.

## Network Performance Testing

iperf3 is used to generate network traffic and measure throughput.

Example UDP test:

```bash
iperf3 -c <SERVER_IP> -u -b 5M -t 20 -i 1
```

The project also includes experiments with different DSCP markings:

| Traffic class | DSCP | Decimal |
|---|---|---:|
| Voice (EF) | EF | 46 |
| Video (AF41) | AF41 | 34 |
| Best Effort | Default | 0 |
| Background (CS1) | CS1 | 8 |

Wireshark can be used to inspect packet markings, UDP traffic, packet rates and traffic behaviour.

Actual Wi-Fi WMM prioritisation requires a suitable Wi-Fi AP and monitor-mode packet capture; DSCP marking alone does not demonstrate WMM scheduling.

## Sample Diagnostic Results

The initial automated diagnostic run successfully verified:

- LAN interface link: PASS
- WAN interface link: PASS
- Default route through eth1: PASS
- External HTTP connectivity: PASS

See the sample reports in the `reports/` directory.

## Security Notes

- Do not commit SSH private keys or passwords.
- Do not publish VM disk images or ISO files.
- Do not expose router SSH services to public networks.
- Review packet captures before publishing them.
- Use a dedicated lab environment for network experiments.

## Future Improvements

- Enhanced QoS traffic classification and analysis.
- Wi-Fi WMM access-category validation.
- Historical performance analysis.
- Automated throughput benchmarking.
- More detailed packet-loss and latency monitoring.
- Dashboard improvements and alerting.

## Author

OpenWrt Network Monitoring and Diagnostics Lab.

## Dashboard Screenshots

### Network Monitoring Dashboard

![Dashboard](docs/assets/Throughput-br-lan.png)

### Router Health Monitoring

![Router Health](docs/assets/Throughput-eth0.png)

### Automated Diagnostics

![Diagnostics](docs/assets/TCP-Traffic-Downloading-Uploading.png)
