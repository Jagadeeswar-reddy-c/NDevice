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

## Decision: low-cost Arm chip instead of AMD/NVIDIA (user, 2026-10-29)

The user decided that v1 should follow Tiiny's approach and use a low-cost
Arm SoC (CIX P1 class), because AMD and NVIDIA platforms cost far more. This
replaces the Strix Halo working candidate above.

Estimates from `simulator.ncard` with flash offload: a CIX P1-class pool at
100 GB/s and 60% efficiency (1P "over 100 GB/s"), 32 GB DRAM, the 120B MoE
shape, and 1, 2 or 4 NVMe SSDs striped at 6, 12 and 24 GB/s effective
(assumed).

Decode speed at **256 tokens** of context (tok/s):

| DRAM hit rate | 6 GB/s | 12 GB/s | 24 GB/s |
|---:|---:|---:|---:|
| 0.80 | 8.4 | 13.0 | 18.0 |
| 0.90 | 12.3 | 16.7 | 20.3 |
| 0.95 | 16.1 | 19.5 | 21.7 |
| 0.99 | 21.4 | 22.5 | 23.0 |
| 1.00 | 23.4 | 23.4 | 23.4 |

Decode speed at **64K tokens** of context (tok/s):

| DRAM hit rate | 6 GB/s | 12 GB/s | 24 GB/s |
|---:|---:|---:|---:|
| 0.80 | 5.0 | 6.4 | 7.4 |
| 0.90 | 6.2 | 7.1 | 7.7 |
| 0.95 | 7.0 | 7.6 | 7.9 |
| 0.99 | 7.9 | 8.0 | 8.1 |
| 1.00 | 8.1 | 8.1 | 8.1 |

Reported Tiiny figures (bay41, 2P): 16.85 tok/s at 256 tokens and 4.47 tok/s
at 64K.

Readings:

- **Ceiling:** about 23 tok/s (short context) on a ~100 GB/s chip, so the
  margin over Tiiny is modest.
- **Short context:** beating 16.85 tok/s needs a hit rate of at least about
  0.9 with two SSDs, or about 0.95 with one.
- **Long context:** speed is limited by reading the KV cache from DRAM, not by
  offload. The estimate beats Tiiny's 4.47 at every point. The KV size
  assumed here ignores GPT-OSS sliding-window layers and is conservative.
- **Striping several SSDs** across the SoC's PCIe lanes is the main cheap
  lever when hit rates are low. CIX P1 has 16 PCIe Gen4 lanes (2P). SSD
  random-read rates for expert-sized chunks are assumptions to measure.

Still open for the CIX P1 route:

1. Laptop link: the controller is device-capable, but Linux support was only
   posted in Sept 2026.
2. 64 GB boards are out of stock.
3. Prefill compute: the NPU is 30 TOPS, versus about 160 for Tiiny's extra
   NPU.

## Reality check (2026-10-29): we are not yet beating Tiiny

The CIX P1 table above compares our *estimates* with Tiiny's *reported
results*. Those are not comparable, and the estimates are optimistic.

**Efficiency assumption.** The table assumes 60% memory efficiency. The bay41
analysis computes that Tiiny reaches only about 28% of its bandwidth ceiling.
Applying the same 28% to the CIX P1 design (32 GB, two SSDs at 12 GB/s):

| Hit rate | 256 tokens | 64K tokens |
|---:|---:|---:|
| 0.90 | 9.6 tok/s | 3.6 tok/s |
| 0.95 | 10.2 tok/s | 3.7 tok/s |
| 1.00 | 10.9 tok/s | 3.8 tok/s |

That is **slower than Tiiny** (16.85 and 4.47) at both context lengths.

**Where Tiiny's speed comes from.** Tiiny's speed reportedly comes mostly from
its separate NPU with 48 GB at about 154 GB/s (2P). A CIX P1-only design
drops that part. One community measurement of a CIX P1 board reports only
16.2 GB/s memcpy (sbc.compare, 2P). That is single-stream copy, not peak,
but it is a red flag.

