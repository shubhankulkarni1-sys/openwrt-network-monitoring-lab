import subprocess
from datetime import timedelta

import pandas as pd
import streamlit as st

from collector import HOST, PORT, USER, KEY


def read_router_health():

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
        timeout=18,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())

    health = {
        "interfaces": [],
        "uptime": 0,
        "load": "unknown",
        "route": "unknown",
        "internet": "UNKNOWN",
    }

    for line in result.stdout.splitlines():

        fields = line.split("|")

        if fields[0] == "IFACE" and len(fields) == 5:

            health["interfaces"].append({
                "Interface": fields[1],
                "State": fields[2],
                "Carrier": fields[3],
                "MAC Address": fields[4],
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


def format_uptime(seconds):

    seconds = int(seconds)

    return str(timedelta(seconds=seconds))


@st.fragment(run_every=20)
def render_health_panel():

    st.divider()
    st.header("Router Health Monitoring")

    try:
        health = read_router_health()

    except Exception as error:
        st.error("Router health collection failed")
        st.code(str(error))
        return

    # Router health metrics

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "WAN Internet Connectivity",
            health["internet"],
        )

    with col2:
        st.metric(
            "Router Uptime",
            format_uptime(health["uptime"]),
        )

    with col3:
        load_values = health["load"].split()

        st.metric(
            "CPU Load Average (1 min)",
            load_values[0] if load_values else "N/A",
        )

    # Default gateway

    st.subheader("Default Route")

    if health["route"] == "none":
        st.error("No default route configured")
    else:
        st.code(health["route"])

    # Interface table

    st.subheader("Interface Status")

    interface_df = pd.DataFrame(health["interfaces"])

    st.dataframe(
        interface_df,
        use_container_width=True,
        hide_index=True,
    )


render_health_panel()
