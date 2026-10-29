# Controller and PHY options for a replacement DIMM

**Historical DDR3 review:** the active host investigation is now
[DDR4 first](ddr4-transition.md) under [ADR 0008](../decisions/0008-ddr4-first-host.md).
The memory-side/controller-side distinction remains applicable; DDR3-specific
IP, electrical and timing details are not a qualified DDR4 design.

Review: 2026-10-14. **Interface-role analysis; no selected endpoint IP,
implemented FPGA logic, timing closure or physical measurements.**

The PC's integrated memory controller drives commands to a DIMM. P8S must be
the **memory-side endpoint** on that link and supply data/strobes within the
host's programmed timing. A second controller that also drives commands is
not the required circuit.

| Option | Evidence and decision |
|---|---|
| AMD 7-series MIG | [UG586](https://docs.amd.com/r/en-US/ug586_7Series_MIS), v4.2, 2024-11-13, Core Architecture: FPGA user logic connects through a controller/PHY to external DDR SDRAM. Its [AXI slave](https://docs.amd.com/r/en-US/ug586_7Series_MIS/AXI4-Slave-Interface-Block) is the application-side interface, not a DDR3 memory endpoint. Reject unmodified MIG as the PC-facing DIMM circuit. |
| Cmod A7-35T | Its 52 exposed digital GPIO and 3.3 V banks were selected for the 42-signal asynchronous MR5 fixture. Even 64 DQ signals alone exceed that exposed budget. [AMD's Artix 7 page](https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-7.html) advertises DDR3-1066 support, not a qualified 1333/1600 memory endpoint. Retain for component work only. |
| Different FPGA with custom endpoint | Possible research route; package, I/O standard, input/output timing, DQS capture/launch, host-clock behavior and device-side protocol implementation must be established. No board or endpoint IP is selected. |
| Custom ASIC / integrated NVM | Product investigation route, conditional on an identified memory-side PHY and a bank that meets cold-read/write budgets. Process, IP license, fabrication, yield, power, cost and qualification are unknown. |

These are engineering decisions from published roles/capabilities, not a claim
that programmable logic can never emulate memory. No commercially supported
DDR3 memory-endpoint implementation suitable for this host was identified in
the reviewed evidence. A controller license or datasheet must establish that
role explicitly before a board is selected.

## Required hardware evidence

- Host-facing 240-pin non-ECC UDIMM electrical/protocol design: 64 DQ, byte
  strobes/masks, clock, bank/address, rank and control signals, plus SPD.
- Qualified 1.5 V I/O banks, reference/termination, signal-integrity and routing
  budgets. A generic bidirectional voltage translator is not a DDR PHY.
- Hardware handling of reset, mode registers, training, calibration, ODT and
  power modes on the actual unchanged host. An FPGA must be configured and
  ready before the host initializes memory; configuration sequencing is open.
- A complete bounded read/write service design. The behavioral controller's
  ready/valid wait states cannot be substituted for DDR3 timing.
- All buffers disclosed. No DDR DRAM cache; no full SRAM copy of the working
  set presented as a nonvolatile-cell main-memory result.

Follow [the module contract](module-contract.md) and
[feasibility decision](feasibility-decision.md). No FPGA purchase or PCB layout
is justified by a controller product name alone.

## Follow-up: 2026-10-15

[The endpoint specification](endpoint-architecture.md) now decomposes command,
training, fixed-deadline read, masked-write and persistence responsibilities,
with calculated signal/data-path budgets. These remain proposed hardware
requirements, not implemented circuitry. [The IP review](endpoint-ip-review.md)
identifies Green Mountain Semiconductor as a concrete custom-development lead;
its public memory-side offering uses LPDDR, so DDR3 remains unqualified.
SmartDV's synthesizable DDR3 transactor is a protocol verification lead, not
evidence of an at-speed physical DIMM endpoint.

[The supplier packet](supplier-packet.md) includes an unsent GMS inquiry.
[The physical acceptance plan](physical-acceptance.md) separates component,
DDR-command-tester and unchanged-host replacement evidence; no gate has run.
