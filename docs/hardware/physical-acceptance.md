# Physical acceptance from component bench to unchanged PC

**Interface update:** [ADR 0008](../decisions/0008-ddr4-first-host.md) replaces
the DDR3 fixture with [the DDR4 investigation](ddr4-transition.md). The staged
C/D/H evidence boundaries remain useful; the DDR3 limits and H81-specific
cases below are historical and need a DDR4 limit sheet/fixture revision before
execution. No DDR4 physical case has run.

Date: 2026-10-15. **Proposed physical test procedure; every result is NOT RUN.**
No P8S module, instrumented bench or measured prototype exists. This procedure
turns the [module contract](module-contract.md) into records for a future exact
array/controller design. It does not qualify any reviewed device or authorize
fabrication, equipment purchase or supplier contact.

Three gates answer different questions: **C** verifies the selected component,
**D** verifies the complete module against legal DDR3 commands at its pins, and
**H** verifies unchanged-stock-host replacement. Passing C cannot pass D or H.
The [route decision](route-selection.md) still requires an array and a
memory-side endpoint proposal before committing to a module schematic.

## Set the limits and record before powering a candidate

Create one run record per unit, configuration and environmental condition.
Keep vendor specifications, design limits, calculated budgets and measured
values in separate columns. A field without evidence is **OPEN**, not a pass.

| Required record field | Contents |
|---|---|
| Identity | Run ID/date/operator; DUT serial and exact die/package/board revisions; controller/PHY configuration identity; complete BOM and disclosed SRAM/buffers; usable/physical/reserved capacity |
| Conditions | Rail setpoints and measured minima/maxima; ramp/cut profiles; ambient and measured device temperature; timing/mode/load; physical address mapping; stimulus identity/seed and operation count |
| Acceptance limits | Source title, revision, page/table and applicable part/grade/mode for every electrical/protocol limit; separately approved product performance, wear, retention and recovery limits |
| Instruments | Instrument/probe IDs, calibration status, bandwidth/time resolution, probe point, loading/de-embedding, capture trigger and uncertainty; reference-DIMM/DUT fixture differences |
| Observations | Raw command/data/rail traces and location/hash; expected/actual data; error address/mask; completed transactions and delivered bytes; duration and latency distribution; queue occupancy/commit events where observable |
| Disposition | PASS / FAIL / OPEN / NOT RUN for each case; actual margin to the applicable limit; anomalous or excluded samples; reason, owner and next action; reviewer/date |

Before execution, fill a limit sheet for every advertised SPD mode, supported
power state and operating corner from the exact device, endpoint, connector
and applicable DDR specifications. No generic oscilloscope threshold or
invented JEDEC number is supplied here. The [host timing review](interface-feasibility.md)
is a starting constraint, not a complete compliance specification. Missing
limits, inaccessible standards or uncharacterized corners block the relevant
gate. A typical-condition capture cannot establish a full-temperature rating.

Keysight's [DDR3 compliance methods guide](https://www.keysight.com/zm/en/assets/9922-01253/reference-guides/D9030DDRC-DDR3-Test-Software-MOI-latest.pdf)
is an instrument-vendor reference for separating read/write electrical and
timing measurements. It does not supply P8S measurements, select equipment,
replace the applicable full specification, or authorize installing anything
on the unchanged product host. The proposed
[endpoint architecture](endpoint-architecture.md) defines the hardware duties
that these cases must eventually exercise.

The limit sheet must also define the system latency/bandwidth comparison,
permitted error outcome, service life and workload, passive retention interval,
maximum recovery time and atomicity/persistence claim. Those product thresholds
remain open. Do not choose a passing threshold after seeing the measurements.

## C — Isolated component and power bench

Use a reviewed carrier with appropriate rails, isolation, supervision and
probe access; begin without a PC DIMM socket. A standalone instrument/requester
is a laboratory boundary and supplies no evidence of stock-host compatibility.
Its controller wait states must remain visible. The MR5/Cmod proposal in the
[prototype plan](../prototype-plan.md) is one component experiment, not an
approved DDR endpoint or a substitute for the fast-array qualification.

