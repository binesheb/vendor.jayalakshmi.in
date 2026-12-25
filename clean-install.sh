#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
command -v docker >/dev/null
docker compose version >/dev/null
docker info >/dev/null
[[ -f .env && ! -L .env ]] || { echo "No regular .env found; use install.sh for first installation." >&2; exit 1; }
# This reset is intentionally restricted to the stateless foundation.
# Refuse future stateful deployments until backup and restore are implemented.
docker compose config --format json | python3 -c 'import json,sys; c=json.load(sys.stdin); assert set(c["services"])=={"web"} and not c.get("volumes") and not c["services"]["web"].get("volumes"), "Stateful or unexpected deployment; reset refused"'
echo "This will stop this Compose project and replace its .env configuration."
echo "No volumes, images or unrelated containers will be deleted."
read -r -p "Type CLEAN-INSTALL to continue: " confirmation
[[ "$confirmation" == "CLEAN-INSTALL" ]] || { echo "Cancelled."; exit 0; }
backup_dir=$(mktemp -d "${HOME}/vendor-portal-config-backup.XXXXXXXX")
cp -- .env "$backup_dir/.env"
chmod 600 "$backup_dir/.env"
echo "Configuration backup: $backup_dir/.env"
docker compose down
rm -- .env
exec bash install.sh
