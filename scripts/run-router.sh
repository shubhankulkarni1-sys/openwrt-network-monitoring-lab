#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

mkdir -p "$ROOT/captures"

rm -f "$ROOT/captures/router-lan.pcap"
rm -f "$ROOT/captures/router-wan.pcap"

exec qemu-system-x86_64 \
    -machine pc \
    -accel tcg \
    -m 512 \
    -smp 2 \
    -name openwrt-router \
    -drive file="$ROOT/images/openwrt-25.12.6-x86-64-generic-ext4-combined.img",format=raw,if=ide \
    -netdev socket,id=lan,mcast=239.192.100.1:1234 \
    -device virtio-net-pci,netdev=lan,mac=52:54:00:12:34:10 \
    -object filter-dump,id=lan_capture,netdev=lan,file="$ROOT/captures/router-lan.pcap" \
    -netdev user,id=wan,net=10.20.0.0/24,hostfwd=tcp:127.0.0.1:2222-:22 \
    -device virtio-net-pci,netdev=wan,mac=52:54:00:12:34:11 \
    -object filter-dump,id=wan_capture,netdev=wan,file="$ROOT/captures/router-wan.pcap" \
    -nographic
