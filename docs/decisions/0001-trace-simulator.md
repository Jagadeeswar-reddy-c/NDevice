# ADR 0001: Trace-driven bank and payload-bus simulator

Status: accepted for exploratory software modeling; no hardware feasibility decision.

## Context

P8S NVM-1 researches a DRAM-free external main-memory module. DDR3-class
behavior is the first performance goal; DDR5-class behavior is a later goal.
The former independent-bank model omitted a shared transfer bottleneck and
could not represent a supplied workload's locality or arrival order. A useful
first experiment must distinguish queueing, assumed cell service, transfer
time, and concentration of write wear without introducing a DRAM cache.

## Decision

Use a standard-library, discrete-event model with configurable address capacity
and open-loop request arrivals. The CLI defaults to finite capacity; the API
can leave capacity unknown. A trace specifies arrival time, byte address,
read/write operation, and optional payload size. Requests must fit within one
modeled line. Generated workloads provide configurable write fraction,
arrival spacing, and uniform, sequential, or hotspot address locality.
Scheduling orders arrivals by time, retaining input order for equal times;
the result list retains the original input order.
These are offered memory requests; the model does not simulate an application
or a CPU's dependency-limited request generation.

Map a line to a bank by `(address // line_bytes) % bank_count`. A bank owns one
transaction until its completion. A read uses cell service followed by a
shared payload-bus transfer; a write uses the transfer followed by cell
service. Banks can overlap work while the bus serves at most one transfer.
Model the bus as half duplex with configurable payload bytes per nanosecond
and a full delay whenever consecutive transfers change read/write direction,
including after an idle interval. This is an abstract switching penalty,
not a DDR timing constraint that can be satisfied during idle time. The
legacy API defaults to an unlimited bus; the CLI has an explicit payload-rate
assumption. This abstract data path is
not a DDR command sequence or a validated controller design.

Preserve stable arrival order within each modeled line, including equal-time
input order. Only the oldest outstanding request for a line may enter a
bank; it remains that line's head until completion. This conservatively
preserves read-after-write and write-order dependencies, including partial
accesses to the same line. Provide FIFO and read-priority scheduling across
eligible independent line heads sharing a bank, and across ready bus
transfers. Read priority is a policy experiment and can delay eligible
writes under a continuing stream of reads to other lines. Neither policy
establishes a maximum latency bound for arbitrary arrivals. Queue capacity
and host backpressure are not modeled; overload therefore produces growing
simulated queueing latency.

Use separately configurable read and write cell-service assumptions. Sample
bounded integer uniform variation from a fixed pseudorandom seed so results
and tests are reproducible. Sample service times in input order before
scheduling, using separate read (`seed`) and write (`seed + 1`) streams;
bank-count and policy comparisons therefore reuse the same service samples.
Random variation describes an assumed distribution;
it is not a measured latency distribution or an assertion about any MRAM
part. Report read and write end-to-end latency separately, including queueing
and transfer time, alongside bandwidth and resource utilization. Percentiles
use nearest rank: sorted latency at index `ceil(p * count) - 1`.

Track write wear per modeled line, with an explicit write-amplification
assumption and an optional endurance threshold. There is no wear leveling,
bad-cell substitution, or ECC correction. One line is the assumed physical
wear-accounting unit; actual devices can program a different granularity or
use different internal write algorithms. Counter crossings identify an
assumed wear budget being exceeded, not measured failure of a cell or device.
Exactly the configured cycle limit is allowed; only a larger counter flags
an over-budget write. Accounting continues after a flag. Amplification
multiplies wear and write-energy accounting, not service time or bus bytes;
the configured write service is the total assumed media delay per logical
request, including any desired internal programming overhead.

Optionally estimate energy from assumed per-read energy, energy per write
cycle, bus energy per payload byte, and module-wide background power over
the full observation window. Total energy remains unknown unless all four
inputs are provided. Optionally estimate media cost from an assumed USD per
decimal GB and configured capacity. These are first-principles arithmetic on
hypothetical inputs, not sourced prices or measured energy; controller,
packaging, yield, and qualification costs are excluded.

No DRAM, payload cache, or SSD swap path is represented. Python request queues
and wear counters are simulation metadata, not a proposal to implement those
structures with DRAM. A future controller's SRAM, ECC, buffers, and other
storage must be disclosed separately in its architecture and bill of
materials.

## Consequences

Bank-count sweeps can show how independent requests and locality interact
with assumed cell latency and a shared bus. Extra banks cannot remove a
single cell's service time, a saturated bus, or traffic concentrated on one
bank. Sustainable simulated payload bandwidth must include the complete
observation window from first arrival through final completion; the offered
arrival rate alone is not an achieved rate. Read and write payload totals
must be kept distinct from cell-write wear counters.

A byte address and a sub-line payload are abstractions for traffic modeling.
Per-line request order is a modeled dependency rule; it does not demonstrate
CPU byte-addressable semantics, a host memory-consistency model,
read-modify-write behavior, alignment guarantees, atomic writes, or cache
coherence. Write
completion means the modeled media-service stage ended. It does not prove
that CPU caches have been flushed, that a persistence barrier was honored,
or that interrupted writes can be recovered.

The simulation omits DDR electrical signaling, command timing, refresh and
training requirements, host firmware and boot behavior, pinout and voltage
compatibility, burst framing, ECC traffic, address/command bandwidth, and
controller timing closure. It cannot establish commodity DDR3 DIMM
compatibility, even when its latency or bandwidth reaches a DDR3-class
target. DDR-derived vendor interfaces would still require an independent
protocol, electrical, and host-compatibility investigation.

Physical energy, data retention, power-loss recovery, manufacturable density,
capacity scaling, device availability, and cost remain separate evidence
requirements despite optional energy/cost arithmetic.
Configured address capacity is simulated capacity only. Finite workloads
cannot establish lifetime endurance or validate a long-term workload
distribution.

## Validation and next decisions

Use deterministic hand-calculated cases for bank serialization, bank
parallelism, bus serialization, direction changes, priority across independent
lines, preserved same-line dependencies, queueing, and line wear. Test trace
parsing and validation, seeded workload
generation and jitter, read/write summaries, and capacity/line boundaries.
Publish reproducible bank-count comparisons labeled **illustrative simulation
results** with their full assumptions.

Replace illustrative inputs with exact-part vendor specifications only after
recording their source and conditions in [the evidence register](../evidence.md).
Measured component and controller experiments are a later milestone. Do not
interpret an input substitution as validation of the controller or host
interface; their independent costs and behavior still require evidence.
