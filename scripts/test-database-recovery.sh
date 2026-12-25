#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
command -v docker >/dev/null
command -v openssl >/dev/null
command -v sha256sum >/dev/null
docker info >/dev/null
work=$(mktemp -d)
token=$(openssl rand -hex 12)
source_id=""
restore_id=""
cleanup() {
  if [[ -n "$restore_id" ]]; then docker rm -fv "$restore_id" >/dev/null || true; fi
  if [[ -n "$source_id" ]]; then docker rm -fv "$source_id" >/dev/null || true; fi
  rm -f -- "$work/database.dump" "$work/SHA256SUMS" "$work/archive.list"
  rmdir -- "$work"
}
trap cleanup EXIT
export POSTGRES_PASSWORD
POSTGRES_PASSWORD=$(openssl rand -hex 32)
image=postgres:17-alpine
source_id=$(docker run -d --name "vendor-recovery-source-$token" --network none -e POSTGRES_PASSWORD -e POSTGRES_DB=drill "$image")
restore_id=$(docker run -d --name "vendor-recovery-target-$token" --network none -e POSTGRES_PASSWORD -e POSTGRES_DB=drill "$image")
unset POSTGRES_PASSWORD
wait_ready() {
  for ((i=0;i<60;i++)); do
    if docker exec "$1" pg_isready -h 127.0.0.1 -U postgres -d drill >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  echo "Disposable database failed readiness" >&2
  return 1
}
wait_ready "$source_id"
wait_ready "$restore_id"
docker exec "$source_id" psql -X -v ON_ERROR_STOP=1 -U postgres -d drill -c "CREATE TABLE recovery_probe(id integer PRIMARY KEY, label text NOT NULL); INSERT INTO recovery_probe VALUES (1,'vendor'),(2,'product'),(3,'allocation');"
docker exec "$source_id" pg_dump -Fc -U postgres -d drill > "$work/database.dump"
test -s "$work/database.dump"
docker exec -i "$restore_id" pg_restore --list < "$work/database.dump" > "$work/archive.list"
test -s "$work/archive.list"
(cd "$work" && sha256sum database.dump archive.list > SHA256SUMS && sha256sum -c SHA256SUMS)
docker exec -i "$restore_id" pg_restore --exit-on-error --no-owner --no-privileges -U postgres -d drill < "$work/database.dump"
query="SELECT id,label FROM recovery_probe ORDER BY id"
expected=$(docker exec "$source_id" psql -X -At -v ON_ERROR_STOP=1 -U postgres -d drill -c "$query")
actual=$(docker exec "$restore_id" psql -X -At -v ON_ERROR_STOP=1 -U postgres -d drill -c "$query")
[[ "$expected" == "$actual" && "$actual" == $'1|vendor\n2|product\n3|allocation' ]]
echo "PASS: isolated PostgreSQL archive, checksum, restore and record comparison."
