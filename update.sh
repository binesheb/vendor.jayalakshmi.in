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
# Bind independently of changing server addresses; retain hostname validation.
python3 - <<'PY'
import pathlib, os, tempfile
p = pathlib.Path(".env")
lines = p.read_text().splitlines()
lines = [l for l in lines if not l.startswith(("BIND_ADDRESS=", "DJANGO_ALLOWED_HOSTS="))]
lines += ["BIND_ADDRESS=0.0.0.0", "DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,vendor.jayalakshmi.in"]
fd, name = tempfile.mkstemp(dir=".", prefix=".env.tmp.")
with os.fdopen(fd,"w") as out:
    out.write("\n".join(lines)+"\n")
os.replace(name,p)
PY
export BIND_ADDRESS=0.0.0.0
unset DJANGO_ALLOWED_HOSTS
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
