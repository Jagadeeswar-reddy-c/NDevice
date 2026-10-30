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

## Building (later, on Linux or through Docker)

`build/mkrootfs.sh` needs a Linux host with `mmdebstrap` and, on an x86
host, `qemu-user-static` with binfmt. On this Windows PC, Docker Desktop can
provide that (to be set up in week 1). It has not been run yet.

## Next steps

1. Week 1:
   - build the root filesystem in Docker;
   - measure its idle RAM in an arm64 VM (QEMU) as a first estimate.
2. When the board arrives:
   - flash the image;
   - measure idle RAM, boot time, and answer speed with each tuning on/off.
3. Phase 2:
   - read-only root with A/B update partitions;
   - USB-C gadget network (NCM) for the laptop link.
