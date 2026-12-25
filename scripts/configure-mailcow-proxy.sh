#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mailcow=/opt/mailcow-dockerized
domain=vendor.jayalakshmi.in
gateway=$(docker network inspect mailcowdockerized_mailcow-network --format '{{range .IPAM.Config}}{{println .Gateway}}{{end}}' | grep -E '^[0-9]+\.' | head -n1)
[[ -n "$gateway" && -f "$mailcow/mailcow.conf" ]]
case "${1:-}" in
prepare)
  python3 - "$gateway" <<'PY'
import pathlib, sys, os, tempfile
p=pathlib.Path(".env")
lines=[l for l in p.read_text().splitlines() if not l.startswith(("BIND_ADDRESS=", "PORTAL_TRUST_PROXY="))]
lines += ["BIND_ADDRESS="+sys.argv[1], "PORTAL_TRUST_PROXY=1"]
fd,name=tempfile.mkstemp(dir=".",prefix=".env.tmp.")
with os.fdopen(fd,"w") as f:
    f.write("\n".join(lines)+"\n")
os.replace(name,p)
PY
  ;;
publish)
  port=$(sed -n 's/^PORT=//p' .env)
  port=${port:-3005}
  [[ "$port" =~ ^[0-9]+$ ]] && ((port >= 1 && port <= 65535))
  cd "$mailcow"
  umask 077
  file=data/conf/nginx/vendor.conf
  backup=$(mktemp -d /root/vendor-proxy.XXXXXXXX)
  cp -a mailcow.conf "$backup/"
  if [[ -f "$file" ]]; then cp -a "$file" "$backup/vendor.conf"; fi
  cat > "$file" <<EOF
server {
    listen 443 ssl;
    http2 on;
    server_name $domain;
    ssl_certificate /etc/ssl/mail/cert.pem;
    ssl_certificate_key /etc/ssl/mail/key.pem;
    client_max_body_size 100m;
    location / {
        proxy_pass http://$gateway:$port;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$remote_addr;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
    }
}
EOF
  if ! docker compose exec -T nginx-mailcow nginx -t; then
    if [[ -f "$backup/vendor.conf" ]]; then cp -a "$backup/vendor.conf" "$file"; else rm -f "$file"; fi
    exit 1
  fi
  docker compose exec -T nginx-mailcow nginx -s reload
  if ! grep '^ADDITIONAL_SAN=' mailcow.conf | cut -d= -f2- | tr ',' '\n' | grep -Fxq "$domain"; then
    grep -q '^ADDITIONAL_SAN=' mailcow.conf
    sed -i "/^ADDITIONAL_SAN=/s/$/,$domain/" mailcow.conf
    docker compose up -d --no-deps --force-recreate acme-mailcow
  fi
  for attempt in $(seq 1 60); do
    if openssl x509 -in data/assets/ssl/cert.pem -noout -ext subjectAltName | grep -Fq "DNS:$domain"; then
      docker compose exec -T nginx-mailcow nginx -s reload
      curl --fail --silent --show-error --max-time 10 --resolve "$domain:443:127.0.0.1" "https://$domain/health/"
      exit 0
    fi
    sleep 5
  done
  echo "Certificate pending; inspect Mailcow ACME logs and rerun update." >&2
  exit 1
  ;;
*) exit 2 ;;
esac
