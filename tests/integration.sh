#!/usr/bin/env bash
# Run from a disposable Linux Docker host. Never touch the live lab project.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd ubuntu && docker compose config --quiet)
work=$(mktemp -d)
project="lab-check-$$"
stack=(docker compose --project-name "$project" -f "$work/compose.yaml")
cleanup() {
    result=$?
    if (( result != 0 )); then "${stack[@]}" logs --tail=40 || true; fi
    "${stack[@]}" down --remove-orphans --rmi local || true
    rm -rf "$work"
}
trap cleanup EXIT
# Translate the FreeBSD package paths and the VM address for Alpine + Compose DNS.
sed -e 's|/usr/local/etc/nginx/|/etc/nginx/|g' \
    -e 's|/usr/local/www/nginx-dist|/usr/share/nginx/html|g' \
    -e 's|/usr/local/www/nginx|/usr/share/nginx/html|g' \
    freebsd/nginx.conf > "$work/nginx.conf"
sed 's/192\.168\.50\.20:8000/backend:8000/' freebsd/fastapi.conf > "$work/fastapi.conf"
cp -R ubuntu/backend "$work/backend"
cat > "$work/compose.yaml" <<'YAML'
services:
  backend:
    build: ./backend
  proxy:
    image: nginx:alpine
    depends_on: [backend]
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./fastapi.conf:/etc/nginx/conf.d/fastapi.conf:ro
    ports:
      - "127.0.0.1::80"
YAML
"${stack[@]}" up -d --build
"${stack[@]}" exec -T proxy nginx -t
base="http://$("${stack[@]}" port proxy 80)"
curl -fsS --max-time 5 --retry 8 --retry-delay 2 --retry-all-errors "$base/api/health" >/dev/null
python3 tests/smoke.py "$base"
