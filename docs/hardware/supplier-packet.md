# P8S NVM-1 supplier qualification packet

The active [DDR4 shared-array drafts](supplier-packet-ddr4.md) now replace
these older DDR3 inquiries for any later authorized communication.

**Historical DDR3 drafts, not ready to send:** the user's
[DDR4-first update](../decisions/0008-ddr4-first-host.md) supersedes the DDR3
voltage, fixture, organization and mode questions below. Revise them against
[the active DDR4 review](ddr4-transition.md) before any authorized contact.

Prepared 2026-10-15. **Local drafts only; nothing sent.** No sender identity,
purchase, NDA, paid access or fabrication agreement is supplied or authorized
by this packet. Supplier replies would be vendor evidence, not P8S verification.

## Avalanche technical inquiry draft

Proposed destination: `info@avalanche-technology.com`, as published in the
manufacturer's [support-page footer](https://www.avalanche-technology.com/support/ava-mram-datasheets/)
and [contact page](https://www.avalanche-technology.com/contact/).

Subject: Technical qualification request: parallel / synchronous MRAM for DRAM-free main memory

Hello Avalanche technical team,

We are evaluating an exploratory DRAM-free nonvolatile main-memory module,
P8S NVM-1. No compatible module or prototype performance has been demonstrated.
The initial investigation targets 1 GiB usable capacity on a 1.5 V DDR3 desktop
memory interface, used by unchanged host firmware, OS, drivers and applications.
An independent memory-side controller/PHY would be required; we do not assume
your parallel or synchronous MRAM parts are DDR3 DIMM compatible.

Your current product listing includes 1-8 Gbit parallel x32 and 1 Gbit
synchronous parallel x32 families. Could you provide or identify:

1. Current full datasheets and errata, exact orderable codes/speed grades,
   package drawings, IBIS models and initialization/power sequencing rules?
   Please state production/sample status, authorized availability and indicative
   quantity-one/10/100 pricing, separately from any firm quote.
2. Worst-case cold address/CE access, read cycle, synchronous pipeline latency,
   page-miss/row-conflict timing, burst bandwidth and read/write turnarounds
   over the full rated voltage, temperature and output loading?
3. Write acceptance and actual array-commit timing separately, write recovery,
   masked-write/RMW behavior, simultaneous-bank limits and sustainable worst-case
   random/mixed service? What happens when a write buffer is full?
4. A storage-technology disclosure for all internal caches, page buffers and
   controller memories, including any stacked die? The module cannot contain
   DRAM cells or a DRAM cache; bounded disclosed SRAM can be evaluated.
5. Physical endurance units and failure criteria, read disturbance, retention
   after cycling, maximum mode-specific currents and thermal constraints?
6. Interrupted-write/atomicity guarantees, power-down completion requirements,
   maximum pending work and whether hardware hold-up is needed for accepted
   writes to remain durable? Please distinguish device pins from array commit.
7. Any available memory-side DDR3 endpoint/reference design or partner IP,
   including exact physically tested host/firmware configurations? A standard
   FPGA DDR controller that drives memory is a different interface role.

For context, the reviewed DDR3-1600 host bins require first data 12.5-13.75 ns
after READ at nominal clock with additive latency disabled; controller and
electrical delays must fit that budget. The channel's 12.8 GB/s is a theoretical
ceiling. Please identify any requirements your devices cannot satisfy directly;
fast page-hit timing alone would not establish arbitrary cold-access behavior.

Publicly shareable documents are preferred. Please describe any access or
licensing conditions before asking us to accept them. This is an evidence
request, not an order or a claim of compatibility.

## Green Mountain Semiconductor custom-endpoint inquiry draft

Proposed recipient: Green Mountain Semiconductor's memory-interface engineering
team, identified through its [official interface page](https://www.greenmountainsemi.com/interface-solutions).
Delivery address/channel and sender are not selected; no request or access form
has been submitted. This draft asks about custom development, not purchase of
an advertised compatible DDR3 part.

Subject: Feasibility inquiry: DDR3 memory-side endpoint for a DRAM-free NVM module

Hello Green Mountain Semiconductor engineering team,

We are evaluating P8S NVM-1, an exploratory DRAM-free main-memory module. Your
public interface page identifies memory-side LPDDR PHY work and custom design
services. Our current target is a different interface: one-rank, x64, 1 GiB
usable **1.5 V DDR3 UDIMM**, initially on an ASUS H81M-K / Core i3-4130 fixture
with unchanged stock firmware, OS, drivers and applications. No compatible P8S
module has been built, and no suitable NVM array has been qualified.

Could you confirm whether a DDR3 memory-device-side implementation exists or
whether you can assess a custom one? We do not assume that porting an LPDDR
PHY to another process provides DDR3 protocol or electrical compatibility.
Please identify:

1. Actual DDR3 endpoint role and protocol coverage, with host clock/command
   inputs and memory-side read/write DQ/DQS; scope differences from your public
   LPDDR offering, plus any exact physically tested host/IP revisions.
2. Process and 1.5 V I/O availability, pin/bank/termination/reference requirements,
   PVT timing models, package assumptions and fabrication/access prerequisites.
3. Write-leveling feedback, MPR reads, mode registers, ZQ/ODT, reset/startup,
   refresh-command and power-state handling; configuration and recovery readiness
   before stock memory initialization.
4. Per-mode timing closure at DDR3-1333/1600, including read launch, write capture,
   full burst cadence, clock/strobe skew and required backend data/commit deadlines.
   What backend bounds must an NVM array meet for each legal host command stream?
5. Internal storage types and bounded buffers; no DRAM cells/cache in the module.
   Please distinguish write acceptance/forwarding from durable array completion,
   and identify protected power-loss metadata/state.
6. Deliverables, integration and verification responsibilities, simulation versus
   physical PHY scope, production-use/license rights, NRE/minimum commitments,
   indicative cost and schedule. Unknown feasibility should remain explicit.

We have a preliminary endpoint decomposition and staged physical acceptance
plan available for a later authorized technical exchange. Public information
is preferred; please identify any access/agreement conditions first. This is
an exploratory qualification request, not an order or compatibility claim.

## Embedded MRAM / memory-side IP screening matrix

No foundry or IP implementation has been selected. Use this matrix to assess an
actual offered macro and endpoint together; do not infer a commercial offering
from the research abstract. Attach [the module contract](module-contract.md)
and [route decision](route-selection.md) only if a later communication is authorized.

| Requested evidence | Response must identify | Failure / unresolved disposition |
|---|---|---|
| Accessible process/macro | Legal project access, compiler/version, die/port dimensions, speed/temperature grade, qualification/errata | No selected custom-silicon route without access |
| Guaranteed reads | Array timing boundaries, max over process/voltage/temperature, ECC/retry/mapping costs, read cycle and burst width | A typical 6 ns demo or page hit is insufficient |
| Guaranteed writes | Max durable commit, min cycle, bank concurrency, byte masks, RMW and bounded maintenance | No unbounded FIFO or host queue-full mechanism |
| Lifetime | Endurance unit and distribution, read wear, temperature/retention interaction, ECC/spares and wear policy | Compare against an explicitly agreed traffic/service-life envelope |
| 1 GiB usable | Full physical capacity and area, remap tables, ECC/spares, yield, package/IO and thermal plan | A small test macro is not capacity qualification |
| Memory-side DDR3 IP | Correct endpoint role, 1.5 V IO/PVT timing, DQS training, reset/startup readiness, supported commands/power states, SPD integration | Controller-master MIG/AXI is not evidence |
| Each advertised SPD mode | Separate timing closure at the exact selected clock/CL with tolerance, skew and PHY uncertainty | Do not use a slower mode's deadline as margin for a faster mode |
| Persistence | Payload and metadata boundary, interrupted operations, recovery/startup bounds, hold-up and isolation needs | No application/driver/BIOS recovery change allowed |
| DRAM-free | Every memory/storage structure and stacked die identified | Unknown buffer technology remains open |
| Economics | IP/PDK/NRE/wafer/package/test/board costs, minimum lots and accessible schedule | Do not invent a budget or place an order |
| Host verification | Exact motherboard/CPU/firmware, no DDR DIMMs, unchanged OS/drivers, raw physical traces and failures | Research or simulation alone cannot pass |

Record supplied answers as dated vendor statements with document revision,
conditions and permission/access status. Leave missing fields unknown. A
complete vendor reply permits a design review; physical compatibility and
performance still require fabrication and independent measurement.
