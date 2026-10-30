# Moexa Board (v2)

P8S's own motherboard for Moexa, built around a bought SoC or compute module
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status:** schematic draft 0 (2026-10-30): the SoC PCIe interface and two
NVMe slots, in KiCad 10, ERC clean. Design direction set by the user on
2026-10-30: two SSDs, more RAM, and everything Moexa does not use removed. Not fabrication-ready, and nothing is
ordered. This is the v2 stream (late 2027). Moexa One (Q1 2027) uses the
off-the-shelf Radxa Orion O6N.

## Why our own board

The Orion O6N is a general-purpose PC board, and an inference appliance
needs a different set of I/O. A board cannot make the SoC itself faster:
memory bandwidth and compute are set by the chip. It can:

- remove cost and power;
- carry more RAM;
- choose the SoC.

## Requirements v0 (targets)

| Area | Orion O6N today (Radxa brief v1.6) | Moexa Board target | Why |
|---|---|---|---|
| SoC | CIX P1 (CD8160) | CIX P1 for v2.0; re-evaluate Intel Panther Lake and AMD Strix Halo modules from measured results | Prompt reading and bandwidth are SoC limits ([market survey](../docs/reports/market-survey-2026-10.md)) |
| Memory | LPDDR5, 128-bit, 5000/6000 MT/s, up to 64 GB; Moexa One uses 32 GB | **64 GB** at the fastest bin offered | More of the model stays in RAM. 64 GB lifts the expert-cache hit rate to about 0.99 (v2 analysis, simulation) |
| NVMe | 2 × M.2 M-key, PCIe Gen4 x4 | **2 × M.2 Gen4 x4**, same wiring as the O6N | Moexa stripes two SSDs; more slots add cost without a current use |
| Accelerator | Top M.2 slot takes a card up to 160 TOPS (V1.20) | None on v2.0. Free PCIe lanes are kept for one later | No measured benefit yet |
| Laptop link | USB-C (USB 3.2 Gen 2 + DP Alt), 2 × 2.5 GbE | 1 × USB-C in device mode (USB networking), 1 × 2.5 GbE | One-cable laptop link |
| Power in | 12 V barrel, ≥ 60 W; ATX 4-pin | USB-C PD input (ADR 0012) | Common chargers |
| Remove | HDMI, DP, MIPI CSI ×2, M.2 B-key and SIM, M.2 E-key, 40-pin GPIO, extra USB-A | See the keep/remove table below | Cost, area, power |
| Cooling | 75 × 75 mm heatsink holes, PWM fan headers | Heatsink plus case airflow sized for SoC + 2 SSDs | Sustained reads heat the drives |

### More RAM: what it takes

- **Packages:** the O6N carries its memory in two 315-ball LPDDR5 packages
  on a 128-bit bus (sheets 14–15). Going from 32 GB to 64 GB means two 32 GB
  packages in the **same footprint and routing**, not more chips.
  - Radxa's product brief lists the board with up to 64 GB, so 64 GB is a
    configuration the P1 vendor ecosystem already supports.
- **Bandwidth does not change:** 128 bits at the same speed. RAM size raises
  the cache hit rate, not the raw speed.
- **Above 64 GB is unknown.** Radxa's brief stops at 64 GB. The P1's maximum
  memory size has to come from CIX before anything larger is drawn.

### Keep or remove, sheet by sheet (from the O6N v1.11 index)

| O6N sheet | Block | v2 decision |
|---|---|---|
| 05, 14, 15 | LPDDR5 (2 packages) | **Keep, 64 GB** |
| 18 | M.2 NVMe slot (PCIE1 x4) | **Keep** (SSD0, drawn) |
| 24 | M.2 M-key slot (PCIE0 lanes 0–3) | **Keep** (SSD1, drawn) |
| 25 | USB-C with PD controller | **Keep and adapt:** power input plus device-mode data link to the laptop (ADR 0017) |
| 22 | 2.5 GbE #1 (PCIE3) | **Keep** |
| 13 | Debug UART | **Keep** |
| 32 | SPI NOR flash (firmware) | **Keep** |
| 27 | USB 3.0 | Keep one port for service |
| 30 | Fan connector | **Keep** |
| 45, 46 | Power button and LED, board ID | **Keep** |
| 33–44 | Power sequencing and regulators | **Keep and resize** for the smaller board |
| 06, 17, 21 | DP, DP4, DP-to-HDMI | Remove |
| 29 | MIPI cameras | Remove |
| 19 | M.2 Wi-Fi/BT (PCIE2) | Remove |
| 26 | M.2 B-key + SIM | Remove |
| 23 | 2.5 GbE #2 (PCIE4) | Remove |
| 16 | USB-to-UFS storage | Remove; the OS boots from NVMe |
| 20, 28 | 40-pin header, USB 2.0 header | Remove |
| 31 | TPM | Remove (optional later) |
| Later | — | Moexa Link peer connector (ADR 0013) | Multi-device |

## What the public Orion O6N schematic tells us

