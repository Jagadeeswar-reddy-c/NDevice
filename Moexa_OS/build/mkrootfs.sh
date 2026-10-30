#!/bin/sh
# Build the Moexa OS arm64 root filesystem (ADR 0016).
#
# Needs a Linux host with mmdebstrap; on x86 also qemu-user-static + binfmt,
# or Docker with arm64 emulation (see Moexa_OS/README.md, "Building").
# Usage: mkrootfs.sh OUTPUT.tar
set -eu

out=${1:?usage: mkrootfs.sh OUTPUT.tar}
here=$(cd "$(dirname "$0")" && pwd)
overlay="$here/../overlay"

# Strip comments and blank lines from the package list.
packages=$(grep -v '^[[:space:]]*#' "$here/packages.txt" | grep -v '^[[:space:]]*$' | paste -sd, -)

mmdebstrap \
  --architectures=arm64 \
  --variant=minbase \
  --include="$packages" \
  --customize-hook="sh '$here/install-overlay.sh' '$overlay' \"\$1\"" \
  --customize-hook='chroot "$1" useradd --system --home-dir /var/lib/moexa --shell /usr/sbin/nologin moexa' \
  --customize-hook='install -d -o 0 -g 0 -m 0755 "$1/opt/moexa/bin" "$1/etc/moexa"' \
  --customize-hook='chroot "$1" install -d -o moexa -g moexa -m 0750 /var/lib/moexa' \
  --customize-hook='chroot "$1" systemctl enable moexa-tune.service moexa-usb-gadget.service moexa-agent.service systemd-networkd.service systemd-resolved.service' \
  --customize-hook='chroot "$1" systemctl disable ssh.service || true' \
  trixie "$out" http://deb.debian.org/debian

echo "root filesystem written to $out"
