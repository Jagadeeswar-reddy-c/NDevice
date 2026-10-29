# ADR 0007: Qualify array and endpoint together before selecting silicon

Status: hardware research decision, 2026-10-15. No P8S fabricated hardware.

## Decision

Keep ADR 0005's unchanged-host, full external-RAM replacement scope and
ADR 0006's 1 GiB DDR3 investigation target. The expanded discrete MRAM, FeRAM
and ReRAM review does not supply a qualified array. Do not advance a PC-module
PCB around those parts based on aggregate bandwidth or page-hit timing.

Retain fast embedded MRAM plus a memory-side endpoint ASIC as a **conditional
supplier qualification route**, not a selected implementation. Require an
accessible, specific macro and PHY/controller with guaranteed cold reads,
sustainable writes, suitable endurance and a DRAM-free persistence design.
The manufacturer research read demonstration is not an orderable component
or proof of those combined conditions.

CXL is an alternative research interface. No reviewed exact stock host has
established cold boot with all external DDR removed and ordinary unchanged
software use. DDR-backed CXL expansion cannot complete the replacement goal.
Do not select or acquire a CXL server on the basis of that partial result.

## Consequences

[The route decision](../hardware/route-selection.md) records the expanded
evidence, timing and endurance screens. [The supplier packet](../hardware/supplier-packet.md)
turns missing data into a reviewable inquiry and qualification matrix. It is
unsent; no external communication, spending or agreement is authorized here.

After a specific array/endpoint proposal passes the gates, proceed to actual
electrical/power/pin design and complete costs. Until then, the Cmod/MR5 plan
remains a separate component experiment, and simulation results remain
illustrative. This decision changes no host software, simulator, tests or RTL.
