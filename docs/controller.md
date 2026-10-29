# MR5 behavioral controller contract

Classification: **cycle-stepped behavioral software simulation**. This model
is not synthesizable RTL, a JEDEC timing simulation, an FPGA implementation or
physical evidence. It defines a proposed controller boundary for the
MR5A16ACYS35 component selected provisionally in
[ADR 0002](decisions/0002-first-component-prototype.md).
[ADR 0003](decisions/0003-controller-simulation.md) records the software design
decision. No soft CPU or ordinary program execution in external main memory
is implemented by the controller model.

The banked [workload simulator](simulator.md) explores traffic and queueing;
the controller model instead checks a single request's handshakes, word/byte
selection, timing phases and cancellation. Its results do not establish
DDR3-class performance. DDR3-class behavior remains the first performance
objective and DDR5-class behavior the later objective; neither implies DIMM
compatibility.

## Request and response behavior

The controller accepts one outstanding request. Request-valid/request-ready
and response-valid/response-ready are separate handshakes. Request acceptance
requires an idle controller, good modeled power, a completed startup guard and
no outstanding response. No new request is accepted while an earlier request
is active or its response is held. The producer must retain or retry an
unaccepted request.

Requests access aligned 1-, 2- or 4-byte spans in little-endian order. Byte
addresses select x16 word addresses and low/high byte enables. A 4-byte access
requires two successive word transactions. Unsupported sizes, misalignment,
invalid data and out-of-capacity spans produce an error response without
touching the NVM array. A request accepted for error handling is still subject
to response backpressure.

Read responses appear after the model samples the requested word data and
assembles the result. Write responses appear only after all requested word
transactions and recovery intervals complete. With response-ready withheld,
the response remains stable and no new memory transaction starts. Consuming
the response does not itself prove CPU cache-flush ordering or system-wide
persistence.

## Python API and edge convention

The API is in `simulator.controller`:

| Object | Contract |
|---|---|
| `ControllerConfig` | Explicit capacity and clock/read/write/turnaround/startup timing assumptions |
| `Controller(config=ControllerConfig(), memory=None)` | Uses matching-capacity `NvmArray` media, or creates initially UNKNOWN media |
| `BusRequest(address, size_bytes=4, write=False, data=0)` | Byte offset within the modeled device; integer little-endian store data |
| `Response` | Address, size, operation, data or `None`, error or `None`, and a per-byte `known_mask` |
| `NvmArray(capacity_bytes, initial_value=None)` | External-media software state; initially UNKNOWN unless a fixture value is supplied |
| `Controller.step(request=None, response_ready=True, power_good=True, reset=False)` | Process one clock edge and return a `Tick` snapshot |

The soft CPU's proposed `0x80000000` memory-map base is a future integration
choice. A `BusRequest` uses a device-relative byte offset, rather than that
system address. `NvmArray.load` can seed test fixtures; it is not a controller
transaction or evidence of factory contents. `read_bytes` returns byte values
or `None`; `read` returns data or `None` together with the known-byte mask.
Each known byte contributes eight set bits to `known_mask` at its
little-endian position. For example, `0xFF00` means the second byte is known
and the first byte is unknown; a fully known 4-byte value has mask
`0xFFFFFFFF`. A read with an unknown byte reports `error="unknown_data"` and
no fabricated integer value.

`Tick.time_ns` names the processed edge. Its phase, pins, `request_ready` and
`response` describe state **after** that edge. `request_accepted` is the
acceptance event at that edge; `consumed_response` records any previous
response consumed by the response-ready handshake. Inspect
`Controller.request_ready` before calling `step` when deciding whether to
present a new request. A newly generated response cannot be consumed until a
later edge. Consuming an old response does not also accept a new request on
that edge, because readiness was false before the edge. `Controller.time_ns`
points to the next edge after `step`.

`fast_forward_startup()` skips inactive startup ticks only when the controller
is in STARTUP, the last modeled power state is good and reset is released.
It returns the deadline-edge snapshot and advances the next-edge time. This
helper shortens software tests; it does not shorten the configured device
startup interval or model a physical power ramp.

This example performs controller transactions against software media; it is
not soft-CPU execution or hardware bring-up:

