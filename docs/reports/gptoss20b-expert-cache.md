# Measured MoE expert-cache hit rates: GPT-OSS-20B

**This is a measurement of a model's routing on this PC. It is not a device
measurement.** The run happened 2026-10-30 on an i7-12700K with 32 GB RAM.

- **Model:** openai/gpt-oss-20b, converted locally to GGUF (MXFP4 experts
  kept) with llama.cpp's `convert_hf_to_gguf.py` at llama.cpp commit
  36a0e2f.
- **Recorder:** routing was captured with
  [`tools/llama_routing/ncard_routing.cpp`](../../tools/llama_routing/ncard_routing.cpp),
  built with w64devkit GCC 16.2.0.
- **Model metadata:** 24 layers, 32 experts per layer, top-4, so 12.5% of
  experts are used per token.
- **Text:** the same prose, code and docs corpus as
  [the OLMoE measurement](olmoe-expert-cache.md); the first 20,000 GPT-OSS
  tokens.
- **Method:** teacher-forced in 1,024-token chunks, with context restarted
  per chunk.
- **Replay:** one cache per layer, the first 20% of tokens used as warm-up.

Results: [gptoss20b-expert-cache.json](gptoss20b-expert-cache.json).

## Reproduce

```powershell
.\.tools\build-routing\ncard_routing.exe .tools\gguf\gpt-oss-20b.gguf .tools\corpus\mixed.txt .tools\traces\gptoss20b-mixed.csv 20000 1024
py -3.11 -m simulator.expert_cache .tools\traces\gptoss20b-mixed.csv --experts-per-layer 32
```

## Results: hit rate

| Experts cached per layer | LRU | LFU | Static | Optimal (upper bound) |
|---:|---:|---:|---:|---:|
| 25% (8 of 32) | 0.640 | 0.433 | 0.395 | 0.813 |
| 50% (16) | 0.889 | 0.744 | 0.619 | 0.952 |
| 75% (24) | 0.975 | 0.933 | 0.798 | 0.990 |
| 90% (29) | 0.995 | 0.988 | 0.896 | 0.998 |

## LRU by trace and text type, compared with OLMoE

| Trace | 25% | 50% | 75% | 90% |
|---|---:|---:|---:|---:|
| GPT-OSS-20B, original order | **0.640** | **0.889** | **0.975** | **0.995** |
| GPT-OSS-20B, control (shuffled) | 0.338 | 0.658 | 0.888 | 0.976 |
| GPT-OSS-20B, prose third | 0.719 | 0.930 | 0.989 | 0.998 |
| GPT-OSS-20B, code third | 0.643 | 0.892 | 0.975 | 0.995 |
| GPT-OSS-20B, docs third | 0.605 | 0.868 | 0.970 | 0.994 |
| OLMoE-1B-7B, original order | 0.584 | 0.820 | 0.953 | 0.992 |

The thirds are approximate text boundaries by token index.

## Findings

- **GPT-OSS-20B reuses experts across neighboring tokens even more than
  OLMoE.** LRU at 50% cached reaches 0.889, against OLMoE's 0.820.
- **The shuffled control drops to 0.338 at 25%,** again close to the published
  33–44%. The gain comes from neighboring tokens reusing experts.
- **The worst text type here is the technical docs:** 0.868 at 50%.
- **LRU remains the best real policy.**

## Limits

- **Model:** GPT-OSS-120B has more experts per layer than the 20B (not
  verified here) and has not been measured. Locality may differ.
- **Text:** the corpus is small, arranged in single-topic blocks, with context
  restarted every 1,024 tokens.
- **Expert weights only:** attention and other non-expert weights stay in
  DRAM.
