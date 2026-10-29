# P8S hardware route decision after the expanded part review

**Later user update:** [ADR 0008](../decisions/0008-ddr4-first-host.md) and
[the DDR4 transition](ddr4-transition.md) supersede the active DDR3 fixture
and organization below. The cell, write-endurance and full-replacement evidence
gaps remain; do not reuse DDR3 numerical budgets for DDR4.

Date: 2026-10-15. **Hardware evidence review and calculations; no P8S physical
measurements.** The product remains a DRAM-free external main-memory replacement
used by unchanged host firmware, OS, drivers and applications. DDR3-class is
the first performance target; DDR5-class remains a later objective.

The useful next step is supplier qualification of a fast NVM array and a
memory-side DDR3 endpoint together. Current public discrete-part evidence does
not support a fabrication-ready PC module. Fast embedded MRAM is a conditional
custom-silicon research route, with major write/endurance and access/cost gaps.
It is not a selected macro, foundry contract or orderable prototype kit.

## Route disposition

| Route | Evidence reviewed | Decision / next gate |
|---|---|---|
| MR5 asynchronous MRAM | 35 ns maximum address access; 256 chips for 1 GiB raw | Component laboratory fixture only; no guaranteed cold-read fit for the selected DDR3 host |
| NETSOL parallel STT-MRAM | 65 ns maximum CE access, 80 ns address access, 240 ns minimum write cycle for reviewed 32/64 Mbit parts | Does not close the timing gap; do not mistake 15 ns page access for arbitrary cold access or durable writes |
| RAMXEED FeRAM / SPI ReRAM | FeRAM CE access maximum 65 ns and cycle minimum 120 ns; ReRAM serial transfer plus internal write completion | Neither reviewed part supplies the required cold-read/write service |
| Everspin ST-DDR3 | Historical DDR-derived part/module evidence, different published row timings and organization, close-bank persistence requirement | No unchanged-H81 qualification or current module selection |
| Avalanche high-density / synchronous MRAM | Current family listing; full timing/ordering details behind email-access viewer | Obtain exact current datasheet, errata and DRAM-free buffer disclosure; timing remains unknown |
| Fast embedded MRAM plus custom endpoint ASIC | Manufacturer research reports a 6 ns read; foundry advertises embedded MRAM platforms | Conditional qualification route only; require accessible macro, full read/write/PVT data, endurance, PHY and manufacturing proposal |
| CXL Type-3 NVM endpoint | Request/response interface can accommodate slower media; reviewed server configurations retain DDR | Alternative research route; no selected stock zero-DDR boot host, no full-replacement claim |

Exact part conditions and primary links are in [the expanded part review](fast-nvm-parts.md),
[the DDR3 review](ddr3-nvm-candidates.md), [the CXL review](cxl-route.md) and
[the original feasibility calculation](feasibility-decision.md). These decisions
apply to the reviewed evidence, not every possible memory technology.

```mermaid
flowchart TD
    S[Unchanged PC with all external DDR replaced] --> Q[Qualify NVM array and memory-side endpoint together]
    Q --> D[Current public discrete parts: timing gap]
    Q --> A[Avalanche: full datasheet still needed]
    Q --> M[Fast embedded MRAM: conditional custom-silicon route]
    M --> G[Read AND write service, endurance, power, cost and PHY gates]
    A --> G
    G --> P[Only a passing proposal can proceed to a physical module design]
    S --> C[CXL alternative: first prove stock zero-DDR boot and ordinary RAM use]
```

## Fast read evidence is not a complete memory design

