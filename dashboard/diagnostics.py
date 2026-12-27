import argparse
import json
import time
from datetime import datetime
from pathlib import Path
import subprocess

from collector import (
    HOST,
    PORT,
    USER,
    KEY,
    INTERFACES,
    collect_counters,
    calculate_rates,
    calculate_deltas,
)


ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "reports"


def read_router_health():
    """Collect router health independently of Streamlit."""

    remote_script = r'''
set -u

for iface in br-lan eth0 eth1; do
    state=$(cat "/sys/class/net/$iface/operstate" 2>/dev/null || echo unknown)
    carrier=$(cat "/sys/class/net/$iface/carrier" 2>/dev/null || echo n/a)
    mac=$(cat "/sys/class/net/$iface/address" 2>/dev/null || echo unknown)

    printf 'IFACE|%s|%s|%s|%s\n' \
        "$iface" "$state" "$carrier" "$mac"
done

uptime=$(cut -d ' ' -f 1 /proc/uptime)
load=$(cat /proc/loadavg)

route=$(ip route 2>/dev/null | grep '^default ' | head -n 1)
[ -n "$route" ] || route="none"

printf 'UPTIME|%s\n' "$uptime"
printf 'LOAD|%s\n' "$load"
printf 'ROUTE|%s\n' "$route"

if uclient-fetch -O /dev/null http://example.com >/dev/null 2>&1; then
    printf 'INTERNET|UP\n'
else
    printf 'INTERNET|DOWN\n'
fi
'''

    command = [
        "ssh",
        "-i", str(KEY),
        "-p", PORT,
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=5",
        "-o", "StrictHostKeyChecking=accept-new",
        f"{USER}@{HOST}",
        remote_script,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Router health collection failed: {result.stderr.strip()}"
        )

    health = {
        "interfaces": [],
        "uptime": 0.0,
        "load": "unknown",
        "route": "none",
        "internet": "UNKNOWN",
    }

    for line in result.stdout.splitlines():
        fields = line.split("|")

        if fields[0] == "IFACE" and len(fields) == 5:
            health["interfaces"].append({
                "name": fields[1],
                "state": fields[2],
                "carrier": fields[3],
                "mac": fields[4],
            })

        elif fields[0] == "UPTIME":
            health["uptime"] = float(fields[1])

        elif fields[0] == "LOAD":
            health["load"] = fields[1]

        elif fields[0] == "ROUTE":
            health["route"] = fields[1]

        elif fields[0] == "INTERNET":
            health["internet"] = fields[1]

    return health


def check_router(health, deltas):
    """Evaluate health and identify newly recorded network problems."""

    checks = []

    def add(level, message):
        checks.append({
            "level": level,
            "message": message,
        })

    interfaces = {
        item["name"]: item
        for item in health["interfaces"]
    }

    for name in ("br-lan", "eth1"):
        interface = interfaces.get(name)

        if interface is None:
            add("FAIL", f"{name}: interface not found")
            continue

        if interface["state"] != "up":
            add("FAIL", f"{name}: interface state is {interface['state']}")
        elif interface["carrier"] != "1":
            add("FAIL", f"{name}: carrier is not present")
        else:
            add("PASS", f"{name}: link is up and carrier is present")

    if health["route"] != "none" and "dev eth1" in health["route"]:
        add("PASS", "Default route is configured through eth1")
    else:
        add("FAIL", "Default route through eth1 is missing")

    if health["internet"] == "UP":
        add("PASS", "External HTTP connectivity is working")
    else:
        add("FAIL", "External HTTP connectivity failed")

    for interface in INTERFACES:
        for metric in (
            "rx_errors",
            "tx_errors",
            "rx_dropped",
            "tx_dropped",
        ):
            value = deltas[interface][metric]

            if value is None:
                add(
                    "INFO",
                    f"{interface}: {metric} counter reset or decreased",
                )
            elif value > 0:
                add(
                    "WARN",
                    f"{interface}: {metric} increased by {value}",
                )

    levels = {item["level"] for item in checks}

    if "FAIL" in levels:
        overall = "FAIL"
    elif "WARN" in levels:
        overall = "WARNING"
    else:
        overall = "PASS"

    return overall, checks


