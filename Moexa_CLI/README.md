# Moexa CLI

`moexa` is the laptop-side command for a Moexa device: plug in the USB-C
cable, then use it. No app installer, no IP addresses, no first-boot wizard.
See [ADR 0017](../docs/decisions/0017-plug-and-use-cli.md).

**Status:** started 2026-10-30. Works against llama.cpp's OpenAI-compatible
server on the host PC. The device-side pieces it relies on (USB network,
`moexa.local`, `/moexa/status`) are not built yet.

## Commands

```
moexa status             device, model and health
moexa models             models on the device
moexa run "prompt"       one answer, streamed
moexa chat               interactive chat (empty line or /exit to quit)
moexa url                OpenAI-compatible base URL for other tools
```

- **Options:** `--host ADDRESS` and `--model ID`.
- **Discovery:** `--host`, then `$MOEXA_HOST`, then `moexa.local`, then
  `10.77.0.1` (the device's fixed USB-link address, ADR 0017).
- **Requirements:** Python 3.10+ standard library only.

## Compared with DGX Spark (per NVIDIA's docs; see ADR 0017)

| | DGX Spark | Moexa One (target) |
|---|---|---|
| Connection | Network: Ethernet or Wi-Fi; Ethernet advised for setup | One USB-C cable (USB network); Ethernet fallback |
| First boot | Setup on a monitor, or "network appliance" mode | None: models preinstalled, engine starts at boot |
| Laptop software | NVIDIA Sync desktop app, or SSH | `moexa` command; any OpenAI-compatible app via `moexa url` |

## Tested (2026-10-30, host PC)

- **Unit tests** (`tests/test_moexa_cli.py`): 8 tests against a mock device.
  They cover discovery, status with and without device details, models,
  streaming `run`, `chat` history, and the no-device error.
- **Live test:** run against `llama-server` with GPT-OSS-20B on
  `127.0.0.1:8080`.
  - `status`, `models`, `url`, `run` and a two-turn `chat` all worked.
  - The chat kept context: the second answer referred to the first.
- **Bug found live and fixed:** the model printed U+2011 (a non-breaking
  hyphen), and the Windows console's cp1252 encoding crashed the CLI. Output
  now uses UTF-8 and never fails on an unprintable character. A test covers
  this.

## Next

1. **Device-side status service** (`/moexa/status`): model, memory, SSDs,
   temperature and tok/s.
2. **Moexa OS:**
   - USB NCM gadget network with DHCP on `10.77.0.0/24`;
   - mDNS name `moexa.local`.
3. **Packaging:** `pip install`, or a single file for Windows, macOS and
   Linux. Possibly `moexa models pull` and `moexa update`.
4. **Access control:** pairing or a token, so only the owner's laptop can
   use the device.
