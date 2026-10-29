# NVM candidates for the unchanged DDR3 PC

Review: 2026-10-14. **Published specifications and engineering inferences,
not physical P8S measurements. No candidate below is qualified for H81M-K.**

## Additional ST-DDR3 evidence

Everspin's [EMD3D256M08BS1/16BS1 datasheet](https://www.everspin.com/sites/default/files/EMD3D256MxxBS1_datasheet_v1.0_020918.pdf)
is revision 1.3, October 2018, despite the older filename. Its local
[source copy](../sources/emd3d256m-rev1.3.pdf) is retained for review.

| Published boundary | Evidence / locator |
|---|---|
| Capacity/interface | 256 Mbit, x8 or x16, 1.5 V, up to 1333 MT/s; p1 |
| Cold row access | tRCD minimum 95 ns x8 / 190 ns x16; p20 Table 11 |
| Row closing | tRP minimum 66 ns x8 / 134 ns x16; same table |
| 1333 timing bin | CL10 / CWL7; same table; internal read tAA minimum 14 ns is not an end-to-end random-access result |
| Endurance/retention | 10^10 page accesses; 3 months at 70°C from last read/write; p24 |
| Power-loss boundary | Close banks and complete PRE/tRP within valid supply; pp2,25 |
| Read/write energy | Mode-specific maximum currents in p19 Table 10; module energy remains unmeasured |

Page-buffer storage technology, measured energy, current orderable speed/grade,
cost and stock remain unknown. Package density is not a cell-area measurement.
Finite page-access endurance is not a write-only or unlimited-lifetime rating.

**Inference:** this part is not a direct replacement for the chosen host.
Its row timing differs from [the Intel interface](interface-feasibility.md).
[ASUS E8601](https://dlcdnet.asus.com/pub/ASUS/mb/LGA1150/H81M-K/E8601_H81M-K.pdf),
p1-8, explicitly excludes modules built from chips of 512 Mbit or less. A
controller that presents a different logical organization would need its own
qualified capacity, timing and persistence design.

Everspin's [November 2016 announcement](https://www.everspin.com/file/1198/download)
described a 1 GByte quad-rank MRAM UDIMM using 256 Mbit devices. This is historical
vendor evidence of a module concept, not current supply, a complete schematic
or unchanged H81M-K compatibility. An industry-standard pinout alone is
insufficient. The older [ST-DDR3 FPGA guide](https://www.everspin.com/file/156738/download)
describes modified controller timing/calibration and power-down handling; the
link was search-indexed but direct retrieval failed during this review.

## Other reviewed routes

| Route | Decision for the selected PC |
|---|---|
| MR5A16ACYS35 asynchronous x16 | Retain as a component experiment; reject the direct/glue-only DIMM route on the guaranteed cold-read budget |
| EM064LXOAB320IS2T octal | Framing, write-cache completion and undisclosed cache technology remain gates; not a DDR3 endpoint |
| EMD4E001G16G2-150CAS2 ST-DDR4 | Different protocol plus row/STORE/retention and internal-buffer gates; not a DDR3 DIMM replacement |
| Avalanche 1–8 Gbit x32 parallel MRAM | Higher-density research lead, not a selected part: [manufacturer resource page](https://www.avalanche-technology.com/resources/1gbit-8gbit-x32-parallel-mram-memory-space-grade-e/) does not establish DDR3 compatibility; full current timing remains unavailable in this review |

The first three routes retain their separately reviewed
[exact-part evidence](../devices/candidates.md). No missing timings, buffer
technology, cost or durability guarantee is filled in from another device.

Decision: **no fabrication-ready PC module can be selected from this evidence**.
This is a limit of the reviewed routes, not proof that a suitable technology
cannot exist. Obtain the missing hardware evidence listed in
[the vendor questions](vendor-evidence-questions.md) before choosing a bank.

## Follow-up: 2026-10-15

The current [manufacturer list](https://www.avalanche-technology.com/support/ava-mram-datasheets/)
also advertises a 1 Gbit synchronous parallel x32 family. Inspecting its
[resource viewer](https://www.avalanche-technology.com/resources/synchronous-parallel-persistent-sram-x32-memory/)
in a browser revealed an Email field and Continue control before document
access. No email was entered, registration completed or contact made. An older
indexed parallel PDF returned 404. These observations establish an access
gap, not any current guaranteed timing, order code or compatibility result.

Additional NETSOL/RAMXEED parts and embedded MRAM research are assessed in
[the expanded review](fast-nvm-parts.md). The [route decision](route-selection.md)
and [unsent supplier packet](supplier-packet.md) record the next evidence gate.
