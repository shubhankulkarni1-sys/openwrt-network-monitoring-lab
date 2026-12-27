#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cd "$ROOT"

source .venv/bin/activate

python dashboard/diagnostics.py --interval "${1:-3}"