**A cheap AMD board changes the comparison.** The cheapest AMD board is not
expensive: the Framework Ryzen AI Max 385 / 32 GB mainboard is $969 retail,
in stock, at 256 GB/s computed (1P price). With two SSDs (12 GB/s):

| Hit rate | 60% eff., 256 tok | 60% eff., 64K | 28% eff., 256 tok | 28% eff., 64K |
|---:|---:|---:|---:|---:|
| 0.90 | 27.5 | 14.8 | 18.7 | 8.3 |
| 0.95 | 37.7 | 17.3 | 22.4 | 8.9 |
| 0.99 | 53.5 | 20.0 | 26.6 | 9.6 |

(tok/s.) Even at Tiiny's poor 28% efficiency, this beats both reported Tiiny
figures when the hit rate is at least about 0.9. Its cost is a laptop link
that needs a bridge chip or a USB4 laptop.

None of this is measured. Any claim to beat Tiiny needs a prototype measured
against the same model, context lengths and prompts.

## Speed-up levers (estimates, 2026-10-29)

**Literature correction.** Published MoE offload systems report expert-cache
hit rates of only 33–44% when caching 20 of 60 experts per layer. FlashMoE
reports up to 51% relative improvement over LRU/LFU (arXiv 2601.17063, 2P).
Hit rates near 0.8–0.99 with a 32 GB device are therefore unlikely. This
section assumes hit rate ≈ the share of weights cached:

- 32 GB: about 45% of the 120B weights cached, so 0.5;
- 64 GB: about 88% cached, so 0.9.

**Speculative decoding** gives 2–3× on dense models (EAGLE/Medusa, 2P), but
MoE-aware methods report up to about 1.62× (EcoSpec, arXiv 2607.12696, 2P),
because verifying several tokens loads more experts. The estimator models
this as 2.5 tokens per pass with a 1.55× weight-read factor. The KV cache is
read once per pass, which increases the long-context gain (an assumption).

Cumulative levers, two SSDs (12 GB/s effective), decode tok/s at 256 / 64K
tokens of context:

| Lever (cumulative) | AMD 385, 32 GB, hit 0.5 | AMD 395, 64 GB, hit 0.9 | CIX P1, 64 GB, hit 0.9 |
|---|---|---|---|
| 0. Tiiny-level software (28% efficiency) | 8.1 / 5.2 | 18.7 / 8.3 | 9.6 / 3.6 |
| 1. Tuned kernels (60%) | 8.7 / 6.9 | 27.5 / 14.8 | 16.7 / 7.1 |
| 2. SSD prefetch overlapped with DRAM reads | 9.4 / 7.3 | 46.8 / 19.0 | 25.9 / 8.4 |
| 3. 8-bit KV cache | 9.4 / 8.2 | 46.9 / 27.0 | 26.0 / 12.7 |
| 4. MoE speculative decoding (~1.6×) | 15.2 / 13.9 | 75.8 / 51.4 | 42.1 / 25.1 |
| 5. 3-bit experts (quality risk) | 20.2 / 18.0 | 101.0 / 61.8 | 56.0 / 29.5 |

Reported Tiiny figures (2P): 16.85 / 4.47.

Readings:

- **64 GB is the real threshold for the 120B class.** With 32 GB, about half
  the experts miss, and even every software lever except 3-bit leaves it
  below Tiiny at short context.
- **With 64 GB, software matters more than the chip.** CIX P1 goes from 9.6 to
  42 tok/s through levers 1–4 and beats Tiiny's reported figures from lever 1
  (short context) or lever 2 (long context) onward. All of these are
  estimates.
- **Cost:** 64 GB at about $20/GB contract (2P) is about $1,280 of memory
  alone (computed). A 64 GB device that undercuts Tiiny's $1,299 while
  beating it on the 120B class is unlikely at current memory prices.

