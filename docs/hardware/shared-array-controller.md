# Shared-array DDR4 controller: preliminary design

Date: 2026-10-15. **Hardware design and calculations; no P8S physical
measurements.** [ADR 0009](../decisions/0009-shared-array-controller.md) develops
the [four-socket proposal](shared-array-four-slots.md). Address wiring and a
normalized row-state subset have RTL; neither establishes a working DDR4 module.

## Logical organization

Use four logical 32 GiB, dual-rank x8 module personalities as the working
organization. Intel's [615211-008 datasheet](https://cdrdv2-public.intel.com/615211/615211-008.pdf),
February 2022, printed p18 Table 2-4, supplies the matching non-ECC desktop
UDIMM reference geometry. This is evidence of a supported DRAM organization,
not a claim that P8S includes DRAM or already works with the host.

```text
Per logical rank = 4 bank groups × 4 banks × 2^17 rows × 2^10 words × 8 B
                 = 16 GiB
Per logical DIMM = 2 ranks × 16 GiB = 32 GiB
Whole assembly   = 4 DIMMs × 32 GiB = 128 GiB usable payload
```

There are eight logical ranks and 128 logical banks across the assembly.
Those logical banks do not establish 128 independent physical NVM ports.
The working capacity is 137,438,953,472 bytes before host reservations, with
internal ECC/spares/metadata additional. A decimal 128 GB storage payload is
smaller. This capacity choice is explicit rather than silently mixing units.

## Architecture and implemented boundary

```mermaid
flowchart LR
    A[Channel A: sockets A1 and A2] <--> FA[DDR4 memory-side frontend A: unqualified]
    B[Channel B: sockets B1 and B2] <--> FB[DDR4 memory-side frontend B: unqualified]
    SPD[Four truthful SPD personalities: not programmed] --> A
    SPD --> B
    FA --> ROW[Per-channel row metadata: normalized HDL subset]
    FB --> ROW
    ROW --> MAP[Normalized address mapper: RTL formally checked]
    MAP --> S[Bank and deadline scheduler: service bounds OPEN]
    S <--> N[Shared 128 GiB usable NVM array: not selected]
    S <--> Q[Disclosed bounded SRAM, forwarding and protected metadata: not sized]
    N --> FA
    N --> FB
    P[Power supervision, isolation and persistence protection: not selected] --> N
    P --> Q
```

These are logical blocks, not a routed circuit. The two frontends may use
multiple physical PHY slices; no package or clock/connector wiring is selected.
Four sockets do not require four independent controller chips. Connections
must preserve the motherboard's two-channel routing and avoid cross-channel
ties or added parallel copper paths that invalidate signal integrity.

Each frontend must normalize rank mirroring and burst ordering and recover
the open row from the addressed bank's prior ACT. A10/AP and A12/BC are command
controls rather than extra payload-column capacity. Mode, training and strobe
logic remain unimplemented. [ADR 0010](../decisions/0010-normalized-row-tracking.md)
adds row metadata as a separate block; a complete frontend-to-mapper path is
not integrated by this diagram.

The [row-state HDL](../../hardware/rtl/p8s_open_rows.sv) holds a 17-bit row and
one open bit for each of 64 logical banks per channel. Four normalized command
positions preserve logical order; PREA affects the selected socket/rank's
sixteen banks. The two-channel logical accounting is 288 bytes of control
metadata, with no row payload or hidden memory cache. [Its verification record](../reports/open-rows-proof.md)
separates bank transition, isolation and routing checks from physical timing.
Auto-precharge and other missing legal operations produce diagnostic faults
in this subset; production hardware must actually service them. These faults
cannot become host-visible backpressure.

## Backing-byte address map

The implemented RTL uses the following proposed internal map:

| Field | Bits |
|---|---|
| Channel A/B | 36 |
| First/second socket within channel | 35 |
| Logical rank | 34 |
| Bank group | 33:32 |
| Bank within group | 31:30 |
| Normalized open row | 29:13 |
| Normalized data column | 12:3 |
| Byte lane | 2:0 |

| Logical module | Inclusive internal payload range |
|---|---|
| A1 | `0x0000000000`–`0x07FFFFFFFF` |
| A2 | `0x0800000000`–`0x0FFFFFFFFF` |
| B1 | `0x1000000000`–`0x17FFFFFFFF` |
| B2 | `0x1800000000`–`0x1FFFFFFFFF` |

These are controller backing ranges, **not necessarily contiguous CPU
physical-address ranges**. Host interleaving/remapping is separate. A physical
NVM remapper may translate these addresses, but must preserve independently
backed payload and meet timing/persistence bounds.

The combinational [RTL mapper](../../hardware/rtl/p8s_backing_address.sv)
contains no clock, storage, PHY or handshake. [Formal checks](../reports/shared-address-proof.md)
cover defined input tuples, not raw DDR pins. Zero RTL pipeline stages does
not mean zero physical delay. A logic proof does not fabricate the addressed
cells or qualify DDR4 service.

## SPD, scheduling and physical implementation

Expose independent, truthful per-socket SPD personalities with the correct
board-selected SMBus addresses. Do not tie socket address straps together or
invent a final image/identity/CRC before geometry, timing and implementation
are qualified. ST's [M34E04](https://www.st.com/en/memories/m34e04.html) is an
EE1004 configuration-EEPROM reference, not selected payload memory or a final
BOM choice. SPD discovery does not perform data-path training.

Both channels may request cold data concurrently, including from one physical
backing bank or while an internal write is nonpreemptible. Implement only a
scheduler for which each legal request has a guaranteed service bound. Average
bandwidth and read priority alone cannot prevent deadline misses or write-queue
overflow. The [service budget](shared-array-service.md) quantifies combined
traffic and illustrative ECC/RMW/queue costs, leaving actual vendor bounds OPEN.

Intel printed p20 Table 2-10 lists DDR4-2133 CL15/16 host bins. All advertised
modes need their own pin-timing budgets. ACT prefetch, first-data timing, every
burst beat and both channel phases must be qualified separately. No final SPD
mode or physical read/write budget is selected from the generic bit-rate math.

Next obtain a specific memory-side DDR4 endpoint and a backing-array proposal
that meet those bounds, including energy, endurance, retention, density, cost
and power-loss recovery. Then complete clock/pin/routing, electrical and
thermal design. Generic controller-master IP, a storage adapter or the mapper
proof cannot replace those gates. No fabrication or acquisition is approved.

Reference revisions, scope and development-tool provenance are in
[the source ledger](shared-controller-sources.json).
