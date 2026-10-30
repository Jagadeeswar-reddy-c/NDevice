# NCARD v1 release plan: Developer Edition by 31 March 2027

**Status: proposal, 2026-10-30.**

- All dates and speeds below are targets, not results.
- Purchases need the user's explicit authorization; Claude does not order.
- Speeds marked "estimate" come from `simulator.ncard` with the GPT-OSS-20B
  measurements in ADR 0014.

## What "release" means for Q1 2027

**Recommendation:** release the **NCARD v1 Developer Edition**. It is built on
the off-the-shelf Radxa Orion O6N (CIX P1) with two PCIe 4.0 SSDs and our open
software. It ships as:

- a software 1.0 release;
- a build guide;
- optionally, a small hand-assembled batch.

A custom-PCB retail product is not realistic in 21 weeks. It needs:

- board design and two prototype spins;
- FCC/CE certification;
- volume memory contracts at 2026 prices.

Those move to v2.

## What we get at release

| Deliverable | Content |
|---|---|
| **Developer Edition hardware (spec + build guide)** | Orion O6N 32 GB, 2 × 500 GB PCIe 4.0 NVMe (striped, 1 TB), case, cooling, 12 V supply. About $870 in parts at 2026-10-30 prices plus PSU, case and duties |
| **NCARD software 1.0** | Expert-offload engine (DRAM LRU cache, direct striped NVMe reads), router-based prefetch, EAGLE-3 speculative decoding, 8-bit KV cache, tuned Arm kernels |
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

## Timeline (21 weeks)

| When | Work | Exit check |
|---|---|---|
| **2–15 Nov 2026** | User orders the O6N board, power supply and cooling; SSDs arrive. Striping test on the PC. Start the offload engine in llama.cpp. Record GPT-OSS-120B routing on the PC (memory-mapped; slow but free) | Two Gen4 drives measured; 120B trace recorded |
| **16 Nov – 18 Dec** | Engine on the PC: LRU expert cache, ≥4 MB NVMe reads, router-gated prefetch, EAGLE-3 n = 2, KV8. Repeat hit-rate, prefetch and speculative measurements on the 120B | Engine runs the 120B with a 32 GB cache limit; 120B numbers replace the 20B stand-in |
| **Dec (board arrives)** | Board bring-up: Linux image, memory bandwidth, NVMe striping on the SoC, port the engine, USB device mode | Bandwidth and striping measured on the board |
| **4 Jan – 15 Jan 2027** | Tuning on the board: kernels, prefetch timing, speculative settings | **Gate 1 (15 Jan):** measured ≥17 / ≥6 tok/s and a working laptop link |
| **18 Jan – 12 Feb** | Product software: API server, model manager, setup flow, OS image and updates, case and thermals, energy measurement | **Gate 2 (12 Feb):** feature freeze |
| **15 Feb – 19 Mar** | Beta with 5–10 testers, fixes, benchmark report, build guide, docs | No open blocking bugs |
| **20–31 Mar** | Release: software 1.0, image downloads, report and guide; optional small-batch sign-up | **Release 31 Mar 2027** |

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

| Item | Cost | When |
|---|---|---|
| Orion O6N 32 GB | $649 + import duties | Nov 2026 |
| 2 × Crucial P310 500 GB | about €200 (user ordering) | Nov 2026 |
| 12 V / 5 A PSU, heatsinks, fan, case | not checked | Nov 2026 – Feb 2027 |
| Beta units (optional, 5 × about $870) | about $4,350 at today's prices | Feb 2027 |

The 120B model download is free (about 61 GB), and so is all software work on
the existing PC.

## Not in the Q1 release (v2, second half of 2027 or later)

- **Hardware:** custom PCB, enclosure tooling, FCC/CE certification, retail
  sales.
- **64 GB memory and a faster-memory chip** (the v2 analysis: +$520–670;
  memory speed becomes the limit).
- **Expansion and future tiers:**
  - multi-card NCARD Link bridges (ADR 0013);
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