## Decision: option 3, software first (user, 2026-10-29)

1. **Build the software stack first.** It works on either memory size and
   needs no purchase:
   - flash expert offload with prefetch;
   - an 8-bit KV cache;
   - MoE-aware speculative decoding;
   - tuned bandwidth-bound kernels;
   - an OpenAI-compatible API reached over the laptop link.
2. **Choose the memory size near production.** Either 64 GB for the 120B
   class at about Tiiny's price but faster, or 32 GB for 20–30B models at a
   lower price, depending on memory prices at that time.
3. **The chip stays low-cost Arm (CIX P1 class)** unless measurements show
   the software cannot reach the targets. AMD Ryzen AI Max boards remain the
   fallback.

First measurable milestones, all on existing hardware:

- (a) log expert routing from a real open MoE model and replay it through
  cache policies to measure hit rates;
- (b) measure SSD random-read throughput at expert-sized chunks;
- (c) measure speculative-decoding acceptance on MoE models.

## First measurement: expert hit rates (2026-10-29)

[The OLMoE-1B-7B routing measurement](../reports/olmoe-expert-cache.md)
(20,000 tokens of prose, code and docs) gives LRU hit rates of 0.58 / 0.82 /
0.95 / 0.99 with 25 / 50 / 75 / 90% of experts cached per layer. Prose is the
hardest case: 0.75 at 50%. Shuffling token order drops 25% cached to 0.30,
matching the literature. The earlier literature-based 0.5 assumption was
therefore too pessimistic for ordered text.

Re-estimate for the 120B shape with two SSDs (12 GB/s). The 32 GB device
caches about 45% of experts, so hit rate ≈ 0.75 (prose-level). The 64 GB
device caches about 88%, so ≈ 0.99. Decode tok/s at 256 / 64K tokens of
context:

| Device | Tiiny-level software | + kernels, KV8, speculative (no prefetch) | + prefetch overlap |
|---|---|---|---|
| CIX P1, 32 GB | 8.2 / 3.4 | 19.0 / 14.5 | 30.3 / 20.4 |
| CIX P1, 64 GB | 10.8 / 3.8 | 36.4 / 23.0 | 38.2 / 23.7 |
| AMD 385, 32 GB | 12.5 / 6.8 | 24.6 / 21.3 | 30.3 / 25.5 |

Reported Tiiny figures (2P): 16.85 / 4.47.

Without speculative decoding, CIX P1 32 GB gives 11.7 / 8.0.

Readings:

- With the software stack, **even the cheapest configuration (CIX P1,
  32 GB) is estimated to beat Tiiny's reported figures**. The short-context
  win depends on speculative decoding delivering about 1.6× on MoE.
- **Prefetch overlap is optimistic.** It assumes misses are known early; a
  real router decides at each layer, so it needs expert prediction (for
  example pre-gating).
- **Still unmeasured:**
  - GPT-OSS-class routing locality;
  - SSD random-read rate for expert-sized chunks;
  - MoE speculative-decoding acceptance;
  - real memory efficiency on the chip.

## Second measurement: SSD reads (2026-10-29)

[The SSD measurement](../reports/ssd-read.md) shows that expert-sized (4–16 MB)
random reads reach about 3.4 GB/s on this PC's PCIe 3.0 NVMe drive, close to
its limit. SATA reaches only about 0.54 GB/s.

Decode tok/s for CIX P1, 32 GB, hit rate 0.75, full software stack, by flash
read rate:

| Flash read rate | Without prefetch | With prefetch |
|---|---|---|
| 3.4 GB/s (one measured Gen3 drive) | 7.4 / 6.6 | 8.6 / 7.6 |
| 6.8 GB/s (two Gen3, or about one Gen4) | 12.8 / 10.6 | 17.2 / 13.5 |
| 12 GB/s (two Gen4, assumed) | 19.0 / 14.5 | 30.3 / 20.4 |

