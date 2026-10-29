# NCARD compute chip survey (2026-10-29)

**Classification.** Specifications are vendor (1P) or secondary (2P) reports
with sources in [the catalog](candidates.json). All tok/s figures are
first-principles estimates from the
[candidate evaluation](../reports/ncard-candidates.md), not measurements.
Nothing has been bought or tested.

## Method

1. Three parallel source surveys covered unified-memory SoCs, Arm edge
   modules, and discrete accelerators plus RDMA links.
2. 28 candidates were recorded. Unknown values stay null. Conflicting sources
   are noted, and the conservative value is used where one must be picked.
3. `experiments.ncard_candidates` finds the fewest cards that hold each model
   (85% usable memory), then estimates single-stream tensor-parallel decode
   (60% bandwidth efficiency, 5 µs link latency, 8,192-token context).
   Eight candidates lack a sourced bandwidth or capacity and are skipped
   rather than guessed.

## Findings

- **Decode speed tracks memory bandwidth, not TOPS.** Buyable unified-memory
  parts cluster at 256–288 GB/s: Strix Halo, Gorgon Halo, GB10, Jetson Thor
  and RTX Spark. That gives about 50 tok/s on the 120B MoE shape on one
  128 GB device (estimate). Apple's M3 Ultra and M5 Ultra (819 and 1,200 GB/s)
  set the ceiling but cannot be bought as chips.
- **GDDR6 accelerators lead on bandwidth per dollar.** Tenstorrent cards
  reach 448–576 GB/s for $999–1,399, but at 160–300 W per card and only
  12–32 GB each. Three Blackhole p150a cards hold the 120B MoE shape: about
  205 tok/s estimated, $4,197 and 900 W.
- **Native card-to-card links are rare.** Only GB10 systems (ConnectX-7
  200 GbE, standard RoCE) and Tenstorrent Wormhole/Blackhole p150 (on-card
  QSFP-DD, Tenstorrent's own fabric, not RoCE verbs) have them. Jetson Thor
  has 25 GbE but no documented RoCE path. Everything else needs an add-in
  NIC such as ConnectX-6 Dx/7. Thunderbolt 5 RDMA is Apple-only.
- **The Tiiny AI Pocket Lab chip (CIX P1) is a cheap prototyping platform,
  not a decode engine.** The Radxa Orion O6 is $449 for 64 GB at about
  100 GB/s.
- **Prices are volatile.** Jetson prices rose 50–100% in July 2026, and DGX
  Spark went from $3,999 to $6,950 list.

## Shortlist by product class

| Class | Pick | Why | Main risk |
|---|---|---|---|
| Compact card (≤ ~70 W), design-in module | **Jetson AGX Thor T4000** (64 GB, 273 GB/s, 70 W, $2,999) | A module NCARD can put on its own carrier board; 25 GbE on the module; two cards hold the 120B MoE shape | No documented RoCE; reported ~10 Gb/s cap on 25 GbE; price increases |
| Single-box capacity | **AMD Ryzen AI Max+ PRO 495** (192 GB, 273 GB/s, 45–120 W) | Most memory per device; standard Framework mainboard with a slot for a NIC | x4 slot limits the NIC; price unknown; no native RDMA |
| Multi-card RDMA reference | **GB10 / ASUS Ascent GX10** (128 GB, 273 GB/s, ConnectX-7) | The only part with documented native RoCE; good for validating the multi-card model | A complete desktop box, not designable into a card; $3,999–6,950 |
| Bandwidth-first (not pocket class) | **Tenstorrent Blackhole p150a** (32 GB, 512 GB/s, 4×800G, $1,399) | Best bandwidth and links per dollar; open-source software stack | 300 W per card; proprietary fabric; no sourced LLM tok/s |
| Low-cost software prototype | **Radxa Orion O6 (CIX P1)** ($449, 64 GB) | Same SoC as Tiiny, so software can be compared directly | About 100 GB/s, too slow for the product |

> **Revised by [ADR 0012](../decisions/0012-usb-c-port-architecture.md):** the three-USB-C
> design (≤ 240 W, USB4 peer link, USB device-mode host link) favors AMD Ryzen AI Max+
> PRO 495 / 395 because of native USB4 and enough memory for the 120B shape on one card.
> Thor would need a discrete USB4 controller. The original recommendation follows.

**Original recommendation (for discussion, not a decision):** design NCARD v1 around
the Jetson Thor T4000 module class, and prototype the software stack on a
$449 Orion O6 first. Before committing, settle three open questions:
1. Is RoCE or GPUDirect RDMA achievable on Thor with a ConnectX NIC?
2. What decode tok/s does the real software actually reach? This needs a
   measurement.
3. Does the user's target power and form factor allow a 70 W card?

## Gaps

- No first-party bandwidth for RK3588, IQ-9075, Hailo-10H, Axelera Metis or
  Intel Crescent Island; no capacity for DEEPX DX-M2.
- No sourced RDMA latency for any NIC except PCIe NTB (<500 ns).
- The model ignores prefill, batching, compute limits, MoE routing imbalance
  and software overhead.
- No candidate offers a nonvolatile weight tier. That remains NCARD's
  research objective.
