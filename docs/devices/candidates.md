# Exact-part MRAM candidate review

Review date: 2026-10-14. **Vendor specifications and calculated budgets below
are not P8S hardware measurements.** Exact values, source revisions, locations,
local copies and hashes are in [the catalog](catalog.json).

## Vendor specifications

| Candidate | Device/interface | Read and write evidence | Reliability evidence | Initial role |
|---|---|---|---|---|
| MR5A16ACYS35 | 32 Mbit, x16 asynchronous Toggle MRAM; industrial TSOP54 | Read/write cycle minimum 35 ns; read address access maximum 35 ns | Vendor states unlimited cycling and >20-year retention; low-voltage write inhibit | Provisional functional main-memory prototype |
| EM064LXOAB320IS2T | 64 Mbit, x8 octal DTR STT-MRAM | 200 MHz interface; 13 read dummy clocks; zero write dummy clocks; 75 ns CS-high minimum | Table31 specifies 10^14 writes per aligned 32-byte unit and 10 years at 85 C | Capacity/pin-count comparison; distinct serial controller |
| EMD4E001G16G2-150CAS2 | 1 Gbit, x16 modified ST-DDR4 | ACT-to-read/write >=135 ns; read command to first data 15-18 ns; STORE >=380 ns, subject to mode/sequence | Table5 specifies 10^10 page accesses and 3 months retention at 70 C from last access | Later density/persistence-controller research |

Primary sources:

