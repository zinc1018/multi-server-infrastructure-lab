#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
set -C
python3 - <<'PY' > .env
import secrets
for key in ("DB_ADMIN_PASSWORD", "IMPORT_PASSWORD", "DASHBOARD_PASSWORD"):
    print(key + "=" + secrets.token_hex(24))
PY
