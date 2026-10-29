# ADR 0008: Start the host investigation with DDR4

Status: user-directed interface change, 2026-10-15; unbuilt and unmeasured.

## Decision

The user requested a DDR4 starting point, a motherboard supporting a slower
memory mode and a 128 GB-class capacity objective. This supersedes the DDR3
fixture selection in ADR 0005 and the active DDR3 interface/1 GiB organization
in ADR 0006. Those documents and their calculations remain historical evidence.
It does not establish that DDR4 testing, IP or NVM fabrication will be easier.

Provisionally select ASUS PRIME B460M-A (original model) with a non-F Intel
Core i3-10100. Investigate DDR4-2133, the lowest rate advertised by that board;
actual stock CPU/BIOS/SPD training remains untested. Its 128 GB limit is total
across four slots, not a single 128 GB DIMM. No order or price is approved.

Preserve DRAM-free module construction and unchanged host firmware, OS,
drivers and applications. DDR3-class performance remains a comparison target;
a slower bring-up must be labeled separately. DDR5-class remains long term.

The user subsequently clarified that the product is completely RAM: 128 GB-class
ordinary main memory replacing external DDR, not an SSD conversion. Record
that functional requirement in [the DDR4 product contract](../hardware/ddr4-module-contract.md).
Exact usable bytes, cell technology and module organization remain engineering
gates, not an unresolved choice between RAM and storage. NAND analysis is
background evidence for a rejected shortcut, not an active donor-SSD requirement.

## Consequences

[The DDR4 transition review](../hardware/ddr4-transition.md) records primary
host evidence, capacity and timing boundaries, and the SSD/NAND feasibility
gap. A complete DDR4 memory-side endpoint and qualified array are still needed.
Do not reuse DDR3 pin counts, SPD bytes, state/timing tables or supply assumptions
as a DDR4 design. Existing DDR-derived MRAM is not automatically compatible.

The next design work must qualify DDR4 electrical/protocol/training behavior
and usable capacity together with the NVM read/write service. No new simulator,
host software, test code, RTL, board or fabricated measurement is produced by
this scope change. External supplier drafts need revision before any later
authorized contact.
