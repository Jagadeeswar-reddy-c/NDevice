# Research agenda

Compare STT-MRAM, other MRAM variants, ReRAM/RRAM, PCM and low-latency NAND on: cell read latency, write latency, random access granularity, sustainable bandwidth, cycling endurance, data retention, power, $/GB, availability, density, and interface compatibility.

## Starting leads requiring datasheet verification
- Everspin STT-MRAM / DDR-derived interfaces: https://www.everspin.com/
- JEDEC standards for DDR3 interface and timing: https://www.jedec.org/
- CXL technologies (future interface alternative): https://computeexpresslink.org/

Do not mix statistics from separate MRAM product lines (e.g., parallel-access part latency with another DDR-interface part's capacity). Record date, exact part number, page/table number, measurement conditions, and license/access restrictions.

## Evidence and current experiments

The links above are unverified research leads, not supporting citations for
part-specific numerical claims. [The evidence register](evidence.md) contains
the collection template and gaps across timing, bandwidth, endurance, density,
capacity, cost, energy, retention and power-loss recovery. Selected primary
MRAM evidence is now in [the exact-part comparison](devices/candidates.md)
and [source catalog](devices/catalog.json); no physical measurements exist.

[The bank comparison](reports/bank-comparison.md) uses hypothetical MRAM media
inputs to investigate parallelism, shared-bus pressure and write concentration.
It cannot select a real device or establish DIMM compatibility. Replace each
assumed value only after documenting its exact-part source and timing boundary;
controller/host overhead remains separate from raw cell timing.

## First component decision

[ADR 0002](decisions/0002-first-component-prototype.md) provisionally selects a
parallel MR5 part for a functional external-main-memory prototype and records
serial/higher-density alternatives. [The prototype plan](prototype-plan.md)
defines controller, board, power-loss and measurement gates. The sourced
[request-cost experiment](reports/device-feasibility.md) shows why narrow-word
timings cannot be substituted for complete logical-request latency. Higher
density does not automatically mean passive long-term retention or immediate
durability of accepted writes.
