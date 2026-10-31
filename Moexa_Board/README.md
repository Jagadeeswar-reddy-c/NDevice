# Moexa Board (v2)

P8S's own motherboard for Moexa, built around a bought SoC or compute module
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status (2026-10-31):** schematic draft 0 in KiCad 10, with a placed (not
routed) PCB. See [`STATUS.md`](STATUS.md) for what is done and what is blocked.

- **Schematic:** 24 sheets, 1,219 parts and 1,244 nets. 1,860 SoC balls are
  on nets: PCIe, LPDDR5, power, ground, USB, boot and GPIO.
- **Outside connectors:** a 12 V DC jack, USB-C 1 (laptop link, device mode)
  and USB-C 2 (spare host). A 5-pin debug header sits inside.
- **Power tree:** every Orion O6N regulator sheet behind +12V_RUN, recovered
  from the public PDF.
- **Peripherals:** two NVMe slots, the full 128-bit LPDDR5 memory (four
  packages), fan, key and status LED.

**Checks:**

- **ERC:** 0 violations, with no exceptions left.
- **PCB placement draft:** 160 × 150 mm, parts on the top side only, every
  footprinted part placed inside the outline. DRC shows 0 violations;
  nothing is routed.
- **BOM:** [`bom/`](bom/), made by `tools/export_bom.py`. Unfitted O6N parts
  are marked DNP.
- **Readiness:** not fabrication-ready, and nothing is ordered.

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
| Outside connectors | USB-C, 2 × 2.5 GbE, HDMI, DP, USB-A, SD, GPIO… | **Only three** (decided 2026-10-30): 12 V DC jack, USB-C 1 (laptop link, device mode), USB-C 2 (spare, host) | Plug and use; nothing else to wire |
| Power in | 12 V barrel, ≥ 60 W; ATX 4-pin | 12 V DC jack, as the O6N | Proven input; no USB-PD power stage needed |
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
| 25 | USB-C with PD controller | **Adapt:** data path kept for USB-C 1 (laptop, device mode); the PD MCU and VBUS source are not taken |
| 42 | 12 V DC jack | **Keep** (jack and soft-start switch; SATA power connector removed) |
| 22 | 2.5 GbE #1 (PCIE3) | Remove (no Ethernet on Moexa) |
| 13 | Debug UART | **Keep** |
| 32 | SPI NOR flash (firmware) | **Keep** |
| 27 | USB 3.0 | Remove; USB-C 2 is the spare port |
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
  coupling capacitors;
