# Moexa OS

Moexa OS is a minimal, headless Linux image for the Moexa One (Radxa Orion
O6N, CIX P1). It does one job: run the Moexa inference engine as fast as the
hardware allows and serve it to a laptop. See
[ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md).

**Status:** design and first configuration, started 2026-10-30. Nothing here
has run on the board yet. Every figure below is a target or an assumption,
not a measurement.

## Design goals (targets)

| Goal | Target | Why |
|---|---|---|
| RAM used by the OS at idle | ≤ 400 MB (a desktop Debian is roughly 1–2 GB) | Every freed GB becomes expert cache. About +5% experts cached per 1.5 GB on the 32 GB board |
| Boot to API ready | ≤ 20 s, excluding model warm-up | Appliance feel |
| Background CPU at idle | near zero; no desktop, no indexers | Stable answer speed |
| Root filesystem | read-only, with A/B partitions for updates (phase 2) | Power-loss safety, safe updates |
| Network exposure | API on the USB-C or Ethernet link only; no password SSH | Private by default |

## Base

- **Distribution:** Debian 13 (trixie) arm64, built with `mmdebstrap` and
  `--variant=minbase`. Radxa documents Debian 13 for the O6N:
  https://docs.radxa.com/en/orion/o6n/other-os/debian13
- **Kernel and boot:** Radxa's O6N kernel and UEFI firmware at first. CIX P1
  support in mainline Linux is still arriving; USB device-mode patches were
  posted in Sept 2026.
- **No desktop, no display server, no swap.** If memory runs out, the engine
  shrinks its expert cache.

## Layout

```
Moexa_OS/
  build/
    packages.txt      package list for the image (minimal)
    mkrootfs.sh       builds an arm64 root filesystem with mmdebstrap
  overlay/            files copied onto the root filesystem
    etc/sysctl.d/90-moexa.conf
    etc/systemd/system/moexa-tune.service
    etc/systemd/system/moexa-engine.service
    etc/systemd/journald.conf.d/90-moexa.conf
    usr/local/sbin/moexa-tune
  tests/              host-side checks (run from the repo root with the test suite)
```

## Runtime tuning (applied by `moexa-tune` at boot)

The settings are set at boot so each one can be measured on and off on the
board; each is a hypothesis until measured.

- **CPU governor `performance`:** answer speed is memory-bound, so clock
  ramp-up delays add jitter.
- **NVMe scheduler `none`, small read-ahead:** the engine issues large direct
  reads (≥ 4 MB, `O_DIRECT`), so the kernel should not add queueing or
  read-ahead.
- **Transparent huge pages `madvise`:** the engine requests huge pages for
  its weight buffers (fewer TLB misses on GB-sized arrays). Compare with
  `always` on the board.
- **No swap, low dirty-page limits:** the weight files are read-only and logs
  are small.

## Building

`build/mkrootfs.sh` needs a Linux host with `mmdebstrap`. On an x86 host it
also needs arm64 emulation, which Docker Desktop provides. On this Windows PC:

```
docker run --rm --privileged --platform linux/arm64 -v "L:/NRAM:/work" -w /work debian:trixie \
  sh -c 'apt-get update && apt-get install -y mmdebstrap && sh Moexa_OS/build/mkrootfs.sh /work/.tools/moexa-os/rootfs.tar'
sh Moexa_OS/build/boot-check.sh .tools/moexa-os/rootfs.tar 60
```

(From Git Bash, set `MSYS_NO_PATHCONV=1` so paths such as `/run` are not
rewritten.)

`build/install-overlay.sh` installs the overlay root-owned, with directories
at 0755, files at 0644 and the tuning script at 0755. A plain copy from a
Windows checkout would carry 0777 permissions; systemd warned about this in
the first build.

### First build and boot check (2026-10-30, host PC, arm64 under QEMU emulation)

| Check | Result | Meaning |
|---|---|---|
| Build | Succeeded: 234 MB root filesystem tar, 5–14 min under emulation | The package list and hooks work |
| Root filesystem size | 239 MB | Minimal: no desktop |
| Kernel settings (`90-moexa.conf`) | Applied cleanly by hand (`systemd-sysctl`, rc 0) | No invalid keys |
| `moexa-tune` | Ran at boot with status 0. It skipped the CPU and NVMe settings the container lacks and set huge pages to `madvise` | Script logic works; its effect must be measured on the board |
| Units failing with 243/CREDENTIALS (journald, udevd, logind, resolved, tmpfiles, sysusers) | Expected under QEMU user emulation in a container | Not an image fault; recheck on the board |
| Memory at idle in the container | 43–47 MB (cgroup), with only systemd and dbus running | An **upper bound for these processes**, inflated by emulator overhead. It is not the board's idle RAM: journald, udevd and logind did not run here, and the kernel is excluded |

**Caveat found during the check:** an early version booted the image in a
privileged container without guards. `moexa-tune` and `systemd-sysctl` then
changed the Docker Desktop VM's own kernel settings (swappiness 0, huge pages
`madvise`, unprivileged BPF disabled). Restarting Docker Desktop resets them.
`boot-check.sh` now boots a throwaway copy with those steps disabled.

## Next steps

1. **Week 1:**
   - **Done 2026-10-30:** build the root filesystem in Docker and boot-check
     it.
   - **Next:** boot it in a full arm64 VM (QEMU system emulation with a
     kernel) to see journald, udevd and logind run, and to get a closer
     idle-RAM estimate.
2. When the board arrives:
   - flash the image;
   - measure idle RAM, boot time, and answer speed with each tuning on/off.
3. Phase 2:
   - read-only root with A/B update partitions;
   - USB-C gadget network (NCM) for the laptop link.
