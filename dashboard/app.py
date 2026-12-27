from datetime import datetime

import pandas as pd
import streamlit as st
from health_panel import render_health_panel

from collector import (
    INTERFACES,
    collect_counters,
    calculate_rates,
    calculate_deltas,
)

st.set_page_config(
    page_title="OpenWrt Network Monitor",
    page_icon="📡",
    layout="wide",
)

st.title("OpenWrt Network Monitoring Dashboard")

st.caption(
    "Live network statistics collected from the OpenWrt QEMU router."
)

# -------------------------------------------------
# Sidebar
# -------------------------------------------------

st.sidebar.header("Monitoring Configuration")

selected_interface = st.sidebar.selectbox(
    "Select interface",
    INTERFACES,
    format_func=lambda name: (
        "LAN Bridge (br-lan)"
        if name == "br-lan"
        else "WAN (eth1)"
    ),
)

refresh_seconds = st.sidebar.slider(
    "Refresh interval (seconds)",
    min_value=1,
    max_value=10,
    value=2,
)

history_limit = st.sidebar.slider(
    "History samples",
    min_value=20,
    max_value=300,
    value=100,
)

st.sidebar.markdown("---")
st.sidebar.caption("SSH target: root@127.0.0.1:2222")

# -------------------------------------------------
# Session state
# -------------------------------------------------

if "previous_sample" not in st.session_state:
    st.session_state.previous_sample = None

if "history" not in st.session_state:
    st.session_state.history = []


def format_rate(value):
    if value is None:
        return "Waiting"

    return f"{value:.3f} Mbps"


def format_pps(value):
    if value is None:
        return "Waiting"

    return f"{value:.1f} PPS"


# -------------------------------------------------
# Live monitoring fragment
# -------------------------------------------------

@st.fragment(run_every=refresh_seconds)
def live_dashboard():

    try:
        sample_time = datetime.now().astimezone()
        counters = collect_counters()

    except Exception as error:
        st.error("Unable to collect OpenWrt statistics.")
        st.code(str(error))
        return

    previous_sample = st.session_state.previous_sample

    rates = None
    deltas = None

    if previous_sample is not None:

        elapsed = (
            sample_time - previous_sample["timestamp"]
        ).total_seconds()

        rates = calculate_rates(
            previous_sample["counters"],
            counters,
            elapsed,
        )

        deltas = calculate_deltas(
            previous_sample["counters"],
            counters,
        )

    # -------------------------------------------------
    # Build history record
    # -------------------------------------------------

    record = {"time": sample_time}

    for interface in INTERFACES:

        if rates is None:
            rx_mbps = None
            tx_mbps = None
            rx_pps = None
            tx_pps = None

        else:
            rx_mbps = rates[interface]["rx_mbps"]
            tx_mbps = rates[interface]["tx_mbps"]
            rx_pps = rates[interface]["rx_pps"]
            tx_pps = rates[interface]["tx_pps"]

        record[f"{interface}_rx_mbps"] = rx_mbps
        record[f"{interface}_tx_mbps"] = tx_mbps

        record[f"{interface}_rx_pps"] = rx_pps
        record[f"{interface}_tx_pps"] = tx_pps

    st.session_state.history.append(record)

    st.session_state.history = (
        st.session_state.history[-history_limit:]
    )

    st.session_state.previous_sample = {
        "timestamp": sample_time,
        "counters": counters,
    }

    st.caption(
        f"SSH collection successful | "
        f"Last sample: {sample_time.strftime('%H:%M:%S')}"
    )

    # -------------------------------------------------
    # Selected interface metrics
    # -------------------------------------------------

    interface_counters = counters[selected_interface]

    if rates is None:
        rx_rate = None
        tx_rate = None
        rx_pps = None
        tx_pps = None

    else:
        rx_rate = rates[selected_interface]["rx_mbps"]
        tx_rate = rates[selected_interface]["tx_mbps"]

        rx_pps = rates[selected_interface]["rx_pps"]
        tx_pps = rates[selected_interface]["tx_pps"]

    # Throughput and packet-rate cards

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "RX Throughput",
            format_rate(rx_rate),
        )

    with col2:
        st.metric(
            "TX Throughput",
            format_rate(tx_rate),
        )

    with col3:
        st.metric(
            "RX Packet Rate",
            format_pps(rx_pps),
        )

    with col4:
        st.metric(
            "TX Packet Rate",
            format_pps(tx_pps),
        )

    # -------------------------------------------------
    # Errors and drops
    # -------------------------------------------------

    st.subheader("Errors and Packet Drops")

    error_metrics = [
        "rx_errors",
        "tx_errors",
        "rx_dropped",
        "tx_dropped",
    ]

    columns = st.columns(4)

    for column, metric in zip(columns, error_metrics):

        total = interface_counters[metric]

        delta = (
            None if deltas is None
            else deltas[selected_interface][metric]
        )

        with column:
            st.metric(
                metric.replace("_", " ").upper(),
                total,
                delta=(
                    None if delta is None
                    else f"+{delta} since last sample"
                ),
                delta_color="inverse",
            )

    st.caption(
        "Counters are cumulative since interface startup. "
        "The delta indicates newly recorded errors or drops."
    )

    # -------------------------------------------------
    # Throughput graph
    # -------------------------------------------------

    history_df = pd.DataFrame(
        st.session_state.history
    ).set_index("time")

    st.subheader(
        f"Throughput — {selected_interface}"
    )

    rx_column = f"{selected_interface}_rx_mbps"
    tx_column = f"{selected_interface}_tx_mbps"

    throughput_df = history_df[
        [rx_column, tx_column]
    ].rename(
        columns={
            rx_column: "RX Mbps",
            tx_column: "TX Mbps",
        }
    )

    st.line_chart(
        throughput_df,
        height=300,
    )

    # -------------------------------------------------
    # Packet-rate graph
    # -------------------------------------------------

    st.subheader(
        f"Packet Rate — {selected_interface}"
    )

    rx_pps_column = f"{selected_interface}_rx_pps"
    tx_pps_column = f"{selected_interface}_tx_pps"

    packet_df = history_df[
        [rx_pps_column, tx_pps_column]
    ].rename(
        columns={
            rx_pps_column: "RX PPS",
            tx_pps_column: "TX PPS",
        }
    )

    st.line_chart(
        packet_df,
        height=280,
    )

    # -------------------------------------------------
    # Raw counters
    # -------------------------------------------------

    st.subheader("Interface Statistics")

    stats_df = pd.DataFrame.from_dict(
        counters,
        orient="index",
    )

    stats_df.index.name = "Interface"

    st.dataframe(
        stats_df,
        use_container_width=True,
    )


live_dashboard()

render_health_panel()
