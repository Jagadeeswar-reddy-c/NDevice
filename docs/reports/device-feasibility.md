# MR5A16ACYS35 component feasibility

**Datasheet-informed theoretical calculations and illustrative replay; no hardware measurements.**

## Vendor evidence

Source: [Everspin MR5 datasheet](https://www.everspin.com/sites/default/files/MR5A16A%20Datasheet%20v1.1.pdf), v1.1, January 10, 2023; retrieved 2026-10-14.
The exact industrial TSOP part and word-cycle parameters are recorded in
[the catalog](../devices/catalog.json). Capacity and request-cost conversions below are calculations.

## Workload and assumptions

```json
{
  "requests": 1000,
  "request_bytes": 64,
  "line_bytes": 64,
  "write_ratio": 0.25,
  "actual_write_ratio": 0.232,
  "locality": "uniform",
  "working_set_bytes": 65536,
  "arrival_gap_ns": 25,
  "seed": 7,
  "hotset_fraction": 0.1,
  "hot_probability": 0.9,
  "trace_sha256": "416de5a1b2868d716a25a4fcc386c18b24fbe27ae23b78202fbeddc776c067d0"
}
```

All requests are aligned at modeled line boundaries. A bank combines chip lanes in lockstep.
Line size must divide each combined physical bank capacity for this interleaved mapping.
Independent banks are a hypothetical controller/interconnect choice. Raw ceilings exclude
controller overhead, direction-change margins and board/host effects. Full inputs and hashes
are retained in [the matching JSON](<device-feasibility.json>).

```json
[
  {
    "timing": {
      "data_width_bits": 16,
      "chips_per_bank": 1,
      "read_cycle_ns": 35,
      "write_cycle_ns": 35,
      "controller_clock_ns": null,
      "controller_overhead_ns": 0
    },
    "simulation": {
      "banks": 1,
      "read_ns": 1120,
      "write_ns": 1120,
      "line_bytes": 64,
      "read_jitter_ns": 0,
      "write_jitter_ns": 0,
      "bus_gbps": null,
      "turnaround_ns": 0,
      "scheduler": "fifo",
      "seed": 7,
      "capacity_bytes": 4194304,
      "endurance_cycles": null,
      "write_amplification": 1,
      "read_energy_nj": null,
      "write_energy_nj": null,
      "bus_energy_pj_per_byte": null,
      "idle_power_mw": null,
      "cost_per_gb": null
    }
  },
  {
    "timing": {
      "data_width_bits": 16,
      "chips_per_bank": 2,
      "read_cycle_ns": 35,
      "write_cycle_ns": 35,
      "controller_clock_ns": null,
      "controller_overhead_ns": 0
    },
    "simulation": {
      "banks": 1,
      "read_ns": 560,
      "write_ns": 560,
      "line_bytes": 64,
      "read_jitter_ns": 0,
      "write_jitter_ns": 0,
      "bus_gbps": null,
      "turnaround_ns": 0,
      "scheduler": "fifo",
      "seed": 7,
      "capacity_bytes": 8388608,
      "endurance_cycles": null,
      "write_amplification": 1,
      "read_energy_nj": null,
      "write_energy_nj": null,
      "bus_energy_pj_per_byte": null,
      "idle_power_mw": null,
      "cost_per_gb": null
    }
  },
  {
    "timing": {
      "data_width_bits": 16,
      "chips_per_bank": 4,
      "read_cycle_ns": 35,
      "write_cycle_ns": 35,
      "controller_clock_ns": null,
      "controller_overhead_ns": 0
    },
    "simulation": {
      "banks": 1,
      "read_ns": 280,
      "write_ns": 280,
      "line_bytes": 64,
      "read_jitter_ns": 0,
      "write_jitter_ns": 0,
      "bus_gbps": null,
      "turnaround_ns": 0,
      "scheduler": "fifo",
      "seed": 7,
      "capacity_bytes": 16777216,
      "endurance_cycles": null,
      "write_amplification": 1,
      "read_energy_nj": null,
      "write_energy_nj": null,
      "bus_energy_pj_per_byte": null,
      "idle_power_mw": null,
      "cost_per_gb": null
    }
  }
]
```

## Calculated request cost and trace results

| Chips/bank | Independent banks | Total chips | Capacity MiB | Read/write request service ns | Raw read/write ceiling GB/s | Replayed payload GB/s | Read/write mean latency ns |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 4.00 | 1120 / 1120 | 0.057143 / 0.057143 | 0.057143 | 552375.51 / 533828.06 |
| 2 | 1 | 2 | 8.00 | 560 / 560 | 0.114286 / 0.114286 | 0.114286 | 269894.88 / 260832.89 |
| 4 | 1 | 4 | 16.00 | 280 / 280 | 0.228571 / 0.228571 | 0.228571 | 128654.57 / 124335.30 |

## Arithmetic and interpretation

Combined beat bytes = device width / 8 × chips per bank.
Request service = touched beats × rounded word-cycle time + assumed controller overhead.
One x16 chip moves two bytes per cycle; four chip lanes form one x64 bank.
The device interface is included in service, so the default adds no second device-bus charge.

The original 100/150 ns simulation inputs describe hypothetical complete logical requests.
They were not exact-part timings and should not be presented as MR5 request performance.
Queueing latency also depends on the offered trace; this replay has no CPU backpressure.

| Chips/bank | Minimum ideal independent banks for read target | For write target |
|---:|---:|---:|
| 1 | 224 | 224 |
| 2 | 112 | 112 |
| 4 | 56 | 56 |

Target = 12.8 GB/s. These counts are necessary ideal
wire-width arithmetic, not a sufficient architecture, routable board or achievable
bandwidth. Shared address/data buses, FPGA I/O limits, power and signal integrity
prevent treating a large software bank count as a free hardware speedup.

## Physical validation and product status

This part is a provisional functional prototype candidate. It does not establish
DDR3-class bandwidth or an eventual DDR5-class product. Density scaling, actual
prices, energy, retention and interrupted-write recovery remain separate evidence gates.
No physical prototype has been built, tested or ordered. See [the prototype plan](../prototype-plan.md).
