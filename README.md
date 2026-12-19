# Invoice review across FreeBSD and Ubuntu

[![Lab integration](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/workflows/ci.yml) · [MIT](LICENSE) · [Two-VM setup](docs/setup.md) · [Operations](docs/operations.md) · [Original lab evidence](docs/verification.md)

**Should an invoice for eight units pass when the warehouse has received six?** The review queue flags that discrepancy, shows the invoice alongside the purchase order and receipt, and keeps the original decision when a batch is replayed.

This independent accounts-payable lab extends a working FreeBSD reverse proxy and Ubuntu Docker deployment. All business records are synthetic. The application records matching results only. It cannot authorize payments or post journals.

![Invoice review with three exceptions and the six-unit receipt for INV-1042](docs/screenshots/invoice-review.png)

*Browser capture from the [Docker integration run](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/runs/50545365010) using the sample invoices.*

## Try it locally

From a fresh checkout with Docker Compose v2, Python 3, curl 7.71+ and a POSIX shell, run the following commands. The explicit Compose file selects the single-machine demo without the VM-specific address.

```sh
cd ubuntu
sh configure.sh
docker compose -f compose.yaml up -d --build web
curl -fsS --retry 10 --retry-delay 2 --retry-all-errors http://127.0.0.1:8080/api/health
python3 ../tests/smoke.py http://127.0.0.1:8080
```

Open [the review queue](http://127.0.0.1:8080). Select **Review** and search for **1045** to inspect a one-cent difference. The first launch initializes a PostgreSQL volume. Keep the generated local `.env` file for subsequent starts. Use `docker compose -f compose.yaml down` to stop without deleting records.

## What the sample demonstrates

| Invoice | Control | Expected outcome |
|---|---|---|
| INV-1042 | Eight units billed, six received | Review CAD 3,842.00 |
| INV-1043 | CAD 205.00 billed per unit against CAD 200.00 ordered | Review CAD 926.60 |
| INV-1045 | CAD 850.00 plus CAD 110.50 tax, declared CAD 960.51 | Review CAD 960.51 |
| INV-1041, INV-1044, INV-1046 | All checks pass | Matched CAD 5,819.50 |

The [six invoices](ubuntu/backend/sample.json) total **CAD 11,548.61**. Three require review, representing **CAD 5,729.11** in gross invoice value. This is the value awaiting review. No savings or losses are inferred.

## Deployment and trust boundaries

```mermaid
flowchart TD
    W["Windows browser · loopback 8081"] -->|"VirtualBox NAT"| N
    subgraph F["FreeBSD · ZFS clone web01"]
        N["NGINX · port 80"] -->|"/"| H["Static dashboard"]
    end
    N -->|"/api/ · private network"| A
    subgraph U["Ubuntu · Docker Compose"]
        A["FastAPI · 192.168.50.20:8000"] -->|"SELECT"| D[("PostgreSQL · named volume")]
        S["Synthetic batch"] --> I["Importer"]
        I -->|"Atomic decisions and events"| D
    end
```

The [Docker proxy](ubuntu/nginx.conf) resolves `backend` using Compose DNS. The [FreeBSD jail](freebsd/web01.conf) reaches the published private address through its second interface. The [proxy rule](freebsd/fastapi.conf) forwards the original URI so FastAPI receives the full path. The lab uses an internal HTTP network. Keep it isolated.

## Engineering decisions

- **Accounting precision.** [Matching](ubuntu/backend/matching.py) uses integer cents and exact quantities. The rule checks supplied tax in the total. It does not determine the correct tax rate. The reference model covers one line and one full receipt per order, in CAD.
- **Replay safety.** The [importer](ubuntu/backend/ingest.py) validates a batch before opening a transaction. A supplier and invoice number identify a record. The same payload records a replay. A changed payload records a conflict while retaining the original. A [unique index](ubuntu/backend/schema.sql) prevents two successful matches on one order.
- **Operational separation.** The dashboard role reads invoices and events. Imports run through a separate command. Process liveness and database readiness have different endpoints so an operator can distinguish an unavailable database from a stopped API.
- **Verification.** [Integration tests](tests/integration.sh) exercise both NGINX configurations in Linux containers, including the FreeBSD routing rules with paths and DNS adapted for CI. [Browser checks](tests/browser.py) cover filters, mobile width and a simulated outage. CI restores a PostgreSQL backup to a separate database and compares every order, invoice and event. The [earlier manual checks](docs/verification.md) cover the original VM deployment. The expanded application still needs a fresh two-VM acceptance run.

## Scope

This lab runs on a single physical host. It has no user authentication, TLS termination, independent failover, or compliance-grade audit storage. Anyone who can reach the API can read the synthetic worklist. See the [runbook](docs/operations.md) for recovery checks, backup instructions and the remaining production requirements.