TSMC's [ISSCC 2023 manufacturer abstract](https://research.tsmc.com/english/collaborations/events/event/conferences-9.html)
reports a 16 nm, 32 Mbit embedded STT-MRAM demonstration with 6 ns access at
0.7 V and one-million-cycle write endurance. These are manufacturer research
results, not P8S measurements or a packaged-part timing guarantee. The
[foundry eNVM page](https://www.tsmc.com/schinese/dedicatedFoundry/technology/specialty/eflash)
does not establish access to this particular macro or its suitability here.

The selected host's nominal DDR3-1600 READ-to-first-data budget is 12.5-13.75 ns
in the reviewed bins, assuming additive latency disabled. A hypothetical
6 ns array access would leave only 6.5-7.75 ns by subtraction for all remaining
read-path work. This is **budget arithmetic**, not a timing closure result.
Command decode, address mapping, arbitration, array variation, ECC, routing,
clock crossing and DQS/data launch require characterized bounds. Column bits
arrive at READ; an ACT-based prefetch cannot assume an arbitrary column hit.
See [the interface calculation](feasibility-decision.md) for the host source.
Close timing separately for every advertised SPD mode the stock host may
select, including clock tolerance and PHY uncertainty. A mode requiring
12.5 ns cannot use the 13.75 ns end of the range as extra margin.

The full 64-byte burst must then be supplied at the correct pin cadence. A
12.8 GB/s channel can carry 64 bytes every 5 ns under ideal continuous payload
conditions. This does not mean a legal random-row stream always achieves that
rate. Qualification must derive the worst supported legal command sequences,
mapping conflicts and read/write turnarounds, and show bounded queues for them.
Faster cell access alone supplies neither sufficient read-cycle throughput nor
guaranteed write service. Small SRAM buffering requires disclosed size and a
provable drain/service bound.

One 32 Mbit macro is 4 MiB, so 1 GiB raw is 256 such capacity equivalents,
before ECC, spares and metadata. This is a **capacity calculation**, not a
256-macro floorplan: compiler limits, ports, area, yield, package and thermal
constraints are unknown. Do not combine that research access time with another
vendor's density, endurance or interface as if they were one component.

## Endurance screening calculation

The following is an **illustrative design screen**, not a lifetime prediction
for the research chip. Assume 1 GiB of usable cells, ideal uniform wear,
one cell-cycle equivalent per host byte written, no read wear, no metadata/ECC
write amplification and no spare capacity. The vendor endurance unit and
failure statistics must still be established. With capacity `C`, sustained
array write rate `W`, and per-unit cycle budget `E`:

```text
uniform lifetime = C × E / W
required cycles = W × service_time / C
C = 1,073,741,824 bytes
E = 1,000,000 cycles (hypothetical application of the research headline)
W = 12,800,000,000 bytes/s (theoretical channel payload ceiling)
uniform lifetime = 83,886.08 s = 23.30 h
```

For an illustrative five-year service interval (`365.25 days/year`), that
continuous write rate requires approximately 1.881 billion cycles; a
continuous 10% rate requires 188.1 million. Conversely, one million cycles
over five years corresponds to only 6.805 MB/s of uniformly distributed mean
writes under these optimistic assumptions. Real hot spots, wear-leveling
traffic, read disturbance and amplification can worsen the bound; spare
capacity and a different qualified cell technology change it. Neither five
years nor either traffic rate is an approved product specification.

This screen makes write endurance a qualification gate alongside speed.
Wear leveling cannot increase the array's total available write capacity.
Hardware wear management must bound remapping/metadata latency and survive
power interruption without a new driver or host recovery API. A finite
write queue or CPU cache does not establish that lifetime requirement.

## Procurement and persistence gates

| Dimension | Evidence required before a module schematic / fabrication commitment |
|---|---|
| Read latency | Guaranteed arbitrary-address service, row conflicts, full PVT/load bounds and complete endpoint timing budget |
| Write latency / bandwidth | Acceptance versus array commit distinguished; masked-write/RMW cost, worst legal traffic, bank conflicts and maximum queue occupancy |
| Endurance | Physical wear unit, read/write disturbance, failure criterion, temperature and ECC/spare/wear-management costs |
| Density / capacity | Real macro or packaged-part geometry, usable 1 GiB organization, ECC/metadata/spares, yield and practical interconnect |
| Cost | Accessible supplier/IP/process, minimum order, NRE, tooling, test, packaging, board and power cost; no price has been established |
| Energy / thermal | Maximum read/write/idle currents per mode, concurrency, PHY/controller consumption and thermal limits; no P8S energy measurement |
| Retention | Passive retention over temperature and worn-cell state; any powered maintenance must fit host timing |
| Power-loss recovery | Precise module persistence boundary, torn-write behavior and startup time; protected payload AND addressing/order/wear metadata |
| DRAM-free implementation | BOM and explicit storage-technology disclosure for every die, cache/page buffer and controller memory |
| Stock-host use | Qualified memory-side PHY, electrical/pin/SPD/training behavior and cold/warm boot with every reference DDR DIMM removed |

Retained module bytes do not preserve data still in CPU caches or restore an
unchanged application's state after reboot. Hold-up, if needed, must be based
on worst-case pending work, degraded/spare-remap service and rail limits; no
capacitor or rail supervisor is selected from the present evidence.
Available capacitor energy is `0.5 × capacitance × (V_high² - V_low²)` within
the valid operating range, reduced by conversion losses. Include supervisor
detection, isolation, regulator dropout, ESR/tolerance and temperature/aging;
nominal energy to zero volts is not usable hold-up energy. Configuration and
hardware metadata recovery must also finish before the stock host's first
required response; a long recovery scan cannot be hidden in unspecified boot time.

## Concrete next gate

The [supplier packet](supplier-packet.md) contains an unsent Avalanche request
and a macro/endpoint qualification matrix. The current Avalanche synchronous
resource's embedded viewer displayed an Email field and Continue control on
2026-10-15. No email was entered and no request submitted. An older indexed
PDF returned 404; cached snippets are not treated as current specifications.

After current data is available, compare a **specific array + endpoint**
proposal against every gate above. A pass supports package/pin selection,
schematic, power/hold-up budget, signal-integrity analysis and complete BOM.
A failure should name the failing constraint rather than increase a simulated
bank count or silently substitute CXL expansion for complete RAM replacement.

No host/simulator/test/RTL software was changed, and no supplier message,
purchase, fabrication or P8S measurement occurred in this review.

The subsequent [endpoint decomposition](endpoint-architecture.md) makes the
controller requirements concrete. [The IP review](endpoint-ip-review.md)
adds a custom memory-side design supplier lead with a different public
protocol offering; it does not close the DDR3 gate. Use
[the staged physical acceptance plan](physical-acceptance.md) to keep component,
complete endpoint and unchanged-PC evidence separate.
