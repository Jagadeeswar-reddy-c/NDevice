# P8S NVM-1 PC module: hardware feasibility decision

Date: 2026-10-14. **Source-based hardware review and first-principles
calculations. Physical P8S measurements: none.**

The reviewed parts do not form a qualified hardware-only RAM replacement for
the selected H81M-K/i3-4130. Keep that PC as a proposed compatibility fixture;
do not treat its purchase or a DIMM-shaped PCB as progress through the interface
gate. The next engineering requirement is an identified NVM array plus a
memory-side controller/PHY that can meet the stock host's deadlines.

The [module contract](module-contract.md) now targets 1 GiB usable capacity,
one rank and one 64-bit channel. This is a target, not a fabricated product.
DDR3-1600 performance remains the initial performance objective and DDR5-class
behavior the longer-term objective. Existing host software stays unchanged.

## Guaranteed timing versus theoretical rate

[Intel 328897-010](../sources/intel-328897-010.pdf), Tables 4/6, gives the
supported organization and timing bins. The following calculations assume
nominal clocks and additive latency disabled; actual stock-host settings have
not been measured.

| Derived interface boundary | DDR3-1333 | DDR3-1600 |
|---|---:|---:|
| Nominal clock period | 1.5 ns | 1.25 ns |
| READ command to first data | 12-13.5 ns | 12.5-13.75 ns |
| Earliest ACT command to first data | 24-27 ns | 25-27.5 ns |
| BL8 payload on a 64-bit channel | 64 B in 6 ns | 64 B in 5 ns |

These are pin-interface boundaries, not full CPU latency or measured bandwidth.
The [MR5 specification](../sources/mr5a16a-v1.1.pdf) gives 35 ns maximum address
access and 35 ns minimum word cycles. The maximum access time is a guarantee
to budget against, not proof that every physical read takes at least 35 ns.

**Inference:** starting an uncached MR5 lookup at READ cannot guarantee the
above first-data deadline. Even speculative lookup starting at ACT lacks enough
time under the listed conventional bins. PRE identifies a bank; it does not
reveal the next row address, so precharge time cannot simply be donated to the
new-row fetch. Decode, routing and launch margins only consume more budget.
No different host mode or BIOS setting is assumed to solve this gap.

## Capacity and bank parallelism

Using the reviewed 4 MiB x16 MR5 component:

```text
1 GiB / 4 MiB = 256 chips, before ECC, spares or metadata
4 chips in lockstep = one 16 MiB x64 bank
raw bank rate = 8 bytes / 35 ns = 0.228571 GB/s
64-byte request through that bank = 8 cycles × 35 ns = 280 ns
64 independent banks = 1 GiB and 14.628571 GB/s ideal aggregate rate
```

The exact ideal minimum x64 bank counts are 47 for 1333-class traffic and 56
for 1600-class traffic: `ceil(transfer_MT_s × 35 / 1000)`. These assume separate
usable interfaces and useful concurrency, without controller or thermal costs.
Adding chip selects on one shared bus does not provide that independence.
Even gathering a burst across many banks cannot shorten the guaranteed cold
address-access budget. Aggregate-rate arithmetic therefore cannot qualify
fixed-latency reads on this host.

These are capacity/rate calculations, not a 256-chip BOM or an approved board.
Part costs, density/yield, routing, total power and safe operating conditions
would require a separate realizable design. The existing two-part FPGA/MRAM
price subtotal is not the cost of a PC NVM module.

## SRAM buffering is bounded

A buffer or prefetch scheme must disclose its storage and worst-case behavior.
Eight host-visible 8 KiB row buffers would need 64 KiB of SRAM plus tags/control;
an arbitrary new row still misses. Reading 8 KiB through one x64 MR5 path takes
`8192 / 8 × 35 ns = 35.84 us` at the ideal word-cycle rate. Unpredictable columns,
alternating rows, masked writes, dirty eviction and DMA cannot be assumed to
hit prefetched data.

For a hypothetical write stream that remains assigned to one constrained x64
backend, assume offered rate 12.8 GB/s and service (8 / 35) GB/s with no coalescing:

```text
T_fill = buffer_bytes /(offered_rate - service_rate)
64 KiB fills in 5.213 us; 1 MiB fills in 83.409 us
```

This conditional example is a queue calculation, not a physical measurement
or a claim that every bank mapping has that stream. It demonstrates why a
finite SRAM queue is insufficient without a sustainable service bound.
The DDR3 device cannot introduce the Python controller's ready/valid handshake;
CKE is a host-driven device input, not a queue-full output. See
[ISSI DDR3 reference](https://www.issi.com/WW/pdf/43-46TR16640ED-81280ED.pdf),
section 1.3, for the signal role. The full working set must not become a hidden
volatile SRAM replacement.

Forwarding a pending write may preserve ordinary read-after-write behavior,
but temporarily leaves the newest bytes in volatile storage. At the ideal
backend rate, 64 KiB alone takes 286.72 us to drain; in-flight work and protection
margins add to this. Hold-up must cover payload and ordering metadata while
rails remain valid. No capacitor value, drain guarantee or interrupted-write
atomicity has been physically established.

## Design decision and next deliverable

[The ST-DDR3 review](ddr3-nvm-candidates.md) found incompatible published row
timing/organization and explicit close-bank persistence requirements. The
[controller review](controller-options.md) found that standard MIG is the
wrong interface role for the PC-facing endpoint. Higher-density part titles
and historical MRAM DIMMs do not fill those evidence gaps.

Proceed with the target contract and [vendor evidence questions](vendor-evidence-questions.md).
The next concrete design gate is an exact bank/endpoint proposal with guaranteed
cold read/write service, real capacity, disclosed buffers and power-loss behavior.
Only then select the controller package, create the electrical schematic,
derive supervision/hold-up/thermal budgets, constrain/route the PCB and obtain
a complete BOM. No software change, supplier contact, purchase, fabrication
or hardware benchmark occurred during this review.
