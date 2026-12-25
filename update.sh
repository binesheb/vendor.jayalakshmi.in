#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
for cmd in git docker flock sha256sum; do command -v "$cmd" >/dev/null; done
[[ -f .env && ! -L .env ]] || { echo "Installation required." >&2; exit 1; }
exec 9>.deployment.lock
flock -n 9 || { echo "Another deployment operation is running." >&2; exit 1; }
[[ "$(git branch --show-current)" == main ]] || exit 1
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || { echo "Tracked changes present." >&2; exit 1; }
compose=(docker compose -f docker-compose.yml -f compose.database.yml)
"${compose[@]}" config --quiet
previous=$(git rev-parse HEAD)
git fetch origin main
git merge-base --is-ancestor "$previous" origin/main || exit 1
target=$(git rev-parse origin/main)

read -r -p "Confirm maintenance window and external access blocked [BLOCKED]: " confirmation
[[ "$confirmation" == BLOCKED ]] || exit 1
backup=$(mktemp -d "${HOME}/vendor-portal-update.XXXXXXXX")
cp -- .env "$backup/.env"
printf '%s\n' "$previous" > "$backup/revision"
trap 'echo "Update failed. Backup: $backup. Keep external access blocked; inspect logs. No automatic database rollback." >&2' ERR
"${compose[@]}" up -d --wait --wait-timeout 120 db
"${compose[@]}" stop web
"${compose[@]}" exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$backup/database.dump"
test -s "$backup/database.dump"
"${compose[@]}" exec -T db pg_restore --list < "$backup/database.dump" > "$backup/archive.list"
test -s "$backup/archive.list"
(cd "$backup" && sha256sum .env revision database.dump archive.list > SHA256SUMS && sha256sum -c SHA256SUMS)
git merge --ff-only "$target"
# Keep public interfaces closed; allow an explicitly selected private LAN address.
read -r -p "Server IPv4 for direct access (blank keeps current binding): " lan_ip
if [[ -n "$lan_ip" ]]; then
  python3 - "$lan_ip" <<'PY'
import ipaddress, pathlib, subprocess, json, os, tempfile, sys
ip = ipaddress.IPv4Address(sys.argv[1])
if ip.is_unspecified or ip.is_multicast or ip.is_loopback:
    raise SystemExit("Select an assigned unicast server IPv4 address")
interfaces = json.loads(subprocess.check_output(["ip","-j","address","show"]))
if not any(a.get("local") == str(ip) for i in interfaces for a in i.get("addr_info", [])):
    raise SystemExit("Address is not assigned to this server")
p = pathlib.Path(".env")
lines = p.read_text().splitlines()
hosts = ["localhost","127.0.0.1","vendor.jayalakshmi.in"]
for line in lines:
    if line.startswith("DJANGO_ALLOWED_HOSTS="):
        hosts.extend(line.split("=",1)[1].strip("'\\\"").split(","))
hosts.append(str(ip))
lines = [l for l in lines if not l.startswith(("BIND_ADDRESS=","DJANGO_ALLOWED_HOSTS="))]
lines += ["BIND_ADDRESS="+str(ip), "DJANGO_ALLOWED_HOSTS="+",".join(dict.fromkeys(hosts))]
fd, name = tempfile.mkstemp(dir=".", prefix=".env.tmp.")
with os.fdopen(fd,"w") as out:
    out.write("\n".join(lines)+"\n")
os.replace(name,p)
PY
  echo "Direct HTTP access is for connectivity checks only; use HTTPS for credentials."
  export BIND_ADDRESS="$lan_ip"
  unset DJANGO_ALLOWED_HOSTS
fi
"${compose[@]}" config --quiet
"${compose[@]}" build web
"${compose[@]}" run --rm --no-deps web python manage.py check
# Existing PostgreSQL volumes retain their original role password.
# Check TCP authentication using the configured database credentials.
db_probe() {
  "${compose[@]}" run --rm --no-deps -T web python manage.py shell -c 'from django.db import connection; connection.ensure_connection()'
}
if ! db_probe; then
  echo "Database authentication failed; reconciling configured role after backup."
  "${compose[@]}" exec -T db sh -ec 'psql -X -w -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
\getenv role POSTGRES_USER
\getenv password POSTGRES_PASSWORD
ALTER ROLE :"role" PASSWORD :'password';
SQL
  db_probe
fi
"${compose[@]}" run --rm --no-deps web python manage.py migrate --noinput
"${compose[@]}" run --rm --no-deps web python manage.py migrate --check
# Bootstrap only if no accounts exist; never reset an existing account.
needs_admin=$("${compose[@]}" run --rm --no-deps -T web python manage.py shell -c 'from django.contrib.auth import get_user_model; print("EXISTS" if get_user_model().objects.exists() else "EMPTY")' | tail -n 1)
case "$needs_admin" in
  EXISTS) echo "Existing accounts preserved." ;;
  EMPTY)
    read -r -s -p "Initial administrator password: " INITIAL_ADMIN_PASSWORD
    printf '\n'
    [[ -n "$INITIAL_ADMIN_PASSWORD" ]] || exit 1
    export INITIAL_ADMIN_PASSWORD
    "${compose[@]}" run --rm --no-deps -T -e INITIAL_ADMIN_PASSWORD web python -m config.bootstrap_admin
    unset INITIAL_ADMIN_PASSWORD ;;
  *) echo "Unable to determine account state." >&2; exit 1 ;;
esac
"${compose[@]}" up -d --wait --wait-timeout 120
echo "Updated to $target. Backup: $backup"
echo "Verify application functionality before restoring external access."
