# Verification record • 19 December 2026

These results come from the original lab session. The Windows browser checks were manually confirmed. Localhost addresses work only on the machine hosting the VMs.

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

## Repeat the checks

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
- If the host succeeds and web01 fails, check `jexec web01 ifconfig`. In this lab em1 initially lacked the private address inside the jail. Allowing both addresses in web01.conf and restarting the jail restored connectivity.
- If direct API access works but proxy requests return 404, check the upstream URL. A trailing slash can remove the /api/ prefix.
- If only Windows fails, check the TCP 8081 forward to guest port 80. A TCP test alone cannot validate a response body.

## Optional recovery exercise

In a disposable lab, run `docker compose stop backend` in ubuntu/. Expect the static homepage to remain available while API calls fail. Run `docker compose start backend`, wait for Uvicorn startup and rerun all three checks. An earlier 502 was recorded with the original Docker proxy. This exercise has yet to be verified on the FreeBSD proxy.

To undo the proxy change, restore the saved configuration inside web01, then validate before reloading.

```sh
jexec web01 cp /usr/local/etc/nginx/nginx.conf.bak /usr/local/etc/nginx/nginx.conf
jexec web01 /usr/local/sbin/nginx -t && jexec web01 service nginx reload
```
