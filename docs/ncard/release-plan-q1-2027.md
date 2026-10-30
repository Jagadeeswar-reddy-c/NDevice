# Moexa One release plan: Developer Edition by 31 March 2027

**Status: proposal, 2026-10-30. Project start: 15 November 2026 (user decision).**

- All dates and speeds below are targets, not results.
- Purchases need the user's explicit authorization; Claude does not order.
- Speeds marked "estimate" come from `simulator.ncard` with the GPT-OSS-20B
  measurements in ADR 0014.

## What "release" means for Q1 2027

**Recommendation:** release the **Moexa One Developer Edition**. It is built on
the off-the-shelf Radxa Orion O6N (CIX P1) with two PCIe 4.0 SSDs and our open
software. It ships as:

- a software 1.0 release;
- a build guide;
- optionally, a small hand-assembled batch.

A custom-PCB retail product is not realistic in the 20 weeks between the
15 November start and 31 March. It needs:

- board design and two prototype spins;
- FCC/CE certification;
- volume memory contracts at 2026 prices.

Those move to v2.

## What we get at release

| Deliverable | Content |
|---|---|
| **Developer Edition hardware (spec + build guide)** | Orion O6N 32 GB, 2 × 500 GB PCIe 4.0 NVMe (striped, 1 TB), case, cooling, 12 V supply. About $870 in parts at 2026-10-30 prices plus PSU, case and duties |
| **Moexa software 1.0** | Expert-offload engine (DRAM LRU cache, direct striped NVMe reads), router-based prefetch, EAGLE-3 speculative decoding, 8-bit KV cache, tuned Arm kernels |
| **Laptop link** | USB-C device mode (USB network), so any laptop works without drivers; Ethernet fallback |
| **API and apps** | OpenAI-compatible server (works with existing chat apps and coding tools), model manager, OS image with updates |
| **Models** | GPT-OSS-120B (headline, offloaded) and GPT-OSS-20B (fits in DRAM) |
| **Benchmark report** | Measured on the device against Tiiny's reported figures: same model, 256 and 64K tokens of context, published prompts, energy per token |
| **Open repository** | Source, design records (ADRs), simulators and measurement tools |

**Release targets (targets, not results):**

| Measure | Minimum to release | Goal (current estimate) | Tiiny (reported) |
|---|---|---|---|
| Decode, GPT-OSS-120B, 256 tokens | 17 tok/s | 18.5–21.4 | 16.85 |
| Decode, GPT-OSS-120B, 64K tokens | 6 tok/s | 12.9–14.6 | 4.47 |
| Laptop link | works on Windows, macOS, Linux | USB-C driverless | USB-C |
| Parts cost | under $1,000 | about $870 | $1,299–1,499 retail |

## Timeline (20 weeks from 15 November 2026)

**Before the start (optional, user):** place the orders in the first days of
November so the board arrives by mid-December. Imports from Arace typically
need some weeks in transit; delivery time is not checked.

The holiday weeks (24 December – 3 January) are planned at reduced capacity.

| When | Work | Exit check |
|---|---|---|
| **Week 1–2: 15–28 Nov 2026** | Kick-off. SSD striping test on the PC. Download GPT-OSS-120B and record its routing on the PC (memory-mapped; slow but free). Start the offload engine in llama.cpp | Two Gen4 drives measured; 120B trace recorded |
| **Week 3–6: 29 Nov – 23 Dec** | Engine on the PC: LRU expert cache, ≥4 MB NVMe reads, router-gated prefetch, EAGLE-3 n = 2, KV8. 120B hit-rate, prefetch and speculative measurements | Engine runs the 120B with a 32 GB cache limit; 120B numbers replace the 20B stand-in |
| **Week 5–8: 14 Dec – 8 Jan 2027** (board arrives) | Board bring-up: Linux image, memory bandwidth, NVMe striping on the SoC, port the engine, USB device mode. Holidays at reduced pace | Bandwidth and striping measured on the board |
| **Week 9–10: 11–22 Jan** | Tuning on the board: kernels, prefetch timing, speculative settings | **Gate 1 (22 Jan):** measured ≥17 / ≥6 tok/s and a working laptop link |
| **Week 11–14: 25 Jan – 19 Feb** | Product software: API server, model manager, setup flow, OS image and updates, case and thermals, energy measurement | **Gate 2 (19 Feb):** feature freeze |
| **Week 15–18: 22 Feb – 19 Mar** | Beta with 5–10 testers, fixes, benchmark report, build guide, docs | No open blocking bugs |
| **Week 19–20: 20–31 Mar** | Release: software 1.0, image downloads, report and guide; optional small-batch sign-up | **Release 31 Mar 2027** |

