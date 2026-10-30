# Moexa Board (v2)

P8S's own motherboard for Moexa, built around a bought SoC or compute module
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status:** requirements draft, 2026-10-30. No design work is committed and
nothing is ordered. This is the v2 stream (late 2027). Moexa One (Q1 2027)
uses the off-the-shelf Radxa Orion O6N.

## Why our own board

The Orion O6N is a general-purpose PC board, and an inference appliance
needs a different set of I/O. A board cannot make the SoC itself faster:
memory bandwidth and compute are set by the chip. It can:

- remove cost and power;
- add flash bandwidth and an accelerator;
- choose the SoC.

## Requirements v0 (targets)

| Area | Orion O6N today (Radxa brief v1.6) | Moexa Board target | Why |
|---|---|---|---|
| SoC | CIX P1 (CD8160) | CIX P1 for v2.0; re-evaluate Intel Panther Lake and AMD Strix Halo modules from measured results | Prompt reading and bandwidth are SoC limits ([market survey](../docs/reports/market-survey-2026-10.md)) |
| Memory | LPDDR5, 128-bit, 5000/6000 MT/s, up to 64 GB | Fastest bin offered (6000 MT/s or more), 32 or 64 GB | Bandwidth sets answer speed. 64 GB lifts the hit rate to about 0.99 (v2 analysis) |
| NVMe | 2 × M.2 M-key, PCIe Gen4 x4 | **4 × M.2 Gen4 x4** if the SoC's lanes allow (the CIX P1 has 16 PCIe Gen4 lanes, 2P; to confirm with CIX) | About 24 GB/s from flash instead of 12 |
| Accelerator | Top M.2 slot takes a card up to 160 TOPS (V1.20) | A dedicated M.2 or PCIe x4 slot that does not cost an SSD slot | Prompt reading |
| Laptop link | USB-C (USB 3.2 Gen 2 + DP Alt), 2 × 2.5 GbE | 1 × USB-C in device mode (USB networking), 1 × 2.5 GbE | One-cable laptop link |
| Power in | 12 V barrel, ≥ 60 W; ATX 4-pin | USB-C PD input (ADR 0012) | Common chargers |
| Remove | HDMI, DP, MIPI CSI ×2, M.2 B-key and SIM, M.2 E-key, 40-pin GPIO, extra USB-A | Keep only a debug UART and one USB-A for service | Cost, area, power |
| Cooling | 75 × 75 mm heatsink holes, PWM fan headers | Heatsink plus case airflow sized for SoC + 4 SSDs | Sustained reads heat the drives |
| Later | — | Moexa Link peer connector (ADR 0013) | Multi-device |

## Open questions

1. Does CIX sell the P1 to small OEMs, and is a reference design or a
   compute module (SoM) available? A module avoids LPDDR5 routing, the
   hardest part of the board.
2. **PCIe lane map:** how many Gen4 x4 ports the P1 exposes, and whether 4
   NVMe + 1 accelerator fit.
3. **USB device-mode support:** the CIX Linux patches were posted in Sept
   2026; does the target port support it in hardware?
4. **Power budget:** SoC (Radxa states about 55 W at full load) plus up to 4
   SSDs, within USB-C PD (240 W EPR available).

## Next steps

1. Ask Radxa and CIX about a P1 module or reference design. Contact only with
   the user's approval.
2. **Draw the block diagram and power tree** once the lane map is known.
3. **Decide the SoC** after Gate 1 measurements (22 Jan 2027).
