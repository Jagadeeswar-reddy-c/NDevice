# P8S NVM-1: illustrative MRAM bank-count experiment

**Software simulation results only. No vendor specifications or physical measurements used.**

These experiments treat each bank as hypothetical nonvolatile media. They make no
claim about an available MRAM device or compatibility with a motherboard DIMM slot.

## Reproduce

Run from the repository root with Python 3.10 or newer:

```powershell
py -3.11 -m experiments.compare_banks
```

Override inputs with the simulator's CLI options, for example:

```powershell
py -3.11 -m experiments.compare_banks --read-ns 200 --write-ns 300 --scheduler read-priority
```

## Assumptions

All scenarios share these hypothetical model inputs (banks vary):

```json
{
  "banks": 1,
  "read_ns": 100,
  "write_ns": 150,
  "line_bytes": 64,
  "read_jitter_ns": 20,
  "write_jitter_ns": 30,
  "bus_gbps": 12.8,
  "turnaround_ns": 3,
  "scheduler": "fifo",
  "seed": 7,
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

The configured **100-cycle wear limit is hypothetical**; the default 100-cycle
budget is deliberately diagnostic. Neither is an MRAM rating. Service jitter is bounded
variation around the stated centers, not a measured probability distribution.

Each scenario JSON retains its actual assumptions, workload fingerprint, and raw metrics.
Each bank sweep uses identical requests and identical sampled cell-service times.
Changing working-set or hotspot options can change the number of hot lines.

## uniform-mixed

Raw metrics: [uniform-mixed.json](uniform-mixed.json).

```json
{
  "source": "synthetic open-loop trace",
  "requests": 5000,
  "write_ratio": 0.25,
  "write_every": null,
  "locality": "uniform",
  "working_set_bytes": 65536,
  "line_bytes": 64,
  "arrival_gap_ns": 4,
  "seed": 7,
  "hotset_fraction": 0.1,
  "hot_probability": 0.9,
  "observed_write_ratio": 0.2448,
  "trace_sha256": "6760066e9f41978b5d38df1736b929175105be44d4e3533df2154d3f5597821e"
}
```

| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.541 | 285275.90 / 544074.00 | 284912.50 / 539791.00 | 5.14 | 6 | 0 |
| 2 | 1.078 | 138066.07 / 263717.00 | 137962.62 / 261509.00 | 10.57 | 6 | 0 |
| 4 | 2.082 | 64491.45 / 122282.00 | 64478.12 / 123057.00 | 20.53 | 6 | 0 |
| 8 | 4.022 | 27759.79 / 52852.00 | 27759.41 / 52709.00 | 39.51 | 6 | 0 |
| 16 | 7.242 | 9791.91 / 18667.00 | 9775.87 / 18657.00 | 70.43 | 6 | 0 |
| 32 | 9.406 | 5639.18 / 11565.00 | 5628.77 / 11425.00 | 91.13 | 6 | 0 |
| 64 | 9.955 | 5587.94 / 11889.00 | 5581.79 / 11806.00 | 96.41 | 6 | 0 |

Calculated payload rate changes from 0.541 to 9.955 GB/s for 1 to 64 banks.

## sequential-mixed

Raw metrics: [sequential-mixed.json](sequential-mixed.json).

```json
{
  "source": "synthetic open-loop trace",
  "requests": 5000,
  "write_ratio": 0.25,
  "write_every": null,
  "locality": "sequential",
  "working_set_bytes": 65536,
  "line_bytes": 64,
  "arrival_gap_ns": 4,
  "seed": 7,
  "hotset_fraction": 0.1,
  "hot_probability": 0.9,
  "observed_write_ratio": 0.2448,
  "trace_sha256": "052d84754022bfc11300a815c14637482489b67d678ca0d250e4e70c55b7b336"
}
```

| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.541 | 285275.90 / 544074.00 | 284912.50 / 539791.00 | 5.14 | 4 | 0 |
| 2 | 1.078 | 138131.33 / 263504.00 | 137972.85 / 261177.00 | 10.57 | 4 | 0 |
| 4 | 2.132 | 64422.37 / 122910.00 | 64381.56 / 121972.00 | 21.01 | 4 | 0 |
| 8 | 4.179 | 27682.91 / 52658.00 | 27715.78 / 52416.00 | 40.99 | 4 | 0 |
| 16 | 7.974 | 9681.87 / 18447.00 | 9743.01 / 18551.00 | 77.20 | 4 | 0 |
| 32 | 10.301 | 5458.00 / 10329.00 | 5500.20 / 10382.00 | 99.03 | 4 | 0 |
| 64 | 10.314 | 5527.40 / 10407.00 | 5570.28 / 10427.00 | 99.38 | 4 | 0 |

Calculated payload rate changes from 0.541 to 10.314 GB/s for 1 to 64 banks.

## uniform-reads

Raw metrics: [uniform-reads.json](uniform-reads.json).

```json
{
  "source": "synthetic open-loop trace",
  "requests": 5000,
  "write_ratio": 0.0,
  "write_every": null,
  "locality": "uniform",
  "working_set_bytes": 65536,
  "line_bytes": 64,
  "arrival_gap_ns": 4,
  "seed": 7,
  "hotset_fraction": 0.1,
  "hot_probability": 0.9,
  "observed_write_ratio": 0.0,
  "trace_sha256": "3cf4b36e80e6c55e37eff3fa9fdc9274b5c660c9366f5a06e2bac4003f746d02"
}
```

| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.611 | 251770.68 / 478611.00 | n/a / n/a | 4.77 | 0 | 0 |
| 2 | 1.218 | 121065.30 / 230237.00 | n/a / n/a | 9.51 | 0 | 0 |
| 4 | 2.360 | 55765.77 / 105932.00 | n/a / n/a | 18.44 | 0 | 0 |
| 8 | 4.565 | 23159.96 / 43968.00 | n/a / n/a | 35.67 | 0 | 0 |
| 16 | 8.458 | 7133.48 / 13607.00 | n/a / n/a | 66.08 | 0 | 0 |
| 32 | 11.634 | 2662.50 / 5995.00 | n/a / n/a | 90.89 | 0 | 0 |
| 64 | 12.338 | 2611.94 / 6299.00 | n/a / n/a | 96.39 | 0 | 0 |

Calculated payload rate changes from 0.611 to 12.338 GB/s for 1 to 64 banks.

## uniform-writes

Raw metrics: [uniform-writes.json](uniform-writes.json).

```json
{
  "source": "synthetic open-loop trace",
  "requests": 5000,
  "write_ratio": 1.0,
  "write_every": null,
  "locality": "uniform",
  "working_set_bytes": 65536,
  "line_bytes": 64,
  "arrival_gap_ns": 4,
  "seed": 7,
  "hotset_fraction": 0.1,
  "hot_probability": 0.9,
  "observed_write_ratio": 1.0,
  "trace_sha256": "89225d72e65a0f9162197981442c2a9dfc10f93df6603c762f08b01420f37502"
}
```

| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.413 | n/a / n/a | 377365.92 / 716626.00 | 3.23 | 13 | 0 |
| 2 | 0.825 | n/a / n/a | 183813.17 / 349134.00 | 6.45 | 13 | 0 |
| 4 | 1.603 | n/a / n/a | 87141.61 / 165272.00 | 12.52 | 13 | 0 |
| 8 | 3.106 | n/a / n/a | 38807.04 / 73424.00 | 24.26 | 13 | 0 |
| 16 | 5.740 | n/a / n/a | 14719.14 / 27893.00 | 44.85 | 13 | 0 |
| 32 | 10.404 | n/a / n/a | 3343.58 / 7451.00 | 81.28 | 13 | 0 |
| 64 | 11.885 | n/a / n/a | 2672.81 / 6448.00 | 92.85 | 13 | 0 |

Calculated payload rate changes from 0.413 to 11.885 GB/s for 1 to 64 banks.

## single-line-hotspot

Raw metrics: [single-line-hotspot.json](single-line-hotspot.json).

```json
{
  "source": "synthetic open-loop trace",
  "requests": 5000,
  "write_ratio": 0.25,
  "write_every": null,
  "locality": "hotspot",
  "working_set_bytes": 65536,
  "line_bytes": 64,
  "arrival_gap_ns": 4,
  "seed": 7,
  "hotset_fraction": 0.0009765625,
  "hot_probability": 0.95,
  "observed_write_ratio": 0.2448,
  "trace_sha256": "23d14ab038fe57c97922f712fd2904d003723dac8d9742e2a2e3d0a5f301eb2d"
}
```

| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.541 | 285275.90 / 544074.00 | 284912.50 / 539791.00 | 5.14 | 1159 | 1059 |
| 2 | 0.557 | 270181.16 / 528393.00 | 268816.29 / 523576.00 | 5.30 | 1159 | 1059 |
| 4 | 0.564 | 262492.79 / 520501.00 | 261226.22 / 515875.00 | 5.37 | 1159 | 1059 |
| 8 | 0.568 | 258875.92 / 516778.00 | 257430.47 / 511957.00 | 5.41 | 1159 | 1059 |
| 16 | 0.570 | 257297.36 / 515125.00 | 255994.26 / 510396.00 | 5.42 | 1159 | 1059 |
| 32 | 0.571 | 255948.56 / 513833.00 | 255112.01 / 509104.00 | 5.43 | 1159 | 1059 |
| 64 | 0.572 | 255477.17 / 513424.00 | 254908.12 / 508695.00 | 5.44 | 1159 | 1059 |

Calculated payload rate changes from 0.541 to 0.572 GB/s for 1 to 64 banks.

## Interpretation

A broad address distribution provides independent bank work; a concentrated
hotspot repeatedly queues at the same bank and concentrates writes on the same line.
Media parallelism eventually encounters the shared payload bus and direction changes.
Read-only and write-only cases isolate those operation assumptions; the mixed case
also pays turnarounds. These are open-loop arrival traces with unbounded queues,
so high latency under overload does not represent a backpressured CPU workload.

Payload GB/s uses decimal bytes/ns over first arrival through last completion.
Read/write latency includes queueing, media, transfer and bus waiting; p95 uses nearest rank.
Bus utilization includes turnaround time. Each bank remains occupied until its request
finishes. More banks do not reduce sampled cell service latency; a hot line remains
on a single bank under this mapping. Per-line arrival order is preserved under both policies.

Wear counters remain independent of bank count because physical line identities and
write traffic are unchanged. A strict crossing above the assumed budget is flagged;
no error, device failure, wear leveling or remaining physical lifetime is predicted.

## Targets and evidence limits

DDR3-1600 target arithmetic is 1600 million transfers/s × 8 bytes = 12.8 GB/s
for a 64-bit channel. The configured bus rate borrows that numerical target as an
assumption; it does not validate a DDR interface. DDR5-class behavior remains a later target.

Energy and price estimates, if supplied, remain hypothetical; raw JSON records their inputs.
Density, realizable capacity,
cost, energy, retention and power-loss recovery require the evidence described in
[the evidence register](../evidence.md). No physical prototype measurements exist here.

A discrete-event simulation cannot establish pin, voltage, timing, protocol, training,
SPD/firmware, signal-integrity or host boot compatibility. Modeled write completion
also cannot prove durable CPU stores, torn-write handling or recovery after power loss.
