# ADR 0003: Behavioral controller simulation before RTL

Status: software design decision, 2026-10-14. No synthesized controller,
FPGA bitstream, timing closure or physical measurement is claimed.

## Context

[ADR 0002](0002-first-component-prototype.md) provisionally selects the
MR5A16ACYS35 for a functional main-memory prototype. The banked workload
simulator and parallel-device arithmetic explore queueing and request costs,
but cannot verify request handshakes, byte-lane selection, pin-control phases
or cancellation during a word write. Those behaviors need an explicit model
before a controller implementation is attempted.

The project continues to target DDR3-class behavior first and DDR5-class
behavior eventually. A small MR5 component experiment establishes neither
performance target nor commodity DIMM compatibility.

## Decision

Define a Python, standard-library behavioral controller with one outstanding
request and a separate, held response. Support aligned 1-, 2- and 4-byte
little-endian accesses within the modeled device capacity. Use the x16 device's
native low/high byte enables for byte stores; a 4-byte request uses two
successive word transactions. Reject unsupported sizes, misalignment and
out-of-range accesses with an error response and no memory mutation.

Record phase and proposed CE/OE/WE, LB/UB, word address, FPGA data-driver enable
and write-data values on every software tick. Separate request acceptance,
word completion and response acknowledgement. Hold responses under consumer
backpressure and accept no new request until the previous response is consumed.
Use this record to define later RTL tests; it is not an electrical waveform.

The timing assumptions are checked against the archived
[MR5A16A v1.1 source](../sources/mr5a16a-v1.1.pdf), using printed page numbers:

| Boundary | Vendor specification | Proposed software assumption |
|---|---|---|
| Read word | 35 ns minimum cycle and 35 ns maximum address access; p8 Table3.3 | 40 ns at a 10 ns clock |
| Active write | 15 ns minimum pulse and 20 ns address-valid-to-write-end; pp9-11 Tables3.4-3.6 | 20 ns stable address/data and active write |
| Write recovery | 12 ns minimum; pp9-11 Tables3.4-3.6 | 20 ns recovery before word completion |
| Direction change | CE release to high impedance up to 15 ns; OE release up to 10 ns; p8 Table3.3 | 20 ns after old drive is released |
| Startup/recovery | 2 ms after supply reaches its specified minimum; pp4-5 | 3 ms guard |

The 10 ns clock, added margins and waveform decomposition are assumptions.
They do not validate the other setup/hold constraints, output propagation,
route delay, I/O voltage, power sequencing or timing closure. Timing inputs
must remain visible and invalid combinations must be rejected.

Model the external NVM array separately from volatile controller state. A
controller reset or power cycle preserves completed word writes in this
software model. Interruption during the active write or recovery phase makes
the affected byte lanes **UNKNOWN**, while preserving previously completed
words. Do not choose an invented old/new value or bit pattern. An interrupted
read does not mutate memory. Resetting a pending response discards the
volatile acknowledgement, including after a completed write.

An acknowledged write means that the model has completed all word cycles and
recovery. It is a defined software boundary, not physical evidence of atomic
power-loss behavior. A multiword write is not atomic. Real supply failure may
have effects beyond the model's conservative affected-lane accounting; only
physical interruption tests and manufacturer evidence can establish that scope.

The Python array and unknown-state metadata are simulation data structures.
They are not proposed DRAM chips or a module payload cache. The physical
prototype must retain the existing prohibition on DRAM and disclose small
controller/CPU SRAM state. A future soft CPU must execute ordinary program,
stack and heap traffic against external MRAM before main-memory replacement
can be demonstrated; this controller model does not implement that CPU.

## Consequences and validation gates

Deterministic tests can verify handshake ordering, backpressure, byte lanes,
alignment/range errors, timing phase counts and conservative interruption
semantics. They cannot establish analog pin behavior, durable write timing,
retention, cycling lifetime, energy or DIMM compatibility.

Before hardware, translate the contract into RTL, check every source timing
parameter against a proposed waveform, verify reset and brownout circuitry,
review the complete DRAM-free BOM and pin budget, and close FPGA timing. Then
measure request/response timing, device pins and interrupted writes separately.
Follow [the prototype plan](../prototype-plan.md) and keep the resulting
measurements distinct from vendor specifications and software outputs.

See [the controller contract](../controller.md) for the model interface,
phase behavior and recovery boundaries.
The [behavioral experiment](../reports/controller-demo.md), reproduced with
`py -3.11 -m experiments.controller_demo`, records controller transactions and
an explicit UNKNOWN-state reset/power-cut sweep. It supplies software evidence
for this contract, without executing a soft CPU or providing physical results.
