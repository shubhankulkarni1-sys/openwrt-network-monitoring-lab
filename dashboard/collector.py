import json
import os
import subprocess
from pathlib import Path

HOST = os.getenv("OPENWRT_HOST", "127.0.0.1")
PORT = os.getenv("OPENWRT_SSH_PORT", "2222")
USER = os.getenv("OPENWRT_SSH_USER", "root")

KEY = Path(
    os.getenv(
        "OPENWRT_SSH_KEY",
        str(Path.home() / ".ssh/openwrt_qemu_ed25519")
    )
).expanduser()

INTERFACES = ("br-lan", "eth1")

METRICS = (
    "rx_bytes",
    "tx_bytes",
    "rx_packets",
    "tx_packets",
    "rx_errors",
    "tx_errors",
    "rx_dropped",
    "tx_dropped",
)


def collect_counters():
    """Read interface statistics from OpenWrt using SSH."""

    if not KEY.is_file():
        raise FileNotFoundError(f"SSH key not found: {KEY}")

    metric_list = " ".join(METRICS)

    remote_script = f"""
set -eu
for iface in br-lan eth1; do
    for metric in {metric_list}; do
        value="$(cat "/sys/class/net/$iface/statistics/$metric")"
        printf '%s %s %s\\n' "$iface" "$metric" "$value"
    done
done
"""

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
        timeout=10,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"SSH collection failed:\n{result.stderr.strip()}"
        )

    counters = {
        interface: {} for interface in INTERFACES
    }

    for line in result.stdout.splitlines():
        fields = line.split()

        if len(fields) != 3:
            continue

        interface, metric, value = fields

        if interface in counters and metric in METRICS:
            counters[interface][metric] = int(value)

    for interface in INTERFACES:
        missing = set(METRICS) - set(counters[interface])

        if missing:
            raise ValueError(
                f"Missing metrics for {interface}: {sorted(missing)}"
            )

    return counters


def calculate_rates(previous, current, elapsed_seconds):
    """Calculate throughput in Mbps and packet rates in PPS."""

    if elapsed_seconds <= 0:
        raise ValueError("Elapsed time must be greater than zero")

    rates = {}

    for interface in INTERFACES:
        rates[interface] = {}

        for direction in ("rx", "tx"):
            byte_metric = f"{direction}_bytes"
            packet_metric = f"{direction}_packets"

            old_bytes = previous[interface][byte_metric]
            new_bytes = current[interface][byte_metric]

            old_packets = previous[interface][packet_metric]
            new_packets = current[interface][packet_metric]

            if new_bytes < old_bytes:
                mbps = None
            else:
                mbps = (
                    (new_bytes - old_bytes) * 8
                    / elapsed_seconds
                    / 1_000_000
                )

            if new_packets < old_packets:
                pps = None
            else:
                pps = (
                    new_packets - old_packets
                ) / elapsed_seconds

            rates[interface][f"{direction}_mbps"] = mbps
            rates[interface][f"{direction}_pps"] = pps

    return rates


def calculate_deltas(previous, current):
    """Calculate newly recorded errors and drops."""

    result = {}

    metrics = (
        "rx_errors",
        "tx_errors",
        "rx_dropped",
        "tx_dropped",
    )

    for interface in INTERFACES:
        result[interface] = {}

        for metric in metrics:
            old_value = previous[interface][metric]
            new_value = current[interface][metric]

            result[interface][metric] = (
                new_value - old_value
                if new_value >= old_value
                else None
            )

    return result


if __name__ == "__main__":
    print(json.dumps(collect_counters(), indent=4))
