# Evidence register and measurement plan

This register separates **targets**, **model assumptions**, **vendor
specifications**, **simulation results**, and **physically verified
measurements**. A successful test run establishes software behavior under
the tested assumptions. It does not turn those assumptions into device
specifications or physical measurements.

## Current evidence classes

| Class | Current content | What it establishes |
|---|---|---|
| Target | DRAM-free external nonvolatile main memory; DDR4-first host investigation with requested 128 GB-class total capacity; DDR3-class comparison and DDR5-class later goal; separate smaller component laboratory plan | Research intent and acceptance goals only; media, exact usable units and implementation unqualified |
| Mathematical target | 1,600 million transfers/s × 8 bytes/transfer = 12.8 billion bytes/s for the assumed 64-bit DDR3-1600 channel | Ideal payload-rate arithmetic; no sustained-throughput or DIMM-compatibility evidence |
| Model assumption | Configured read/write service and variation, banks, queues, bus, wear and optional energy/cost; separate controller clock/margins, commit boundary and interrupted-lane UNKNOWN policy | The explicit inputs and policies defining one experiment |
| Simulation result | Trace-derived latency/throughput, queueing, wear and optional energy/cost; separate controller handshakes, digital pin intentions and interruption ledger | Behavior of the implemented software models for those inputs, without physical validation |
| Formal hardware-logic check | Address-mapper proof; normalized bank-row RTL with cell assertions, 64 bank-state partitions, restricted routing checks, generic synthesis and fault controls; linked records give actual run status | Specified normalized logical properties only; no complete DDR4 protocol, physical timing, backing cells or host boot proof |
| Vendor specification | Selected MR5, EM064 octal and EMD CAS2 primary datasheets; conditional FPGA board manufacturer documentation | Published technical specifications; internal-buffer, electrical, thermal and persistence gates remain |
| Manufacturer research result | TSMC's embedded MRAM demonstration described in the expanded hardware review | Evidence of another manufacturer's research result; no accessible project macro, complete timing set or P8S measurement |
| Public price snapshot | Dated quantity-one board/chip distributor listings in the partial hardware BOM | Partial component subtotal only; complete budget, delivered cost, binding quotes and reserved stock are unknown |
| Physical measurement | None recorded in this repository | No fabricated module, component experiment, DDR3/DDR5 behavior, power-cycle test, or commodity-host compatibility is demonstrated |

See [the candidate comparison](devices/candidates.md) and
[catalog](devices/catalog.json) for reviewed evidence as of 2026-10-14.
The old bank-count report retains its original all-hypothetical inputs; it has
not been reclassified as a vendor-calibrated or measured result. The new
[component feasibility report](reports/device-feasibility.md) labels vendor
word-cycle evidence separately from request-cost calculations and replay.
The [controller report](reports/controller-demo.md) records a separate Python
diagnostic sequence and clock-edge interruption sweep, with source/implementation
hashes and UNKNOWN bytes. Completed-word retention is a software policy.
The [board review](hardware/board-selection.md) and [partial BOM](hardware/bom.json)
record conditional pin/rail feasibility and published prices, not an acquired
or tested prototype.

The 12.8 GB/s target uses decimal GB and is not 12.8 GiB/s. The present
documentation has no numerical DDR5 milestone; selecting one requires an
explicit interface and workload target. Generated workload defaults and
example CLI parameters remain illustrative assumptions, even when they
produce plausible-looking numbers.

[ADR 0008](decisions/0008-ddr4-first-host.md) and
[the DDR4 review](hardware/ddr4-transition.md) supersede the earlier DDR3
fixture/1 GiB organization without relabeling historical results. The DDR4
review adds primary motherboard/CPU, reference-DIMM and illustrative NAND
evidence. The user subsequently confirmed complete ordinary RAM replacement;
[the active DDR4 contract](hardware/ddr4-module-contract.md) resolves the earlier
SSD interpretation. Cell technology is still unqualified, and no DDR4
compatibility, performance, stock or physical result is established.

The later [shared-array design](hardware/shared-array-controller.md) fixes the
working capacity at 128 GiB usable for four conventional 32 GiB logical module
ranges. [The formal report](reports/shared-address-proof.md) records the first
implemented HDL component and its verification hashes. This changes the
hardware-logic evidence, not the empty physical-measurement register.
[The service budget](hardware/shared-array-service.md) remains calculated;
actual array/PHY timing, power, capacity and reliability stay unqualified.

