# Operating the invoice lab

Use only synthetic records. Run these commands in `ubuntu/` using the same project and credentials as the initial deployment. Define one of the following shell functions for this session.

For the local demonstration use

```sh
lab_compose() { docker compose -f compose.yaml "$@"; }
```

For the Ubuntu guest behind FreeBSD use

```sh
lab_compose() { docker compose -p invoice-lab "$@"; }
```

## Check service state

```sh
lab_compose config --quiet
lab_compose ps -a
lab_compose logs --tail=30 db import backend
```

An import that finished with exit code 0 is normal. Keep the generated .env private and backed up separately. Regenerating it will not update existing database passwords. Avoid sharing logs, rendered Compose settings or database dumps.

| Observation | Next check |
|---|---|
| /api/live returns 200 and /api/health returns 503 | Check database health, credentials, schema and importer logs. Pause imports. |
| Proxy returns 502 | Test FastAPI directly from the jail and check the Ubuntu backend binding and VM network. |
| API returns 200 but the page is blank | Inspect the browser console and confirm the dashboard assets and API came from the same commit. |
| Dashboard reports unavailable | Restore connectivity and select Refresh. An unavailable queue cannot establish a zero balance. |

On a disposable local stack, run `lab_compose stop db` and compare the two endpoints on localhost port 8080. Run `lab_compose start db`, wait for readiness and repeat the [smoke test](../README.md#try-it-locally). Confirm decisions and import counts survived. The [automated drill](../tests/integration.sh) uses a temporary Compose project and removes its own volume on exit.

## Replay a batch

```sh
lab_compose run --rm --no-deps import python ingest.py
lab_compose exec -T db psql -U labadmin -d lab -c 'SELECT outcome, count(*) FROM events GROUP BY outcome ORDER BY outcome'
```

On an untouched seed the importer reports six REPLAY events. The worklist stays at six invoices. For a different batch, copy [sample.json](../ubuntu/backend/sample.json) to batch.json in this directory and edit the synthetic values.

```sh
lab_compose run --rm --no-deps -v "$PWD/batch.json:/batch.json:ro" import python ingest.py /batch.json
```

- Supply 1–1,000 invoices in a JSON array with integer cents and positive whole quantities. Invalid input rejects the whole batch before writing.
- Valid documents with mismatches enter review. Compare the receipt, PO and declared amounts with the source documents. There is no tolerance for a one-cent difference.
- A changed payload for an existing supplier and invoice number leaves the original intact. Exit code 2 reports a committed conflict. Other valid rows in that batch also commit. Investigate the source before retrying. The event stores the key and outcome only. Retain the source batch separately for comparison.
- A successful match checks amounts and quantities only. Approval, corrections and ERP posting remain outside this lab.

## Back up and verify a restore

Pause imports. Use a fresh directory outside the checkout and a new database name. This drill uses the existing cluster roles. For a different cluster, provision the roles and privileges first. Stop on any error.

```sh
(
  set -eu
  umask 077
  backup_dir=$(mktemp -d "$HOME/invoice-backup.XXXXXXXX")
  echo "$backup_dir"
  lab_compose exec -T db pg_dump -U labadmin -Fc lab > "$backup_dir/lab.dump"
  target="verify_$(date +%Y%m%d%H%M%S)"
  lab_compose exec -T db createdb -U labadmin "$target"
  lab_compose exec -T db pg_restore -U labadmin --exit-on-error -d "$target" < "$backup_dir/lab.dump"
  for database in lab "$target"; do
    lab_compose exec -T db psql -U labadmin -d "$database" -XAt -v ON_ERROR_STOP=1 \
      -c 'SELECT * FROM purchase_orders ORDER BY po' \
      -c 'SELECT * FROM invoices ORDER BY supplier, number' \
      -c 'SELECT * FROM events ORDER BY id' > "$backup_dir/$database.rows"
  done
  cmp "$backup_dir/lab.rows" "$backup_dir/$target.rows"
  echo "Verified $target"
)
```

Keep the archive protected. This leaves the verification database and comparison files for inspection. A same-cluster drill does not cover loss of the VM or host.

## Roll back a VM rollout

Stop the new backend with `lab_compose stop backend`. Restart the previous stack from its original directory and project name. Verify its direct health endpoint. In the FreeBSD shell from [setup](setup.md), restore the saved configuration, then test before reloading.

```sh
J=/usr/local/jails/containers/web01
N="$J/usr/local/etc/nginx"
cp "$N/nginx.conf.before-invoices" "$N/nginx.conf"
if test -f "$N/fastapi.conf.before-invoices"; then
    cp "$N/fastapi.conf.before-invoices" "$N/conf.d/fastapi.conf"
else
    mv "$N/conf.d/fastapi.conf" "$N/fastapi.conf.inactive"
fi
jexec web01 /usr/local/sbin/nginx -t && jexec web01 service nginx reload
```

Repeat the previous release's browser checks. Preserve the new volume and its credentials for investigation. A configuration rollback does not reverse database changes.

## Before handling real invoices

Require authentication, role-based access and separate approval authority. Add TLS, network restrictions, managed secrets, immutable audit retention and privacy controls. Define tax rules, partial receipts, multiple lines, currency policy and a correction workflow with finance. Test migrations, pagination, rate limits and concurrent load. Set alert thresholds and recovery objectives, then validate encrypted off-host backups and independent failover.
