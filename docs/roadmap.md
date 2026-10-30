# Roadmap

> **Active direction (2026-10-29):** the project now targets **NCARD**, a networked local-inference card, named **P8S Moexa** since 2026-10-30 ([ADR 0015](decisions/0015-product-name-p8s-moexa.md)). See [ADR 0011](decisions/0011-ncard-pivot.md) and [the scaling estimate](reports/ncard-scaling.md). The P8S material below is retained as reference.

Active scope: [hardware replacement with unchanged host software](decisions/0005-hardware-only-product.md).
The user delegated selection of the motherboard, CPU and supporting components.
[ADR 0008](decisions/0008-ddr4-first-host.md) and
[the DDR4 review](hardware/ddr4-transition.md) now select a provisional
DDR4 fixture, investigate 2133 MT/s and record a 128 GB-class capacity objective.
The earlier DDR3 host and organization are superseded. Earlier software milestones below record completed engineering work;
they are not the current product deliverable.

1. **Phase 0: Evidence & feasibility.** Extract candidate NVM datasheet parameters; qualify the active DDR4 host/interface, accessibility and costs; retain the earlier DDR3 analysis as reference.
2. **Phase 1: Simulation.** Deterministic banked-memory model, then trace-driven reads/writes, address locality, scheduling, throughput and latency sweeps.
3. **Phase 2: Component proof of concept.** Acquire accessible commercial NVM evaluation hardware only after a design review; demonstrate power-cycle retention and raw access latency.
4. **Phase 3: Controller prototype.** Implement FPGA/controller interface; measure real sustained read/write bandwidth, latency, endurance and power.
5. **Phase 4: Host feasibility.** Explore compatibility with supported memory interfaces and possibly experimental RISC-V/FPGA hosts, without assuming stock PC DIMM compatibility.
6. **Long term.** Scale density/capacity and compare DDR3-class then DDR5-class performance; assess manufacturing economics.

Milestone capacities (tentative): 4–32 MB → 128 MB → 1 GB → 8–16 GB → 256 GB+; these are aspirations, not committed specifications.

## Current progress and next research work

Phase 1 now includes CSV replay, configurable synthetic locality/mixes, stable
event scheduling, seeded read/write latency variation, bank and half-duplex bus
queues, endurance accounting and deterministic tests. A reproducible
[bank-count report](reports/bank-comparison.md) explores assumptions; it is not
a completed physical performance milestone.

Phase 0 remains open. Initial primary MRAM evidence and conversion gaps are in
[the candidate comparison](devices/candidates.md), with a provisional
functional component/interface choice in [ADR 0002](decisions/0002-first-component-prototype.md).
The user has no hardware yet; [the prototype plan](prototype-plan.md) is a
design/measurement plan, not a fabricated prototype. The separate
[controller model and experiment](controller.md) now verify proposed request
handshakes, byte lanes, phase timing and interruption bookkeeping in software.
[The conditional board selection](hardware/board-selection.md) and partial BOM
record pin feasibility and dated public board/chip prices, with electrical,
thermal and unpriced items still open.

Next establish a viable NVM hardware interface to the selected stock PC host,
then design/review controller circuitry, carrier and power-off protection and
complete the budget. The Cmod/MR5 fixture is a separate component experiment,
not a demonstrated PC replacement. Resolve persistence/internal-buffer gaps
for any alternative and define DDR3-class latency acceptance conditions. Then measure a
component/controller with a disclosed DRAM-free architecture, raw traces and
power-loss tests. No hardware acquisition, spending or remote push is authorized
by these software milestones. DDR5-class work remains a later goal.

[ADR 0006](decisions/0006-ddr3-hardware-feasibility.md) records the first
hardware feasibility decision. It previously targeted a 1 GiB single-channel PC module,
but none of the reviewed part/controller routes is qualified. Resolve the
NVM bank and memory-side endpoint timing before selecting a larger FPGA,
fabricating a DIMM PCB or treating the PC fixture as an order-ready system.

[ADR 0007](decisions/0007-expanded-hardware-route-screen.md) records the expanded
hardware screen. Public discrete NETSOL/RAMXEED evidence does not close the
cold-access gap; fast embedded MRAM requires custom-silicon qualification and
a lifetime/write-service screen. CXL remains unqualified for complete external
RAM replacement. Use [the route decision](hardware/route-selection.md) and
[unsent supplier packet](hardware/supplier-packet.md) to evaluate a specific
array and memory-side endpoint together before schematic/BOM commitment.

The [endpoint hardware specification](hardware/endpoint-architecture.md) adds
the functional pin count, burst/parallel-path calculations, training and
write-state duties. The [endpoint IP review](hardware/endpoint-ip-review.md)
adds a custom-development supplier lead; its LPDDR offering is not a DDR3
selection. Follow the [staged physical acceptance plan](hardware/physical-acceptance.md)
for isolated component, full DDR3 command tester and frozen stock-PC evidence.
All cases are NOT RUN; qualification limits and actual array/PHY still remain open.

The user's later DDR4 request supersedes those DDR3 implementation details.
The transition review verifies a four-slot 128 GB-total fixture, separates that
capacity from a single DIMM, and rejects an unsupported SSD/NAND-to-RAM adapter
assumption. Rework DDR4 endpoint/training/power limits and supplier questions;
the 128 GB-class end goal is not a requirement to fabricate that capacity first.

[ADR 0009](decisions/0009-shared-array-controller.md) now develops the shared-array
proposal. The working accounting target is four 32 GiB logical modules and
128 GiB usable payload. The [address-wiring RTL](../hardware/rtl/p8s_backing_address.sv)
passes [formal and generic synthesis checks](reports/shared-address-proof.md),
including a deliberately broken alias control. This does not qualify physical
memory access. Resolve [actual two-channel service](hardware/shared-array-service.md)
and DDR4 endpoint/array evidence using [the revised inquiry packet](hardware/supplier-packet-ddr4.md)
before pin/package/circuit fabrication decisions. No physical tests have run.

[ADR 0010](decisions/0010-normalized-row-tracking.md) advances the HDL to active-
row metadata and ordered normalized command positions for 64 banks per channel.
[Its report](reports/open-rows-proof.md) records cell transitions, all bank-state
partitions, restricted routing checks and deliberate fault controls. Complete
auto-precharge/mode/training, mixed-bank data-path integration, real command
capture deadlines, the memory-side PHY and actual NVM service remain open.
The logical metadata is not a row-payload cache or a measured RAM prototype.
