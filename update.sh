#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
command -v git >/dev/null
command -v docker >/dev/null
command -v python3 >/dev/null
docker compose version >/dev/null
docker info >/dev/null
[[ -f .env && ! -L .env ]] || { echo "Run install.sh first." >&2; exit 1; }
[[ "$(git branch --show-current)" == main ]] || { echo "Expected main branch." >&2; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo "Working tree is not clean." >&2; exit 1; }
previous=$(git rev-parse HEAD)
git fetch origin main
git merge-base --is-ancestor "$previous" origin/main || { echo "Non-fast-forward update refused." >&2; exit 1; }
check_stateless() {
  docker compose config --format json | python3 -c 'import json,sys; c=json.load(sys.stdin); sys.exit(0 if set(c["services"])=={"web"} and not c.get("volumes") and not c["services"]["web"].get("volumes") else "Stateful deployment requires verified backup and restore")'
}
check_stateless
backup_dir=$(mktemp -d "${HOME}/vendor-portal-update.XXXXXXXX")
cp -- .env "$backup_dir/.env"
printf '%s\n' "$previous" > "$backup_dir/revision"
echo "Configuration backup and previous revision: $backup_dir"
trap 'echo "Update failed. Previous revision: $previous. Backup: $backup_dir. Inspect docker compose logs; no automatic rollback performed." >&2' ERR
git merge --ff-only origin/main
check_stateless
docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 120
echo "Update healthy at revision $(git rev-parse HEAD)"
