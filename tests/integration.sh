#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
stack=(docker compose --project-name "lab-check-$$" --project-directory "$work" --env-file "$work/.env" -f "$work/compose.yaml")
cleanup() {
    result=$?
    if (( result != 0 )); then "${stack[@]}" logs --tail=40 backend web || true; fi
    "${stack[@]}" down -v --remove-orphans --rmi local || true
    rm -rf "$work"
}
trap cleanup EXIT
cp -R ubuntu/{dashboard,backend,configure.sh,roles.sh,compose*.yaml,nginx.conf} "$work/"
sh "$work/configure.sh"
export LAB_PORT=0
"${stack[@]}" -f "$work/compose.override.yaml" config --quiet
# Use the actual jail server config with Alpine paths and Compose DNS.
sed -e 's|/usr/local/etc/nginx/|/etc/nginx/|g' \
    -e 's|/usr/local/www/nginx-dist|/usr/share/nginx/html|g' \
    -e 's|/usr/local/www/invoice-lab|/usr/share/nginx/html|g' \
    freebsd/nginx.conf > "$work/jail.conf"
sed 's/192\.168\.50\.20:8000/backend:8000/' freebsd/fastapi.conf > "$work/fastapi.conf"
cat > "$work/ci.yaml" <<'YAML'
services:
  web:
    volumes:
      - ./jail.conf:/etc/nginx/nginx.conf:ro
      - ./fastapi.conf:/etc/nginx/conf.d/fastapi.conf:ro
YAML
"${stack[@]}" up -d --build web
base="http://$("${stack[@]}" port web 80)"
curl -fsS --max-time 5 --retry 10 --retry-delay 2 --retry-all-errors "$base/api/health" >/dev/null
python3 tests/smoke.py "$base"
"${stack[@]}" exec -T backend python - -v < tests/test_matching.py || exit 1
"${stack[@]}" exec -T backend python - <<'PY'
from storage import connect
from psycopg.errors import InsufficientPrivilege
try:
    with connect() as db:
        db.execute("DELETE FROM invoices WHERE false")
except InsufficientPrivilege:
    print("PASS read-only role")
else:
    raise AssertionError("unexpected write permission")
PY
stack+=(-f "$work/ci.yaml")
"${stack[@]}" up -d --no-deps --force-recreate web
base="http://$("${stack[@]}" port web 80)"
curl -fsS --max-time 5 --retry 10 --retry-delay 2 --retry-all-errors "$base/api/health" >/dev/null
python3 tests/smoke.py "$base"
"${stack[@]}" exec -T web nginx -t
if [[ "${BROWSER_TEST:-0}" == 1 ]]; then python3 tests/browser.py "$base"; fi
"${stack[@]}" run --rm --no-deps -T import python - < tests/database.py
"${stack[@]}" stop db
test "$(curl -s -o /dev/null -w '%{http_code}' "$base/api/health")" = 503
curl -fsS "$base/api/live"
"${stack[@]}" start db
curl -fsS --retry 10 --retry-delay 2 --retry-all-errors "$base/api/health"
curl -fsS "$base/api/invoices" | python3 -c 'import json,sys; rows=json.load(sys.stdin); assert len(rows)==7 and sum(r["conflicts"] for r in rows)==1'
echo "PASS database outage, recovery and persisted decisions"
# Restore into an empty database within this disposable CI project.
dbexec=("${stack[@]}" exec -T db)
"${dbexec[@]}" createdb -U labadmin recovery_check
"${dbexec[@]}" pg_dump -U labadmin -Fc lab |
    "${dbexec[@]}" pg_restore -U labadmin --exit-on-error -d recovery_check
for database in lab recovery_check; do
    "${dbexec[@]}" psql -U labadmin -d "$database" -XAt -v ON_ERROR_STOP=1 \
        -c 'SELECT * FROM purchase_orders ORDER BY po' \
        -c 'SELECT * FROM invoices ORDER BY supplier, number' \
        -c 'SELECT * FROM events ORDER BY id' > "$work/$database.rows"
done
test -s "$work/lab.rows"
cmp "$work/lab.rows" "$work/recovery_check.rows"
echo "PASS restored orders, invoices and events match the source"
