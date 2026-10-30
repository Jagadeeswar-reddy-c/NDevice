# Moexa Board (v2)

P8S's own motherboard for Moexa, built around a bought SoC or compute module
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status (2026-10-30):** schematic draft 0 in KiCad 10, ERC clean:

- the SoC PCIe interface;
- two NVMe slots;
- the full 128-bit LPDDR5 memory system (four packages);
- the memory power rails.

The PCB placement draft has DRC clean and nothing routed. Not
fabrication-ready, and nothing is ordered.

**Design direction set by the user on 2026-10-30:** two SSDs, more RAM, and
everything Moexa does not use removed.

This is the v2 stream (late 2027). Moexa One (Q1 2027) uses the off-the-shelf
Radxa Orion O6N.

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
| Later | — | Moexa Link peer connector (ADR 0013) | Multi-device |

### More RAM: what it takes

- **Packages:** the O6N carries its memory in **four** 315-ball LPDDR5
  packages, U1701, U1702, U1801 and U1802 (sheets 14–15). Each package is
  x32 (two x16 channels) and serves one of the P1's four memory PHYs, which
  makes the 128-bit bus.
  - A 32 GB board is 4 × 8 GB. **64 GB is 4 × 16 GB** in the same footprint
    and routing, not more chips.
  - An earlier version of this file said two packages. That was wrong, and
    the sheet image corrected it.
  - Radxa's product brief lists the board with up to 64 GB, so 64 GB is a
    configuration the P1 vendor ecosystem already supports.
  - The 16 GB x32 315-ball part number is still to be chosen from a memory
    vendor's datasheet.
- **Bandwidth does not change:** 128 bits at the same speed. RAM size raises
  the cache hit rate, not the raw speed.
- **Above 64 GB is unknown.** Radxa's brief stops at 64 GB. The P1's maximum
  memory size has to come from CIX before anything larger is drawn.

### Keep or remove, sheet by sheet (from the O6N v1.11 index)

| O6N sheet | Block | v2 decision |
|---|---|---|
| 05, 14, 15 | LPDDR5 (4 x32 packages) | **Keep, 64 GB** (drawn) |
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

### Memory sheets (memory_a, memory_b)

The four P1 memory PHYs (U1 units 2–5) and the four x32 LPDDR5 packages
(U2–U5) are wired **exactly as the O6N**, including Radxa's byte-lane order.

- **Data files:**
  - [`lpddr5_315_ballout.csv`](data/lpddr5_315_ballout.csv): 303 pins of the
    package, as drawn on the O6N;
  - [`cix_p1_lpddr5_balls.csv`](data/cix_p1_lpddr5_balls.csv): 284 P1 memory
    pins;
  - [`o6n_lpddr5_wiring.csv`](data/o6n_lpddr5_wiring.csv): 296 package pin
    connections.
- **How they were read:** [`tools/extract_o6n_memory.py`](tools/extract_o6n_memory.py)
  takes word positions from the PDF (Poppler `pdftohtml -xml`) and
  regenerates all three files byte for byte.
- **Cross-checks** (the script refuses to write if any fails):
  - all four packages give the same pin-to-ball map;
  - every DRAM net appears exactly once on the P1;
  - all 268 P1 pin names agree with their net names;
  - **byte-lane swaps keep DQ, DMI, RDQS and WCK together:** on U1801 the
    two bytes are swapped as a whole.
- **Read from the rendered sheet** (pins drawn outside the pin tables):
  - DRAM RESET (H1) and ZQ (H15);
  - the 2SK3018 reset gate, with a 1 kΩ pull-up and 10 nF;
  - ZQ resistors, 240 Ω: to VDDQ on the DRAM and to ground on the P1;
  - the rail of each power group: VDD1 on `+MEM_1.8V_SUS`; VDD2H and VDD2L
    on `+SOC_VDDIO_MEM_SUS`; VDDQ on `+SOC_MEMQ_SUS`.
  - The P1's CKE pins are not connected, as on the O6N.
- **Net names:** O6N `<n>` and `[n]` become `_n`, because KiCad reads the
  brackets as bus syntax.
- **Not covered:** 12 of the 315 balls are not drawn on the O6N sheets. The
  package footprint and part number must come from the memory vendor's
  datasheet.
- **Tests** check every one of the 268 signals, DRAM ball to P1 ball,
  through KiCad's netlist, along with the rails and ZQ resistors.

### Power: memory rails (power_mem)

All three LPDDR5 rails come from one **SC6301DFHR**, transcribed part by
part from the O6N's sheet 40 (U119 there, U6 here). Read from the rendered
sheet:

| Output | From | Path | Rail |
|---|---|---|---|
| VDD2 buck | +12V_RUN (5 input capacitors) | SW → 1 µH 5 A → 5 × 22 µF + 100 nF; 0 Ω feedback to VDD2 | `+SOC_VDDIO_MEM_SUS` (VDD2H and VDD2L) |
| VDDQ buck | +3.3V_ALW (22 µF) | VDDQSW → 1 µH 5 A → 3 × 22 µF; 0 Ω feedback to VDDQ | `+SOC_MEMQ_SUS` |
| VDD1 | +1.8V_ALW (0 Ω, 22 µF) | VDD1 → 2 × 22 µF → 0 Ω | `+MEM_1.8V_SUS` |

- **Supporting parts:**
  - enable from `DDR_S3_PWREN` through 0 Ω, with a 1 MΩ pull-down, and tied
    to VDDQEN;
  - the 3V3 bias pin fed through 5.1 Ω with 2.2 µF;
  - power-good `PNB705_PG` pulled up with 100 kΩ;
  - MODE pull-down footprint left unpopulated, as on the O6N.
- **Output voltages** are set inside the SC6301. They need its datasheet,
  and none are claimed here.
- **Still to choose:** inductor part numbers and footprints, and the 22 µF
  capacitor size (0805 is our placeholder).
- **Tests** check, through KiCad's netlist, every SC6301 pin's path to its
  rail: inductor, feedback resistor, bootstrap capacitor, input and ground.

### Power tree (from the O6N sheet index; to confirm sheet by sheet when drawn)

| O6N sheet | Regulator(s) seen on the sheet | Rails named on the sheet | v2 |
|---|---|---|---|
| 42 | AONR21357 P-MOSFET | +12V_RUN (from the 12 V DC jack) | **Replace** with the USB-C PD input |
| 36 | TPS51285B dual buck | +5V_ALW, +3.3V_DS5 | Keep |
| 37 | SY83088 | +1.8V_ALW | Keep |
| 43 | JW7107S load switches | +3.3V_ALW / +3.3V_RUN / +1.8V_RUN / +5V_RUN | Keep |
| 39, 41 | JW5229, SY83088 | +0.75V_ALW, +0.86V_RUN, +0.75V_DDR | Keep |
| 34, 35 | AU4683 controller with power stages | CPU, DSU and GPU core rails, +0.75V_SOC | Keep (largest block) |
| 38 | TPS74601, ETA5060 LDOs | VDDIO12, VDDIO15, VDDA_OSC, +0.75V_AVDD_DP | Keep; drop the DP rail |
| 40 | SC6301 | memory rails | **Drawn** |
| 44 | discharge FETs | +3.3V_CAM, +5V_CAM, ... | Drop the camera rails |

**Design question for the USB-C input:** the O6N runs everything from a
12 V DC jack. USB PD's fixed voltages are 5, 9, 15 and 20 V; 12 V is
available only through PPS, which not every charger supports. So there are
two options:

- convert 20 V or 15 V down to a 12 V bus, which adds one buck converter;
- or pick regulators rated for a 20 V input.

The input ratings of the O6N's 12 V regulators need their datasheets before
we choose.

## PCB draft 0 (placement only)

[`tools/gen_pcb.py`](tools/gen_pcb.py) runs with KiCad's own Python and builds
`kicad/moexa_board.kicad_pcb` from the schematic netlist.

```
"C:/Program Files/KiCad/10.0/bin/python.exe" Moexa_Board/tools/gen_pcb.py
```

- **Board:** 130 × 100 mm outline and 10 copper layers (targets).
- **Mounting:** M3 corner holes.
- **SSDs:** two M.2 2280 sockets with card areas and M2 standoffs. The
  standoff position is approximate, to be checked against the TE socket
  drawing.
- **Other parts:** 57 placed in groups by schematic sheet. Every footprint is
  linked to its symbol, so KiCad's "Update PCB from schematic" keeps working.
- **Placeholders:** keep-out outlines for the P1 and the four LPDDR5
  packages, whose package drawings are not public.
- **Checks:** DRC shows 0 violations, and the only open items are the
  unrouted connections.
- **Routing waits on** the P1 and LPDDR5 footprints, the memory routing rules
  and the stack-up.

![PCB draft, top](kicad/moexa_board_top.png)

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
   - the rails that feed the memory PMIC: +3.3V_DS5, +5V_ALW (sheet 36),
     +1.8V_ALW (sheet 37), and the load switches (sheet 43);
   - the power input (USB-C PD; see the 12 V question above);
   - sequencing (sheet 33: DDR_S3_PWREN, PNB705_PG, VDD_DDRPHY_GATE);
   - the CPU core regulators (sheets 34–35);
   - memory decoupling (sheets 14–15 capacitor banks);
   - sideband level shifting;
   - USB-C device port;
   - 2.5 GbE;
   - debug UART.
3. **Choose the 16 GB x32 LPDDR5 part** and get its package drawing, then the
   P1 package drawing from CIX. Both are needed before routing.
4. **Decide the SoC** after Gate 1 measurements (22 Jan 2027).