| Case | Controlled operation and evidence | Passing condition / gate |
|---|---|---|
| C1: safe power and identity | Check unpowered continuity and exact pin map; capture startup, reset, shutdown and supply sequencing with all relevant I/O supplies. Record control levels while the requester is unconfigured and the memory rail is absent. Check device identity where provided. | Every used electrical/startup/output-release limit is met; no prohibited drive/back-power path; exact unit and DRAM-free storage path documented. Otherwise stop before traffic. |
| C2: capacity and lanes | Across the entire implemented address space, write address-derived values, then verify them before rewriting. Add walking address/data bits, complements, boundary and byte-lane patterns, and distinct values at suspected mirrored addresses. Repeat patterns so simple address hashes cannot conceal aliasing. | Every claimed usable address is independently backed and every selected lane updates correctly; untouched lanes and surrounding addresses retain expected values. Report raw capacity separately from usable capacity after ECC/spares/metadata. |
| C3: cold random read and write | Predeclare sequential, uniform-random and row/bank-conflict address lists. Include first access, changed page/row and a footprint exceeding every disclosed payload buffer. Capture address/control-to-valid-read data; capture write acceptance and array completion separately. Repeat with cache/page hits explicitly labeled. | Correct data and compliance with exact component limits in every tested condition. State measured minima/mean/tails/maxima and sample count; no component result is called CPU load latency or DDR compliance. Unobservable commit timing remains OPEN. |
| C4: loaded service | Run read-only, write-only and alternating/mixed traffic at predeclared offered rates, bursts and address lists. Include direction changes and partial writes; run longer than the calculated buffer-fill transient. Capture accepted/completed counts, occupancy if accessible, and drain time after traffic stops. | Delivered useful bytes, latency and bounded backlog meet the predeclared component design budget. Count masks, RMW, ECC and background work in service cost; a short SRAM-buffered run cannot pass sustained write service. |
| C5: recovery and wear mechanism | Run the power-cut, ECC/wear and retention cases below at the component boundary, with its exact commit and failure domains. | The stated component claim passes its cases; anything requiring a different future controller stays OPEN. |

Do not overclock a component until its published worst-case limit disappears
from the budget. Faster observed access in a few samples is a measurement of
those samples, not a new guaranteed part specification.

## D — Complete module on a DDR command tester

Only start D after the complete electrical design and array/endpoint service
budget are reviewed. Use an independently qualified **DDR3 host-side command
tester** with a compliant clock, command/address/data/strobe interface and a
passive observation path. A controller such as MIG driving external memory
does not itself become the memory-side P8S endpoint. Record tester capability
and validate its capture/checking path against the reference DIMM first.

Instrument software and standalone tester firmware belong to this isolated
laboratory setup; their identities must be recorded. They cannot become a
required driver, firmware change or diagnostic dependency on the product host.
No new tester implementation or instrument software is supplied by this plan.

The tester must issue only sequences legal for the DUT's advertised mode when
assessing conformance. Boundary cases approach the sourced legal minima; an
illegal command deliberately issued for robustness is a separate experiment
and cannot supply a conformance failure or pass. Freeze the sequence list,
address mapping, all mode settings and expected data before each comparison.

| Case | Command-level operation and evidence | Passing condition / gate |
|---|---|---|
| D1: discovery and electrical behavior | Verify connector/rail/SPD identity, real capacity and supported modes; capture initialization/reset and all required training/calibration exchanges. Measure DQ/DQS/clock/command behavior, termination and bus release at the pins under reviewed loads/corners. | All applicable sourced limits and training operations pass for every advertised mode. An SPD declaration cannot waive a failing array or endpoint deadline. No supported mode may be left untested and still claimed qualified. |
| D2: cold reads and burst cadence | Issue legal ACT/READ/PRE sequences for arbitrary columns, row misses/conflicts and interleaved banks. Sweep full usable addresses and a footprint beyond buffers; include the first read after supported reset/power-state entry/exit. Capture command edge to first data and every beat's position/data. | Every legal tested request receives correct data at the programmed pin deadline, including full burst cadence and bank conflicts. Classify hits separately. Passing first-data timing alone does not pass the burst. |
| D3: writes, masks and ordering | Issue full and masked bursts across all lanes/burst positions; read back selected and preserved bytes. Exercise legal write-to-read/read-to-write turnarounds, same-address read-after-write, repeated hot addresses, bank/row conflicts and legal precharge after writes. | Correct data and preservation of masked bytes; all pin timing and ordering limits met. Distinguish forwarding from NVM commit, and measure delayed drain/metadata work. No ready/valid backpressure may be invented on the DDR link. |
| D4: sustained worst supported traffic | Replay the declared read/write/mixed cases and adversarial legal bank/row mappings, including refresh/power management and maintenance contention. Observe buffers and post-run drain; account for any internal throttling. | Correct service without missed deadlines, overflow or unbounded backlog under the supported traffic contract. Report observed read/write/mixed payload separately from the theoretical channel ceiling. Finite tests corroborate, but do not replace, the worst-case service bound. |
| D5: refresh and power states | Exercise required refresh commands and every advertised power-down/self-refresh/reset sequence, entry/exit and reinitialization. Include array wear maintenance/remapping during traffic. | Legal command behavior and first-response deadlines met; no loss of retained/committed data beyond the stated failure domain. NVM cells not needing refresh does not permit the endpoint to ignore host protocol. Unsupported states must not be advertised as supported. |
| D6: capacity, faults and module power cuts | Repeat C2 through the host-visible mapping. Run the cases below with the complete controller, buffers, ECC/wear metadata and hold-up, including startup readiness. | Full usable capacity, declared fault handling and persistence/recovery boundary pass. All required configuration/recovery completes before the host's first required response. |

