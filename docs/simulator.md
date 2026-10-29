# P8S NVM-1 simulator guide

**Classification: illustrative simulation, not a benchmark, vendor specification
or physically verified measurement.** Python 3.10+ standard library only.

## Trace input and generated traffic

Run `py -3.11 -m simulator.memory_sim --help` for all parameters. Use `--trace`
to replay CSV with required columns `arrival_ns,address,operation` and optional
`size_bytes`, in any column order. Header names are exact. Operations are R/W
(case insensitive); times/sizes are decimal integers and addresses are decimal
or `0x` hexadecimal byte addresses. Sizes default to `--line-bytes`.

```csv
arrival_ns,address,operation,size_bytes
0,0x0,R,64
0,0x40,W,64
25,8,W,8
```

Arrivals can be unsorted; arrival ties use original row order. Returned results
retain input order. Empty lines are skipped, but nonempty malformed rows,
missing/extra/duplicate columns and empty traces are rejected. Each request
must fit a single modeled line and the configured capacity. Split cross-line
transactions before replay; there is no implied atomic split or write combining.
Sub-line writes consume the configured line wear unit, without automatically
inventing a physical read-modify-write operation.

Without a CSV trace, `--requests`, `--write-ratio`, `--arrival-gap-ns`,
`--working-set-bytes`, `--locality`, `--hotset-fraction`, `--hot-probability` and
`--seed` define synthetic traffic. Write ratio is a Bernoulli probability, not
an exact finite-trace count. `uniform` selects random lines, `sequential` wraps
through the working set, and `hotspot` chooses the first
`ceil(lines × hotset_fraction)` lines with the stated probability; other draws
use the remaining cold lines. A full-size hot set uses the whole working set.
Hotset geometry uses exact rational arithmetic from the fraction's displayed
decimal value (for example, `0.1` means one tenth), avoiding floating-point
overflow or an out-of-range hot set for large modeled address spaces.
Operation and address streams are independent, and bank count does not affect
generation. The legacy `--write-every N` overrides the generated write pattern
(0 gives all reads); it cannot override supplied trace operations.

The generator's working set must contain whole lines. Modeled capacity is a
positive byte count and may have a partial final line; each request must still
fit both a modeled line and the capacity. A generated working set larger than
capacity is rejected if any generated request exceeds capacity. The Python API
can leave capacity unset; that supplies no capacity-validation evidence.

## Scheduler and timing assumptions

Bank mapping is `(address // line_bytes) % banks`. One request occupies a bank
until completion, including any bus wait. A read performs media service then
payload transfer; a write performs transfer then media service. Other banks can
overlap those stages. No DRAM or controller payload cache is modeled.

The half-duplex bus transfers one payload at a time. `--bus-gbps` is decimal
GB/s, equivalent to bytes/ns: transfer time = request bytes / bus rate.
`--turnaround-ns` adds delay on each direction change, even following idle time.
This is an abstract penalty, not a JEDEC timing rule. CLI bus rate 0 means
unlimited; the API uses `None` for unlimited. The CLI default rate 12.8 is a
hypothetical numerical target; it is not sourced device throughput.

`--scheduler fifo` selects oldest waiting bank work and oldest ready bus work.
`read-priority` selects ready reads first across independent lines. Each modeled
line preserves arrival order, with input order breaking ties, so a later read
cannot bypass an older write to that line. Partial accesses sharing a line also
remain ordered. This local dependency rule does not implement full CPU memory
consistency, barriers, atomics or coherence. Active phases are never preempted;
future arrivals are never selected. All events at a timestamp are processed
before selecting new work. Read priority can starve writes under sustained
reads. Queues have no modeled limit or backpressure; overload can create large
latencies. CPU dependencies, SRAM caches, coherence and application speed are
outside the model. The workload represents offered module requests.

`--read-ns` and `--write-ns` are total assumed media-service centers per logical
request. Separate integer jitter parameters draw uniformly from center ±
jitter inclusive; jitter must be smaller than the center. Read and write draws
use independent random streams seeded by seed and seed + 1. Draws are assigned
in input order before scheduling so the same trace has identical service draws
across bank counts/policies. No distribution is empirically calibrated.

Event times use exact rational arithmetic. The API's `Result` phase timestamps
may be `fractions.Fraction`, preserving short transfers at large absolute trace
times. Summary/export values are finite JSON numbers; configurations producing
aggregates outside that numeric range are rejected. Decimal bus rates are
interpreted from their displayed decimal representations.

## Endurance, energy and cost

Each completed modeled write adds `--write-amplification` cycles to the line
at `address // line_bytes`. Physical address identity does not change with bank
count. The integer multiplier models hypothetical physical cycling, with no
wear leveling, ECC correction or errors. An optional `--endurance-cycles` limit
flags writes strictly **above** that limit; reaching the exact limit is allowed.
Counters keep increasing after a flag. No device lifetime or failures are
predicted. Reads consume no write cycles. Write amplification affects cycles
and assumed write energy only; any timing or payload amplification must be
included explicitly in the service/bus assumptions or input trace.

