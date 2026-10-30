# GPT-OSS-20B speculative decoding: acceptance and MoE read cost (2026-10-30)

**Classification:**

- **Measured:** draft acceptance for GPT-OSS-20B with the RedHatAI EAGLE-3
  draft, on the host PC (i7-12700, CPU only), through llama.cpp. Also the
  expert union per verification pass, from the recorded routing trace.
- **Computed:** weight-share factors from the official model configs.
- **Estimated:** NCARD tok/s, with `simulator.ncard`.

Speeds printed by llama.cpp on the host PC are not NCARD measurements and are
not used.

## Setup

- **Target:** `gpt-oss-20b.gguf` (MXFP4, converted earlier).
- **Draft:** [RedHatAI/gpt-oss-20b-speculator.eagle3](https://huggingface.co/RedHatAI/gpt-oss-20b-speculator.eagle3)
  (Apache-2.0). It is listed as supported in llama.cpp's `docs/speculative.md`.
  It was converted with
  `convert_hf_to_gguf.py --target-model-dir <gpt-oss-20b> --outtype bf16`.
- **Tool:** llama.cpp `llama-speculative-simple`, `--spec-type draft-eagle3`,
  greedy (`--temp 0`), 256 tokens per answer, draft lengths 2–5.
- **Prompts:** 8 prompts in `tools/spec_prompts.json`: coding ×2, math, QA ×2,
  summarization, English→German translation and a short story.
  - Each prompt is rendered with the GPT-OSS chat template at reasoning effort
    "low".
  - The summarization answer ended after 132 tokens and the translation after
    50.
- **Reproduce:**
  `python -m tools.spec_bench --exe <llama-speculative-simple> --model <target.gguf> --draft <draft.gguf> --tokenizer-dir <gpt-oss-20b HF dir> --json docs/reports/gptoss20b-speculative.json`
- **Raw results:** [gptoss20b-speculative.json](gptoss20b-speculative.json).

Each verification pass yields its accepted drafts plus one target token:
passes = generated − accepted, and tokens per pass = generated / passes.

## Acceptance (measured)

| Draft length | Accept rate | **Tokens per pass** | Range across prompts |
|---:|---:|---:|---|
| 2 | 0.553 | **2.10** | 1.35 (translation) – 2.38 (math) |
| 3 | 0.472 | **2.41** | 1.39 – 2.77 |
| 4 | 0.398 | **2.58** | 1.43 – 3.06 |
| 5 | 0.335 | **2.67** | 1.43 – 3.17 |

These are pooled over prompts. Math and code accept the most. Translation into
German accepts almost nothing: the draft was trained on English chat data
(model card).

For comparison, the model card's vendor-reported acceptance lengths (vLLM, an
A100, other prompts) are 1.88–2.43 at k=3. Our 2.41 sits at the top of that
range.

## The MoE cost of verification (measured from the routing trace)

A pass over w tokens must load the union of their experts in every layer.
From the GPT-OSS-20B routing trace (`simulator.expert_cache --pass-windows`):

| Pass size w | 1 | 2 | 3 | 4 | 5 | 6 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Expert reads vs one token | 1.000 | 1.534 | 1.940 | 2.262 | 2.532 | 2.761 | 3.128 |

OLMoE (64 experts, top-8) gives 1.576 / 2.039 / 2.436 at w = 2 / 3 / 4. That
is similar.

**Weight share (computed from the official config.json files):**

- GPT-OSS-120B per token:
  - experts 4 × 36 × 3 × 2880² = 3.58B;
  - attention 36 × 26.5M = 0.96B;
  - unembedding 0.58B;
  - total 5.12B, matching the published 5.1B active.
- **Experts are about 70% of the per-token reads.** Only the expert part
  grows with w.

**Draft cost:** the draft GGUF holds 855M parameters. 579M of them are the
token embedding, which is a lookup and is not read in full. **275M
parameters, about 0.28 GB at 8-bit, are read per drafted token: about 0.108×
a 120B token's reads** at 4-bit.

Pass read factor = 0.30 + 0.70 × union(w = n + 1) + n × 0.108:

| Draft length n | Pass read factor | Tokens per pass | Ratio (weight-bound gain) |
|---:|---:|---:|---:|
| 2 | 1.87 | 2.10 | 1.12 |
| 3 | 2.21 | 2.41 | 1.09 |
| 4 | 2.51 | 2.58 | 1.03 |
| 5 | 2.77 | 2.67 | 0.96 |

ADR 0014 assumed 2.5 tokens per pass at a 1.55× read factor, a 1.61× gain.
**The measured combination gives only about 1.1× while weights dominate.**
The KV cache is still read once per pass, so the gain is larger at long
context.

## Option A re-estimate (estimated)

These are estimates for the O6N, 80–88 GB/s, 12 GB/s flash, efficiency 0.6
and an 8-bit KV cache. Values are decode tok/s at 256 / 64K tokens of
context; ranges cover 80–88 GB/s.

| | Hit 0.80 | Hit 0.84 |
|---|---|---|
| No speculative, no prefetch | 11.7–12.3 / 7.4–7.9 | 12.7–13.4 / 7.8–8.3 |
| Speculative (n=2), no prefetch | 13.2–13.8 / 10.0–10.6 | 14.2–15.0 / 10.6–11.3 |
| Prefetch only | 23.4 / 10.8–11.3 | 22.3–24.5 / 10.5–11.6 |
| **Speculative (n=2) + prefetch** | **26.3 / 16.2–16.8** | **25.1–27.6 / 15.7–17.2** |
| *Previous estimate, assumed spec + prefetch* | *about 37.8 / 21.5–22.4* | *36.0–39.7 / 20.9–23.0* |

Tiiny's reported figures (2P): 16.85 / 4.47.

n = 3 gives nearly the same results: 25.6 / 16.7–17.3 at hit 0.80. Larger n
is slower.

The draft's reads are charged at the same DRAM hit rate as the target. In
practice the draft would always stay in DRAM, so this is slightly
pessimistic.

## What this changes

- **Without prefetch, option A no longer beats Tiiny at short context:**
  13–15 vs 16.85. It still wins clearly at 64K: about 10–11 vs 4.47.
- **Prefetch is now the critical lever.**
  - With prefetch, option A gives about 25–28 tok/s short and 16–17 long.
  - Without speculative decoding, prefetch alone gives 22–24.5 / 10.5–11.6.
  - The estimator treats prefetch as perfect overlap of DRAM and flash reads,
    which assumes accurate expert prediction. That accuracy is unmeasured and
    is now the top risk.
- **Speculative decoding matters mostly at long context.** There, the KV
  cache is read once per pass. Keep drafts short (n = 2–3). MoE-aware drafting
  that limits new experts per pass is the way to recover more.

## Limits

- **Model:** the 20B and its draft stand in for GPT-OSS-120B and its EAGLE-3
  drafts (for example lmsys/EAGLE3-gpt-oss-120b-bf16). Neither has been
  measured.
  - The 120B has 128 experts per layer against 32, so consecutive tokens may
    share fewer experts. Its union factor could be higher (worse).
- **Union measure:** union factors come from consecutive teacher-forced
  tokens. Rejected draft tokens in a real pass route differently.
- **Sample:** 8 prompts, about 1,700 generated tokens per draft length,
  greedy, reasoning effort low. Sampling at temperature > 0 usually accepts
  less.
- **Draft precision:** 8-bit draft weights on the device is an assumption;
  the measured run used bf16.
