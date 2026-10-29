# P8S NVM-1 first functional prototype plan

Design status: **proposed, unbuilt, unmeasured**, 2026-10-14. The user currently
has no FPGA or MCU hardware. [ADR 0002](decisions/0002-first-component-prototype.md)
provisionally selects MR5A16ACYS35 for the first functional milestone; the
[candidate review](devices/candidates.md) records alternatives and the substantial
gap to the DDR3 bandwidth goal.

Role: **component/controller laboratory experiment**. Under the user's
[hardware-only product scope](decisions/0005-hardware-only-product.md), the final
replacement must work with unchanged PC applications, OS, drivers and firmware.
The [basic PC host](hardware/basic-host.md) is a separate compatibility fixture.
This plan's soft CPU, custom memory map, cache settings and journal are test
conditions and do not establish that product. Existing Python models remain
reference evidence; no new software work is part of the scope change.

## Scope and acceptance

Build toward a 4 MiB external nonvolatile memory used for a soft CPU's ordinary
program/data/stack/heap loads and stores. A device pattern generator is an
earlier component test. It does not, by itself, demonstrate main-memory
replacement. No DDR DRAM die, DRAM cache or SSD swap mechanism is allowed.

DDR3-class performance remains a later acceptance gate. This first component
is not presented as meeting it; DDR5-class behavior remains the longer-term
objective. Record vendor specifications, proposed timing margins, calculations,
simulation outputs and eventual physical measurements separately.

## Proposed architecture

```text
PC diagnostic console / test log
          |
FPGA: minimal boot ROM + optional soft CPU + controller registers
          | request / response with wait states
      x16 asynchronous memory controller
          | address, DQ, chip/output/write enables, byte enables
      MR5A16ACYS35: external program and data memory
```

The console transports diagnostics, not page swapping. Disclose FPGA
configuration/boot storage, small boot ROM and any CPU cache or metadata SRAM.
For the first main-memory test, disable CPU data/instruction caching if
available and demonstrate external transactions with the trace pins. Controller
address/data registers are disclosed transaction state, not a payload cache.
Do not stage the working set into FPGA block RAM and call it an NVM result.

## Board and BOM requirements before acquisition

| Item | Planned quantity | Engineering gate |
|---|---:|---|
| MR5A16ACYS35 TSOP54 | 1 | Exact revision/grade/footprint, stock and quote checked |
| FPGA board/controller | 1 | At least 42 device signals: 21 address + 16 data + 3 enables + 2 byte enables; additional diagnostic/power signals and board reservations budgeted |
| MRAM carrier PCB | 1 | Ground return, short controlled routes, 3.3 V supply/decoupling and source footprint reviewed |
| Power supervisor / control | As designed | Startup/brownout gating and power-cut control reviewed; no back-powering through powered I/O |
| Headers, pullups and probe connections | As designed | E/W track MRAM supply while FPGA is unconfigured; data drivers safe during reset and supply transitions |
| Measurement equipment | As available | Oscilloscope/logic analysis, controllable supply/cutoff and rail current measurement suitable for timing boundaries |

The [board review](hardware/board-selection.md) conditionally selects a
Cmod A7-35T and records its GPIO allocation, shared rail and thermal gates.
The [partial BOM](hardware/bom.json) contains dated board/chip public listing
prices. Carrier PCB files, passives, supervision, isolation, equipment and
complete delivered cost remain unresolved; this is not an order-ready list.
A board with unused DDR
components is not automatically a compliant module: establish module scope
and prove the prototype's tested memory path has no DRAM dependency.

Use a verified 3.3 V-capable FPGA I/O bank or a properly specified interface
translation/isolation design. Do not connect MRAM directly to an incompatible
1.8 V bank or leave its input pins driven while its supply is absent. Obtain
the actual board schematic, I/O bank allocations and supply-current limits
before choosing a carrier pinout. Wide-bank expansion multiplies data lanes
and current; independently scheduled banks need independently usable wiring.

The MR5 current/rating tables require a thermal review: the arithmetic product
of maximum supply and maximum specified write current is 0.648 W, while the
absolute-rating table lists 0.600 W package dissipation with environment/package
qualification. This is a source-to-budget issue requiring clarification and
operating-point/thermal analysis before acquisition, not a measured power or
device-failure result. Do not extrapolate continuous maximum-rate writes across
all temperatures from the timing headline alone.

## Proposed controller contract

- One outstanding request; separate request-valid/request-ready and
  response-valid/response-ready handshakes.
- Initially support aligned 1-, 2- and 4-byte CPU accesses, with explicit
  alignment/range errors. Byte accesses use native LB/UB masking. A 32-bit
  access on x16 requires two word transactions.
- Preserve issue order. Acknowledge reads after sampled data is registered.
  Acknowledge writes only after the programmed word cycles and recovery are
  complete. A response is a defined controller boundary, not a guarantee about
  CPU cache flushes or all system persistence domains.