**Schedule risk:** the start on 15 November leaves no slack. If the board
arrives after early January or Gate 1 slips past 29 January, the release
moves to mid-April, or the beta shortens to three weeks.

## Gates and fallbacks

- **Gate 1 fails on speed** (measured below 17 tok/s at 256 tokens):
  - release anyway as the long-context device, where the lead is about 3×;
  - or move the release to a 64 GB board, if one can be bought.
- **USB device mode fails:** ship with the Ethernet link and keep USB-C as a
  1.1 update.
- **GPT-OSS-120B does not behave like the 20B** (hit rate, prediction): use
  the 120B measurements to choose between a 64 GB build and a smaller
  headline model.
- **Board supply:** the O6N 32 GB is in stock today. If supply stops, fall
  back to the Orion O6 (one M.2 slot plus an adapter card for the second SSD).

## Budget needing authorization

Full parts list, Europe and India links, and assembly steps:
[parts-and-assembly.md](parts-and-assembly.md).

| Item | Europe | India | When |
|---|---|---|---|
| Orion O6N 32 GB | $649 + import duties (Arace) | Import from Arace: $649 (≈ ₹57,100 at an assumed ₹88/$) + shipping + about 18% IGST (≈ ₹10,300) | early Nov 2026, before the start |
| 2 × 500 GB PCIe 4.0 SSD | about €200 (Crucial P310, user ordering) | ₹26,286 (2 × ₹13,143, Crucial P310 at OnlySSD, in stock) | early Nov 2026 |
| 12 V ≥ 5 A supply | not checked | ₹1,199 (Robu.in, seen in search) | early Nov 2026 |
| SoC heatsink with fan, case, M.2 heatsinks, cables | not checked | M.2 heatsinks ≈ ₹1,000; rest not checked | Nov 2026 |
| **One build, total** | **about $870 + extras** | **about ₹96,000 + shipping, cooler, case; roughly ₹1.0–1.1 lakh** | — |
| Beta units (optional, 5 builds) | about $4,350 | about ₹5–5.5 lakh | late Jan 2027, to arrive for the 22 Feb beta |

The 120B model download is free (about 61 GB), and so is all software work on
the existing PC.

**Buying in India.**

- **Board:** no Indian seller of the O6N 32 GB was found (Evelta lists only
  an out-of-stock 8 GB O6), so the board is imported from Arace.
  - Ask Arace for shipping time to India before the start; customs clearance
    can add days.
  - The import tax estimate (HSN 8473 30 20: 0% basic duty, 18% IGST) is from
    a secondary source; customs may classify the board differently.
- **SSDs and power supply:** buy in India.
- **Beta units:** for beta testers in India, order their boards together to
  share shipping and clearance.

## Not in the Q1 release (v2, second half of 2027 or later)

- **Hardware:** custom PCB, enclosure tooling, FCC/CE certification, retail
  sales.
- **64 GB memory and a faster-memory chip** (the v2 analysis: +$520–670;
  memory speed becomes the limit).
- **Expansion and future tiers:**
  - multi-card Moexa Link bridges (ADR 0013);
  - USB4 fast path;
  - nonvolatile weight tier (ADR 0011).

## Top risks

1. **GPT-OSS-120B is unmeasured.** It has 128 experts per layer against 32,
   which may lower hit rates and prediction accuracy.
2. **Per-layer prefetch timing is tight:** about 1.4 ms per layer against
   about 1.1 ms per 13 MB expert.
3. **Memory efficiency:** 60% is assumed. Tiiny's reported speed implies 28%.
4. **CIX USB device-mode Linux support is new** (patches posted Sept 2026).
5. **Memory and NAND prices are still rising** (Q4 2026 forecasts:
   +10–20%).
