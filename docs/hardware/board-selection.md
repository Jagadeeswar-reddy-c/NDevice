# P8S NVM-1 board selection and partial cost estimate

Status: **conditional design recommendation; unbuilt and unmeasured**,
2026-10-14. Recommend **Digilent Cmod A7-35T, SKU 410-328-35**, for the first
MR5A16ACYS35 x16 functional prototype. The user has no FPGA/MCU hardware.
No hardware has been ordered and spending is not authorized. This selection
supports the [prototype plan](../prototype-plan.md); it establishes neither
DDR3 performance nor commodity DIMM compatibility.

Under [ADR 0005](../decisions/0005-hardware-only-product.md), this FPGA/MRAM
selection is a component laboratory fixture. The final product must work
with unchanged host software; the separate [PC host plan](basic-host.md) and
[interface review](interface-feasibility.md) govern that investigation.

## Board evidence

The [manufacturer product page](https://digilent.com/shop/cmod-a7-35t-breadboardable-artix-7-fpga-module/)
identifies the SKU and describes 44 DIP digital I/O, eight Pmod I/O,
USB programming/UART, 512 KiB SRAM and configuration flash. Its documented
memory inventory contains no DDR DRAM. The SRAM must be disabled and
unused for tested program/data/stack/heap traffic or caching. Any small FPGA
boot ROM and transaction registers must be disclosed separately when implemented.

The [Rev B manual](https://digilent.com/reference/_media/reference/programmable-logic/cmod-a7/cmod_a7_rm.pdf)
is dated October 4, 2019 (DOC 502-328). The
[public schematic](https://digilent.com/reference/_media/reference/programmable-logic/cmod-a7/cmod_a7_sch.pdf)
is B.1, February 9, 2016 (DOC 500-328). Sheets 1/3 show exposed signals,
sheet 4 supplies FPGA I/O banks from VCC3V3, sheet 6 identifies SRAM
IS61WV5128BLL-10BLI, and sheet 7 shows the supply. USB circuitry on sheet 5
is intentionally undisclosed. Match the actual delivered revision and inspect
its assembly before declaring the physical module DRAM-free.

## Pin feasibility and proposed allocation

The [official Rev B XDC](https://raw.githubusercontent.com/Digilent/digilent-xdc/master/Cmod-A7-Master.xdc)
contains 44 distinct digital `pio` declarations with LVCMOS33: 5 in bank 16,
16 in bank 35 and 23 in bank 34. The eight separate JA signals use bank 14.
UART uses package pins J17/J18 and does not consume these external GPIO.
JTAG/configuration pins and the L17 clock are also outside the proposed
memory pin allocation. Source snapshot SHA256:
`56568DF3868EF359E938EF8DEFAB33E1814FE4153435E99E13DA9260D9DB4EAF`.

The required count is **21 address + 16 data + CE/OE/WE + LB/UB = 42 signals**.
This proposed allocation uses only direct DIP GPIO:

| MRAM signals | Proposed DIP pins | Count |
|---|---|---:|
| A0-A20, in ascending listed order | 1-14, 17-23 | 21 |
| DQ0-DQ15 | 26-41 | 16 |
| CE_n, OE_n, WE_n, LB_n, UB_n | 42, 43, 44, 45, 46 | 5 |
| Spare direct GPIO | 47, 48 | 2 |
| Additional diagnostics/control | Pmod JA pins 1-4, 7-10 | 8 |

DIP 15/16 are scaled analog connections, 24 is VU, and 25 is ground; none
counts toward digital GPIO. There are **10 spare digital signals** after
memory allocation. This is a pin-budget proposal, not a routed PCB or approved
XDC. In this proposed allocation, the data bus and enables use bank 34;
verify direction, drive,
slew, timing constraints and actual package mappings during implementation.

Use a short carrier PCB with ground return and probe points. Direct DIP
signals have no series protection; Pmod's 200-ohm series resistors make it
appropriate for slower diagnostics/control rather than the memory bus. The
12 MHz onboard clock needs a validated MMCM/Clocking Wizard design to support
the proposed 100 MHz controller; neither timing closure nor physical waveform
compliance has been demonstrated. See manual pp6, 8-11 and schematic sheets
1/3/4 for connector, clock and I/O evidence.

## Supply and thermal gates

Manual p3 Table 1.1 gives VCC3V3 minimum/typical/maximum
**3.135/3.30/3.465 V** and **0.6 A total**. FPGA I/O, SRAM, USB, Pmod and
other onboard loads share that rail. It does not establish 0.6 A available
for the MRAM. USB-powered VU/DIP24 is near 5 V and must not feed MRAM VCC.
Do not simultaneously connect an external source to VU while USB powers it.

The MR5 [source review](../devices/catalog.json) records 180 mA maximum write
current and 0.600 W package dissipation with qualification conditions. The
budget products are 0.648 W at 3.6 V, 0.6237 W at the board rail maximum,
and 0.594 W at nominal 3.3 V. These calculations require operating-point and
thermal clarification; nominal arithmetic provides little margin and is
not a qualified design. Direct use of the Pmod supply is therefore conditional.

Budget a designed regulated/gated MRAM rail, supervisor and power-off I/O
protection. Review exact voltage thresholds, load/overshoot, tolerance,
current/transient headroom and temperature before selecting parts. FPGA
drivers must not back-power an independently unpowered MRAM during cut
tests. Manual p10 also restricts voltages on an unpowered FPGA; isolate both
directions. Rail and signal timing must be physically measured before making
performance or recovery claims.

## Sourced partial cost

Public US listings retrieved **2026-10-14**, quantity one each:

| Item | Exact SKU | USD price | Reported stock | Source |
|---|---|---:|---:|---|
| Cmod A7-35T | 410-328-35 / 1286-1130-ND | 104.00 | 980 | [DigiKey board listing](https://www.digikey.com/en/products/detail/digilent-inc/410-328-35/6133793) |
| MR5 TSOP54 | MR5A16ACYS35 / 819-MR5A16ACYS35-ND | 110.09 | 351 | [DigiKey component listing](https://www.digikey.com/en/products/detail/everspin-technologies-inc/MR5A16ACYS35/13157972) |

Use distributor listings for commercial price/stock evidence only. DigiKey's
MR5 attributes label this part Automotive/AEC-Q100, but the
[manufacturer MR5A16A v1.1 datasheet](https://www.everspin.com/sites/default/files/MR5A16A%20Datasheet%20v1.1.pdf)
defines `C` as industrial (-40 to +85 degrees C) and lists MR5A16ACYS35
under that grade (printed p12, Figure 4.1/Table 4.1); printed p1 says these
products are not AEC Q-100 qualified. Manufacturer documentation governs
engineering and qualification claims; the conflicting distributor metadata
does not establish an automotive qualification.

**Partial known subtotal: USD 214.09.** These are dated public listing
snapshots, not binding quotes, reserved stock, or a delivered cost. The
manufacturer store displayed $107 for the same board during review; the
subtotal consistently uses the distributor's USD listing. Recheck prices,
stock and destination terms before any authorized purchase. No exchange-rate
conversion or German landed-price estimate is supplied.

The [machine-readable BOM](bom.json) leaves carrier fabrication/assembly,
passives, supervision, supply/isolation, connectors, USB cable and measurement
equipment **quote-required and unknown**, not zero. Shipping, taxes, tariffs
and a complete budget are also unknown. Instrument ownership is not assumed.
The next review must resolve these items alongside board revision, rail
headroom, thermal qualification, PCB pinout and controller timing. No supplier
message, cart action, account change or order was made.