- Hold memory control signals inactive through FPGA configuration/reset and
  the device's required startup delay. A provisional 3 ms guard adds margin to
  the specified 2 ms; it is an assumption requiring measurement.
- Use a provisional 100 MHz controller clock, subject to board timing closure.
  Round the 35 ns word cycle to 40 ns. Reserve a proposed 20 ns direction-change
  guard until output-disable/turnaround timing and routing are checked.
- Example proposed write waveform: stable address/data at t=0, active write
  pulse until t=20 ns, then recovery through t=40 ns. Verify every setup, pulse,
  hold and recovery parameter in Tables3.4-3.6; clock rounding alone does not
  establish a valid electrical waveform.
- Reset/brownout cancels request acceptance and leaves outputs safe. An
  interrupted transaction may be indeterminate and must be classified during
  recovery tests. A 32-bit or cache-line write is not atomic merely because the
  constituent 16-bit cells are nonvolatile.

The [behavioral controller model](controller.md) and
[diagnostic experiment](reports/controller-demo.md) now exercise this contract
in Python. Completed modeled words survive reset, active interrupted byte
lanes become UNKNOWN, and an unconsumed acknowledgement may be lost after
modeled completion. These are software policies requiring physical validation.
The diagnostic requester does not execute a soft CPU.

These contracts remain requirements for later RTL. No FPGA bitstream, timing
closure or physical controller implementation is claimed complete here.

## Proposed test memory map

Addresses are experimental soft-CPU choices, not a commodity PC memory map:

| Region | Proposed range | Purpose |
|---|---|---|
| Small FPGA boot ROM | Reset-region chosen by soft CPU | Bootstrap and diagnostic entry; size disclosed, no workload payload storage |
| External MRAM | 0x80000000-0x803FFFFF | 4 MiB physical component address space |
| Ordinary memory test region | 0x80000000-0x803EFFFF | Program, initialized data, stack, heap and diagnostic patterns |
| Recovery metadata/test journal | 0x803F0000-0x803FFFFF | Reserved 64 KiB; explicit format and consistency protocol needed before use |

The controller converts byte addresses into MRAM word address plus byte select.
Reserve metadata capacity explicitly rather than counting it as usable program
memory. Multiple-word records need version/checksum/commit ordering or another
validated recovery protocol; no such scheme is claimed implemented by this plan.

## Reproducible physical test sequence

1. **BOM/electrical review.** Record exact board/device revisions and inspect
   the DRAM-free path. Verify supply, pin mapping, startup gating and driver
   direction against source limits. Do not begin with a stock DIMM socket.
2. **Controller software/RTL verification.** Use an interface model to check
   handshakes, word/byte address conversion, timing state transitions, reset,
   ordering and brownout behavior. Unit tests of arithmetic are not RTL or
   signal-integrity validation.
3. **Device bring-up.** Validate identity where supported, walking address and
   data patterns, both byte lanes, boundary accesses, reset and complete-chip
   readback. Record every mismatch and the exact timing/configuration used.
4. **Isolated latency.** Issue one request at a time for read/write sizes
   1/2/4/64 B. Separately report device-pin timing, controller request/response
   and CPU load/store timing. Retain raw traces and means/tails; do not time
   the PC console and label it cell latency.
5. **Loaded bandwidth.** Sweep sequential, uniform and hotspot patterns,
   read/write mixes and available concurrency. Count delivered payload bytes
   over a stated interval; include direction changes, setup and idle time.
6. **Main-memory execution.** Run a small soft-CPU program with code, stack and
   heap in MRAM. Confirm external traffic and absence of SRAM staging. This
   is an experimental host milestone, not stock DIMM compatibility.
7. **Power-loss/retention.** Begin with power removal after completed writes;
   then sweep cuts through request, pulse and recovery phases. Log the last
   acknowledged write externally, restart without overwriting the test region,
   and classify retained, lost, partial and recovered records. Test brownouts
   separately from clean off/on cycles. Short off intervals do not prove the
   vendor's long-term retention claim.
8. **Energy/endurance observation.** Measure all relevant rails during reads,
   writes and background operation. A bounded repeated-write stress test
   characterizes that experiment; it cannot prove an unlimited cycling claim
   or long-life rating. Record temperature, addresses, patterns and errors.

## Decision and procurement gates

Proceed to physical work only after a concrete board/PCB/equipment plan and
costed BOM can be reviewed. The user has not authorized an order or spending.
Any future price or component change must have a dated source. No manufacturer
message, hardware order, paid tool/standard access or remote repository push
has been made.

The technical gate after the first prototype is evidence, not a speed claim:
known-good memory operations, disclosed persistence boundaries and measured
timing/energy/error data. Then revisit device/interface choices against
DDR3-class random read **and** write behavior, bandwidth, density/capacity,
endurance, cost and recovery. Scaling toward DDR5 must have its own target and
compatible host/controller design.
