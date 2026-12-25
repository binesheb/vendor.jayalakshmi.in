#!/usr/bin/env bash
set -Eeuo pipefail
echo "Clean installation is disabled for the stateful portal." >&2
echo "Existing configuration and database volumes must be preserved." >&2
echo "Use update.sh for upgrades; recovery requires a verified backup and restoration procedure." >&2
exit 1