- [MR5 datasheet v1.1](https://www.everspin.com/sites/default/files/MR5A16A%20Datasheet%20v1.1.pdf), printed pp1, 6, 8-12; [exact-part listing](https://www.everspin.com/products/series/mr5a16a).
- [EMxxxLX/B/HR v3.7](https://www.everspin.com/system/files/2026-07/EMxxxLX_B_HR%20Datasheet%20v3.7_0.pdf), pp25, 32-33, 66, 71; [exact octal listing](https://www.everspin.com/products/series/em064lxo).
- [EMD4E001G CAS2 v1.3](https://www.everspin.com/sites/default/files/EMD4E001GAS2_1.3_10102022.pdf), pp21, 32, 34, 63, 116; [exact CAS2 listing](https://www.everspin.com/products/series/emd4e001g).

The manufacturer lists these selected order codes as **MP**. Dated public
MR5 and FPGA board price/reported-stock snapshots are recorded separately in
[the partial BOM](../hardware/bom.json). They are not binding quotes or reserved
stock; delivered cost and sample availability remain unknown. Distributor
evidence for the other candidates has not been established here.
The MR5 45 ns automotive grade is not substituted for the selected industrial
part. EM064 SC/HR variants and EMD CAS1 are not substituted for the selected
parts. Source tables take precedence over general marketing wording.

## Calculated component budgets

These are first-principles conversions under explicitly stated interface
assumptions. They exclude measured controller, board, host, ECC and thermal
effects; minimum-cycle operation requires all other timing limits to be met.

| Configuration | Calculated capacity | Assumed transaction boundary | Calculated time for 64 B | Ideal component rate |
|---|---:|---|---:|---:|
| One MR5 x16 chip | 4 MiB | 32 consecutive 16-bit cycles at 35 ns | 1,120 ns | 0.057143 GB/s |
| Four MR5 chips, one x64 bank | 16 MiB | 8 consecutive 64-bit cycles at 35 ns | 280 ns | 0.228571 GB/s |
| One EM064 octal chip | 8 MiB | 8D-8D-8D command/address/payload plus dummy and deselect | Read 315 ns; write 250 ns | Read 0.203175 GB/s; write 0.256000 GB/s |
| One EMD CAS2 x16 chip | 128 MiB | Wire transfers only at catalog 1333 MT/s | Not a full random/durable transaction budget | Approx. 2.666 GB/s wire ceiling |

For the serial illustration, a 200 MHz clock is 5 ns. Command and address use
1+2 clocks; 64 B uses 32 DTR clocks. Reads add 13 clocks and both operation
budgets include 75 ns deselect. Persistent-mode initialization, signal timing,
controller overhead, direction changes and durable-write behavior are outside
that simplified arithmetic. In particular, the serial write frame budget is
not a durable completion bound. It is not a cell-latency result.

Four MR5 lanes widen **one bank**; they do not become four independent queues.
Likewise, four EMD x16 devices on common command pins form a hypothetical x64
rank with 512 MiB capacity and about 10.664 GB/s wire ceiling. Its rank has
8 banks, rather than 32 independently commanded device banks. Combining
devices on one serial bus primarily adds capacity; independent-channel
bandwidth requires actual independent interfaces and controller resources.

For MR5, [the reproducible calculation/replay](../reports/device-feasibility.md)
uses `ParallelTiming` to charge complete word transfers to each logical
request. A controller with an assumed 10 ns clock rounds a word cycle to
40 ns, giving 1,280 ns per 64 B for one chip or 320 ns for four lanes, before
additional margins. Software bank count is not an FPGA pin or routing budget.

## Product implications

The old 100/150 ns logical-request assumptions do not describe these selected
devices. Fast access to one narrow word is different from moving a CPU line.
The first MR5 prototype is useful for ordinary memory operations and recovery
research; it does not satisfy the 12.8 GB/s DDR3 target. Preserve that target
as the separate performance milestone and DDR5-class behavior as a later goal.

The EMD device needs particular care: its page buffers are volatile and their
physical storage technology is unspecified in the reviewed public document.
The DRAM-free internal implementation is therefore not yet established.
Write-data timing is not durable-write completion. The retention/access-cycle
conditions also do not support an assumption of passive multi-year storage.
The current simulator lacks its activate/page/store/scrub and power-fail
protocol. Do not create an EMD profile by plugging CAS latency or STORE time
into the generic `read_ns`/`write_ns` fields.

For EM064, p34 describes an internal input/write cache and WIP after the final
payload/CS edge; its storage technology and a numerical main-array commit
bound are not established by the reviewed document. WIP polling is part of
controller completion design. Its register-write timing must not be used as
a main-array durability bound. Confirm the internal cache is compatible with
the no-DRAM constraint before selection. Bring-up must also follow the
post-reflow initialization and startup/brownout procedures in pp54, 64-65.

The older [FPGA integration guide](https://www.everspin.com/sites/default/files/Enabling_Xilinx_FPGA_Controllers_for_ST-DDR4_Persistent%20Memory_v1.1.pdf)
requires controller changes and power-fail draining with supply hold-up.
Its mixed DRAM/MRAM examples are outside P8S's permitted architecture. Current
controller/tool support and hardware files have not been validated. Source
inconsistencies in store naming and older organization prose require vendor
clarification before a design is based on them. No manufacturer contact has
been sent.

## Evidence still needed

| Area | Current evidence | Next validation |
|---|---|---|
| Read/write latency and bandwidth | Timing tables and simplified transaction budgets | Isolated and loaded physical measurements at stated request/response boundaries |
| Endurance | Vendor statement or unit-specific finite table | Correct wear unit/access accounting; finite stress experiments cannot prove rated lifetime |
| Capacity and density | Device bit capacities and package choices | Address/wiring/packaging yield, controller resource and thermal analysis; cell/die density is unknown |
| Cost | Dated public board/MR5 listing snapshots in partial BOM; no binding quotes | Complete controller, PCB, assembly, equipment and delivered costs; no acquisition authorized |
| Energy | Mode-specific current tables in catalog; MR5 maximum-current/supply budget must be reconciled with its package dissipation rating | Rail-level energy and thermal/operating-point review; do not treat typical currents as per-request energy |
| Retention | Vendor conditions | Controlled power-off/temperature tests and maintenance requirements; short tests do not prove years |
| Power-loss recovery | Inhibit/store descriptions | Controlled interruptions, acknowledged-write tracking, torn-write classification and recovery |
| Host interface | Experimental-controller plan | Soft-CPU main-memory execution first; stock DIMM pin/protocol/training/boot remains unverified |

The original illustrative bank sweep is still valid as an exploration of its
recorded hypothetical inputs. These sourced component budgets are a different
experiment; they do not retroactively turn that sweep into a hardware benchmark.