Energy is unknown unless all four assumptions are supplied:

```text
energy_nJ = reads × read_energy_nJ
          + writes × write_amplification × write_energy_nJ_per_cycle
          + payload_bytes × bus_energy_pJ_per_byte / 1000
          + elapsed_ns × module_background_power_mW / 1000
```

Use `--read-energy-nj`, `--write-energy-nj`, `--bus-energy-pj-per-byte` and
`--idle-power-mw`; zero is an explicit assumption. Background power applies
throughout the entire observation window, not just idle periods. This model
has no thermal feedback or implicit controller/ECC overhead.

`--cost-per-gb` supplies hypothetical media-only USD/decimal GB. Estimated
media cost = capacity bytes / 1e9 × USD/GB. It excludes controller, PCB, ECC,
packaging, yield and qualification. The banked model has no density, retention,
aging or power-loss model. A separate [behavioral controller](controller.md)
models conservative interruption uncertainty, without physical validation.
[The partial hardware BOM](hardware/bom.json) separately records dated public
board/chip prices, with complete cost and binding quotes still unknown.
The requirements remain in [the evidence register](evidence.md).

## Outputs and reproduction

`--bank-counts 1,2,4,8,16` replays the same requests and sampled services across
banks. `--json` records full model assumptions, workload parameters/fingerprint,
latency/queueing/bus-delay summaries, read/write payload rates, separate bank
media/occupancy and bus utilization, capacity and write-cycle counters. `--report`
writes a Markdown comparison with evidence limitations. Source hashes identify
the simulator/workload implementation without assuming a Git repository exists.
Missing metrics use `null` in JSON and `n/a` in reports rather than inventing a value.
Before writing, the CLIs reject colliding output paths, directory targets and
outputs that alias their known experiment inputs, including through existing
hard links or symbolic links. This preflight protects trace/source evidence;
it does not promise atomic publication of multiple files or prevent concurrent
filesystem changes. See [ADR 0004](decisions/0004-experiment-integrity.md).

The observation window runs from earliest arrival to last completion, including
the final drain. Throughput is bytes divided by that window; read and write
rates use the same denominator and sum to aggregate payload rate. It includes
neither protocol/ECC traffic nor any guessed DDR framing. Traffic horizon is
last arrival minus first arrival and differs from the completion window.
Percentiles use nearest rank: sorted latency at `ceil(p × count) - 1`. Queue
delay ends when the bank takes ownership; bus wait includes any turnaround.
End-to-end latency = queue delay + media service + bus wait + payload transfer.
Bus utilization includes turnaround; bank occupied time includes bus waits.

```powershell
py -3.11 -m simulator.memory_sim --trace traces/example.csv --bank-counts 1,2,4,8 --read-jitter-ns 20 --write-jitter-ns 30 --json outputs/trace.json --report outputs/trace.md
py -3.11 -m experiments.compare_banks
py -3.11 -m unittest discover -s tests -v
```

The suite writes five scenario JSON files, a manifest of actual commands/metrics
and [a comparison report](reports/bank-comparison.md). Its model parameters can
be overridden with the simulator CLI flags. The suite fixes its five operation
mixes and locality types; use `simulator.memory_sim` for arbitrary CSV or custom
mix/locality comparisons. The default 100-cycle budget is a
deliberately small diagnostic assumption, not an MRAM rating. Generated reports
are software artifacts; neither passing tests nor matching a target proves
physical behavior. See [ADR 0001](decisions/0001-trace-simulator.md) for why no
simulation can establish electrical/protocol/firmware DIMM compatibility.

## Mapping a real component's word interface

`ParallelTiming` in `simulator/device_models.py` converts bytes and alignment
into beat counts, rounds read/write cycles to an optional controller clock,
and adds explicit per-request controller overhead. Its defaults are generic
assumptions; [the separate component experiment](reports/device-feasibility.md)
loads verified MR5 word-cycle evidence from the source catalog and records
its assumptions, conversions and implementation/source hashes.

```powershell
py -3.11 -m experiments.device_feasibility --help
py -3.11 -m experiments.device_feasibility
```

The component experiment models aligned generated requests, validates source
integrity and minimum word cycles, and uses the whole request's device-transfer
time as media service. It adds no second device-bus charge. An optional
`--host-bus-gbps` models a deliberately separate host payload path. Clock
rounding is a timing assumption, not proof that an FPGA waveform or board meets
all setup/hold/recovery/electrical conditions. Chip lanes widen one bank;
multiple banks assume actual independent usable interfaces. No finite MR5
vendor endurance budget is invented. Interleaved line size must divide each
combined physical bank capacity; partial final lines are not implemented.
Profiles for serial cache/WIP or
DDR-derived page/STORE/retention behavior require different models.
