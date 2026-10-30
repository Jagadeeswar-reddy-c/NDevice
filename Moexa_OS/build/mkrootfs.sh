#!/bin/sh
# Build the Moexa OS arm64 root filesystem (ADR 0016).
#
# Needs a Linux host with mmdebstrap; on x86 also qemu-user-static + binfmt.
# Usage: mkrootfs.sh OUTPUT.tar
# Not yet run: see Moexa_OS/README.md, "Next steps".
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
  --customize-hook="cp -a '$overlay/.' \"\$1/\"" \
  --customize-hook='chmod 0755 "$1/usr/local/sbin/moexa-tune"' \
  --customize-hook='chroot "$1" useradd --system --home-dir /var/lib/moexa --shell /usr/sbin/nologin moexa' \
  --customize-hook='install -d -o 0 -g 0 -m 0755 "$1/opt/moexa/bin" "$1/etc/moexa"' \
  --customize-hook='chroot "$1" install -d -o moexa -g moexa -m 0750 /var/lib/moexa' \
  --customize-hook='chroot "$1" systemctl enable moexa-tune.service' \
  --customize-hook='chroot "$1" systemctl disable ssh.service || true' \
  trixie "$out" http://deb.debian.org/debian

echo "root filesystem written to $out"