## Common fault, persistence and physical-value cases

These cases attach to both C and D; label the tested boundary. Use an external,
independently powered recorder for expected writes, cut trigger and rail traces.
The recorder's write list is test evidence, never a recovery mechanism required
by the product. Preserve the initial raw readback before any boot/diagnostic
initialization can overwrite the region being examined.

Define write completion for the exact boundary before P1. A component requester
may provide a controller acknowledgement; DDR3 has **no per-write
acknowledgement**. At gate D, record the legal write command and final valid
data/mask beat plus the applicable write-recovery interval, and separately
state which accepted writes the module promises to preserve. Pin acceptance
is not an observed NVM commit or a CPU-store completion. Any internal commit
telemetry is laboratory evidence, not a required host-software interface.

| Case | Procedure and record | Acceptance interpretation |
|---|---|---|
| P1: completed versus interrupted writes | Sweep cuts through pre-acceptance, payload/address/mask capture, array programming, controller acknowledgement where provided / forwarding, metadata update and any drain interval. Include clean off/on, brownout, reset-only and externally powered I/O conditions. Record actual rail collapse rather than trigger time alone. Read back affected and neighboring addresses without initializing them. | Classify each word/byte/declared atomic unit as old/new/torn/lost/uncorrectable and whether it crossed the defined acceptance/persistence boundary, was pending or was interrupted. Protected writes must satisfy the declared module persistence boundary; interrupted writes must remain within the documented failure domain. No untested cache-line atomicity is inferred. |
| P2: hold-up and restart | Cut at the declared maximum pending payload plus address/mask/order/ECC/wear metadata state and worst service/rail/temperature condition. Measure supervisor response, isolation, usable rail interval, drain/commit and subsequent cold-start readiness. Include reviewed capacitor tolerance/aging and conversion losses in the budget. | All protected state commits before rails leave their valid range; no back-power dependency; metadata and configuration recover within the declared host deadline. A nominal capacitor calculation alone cannot pass. If no hold-up is required, prove the alternative commit boundary instead. |
| F1: ECC and physical wear | On the isolated bench, use only a reviewed fault-injection method with a known fault location/extent. Exercise specified correctable/uncorrectable cases, partial-write RMW and remap/spare exhaustion, including cuts during metadata updates. Run bounded read/write/disturbance stress with address-local cycle counts and temperature history. | Correctable data returned within service bounds; uncorrectable data not silently passed as valid, using a qualified hardware response available to this non-ECC host. Mapping and ECC state remain consistent across cuts. Report test exposure and errors, not a lifetime extrapolated from zero observed failures. Undefined containment/remap timing blocks the claim. |
| V1: energy and thermal | Measure all module rails simultaneously for idle, cold reads, writes, mixed traffic, refresh/maintenance and power recovery. Subtract a separately measured fixture contribution only with its method/uncertainty disclosed. Count useful completed bytes and interval; record device/controller/PHY temperatures. | Report joules/useful operation or byte, average/peak power and thermal margin for each condition against approved limits. CPU TDP, a single chip's current or excluded hold-up charging is not module energy. |
| V2: retention, density and cost | Store patterns at declared worn states, power off for stated intervals/temperatures, then read before rewrite/maintenance. Record physical die/package count, occupied board area/height, controller/buffer/metadata/spare capacity and assembly identity. Use dated quotes and actual assembly/test/yield costs where available. | Claim only the tested retention interval plus separately labeled vendor qualification; short tests do not prove years. Report usable GiB per module/area and cost per usable GiB with inclusions, quantity and quote date. Missing yield, NRE or qualification cost stays OPEN. Powered scrubbing is not passive retention. |

