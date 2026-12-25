#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
command -v docker >/dev/null || { echo "Docker required" >&2; exit 1; }
docker compose version >/dev/null
docker info >/dev/null
command -v openssl >/dev/null || { echo "OpenSSL required" >&2; exit 1; }
command -v ss >/dev/null || { echo "ss required" >&2; exit 1; }
[[ ! -e .env ]] || { echo "Existing .env found; refusing to overwrite." >&2; exit 1; }
read -r -p "Host port [3005]: " port
port=${port:-3005}
[[ "$port" =~ ^[0-9]{1,5}$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )) || { echo "Invalid port" >&2; exit 1; }
port=$((10#$port))
if [[ -n "$(ss -H -ltn "sport = :$port")" ]]; then
  echo "Port $port already in use" >&2
  exit 1
fi
secret=$(openssl rand -hex 48)
(
  set -o noclobber
  printf 'PORT=%s\nBIND_ADDRESS=127.0.0.1\nDJANGO_SECRET_KEY=%s\nDJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,vendor.jayalakshmi.in\n' "$port" "$secret" > .env
)
unset secret
trap 'echo "Installation failed. Configuration retained; inspect docker compose logs before retrying." >&2' ERR
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
echo "Foundation preview available at http://127.0.0.1:$port"
echo "Use a local reverse proxy for external access. No vendor login or database yet."
