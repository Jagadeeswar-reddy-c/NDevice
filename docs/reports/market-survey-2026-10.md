# Market survey: running GPT-OSS-120B locally (2026-10-30)

**Classification:**

- Competitor figures are **reported by others** (vendor specs or
  third-party benchmarks), with sources below. None was measured by us.
- Moexa One figures are **estimates** from `simulator.ncard` and from scaling
  reported Orion O6 benchmarks. No Moexa hardware exists yet.
- Several figures come from secondary aggregators or search summaries; they
  are marked "secondary".
- llama.cpp results vary 2–3× with build, backend and kernel version.

## Measurements on our own chip (reported by others, Orion O6, CIX P1)

Radxa forum thread
[llama.cpp benchmarks](https://forum.radxa.com/t/llama-cpp-benchmarks/27813),
Qwen3-30B-A3B Q4_K_M (3.3B active parameters, fully in RAM), CPU only:

| Build | Prompt reading (pp512) | Answer speed (tg128) |
|---|---:|---:|
| llama.cpp | 23–34 tok/s | 16–21 tok/s |
| ik_llama.cpp fork | 45–76 tok/s | 14–16 tok/s |

Notes from the thread:

- **GPU (Vulkan):** prompt reading on the Immortalis G720 is slower than on
  the CPU (pp512 about 18 tok/s on a 3B model).
- **NPU:** the SDK is not usable for llama.cpp.

### What this implies for Moexa One (computed)

- **Memory efficiency:** 16–21 tok/s at about 2 GB read per token
  (3.3B × about 0.6 bytes) uses about 32–42 GB/s. That is **about 35–45% of
  the board's peak**, not the 60% assumed in ADR 0014.
- **Prompt reading, GPT-OSS-120B:** scaling by active parameters
  (3.3B → 5.1B) gives:

  | Build | Prompt rate | 8K prompt | 64K prompt |
  |---|---:|---:|---:|
  | llama.cpp | 15–22 tok/s | 6–9 min | 50–73 min |
  | ik_llama.cpp | 29–49 tok/s | 3–5 min | 22–38 min |

  Attention cost at long context would make this slower.

### Moexa One decode re-estimate at measured efficiency

Full software stack: measured prefetch and speculative factors, O6N at
80–88 GB/s, 12 GB/s flash. Decode tok/s at 256 / 64K tokens of context:

| Efficiency | Hit rate 0.80 | Hit rate 0.84 |
|---|---|---|
| 0.40 | 14.4–15.5 / 9.5–10.3 | 14.2–15.4 / 9.4–10.3 |
| 0.45 | 15.8–17.0 / 10.5–11.4 | 15.7–17.0 / 10.5–11.4 |
| 0.60 (ADR 0014 assumption) | 18.5 / 12.9–13.2 | 19.8–21.4 / 13.5–14.6 |

## Competitors (GPT-OSS-120B unless noted)

| Device | Price (2026) | Memory | Answer speed (tok/s) | Prompt reading (tok/s) |
|---|---|---|---|---|
| **Moexa One** (estimate) | ≈ $870 in parts | 32 GB + 2 SSDs | 14–17 short / 9–11 at 64K | ≈ 15–49 |
| Tiiny Pocket Lab | $1,299–1,499; no confirmed deliveries (Kickstarter updated 21 Sept 2026, 2,181 backers) | 80 GB (32 GB at 102 GB/s + 48 GB at 154 GB/s) | vendor 21.14; bay41 (from promo frames) 16.85 short / 4.47 at 65K | bay41: 10.6 at 65K, about 28 min to the first token |
| Intel Panther Lake, ASUS NUC 16 Pro (X7 358H, 32 GB) | ≈ $1,600 (China launch, Mar 2026) | up to 96 GB (Intel), ≈ 154 GB/s computed | 120B not reported; 35B-A3B: 33 | 35B-A3B: 633 (Vulkan) |
| Intel Arc Pro B70 32 GB (add-in card, needs a host PC) | $949 at launch; now $1,500–2,400 | 32 GB, 608 GB/s | 12.8 (120B offloaded) | 40 |
| AMD Ryzen AI Max+ 395, 128 GB (Framework, GMKtec) | $3,449–3,649 (secondary) | 128 GB, 256 GB/s | 41–55 | 539–1,000 |
| NVIDIA DGX Spark / GB10 | $4,699–8,224 (secondary) | 128 GB, 273 GB/s | 36–53 (39 at 32K) | 1,689–2,009 (1,221 at 32K) |
| NVIDIA Jetson AGX Thor | $3,499 list, $5,499 street (secondary) | 128 GB, 273 GB/s | not found | 938 (636 at 32K; secondary) |
| Apple Mac Studio M5 Max 128 GB | $5,099 (secondary) | 128 GB, 614 GB/s (secondary) | ≈ 76 (Ollama) | ≈ 1,388 (MacBook Pro M5 Max, Ollama) |
| Orange Pi AI Studio (Ascend 310) | ≈ $1,100–2,200 (China) | 96–192 GB LPDDR4X | not found | not found |
| Cloud API (cheapest providers) | $0.03 in / $0.15–0.19 out per million tokens | — | fast | fast |

**Not competitors yet:**

- **Intel GPU D-series (Crescent Island):** a datacenter card, sampling only,
  no price.
- **Intel Nova Lake:** not shipping; a leak points to Q1 2027.
- **AMD Gorgon Halo 192 GB:** $6,799, ships Nov 2026.
- **NVIDIA N1/N1X:** not launched.
- **Qualcomm X2 Elite:** Qualcomm cites models up to about 30B.

## Where Moexa One fails

1. **Prompt reading.** It is 10–60× slower than every 128 GB box. A pasted
   64K-token document takes about 20–70 minutes, against about 1 minute on
   a DGX Spark (extrapolated). Tiiny is equally slow (about 28 min), so this
   is a tie with Tiiny and a loss against the market.
2. **Answer speed against $3,000+ boxes.** They are 2–4× faster.
3. **Short chats against Tiiny.** At the measured efficiency, 14–17 against
   Tiiny's 16.85–21. That is a **tie or a loss**, not the win estimated at
   60%.
4. **Memory.** 32 GB against 80–128 GB, so fewer models fit and there are no
   large dense models.
5. **Cost per token.** $870 buys about 5 billion output tokens at $0.17 per
   million (computed), about 8 years of nonstop output at 20 tok/s. Local use
   must be justified by privacy, offline use and a fixed one-time cost.
6. **Software maturity.** The board's NPU cannot run LLMs today, and its GPU
   is slower than its CPU in llama.cpp.

## Where Moexa One wins

- **The only way found to run a 120B model for under $1,000.** Boxes that
  run it well cost 4–6× more. Tiiny costs about 50% more and has not
  shipped.
- **Long chats against Tiiny:** about 2–2.5× faster (9–11 against 4.47
  tok/s).
- **Available now:** parts are in stock, Radxa guarantees the O6N until
  September 2029, and the board draws about 15 W idle and 55 W at full load
  (Radxa).
- **Open software.**

## Fixes for prompt reading, best first

1. **ik_llama.cpp kernels:** about 2× faster prompt reading on this chip
   (reported). Software only.
2. **Prompt (KV) cache reuse on the SSD:** documents and system prompts are
   not read twice. In ordinary chat, each message adds only a few tokens.
3. **M.2 AI accelerator card:** the O6N's top M.2 slot accepts cards up to
   160 TOPS (Radxa brief v1.6), the same idea as Tiiny's discrete NPU.
   - It uses one SSD slot, so flash bandwidth halves.
   - LLM software support is unknown.
4. **A v2 platform with a strong GPU:** Intel Panther Lake (122 TOPS GPU, up
   to 96 GB, ≈ 154 GB/s) or AMD Strix Halo (256 GB/s). At 2026 memory prices
   these boxes cost $1,600–3,600.

## Positioning

- **Product:** private, offline GPT-OSS-120B for under $1,000, chat-first.
- **Do not promise** fast reading of large pasted documents until the fixes
  above are measured.
- **The software is the moat.** Expert streaming, prefetch and speculative
  decoding could also run on other 32 GB machines with fast SSDs.

## Sources

- Orion O6 benchmarks: https://forum.radxa.com/t/llama-cpp-benchmarks/27813
- Orion O6 SSD streaming, 400B models:
  https://gregology.net/2026/02/400b-parameter-inference-on-a-single-board-computer/
- Tiiny:
  - https://bay41.com/posts/tiiny-ai-pocket-lab-review/
  - https://www.kickstarter.com/projects/tiinyai/tiiny-ai-pocket-lab
  - https://backerguardian.com/campaign/tiiny-ai-pocket-lab
  - https://www.notebookcheck.net/Ultra-compact-mini-PC-with-12-core-ARM-CPU-and-160-TOPS-discrete-NPU-gets-pricing-update.1235635.0.html
- Intel:
  - https://www.intel.com/content/www/us/en/products/sku/245526/intel-core-ultra-x9-processor-388h-18m-cache-up-to-5-10-ghz/specifications.html
  - https://grigio.org/benchmarking-llama-cpp-backends-on-intel-panther-lake-vulkan-vs-sycl-vs-openvino-vs-cpu/
  - https://www.profesionalreview.com/2026/03/10/confirmado-el-precio-y-la-fecha-de-lanzamiento-del-asus-nuc-16-pro-panther-lake/
  - https://www.storagereview.com/review/intel-arc-pro-b70-review
  - https://jonathanmann.tech/blog/intel-arc-b70-llama-cpp-benchmarks/
  - https://www.notebookcheck.com/Intel-Arc-Pro-B70-Preis-steigt-staerker-als-bei-AMD-Radeon-AI-Pro-R9700-mit-32GB-Speicherkosten-allein-erklaeren-das-nicht.1435425.0.html
  - https://futurumgroup.com/insights/intel-d-series-gpus-make-hbm-optional-for-agentic-inference/
- AMD:
  - https://community.frame.work/t/amd-strix-halo-ryzen-ai-max-395-gpu-llm-performance-tests/72521
  - https://github.com/ggml-org/llama.cpp/discussions/16578
  - https://www.pcworld.com/article/3031562/framework-raises-prices-yet-again-as-memory-costs-go-up.html
  - https://runaihome.com/blog/framework-desktop-192gb-amd-p495-preorder-local-ai-2026/
  - https://www.notebookcheck.net/GMKtec-releases-cheaper-AMD-Strix-Halo-desktop-with-128-GB-RAM-and-96-GB-VRAM.1345433.0.html
- NVIDIA:
  - https://www.nvidia.com/en-us/products/workstations/dgx-spark/
  - https://openclawdc.com/blog/dgx-spark-price-every-gb10-box/
  - https://openclawdc.com/blog/jetson-thor-vs-dgx-spark/
- Apple:
  - https://llmcheck.net/models/gpt-oss-120b-on-m5-max/
  - https://bestllmfor.com/guides/macbook-pro-m5-max-128gb-ai-benchmark/
- Orange Pi: https://www.cnx-software.com/?p=145207
- Cloud prices: https://pricepertoken.com/pricing-page/model/openai-gpt-oss-120b
