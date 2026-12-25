#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
[[ -f .env && ! -L .env ]] || { echo "Installation configuration required." >&2; exit 1; }
command -v flock >/dev/null
exec 9>.deployment.lock
flock -n 9 || { echo "Another deployment operation is running." >&2; exit 1; }
compose=(docker compose -f docker-compose.yml -f compose.database.yml)
"${compose[@]}" run --rm --no-deps -e PORTAL_ENABLE_ACCOUNTS=1 web python manage.py migrate --check
read -r -p "Confirm public access is blocked [BLOCKED]: " confirmation
[[ "$confirmation" == BLOCKED ]] || exit 1
read -r -s -p "Initial administrator password: " INITIAL_ADMIN_PASSWORD
printf '\n'
[[ -n "$INITIAL_ADMIN_PASSWORD" ]] || { echo "Password required." >&2; exit 1; }
export INITIAL_ADMIN_PASSWORD
trap 'unset INITIAL_ADMIN_PASSWORD' EXIT
"${compose[@]}" run --rm --no-deps -e PORTAL_ENABLE_ACCOUNTS=1 -e INITIAL_ADMIN_PASSWORD web python -m config.bootstrap_admin
unset INITIAL_ADMIN_PASSWORD
echo "Initialization finished. Keep public access blocked until mandatory password replacement is verified."
