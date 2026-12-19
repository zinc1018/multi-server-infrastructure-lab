"""Check the proxy or the API using only Python's standard library."""
import argparse
import json
from urllib.request import build_opener, ProxyHandler

parser = argparse.ArgumentParser()
parser.add_argument("base", nargs="?", default="http://127.0.0.1:8081")
parser.add_argument("--api-only", action="store_true")
args = parser.parse_args()
client = build_opener(ProxyHandler({}))
checks = {
    "/api/health": {"status": "healthy"},
    "/api/hello": {"message": "Hello from FastAPI!", "service": "docker-lab"},
}
if not args.api_only:
    checks["/"] = "Invoice review"
checks["/api/live"] = {"status": "alive"}
checks["/api/invoices"] = None
failed = False
for path, expected in checks.items():
    url = args.base.rstrip("/") + path
    try:
        with client.open(url, timeout=7) as response:
            data = response.read().decode()
            if response.status != 200 or response.url != url:
                raise ValueError("unexpected status or redirect")
            if path == "/api/invoices":
                rows = json.loads(data)
                if not rows or any(row["status"] not in ("Review", "Matched") for row in rows):
                    raise ValueError("invalid invoice worklist")
            elif path == "/":
                if expected not in data:
                    raise ValueError("missing welcome page")
            elif json.loads(data) != expected:
                raise ValueError("unexpected JSON")
        print("PASS", url)
    except (OSError, ValueError) as error:
        print("FAIL", url, error)
        failed = True
raise SystemExit(int(failed))
