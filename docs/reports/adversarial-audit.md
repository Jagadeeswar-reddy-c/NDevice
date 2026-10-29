# P8S NVM-1 adversarial software and architecture audit

Date: 2026-10-14. **Software checks and source-based calculations only. No
physical hardware was attacked, fabricated or measured.**

## Reproducible failures found and fixed

| Failure | Before the fix | Current behavior / regression |
|---|---|---|
| Colliding artifact paths | Using the same JSON/report path exited successfully with Markdown in the JSON file; the controller's shared trace path left CSV instead | Rejects aliases before writing, including relative spellings and existing link aliases; `test_artifacts.py` |
| Output replaces input | An output path equal to the supplied CSV trace silently destroyed the original workload | Rejects known input aliases; tests preserve exact input bytes |
| Large hotset geometry | A full hot set of `(2**53 + 3)` lines rounded above its working set; even a sequential workload of `10**400` lines raised float overflow | Exact rational/integer geometry; large values are software boundary cases, not product capacities; `test_simulator_adversarial.py` |
| Coarse-clock reset recovery | With a 3,000,000 ns clock and 2,000,000 ns startup guard, reset release already reached IDLE; the demo then illegally fast-forwarded STARTUP | Checks the current phase before fast-forward; `test_controller_adversarial.py` |
| Physical bank overrun | Three 4 MiB banks and 192 B interleaved lines accepted a full 12 MiB sequential trace, assigning bank 0 4,194,432 B: 128 B beyond its capacity | Component replay requires line size to divide each combined bank capacity; `test_device_capacity_adversarial.py` |

The output guards also reject directory targets and an output file used as
another output's directory. They protect known experiment inputs and preflight
the bank suite's complete artifact set. They do not provide atomic multi-file
publication or protection against concurrent filesystem changes.

## Software verification

The suite contains 127 deterministic tests. Adversarial coverage includes:

- 144 seeded randomized trace runs with unsorted/tied arrivals, overlapping
  same-line requests, FIFO/read priority, jitter, rational bus rates and guards.
  Checks include causality, exclusive bank/bus use, timing sums, throughput
  ceilings, utilization, line order, wear/energy and time/draw invariance.
- An independent single-bank serial scheduling reference.
- 2,400 seeded controller transactions across six clock/timing configurations,
  checked against a separate byte-value/knownness and completion-deadline oracle.
  Reset/power cuts, odd and boundary lanes, startup and held responses are covered.
- Artifact collision, source preservation, physical line geometry and
  coarse-clock demo regressions.

Reproduce from the workspace root:

```powershell
py -3.11 -m unittest discover -s tests
```

No scheduler or core-controller invariant failure was found in these cases.
This is finite software coverage, not proof that all inputs or implementations
are correct. The findings and model decisions are recorded in
[ADR 0004](../decisions/0004-experiment-integrity.md).

## Product limits remain open

The selected [first board](../hardware/board-selection.md) budgets 42 signals
for one x16 MRAM interface out of 52 digital GPIO. A hypothetical four-chip x64
interface needs at least 90 signals even with shared byte enables; independent
byte-lane selection needs more. The selected board cannot directly realize
that width or two independent 42-signal interfaces.

The [source-based component budget](../devices/candidates.md) gives one chip
an ideal 2 B / 35 ns = 0.057143 GB/s, versus the 12.8 GB/s theoretical DDR3-1600
channel target. Matching that wire arithmetic requires at least 224 x16 lane
equivalents before controller, queueing, routing, turnaround or host overhead.
This is an ideal necessary scaling calculation, not a feasible board design.

The board's maximum 3.465 V rail times the MR5 maximum 0.180 A write current
is 0.6237 W, versus the datasheet's qualified 0.600 W package rating. This is
a design-budget conflict requiring operating-point/thermal review, not an
observed overheating result. Supply headroom, power-off isolation, actual
DRAM-free assembly, FPGA timing, retention, endurance and interrupted-write
recovery still require independent physical evidence. Passing this audit
establishes neither DDR3/DDR5 performance nor commodity DIMM compatibility.
