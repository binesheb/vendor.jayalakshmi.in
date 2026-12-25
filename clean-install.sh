#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v python3 >/dev/null || { echo "Python 3 required" >&2; exit 1; }
exec python3 scripts/clean-install.py
