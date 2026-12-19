# Rebuild the two-VM lab

Use fresh lab VMs with SSH configured. The commands assume VirtualBox on Windows, FreeBSD 15.2 amd64 with ZFS pool `zroot1`, and Ubuntu with NetworkManager, Docker Engine and Compose v2. Copy the repository to both guests. Use the same revision on each. Adapt device names and paths to your installation. Skip existing rules, datasets and files on an established lab.

## 1. Connect the guests

Set adapter 1 to NAT on both guests. With both VMs powered off, use PowerShell to add adapter 2 and the loopback forwards on a fresh setup.

```powershell
$VBox = "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
foreach ($vm in "freebsd-01","ubuntu24") {
    & $VBox modifyvm $vm --nic2 intnet --intnet2 "lab-network" --cableconnected2 on
}
& $VBox modifyvm freebsd-01 --natpf1 "FreeBSD-SSH,tcp,127.0.0.1,2222,,22"
& $VBox modifyvm freebsd-01 --natpf1 "FreeBSD-HTTP,tcp,127.0.0.1,8081,,80"
& $VBox modifyvm ubuntu24 --natpf1 "Ubuntu-SSH,tcp,127.0.0.1,2223,,22"
```

Boot both VMs. The separate NAT adapters can each use 10.0.2.15. Keep the default routes on NAT. Use the private links for cross-VM requests.

On FreeBSD as root, confirm the second adapter is em1.

```sh
ifconfig
sysrc ifconfig_em1="inet 192.168.50.10 netmask 255.255.255.0"
ifconfig em1 inet 192.168.50.10 netmask 255.255.255.0 up
```

On Ubuntu, check that the named profile belongs to enp0s8 before editing.

```sh
nmcli device status
sudo nmcli connection modify "Wired connection 1" connection.interface-name enp0s8 connection.autoconnect yes ipv4.method manual ipv4.addresses 192.168.50.20/24 ipv4.never-default yes ipv6.method disabled
sudo nmcli connection up "Wired connection 1"
ping -c 4 192.168.50.10
```

## 2. Start the Ubuntu backend

Run from `ubuntu/` on the Ubuntu VM. The default override publishes FastAPI only on 192.168.50.20. The backend starts PostgreSQL and a one-time import service as dependencies. Use a fresh project name to isolate this volume. Check that the previous backend has released port 8000 before switching. Keep its configuration for rollback.

```sh
# First setup only. Never replace an existing .env for an initialized volume.
sh configure.sh
docker compose -p invoice-lab config --quiet
docker compose -p invoice-lab up -d --build --wait backend
docker compose -p invoice-lab ps -a
python3 ../tests/smoke.py http://192.168.50.20:8000 --api-only
```

An importer exit status of zero is expected. Keep PostgreSQL internal. Only trusted lab hosts should be able to reach TCP 8000.

## 3. Prepare the ZFS clone

Run as root from the repository's `freebsd/` directory. These commands assume fresh datasets. Check the release and pool first. Stop on any failure, including a checksum mismatch. The manual update step applies to the archive-based userland.

```sh
ping -c 4 192.168.50.20
freebsd-version -ku
zpool list
zfs create -o mountpoint=/usr/local/jails zroot1/jails
zfs create zroot1/jails/templates
zfs create zroot1/jails/containers
zfs create zroot1/jails/downloads
zfs create zroot1/jails/templates/15.2-RELEASE
T=/usr/local/jails/templates/15.2-RELEASE
D=/usr/local/jails/downloads
URL=https://download.freebsd.org/releases/amd64/amd64/15.2-RELEASE
fetch -o "$D/base.txz" "$URL/base.txz"
fetch -o "$D/MANIFEST" "$URL/MANIFEST"
expected=$(awk '$1=="base.txz"{print $2}' "$D/MANIFEST")
test -n "$expected" && test "$(sha256 -q "$D/base.txz")" = "$expected" && tar -xf "$D/base.txz" -C "$T"
```

Confirm the template contains bin/sh before copying host DNS and time zone data. If the host uses UTC without a localtime file, skip that copy.

```sh
cp /etc/resolv.conf "$T/etc/"
if test -f /etc/localtime; then cp /etc/localtime "$T/etc/"; fi
freebsd-update -b "$T" --currently-running 15.2-RELEASE fetch install
```

After successful update or confirmation that no patches are available, create the clone. Retain the origin snapshot while the clone depends on it.

```sh
zfs snapshot zroot1/jails/templates/15.2-RELEASE@clean
zfs clone zroot1/jails/templates/15.2-RELEASE@clean zroot1/jails/containers/web01
zfs list -o name,used,refer,origin -r zroot1/jails
```

## 4. Start web01 and install NGINX

Confirm both host addresses match web01.conf. On a fresh host with no jail.conf, install the include below. On a configured host, merge the include once and preserve existing definitions.

```sh
mkdir -p /etc/jail.conf.d
cp web01.conf /etc/jail.conf.d/
test -e /etc/jail.conf || echo '.include "/etc/jail.conf.d/*.conf";' > /etc/jail.conf
sysrc jail_enable=YES
service jail start web01
jls
jexec web01 fetch -qo - http://192.168.50.20:8000/api/health
jexec web01 pkg install nginx
jexec web01 sysrc nginx_enable=YES
# Start here for an existing web01 jail with NGINX already installed.
# Run from the repository's freebsd/ directory.
J=/usr/local/jails/containers/web01
install -d "$J/usr/local/www/invoice-lab"
install -m 644 ../ubuntu/dashboard/* "$J/usr/local/www/invoice-lab/"
N="$J/usr/local/etc/nginx"
mkdir -p "$N/conf.d"
cp "$N/nginx.conf" "$N/nginx.conf.before-invoices"
if test -f "$N/conf.d/fastapi.conf"; then cp "$N/conf.d/fastapi.conf" "$N/fastapi.conf.before-invoices"; fi
cp fastapi.conf "$N/conf.d/"
cp nginx.conf "$N/"
jexec web01 /usr/local/sbin/nginx -t && {
    if jexec web01 service nginx status; then
        jexec web01 service nginx reload
    else
        jexec web01 service nginx start
    fi
}
```

On Windows run `py tests/smoke.py http://127.0.0.1:8081` from the checkout. Verify six rows on a clean seed, three review exceptions and a one-cent variance on INV-1045. See [operations](operations.md) for recovery. The expanded two-VM rollout is a deployment procedure awaiting validation on the guests.
