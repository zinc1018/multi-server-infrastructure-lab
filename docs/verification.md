# Original infrastructure verification · 19 December 2026

These historical checks predate the PostgreSQL dashboard and its new homepage. To reproduce the original version use [commit 03afd83](https://github.com/zinc1018/multi-server-infrastructure-lab/tree/03afd837e9b85a06b0f39dd6568631dc0532445f). These results come from the original lab session. The Windows browser checks were manually confirmed. Localhost addresses work only on the machine hosting the VMs.

| Test | Observation |
|---|---|
| Ubuntu to FreeBSD | 4/4 replies, average 0.428 ms |
| FreeBSD to Ubuntu | 4/4 replies, average 0.564 ms |
| FreeBSD jail identity | hostname web01, security.jail.jailed = 1 |
| Clone origin | zroot1/jails/templates/15.2-RELEASE@clean |
| Backend on Ubuntu | Both API routes returned HTTP 200 from Uvicorn |
| Direct request inside web01 | Both responses matched the expected JSON |
| NGINX via 192.168.50.10 | Both JSON responses and the HTML welcome page returned |
| Windows via localhost port 8081 | All three URLs succeeded in the browser |

The four-packet samples describe connectivity during the lab. They do not measure throughput or production availability.

## Storage before provisioning

![FreeBSD zpool list showing zroot1 online with 36.9 G free](screenshots/pool-status.png)

The initial pool check reported **ONLINE**. The 36.9 G free shown by `zpool list` describes pool space. The [dataset listing](screenshots/zfs-baseline.png) shows 35.8 G available to ZFS datasets. These figures measure different things and should not be subtracted to estimate jail size.

The screenshots are cropped excerpts from the original setup session. The [NAT settings](screenshots/virtualbox-nat.png) show the first adapter before the internal network was added. Browser results are documented from manual checks.

## Repeat the original checks

Use the linked historical checkout for all commands below. The current smoke test also requires the new dashboard and invoice endpoints.

From the repository root on Ubuntu, check the API directly.

```sh
python3 tests/smoke.py http://192.168.50.20:8000 --api-only
```

From FreeBSD as root, compare the jail's direct request with the proxied request.

```sh
jexec web01 fetch -qo - http://192.168.50.20:8000/api/health
fetch -qo - http://192.168.50.10/api/health
```

From Windows, run `py tests/smoke.py`. A failed request, wrong body or unexpected redirect produces a nonzero exit code.

## Isolate a failure

- If the backend fails locally, inspect `docker compose ps -a` and `docker compose logs --tail=30 backend` from the Ubuntu project directory. A previous exit code 255 had no recorded error and OOMKilled was false. The cause remains unknown.
- If the host succeeds and web01 fails, check `jexec web01 ifconfig`. In this lab em1 initially lacked the private address inside the jail. Direct API requests already worked. Adding the second address to web01.conf and restarting the jail made the private address visible inside web01.
- If direct API access works but proxy requests return 404, check the upstream URL. A trailing slash can remove the /api/ prefix.
- If only Windows fails, check the TCP 8081 forward to guest port 80. A TCP test alone cannot validate a response body.

## Optional recovery exercise

In a disposable lab, run `docker compose stop backend` in ubuntu/. Expect the static homepage to remain available while API calls fail. Run `docker compose start backend`, wait for Uvicorn startup and rerun all three checks. An earlier 502 was recorded with the original Docker proxy. This exercise has yet to be verified on the FreeBSD proxy.

To undo the proxy change, restore the saved configuration inside web01, then validate before reloading.

```sh
jexec web01 cp /usr/local/etc/nginx/nginx.conf.bak /usr/local/etc/nginx/nginx.conf
jexec web01 /usr/local/sbin/nginx -t && jexec web01 service nginx reload
```

## Selected terminal output

The following excerpts preserve the observed commands and response bodies. Prompts and transfer progress have been omitted. The first pair tests the private route directly from the jail. The second pair tests the same application through NGINX.

```console
$ jexec web01 fetch -o - http://192.168.50.20:8000/api/health
{"status":"healthy"}
$ jexec web01 fetch -o - http://192.168.50.20:8000/api/hello
{"message":"Hello from FastAPI!","service":"docker-lab"}

$ fetch -qo - http://192.168.50.10/api/health
{"status":"healthy"}
$ fetch -qo - http://192.168.50.10/api/hello
{"message":"Hello from FastAPI!","service":"docker-lab"}
$ fetch -qo - http://192.168.50.10/ | head
<!DOCTYPE html>
<html>
<head>
<title>Welcome to nginx!</title>
```

The Windows host confirmed a TCP listener before the browser checks.

```powershell
Test-NetConnection 127.0.0.1 -Port 8081
```

```text
RemoteAddress    : 127.0.0.1
RemotePort       : 8081
InterfaceAlias   : Loopback Pseudo-Interface 1
SourceAddress    : 127.0.0.1
TcpTestSucceeded : True
```

## Local smoke test and negative control

Against a standalone Uvicorn process, the API-only test passed both JSON checks. Running the full test against that same process failed on the homepage with HTTP 404, as expected. This verifies that an API-only deployment cannot pass the full proxy check.

## Docker build and proxy verification

[GitHub Actions run 1](https://github.com/zinc1018/multi-server-infrastructure-lab/actions/runs/50542102461/job/155952069523) built the reconstructed image and validated the NGINX configuration. The first readiness probe received a 502. Two seconds later, the retry succeeded and all three assertions passed. Starting a container does not guarantee its application is ready to accept requests. The script retries the initial probe for a bounded interval and checks each response body separately.

```text
PASS http://127.0.0.1:32768/api/health
PASS http://127.0.0.1:32768/api/hello
PASS http://127.0.0.1:32768/
```

Port 32768 was dynamically assigned on the CI runner. The Windows lab uses 8081.