- slot power and sideband (PERST#, CLKREQ#, PEWAKE#), wired to the SSD
  sideband sheet below.

**Marked not-connected:** PCIE3, PCIE4 and the free lanes (no ethernet on
this board), plus SMBus, SUSCLK, LED, DEVSLP and PEDET on the slots.

The slot rails carry PWR_FLAGs because their regulators are drawn as generic
symbols. The P1 package footprint is not public, so U1 has no footprint yet.

### SSD sideband and slot power (O6N sheets 18 and 24)

Hand-transcribed into
[`data/power/m2_sideband.json`](data/power/m2_sideband.json) (36 parts).
Our J1 (SSD0, PCIE1) follows the O6N M.2 NVMe slot (sheet 18). Our J2 (SSD1,
PCIE0 lanes 0–3) follows the O6N M-key slot on the x8 lanes (sheet 24).

| Signal | SSD0 (J1) | SSD1 (J2) |
|---|---|---|
| Slot 3.3 V | +3.3V_RUN, 22 µF + 5 × 100 nF | +3.3V_MKEY: SY6282 switch from +3.3V_DS5, enabled by GPIO001 (ball Y7); 2 × 22 µF + 5 × 100 nF |
| PERST# | GPIO004 (T4) → RB751V40 → FDV301N, 10 kΩ to 3.3 V | GPIO002 (U8) → 0 Ω → FDV301N, 10 kΩ to 3.3 V |
| CLKREQ# | CLK_REQ1 (BK5) → FDV301N, 10 kΩ to 3.3 V | CLK_REQ0 (BJ4) → two FDV301N back to back, 10 kΩ to 3.3 V |
| PEWAKE# | test point only | 0 Ω to GPIO031 (N7), 10 kΩ to 1.8 V (shifter FET not fitted on the O6N) |

- The FET shifters are the usual NMOS type: gate on the 1.8 V rail, source
  on the SoC side, drain on the slot side.
- **Open:** the SY6282 current limit against the SSD's peak 3.3 V current,
  to be checked in the SY6282 and SSD datasheets.
- **Placement:** these parts are in the auxiliary zone for now; they belong
  next to the slots.
- **Tests:** slot rails; the switch input, output and enable GPIO; every
  PERST#/CLKREQ# path from SoC ball to slot pin with its 3.3 V pull-up; the
  SSD1 wake GPIO.

### Memory sheets (memory_a, memory_b)

The four P1 memory PHYs (U1 units 2–5) and the four x32 LPDDR5 packages
(U2–U5) are wired **exactly as the O6N**, including Radxa's byte-lane order.

- **Data files:**
  - [`lpddr5_315_ballout.csv`](data/lpddr5_315_ballout.csv): all 315 balls:
    303 as drawn on the O6N, plus 12 from the Micron data sheet;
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
- **Part (chosen 2026-10-31):** Micron MT62F4G32D8DV-026 WT:C, 16 GB per
  package, so 64 GB in total. See [`parts_selection.md`](parts_selection.md)
  for the sources and the byte-mode risk to confirm with CIX.
  - **Ball map:** Micron's Figure 12 agrees with the O6N on all 303 balls.
    The 12 balls the O6N does not draw (8 VDD2H, 3 VDDQ, 1 RFU) come from
    Micron. Before this, the 11 power balls were on no net.
  - **Footprint:** 315-ball LFBGA (package code DV), drawn from Micron's
    Figure 17. The 0.40 mm pads are our assumption.
  - **Placement:** the packages sit at the centres of their boxes beside the
    SoC.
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

### Power tree: complete

| Sheet | Contents | Parts | Source |
|---|---|---|---|
| 12 V DC input | DC jack → AONR21357 soft-start switch → `+12V_RUN` | 20 | O6N sheet 42 (read from the rendered sheet), SATA power left out |
| O6N 36 | TPS51285B dual buck: `+5V_ALW`, `+3.3V_DS5` | 65 | Recovered from the O6N PDF |
| O6N 37 | SY83088: `+1.8V_ALW` | 28 | Recovered |
| O6N 39 | JW5229: `+0.75V_ALW` | 15 | Recovered |
| O6N 41 | `+0.86V_RUN`, `+0.75V_DDR` | 52 | Recovered |
| O6N 38 | `+3.3V_LDO` and SoC LDOs (VDDIO12, VDDIO15, VDDA_OSC, AVDD_DP) | 70 | Recovered |
| O6N 43 | Load switches: `+3.3V_ALW` / `RUN` rails | 32 | Recovered |
| O6N 33 | Power sequencing | 41 | Recovered |
| O6N 35 | Two AU4683 multiphase controllers (CPU, DSU, GPU, SoC core rails) | 123 | Recovered |
| O6N 34 | Core power stages (AU4851 and others), inductors, output banks | 192 | Recovered |
| O6N 40 | SC6301 memory rails | 33 | Drawn by hand (above) |

**Left out on purpose:**

- **O6N 44 (rail discharge):** mostly camera rails; to revisit.
- **O6N 25 PD MCU and VBUS source:** USB-C 1 is a data-only device port.

#### Outside connectors (decided 2026-10-30)

**Three connectors only:** a 12 V DC jack, USB-C 1 for the laptop link,
and USB-C 2 as a spare. There is no Ethernet and no USB-A.

- **12 V jack:** O6N sheet 42 as drawn: input capacitors, then a P-MOSFET
  soft-start switch (AONR21357, gate RC switched by a 2N7002), then
  `+12V_RUN` with its output bank.
  - **Footprint:** Wuerth 694108106102 (5.5 × 2.5 mm). Its pad numbering
    still has to be checked against the O6N symbol's P/G pins.
- **USB-C 1 (laptop, device mode):** the O6N USB0 data path (above).
  - **CC lines:** 5.1 kΩ Rd to ground, the standard Type-C sink marking, in
    place of the O6N PD MCU.
  - **VBUS:** only sensed, with the O6N divider values (5 V from the laptop);
    the board is powered by the jack.
- **USB-C 2 (spare, host):** SoC USB1, which has the same two-lane Type-C
  structure as USB0, so no switch is needed.
  - **Data path:** the same parts as USB-C 1 — 220 nF per lane, ESD,
    common-mode choke, and RTRIM/REXT as the O6N (R1739, R1674).
  - **Power out:** 5 V VBUS from an SY6282 switch on `+5V_ALW`, the O6N's
    own VBUS-switch part. CC carries 56 kΩ Rp to 5 V, advertising default
    USB power.
  - **Known simplification:** VBUS is on whenever the board is on.
    Type-C-correct attach detection (a TUSB320-class part) is a follow-up.
- **Removed with this decision:** the USB-PD sink (TPS25730D), the 20 → 12 V
  buck (LM61495), its VBUS TVS and Schottky, and the 2.5 GbE port. The
  earlier USB-PD design stays in git history.
- **Internal debug header:** kept. It is not an outside port.

#### How the O6N power sheets were recovered

Radxa's PDF stores the schematic as colored vector drawing, with each element
in its own color:

| Element | Color |
|---|---|
| Wires | Purple |
| Pins and power symbols | Red |
| Part bodies | Blue |
| Junction dots | Magenta |

[`tools/o6n_netlist.py`](tools/o6n_netlist.py) rebuilds connectivity from
that geometry (`pdftocairo -svg`). It reads the text from Poppler
(`pdftohtml -xml`, plus `pdftotext -bbox` for rotated text). Rules learned
while checking against the rendered sheets:

- **Ground symbols:** stacked bars, horizontal or rotated, connect where a
  wire ends on them.
- **Crossings:** a symbol drawn across a wire is **not** a connection.
- **Named grounds stay separate:** `VR1_AGND` and `VR2_AGND` each join GND
  through their own 0 Ω.
- **Ports:** take their names from the text beside the arrow box.
- **Diodes:** cathode is found from the triangle apex.
- **MOSFET gates:** arrow-shaped leads count as one pin.

**Spot checks against the rendered sheets:**

| Sheet | Matched |
|---|---|
| 36 | TPS51285B, all 21 pins |
| 37 | SY83088 |
| 41 | MOSFET gate |
| 34 | One power stage |
| 35 | Controller PWM path through R224 |

The resulting netlists are in `data/power/o6n_sheetNN.json`; each part keeps
its O6N reference as `Source_Ref`.

**Not fully read:**

- about 10 part values (marked `?`);
- some rotated pin names on large ICs.

Connectivity does not depend on either.

**Electrolytic polarity:** not transcribed (C_Small is used).

### Audit (2026-10-30)

**Wiring:** every net was checked from KiCad's netlist.

- **Two-pin parts:** none has both ends on one net, and none has an open end.
- **Rails:** every rail has a source:
  - a regulator, a switch, or a 0 Ω from another rail;
  - `+3.3V_CORE` comes from `+3.3V_ALW` through a 0 Ω, as on the O6N.
- **Nets made only of passive parts (53):** checked; all are legitimate:
  - feedback dividers with remote-sense 0 Ω/10 Ω options;
  - configuration straps;
  - RC snubbers and filters;
  - pull-ups to signals on sheets not drawn yet.
- **Label `+0.75V_ALW_+VDDA_OSC_S5_PWRGD`:** confirmed as a real O6N label
  on sheets 33 and 39.
- **Open wiring:**
  - the USB D± pins reach only the connector, because the SoC USB sheet is
    not drawn;
  - the SoC's own power pins are not drawn;
  - the 14 single-pin signals in `EXTERNAL_NETS`.

**Placement:** the USB-C connector, the PD controller and the whole power tree
are staged off the board. The USB-C connector has to sit on a board edge, with
the PD controller, TVS and buck next to it.

- **Footprinted parts:** courtyards total about 2,900 mm².
- **Still without footprints:** 17 core inductors (high current), 8 power
  stages, the SoC and 4 LPDDR5 packages.
- **Fit:** the 130 × 100 mm (13,000 mm²) single-sided outline is likely too
  tight. Floorplan and board size are the next decision.

### SoC power and ground (O6N sheets 10–12)

The SoC's 1,231 power and ground balls are recovered with the same tool and
added to U1 as units 6–12. The checks:

- every ball has a number;
- no ball repeats;
- none collides with the 367 PCIe and LPDDR5 balls already in the design.

**Two kinds of names found on these sheets:**

- **Rails drawn with two power symbols are one net:**
  - `VDDA_PLL` = `+1.8V_RUN`;
  - `VDDA_DOD` = `+0.75V_SOC`;
  - `VDDA_PVT` = `+VDDA_OSC_S5`;
  - and others; the generator merges every multi-name net under one name.
- **Analog grounds `VSSA0`–`VSSA6_GND`:** the O6N draws them as separately
  named power symbols.
  - **Our choice:** they join the main GND, the usual single-ground-plane
    practice.
  - **To confirm** with the CIX P1 hardware design guide.

**Check:** every SoC supply net has a source (a regulator, switch, inductor
or filter).

### USB-C data path (device mode)

USB0 is the SoC port behind the USB-C connector. Its path is copied from O6N
sheets 09 and 25:

- **SuperSpeed lanes:** one 220 nF capacitor per lane:
  - TX1± ↔ TXA, RX1± ↔ RXA;
  - TX2± ↔ TXB, RX2± ↔ RXB;
  - the SoC handles cable orientation.
- **ESD protection:** ESDL2012MX4T5G on every SuperSpeed line, MESD5V0UF06B
  on D±.
- **USB 2:** an MCZ1210AH900L2 common-mode choke on D±.
- **Calibration resistors:** 499 Ω (HS RTRIM) and 6.04 kΩ (SS REXT).
- **SoC USB unit:** 104 balls added to U1 as unit 13. USB1–9 are unused on
  Moexa.
- **VBUS detect (adapted):** the O6N divider (3.4 kΩ, 6.8 V Zener clamp,
  16.5 kΩ / 10 kΩ) is sized for a 5 V port. Moexa's VBUS is 20 V, so the
  series resistor is 30.1 kΩ:
  - at 20 V the clamped node gives 1.70 V on USB0_VBUS, about what the O6N
    gives at 5 V;
  - at 5 V, before the PD contract, it gives 1.15 V;
  - the SoC's threshold is not public; confirm with CIX.
- **Extractor fix found here:** two port arrows drawn touching (a
  differential pair) had joined their wires. Symbols now connect only where
  a wire or pin ends. All other sheets were re-checked and are unchanged.
- **Test:** traces every lane connector pin → capacitor or choke → SoC
  ball, and checks the ESD diode on each.

### SoC boot: clocks, reset, straps, SPI flash, debug UART

Built from O6N sheets 07, 08, 13, 32 and 46, and curated:

- **Clocks:** both 24 MHz crystals (X1, X5), with 18 pF load capacitors and
  1 MΩ positions that the O6N leaves unpopulated.
- **Straps:** STRAP[1:0] pulled to 00 with 10 kΩ to ground, as the O6N. The
  O6N table says 00/01 = boot ROM.
- **Resets and control:**
  - reset, power-good and power-button pull-ups and links;
  - JTAG pull-ups and test pads;
  - I2C pull-ups.
- **SPI NOR flash** (W25Q64JW, 1.8 V) on the SoC QSPI through 0 Ω links,
  with 10 kΩ pull-ups on CS#, WP# and HOLD#.
- **Debug UARTs:** PI4ULS3V304A 1.8 → 3.3 V shifters with 100 Ω series
  resistors.
  - **Our addition:** a 5-pin header (GND, UART2 TX/RX for the UEFI console,
    UART3 TX/RX).
  - The CSU UARTs 4 and 5 go to test pads.
- **PMIC I2C:** the O6N fits 0 Ω links from the SoC PM I2C to the VCORE
  controllers, with 2.2 kΩ pull-ups to `+1.8V_RUN`. Its FDV301N level
  shifters and 3.3 V pull-ups are not populated, so they are not taken.
- **SoC units:**
  - U160E is added as unit 14 and U160F as unit 15;
  - the PCIe reference-clock and CLK_REQ balls that U160F repeats stay in
    unit 1;
  - SoC pins whose O6N net reaches nothing on Moexa stay unconnected: the
    cameras, Wi-Fi, audio, TPM and RTC.
- **Not taken:**
  - the RTC (HYM8563), so `+3.3V_LDO` now has no load, which is the one ERC
    warning left;
  - the TPM;
  - the CLK_REQ pull-ups and the duplicate PCIe clock network, which are
    already on the SoC PCIe sheet;
  - the board-ID EEPROM and ID straps.
- **Transcription fixes made here:**
  - crystal X1 was missing;
  - X5 and C1504 values;
  - the sheet-13 decoupling grounds;
  - merged test pads;
  - the SPI flash sheet, read by hand.
- **Extractor fixes found here:** neither changed any earlier sheet.
  - Only sideways text labels a vertical wire.
  - Stacked off-page chevrons are split into separate symbols.
  - Port names must sit on their own line.
  - Multi-name nets are joined with `||`, because real O6N labels contain
    `/`.
- **Tests:**
  - QSPI from SoC ball through 0 Ω to the flash pin;
  - both crystals on the XTAL balls with their load capacitors;
  - straps to ground;
  - debug header pinout.
- **Placement:** the board grew to 160 × 140 mm for these parts. Crystals
  and flash wait in a bottom strip until the SoC footprint exists; crystals
  must then sit next to the XTAL balls.

### Fan, power key and status LED (O6N sheets 30 and 45)

Hand-transcribed from the rendered O6N sheets into
[`data/power/fan_key_led.json`](data/power/fan_key_led.json) (36 parts).

- **Fan:** a 4-pin 2.54 mm header (CON21) on +12V_RUN.
  - PWM: SoC `FAN_OUT0` (U160F, 1.8 V) → SN74LVC1T45 level shifter
    (DIR to ground, B → A) → 120 Ω → header pin 1.
  - Tach: header pin 2 → 0 Ω → SoC `FAN_TACH0`, pulled up to 1.8 V by 4.7 kΩ.
  - The O6N's unfitted 2SK3018 tach shifter is not taken.
- **Power key:** SW1 (TS-018B) → 10 Ω → `PWRBTN_L`, with 100 nF to ground.
- **Auto power-on:** while `RSM_RST_L` is low, Q15 is off. Q14's gate then
  charges through 24.3 kΩ + 24.3 kΩ / 100 nF from +3.3V_DS5, and Q14 pulls
  `PWRBTN_L` low, as if the key were pressed. So the board turns on when
  12 V is applied (O6N behaviour).
- **Status LED:** a common-anode RGB LED (D28) on +3.3V_ALW. Each cathode is
  switched by an NTK3043N driven from a SoC GPIO (U160E balls, positions read
  from O6N sheet 07):

  | Colour | Resistor | SoC signal | Ball |
  |---|---|---|---|
  | Green | 4.7 kΩ | `PWR_LED_EN` | AA3 |
  | Blue | 510 Ω | `GPIO008_STATE_LED` | AA9 |
  | Red | 4.7 kΩ | `GPIO6_USER_LED` | Y2 |

  Blue and red go through an inverting FET, so they light when the GPIO is low.
- **Without a case (decided 2026-10-31):** the left edge is the front.
  - The key and status LED sit there with the 12 V jack and both USB-C ports:
    a side-operated Panasonic EVQP7A01P and a side-view Everlight
    EASV3015RGBA0.
  - Both face out of the edge, so they work on the bare board, and a case
    button or light pipe can reach them later.
  - The green LED resistor changed from 4.7 kΩ to 510 Ω for this part's
    3.3 V green; see `parts_selection.md`.
  - The fan header sits on the top edge, by the SoC, where a heatsink fan's
    lead can reach it.
- **Tests:** the fan PWM path through the shifter, the tach path, the key and
  auto power-on on `PWRBTN_L`, and the LED anode and GPIO balls.
- **Placement:** board grown to 160 × 150 mm; these parts sit in the bottom
  strip.

## PCB draft 0 (placement only)

[`tools/gen_pcb.py`](tools/gen_pcb.py) runs with KiCad's own Python and builds
`kicad/moexa_board.kicad_pcb` from the schematic netlist.

```
"C:/Program Files/KiCad/10.0/bin/python.exe" Moexa_Board/tools/gen_pcb.py
```

- **Board:** 160 × 150 mm outline. It grew from 120 mm in steps: 140 mm for
  the boot and support sheets, then 150 mm for the fan, key and LED. The real
  inductors and bulk capacitors briefly needed 180 mm. They fit in 150 mm
  again since the skyline packer replaced the shelf packer., parts on the top side only (chosen
  2026-10-30 for cheaper assembly and easier bring-up), 10 copper layers
  (target).
- **Floorplan:**
  - SoC in the middle-left, four LPDDR5 packages above and below it;
  - SoC decoupling packed around it;
  - core power stages (footprints TBD) between the SoC and the SSD sockets;
  - USB-C ports and the 12 V jack on the left edge, with their input circuits beside them;
  - fan header, power key and status LED in a strip along the bottom edge;
  - standby power and sequencing along the bottom.
- **Placement method:** parts are packed into their zones by a skyline packer,
  using their real courtyard sizes. Each part goes at the lowest spot that
  fits, so gaps under tall parts are used. The packer keeps clear of every
  fixed object: the edge connectors, M.2 sockets and card areas, mounting
  holes, M.2 standoffs, and the SoC and LPDDR5 keep-outs. A test checks that
  every courtyard is inside the outline.
- **Placed by role:**
  - the 24 MHz crystals and their load capacitors go first on the SoC ring
    (checked by a test: within 10 mm of the SoC keep-out);
  - the SSD sideband shifters and slot power sit in the PCIe zone by the
    slots.
- **Mounting:** M3 corner holes.
- **SSDs:** two M.2 2280 sockets with card areas and M2 standoffs. The
  standoff position is approximate, to be checked against the TE socket
  drawing.
- **Other parts:** placed in groups by schematic sheet. Every footprint is
  linked to its symbol, so KiCad's "Update PCB from schematic" keeps working.
- **The power tree (about 560 footprints)** waits in a staging area to the
  right of the outline until the floorplan is decided. About 140 parts have
  no footprint yet: ICs, inductors and large capacitors, which need part
  choices.
- **HDI rules (targets),** set in the project file for the fine-pitch parts
  (the SoC and LPDDR5 BGAs, still TBD):
  - 0.1 mm clearance and track;
  - 0.2 mm drill;
  - 0.25 mm copper-to-edge.
- **Placeholders:** keep-out outlines for the P1 and the four LPDDR5
  packages, whose package drawings are not public.
- **Checks:** DRC shows 0 violations, and the only open items are the
  unrouted connections.
- **Routing waits on** the P1 and LPDDR5 footprints, the memory routing rules
  and the stack-up.

![PCB draft, top](kicad/moexa_board_top.png)

### Data review: missed values, missed gates, first packages (2026-10-30)

A review of parts without footprints found extraction gaps in the recovered
O6N sheets. Each was read again from the rendered sheet. The JSON files mark
these parts with `value_source` or `gate_source`.

- **50 values were empty:**
  - **23 "L" parts** on sheets 10 and 11 are 0 Ω links drawn as resistors,
    not inductors. They now use a resistor symbol, an R reference and an
    0603 footprint.
    - The O6N writes a design current beside each link (60 mA to 1.5 A).
    - 0603 is an assumption: check the jumper current rating once the
      resistor is chosen.
  - L41, L48 and L60 are 60 Ω / 2 A ferrite beads.
  - L26 and L27 are 470 nH / 4.1 A inductors.
  - On sheet 38, Q40 had taken a nearby capacitor's "100NF 25V"; it is an
    MMST3904.
- **7 FDV301N had lost their gate pin**, so the gate floated.
  - Q1 and Q152 (sheet 08, I²C shifter): gate on +1.8V_RUN.
  - Q39, Q194 and Q3317 (sheet 38): gate on the collector of the MMST3904
    next to each, with a 100 kΩ pull-up.
  - Q3303 and Q3305: gate on `+VDDA_OSC_EN` and `+VDDIO12_EN`.
- **Packages fixed by the part number** (`PACKAGES` in `gen_kicad.py`):
  - SOT-23: FDV301N, SI2301CDS, SI2333CDS, BSH111, BZX84;
  - SOT-323: MMST3904;
  - SOT-723: NTK3043N;
  - SOD-323: RB751V40;
  - SOT-23-5: SY6282.

  Pin numbers come from the O6N symbols. The PCB test checks that every
  schematic pin of a footprinted part exists as a pad. (A first version of
  that check parsed nothing; once fixed, it found the DC jack's O6N ground
  tabs 4–7, which have no pads on the Würth footprint. They were dropped,
  and ground stays on pin 2.)
- **Schematic pages:** each data-driven sheet now steps up to the next paper
  size when its drawing would run past the title block. Before, O6N sheet 12
  (SoC grounds) ran off its A2 page and the root sheet's boxes ran off A3.
  A test checks that every placed item is on its paper.
- **Reference audit (2026-10-31):** every part reference printed on the O6N
  pages we use was compared with the recovered parts. Two real misses were
  found:
  - **Q3400 half A** (sheet 33, drawn small) was missing. It inverts
    `SYS_S0_PG` onto the gate of half B. Without it the gate stayed on its
    200 kΩ pull-up and `PWR_GD` could never rise. Both halves are now one
    BSS138BKS, with the pinning from Nexperia's data sheet.
  - **JTAG test points TP3–TP9** (sheet 07, stacked) had been merged into
    one part, so only TCK had a probe. They are split now. The generator
    refuses a test point with more than one pin, and tests cover both
    fixes.
  - **Known omission:** unfitted ESD diodes D1, D2, D22 and D23
    ("NC/ESD5311N") on the sheet 13 UART test lines are not drawn.
  - The other hits were SoC ball names and regulator pin names.
- **Datasheet review:** see [`parts_selection.md`](parts_selection.md).
  - Inductors, bulk capacitors and the crystal are chosen against the O6N
    ratings (Vishay IHLP, Panasonic POSCAP, Samsung MLCC, Abracon ABM8).
    Each carries `MPN` and `Choice_Source` fields.
  - Board footprints now keep their library name. KiCad's `FootprintLoad`
    had left it empty, which weakens "Update PCB from schematic". A test
    guards this.
  - TPS51285B, TPS74601 and SY6282 now have datasheet-checked footprints.
  - The SY6282 pin 3 is ISET (current limit). Our USB-C 2 port had it open;
    it now has the O6N's 3.4 kΩ (about 2.0 A, calculated).
- **Still without a package:**
  - the SoC and LPDDR5;
  - power ICs with exposed pads;
  - inductors and bulk capacitors;
  - ESD arrays;
  - the dual BSS138BKS;
  - the key and the LED.
- **Tests:** every transcribed part has a value; every transistor has three
  pins.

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
   within the 12 V jack rating (adapter and jack current to be chosen).

## Next steps

1. Ask Radxa and CIX about a P1 module or reference design. Contact only with
   the user's approval.
2. **Next sheets** (the power tree is done):
   - the SoC's own power and ground pins (O6N sheets 10–12), which connect
     these rails to U1;
   - memory decoupling (sheets 14–15 capacitor banks);
   - ~~sideband level shifting for the M.2 slots~~ (done 2026-10-30);
   - ~~fan connector, power button and LED~~ (done 2026-10-30).
3. **Part choices** for parts without footprints:
   - inductors;
   - large capacitors;
   - the AU4683 and AU4851 packages.
4. **Choose the 16 GB x32 LPDDR5 part** and get its package drawing, then the
   P1 package drawing from CIX. Both are needed before routing.
5. **Decide the SoC** after Gate 1 measurements (22 Jan 2027).