## H — Stock PC with all reference DDR DIMMs removed

Use the exact [H81M-K/i3-4130 fixture](basic-host.md) only after D passes its
required modes and electrical checks. Before A/B testing, record the already
working stock BIOS image/version/settings, OS/kernel, drivers, application
binaries and existing diagnostic versions. Freeze these identities and the
boot disk image for baseline and replacement. No BIOS flash/patch, training
override, special driver, kernel/boot-parameter change, allocator, persistence
API or application edit can be used to earn product acceptance.

| Case | Controlled comparison | Passing condition / gate |
|---|---|---|
| H1: reference baseline | With the selected reference DIMM, record cold/warm boot, discovery, trained mode, recognized capacity, workload correctness and performance. Save the same physical captures available for P8S. Establish that the frozen image actually runs on this legacy host. | Working documented baseline; failure here invalidates the comparison rather than failing P8S. The reference DIMM is a comparator outside the proposed module. |
| H2: zero-DDR startup | Power off, remove **every** reference DDR DIMM, inspect both slots and record the P8S-only hardware configuration. Cold boot and warm reset using the same firmware/settings/image; capture discovery/training, recognized usable memory and time to first required memory response. | Stock host boots and uses the actual claimed P8S capacity without auxiliary DDR memory or changed software. A CXL device beside boot DRAM, hidden payload SRAM copy or externally populated DRAM path cannot pass. |
| H3: ordinary use and correctness | Run the same already frozen applications and available diagnostics with code/data/stack/heap in ordinary system memory. Include existing multi-core/atomic/coherence and peripheral DMA workloads where the frozen image provides them. Record completion/output checks, errors, paging/storage I/O and thermal state; correlate external memory traffic where measurable. | Correct ordinary operation and memory consistency for the declared workload set. CPU caches remain enabled normally. Cache hits, disk paging or a working desktop alone do not measure NVM cold access or exhaustive memory correctness; missing coverage remains OPEN. |
| H4: latency and delivered bandwidth | Compare predeclared random-read, random-write and mixed workload measurements only where the frozen baseline already has a suitable measurement path. Keep workload, affinity/settings, address footprint, run duration and actual trained mode recorded; separate module-pin service from CPU/system latency. | Meets the predeclared performance criterion at its stated boundary. No criterion or suitable existing measurement means NOT QUALIFIED for that performance claim; do not introduce a special host path to make it pass. |
| H5: supported power cycles and repeated use | Repeat the host's supported startup/reset/sleep/resume/shutdown scenarios and declared operating conditions using frozen settings. Verify ordinary correctness afterward; perform retained-byte cut analysis on the isolated tester so stock firmware cannot overwrite the evidence. | Reliable supported host operation with unchanged software and no unexpected initialization delay. Retained cells do not imply recovery of CPU-cache contents or automatic restoration of an application's pre-cut state. |

The planned reference DIMM is 4 GiB while the P8S target is 1 GiB. Do not
silently compare whole-system throughput under different memory pressure.
Use the same declared footprint fitting both configurations for a performance
comparison, report installed/available capacity and paging, and identify any
result affected by the capacity difference. Do not change boot settings between
runs to conceal it. The full-capacity/aliasing proof belongs to D; an OS cannot
normally expose every reserved physical byte to an ordinary application.

## Release record and current gaps

Close each gate independently with the exact tested unit, mode, workload and
environmental scope. A result outside that scope is a new qualification case.
Publish raw failures and excluded runs alongside aggregate graphs. Simulation
curves may accompany the report only with their own assumptions and labels;
they cannot fill missing physical observations.

| Gate | Current disposition | Missing prerequisite |
|---|---|---|
| C: component evidence | NOT RUN | Qualified exact component/carrier/power and measurement plan, equipment and approved acquisition |
| D: DDR module evidence | NOT RUN | Selected fast array plus memory-side endpoint, sourced full limit sheet, complete design and qualified tester |
| H: unchanged-host replacement | NOT RUN | D acceptance, actual stock fixture, frozen working baseline and P8S-only boot/correctness evidence |
| Performance/lifetime product claim | OPEN | Approved numerical system criteria, traffic/service-life/retention scope and matching physical evidence |

This document changes only the hardware acceptance plan. No host software,
simulator, tests, RTL, bitstream or physical hardware was modified or created.
