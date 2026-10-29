# P8S NVM-1 bank-count comparison

**Classification: illustrative simulation, not benchmarks or hardware measurements.**

## Assumptions

Workload and full model inputs are recorded below. Service latencies, jitter,
bus rates, cycle limits, energy and prices are hypothetical unless independently sourced.
Capacity is addressable modeled space, not fabricated device capacity.

```json
{
  "source": "CSV trace",
  "path": "traces\\example.csv",
  "requests": 5,
  "observed_write_ratio": 0.4,
  "trace_sha256": "50ee00c32b6c87018b892075bccadec3ef2fa58dd8c82635774dc6809b189984"
}
```

```json
{
  "banks": 1,
  "read_ns": 100,
  "write_ns": 150,
  "line_bytes": 64,
  "read_jitter_ns": 20,
  "write_jitter_ns": 30,
  "bus_gbps": 12.8,
  "turnaround_ns": 0,
  "scheduler": "fifo",
  "seed": 1,
  "capacity_bytes": 1048576,
  "endurance_cycles": 100,
  "write_amplification": 1,
  "read_energy_nj": null,
  "write_energy_nj": null,
  "bus_energy_pj_per_byte": null,
  "idle_power_mw": null,
  "cost_per_gb": null
}
```

The `banks` input varies as shown; every run replays the same requests and cell-service draws.

## Calculated simulation results

| Banks | Payload GB/s | Read GB/s | Write GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.398 | 0.289 | 0.108 | 397.083 / 563.625 | 350.812 / 428.625 | 3.11 | 1 | 0 |
| 2 | 0.669 | 0.487 | 0.182 | 205.542 / 354.625 | 214.312 / 248.625 | 5.23 | 1 | 0 |
| 4 | 0.965 | 0.702 | 0.263 | 127.667 / 169.000 | 214.312 / 248.625 | 7.54 | 1 | 0 |
| 8 | 0.965 | 0.702 | 0.263 | 127.667 / 169.000 | 214.312 / 248.625 | 7.54 | 1 | 0 |

GB/s uses decimal bytes/ns. The window runs from first arrival to last completion,
including queue drain. Read/write latency includes bank queueing, media service,
bus waiting and transfer; percentiles use nearest rank. Bus busy time includes
direction turnarounds. Raw media service and bank occupancy are separate in JSON.

## Interpretation and limits

Additional banks overlap media work when addresses expose independent banks.
The shared bus, offered traffic and hotspots can limit gains.
Read-priority can delay/starve writes under sustained reads; FIFO is the default.
Requests sharing a modeled line preserve arrival order; priority acts across independent lines.
Each bank remains occupied during bus waits; no controller payload cache is assumed.

Write amplification is an assumed integer cycle multiplier per line-sized wear unit.
Over-budget writes are accounting flags, not predicted errors or measured life.
Energy is unknown unless all four energy inputs are supplied. Cost, when supplied,
is an assumed media-only estimate; physical density, retention and recovery are unverified.

## Targets and physical evidence

DDR3-1600 target arithmetic: 1600 million transfers/s × 8 bytes = 12.8 GB/s
per 64-bit channel. This is a theoretical transfer ceiling, not a random-latency
requirement or achieved prototype result. DDR5-class behavior remains a later target.

**Vendor specifications used: none. Physical measurements or completed prototypes: none.**
Simulation cannot establish DIMM compatibility: it omits pinout, electrical levels,
JEDEC command/timing behavior, signal integrity, training, SPD/firmware and host boot.
Nonvolatile cells do not prove CPU flush ordering, durable writes in flight,
power-loss recovery, ECC or retention. Those need protocol review and physical tests.
