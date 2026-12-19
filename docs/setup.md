# Rebuild the two-VM lab

Use fresh lab VMs with SSH configured. The commands assume VirtualBox on Windows, FreeBSD 15.2 amd64 with ZFS pool `zroot1`, and Ubuntu with NetworkManager, Docker Engine and Compose v2. Copy the relevant directory from this repository to each VM. Adapt device names and paths to your installation. Skip existing rules, datasets and files on an established lab.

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

From the repository's `ubuntu/` directory on a fresh VM, run the following. Compose merges both YAML files. Leave the original web service stopped. If the original lab is running, avoid rebuilding over its image or reusing its container names.

```sh
docker compose config
docker compose up -d --build --no-deps backend
docker compose ps -a
curl -i http://192.168.50.20:8000/api/health
```

Allow TCP 8000 from the FreeBSD private address on the isolated network if required. Keep this unauthenticated service off public interfaces.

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
N=/usr/local/jails/containers/web01/usr/local/etc/nginx
mkdir -p "$N/conf.d"
cp -n "$N/nginx.conf" "$N/nginx.conf.bak"
cp fastapi.conf "$N/conf.d/"
cp nginx.conf "$N/"
jexec web01 /usr/local/sbin/nginx -t && jexec web01 service nginx start
```

For a running proxy use reload after validation. Run the smoke test from Windows. See [verification](verification.md) for fault isolation and recovery.
