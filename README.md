# P8S NVM-1 — Nonvolatile Main Memory Research

> **Active direction (2026-10-29):** the project now targets **NCARD**, a networked local-inference card. See [ADR 0011](docs/decisions/0011-ncard-pivot.md) and [the scaling estimate](docs/reports/ncard-scaling.md). The P8S material below is retained as reference.

## Vision
Research and prototype a **DRAM-free external main-memory module** using nonvolatile memory cells, beginning with DDR3-class latency/bandwidth as stretch goals and ultimately investigating DDR5-class behavior. The host CPU may retain its existing SRAM caches. The module must not quietly use DRAM or a hidden SSD swap layer.

## Reality check
This is an exploratory research program, not a demonstrated drop-in DIMM. MRAM devices with DDR-derived interfaces do not establish compatibility with ordinary motherboard DIMM slots. DDR3-1600 has 12.8 GB/s theoretical peak bandwidth per 64-bit channel, but real random-access latency is workload-dependent. Cost, density, power, endurance, signal integrity, firmware and host boot compatibility all require validation.

## Active hardware scope

The product target is a hardware replacement that existing applications, OS,
drivers and host firmware can use unchanged. The user now requests a DDR4
starting point, a slower supported mode and **128 GB-class complete ordinary
main memory**. [The active product contract](docs/hardware/ddr4-module-contract.md)
requires P8S to replace all external DDR RAM and use the normal system allocator.
[The DDR4 review](docs/hardware/ddr4-transition.md) provisionally selects an
ASUS PRIME B460M-A with non-F Intel Core i3-10100 and investigates DDR4-2133.
The board supports 128 GB total across four slots; this establishes no P8S
compatibility. The user's clarification resolves the earlier SSD interpretation;
the nonvolatile cell technology and memory-side endpoint still need qualification.

Active work now concerns the NVM bank, hardware controller/interface, schematic,
power/isolation, layout and physical validation. Existing software models are
engineering references. [ADR 0005](docs/decisions/0005-hardware-only-product.md)
records the boundary; the FPGA/soft-CPU experiment is a separate laboratory test.

[ADR 0008](docs/decisions/0008-ddr4-first-host.md) supersedes the earlier DDR3
fixture and 1 GiB interface organization. The following DDR3 reports retain
their original scope; their pin counts, voltage, timing and SPD assumptions
must be rederived for DDR4. No hardware has been ordered or measured.

[The hardware feasibility decision](docs/hardware/feasibility-decision.md)
recorded the earlier 1 GiB PC module target and rejected the unsupported direct MR5/MIG
route. The active next gate is a qualified NVM bank plus memory-side DDR4 endpoint;
the [hardware contract](docs/hardware/module-contract.md) and unsent vendor
questions preserve historical evidence needs and require DDR4 revision before use.

[The expanded route decision](docs/hardware/route-selection.md) reviews
additional discrete NVM, fast embedded MRAM and CXL. It retains custom silicon
as a conditional qualification route, with unresolved write/endurance and
memory-side PHY requirements. [The supplier packet](docs/hardware/supplier-packet.md)
is prepared locally and unsent. No reviewed route yet qualifies the PC module.

[The preliminary endpoint specification](docs/hardware/endpoint-architecture.md)
now defines signal/data-path budgets and memory-device training duties.
[The IP review](docs/hardware/endpoint-ip-review.md) identifies a custom-design
supplier lead with a different advertised protocol, without selecting it.
[The physical acceptance plan](docs/hardware/physical-acceptance.md) separates
component measurements, DDR-pin conformance and unchanged-host replacement.
All physical cases remain NOT RUN.

[The shared-array controller design](docs/hardware/shared-array-controller.md)
now develops the user's four-socket assembly with four distinct 32 GiB logical
modules and 128 GiB usable payload as the explicit accounting target.
One [SystemVerilog address mapper](hardware/rtl/p8s_backing_address.sv) is
implemented. Its [formal proof and generic synthesis](docs/reports/shared-address-proof.md)
pass, including an intentional alias-fault check. This is hardware design
verification, not a working DDR4 endpoint or a physical RAM measurement.
[The two-channel service budget](docs/hardware/shared-array-service.md) and
[revised unsent supplier packet](docs/hardware/supplier-packet-ddr4.md) record
the remaining array/PHY qualification.

