# Shared-array service budget for two DDR4 channels

Date: 2026-10-15. **Proposed requirements and calculations only.** P8S is
unbuilt and unmeasured. This budget develops the
[four-socket shared-array candidate](shared-array-four-slots.md); it does not
select a backing device, endpoint IP or fabrication-ready organization.
Existing host software remains unchanged, and the assembly contains no DRAM.

## Interface demand

Using the [DDR4 review's](ddr4-transition.md) rounded 2133 MT/s reference:

| Calculation | Result |
|---|---:|
| One x64 channel: 2133 million transfers/s × 8 B | 17.064 GB/s |
| Two channels combined | **34.128 GB/s** |
| BL8 payload per channel | 64 B |
| Ideal burst occupancy: 8 / 2133 million | 3.750586 ns |
| Concurrent two-channel demand | 128 B per 3.750586 ns |
| Nominal CK period: 2000 / 2133 | 0.937647 ns |
| Reference CL15, AL=0: 15 × CK period | 14.064698 ns to first data |

GB/s denotes decimal bytes/s. These are ideal interface ceilings, not measured
or guaranteed sustained bandwidth. Commands, bank-group restrictions and
direction changes reduce delivered payload. The combined ceiling counts reads
and writes together; it is **not** 34.128 GB/s reads plus 34.128 GB/s writes.
One channel can nevertheless read while the other writes. Four sockets do not
provide four independent channels or multiply the shared array's service rate.

The CL15 reference is not a qualified 32 GiB-module mode. Its first-data window
is not a universal limit on physical array access: ACT-triggered prefetch may
use legal tRCD before READ. Conversely, an open logical row does not guarantee
that the requested bytes hit a disclosed SRAM buffer. Budget ACT-to-data,
READ-to-first-data and every subsequent beat separately for each supported
mode. Actual timing fields remain **OPEN** until supported by the chosen
endpoint, NVM specifications and host qualification.

## Arbitration and internal work

The two channel interfaces may have arbitrary relative phase. A shared
scheduler must bound contention, including requests to the same physical
backing bank. Logical bank identities do not establish physical independence.
Partitioning, multiple ports or independent banks must provide actual service.

For each read, close command capture, mapping, arbitration, array/ECC work,
forwarding and data/strobe launch against its deadline. Nonpreemptible writes,
ECC retries, remapping or maintenance must not block a legal read too long.
Read priority alone is insufficient if writes then starve. There is no added
host-visible ready/valid handshake permitting arbitrary DDR4 delays.

An **illustrative**, unselected protection scheme with 64 data bytes and
8 ECC bytes per unit shows why internal traffic can exceed the wire ceiling:

| Assumed operation | Internal traffic | At ideal host burst rate |
|---|---:|---:|
| Full-unit write | 72 B per 64 B host burst | 38.394 GB/s |
| Masked update requiring full-unit read/modify/write | 72 B read + 72 B write per host burst | 76.788 GB/s |

With only one valid byte per burst, the second example moves 144 backend bytes
per changed byte. These are example architecture costs, not specifications of
a selected ECC scheme. Native byte writes, protection granularity, metadata
and write combining change the budget. Test dispersed masked writes that
cannot all be merged. Include ordering and correct forwarding of pending bytes.

## Queue and capacity bounds

For write arrival rate λ, effective logical drain μ and payload queue capacity
B, sustained overload fills the queue in `B / (λ − μ)`. Effective drain must
include ECC, partial-write work and maintenance. At the combined interface
ceiling with drain stopped, 64 KiB fills in **1.9203 µs** and 1 MiB in
**30.7248 µs**. These are hypothetical saturation calculations, not proof of a
particular legal host trace. Size the queue from maximum legal arrival-minus-
service backlog, including bursts and service interruptions. No finite queue
repairs a persistently inadequate drain rate. Protect pending data, masks,
ordering and mapping state at the defined power-loss boundary.

Four 32 GiB payload ranges require **137,438,953,472 bytes**, or 128 GiB.
Decimal 128 GB supplies only **119.2093 GiB** before overhead. With the example
12.5% ECC overhead, 128 GiB usable requires **144 GiB raw**, before spare cells
and metadata. Four identities must map to independently backed ranges.

## Required per-operation evidence

| Case | Acceptance evidence still required |
|---|---|
| Simultaneous cold reads | Both channels meet all beat deadlines, including physical-bank collisions and arbitrary phase |
| Simultaneous writes | Capture every permitted burst; bounded queue occupancy and sustainable effective drain |
| Read/write overlap | Bounded blocking, correct masks, ordering and read-after-write forwarding |
| ECC, retry, remap and maintenance | Worst-case latency, traffic and interruption bounds without hidden host stalls |
| Power loss and restart | Qualified hold-up/drain or persistent transaction state; consistent payload and metadata recovery |

Actual vendor bounds for cold reads, writes, internal ports/banks, ECC,
maintenance, endurance, retention, energy, startup and recovery are **OPEN**.
Capacity/density, raw-to-usable overhead and full cost also remain **OPEN**.
Calculations, formal address-mapping proofs and simulation cannot substitute
for those specifications or physical interface qualification.
