#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
[[ -f .env && ! -L .env ]] || { echo "Existing installation configuration required." >&2; exit 1; }
command -v python3 >/dev/null
command -v flock >/dev/null
docker compose version >/dev/null
exec 9>.deployment.lock
flock -n 9 || { echo "Another deployment operation is running." >&2; exit 1; }
python3 scripts/configure-database.py
compose=(docker compose -f docker-compose.yml -f compose.database.yml)
"${compose[@]}" config --quiet
"${compose[@]}" up -d --wait --wait-timeout 120 db
"${compose[@]}" build web
"${compose[@]}" run --rm --no-deps -e PORTAL_ENABLE_ACCOUNTS=1 web python manage.py check
"${compose[@]}" run --rm --no-deps -e PORTAL_ENABLE_ACCOUNTS=1 web python manage.py migrate --noinput
"${compose[@]}" run --rm --no-deps -e PORTAL_ENABLE_ACCOUNTS=1 web python manage.py migrate --check
echo "Database migrations complete. Web service activation is a separate step."
