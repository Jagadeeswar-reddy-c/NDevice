# ADR 0014: NCARD v1 is a single device

Status: user decision, 2026-10-29. **Direction chosen: option 1, a low-price device
with flash expert offload** (see the end of this record). The exact configuration is
not yet chosen and nothing is built or measured.

## Decision

The user decided: "first we will check with one device; this plan is for
later. We will release a device like that with low price with higher options."

- **NCARD v1 is one standalone device.** It connects to a laptop or PC over
  USB-C and has its own USB-C power input.
- **Multi-card work is deferred, not dropped.** The daisy chain
  ([ADR 0012](0012-usb-c-port-architecture.md)) and the NCARD Link rigid
  bridges ([ADR 0013](0013-ncard-link-pcie-peer-connector.md)) remain the
  plan for later versions. Whether v1 reserves board space or PCIe lanes for
  a future bridge is an open question.
- **Product goal:** cost less than the Tiiny AI Pocket Lab while offering
  more. Its reported price is $1,299–1,499 for "80 GB LPDDR5X" split into two
  pools joined by a ~6–8 GB/s link (secondary sources, ADR 0011).

## v1 targets (targets, not achieved results)

| Area | Tiiny AI Pocket Lab (reported, 2P) | NCARD v1 target |
|---|---|---|
| Price | $1,299–1,499 | below $1,299 |
| Memory | 80 GB as two pools (32 + 48) | one unified pool, so a large model is not split across a slow link |
| Model class | GPT-OSS-120B-class MoE | the same class on one device |
| Decode speed, 120B MoE | 16.85 tok/s at 256 tokens of context; 4.47 at 64K (bay41 analysis) | higher at both short and long context; the 64K number matters most |
| Laptop link | USB-C | USB-C, works with any laptop (USB device mode) |
| Power | ~65 W | USB-C PD; a common 100 W charger if possible |
| "Higher options" | — | to be chosen; candidates below |

Candidate "higher options," to be weighed against cost:

- a larger unified memory, so bigger models or longer context fit;
- a USB4 fast path when the laptop supports it;
- an open software stack (OpenAI-compatible API, standard model formats);
- later expansion through NCARD Link (ADR 0013);
- the long-term nonvolatile weight tier for instant-on (ADR 0011).

## Gating questions (research in progress)

1. **Cost:** what does a complete single-device build cost on each candidate
   platform at current memory prices?
2. **Laptop link:** which candidate chips support USB device mode, and if
   none do, which bridge part adds it?
3. **Speed:** what does the estimator give for each affordable configuration
   at 256 tokens and at 64K tokens of context?

## Research results (2026-10-29)

**Prices.** These are retail and press prices seen 2026-10-22 to 10-29 (2P
unless noted). Memory contract prices rose sharply in 2026: LPDDR5X went from
about $10/GB toward about $20/GB per TrendForce data relayed by the press.

- The cheapest 256 GB/s board is the Framework Desktop mainboard (1P):
  - Ryzen AI Max 385 / 32 GB: $969, in stock;
  - Max+ 395 / 64 GB: $1,659;
  - Max+ 395 / 128 GB: $3,149.
- Complete 128 GB Strix Halo systems cost $3,449–4,349.
- GB10 boxes cost $4,999–6,950. Jetson Thor and Orin cost $2,999–5,499
  after the July 2026 price increase.
- CIX P1 64 GB boxes listed at $572–644 are out of stock, and run at about
  88–100 GB/s (computed).
- Tiiny is $1,299–1,399. It raised about $3.07M on Kickstarter; shipping is
  not confirmed.
- Computed, not reported: 80 GB at about $20/GB is about $1,600 of memory, so
  Tiiny's price may not hold at current memory prices.

**Conclusion:** no off-the-shelf 96–128 GB unified-memory platform reaches
v1's price target in 2026. Memory dominates cost.

**USB device mode** (survey; sources in session notes):

| Platform | Device mode |
|---|---|
| Jetson AGX Orin | Documented, about 1–2.5 Gbit/s reported |
| Jetson Thor | Documented, but a SuperSpeed issue is reported (falls back to USB 2.0) |
| CIX P1 | Controller is capable; Linux patches were posted Sept 2026 |
| Strix Halo | Undocumented. USB4 host-to-host works, but only with USB4/Thunderbolt laptops |
| GB10 | Unknown |

The only current bridge found that needs no PCIe device controller is the
Prolific PL27A1 USB host-to-host chip (Linux `plusb` driver). Its laptop-side
driver support on Windows and macOS is unverified.

**Lower-cost idea: flash expert offload (illustrative).** A cheaper device
keeps the most-used MoE experts in DRAM and reads the rest from NVMe flash,
in the spirit of PowerInfer's hot/cold neuron split. For the 120B MoE shape,
assuming a 256 GB/s pool at 60% efficiency and 6 GB/s of SSD reads:

| DRAM hit rate | Decode speed |
|---:|---:|
| 0.80 | 10.2 tok/s |
| 0.90 | 17.4 tok/s |
| 0.95 | 27.0 tok/s |
| 0.99 | 48.3 tok/s |
| 1.00 | 60.2 tok/s |

Real expert hit rates for GPT-OSS-class models are unknown and must be
measured.

## Decision: option 1 (user, 2026-10-29)

The user chose the low-price route over a 128 GB device (about $3,500+ retail)
and over waiting for memory prices to fall.

v1 uses a 32–64 GB unified-memory platform. Frequently used MoE experts stay
in DRAM; the rest are streamed from NVMe flash. The working hardware candidate
is AMD Strix Halo, from the Framework mainboard at $969 (32 GB) or $1,659
(64 GB), retail. This is not final. The laptop link needs a bridge or the
USB4-only path, as noted above.

The gating measurement is the **real expert DRAM hit rate**. Below about 90%,
decode falls under Tiiny's reported speed in the estimate above. Next steps:

1. Log expert routing from a real open MoE model on an existing PC (no
   purchase), and replay the logs through a cache model to get hit rates for
   32 GB and 64 GB budgets.
2. Add flash offload (DRAM budget, SSD bandwidth, hit rate) to
   `simulator.ncard`, with tests.
3. Re-estimate v1 speed and memory cost, then choose the configuration.