def build_report(health, counters, rates, deltas, checks, elapsed):
    """Create a Markdown diagnostic report."""

    timestamp = datetime.now().astimezone().isoformat()

    lines = [
        "# OpenWrt Network Diagnostics Report",
        "",
        f"- Generated: {timestamp}",
        f"- Router: {USER}@{HOST}:{PORT}",
        f"- Sampling interval: {elapsed:.2f} seconds",
        "",
        "## Overall status",
        "",
        f"**{checks['overall']}**",
        "",
        "## Connectivity",
        "",
        f"- Internet HTTP check: {health['internet']}",
        f"- Default route: `{health['route']}`",
        f"- Router uptime: {health['uptime']:.2f} seconds",
        f"- Load average: `{health['load']}`",
        "",
        "## Interface status",
        "",
        "| Interface | State | Carrier | MAC address |",
        "|---|---|---|---|",
    ]

    for interface in health["interfaces"]:
        lines.append(
            f"| {interface['name']} | {interface['state']} "
            f"| {interface['carrier']} | {interface['mac']} |"
        )

    lines.extend([
        "",
        "## Traffic measurements",
        "",
        "| Interface | RX Mbps | TX Mbps | RX PPS | TX PPS |",
        "|---|---:|---:|---:|---:|",
    ])

    for interface in INTERFACES:
        values = rates[interface]

        def fmt(value):
            return "N/A" if value is None else f"{value:.4f}"

        lines.append(
            f"| {interface} "
            f"| {fmt(values['rx_mbps'])} "
            f"| {fmt(values['tx_mbps'])} "
            f"| {fmt(values['rx_pps'])} "
            f"| {fmt(values['tx_pps'])} |"
        )

    lines.extend([
        "",
        "## Errors and packet drops",
        "",
        "| Interface | RX errors | TX errors | RX drops | TX drops |",
        "|---|---:|---:|---:|---:|",
    ])

    for interface in INTERFACES:
        values = counters[interface]

        lines.append(
            f"| {interface} "
            f"| {values['rx_errors']} "
            f"| {values['tx_errors']} "
            f"| {values['rx_dropped']} "
            f"| {values['tx_dropped']} |"
        )

    lines.extend([
        "",
        "## Changes during sampling interval",
        "",
        "| Interface | RX errors | TX errors | RX drops | TX drops |",
        "|---|---:|---:|---:|---:|",
    ])

    for interface in INTERFACES:
        values = deltas[interface]

        def fmt_delta(value):
            return "Reset/unknown" if value is None else str(value)

        lines.append(
            f"| {interface} "
            f"| {fmt_delta(values['rx_errors'])} "
            f"| {fmt_delta(values['tx_errors'])} "
            f"| {fmt_delta(values['rx_dropped'])} "
            f"| {fmt_delta(values['tx_dropped'])} |"
        )

    lines.extend([
        "",
        "## Diagnostic checks",
        "",
    ])

    for item in checks["items"]:
        lines.append(f"- **{item['level']}**: {item['message']}")

    lines.extend([
        "",
        "## Notes",
        "",
        "- Throughput is calculated from differences between cumulative counters.",
        "- Existing cumulative drops are not automatically treated as new failures.",
        "- The HTTP connectivity check verifies external reachability, not ICMP.",
        "- br-lan and eth0 statistics are not added together because they represent",
        "  a bridge master and its port.",
        "",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="OpenWrt automated network diagnostics"
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=3.0,
        help="Counter sampling interval in seconds (default: 3)",
    )

    args = parser.parse_args()

    if args.interval < 0.5:
        parser.error("Sampling interval must be at least 0.5 seconds")

    print("OpenWrt Network Diagnostics")
    print("---------------------------")

    print("[1/4] Collecting initial interface counters...")
    before = collect_counters()

    start = time.monotonic()

    print(f"[2/4] Waiting {args.interval} seconds...")
    time.sleep(args.interval)

    after = collect_counters()
    elapsed = time.monotonic() - start

    print("[3/4] Collecting router health...")
    health = read_router_health()

    rates = calculate_rates(before, after, elapsed)
    deltas = calculate_deltas(before, after)

    overall, items = check_router(health, deltas)

    checks = {
        "overall": overall,
        "items": items,
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    markdown_path = REPORT_DIR / f"diagnostics_{timestamp}.md"
    json_path = REPORT_DIR / f"diagnostics_{timestamp}.json"

    report = build_report(
        health,
        after,
        rates,
        deltas,
        checks,
        elapsed,
    )

    data = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "overall": overall,
        "health": health,
        "counters": after,
        "rates": rates,
        "deltas": deltas,
        "checks": checks,
        "sampling_interval_seconds": elapsed,
    }

    markdown_path.write_text(report)

    json_path.write_text(
        json.dumps(data, indent=4)
    )

    print("[4/4] Diagnostics completed")
    print()
    print(f"Overall status: {overall}")

    for item in items:
        print(f"[{item['level']}] {item['message']}")

    print()
    print(f"Markdown report: {markdown_path}")
    print(f"JSON report:     {json_path}")


if __name__ == "__main__":
    main()
