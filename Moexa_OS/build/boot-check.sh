#!/bin/sh
# Boot a Moexa OS root filesystem as a systemd container and report what runs (ADR 0016).
#
# Usage: boot-check.sh ROOTFS.tar [settle_seconds=60]
# Needs Docker with arm64 support (native, or QEMU emulation on x86).
#
# This is a userspace check only: the container shares the host kernel, so
# kernel memory and boot time are not representative. Under QEMU emulation,
# each process also carries the emulator's own memory, so the memory figure is
# an upper bound for the board, not a board measurement.
#
# systemd needs a privileged container here (unprivileged, it exits at once).
# Privileged mode let moexa-tune and sysctl change the Docker VM's own kernel
# settings (seen 2026-10-30), so the check boots a throwaway copy of the image
# with systemd-sysctl masked and every moexa-tune step disabled. Their effect
# must be checked on the board instead.
# Under QEMU user emulation, systemd units with credentials fail with
# 243/CREDENTIALS; that is an emulation limit, not an image fault.
set -eu

rootfs=${1:?usage: boot-check.sh ROOTFS.tar [settle_seconds]}
settle=${2:-60}
image=moexa-os:check
name=moexa-os-check

docker import --platform linux/arm64 "$rootfs" "$image" >/dev/null
# Throwaway copy that cannot change host kernel settings.
printf '%s\n' "FROM $image" \
  'RUN ln -sf /dev/null /etc/systemd/system/systemd-sysctl.service && printf "MOEXA_TUNE_GOVERNOR=0\nMOEXA_TUNE_NVME=0\nMOEXA_TUNE_THP=0\n" > /etc/default/moexa-tune' \
  | docker build -q --platform linux/arm64 -t "$image-safe" - >/dev/null
docker rm -f "$name" >/dev/null 2>&1 || true
docker run -d --name "$name" --platform linux/arm64 --privileged --cgroupns=private \
  --tmpfs /run --tmpfs /run/lock "$image-safe" /sbin/init >/dev/null
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT

echo "waiting ${settle}s for systemd to settle..."
sleep "$settle"

echo "== system state"
docker exec "$name" systemctl is-system-running || true
echo "== failed units"
docker exec "$name" systemctl --failed --no-legend || true
echo "== running services"
docker exec "$name" systemctl list-units --type=service --state=running --no-legend --plain | awk '{print $1}'
echo "== moexa-tune output"
docker exec "$name" journalctl -u moexa-tune.service --no-pager -o cat || true
echo "== processes (RSS KiB; includes QEMU overhead under emulation)"
# The minimal image has no ps; read VmRSS from /proc instead.
docker exec "$name" sh -c 'for s in /proc/[0-9]*/status; do
  awk "/^Name:/{n=\$2} /^VmRSS:/{r=\$2} END{if (r) print r, n}" "$s" 2>/dev/null
done' | sort -rn
echo "== container memory (cgroup; upper bound for the board under emulation)"
docker stats --no-stream --format '{{.MemUsage}}' "$name"
echo "== root filesystem size"
docker exec "$name" du -sxh / 2>/dev/null | tail -1