Radxa publishes the full Orion O6N schematic
([v1.11 PDF](https://dl.radxa.com/orion/o6n/docs/hw/radxa_orion_o6n_schematic_v1.11.pdf)).
It is a working reference for the CIX P1. Read from it (sheets 03, 04, 08):

- **PCIe controllers on the P1:** PCIE0 x8, PCIE1 x4, PCIE2 x2, PCIE3 x1,
  PCIE4 x1, which is 16 lanes, plus 5 reference clock outputs and 5 CLK_REQ
  inputs.
- **The O6N uses only 4 of PCIE0's 8 lanes.** Lanes 4–7 are marked
  not-connected (sheet 04), so the O6N leaves a quarter of the chip's PCIe
  unused.
- **O6N use of the rest:** PCIE1 x4 goes to the NVMe slot, PCIE0 lanes 0–3 to
  the M-key slot, PCIE2 x2 to Wi-Fi, and PCIE3 and PCIE4 to the two 2.5 GbE
  chips.
- **Board practice to copy:**
  - 220 nF AC-coupling capacitors on every SoC transmit lane;
  - reference clocks with a 33 Ω series resistor and 49.9 Ω to ground;
  - PHY calibration resistors (REXT) to ground;
  - 1.8 V to 3.3 V level shifting on the slot sideband signals.
- **USB-C power input:** the O6N already has one, with a CS32G051 PD
  controller (sheet 25).

All 83 P1 PCIe pin and ball numbers used here are in
[`data/cix_p1_pcie_balls.csv`](data/cix_p1_pcie_balls.csv). Each one is
cross-checked between the PDF's text layout and its content order, and a
sample is checked against the rendered sheet.

## Schematic draft 0 (KiCad)

Generated by [`tools/gen_kicad.py`](tools/gen_kicad.py) into
[`kicad/`](kicad/). Open `kicad/moexa_board.kicad_pro` in KiCad 10, or view
`kicad/moexa_board.pdf`. Edit the generator, not the generated files.

```
python Moexa_Board/tools/gen_kicad.py
kicad-cli sch erc moexa_board.kicad_sch      # in Moexa_Board/kicad: 0 errors, 0 warnings
python -m unittest tests.test_moexa_board    # lane-to-ball connectivity from the netlist
```

**Lane plan:**

| Slot | P1 lanes | Clock | Bandwidth (Gen4, computed) | Basis |
|---|---|---|---|---|
| J1 SSD0 | PCIE1 x4 | REFCLK1 | ≈ 7.9 GB/s | Same as the O6N NVMe slot |
| J2 SSD1 | PCIE0 lanes 0–3 | REFCLK0 | ≈ 7.9 GB/s | Same as the O6N M-key slot |
| 2.5 GbE | PCIE3 x1 | REFCLK3 | — | Sheet pending |
| Free | PCIE0 lanes 4–7, PCIE2 x2, PCIE4 x1 | REFCLK2, 4 | — | Left unconnected. Available for a third SSD or an accelerator later |

- **Flash bandwidth:** two x4 slots give about 15.8 GB/s of raw link
  bandwidth (computed).
  - Real SSDs deliver less than the link allows. Our expert reader measured
    2.4–2.6 GB/s on this PC's drive (Moexa_Engine read benchmark).
  - Per-drive speed on the board is measured at board bring-up.
- **Both slots copy wiring the O6N already ships,** so the slots carry no
  unconfirmed assumption.

**Drawn so far:**

- the P1 PCIe unit, with balls from the CSV;
- reference clock networks;
- REXT resistors;
- two M.2 M-key 2280 slots (TE 2x38 socket footprint), each with 220 nF
  coupling capacitors and 3.3 V decoupling.

**Marked not-connected in the draft, pending the next sheets:**

- PERST#, CLKREQ# and PEWAKE#, which need level shifting and a GPIO
  assignment. The O6N's GPIO-to-ball mapping is not readable from the PDF
  text, so no ball number is guessed;
- PCIE3 (ethernet, sheet pending) and the free lanes.

The power rails carry PWR_FLAGs until the power sheet exists. The P1 package
footprint is not public, so U1 has no footprint yet.

## Open questions

1. Does CIX sell the P1 to small OEMs, and is a reference design or a
   compute module (SoM) available? A module avoids LPDDR5 routing, the
   hardest part of the board.
2. **PCIe lane map:** answered from the O6N schematic: x8 + x4 + x2 + x1 + x1.
   Two SSDs need no split of PCIE0.
3. **Memory above 64 GB:** the P1's maximum memory size, from CIX.
4. **USB device-mode support:** the CIX Linux patches were posted in Sept
   2026; does the target port support it in hardware?
5. **Power budget:** SoC (Radxa states about 55 W at full load) plus 2 SSDs,
   within USB-C PD (240 W EPR available).

## Next steps

1. Ask Radxa and CIX about a P1 module or reference design. Contact only with
   the user's approval.
2. **Next sheets**, in the order of the keep list:
   - LPDDR5 at 64 GB (sheets 14–15 as the reference);
   - power input (USB-C PD, following the O6N's sheets 25 and 33–43);
   - sideband level shifting;
   - USB-C device port;
   - 2.5 GbE;
   - debug UART.
3. **Decide the SoC** after Gate 1 measurements (22 Jan 2027).