[ADR 0010](decisions/0010-normalized-row-tracking.md) adds active-row metadata:
64 logical banks per channel, 17 row bits plus one open flag per bank. The
two-channel accounting is 288 bytes of control state, without payload storage.
[The row-state verification report](reports/open-rows-proof.md) distinguishes
unconstrained-address state checks from single-bank issue-routing checks.
Auto-precharge, complete DDR4 operation, physical timing and integration remain
open. Formal verification adds no physically measured latency or bandwidth.

## Requirements and evidence gaps

| Area | Simulator can explore | Evidence still required |
|---|---|---|
| DRAM-free design | Model contains no DRAM or payload cache | Bill of materials and controller architecture inspection, including buffers and disclosed SRAM |
| Random reads | Assumed service variation plus bank/bus queueing and locality; read latency distribution | Exact-part timing conditions and physical end-to-end latency measurements, including controller/host overhead |
| Random writes | Assumed service variation plus queueing and transfer; write latency distribution | Program behavior, physical granularity, write completion and persistence semantics, physical latency measurements |
| Bandwidth | Delivered read/write payload divided by the full workload completion window; bank and bus bottlenecks | Sustained physical traffic with disclosed size, locality, mix, concurrency, protocol/ECC overhead, and thermal conditions |
| Endurance | Per-line abstract cycle counts and assumed threshold crossings | Exact-part cycling conditions, actual write amplification, wear management, and observed error/failure criteria |
| Density | No cell area or fabrication model | Verified cell/device density, package geometry, manufacturable yield, and integration limits |
| Capacity | A configured finite address space | Available exact-part capacities, realizable bank/controller wiring, addressing, packaging, and thermal/power budgets |
| Cost | Assumed media-only USD per decimal GB × configured capacity; separate dated board/chip public listing subtotal | Complete part/assembly budget, controller/ECC overhead, yield and delivered-cost conditions; binding quotes remain unknown |
| Energy | Assumed operation and payload-transfer energy plus module background power over the simulated completion window | Read/write/idle energy or power under stated conditions; controller/interface overhead and measured workload energy |
| Retention | No retention or temperature-aging model | Exact-part guarantees and conditions; power-off, temperature, and aging tests with error statistics |
| Power-loss recovery | Bank-model completion timestamp; separate controller model preserves completed words, marks active selected lanes UNKNOWN and discards volatile acknowledgements | Physical interruption tests, torn-write detection, metadata consistency, persistence domain/barriers, and recovery procedure |
| Host/DIMM compatibility | No pin, electrical, command, training, or firmware model | Applicable standard requirements, electrical/protocol validation, signal integrity, training/boot and host integration tests |

## Vendor specification record

For every candidate, record all of the following before using a value as a
vendor specification:

- Exact technology, manufacturer, part number, density, package, and interface.
- Primary datasheet or standard URL, document title/revision, retrieval date,
  page/table identifier, and any access or license restriction.
- Read and write timing separately, access/burst size, timing definition, and
  voltage, temperature, load, concurrency, and operating mode conditions.
- Endurance unit and failure criterion, retention conditions, power/energy
  conditions, and whether any number is typical, minimum, maximum, or a
  guarantee.
- A conversion note explaining how each source parameter maps into the
  simulator and which missing costs remain assumed.

Do not combine latency from one product line with density or interface from
another. A DDR-derived interface is not evidence of commodity DIMM pin,
protocol, firmware, training, or boot compatibility.

[Research leads](research.md) link Everspin, JEDEC, and CXL home pages.
Those home pages are leads, not citations supporting numerical claims.
Reviewed exact-part primary documents are tracked in [the catalog](devices/catalog.json).
No JEDEC compatibility study, cell-area/die-density evidence, procurement
quote or P8S hardware measurement has been completed.