```python
from simulator.controller import BusRequest, Controller

controller = Controller()
controller.step()  # OFF -> STARTUP with modeled good power
controller.fast_forward_startup()  # retain the full simulated delay

def transaction(request):
    while not controller.request_ready:
        controller.step()
    tick = controller.step(request)
    assert tick.request_accepted
    while tick.response is None:
        tick = controller.step(response_ready=False)
    response = tick.response
    controller.step(response_ready=True)
    return response

stored = transaction(BusRequest(0, 4, write=True, data=0x12345678))
loaded = transaction(BusRequest(0, 4))
assert stored.error is None
assert loaded.error is None and loaded.data == 0x12345678
assert loaded.known_mask == 0xFFFFFFFF
assert controller.memory.read_bytes(0, 4) == [0x78, 0x56, 0x34, 0x12]
```

## Timing inputs and proposed pin phases

The source is [MR5A16A v1.1](sources/mr5a16a-v1.1.pdf), January 10, 2023,
archived with its hash in [the device catalog](devices/catalog.json). Page
references below use the printed page numbers; the PDF combines two printed
pages on several PDF pages. Use the non-automotive 35 ns timing columns for
the exact industrial part, rather than the bracketed automotive values.

| Timing boundary | Vendor specification | Proposed software default |
|---|---|---|
| Read cycle/access | Cycle minimum 35 ns; address-access maximum 35 ns; p8 Table3.3 | 4 ticks / 40 ns |
| Write pulse/address | Pulse minimum 15 ns; address valid until end of write for at least 20 ns; pp9-11 Tables3.4-3.6 | 2 ticks / 20 ns |
| Write recovery | Minimum 12 ns; pp9-11 Tables3.4-3.6 | 2 ticks / 20 ns |
| Read output release | CE-high to high impedance maximum 15 ns; OE-high maximum 10 ns; p8 Table3.3 | 2 ticks / 20 ns direction guard |
| Startup/brownout recovery | 2 ms after supply reaches VDD(min); pp4-5 | 3 ms guard |

The default software tick is **10 ns**, a proposed 100 MHz controller clock.
The configuration defaults are `capacity_bytes=4194304`, `clock_ns=10`,
`read_access_ns=35`, `read_cycle_ns=35`, `write_cycle_ns=35`,
`write_pulse_ns=20`, `write_recovery_ns=20`, `turnaround_ns=20` and
`startup_ns=3000000`. Configuration validation requires read access/cycle and
write cycle at least 35 ns, pulse at least 20 ns for this waveform,
recovery at least 12 ns, turnaround at least 15 ns and startup at least 2 ms.
The pulse bound also covers address-valid-to-write-end; it is not a claim that
the datasheet's standalone pulse minimum is 20 ns.

Convert delays to whole ticks by rounding upward. Read service honors the
larger of read-access and read-cycle delays. Write recovery is extended when
necessary so pulse plus recovery meets the configured total write cycle.
A write holds address/data
stable for its pulse, releases the active write control and then waits through
recovery; a read samples only after its access interval. The direction guard
begins after the old drive is released. These choices are conservative software
assumptions, not measured board timing.

The modeled controls are active low: CE selects the device, OE permits device
read output, WE permits writes, and LB/UB select the low/high byte lanes. FPGA
`data_oe` indicates whether the controller drives DQ. The log must distinguish
that driver from the memory's OE control.

| Behavior | Proposed control intent |
|---|---|
| Off, reset or startup | CE/OE/WE and byte enables inactive; FPGA data driver disabled |
| Idle, turnaround or held response | Device controls inactive; FPGA data driver disabled |
| Read word | Required byte enables selected, CE/OE active, WE inactive; FPGA driver disabled |
| Active write pulse | Required byte enables selected, CE/WE active, OE inactive; FPGA drives stable word data |
| Write recovery | CE/OE/WE inactive; FPGA continues holding word data through recovery |

For a two-word request, the next word starts when the previous word completes.
The model always charges the configured direction guard for a newly accepted
request whose operation differs from the previous operation, even if an idle
interval could already have covered it. This conservative accounting must not
be read as measured best-case controller latency.

Ticks record logical signal intentions. They do not model rise/fall time,
voltage ramps, FPGA configuration, driver propagation, route delay or magnetic
field effects. In particular, an inactive Boolean control is not a circuit
that tracks an unpowered memory's supply. The real design needs supervision,
pullups and I/O isolation to avoid inadvertent writes and back-powering.
Verify every setup/hold and output-release parameter against the eventual RTL
waveform and measured pins; validating a total 40 ns interval is insufficient.

## Byte lanes and memory representation

For an x16 word, DQ[7:0] contains the lower-address byte and DQ[15:8] contains
the next byte. A byte store selects only its corresponding native LB or UB
lane. The other lane retains its value without a software read-modify-write
transaction. A 2-byte access selects both lanes; a 4-byte access repeats that
word operation at the next word address.

