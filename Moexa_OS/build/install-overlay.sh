#!/bin/sh
# Install the Moexa OS overlay into a root filesystem with explicit ownership
# and permissions (root-owned; directories 0755, files 0644, scripts 0755).
# A plain copy from a Windows checkout would carry its 0777 permissions.
# Usage: install-overlay.sh OVERLAY_DIR ROOTFS_DIR
set -eu

src=${1:?usage: install-overlay.sh OVERLAY_DIR ROOTFS_DIR}
dst=${2:?usage: install-overlay.sh OVERLAY_DIR ROOTFS_DIR}
cd "$src"

find . -mindepth 1 -type d | while IFS= read -r d; do
  install -d -m 0755 -o 0 -g 0 "$dst/$d"
done
find . -type f ! -path '*/__pycache__/*' | while IFS= read -r f; do
  install -m 0644 -o 0 -g 0 "$f" "$dst/$f"
done
chmod 0755 "$dst/usr/local/sbin/moexa-tune" "$dst/usr/local/sbin/moexa-usb-gadget"