The 2026-10-15 [additional-part review](hardware/fast-nvm-parts.md),
[CXL review](hardware/cxl-route.md) and [route decision](hardware/route-selection.md)
extend the source evidence without changing the historical model inputs.
The endurance sensitivity in the route decision is arithmetic under explicit
uniform-wear assumptions, not a prediction of any research device's lifetime.
New source provenance is recorded in the
[additional-part ledger](hardware/fast-nvm-sources.json) and
[route ledger](hardware/route-sources.json). No exact stock zero-DDR CXL boot
configuration has been verified; this review does not claim all such systems
are impossible. The local supplier request remains unsent.

The [endpoint specification](hardware/endpoint-architecture.md) adds calculated
functional pin/data-width budgets and proposed command/training duties.
[The IP review](hardware/endpoint-ip-review.md) separates a custom LPDDR-based
supplier lead from DDR3 verification-model offerings. Neither is selected or
licensed. [The physical acceptance plan](hardware/physical-acceptance.md)
provides separate component, DDR-pin and unchanged-host gates, all NOT RUN.
[Their source ledger](hardware/endpoint-sources.json) records primary evidence
and excludes unverified physical/production-use claims.

Important conversion limits: MR5 word-cycle timing must be multiplied by
actual transfer beats; EM064 cycling uses aligned 32-byte units and its write
cache completion needs a controller persistence boundary; EMD cycling counts
page accesses rather than writes, and its retention/store semantics cannot
be represented by the generic line-write budget. Undisclosed internal buffer
technology is a DRAM-free architecture gate rather than an assumed SRAM fact.

## Reproducible simulation record

Each comparison should retain the command/configuration, simulator revision,
workload source or trace contents, seed, and all model assumptions. Include
read/write counts and bytes, size, arrival process, locality, address space,
bank mapping, service distributions, policy, bus rate, turnaround delay,
endurance threshold, and write amplification. State the measurement window
and percentile definition alongside the reported statistics.

Service draws use separate read and write seeded streams, sampled before
scheduling in input order; changing bank count preserves those draws. The
result list retains input order even when arrival times are unsorted. Latency
percentiles use nearest rank: sorted latency at index `ceil(p * count) - 1`.
Both scheduling policies preserve stable arrival order within each modeled
line; read priority operates across independent eligible lines. Equal-time
same-line requests retain input order. This conservative dependency rule
does not model CPU cache coherence, atomics, host memory consistency, or
persistence ordering.

Label every result **illustrative simulation, not a hardware benchmark**.
Compare like-for-like workloads across bank counts and policies. Distinguish
offered workload rate from delivered payload rate. Wear concentration on one
line and total write traffic are different quantities. A counter exactly
equal to the endurance limit is permitted; a strictly larger counter flags
an over-budget write while accounting continues. This is an assumption-driven
warning, not an observed device failure. Write amplification multiplies
wear and write energy, not modeled service time or payload traffic. Include
any desired timing effect in the per-request write-service assumption.

Optional total energy in nJ is calculated as
`read_count * read_energy_nj + write_count * write_amplification * write_energy_nj
+ payload_bytes * bus_energy_pj_per_byte / 1000 + duration_ns * idle_power_mw / 1000`.
All four energy inputs must be supplied; a missing input leaves total energy
unknown. The read value is per logical read, the write value is per assumed
cycle, and background power applies over the first-arrival to final-completion
window. Allocate background versus operation energy consistently to avoid
double counting. Cost, when both inputs exist, is
`capacity_bytes / 1e9 * cost_per_gb`, an assumed media-only USD estimate that
excludes controller, PCB, ECC, packaging, yield, and qualification. Neither
calculation supplies evidence of a physical device or vendor quote.

## Physical measurement record

A future measurement record must identify the tested component/module,
controller and firmware revisions, wiring and interface, equipment and
calibration, environmental conditions, workload, repetitions, raw data, and
analysis method. Label measured timing boundaries precisely: a cell/device
access, a controller completion, a host-observed memory transaction, and a
durable write are distinct observations.

For power-loss work, record when power was interrupted relative to a write,
how persisted data and metadata were checked after restart, and whether
partial writes or recovery errors occurred. For endurance work, record the
physical address/granularity, cycle count, temperature, pattern, and error
criterion. A component evaluation board result cannot by itself validate a
module or commodity DDR3 DIMM slot.

Hardware acquisition, paid standards access, and spending require explicit
user authorization under [AGENTS.md](../AGENTS.md). This register requests no
purchase and records no completed physical experiment.