The simulated media contains byte values plus explicit known/unknown state.
It starts UNKNOWN by default. Supplying an initial fixture value does not
assert the delivered chip's contents. Reads and writes do not initialize
untouched bytes merely because the controller starts or resets.
Its Python storage and diagnostic metadata are host simulation structures,
not a proposed DRAM component or memory-module cache. The physical module
retains the prohibition on DRAM dies and DRAM caching. Any small FPGA/CPU
SRAM registers, boot ROM, cache or recovery metadata must be disclosed; staging
the tested working set into FPGA SRAM would defeat the prototype milestone.

## Reset, power interruption and acknowledgement

The model separates external media from volatile controller state. Reset or
power cycling discards active requests and pending responses, returns pin
intentions to an inactive state and re-applies startup gating. Completed word
writes remain in the modeled media. An interrupted read does not change it.

Interruption during a write pulse or its recovery interval marks the affected
byte lanes **UNKNOWN**. The model does not invent an old, new or partially
written value. Untouched lanes and previously completed words retain their
modeled values. Reads that encounter unknown state must expose uncertainty
instead of returning fabricated data. Writing a previously unknown lane in a
later completed transaction makes that lane known again in the software model.

A 4-byte write may therefore leave its first word completed and its second
word unknown after interruption. This is an explicit non-atomic boundary.
Resetting after word completion but before the response is consumed preserves
the modeled write while losing the volatile acknowledgement. The caller cannot
infer whether a cancelled, unacknowledged request took effect merely from the
absence of a response.

After a successful write response, the model treats the requested bytes as
completed. That rule does not establish physical post-acknowledgement
retention or interrupted-write atomicity. Vendor low-voltage write inhibition
also does not prove the outcome of an in-flight write. Real rail collapse may
affect a different region or interval than this model; physical tests must
establish the actual boundary.

## Reproduce the behavioral experiment

Run from the repository root with Python 3.10 or newer:

```powershell
py -3.11 -m experiments.controller_demo
```

The [behavioral experiment report](reports/controller-demo.md),
[JSON record](reports/controller-demo.json) and
[CSV phase/pin trace](reports/controller-pin-trace.csv) capture six diagnostic
request/response transactions, including a rejected misaligned access, and,
with the default timing inputs, 18 reset or
power-loss cut cases. This requester does not execute a soft CPU. The JSON
records timing inputs, source and implementation hashes, response-generation
and consumption times, modeled media events and the UNKNOWN-byte fault ledger.
The pin trace contains digital intentions rather than measured waveforms.
Startup fast-forward deliberately omits inactive intermediate trace rows.

With default inputs, the first 4-byte write generates its response after
80 simulated ns. Holding that response for three additional ticks moves its
consumption to 120 simulated ns. The following 4-byte read takes 100 simulated
ns to generate a response, including the 20 ns direction guard. These are
software outputs for this diagnostic sequence, not cell-latency measurements
or CPU benchmarks. Timing or hold-count overrides change them and the cut
sweep; keep the matching report and JSON together.

The demo checks limits before execution: at most 4 MiB of media, 1000 cut
positions per fault type and 100000 total steps. Its report prints a
reproduction command containing the actual timing and response-hold inputs;
these demo resource limits do not change the controller API.

Use `--help` for the exposed assumptions and output paths. For example:

```powershell
py -3.11 -m experiments.controller_demo --clock-ns 20 --write-cycle-ns 100 --response-hold-cycles 2 --json docs/reports/controller-custom.json --report docs/reports/controller-custom.md --trace docs/reports/controller-custom.csv
```

That command replays the same diagnostic sequence using changed software
timing assumptions; it does not alter the manufacturer's specifications.

## Verification and next implementation boundary

Deterministic tests should cover handshake gating, stable held responses,
little-endian assembly, both byte lanes, alignment/range errors, exact phase
counts, startup and direction guards, reset and cuts through every write
phase. Check completed-word preservation, unknown-state propagation and
lost-acknowledgement behavior separately. Run the repository software checks:

```powershell
py -3.11 -m unittest discover -s tests -v
```

These checks validate the stated software contract only. The next boundary is
a reviewed RTL controller, FPGA pin/voltage plan and closed timing design,
followed by measured device transactions. A future soft-CPU program must put
ordinary code, data, stack and heap accesses in external MRAM and demonstrate
that path without an SRAM payload cache. Follow
[the prototype plan](prototype-plan.md) for that test and for power-loss,
energy and retention measurements. No bitstream, physical prototype or DIMM
compatibility result is supplied by this model.
