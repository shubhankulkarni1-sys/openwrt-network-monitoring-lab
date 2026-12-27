#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

exec qemu-system-x86_64 \
    -machine pc \
    -accel tcg \
    -m 256 \
    -smp 1 \
    -name alpine-client1 \
    -cdrom "$ROOT/images/alpine-virt-3.25.1-x86_64.iso" \
    -boot order=d \
    -netdev socket,id=lan,mcast=239.192.100.1:1234 \
    -device virtio-net-pci,netdev=lan,mac=52:54:00:12:34:20 \
    -object filter-dump,id=lan_capture,netdev=lan,file="$ROOT/captures/client1-lan.pcap" \
    -nographic
