# Candidate architecture — exploratory

Active host direction: [DDR4 first](decisions/0008-ddr4-first-host.md), with
a slower supported mode and a requested 128 GB-class total-capacity objective.
[The transition review](hardware/ddr4-transition.md) records the provisional
fixture and why SSD/NAND capacity does not establish ordinary RAM behavior.
The DDR3-specific implementation notes below are historical and do not supply
a DDR4 pinout, SPD, timing or power design.

The active [shared-array controller design](hardware/shared-array-controller.md)
and [ADR 0009](decisions/0009-shared-array-controller.md) develop the user's
single-assembly/four-socket proposal. Address wiring and a normalized per-bank
row-state subset now have HDL and verification records; the memory-side PHY,
complete command/training logic, scheduler and NVM remain unqualified. See
[the address proof](reports/shared-address-proof.md) and
[row-state proof scope](reports/open-rows-proof.md).

```text
Existing CPU + SRAM caches
          |
Host memory protocol / supported experimental interface [TO BE DECIDED]
          |
Nonvolatile memory controller (command mapping, ECC, scheduling)
          |
   +------+------+------+------+
   |      |      |      |      |
  NVM    NVM    NVM    NVM   ...
 bank 0 bank 1 bank 2 bank 3
```

## Research hypotheses
- Parallel banks can improve aggregate throughput with adequate independent requests; they cannot eliminate individual memory-cell latency.
- Existing STT-MRAM is a candidate for a low-capacity proof of concept. ReRAM and PCM are alternatives subject to specifications and availability.
- No DRAM buffer is allowed in the module. SRAM within a controller must be disclosed and cannot be presented as bulk replacement DRAM.

## Unresolved major blockers
- JEDEC-compatible DDR3 timings and command behavior vs NVM physical response.
- Host memory training, firmware and address mapping on ordinary commodity motherboards.
- Economic density vs NAND, MRAM area/cost scaling.
- Nonvolatility semantics for processor caches and writes in flight.
- Signal integrity, power rails, refresh-related controller assumptions and ECC.

## Interface decision
Do not commit to a commodity DIMM PCB until a standards/compatibility study demonstrates feasibility. Early prototype may expose a PCIe or FPGA interface for measurement, without claiming it is a DDR replacement.

Under [ADR 0005](decisions/0005-hardware-only-product.md), the product must work
as ordinary main memory with unchanged host applications, OS, drivers and
firmware. PCIe diagnostics and the FPGA/soft-CPU fixture are laboratory paths;
neither is acceptance evidence for that product. The provisional
[DDR3 PC test host](hardware/basic-host.md) defines a compatibility investigation,
not an already supported interface. Protocol translation and required cell
maintenance must be solved by the hardware design.

## Current software architecture

[ADR 0001](decisions/0001-trace-simulator.md) records the exploratory timing
model. Each bank owns one request until completion; reads perform modeled
media service before transfer, writes transfer before media service. A shared
half-duplex payload bus makes bandwidth and direction-change assumptions
explicit. FIFO is the default policy; read priority is an optional experiment
with no starvation guarantee. Requests sharing a modeled line retain arrival
order; read priority acts across independent lines. This rule does not establish
full host memory consistency. No DRAM, payload cache or SSD layer is modeled.

CSV arrivals are open loop. Software queues are unbounded bookkeeping, not a
hardware buffer design. Physical SRAM, bank latches, ECC and controller storage
must be disclosed in a later implementation. Different addresses mapping to
different banks do not prove actual independence in a chosen device.

The commodity-host interface remains undecided. Numerical bank parallelism
does not address pinout, voltage, timing/commands, training, SPD, boot firmware,
signal integrity, cache coherence or persistence domains. The simulator does
not represent DDR3 or DDR5 protocol execution.

## Provisional functional prototype

[ADR 0002](decisions/0002-first-component-prototype.md) proposes an FPGA/soft-CPU
main-memory experiment using one exact parallel MRAM component. It records
why this first functional step does not satisfy the DDR3 bandwidth goal and
why higher-density DDR-derived and serial parts need independent persistence
and internal-buffer review. A complete board, PCB, controller and BOM have
not been built or validated. See [the prototype plan](prototype-plan.md).

[ADR 0003](decisions/0003-controller-simulation.md) defines a separate
single-request x16 behavioral controller. Its [contract](controller.md) and
[diagnostic report](reports/controller-demo.md) distinguish word completion,
held acknowledgements and UNKNOWN byte lanes after interruption. This is a
software reference for later RTL, without a soft CPU or implemented host bus.
[The conditional board selection](hardware/board-selection.md) budgets 42 MRAM
signals on direct FPGA GPIO; it does not establish a routed or timed design.
