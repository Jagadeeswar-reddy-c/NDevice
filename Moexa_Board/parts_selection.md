# Moexa Board v2: parts selection (started 2026-10-30)

About 140 parts of the schematic draft still have no footprint. This list says what
each one needs before it can get a footprint, and what is already known.

**Labels:**

- **O6N**: value printed on the Radxa Orion O6N schematic v1.11.
- **Datasheet**: from the manufacturer document linked in the row.
- **Assumption**: our choice, still to be checked.
- **Open**: not known yet.

No part is ordered. Prices are not collected here; see the paper-plan rule in
the project notes.

## 1. Named ICs and discretes (package fixed by the part number)

The O6N gives the exact part. We only need the package and the pad numbering
from the datasheet, so the footprint matches the pin numbers in our data files.

Sources were opened on 2026-10-30. "Pins match" means the datasheet pin table
agrees with the pin numbers in our data files.

| Part (refs) | Package (datasheet) | Pins match | KiCad footprint | Status |
|---|---|---|---|---|
| TPS51285BRUKR (U92) | RUK WQFN-20, 3 × 3 mm, 0.4 mm pitch, pad 21 = GND ([TI SLVSBX0](https://www.ti.com/lit/ds/symlink/tps51285b.pdf) p.8, p.30) | yes | `Texas_RUK0020B_WQFN-20-1EP_3x3mm_P0.4mm_EP1.7x1.7mm` | **Done** |
| TPS74601PBDRVR (U1621) | DRV WSON-6, 2 × 2 mm, 0.65 mm pitch, pad 7 = GND ([TI SBVS337A](https://www.ti.com/lit/ds/symlink/tps746.pdf) p.3, p.32) | yes | `WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` | **Done** |
| SY6282ACC / SY6282 (USB-C 2 VBUS, SSD1 power) | TSOT23-5; pin 3 = ISET, I_LIM = 6800 / R_SET ([Silergy SY6282 Rev 0.1, preliminary](https://file.elecfans.com/web2/M00/26/1C/pYYBAGG5gRWAL4zSAAufd6VbA5I658.pdf) p.1–3) | yes (pin 3 renamed ISET) | `TSOT-23-5` | **Done.** Limits: 3.4 kΩ → about 2.0 A (USB-C 2), 2.7 kΩ → about 2.5 A (SSD1). Calculated from the formula; the datasheet gives a tolerance only at 6.8 kΩ |
| SY83088ARHC (U24, U25, U73, U75) | QFN 2.5 × 2.5-16 + EP (17), 0.45 mm pitch ([Silergy SY83088A Rev 1.0](https://uploadcdn.oneyac.com/upload/document/1761723670520_2608.pdf) p.2, p.6) | yes | `Moexa_FP:Silergy_QFN-16-1EP_2.5x2.5mm_P0.45mm_EP0.7x0.8mm` | **Done** (our footprint). Corner chamfer drawn at 0.125 mm, KiCad's maximum, against Silergy's 0.15 mm |
| JW7107S (U4, U85) | DFN 3 × 2-14 + pad (15 = GND), 0.4 mm pitch ([Joulwatt Rev 0.22, LCSC C5121637](https://datasheet.lcsc.com/datasheet/pdf/fa250270f486c4c8a671798d1f2e589f.pdf?productCode=C5121637) p.8, p.13) | yes | `Moexa_FP:Joulwatt_DFN-14-1EP_2x3mm_P0.4mm_EP0.8x2.5mm` | **Done** (our footprint), from the p.13 minimum footprint. One printed "0.70" on that drawing does not fit the other figures; check it with Joulwatt |
| ETA5060V0DBI (U26–U28) | DFN 1.2 × 1.6-8 + EP, 0.4 mm pitch, adjustable version ([ETA5060, LCSC C22362753](https://datasheet.lcsc.com/datasheet/pdf/08fa7826c2054d11851a3078abd98c72.pdf?productCode=C22362753) p.3, p.12) | yes | `Moexa_FP:ETA_DFN-8-1EP_1.2x1.6mm_P0.4mm_EP0.35x1.4mm` | **Done** (our footprint), from the p.12 land pattern (p.13 is the DFN 2x2-6) |
| PI4ULS3V304A (U157, U158) | Only orderable variant: ZMA U-QFN1720-12, 1.7 × 2.0 mm, 0.4 mm pitch, no EP ([Diodes DS41826](https://www.diodes.com/assets/Datasheets/PI4ULS3V304A.pdf) p.2, p.11) | yes | `Moexa_FP:Diodes_UQFN-12_1.7x2mm_P0.4mm` | **Done** (our footprint) |
| FDPC5030SG (Q2, Q66) | Power Clip 56, PQFN-8 5 × 6 mm, 1.27 mm pitch, two pads: 9 = high-side drain, 10 = low-side source ([onsemi](https://www.onsemi.com/download/data-sheet/pdf/fdpc5030sg-d.pdf) p.1, p.12) | yes | `Moexa_FP:onsemi_PQFN-8-2EP_5x6mm_P1.27mm_PowerClip56` | **Done** (our footprint, custom-shape pads 8 and 10). Paste openings on the big pads still to be split |
| AONR21357 (Q7) | DFN 3 × 3 EP: 1–3 = S, 4 = G, 5–8 = D plus the exposed pad ([AOS Rev 2.1](https://www.aosmd.com/res/datasheets/AONR21357.pdf) p.1); package DFN3x3A_8L_EP1_P ([AOS product page](https://www.aosmd.com/products/mosfets/p-channel-mosfets-8v-60v/aonr21357), [outline PO-00047 rev G](https://www.aosmd.com/res/packaging_information/DFN3x3A-8L%20EP1_P.pdf)) | yes: AOS's land pattern merges the drain leads and the pad into one copper shape, which is our pin 5 | `Moexa_FP:AOS_DFN-8-1EP_3x3mm_P0.65mm_DFN3x3A` | **Done** (our footprint, from the recommended land pattern; every printed dimension checked against the drawing scale) |
| ESDL2012MX4T5G (16 on the USB-C ports) | X4DFN2 (0201), 0.6 × 0.3 mm, bidirectional ([onsemi](https://www.onsemi.com/download/data-sheet/pdf/esdl2012-d.pdf) p.1, p.6) | yes (no polarity) | `Moexa_FP:onsemi_X4DFN-2_0.6x0.3mm_P0.36mm` | **Done** (our footprint, from the recommended mounting footprint, 98AON06808G: two 0.26 × 0.27 mm pads, 0.65 mm overall) |
| MESD5V0UF06B (D9, D10 ×2) | DFN0603-2L ([Miller selection table](https://www.millersemi.com/products/1041.html)) | Open | Open | Datasheet on request from Miller |
| BSS138BKS (Q3400) | Dual N-FET, SOT363: 1 S1, 2 G1, 3 D2, 4 S2, 5 G2, 6 D1 ([Nexperia data sheet Rev. 1, via LCSC C456075](https://datasheet.lcsc.com/datasheet/pdf/4609038839375d30ae21d7e0a001f3ba.pdf?productCode=C456075), table 2) | yes, once both halves are one part (half A had been missed by the extractor) | `SOT-363_SC-70-6` | **Done** |
| MCZ1210AH900L2 (L1 ×2) | TDK spec sheet ([mirror](https://static.chipdip.ru/lib/026/DOC032026068.pdf)): body 1.25 × 1.0 × 0.5 mm, 90 Ω at 100 MHz, 0.1 A, 1.75 Ω max; no land pattern or terminal map in it | Open | none in KiCad | TDK catalog drawing still needed (the site refuses automated download) |
| JW5229 (U94, U95) | Joulwatt selection guide 1Q25 lists it as 2.5–5.5 V input, COT, QFN 1.5 × 1.5-7 ([guide](https://mt-system.ru/upload/poluprovodniki/1Q25_EN_Selection_Guide.pdf)); no datasheet found | Open | Open | Datasheet from Joulwatt or a distributor |
| SC6301DFHR (U6) | FCQFN 3 × 3 mm ([Southchip](https://www.southchip.com/en/product/SC6301)); pin count and pad not public | Open | Open | Datasheet from Southchip |
| AU4683BC201/202-QMR (U16, U19), AU4851 (U17–U23) | Aura Semiconductor. AU4683 Datashort V1.0 (user-supplied PDF, 3 pages): 52-pin QFN, 6 × 6 mm, AMD SVI3 3-rail / 8-phase controller with NVM configuration; p.2 shows the pin names and the application diagram, but there are **no pin numbers, pitch, pad or exposed-pad sizes**. AU4851: 21-pin TQFN, 3 × 5 mm ([brief](https://www.aurasemi.com/product/power-detail-306.htm)) | Names: **yes** (every O6N pin name matches the Datashort; 8 = OCP_L, 23 = RESET_L, 45–48 = CTSNS/BTSNS/ATSNS/PSYS_IIN were truncated in our data and are now fixed; 11 ADDR and 16–19 are not in the Datashort). Wiring: each controller drives three stages on phases 1, 6 and 8, PWM and CS of a phase to the same stage, as the Datashort diagram (test added) | none in KiCad | **Still blocked:** a footprint needs the package drawing (pitch, pad and exposed-pad sizes). The Datashort lists only AU4683B-QMR and AU4683B0000-QMR, not the O6N's BC201/BC202. Our reading, not confirmed: the suffix is a pre-programmed NVM configuration. Needs the full AU4683 and AU4851 datasheets from Aurasemi |


## 2. Parts to choose (the O6N gives only a value)

### Power inductors

Values and current ratings are the O6N's. **Rule:** a part is chosen only if
its datasheet saturation current (Vishay: 20 % drop) and heating current
(40 °C rise) are both at least the O6N rating. The Vishay figures were
checked against the downloaded datasheets.

In the schematic, each chosen part carries `MPN` and `Choice_Source` fields
(`CHOICES` in `tools/gen_kicad.py`).

| O6N value | Qty | Rail (O6N sheet) | Status |
|---|---|---|---|
| 0.15 µH 38 A | 2 | +0.75V_SOC, +VDD_GPU (34) | **Chosen:** Vishay IHLP-5050FD-01 0.15 µH: 55 A heat, 118 A saturation, 0.53/0.60 mΩ, 12.9 × 13.2 mm ([datasheet](https://www.vishay.com/docs/34123/ihlp5050fd-01.pdf) p.1). No second source meets both ratings in IHLP/XAL |
| 0.22 µH 9 A | 5 | +VDD_CPU_B0/B1/M0/M1, +VDD_DSU (34) | **Chosen:** IHLP-2020CZ-01 0.22 µH: 15.5 A heat, 21 A saturation ([datasheet](https://www.vishay.com/docs/34280/ihlp-2020cz-01.pdf) p.1) |
| 0.68 µH 7.4 A | 1 | +VDD_CPU_L (34) | **Chosen:** IHLP-2020CZ-01 0.68 µH: 10.2 A heat, 13.5 A saturation (same datasheet) |
| 0.47 µH 19.7 A | 1 | +0.75V_DDR (41) | **Chosen:** IHLP-3232DZ-01 0.47 µH: 25 A heat, 31.5 A saturation ([datasheet](https://www.vishay.com/docs/34316/ihlp3232dz-01.pdf) p.1) |
| 470 nH 4.1 A | 2 | +0.75V_ALW (39), +0.86V_RUN (41) | **Chosen:** IHLP-2020CZ-01 0.47 µH: 12.2 A heat, 16 A saturation. The smaller 1616BZ (5.6 A / 11.5 A) also passes, but the SY83088A current limit is 8 A or more |
| 1 µH 12 A | 1 | +3.3V_DS5 (36) | **Chosen:** IHLP-3232DZ-01 1.0 µH: 18 A heat, 24 A saturation |
| 2.2 µH 10 A | 1 | +5V_ALW (36) | **Chosen:** IHLP-4040DZ-01 2.2 µH: 12 A heat, 25.6 A saturation ([datasheet](https://www.vishay.com/docs/34193/ihlp-4040dz-01.pdf) p.1) |
| 1 µH 5.0 A | 3 | +1.8V_ALW (37); SC6301 memory rails (2) | **Chosen:** IHLP-2020CZ-01 1.0 µH: 9.2 A heat, 12 A saturation |

### Bulk capacitors

| O6N value | Qty | Where | Status |
|---|---|---|---|
| 330 µF 2.5 V | 12 | VCORE rail outputs (34) | **Chosen:** Panasonic POSCAP 2R5TPE330M9: 9 mΩ max ESR, D2E 7.3 × 4.3 × 1.8 mm. Footprint CP_EIA-7343-20 (Kemet V) still to be compared with Panasonic's land pattern |
| 47 µF 6.3 V | 45 + 2 NC | VCORE rail outputs (34), SoC analog rails (10) | **Chosen:** Samsung CL21A476MQYNNN, 0805 X5R. Samsung's typical bias curve: −5.2 % at 0.81 V. The 1206 CL31A476MQHNNN (−1.3 %) is the alternate if space allows |
| 220 µF 6.3 V | 1 | +5V_ALW (36) | **Chosen:** Panasonic POSCAP 6TPE220MI: 18 mΩ max ESR, D2E case |

### Other parts

| Part | Qty | Need | Status |
|---|---|---|---|
| 24 MHz crystal, 15 pF, 10 ppm (X1, X5) | 2 | 4-pad SMD crystal: the O6N symbol has pins IN, OUT and two grounds | **Chosen:** Abracon ABM8-24.000MHZ-15-B1U-T, 3225: pads 1, 3 = crystal, 2, 4 = GND, as our pins; ESR max 50 Ω ([ABM8](https://abracon.com/Resonators/abm8.pdf)). The order code was built from Abracon's ordering table; stock not checked |
| Ferrite bead 60 Ω, 2 A (L41, L48, L60) | 3 | SoC PLL/DDR supply filters | **Chosen:** Würth 74279228600 (WE-MPSB, 0603): 60 Ω ±25 % at 100 MHz, 5.1 A rated (40 K rise), 15 mΩ max ([datasheet](https://www.we-online.com/components/products/datasheet/74279228600.pdf); read through a search engine's copy because the direct download was refused). Footprint: KiCad `L_0603_1608Metric`, to compare with Würth's land pattern |
| RGB LED, common anode (D28) | 1 | status LED | **Chosen (no case yet):** Everlight **EASV3015RGBA0**, side-view, common anode, pins 1 = +, 2 = B, 3 = G, 4 = R ([data sheet Rev.5](https://cdn.eicom.ru/media/PDF/8116888.pdf) p.8). It sits on the front (left) edge, lit outwards, so a case light pipe can pick it up later. VF at 20 mA: R 2.0 V, G/B 3.3 V typ, 3.9 V max (p.4). Green resistor 4.7K → 510R, about 1 mA (our estimate from the p.6–7 curves) |
| Power key (SW1) | 1 | power key | **Chosen (no case yet):** Panasonic **EVQP7A01P**, side-operated, 3.5 × 2.9 mm, 2.2 N, 50 mA at 12 V; switch between terminals 1 and 2 ([EVQP7 data sheet](https://www.farnell.com/datasheets/2245398.pdf) p.1–2). On the front edge: pressed by a finger now, by a case button later. KiCad `SW_SPST_EVQP7A` matches the land pattern on p.2 |
| LPDDR5 x32 16 GB (U2–U5) | 4 | 315-ball package, as the O6N | **Chosen (2026-10-31, "fast enough, in budget"):** Micron **MT62F4G32D8DV-026 WT:C**. It is 16 GB (128 Gb), x32, a 315-ball LFBGA 12.4 × 15.0 × 1.3 mm, with an "LPDDR5X/LPDDR5 data interface", 7500 Mb/s bin ([Micron Y52P data sheet Rev. H](https://www.farnell.com/datasheets/4530575.pdf) Table 1, Figures 12 and 17). The P1 runs LPDDR5 at 5000 or 6000 MT/s, and Radxa ships it with up to 64 GB ([O6N product brief v1.4](https://dl.radxa.com/orion/o6n/docs/radxa_orion_o6n_product_brief_en.pdf)), so the slower, cheaper bin is enough. The O6N schematic's own part, Samsung K3LKBKB0BM-MGCP, is only 4 GB per package (coreboot `spd/lp5/memory_parts.json`: 2 × 16 Gb). **Risk to confirm with CIX or Radxa:** this part has eight byte-mode (x8) dies in two ranks; check that the P1 controller supports byte mode. The ball map matches the O6N on all 303 balls; the other 12 (8 VDD2H, 3 VDDQ, 1 RFU) were missing from the O6N symbol and are now wired. Footprint drawn from Figure 17; the 0.40 mm pads are our assumption. **2026-10-31 pricing:** DigiKey sells it only as a 1,050-piece tray at USD 601.40 each, and it is marked **Last Time Buy (30 Jun 2027)**, before the v2 timeframe. **Revisit:** find a current 16 GB x32 315-ball part sold in small quantities (`bom/cost_estimate.md`) |
| CIX P1 (U1) | 1 | SoC package drawing | Open: not public, needs CIX (contact only with the user's approval) |

## 3. Decisions waiting on these

- **SSD1 slot power:** the SY6282 allows about 2.5 A at 3.3 V (calculated).
  Compare this with the peak 3.3 V current in the datasheet of the SSD we use.
- **VCORE (AU4683 + AU4851):** the CPU, GPU and SoC core rails use parts
  without public pinouts. Either ask Aurasemi for datasheets (needs the user's
  approval to contact them), or redesign VCORE around a controller with a
  public datasheet.
- **Custom footprints:** done for SY83088A, JW7107S, ETA5060, PI4ULS3V304A
  and FDPC5030SG, in `kicad/moexa.pretty`, generated by
  `tools/gen_footprints.py`. Each footprint's description names its source
  page. Checked by eye against each drawing; no paste-stencil tuning yet.
- **Unfitted (NC) capacitors:** they get footprints for their pads. "NC/1NF"
  and "NC/330PF" are sized by value. A plain "NC" with no printed value
  gets 0402, which is our assumption.
- **Aura request:** a draft for the user to review and send is in
  [`vendor_requests/aurasemi_au4683_au4851.md`](vendor_requests/aurasemi_au4683_au4851.md).
  Nothing has been sent.
- **Datasheets the user must download in a browser:** Nexperia BSS138BKS and
  TDK MCZ1210AH900L2.

