# P8S DDR3 memory-side endpoint: preliminary hardware specification

**Historical DDR3 specification:** [ADR 0008](../decisions/0008-ddr4-first-host.md)
changes the active interface to DDR4. Its signal counts, organization and timing
must be rederived; see [the transition review](ddr4-transition.md).

Date: 2026-10-15. **Proposed hardware decomposition and arithmetic only.**
No endpoint IP, FPGA package, NVM macro, implemented RTL, timing closure or
physical result is selected by this document. It refines the
[module contract](module-contract.md), not a fabrication-ready schematic.

The target is one rank, eight logical banks and 1 GiB usable on a 64-bit
DDR3 interface. Existing host firmware, OS, drivers and applications remain
unchanged. No DRAM die/cache is permitted in the module. Bounded disclosed
SRAM for transactions, tags and control is conditional on a complete design.

## Hardware responsibilities

```mermaid
flowchart LR
    HOST[Stock CPU memory controller] --> CA[CK and command/address capture]
    CA --> STATE[Mode registers and eight logical bank states]
    CA --> DEAD[Fixed read/write timing and training response engine]
    STATE --> MAP[Logical address decode and hardware remap]
    MAP --> READ[Read selection: pending writes, optional bounded SRAM, NVM]
    NVM[Qualified NVM banks with internal ECC] --> READ
    READ --> TX[Read serializer and DQS launch]
    DEAD --> TX
    TX --> HOST
    HOST --> RX[Write DQS capture, deserializer and byte masks]
    RX --> QUEUE[Bounded write entries and forwarding state]
    QUEUE --> NVM
    QUEUE --> READ
    SPD[Truthful SPD EEPROM] --> HOST
    POWER[Supervisor, isolation and qualified hold-up] --> QUEUE
    POWER --> NVM
```

These are logical responsibilities, not separate selected chips. Reset,
clock/power-mode handling and protected metadata cross several blocks. No
block can introduce a new wait/ready pin into the DDR3 host interface.

## Preliminary signal budget

For the selected logical organization, the following is a **calculated
functional conductor budget** for a single consolidated endpoint. Count both
conductors of each differential pair. It is not the 240-pin connector pinout
or a package recommendation.

| Group | Conductors | Endpoint role during ordinary operation |
|---|---:|---|
| DQ | 64 | Bidirectional data |
| Eight DQS differential pairs | 16 | Input for writes; output for reads |
| DM | 8 | Input byte mask, one per byte lane |
| A0-A13 | 14 | Multiplexed row/column/mode/control addressing |
| BA0-BA2 | 3 | Logical bank / mode selection |
| RAS#, CAS#, WE# | 3 | Command inputs |
| CS#, CKE, ODT, RESET# | 4 | Rank, clock/power and interface control inputs |
| One CK differential pair | 2 | Host clock input |
| **Subtotal** | **114** | Selected organization only |

SPD bus wiring is additional and can terminate at a separate EEPROM. Power,
ground, reference voltages, termination/calibration connections, configuration,
NVM-side signals and diagnostics are excluded. Actual module clock routing,
unused connector signals and package/bank restrictions require the complete
UDIMM design and chosen PHY; do not wire a PCB from this table. Multiple
endpoint slices may divide the pins but introduce clock, configuration and
shared-state requirements.