[Normalized bank-row HDL](hardware/rtl/p8s_open_rows.sv) now adds active-row
metadata for 64 logical banks per channel, with ordered command positions and
bank/socket/rank separation. [The verification report](docs/reports/open-rows-proof.md)
records bank-cell assertions, all bank-state partitions, restricted routing
checks and deliberate fault controls. [ADR 0010](docs/decisions/0010-normalized-row-tracking.md)
discloses 288 bytes of logical control metadata for two channels and the
unsupported operations. Complete DDR4 behavior and physical timing remain open;
no host software changes or physical hardware measurements are introduced.

## Existing software reference
Use Python 3.10 or newer; the implementation uses only the standard library.
On this Windows workspace, `python` resolves to Python 3.8, so use the installed
Python 3.11 launcher shown below (elsewhere, use an appropriate `python` executable).

```powershell
py -3.11 -m unittest discover -s tests -v
py -3.11 -m simulator.memory_sim --help
py -3.11 -m experiments.compare_banks
py -3.11 -m experiments.controller_demo
```

Read [requirements](docs/requirements.md), [the simulator guide](docs/simulator.md),
[ADR 0001](docs/decisions/0001-trace-simulator.md), and
[the evidence register](docs/evidence.md). The generated
[bank-count comparison](docs/reports/bank-comparison.md) records assumptions and
calculated results for five workloads and seven bank counts. It contains no
physically verified performance measurements.

Example configurable experiment:

```powershell
py -3.11 -m simulator.memory_sim --bank-counts 1,2,4,8,16 --requests 5000 --write-ratio .25 --locality uniform --seed 7 --read-ns 100 --write-ns 150 --read-jitter-ns 20 --write-jitter-ns 30 --bus-gbps 12.8 --endurance-cycles 100 --json outputs/example.json --report outputs/example.md
```

These numbers are hypothetical inputs. The deliberately small endurance budget
exercises accounting flags; it is not a vendor endurance specification.

## Layout
- `docs/` Research, architecture, requirements, risks, roadmap.
- `simulator/` Trace-driven discrete-event model, CSV parser and seeded workload generators (not cycle-accurate DDR timing).
- `experiments/` Reproducible workload and bank-count comparisons.
- `tests/` Deterministic scheduling, parsing, distribution, accounting and CLI checks.

## Completed modeling work
The software now models bank queues, FIFO/read-priority scheduling, separate
read/write service distributions, a shared half-duplex payload bus, write-cycle
concentration, optional assumed energy/cost, and read/write latency/throughput.
Initial exact-part evidence and a provisional
component/interface plan are available in [the candidate review](docs/devices/candidates.md),
[ADR 0002](docs/decisions/0002-first-component-prototype.md) and
[prototype plan](docs/prototype-plan.md). Capacity, density, retention,
power-loss recovery and actual host compatibility require independent evidence.

No DRAM or SSD swap path is modeled. The bank scheduler is an abstraction.
A separate [behavioral controller](docs/controller.md) now exercises aligned
1/2/4-byte accesses, byte lanes, held responses, startup/direction guards,
reset and power interruption. Its [diagnostic report](docs/reports/controller-demo.md)
records six transactions and 18 default interruption cases, with explicit
UNKNOWN bytes for interrupted words. This is Python software, not synthesized
RTL, a soft CPU or physical hardware. [ADR 0003](docs/decisions/0003-controller-simulation.md)
records that boundary.

[The board review and partial BOM](docs/hardware/board-selection.md) conditionally
select a Cmod A7-35T with one MR5 chip. Pin, rail, thermal, carrier and timing
gates remain. This is a laboratory fixture; the hardware-only product first
needs a viable interface to the selected PC host. Electrical design and a
complete cost review precede any authorized acquisition.
A simulation result
matching a numerical bandwidth goal cannot establish commodity DIMM compatibility.

For a separate datasheet-informed request-cost calculation:

```powershell
py -3.11 -m experiments.device_feasibility
py -3.11 -m experiments.device_feasibility --controller-clock-ns 10 --controller-overhead-ns 20 --json outputs/clocked-device.json --report outputs/clocked-device.md
```

[The component report](docs/reports/device-feasibility.md) distinguishes vendor
word cycles from derived request costs and replay. One x16 chip and four chip
lanes are different widths of one bank; they are not interchangeable with an
arbitrary simulator bank count. No hardware has been acquired or measured.

[The adversarial audit](docs/reports/adversarial-audit.md) records reproducible
failures found and fixed in experiment output handling, hotspot geometry,
startup recovery and physical-bank capacity mapping, plus the limits of the
software checks.
