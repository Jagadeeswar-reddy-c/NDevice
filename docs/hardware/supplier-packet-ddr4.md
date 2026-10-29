# Shared-array DDR4 qualification inquiries

Prepared 2026-10-15. **Unsent local drafts.** No sender, reply, license, NDA,
expenditure or fabrication agreement is supplied by this packet. The user
authorized hardware development; no external message is sent here.

The [working design](shared-array-controller.md) exposes four logical 32 GiB
modules across two channels, backed by 128 GiB usable NVM. It is unbuilt.
The address-map proof establishes no physical endpoint or array performance.

## Controller inquiry: Green Mountain Semiconductor

Proposed recipient: GMS memory-interface engineering via its
[official interface page](https://www.greenmountainsemi.com/interface-solutions).
Delivery channel and sender are unset. Its public LPDDR memory-side offering
is a different protocol from the requested DDR4 implementation.

Subject: Custom DDR4 memory-device endpoint for shared DRAM-free 128 GiB array

Hello Green Mountain Semiconductor engineering team,

We are investigating P8S NVM-1, a DRAM-free nonvolatile main-memory replacement
for unchanged stock firmware, OS, drivers and applications. The proposed
fixture is an original ASUS PRIME B460M-A with non-F Core i3-10100. No P8S
module has been fabricated, and no backing array or physical interface is selected.

The working architecture exposes four 32 GiB non-ECC UDIMM personalities,
two per channel, with two logical ranks per module and a shared 128 GiB usable
array. DDR4-2133 is the initial rate under investigation, subject to stock-host
SPD/training behavior. No DRAM cells/cache or full volatile payload copy is
permitted; bounded disclosed SRAM can be evaluated.

Does an accessible DDR4 **memory-device-side** implementation exist, or could
you assess a custom one? We do not assume your LPDDR PHY can become DDR4 by
porting its process. Please identify:

1. Electrical/process/package conditions, exact interface role, feature/training
   matrix, tested silicon/hosts and available production-use deliverables.
2. Two-channel/two-DIMM-per-channel and rank limits, connector clock/pin routing,
   SPD identities and termination/isolation requirements.
3. Per-mode PVT/load timing, capture/launch and complete burst budgets, including
   arbitrary channel phase and configuration/recovery readiness before stock boot.
4. Backend bounds for simultaneous cold reads, writes, masked RMW, physical-bank
   collisions, ECC/retry/remap/maintenance and finite queue occupancy. No arbitrary
   host wait handshake or guaranteed cache hit is available.
5. All internal storage technologies and protected payload/metadata state, durable
   write boundary, hold-up needs and maximum startup/recovery time.
6. Access/license prerequisites and indicative NRE, integration, package, test cost
   and schedule. Distinguish protocol models from physical production PHYs.

We have a preliminary map and service-budget sheet for a later authorized
exchange. Please identify public data and agreement conditions first. This is
an exploratory evidence inquiry, not an order or compatibility claim.

## Array inquiry: Avalanche Technology

Proposed recipient: `info@avalanche-technology.com`, published on the
[official support page](https://www.avalanche-technology.com/support/ava-mram-datasheets/).

Subject: Guaranteed array service and capacity for shared DDR4 main memory

Hello Avalanche technical team,

We are investigating P8S NVM-1 under the same DRAM-free, unchanged-host target.
The proposed array must back four distinct 32 GiB module personalities,
128 GiB usable payload plus actual ECC/spare/metadata overhead. This is an
architecture target, not an identified part or assumption of DIMM compatibility.

Please identify applicable exact parts or a custom-array route, current full
datasheets/errata, package/IBIS data, production/sample status, availability
and indicative quantity pricing. We need guaranteed cold read, read-cycle,
write acceptance and durable commit separately, including masks/RMW, physical
ports/banks, ECC/retry and maintenance over full PVT/load.

Please disclose all internal buffer/die technologies, physical/usable capacity,
endurance units and failure conditions, retention after cycling, maximum currents,
thermal limits, startup and interrupted-write/power-down guarantees. What
hardware protection is required for accepted writes and addressing/ECC/wear
metadata? No DRAM cache or full volatile payload copy is permitted.

Two DDR4-2133 x64 channels have a calculated 34.128 GB/s combined read/write
wire ceiling. This is neither a measurement nor a claim that every random
pattern reaches it. We need worst-case array service compatible with a real
memory-side endpoint, including simultaneous requests. Please state failing
constraints plainly rather than substituting page-hit or streaming rates.

Please identify public information and access conditions before any agreement.
This request does not authorize an order, evaluation license or fabrication.

## Review boundary

Do not send either draft or attach project files without later explicit human
authorization. Replies remain vendor evidence and need review against
[the service requirements](shared-array-service.md). Physical qualification
still follows a specific passing array/endpoint proposal.