Signal roles and command features are cross-checked against Alliance Memory's
[AS4C128M8D3 reference datasheet](https://www.alliancememory.com/wp-content/uploads/AS4C128M8D3-12BAN_Alliance-Memory_1Gb-DDR3_128M-x8_AS4C128M8D3-Automotive-40105C_Rev-2.0.pdf),
Rev 2.0, April 2016, Ball Descriptions and Operation Mode Truth Table. This DRAM is a protocol reference, **not a P8S
component candidate**. The Cmod A7's 52 exposed GPIO cannot supply even this
functional endpoint budget; it remains the separate MR5 component fixture.

## Data width, clocking and deadlines

The following calculations apply to the DDR3-1600 target, without claiming
that a 200 MHz fabric implementation will close timing:

```text
DQ unit interval       = 1 / 1.6 billion transfers/s = 0.625 ns
CK period              = 1.25 ns
BL8 on 64 DQ           = 8 × 64 bits = 512 bits = 64 bytes
Ideal burst occupancy  = 8 × 0.625 ns = 5 ns
Example parallel path  = 512 bits × 200 MHz = 12.8 GB/s
```

A quarter-rate implementation would therefore need to move an entire burst
each 5 ns core tick at ideal payload saturation, plus masks and control. It
must preserve up to four CK command positions within that tick; a single
unordered command input per core tick is not equivalent. An asynchronous
FIFO's variable latency cannot simply be inserted into a fixed response path.
Clock crossing, command phase, serializer phase and training need a design
with bounded latency, not merely matching average bit rate.

The reviewed host bins give nominal READ-to-first-data windows of
12.5/13.75 ns for CL10/11 at DDR3-1600 with AL=0, and 12/13.5 ns for CL8/9
at DDR3-1333. Source: [Intel 328897-010](../sources/intel-328897-010.pdf),
Tables 4/6. These pin-interface budgets are not CPU-load measurements.
Neither 1333 nor a slower SPD fallback proves the 1600 target.

For each advertised mode, close the complete path separately:

```text
command capture/decode + address/remap + read selection + array/ECC work
    + data/strobe launch + implementation uncertainty <= that mode's budget
```

This is an allocation relation, not a complete DDR AC timing equation. The
actual PHY must satisfy strobe/clock offsets, output-valid/setup/hold windows,
clock tolerance, skew and electrical limits at the specified reference plane.
Pipeline stages count against latency as well as throughput. A page hit,
pending-write hit or bank-parallel average cannot replace the arbitrary cold
read bound. The NVM and PHY timing fields remain **unknown**.

## Command and training responsibilities

| Event | Proposed endpoint responsibility | Required proof |
|---|---|---|
| Power-on / RESET# | Establish valid rails, safe I/O, configuration and hardware metadata; enter defined protocol state | Ready before the unchanged host needs responses, including resets without loss of module power |
| MRS | Decode mode/register selection and update burst, latency, training and termination behavior | Every implemented and advertised mode agrees with SPD and actual hardware |
| Write leveling | Receive host strobes and produce device-side feedback on data pins | Real per-lane clock/strobe relationship, no software bypass or fixed success pattern |
| MPR reads | Supply required calibration pattern through the real read PHY | Training response independent of ordinary NVM payload |
| ACT | Latch row for the addressed logical bank; optional prefetch remains bounded | Eight-bank state and address coverage; prefetch misses still meet deadlines |
| READ / WRITE | Combine open row, bank, column and burst mode; launch/capture strobes/data and masks | First data, complete burst, partial writes, ordering and direction changes |
| PRE / auto-precharge | Update the relevant bank state after allowed operation timing | Correct next legal access; no premature loss of pending writes |
| REF | Honor host-visible command/timing behavior | NVM maintenance must fit independently; refresh slots are not unlimited drain time |
| Power-down / self-refresh | Preserve payload and required state while handling entry/exit and clocks | Recovery and first legal access meet the advertised mode's bounds |
| ZQ / ODT | Meet calibrated drive/termination behavior and timing | Chosen I/O implementation and physical waveforms, not a no-op placeholder |

Alliance's reference datasheet State Diagram, Truth Table, MPR and ZQ
Calibration sections illustrate these categories; it does not specify a custom PHY. AMD's
[write-leveling description](https://docs.amd.com/r/en-US/ug586_7Series_MIS/Write-Leveling)
explicitly separates controller-driven DQS from device-driven DQ feedback.
P8S implements the **device side**. Standard MIG performs the controller-side
role and cannot be relabeled as this endpoint.

This responsibility table is not a complete JEDEC command/timing specification.
Before implementation, resolve the applicable complete standard, selected
PHY's supported feature set, and stock-host command traces. Unsupported legal
commands cannot be silently ignored. No missing opcode/timing is guessed here.

## Logical addressing and write state

With 14 row bits, 10 column bits, three bank bits and eight bytes per word:

```text
word_index = ((logical_bank × 2^14 + row) × 2^10 + column)
byte_index = word_index × 8 + byte_lane
capacity   = 8 × 2^14 × 2^10 × 8 = 2^30 bytes
```

This is a proposed internal canonical layout, not the CPU's undocumented
physical-address-to-DDR mapping. A burst's column order/wrap follows its actual
DDR mode and start column. A10/A12 command functions must not be counted as
extra payload address bits. Hardware remapping/ECC/spares preserve the full
usable address range; a capacity report or SPD field cannot create cells.

Each pending write requires payload, per-beat byte masks, destination and
ordering/valid/commit state. Newer masked bytes must forward correctly to a
following read without erasing older unmasked bytes. ECC-unit read/modify/write,
eviction, remapping, retry and maintenance consume real service bandwidth.
CPU cache coherence remains the host's responsibility; the endpoint must
preserve the ordered memory operations it actually receives.

For an **illustrative** 64-entry queue of full BL8 bursts, the bare storage is:

```text
payload per entry             = 512 bits
byte masks per entry          = 64 bits
first-word logical address    = 27 bits (3 bank + 14 row + 10 column)
bare total                    = 64 × (512 + 64 + 27) = 38,592 bits = 4,824 B
payload capacity              = 4,096 B
fill time with no backend service at ideal 12.8 GB/s payload = 0.32 us
```

Tags, mode/order/valid/commit state, protection and implementation padding add
storage. This is not a selected queue size or proof that a legal pattern has
zero service. It demonstrates the need to qualify occupancy against backend
service. No finite queue makes a persistently insufficient service rate safe.
Forwarding preserves read-after-write behavior, not power-loss durability.

## Design-review outputs before choosing a package

Require a specific endpoint offer or implementation proposal containing:

1. Memory-side PHY role, legal access/license, process/FPGA revision and all
   required training/power modes; controller-master and simulation-only IP fail
   this role gate.
2. Pin/bank map, voltage/reference/termination design and complete timing for
   each advertised mode, including startup/configuration readiness.
3. A qualified NVM mapping with cold reads and sustainable writes/maintenance,
   ECC and endurance costs, bounded queues and disclosed SRAM.
4. Defined module persistence boundary and recovery: payload, masks, forwarding,
   ECC and mapping metadata protected through worst-case drain and rail loss.
5. Complete density, usable-capacity, power/energy/thermal and cost estimates
   with unknowns explicit, followed by the [physical acceptance plan](physical-acceptance.md).

No new board, SPD byte image, trace timing threshold or fabricated result is
selected here. [The supplier packet](supplier-packet.md) remains unsent.
Source roles, revisions and access limits are recorded in
[the endpoint-source ledger](endpoint-sources.json).
