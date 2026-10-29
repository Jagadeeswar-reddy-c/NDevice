# ADR 0005: Hardware replacement with unchanged host software

Status: user-directed product scope, 2026-10-14. Unbuilt and unverified.

## Context

The user clarified that P8S NVM-1 should change hardware and let existing
software use it as ordinary main memory. The user also delegated selection
of a basic motherboard, CPU and supporting hardware. This authorizes design
and selection, without an order or expenditure.

Earlier simulator and controller work is engineering evidence only. The
FPGA/soft-CPU experiment in ADR 0002 does not establish an unchanged-PC product.

## Decision

Target replacement of external DRAM with nonvolatile cells while application
binaries, OS/kernel, drivers and host firmware remain unchanged. No mandatory
memory driver, swap layer, special application API or software-managed working
set is part of the product. Preserve the DRAM-free module constraint and the
DDR3-class first performance target, with DDR5-class behavior a later goal.

Any protocol translation, timing control, memory addressing, error handling
or required cell maintenance must be implemented within a qualified hardware
design. FPGA configuration, if used, implements module circuitry; it does not
establish a compatible host interface or authorize changes to host software.

Select the ASUS H81M-K with Intel Core i3-4130 as a provisional DDR3 PC
compatibility test host, subject to the source and acquisition checks in
[the basic host plan](../hardware/basic-host.md). This is a test-platform choice,
not evidence that a P8S module works in its DIMM slots. Its normal reference
DRAM is test equipment and cannot act as a hidden cache or substitute during
the full memory-replacement acceptance test.

The Cmod A7/MR5 plan remains a separate component/controller laboratory fixture.
Its custom memory map, cache-disable procedures and recovery journal are test
conditions, not requirements imposed on users of the final PC product.

## Hardware acceptance

Establish electrical/protocol compatibility, supported capacity/organization,
SPD discovery, memory initialization/training and sustained timing before
claiming use in the selected host. Verify stock-host boot and ordinary loads,
stores, caches, DMA, ordering and atomic operations against the replacement
hardware. Physically measure reads and writes, bandwidth, energy, retention,
endurance behavior and power-loss recovery, and inspect the DRAM-free module.

Retaining cell contents does not imply automatic restoration of applications
after a normal OS reboot. An unchanged application/OS need not interpret retained
bytes as recoverable state. Special persistence APIs or software recovery
would be a separate scope requiring an explicit user decision.

## Immediate work

Focus on the host interface, viable NVM bank/controller, schematic, supply and
isolation, layout and complete hardware cost. No simulator, test or host-software
changes are part of this scope update. Existing models remain reference material.
The [interface feasibility gates](../hardware/interface-feasibility.md) record
the selected host's capacity, electrical/protocol and read/write timing gap.
The MR5 device and Cmod GPIO interface have not established a DDR3-compatible
replacement. No purchase, fabrication or physical validation is recorded.
