# ADR 0002: First component and main-memory prototype

Status: provisional design decision, 2026-10-14. No purchase, PCB fabrication,
physical validation, or product-release decision has been made.

Scope clarification: [ADR 0005](0005-hardware-only-product.md) requires the final
product to work with unchanged host software. This decision remains a separate
component/controller experiment; its soft CPU and test memory map are not the
finished PC product interface.

## Context

P8S NVM-1 must remain a DRAM-free nonvolatile main-memory research program,
targeting DDR3-class performance first and DDR5-class behavior eventually.
The user has no FPGA or MCU board yet. Existing simulation inputs were
hypothetical, so candidate-device parameters and request granularity must be
verified before defining hardware. The first component experiment should make
loads, stores, byte writes and power-cycle behavior easy to observe.

## Decision

Provisionally select **MR5A16ACYS35**, a parallel Toggle MRAM component, for the
first functional prototype. Use one device initially and design the controller
interface so a later wider bank can be evaluated. This selection is conditional
on an acceptable board/PCB design, electrical review and an actual procurement
quote. It is not an order or a claim that this device can meet the DDR3 target.

The source evidence and alternatives are in [the candidate comparison](../devices/candidates.md)
and [machine-readable catalog](../devices/catalog.json). Treat the datasheet
word cycle as device transaction cost; do not apply it to an entire CPU line.
Chips accessed in lockstep widen one bank. Additional independent banks require
independent usable interfaces/controller resources; adding chips to a shared
bus does not automatically produce simulated parallelism.

Use an FPGA controller and an experimental soft CPU for the functional
main-memory milestone. Put ordinary program/data/stack/heap traffic in external
MRAM during the test. Disclose FPGA configuration storage and any small SRAM
boot ROM, CPU cache, metadata or register storage. No DRAM die, DRAM cache or
FPGA SRAM payload cache may serve as the replacement memory module. Diagnostic
access alone establishes component behavior, not CPU main-memory replacement.

Compare **EM064LXOAB320IS2T** separately for its capacity and lower pin-count
octal interface. Command framing, dummy cycles, deselect intervals and write
wear units must be modeled explicitly. Do not equate the advertised streaming
rate with small random-request throughput.

Keep **EMD4E001G16G2-150CAS2** as a later density/controller investigation. Its
page-buffer durability semantics, retention/access-cycling conditions and
undisclosed internal buffer technology require additional evidence. The current
simulator does not implement its command protocol, STORE scheduling or retention
maintenance. Neither its package nor its DDR-derived protocol establishes
commodity DDR3/DDR4/DDR5 DIMM compatibility.

## Consequences and gates

This prototype tests functional main-memory semantics and recovery at a small
capacity. Its component-cycle performance is substantially below the DDR3
bandwidth target; wider or faster technology and a viable host interface remain
separate research decisions. Documenting that gap preserves the performance
objective instead of presenting a component proof as the finished product.

Follow [the prototype plan](../prototype-plan.md) for FPGA/board requirements,
timing margins, memory map, recovery boundaries, tests and measurement records.
Before acquisition, verify the full BOM, controller I/O voltage/pin budget,
source changes, actual cost and stock. Spending, hardware orders and remote
pushes require explicit user authorization under [AGENTS.md](../../AGENTS.md).

No hardware performance, retention, endurance lifetime or recovery measurement
is recorded. Component-cycle calculations and software replay remain theoretical.