(256 / 64K tokens of context.)

Readings:

- **Flash bandwidth is the deciding hardware number for a 32 GB device.**
  Beating Tiiny's 16.85 tok/s at short context needs at least about
  6.8–12 GB/s, which means two PCIe 4.0 SSDs striped.
- **A 64 GB device is barely flash-sensitive** (hit rate about 0.99).
- **The trade-off for v1:** spend on memory (64 GB) or on SSD bandwidth (two
  Gen4 drives with 32 GB). Neither price has been sourced for that
  comparison yet.

## Memory versus SSD: prices (2026-10-29)

Prices (2P unless noted):

- **PCIe 4.0 1 TB NVMe (~7 GB/s rated), retail, Oct 2026:**
  - Crucial P310: $199.99 (Micro Center / Newegg);
  - WD SN7100: $214.70;
  - Samsung 990 EVO Plus: $237 (2 TB: $365.99 on Amazon, 2026-10-27).

  NAND contract prices rose about 303% year on year: a 256 GB TLC SSD
  contract went from $33.30 to $134.20 by Q3 2026. TrendForce forecasts
  +15–20% more in Q4.
- **Mobile DRAM contract:**
  - about $19.3–19.8/GB in Q2 2026 (TrendForce via press);
  - long-term agreements reported between $7.8 and $21/GB.

  Extra 32 GB ≈ **$620–670** at Q2 contract prices (computed), or $250–670
  across the reported LTA range.
- **CIX P1 boards (Radxa list prices, older and pre-spike):**
  - Orion O6: 32 GB $299, 64 GB $449, so a $150 step;
  - the Orion O6 has one M.2 Gen4 x4 slot plus a PCIe x16 slot wired Gen4 x8,
    so a second SSD needs an adapter card;
  - the Orion O6N has two M.2 Gen4 x4 slots.

  These list prices predate the memory spike and are not a guide to current
  cost.

Decode tok/s (CIX P1 class, full software stack) at 256 / 64K tokens of
context, with incremental hardware cost:

| Configuration | Without prefetch | With prefetch | Extra cost (vs. 32 GB + 1 SSD) |
|---|---|---|---|
| C: 32 GB + 1 Gen4 SSD | 11.7 / 9.8 | 15.2 / 12.2 | baseline |
| A: 32 GB + 2 Gen4 SSDs (striped) | 19.0 / 14.5 | 30.3 / 20.4 | about +$200 (one retail SSD) |
| B: 64 GB + 1 Gen4 SSD | 34.7 / 22.3 | 38.2 / 23.7 | about +$620–670 (contract memory) |

Gen4 is assumed at 6 GB/s per drive (rated ~7). Hit rates come from the
OLMoE measurement: 0.75 for 32 GB, 0.99 for 64 GB.

Readings:

- **The baseline (C) does not beat Tiiny** at short context.
- **A is the cheapest configuration that does.** It relies on unmeasured Gen4
  striping and, for the larger margin, on expert prediction for prefetch.
- **B costs about three times more extra** but is about twice as fast without
  prefetch, and depends little on the SSD or on prediction. Cost per added
  tok/s is similar: about $27 for A and about $28 for B, without prefetch.
- **Both memory and NAND prices are still rising** (Q4 2026 forecasts:
  DRAM +10–15%, NAND +15–20%).

## Decision: option A is the v1 base (user, 2026-10-29)

v1 is designed around **a CIX P1-class SoC with 32 GB of unified memory and
two striped PCIe 4.0 NVMe SSDs** (estimated extra cost about $200 over one
SSD), running the software stack:

- flash expert offload with LRU caching;
- an 8-bit KV cache;
- MoE-aware speculative decoding;
- tuned kernels;
- expert prefetch where prediction allows.

