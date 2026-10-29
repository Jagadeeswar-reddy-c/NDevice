# Additional NVM cell and packaged-part review

Reviewed 2026-10-15. **Manufacturer specifications, manufacturer research
results and engineering calculations are separated below. No P8S hardware
measurements exist.** This is a hardware selection review for the unchanged
PC in [the module contract](module-contract.md); no implementation software
was changed.

The new public evidence does not close the fabrication gate. NETSOL offers
real parallel STT-MRAM parts beyond the original MR5 review, but their cold
read and write service times are materially slower. FeRAM and ReRAM alternatives
below do not supply a faster cold-access route. Faster embedded MRAM exists
as manufacturer research silicon; that does not make it a purchasable DDR3
memory device. Avalanche's high-density and synchronous families remain
separate evidence leads in [the DDR3 candidate review](ddr3-nvm-candidates.md).

## Public discrete components

| Exact part / evidence | Physical capacity | Cold read boundary | Write / page boundary | 1 GiB raw chip count |
|---|---:|---|---|---:|
| NETSOL S3R3216R1M-XI70; [Rev 1.4, May 2025](https://netsol.co.kr/wp-content/uploads/2025/05/S3R3216x1M_rev1.4.pdf), pp10,12-14,25 | 32 Mbit = 4 MiB, x16 | tCO max 65 ns; address-only tAA max 80 ns; tRC min 70 ns | tWC min 240 ns; page access/cycle 15 ns, four words | 256 |
| NETSOL S3R6416R1M-XI70; [Rev 1.0, January 2025](https://netsol.co.kr/wp-content/uploads/2025/01/S3R6416x1M_rev1.0.pdf), pp10,12-14,25 | 64 Mbit = 8 MiB, x16 | tCO max 65 ns; tAA max 80 ns; tRC min 70 ns | tWC min 240 ns; page access/cycle 15 ns, eight words; no byte mask pins | 128 |
| RAMXEED MB85R8M2TABGL-G-JAE1; [DS501-00070-2v1-E](https://www.ramxeed.com/assets/images/products/datasheet/FeRAM/p1/MB85R8M2TA-DS2v1-E.pdf), pp9-10,19 | 8 Mbit = 1 MiB, x16 | CE access max 65 ns; address-only max 120/135 ns depending on supply | Read/write cycle min 120 ns; four-word page access/cycle 25 ns | 1,024 |
| RAMXEED MB85AS12MTPW-GAERE1; [DS501-00071-1v1-E](https://www.ramxeed.com/assets/images/products/datasheet/ReRAM/MB85AS12MT-DS1v1-E.pdf), pp1,17,22 | 12 Mbit = 1.5 MiB, SPI | 10 MHz serial interface; framing precedes payload | 256-byte write buffer; tWC max 10,000 us after CS rises, at 100% data turnover | 683 |

Chip counts are **calculations**, `ceil(1 GiB / physical chip bytes)`, without
ECC, spares or controller metadata. They are capacity lower bounds, not a
proposed wiring plan. The 683 ReRAM devices would provide excess raw capacity.
Package counts say nothing about cell area, yield or achievable PCB layout.

### NETSOL: headline page timing is not cold access or durable completion

The [current manufacturer product list](https://netsol.co.kr/parallel-products/)
labels 32 Mbit parts as mass production and 64 Mbit parts as engineering samples.
This is manufacturer status, not verified stock, price or delivery. Both
reviewed R parts use 1.71-1.98 V and a 48-ball FBGA. Their datasheets specify
20-year retention at 85 C. The endurance tables literally state 10^14
**write cycles per page at -25 C**; clarify this unusual condition before using
another temperature. Reads are described as unlimited. Maximum unloaded read /
write currents are 14 / 19 mA for the 32 Mbit R part, and 26 / 38 mA for the
64 Mbit R part (DC tables, p12). These are chip specifications, not module energy.

The [application note, Rev 1.2, September 2025](https://netsol.co.kr/wp-content/uploads/2026/05/S3Rxxxxx1M_Application_Note_rev1.2.pdf),
pp4,6, explicitly describes an internal read page buffer and transfer of
latched write data to the array when CS rises. Its storage technology is not
disclosed. The example is four words per 245 ns for a page write, rather than
four independently durable 15 ns writes. The datasheets require CS-high write
end time of at least 180 ns and `tWCA + tCSDW >= 240 ns` (p14). Array-write
completion, interrupted-write behavior and power sequencing must be respected;
do not treat the input latch edge as a persistence guarantee. Startup/reset
rules are in pp15-16; these parameters are characterized rather than production
tested. A DRAM-free declaration and a complete persistence guarantee remain
missing.

The currently linked [8/16 Mbit R-family Rev 1.4, September 2026](https://netsol.co.kr/wp-content/uploads/2026/10/S3R1680xxR1M_rev1.4.pdf)
removes the former TSOP options (revision history). Its older Rev 1.3 copy is
retained only as a superseded source. Do not select an obsolete TSOP ordering
code from that revision.

### RAMXEED: FeRAM and ReRAM have different tradeoffs

The FeRAM's endurance is 10^14 **total reads plus writes per selected 64-bit
row** at 85 C, because reads require restoration (p17). The cover states
10-year retention at 85 C, while p17 states a 40-year minimum: retain the
conservative cover value until clarified. Supply is 1.8-3.6 V; maximum operating
current is 18 mA, unloaded, under the stated activity pattern (p8). Power-on
requires 450 us CE hold; power-off and ramp conditions also apply (pp10,17).
The block diagram identifies FeRAM cells and peripheral circuits, but does not
certify the transistor technology of every internal storage element.

The ReRAM specifies 5 x 10^5 rewrites per aligned four-byte unit and ten-year
retention at 85 C. Read/write currents are at most 0.7 / 2.5 mA under their
specified conditions (p16). Its WIP mechanism tracks completion of the
internal NVM write (p13); a serial command's end is not persistence. The
manufacturer list distinguishes mass-production MB85AS8MT from the 12 Mbit
part's sales-inquiry status. Neither should be selected for this host's
working-memory timing. [Manufacturer list](https://www.ramxeed.com/products/reram/reram-products.html)

## Embedded MRAM: a different development scale

TSMC's [ISSCC 2023 manufacturer abstract](https://research.tsmc.com/english/collaborations/events/event/conferences-9.html)
describes a 16 nm, 32 Mbit embedded STT-MRAM demonstration: 6 ns read access at
0.7 V, one-million-cycle write endurance and 20-year retention at 150 C.
These are **manufacturer research results**, not P8S measurements or guaranteed
packaged-part specifications. The abstract supplies no orderable part, external
PHY, worst-case durable write time, full PVT timing set, macro license, price,
yield or 1 GiB implementation.

TSMC's [current foundry eNVM page](https://www.tsmc.com/schinese/dedicatedFoundry/technology/specialty/eflash)
states that its 22 nm and 16 nm embedded MRAM are in production. This is
foundry-platform availability, not proof that the 2023 macro is available to
this project with the same conditions. A custom ASIC would require an accessible
PDK and qualified memory compiler, error and endurance design, DDR3 memory-side
PHY, fabrication and package qualification. None is selected or priced here.

## Hardware consequence

The NETSOL and FeRAM first-data bounds already exceed the stock host's cold
read budget before controller and electrical delays. Adding chips can increase
aggregate bandwidth; it does not reduce the latency of the bank containing an
arbitrary address. A bounded SRAM row buffer can help hits, but cannot promise
all cold accesses. No listed family has established DIMM pin, protocol, SPD,
training or BIOS compatibility.

Keep searching the higher-density MRAM route and require current full timing,
internal-buffer disclosure and actual supply evidence before a PC-module
schematic. Cost, energy per transaction, die density/yield, power-cut atomicity
and measured endurance/retention remain unknown. The detailed gate remains
[the hardware feasibility decision](feasibility-decision.md). Source hashes and
retrieval conditions are in [the additional-source ledger](fast-nvm-sources.json).
