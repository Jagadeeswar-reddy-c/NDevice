# ADR 0017: Plug and use, with a `moexa` command-line tool

**Date:** 2026-10-30.
**Status:** accepted (user direction). The design targets below are not yet
built on the device.

## Context

The user wants Moexa One to be plug and use, with a command-line interface
like the NVIDIA DGX Spark.

How DGX Spark does it, per NVIDIA's docs (1P):

- **Network appliance mode.** First-boot setup runs either on a monitor or in
  "network appliance" mode without a display:
  https://docs.nvidia.com/dgx/dgx-spark/first-boot.html
- **NVIDIA Sync.** The laptop installs NVIDIA Sync, a desktop app that finds
  the device by mDNS, hostname or IP and runs apps on it. Plain SSH is the
  alternative: https://build.nvidia.com/spark/connect-to-your-spark/overview.md
- **Wired setup.** NVIDIA advises plugging in Ethernet before setup.
- **Reported trouble (2P):** forum users report setup and connection
  problems and recommend a first boot with a monitor and keyboard:
  https://forums.developer.nvidia.com/t/dgx-spark-no-display-and-cannot-ssh-connect-to-it/348899

## Decision

Moexa One works with **one USB-C cable and no setup step**:

1. **Plug in.** The device enumerates as a USB network adapter (USB NCM
   gadget; CIX device-mode patches posted Sept 2026), with Ethernet as the
   fallback (ADR 0012).
   - The device hands the laptop an address on a fixed private link (target
     device address `10.77.0.1`) and announces itself as `moexa.local` (mDNS).
   - No monitor, keyboard or first-boot wizard.
2. **Ready to use.** Models come preinstalled on the SSDs, and the engine
   starts at boot (`moexa-engine.service`, Moexa OS).
3. **The `moexa` command** (`Moexa_CLI/`, Python standard library only, runs
   on Windows, macOS and Linux):
   - It finds the device by itself: `MOEXA_HOST`, then `moexa.local`, then
     `10.77.0.1`.
   - `moexa status`, `moexa models`, `moexa run "prompt"`, `moexa chat`.
   - `moexa url` prints the OpenAI-compatible address for other tools (chat
     apps, coding assistants).
4. **The device API** is OpenAI-compatible (`/v1/models`,
   `/v1/chat/completions`, `/health`, as in llama.cpp's server). A
   `/moexa/status` endpoint adds device details: model, memory, SSDs,
   temperature, tok/s.

## Consequences

- **Moexa OS work:** the USB gadget network, a small DHCP server on the link,
  mDNS (avahi or systemd-resolved), and the status endpoint.
- **CLI tests:** the CLI is tested against a local mock server and against
  llama.cpp's server on the host PC before the board arrives.
- **Security:** the API listens only on the USB and Ethernet link, and no
  password SSH is enabled (Moexa OS goals). A pairing or token step is open.