Option B (64 GB + one SSD) stays as the upgrade path if A's unmeasured parts
fall short. The board must offer two Gen4 x4 NVMe links natively, as on the
Orion O6N, or through the x8 slot.

Risks to retire before hardware selection:

1. Striping read throughput across two NVMe drives.
2. GPT-OSS-family routing hit rates.
3. MoE speculative-decoding acceptance.
4. Expert-prediction accuracy for prefetch.
5. Real memory efficiency and NVMe throughput on a CIX P1 board.
6. The laptop USB device-mode link.

## Third measurement: GPT-OSS-20B hit rates (2026-10-30)

[GPT-OSS-20B routing](../reports/gptoss20b-expert-cache.md) gives LRU hit
rates of 0.640 / 0.889 / 0.975 / 0.995 at 25 / 50 / 75 / 90% cached. That is
higher than OLMoE at every size; the worst text type gives 0.868 at 50%.

For the 120B shape on a 32 GB device (about 45% cached), interpolation gives
a hit rate of about **0.84**. Using 0.80 to allow for the 120B's unmeasured
locality:

| | Without prefetch | With prefetch | No speculative, no prefetch |
|---|---|---|---|
| Hit 0.80 | 19.0–19.9 / 13.7–14.6 | about 37.8 / 21.5–22.4 | 11.7–12.3 / 7.4–7.9 |
| Hit 0.84 | 20.5–21.6 / 14.5–15.5 | 36.0–39.7 / 20.9–23.0 | 12.7–13.4 / 7.8–8.3 |

(Option A on the in-stock O6N, 80–88 GB/s, 12 GB/s flash; decode tok/s at
256 / 64K tokens of context.) Reported Tiiny figures (2P): 16.85 / 4.47.

With prefetch, DRAM and flash reads are nearly balanced at these hit rates,
so a higher hit rate can slightly lower speed in the model. Speculative
decoding remains necessary to beat Tiiny at short context.

## Fourth measurement: speculative decoding on GPT-OSS-20B (2026-10-30)

The [speculative-decoding measurement](../reports/gptoss20b-speculative.md)
used the RedHatAI EAGLE-3 draft in llama.cpp, greedy, on 8 prompts. It gives
**2.10 / 2.41 / 2.58 / 2.67 tokens per pass** at draft lengths 2 / 3 / 4 / 5
(measured).

Verification has a cost on an MoE model:

- **Expert reads:** a 3-token pass reads 1.94× the experts of one token, and
  a 4-token pass 2.26× (measured from the routing trace).
- **Draft reads:** about 0.108× of a 120B token per drafted token (computed).
- **Net effect:** the effective pass read factor is about 1.87 at n = 2, not
  the 1.55 assumed above. The weight-bound gain falls from about 1.6× to
  about 1.1×.

Re-estimate for option A on the O6N, decode tok/s at 256 / 64K tokens of
context:

| | Hit 0.80 | Hit 0.84 |
|---|---|---|
| Speculative only | 13.2–13.8 / 10.0–10.6 | 14.2–15.0 / 10.6–11.3 |
| Prefetch only | 23.4 / 10.8–11.3 | 22.3–24.5 / 10.5–11.6 |
| Speculative + prefetch | 26.3 / 16.2–16.8 | 25.1–27.6 / 15.7–17.2 |

Tiiny's reported figures: 16.85 / 4.47.

**Consequences:**

- **Prefetch replaces speculative decoding as the lever that decides the
  short-context comparison.** Speculative decoding still roughly doubles the
  long-context gain over prefetch alone.
- **Next risk to measure:** expert-prediction accuracy for prefetch, meaning
  how well the experts a token will need can be guessed one layer ahead from
  the routing trace and hidden states.
- **Software priority:**
  1. prefetch;
  2. MoE-aware speculative decoding with short drafts (n = 2–3);
  3. and only then longer drafts.

