# P8S NVM-1 first PC module: hardware contract

**Scope update:** the DDR3/1 GiB organization below is historical after
[ADR 0008](../decisions/0008-ddr4-first-host.md). The active
[DDR4 product contract](ddr4-module-contract.md) retains DRAM-free/unchanged-host constraints
but requires a new DDR4 organization, PHY and timing/power contract. Do not
reuse the numerical organization or pin assumptions as DDR4 requirements.

Status: **research targets and acceptance requirements**, 2026-10-14.
No selected NVM bank, DDR3 endpoint, schematic, manufactured module or measured
performance. [ADR 0006](../decisions/0006-ddr3-hardware-feasibility.md) records
the decision to gate fabrication on those missing elements.

## Host and capacity target

Target the [H81M-K/i3-4130 host](basic-host.md) with one non-ECC UDIMM supplying
**1 GiB of usable NVM** on one 64-bit channel. This capacity is a research choice
matching a listed Intel configuration, not a demonstrated supported P8S module.
The logical starting organization is one rank, eight banks, 14 row bits and 10
column bits: `8 × 2^14 × 2^10 × 8 bytes = 2^30 bytes`.

These are host-visible logical dimensions. They do not require eight physical
DRAM chips, and they do not authorize fictitious SPD capacity. Physical NVM
must cover every usable address, with ECC/spares/metadata budgeted separately.
Target DDR3-1600 performance; 1333 is a possible earlier interface experiment,
not a replacement for that performance goal. DDR5 remains a later objective.
Source: [Intel 328897-010](../sources/intel-328897-010.pdf), Tables 4/6.

## Conceptual hardware boundary

```mermaid
flowchart LR
  CPU[Stock CPU memory controller] --> PHY[DDR3 memory-side PHY and controller]
  SPD[Module SPD EEPROM] --> CPU
  PHY --> BANK[NVM cell banks: at least 1 GiB usable]
  PHY --> BUF[Disclosed bounded transaction / row SRAM]
  PWR[Rail supervisor, isolation and any qualified hold-up] --> PHY
  PWR --> BANK
```

This is a target block diagram, not an implemented circuit. Part numbers,
pin constraints, SPD image, buffer size, rail components and layout are not
selected. Existing motherboard firmware, OS, drivers and applications must
continue unchanged. Normal CPU SRAM caches remain outside module scope.

## Timing and traffic acceptance

| Boundary | Target / required proof |
|---|---|
| Cold READ | Respond to arbitrary supported addresses at the programmed host deadline, including row-buffer/cache misses and row conflicts |
| Writes | Accept every supported legal burst without unbounded queue growth; masks, ordering and read-after-write forwarding correct |
| Sustained payload | 12.8 GB/s theoretical channel ceiling is the reference target, not a measured result; physically record delivered read/write/mixed rates |
| Timing margin | Account for decode, array, interconnect, DQS launch/capture, clock skew, jitter and setup/hold; a wire-rate headline is insufficient |
| Boot/power modes | Actual stock-host discovery/training, cold/warm resets and supported power modes must succeed |

Small SRAM buffers may be considered and disclosed, but must not become a
bulk volatile replacement hidden behind NVM. Cache-hit demonstrations do not
establish cold-access performance. The design must have a service bound for
supported traffic; changing host firmware or inventing a queue-full handshake
is outside the product scope.

## Reliability, power and usable capacity

Specify internal error detection/correction with adequate timing and capacity
overhead; the selected host exposes a non-ECC interface. Report actual physical
wear units and both read/write consequences. Hardware-required retention
maintenance must fit the host timing and remain distinct from passive power-off
retention. Endurance, density/yield, cost, energy and retention remain unqualified
until exact-part conditions and eventual measurements are available.

A power-loss claim needs a defined module persistence boundary. Account for
payload, addresses, masks and ordering state in volatile buffers. If hold-up is
needed, establish detection latency, drain time, rail power, voltage limits,
capacitor/efficiency/tolerance and isolation using worst-case conditions.
`T_drain >= pending_bytes / guaranteed_backend_rate + in_flight_time + margins`
and `E_hold >= required_power × T_drain` are budget relations, not measurements.

CPU-cache contents and automatic application recovery after reboot are not
guaranteed by retained module cells. Physical cut tests must distinguish
completed, pending and interrupted operations without inventing atomicity.

Before committing a schematic/BOM, obtain the
[specific vendor evidence](vendor-evidence-questions.md). No hardware has been
ordered and no host software or simulator code was changed for this contract.
