# Moexa Board v2: status (2026-10-31)

What is finished, what is blocked and on what. Nothing is fabrication-ready and nothing is ordered.

## Done (generated, checked by tests)

| Area | State | Check |
|---|---|---|
| Schematic | 24 sheets, 1,225 parts, 1,244 nets; reference audit against the O6N pages done; 1,860 SoC balls on nets (PCIe, LPDDR5, power, ground, USB, boot, GPIO) | ERC **0 violations**, no exceptions |
| Outside connectors | 12 V DC jack, USB-C 1 (laptop, device), USB-C 2 (spare, host); 5-pin debug header inside | tests |
| Power tree | the O6N regulators behind +12V_RUN, recovered from the public PDF, with value and gate fixes | tests, ERC |
| Memory | four Micron MT62F4G32D8DV-026 (16 GB x32, 315-ball): 64 GB, 128-bit. Ball map checked against Micron (all 315); 12 power/RFU balls missing from the O6N symbol now wired; BGA footprint from Micron Figure 17. To confirm with CIX/Radxa: byte-mode (x8) dies. VDD2L tied to VDD2H, as the O6N, is allowed by Micron ("VDD2L = VDD2H or 0.87–0.97 V") | tests |
| SSDs | two M.2 2280 slots with power and level-shifted PERST#/CLKREQ#/PEWAKE# | tests |
| Fan, key, LED | as the O6N, SoC pins assigned. No case yet: side-operated key (Panasonic EVQP7A01P) and side-view RGB LED (Everlight EASV3015RGBA0) on the front (left) edge with the jack and USB-C; fan header on the top edge by the SoC | tests |
| Parts chosen by us | coils (Vishay IHLP), polymer and ceramic bulk caps, crystal, beads: datasheet ratings ≥ O6N ratings | `parts_selection.md`, tests |
| Footprints | 1,200 placed; seven drawn by us from the vendors' land patterns (`kicad/moexa.pretty`) | every pin has a pad (test) |
| PCB placement | 160 × 150 mm, top side only; skyline packer keeps clear of connectors, holes, sockets and keep-outs; crystals beside the SoC | DRC **0 violations** (499 unrouted connections) |
| BOM | `bom/moexa_board_bom.csv`: 1,156 fitted parts, unfitted O6N parts marked DNP; priced where possible: about USD 140 of the parts we can buy (`bom/cost_estimate.md`) | `tools/export_bom.py` |

## Blocked (needs information we do not have)

| Item | Parts | Waiting on | Who |
|---|---|---|---|
| SoC package and ball map drawing | CIX P1 (U1) | CIX package drawing; also confirm LPDDR5 byte-mode support | draft request in `vendor_requests/cix_p1.md`; user sends it |
| Core power (VCORE) | AU4683 ×2, AU4851 ×6 | full datasheets and package drawings; draft requests in `vendor_requests/` (Aura, and Radxa as an alternative route) | user sends the drafts |
| Memory PMIC | SC6301 | Southchip datasheet | vendor |
| 0.75 V / 0.86 V bucks | JW5229 ×2 | Joulwatt datasheet (not public) | vendor |
| USB ESD | MESD5V0UF06B ×4 | Miller datasheet (on request) | vendor |
| Common-mode filter | MCZ1210AH900L2 ×2 | TDK land pattern: the site refuses automated download | user downloads in a browser |

## Risks found by the 2026-10-31 pricing (`bom/cost_estimate.md`)

| Item | Risk |
|---|---|
| Micron MT62F4G32D8DV-026 WT:C | Last Time Buy, 30 Jun 2027; sold only in 1,050-piece trays. Choose a current part before v2. |
| Abracon ABM8-24.000MHZ-15-B1U-T | The 15 pF order code is not listed at DigiKey: check the code. |
| SY83088ARHC | Not listed; Silergy shows SY83088BRHC: check what the B variant changes. |
| Several small parts | No distributor stock seen: 6TPE220MI, EASV3015RGBA0, MMST3904-7-F, SI2301CDS, SI2333CDS, PI4ULS3V304A, RB751V40. |

## Then (in order)

1. Footprints for the blocked parts as their documents arrive.
2. Hand floorplan around the real SoC ball map, followed by the stack-up and the LPDDR5 routing
   rules from the CIX and DRAM documents.
3. Routing, then a full review before any order.