## Fifth measurement: prefetch prediction on GPT-OSS-20B (2026-10-30)

The [prefetch measurement](../reports/gptoss20b-prefetch.md) applies the next
layer's router to the current hidden state, recorded through llama.cpp. It
predicts **84% of next-layer experts** (top-4 recall).

The policy fetches only uncached top-4 predictions, one layer ahead. At
device-like hit rates (0.80–0.85) it **fetches 65–67% of misses in time, and
39–42% of its fetches are wasted** (measured). Two simpler predictors fail:

- routing history alone covers about 15% of misses;
- fixed fetch budgets waste so much SSD bandwidth that they are slower than
  no prefetch.

The estimator now takes `--prefetch-coverage` and `--prefetch-waste`.
Re-estimate for option A on the O6N with measured prediction and measured
speculative decoding, decode tok/s at 256 / 64K tokens of context:

| Hit 0.80 | Hit 0.84 | Perfect prediction (upper bound) |
|---|---|---|
| 18.5 / 12.9–13.2 | 19.8–21.4 / 13.5–14.6 | 25.1–27.6 / 15.7–17.2 |

Tiiny's reported figures: 16.85 / 4.47.

**Status:** with every software lever now measured on the 20B stand-in,
option A remains ahead of Tiiny in the estimate.

- **Short context:** about 10–27% faster. That margin is thin.
- **Long context:** about 3× faster.

**Remaining risks**, all needing either the 120B or the board:

1. GPT-OSS-120B's own hit rate, prediction accuracy and speculative cost
   (128 experts per layer).
2. Per-layer prefetch timing: about 1.4 ms per layer against about 1.1 ms per
   13 MB expert at 12 GB/s.
3. Two-drive striping at 12 GB/s.
4. 60% memory efficiency on the CIX P1.

A side-by-side comparison page is in `docs/reports/ncard-vs-tiiny.html`.

## Market check and efficiency correction (2026-10-30)

The [market survey](../reports/market-survey-2026-10.md) changes two
assumptions behind this ADR.

**1. Memory efficiency.** Orion O6 benchmarks reported on the Radxa forum
(Qwen3-30B-A3B, CPU only) imply only about **35–45%** of peak memory
bandwidth during decode, not the 60% assumed above. At 40–45%, option A's
full software stack estimates:

- **14.2–17.0 tok/s** at 256 tokens of context;
- **9.4–11.4 tok/s** at 64K.

That **ties or loses** against Tiiny at short context (16.85 reported, 21.14
vendor claim). It still wins at 64K, about 2–2.5× against Tiiny's 4.47.

**2. Prompt reading (prefill).** The same benchmarks scaled to 120B give
about **15–49 tok/s**:

- a 64K-token prompt takes 22–73 minutes;
- every 128 GB box reports 340–2,000 tok/s (AMD Strix Halo $3.4–3.6k, NVIDIA
  DGX Spark $4.7–8.2k, Mac Studio M5 Max $5.1k).

Tiiny is equally slow: about 28 min to the first token at 65K (bay41). The
board's NPU cannot run LLMs today, and its GPU is slower than its CPU in
llama.cpp.

**Position.** Moexa One is the only way found to run a 120B model under
$1,000. It loses on speed to everything costing $3,000+ and roughly ties
Tiiny. The product is positioned as **private, offline 120B, chat-first**.

**Next steps, in the order of the release plan:**

1. **Measure efficiency and prompt reading at Gate 1** (22 Jan). Prompt
   reading is now a Gate 1 criterion.
2. **Prefill fixes, in order:**
   1. ik_llama.cpp kernels (about 2× reported);
   2. KV-cache reuse on the SSD;
   3. an M.2 AI accelerator card in the top slot (costs one SSD);
   4. a v2 platform with a strong GPU (Intel Panther Lake or AMD Strix Halo).
3. **Treat the software as the main asset.** It can also target other 32 GB
   machines.
