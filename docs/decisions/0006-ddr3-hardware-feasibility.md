# ADR 0006: Gate the PC module on NVM and memory-side interface feasibility

Status: hardware research decision, 2026-10-14. No fabricated or qualified module.

## Decision

Keep the unchanged-host scope of ADR 0005 and select a 1 GiB, single-channel DDR3
module as the first PC investigation target. It must ultimately meet the
DDR3-1600-class target; an earlier 1333 interface experiment is labeled separately.

Reject a direct/glue-only MR5 DIMM route, an unmodified AMD MIG used as a memory
endpoint, and an unqualified ST-DDR3 module purchase. Published evidence does
not establish the required cold-read deadlines, organization and host operation.
This decision does not assert that a custom NVM design is impossible.

The Cmod/MR5 circuit remains a separate component laboratory plan. Its future
bench measurements cannot by themselves qualify the PC-facing module. No larger FPGA, bank,
SPD image or PCB is selected until a credible endpoint/array design is identified.

## Evidence and next hardware gate

[The candidate review](../hardware/ddr3-nvm-candidates.md),
[controller-role review](../hardware/controller-options.md) and
[first-principles decision](../hardware/feasibility-decision.md) record sources
and the gaps. [The module contract](../hardware/module-contract.md) defines the
target without inventing missing components, performance or compatibility.

Next obtain exact NVM cold-access/capacity evidence and a memory-side PHY/controller
implementation or license with usable timing bounds. The
[vendor question sheet](../hardware/vendor-evidence-questions.md) is prepared
but unsent. Then produce the electrical schematic, power/isolation/thermal
budget, pin/routing plan and complete BOM for review before any authorized
acquisition. Do not commit a fabrication-ready design around an unproved data path.

No host software, simulator or tests are changed by this hardware decision.
