#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# Rebuild application containers without destroying persistent accounts or database.
if [[ -f .env ]]; then
  bash update.sh
else
  bash install.sh
fi
