# FreeBSD NGINX and Ubuntu FastAPI lab

[![Lab integration](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/workflows/ci.yml) · [MIT license](LICENSE)

I moved the reverse proxy out of a Docker Compose stack into a ZFS-backed FreeBSD jail. The FastAPI application stayed on Ubuntu. A single browser address now serves both the static homepage and the API.

**[Rebuild the lab](docs/setup.md) · [Inspect test evidence](docs/verification.md) · [Run the smoke test](tests/smoke.py)**

## Request path and network boundaries

```mermaid
flowchart TD
    subgraph W["Windows host · loopback only"]
        B["Browser on 127.0.0.1:8081"]
    end
    subgraph F["FreeBSD VM · web01 jail"]
        N["NGINX on port 80"] -->|"/"| H["Local HTML"]
        N -->|"/api/"| J["em1 · 192.168.50.10"]
    end
    subgraph U["Ubuntu VM · Docker bridge"]
        P["enp0s8 · 192.168.50.20:8000"] --> A["Uvicorn and FastAPI"]
    end
    B -->|"VirtualBox NAT to 10.0.2.15:80"| N
    J -->|"Internal network · lab-network"| P
```

| Boundary | Routing decision |
|---|---|
| Windows to guests | SSH uses separate loopback ports 2222 and 2223. Browser traffic enters through 8081. |
| FreeBSD host to jail | The jail shares the host network stack. Its IPv4 allowlist includes the NAT and internal addresses. |
| Ubuntu to container | Only the private IPv4 address publishes port 8000. Other guests on that internal network may reach it. |

## What changed during the migration

The [original Docker proxy](ubuntu/nginx.conf) used Compose DNS to reach `backend:8000`. The [FreeBSD proxy](freebsd/fastapi.conf) runs outside that network. The [Compose override](ubuntu/compose.override.yaml) publishes the API on Ubuntu’s private interface. The jail can use both the NAT address and the FreeBSD private address. Omitting a trailing slash from the upstream URL preserves the API prefix.

The same ZFS snapshot can seed additional jails. At creation, the clone reported **0 B used and 379 M referenced**. Subsequent writes consume storage, and each writable clone needs its own updates.

## Lab screenshots

These captures show the starting configuration. The [verification record](docs/verification.md) follows the request from the jail through NGINX to FastAPI.

| VirtualBox networking | FreeBSD storage |
|---|---|
| [![VirtualBox Adapter 1 attached to NAT](docs/screenshots/virtualbox-nat.png)](docs/screenshots/virtualbox-nat.png) | [![FreeBSD ZFS dataset list before jail provisioning](docs/screenshots/zfs-baseline.png)](docs/screenshots/zfs-baseline.png) |
| Adapter 1 carries the host port forwards. The second adapter was added later for VM traffic. | The original pool had 35.8 G available before the jail template and clone were created. |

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

## Automated verification

[GitHub Actions](.github/workflows/ci.yml) runs [the integration script](tests/integration.sh) on pushes to main and pull requests. It validates Compose, builds the API image and tests the three routes through an isolated NGINX container. The script translates FreeBSD file paths and replaces the VM address with Docker DNS for this test. VirtualBox forwarding, jail networking and ZFS remain manual checks.

To repeat the CI check locally, run `bash tests/integration.sh` on a Linux host with Docker Compose v2, Bash, curl and Python 3.

## Reproduction notes

The configuration and API reflect the December 2026 lab transcript. The FreeBSD NGINX file omits commented examples. The Dockerfile, Python dependency pins and smoke test are new reproduction aids. The original image build recipe was unavailable. The [verification record](docs/verification.md) separates observed lab results from local tests.
