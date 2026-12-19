# Multi-server infrastructure lab

One Windows browser reaches two services through a single address. NGINX serves the homepage inside a FreeBSD jail and forwards API traffic to FastAPI on a separate Ubuntu VM. The two guests communicate through a VirtualBox internal network.

**[Build the lab](docs/setup.md) · [Review the test evidence](docs/verification.md) · [Run the smoke test](tests/smoke.py)**

```mermaid
flowchart TD
    W["Windows browser · 127.0.0.1:8081"] -->|NAT to port 80| N
    subgraph F["FreeBSD 15.2 · web01 jail"]
        N["NGINX"] -->|"/"| H["Static HTML"]
    end
    N -->|"/api/ via lab-network"| U
    subgraph L["Ubuntu · Docker Compose"]
        U["192.168.50.20:8000"] --> A["Uvicorn + FastAPI"]
    end
```

## What changed during the migration

The [original Docker proxy](ubuntu/nginx.conf) used Compose DNS to reach `backend:8000`. The [FreeBSD proxy](freebsd/fastapi.conf) runs outside that network. The [Compose override](ubuntu/compose.override.yaml) publishes the API on Ubuntu’s private interface. The jail can use both the NAT address and the FreeBSD private address. Omitting a trailing slash from the upstream URL preserves the API prefix.

The same ZFS snapshot can seed additional jails. At creation, the clone reported **0 B used and 379 M referenced**. Subsequent writes consume storage, and each writable clone needs its own updates.

## Verify the working path

Run from the Windows host with Python 3 and both VMs running.

```powershell
py tests/smoke.py
```

| Request | Expected response | Component exercised |
|---|---|---|
| `/` | Welcome to nginx! | Static site in web01 |
| `/api/health` | `{"status":"healthy"}` | Proxy and API process |
| `/api/hello` | `{"message":"Hello from FastAPI!","service":"docker-lab"}` | Full response contract |

The health endpoint returns a fixed response. It checks reachability without probing dependencies. This is a private HTTP lab on a single physical host. It has no TLS, authentication or failover.

## Reproduction notes

The configuration and API reflect the December 2026 lab transcript. The FreeBSD NGINX file omits commented examples. The Dockerfile, Python dependency pins and smoke test are new reproduction aids. The original image build recipe was unavailable. The [verification record](docs/verification.md) separates observed lab results from local tests.
