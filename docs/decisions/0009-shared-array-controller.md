# ADR 0009: Develop explicit four-module mapping for a shared array

Status: preliminary hardware design, 2026-10-15. One address-wiring block is
implemented and formally checked; no physical module or complete controller.

## Decision

Develop the user's single-assembly/four-socket proposal as a custom active
memory subsystem. Model four logical 32 GiB DIMMs across the selected board's
two channels, with two logical ranks per DIMM. Use a host-supported reference
geometry to define an internal, non-aliasing backing-byte namespace.

For byte-accurate design accounting, the working target is **128 GiB usable
payload** (`137,438,953,472 bytes`), matching four conventional 32 GB-labeled
RAM modules. This is an explicit engineering interpretation of the 128 GB-class
goal. It is not a claim that a decimal 128 GB SSD supplies that capacity.
ECC, spares and metadata require additional raw cells.

The normalized tuple `{channel, slot, rank, bank_group, bank, row, column,
byte_lane}` maps to a 37-bit backing-byte address. Keep channel and slot bits;
discarding them aliases logical modules. This mapping is internal to the
endpoint, not a CPU physical-address decoder or a final physical-cell layout.

Implement only the combinational address mapper at this stage, with a formal
harness, generic synthesis and an alias-fault negative control. HDL is hardware
design; its optional verification tool does not become host software or a
software memory path. The existing simulator and host software stay unchanged.

## Remaining design gates

The DDR4 memory-side PHY, SPD personalities, command/mode and open-row state,
dual-channel scheduling, actual backing array, ECC/wear and power-loss circuitry
remain unqualified. No final SPD image, pin assignment, FPGA/ASIC package,
schematic, PCB or memory part is selected. In particular, this decision does
not qualify ordinary SSD/NAND timing or automatic motherboard acceptance.

[The controller design](../hardware/shared-array-controller.md),
[service budget](../hardware/shared-array-service.md) and
[hardware verification report](../reports/shared-address-proof.md) record the
implemented boundary and the next required evidence.

Subsequent work: [ADR 0010](0010-normalized-row-tracking.md) adds normalized
open-row metadata as a separate HDL block. It does not change this address
map or qualify the PHY, complete command behavior, payload array or timing.
