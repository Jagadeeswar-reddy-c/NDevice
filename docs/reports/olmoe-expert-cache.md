# Measured MoE expert-cache hit rates: OLMoE-1B-7B

**This is a measurement of a model's routing on this PC. It is not a device
measurement.** The run happened 2026-10-29 on an i7-12700K with 32 GB RAM,
using CPU bf16 inference through `tools/collect_routing.py` and
`simulator.expert_cache`.

## Setup

- **Model:** allenai/OLMoE-1B-7B-0924. Read from the config: 16 MoE layers,
  64 experts per layer, top-8 routing, so 12.5% of experts are used per
  token.
- **Text:** 20,000 tokens, in this order:
  - about 30,000 characters of *Pride and Prejudice* (Project Gutenberg,
    excerpt);
  - 30,000 characters of Python stdlib source (`json/encoder.py`,
    `argparse.py`);
  - 30,000 characters of this repo's NCARD docs.
- **Method:** teacher-forced routing in 1,024-token chunks. Routing is
  recorded at every layer for every token.
- **Replay:** one cache per layer, with the first 20% of tokens used as
  warm-up and not counted.

Trace metadata: [olmoe-routing-trace-meta.json](olmoe-routing-trace-meta.json).
Results: [olmoe-expert-cache.json](olmoe-expert-cache.json). The 10 MB trace
itself stays in `.tools/traces/` and is not committed.

## Reproduce

```powershell
$env:HF_HOME = "$PWD\.tools\hf"
.\.tools\routing-venv\Scripts\python.exe -m tools.collect_routing --text-files .tools\corpus\prose.txt .tools\corpus\code.txt .tools\corpus\docs.txt --max-tokens 20000 --output .tools\traces\olmoe-mixed.csv
py -3.11 -m simulator.expert_cache .tools\traces\olmoe-mixed.csv --experts-per-layer 64 --cache-fractions 0.25,0.5,0.75,0.9
```

## Results: hit rate (share of expert accesses already in DRAM)

| Experts cached per layer | LRU | LFU | Static (warm-up favorites) | Optimal (upper bound) |
|---:|---:|---:|---:|---:|
| 25% (16 of 64) | 0.584 | 0.445 | 0.212 | 0.775 |
| 50% (32) | 0.820 | 0.675 | 0.429 | 0.926 |
| 75% (48) | 0.953 | 0.876 | 0.657 | 0.984 |
| 90% (58) | 0.992 | 0.974 | 0.812 | 0.997 |

## Locality control and text types (LRU)

| Trace | 25% | 50% | 75% | 90% |
|---|---:|---:|---:|---:|
| Original order | 0.584 | 0.820 | 0.953 | 0.992 |
| **Control: token order shuffled** | 0.298 | 0.593 | 0.829 | 0.952 |
| Prose third | 0.507 | 0.750 | 0.935 | 0.990 |
| Code third | 0.622 | 0.856 | 0.965 | 0.994 |
| Docs third | 0.577 | 0.814 | 0.947 | 0.990 |

## Findings

- **Consecutive tokens reuse experts strongly.** LRU at 25% cached reaches
  0.58. Shuffling token order removes that reuse and drops it to 0.30, close
  to the published 33–44% figure.
- **LRU beats frequency-based policies here.** The static hot set does worst
  because routing shifts between text types.
- **Prose is hardest, code easiest.**

## Limits

- **Model:** OLMoE is not the v1 target. GPT-OSS-class models route fewer
  experts per token out of more experts, which may change locality. They
  must be measured.
- **Text:** the corpus is small and arranged in long single-topic blocks. Real
  chat switches topics more often.
- **Context:** each 1,024-token chunk restarts context.
- **Expert weights only:** non-expert weights (attention, embeddings) are
  always in DRAM, so the device-level byte hit rate would be higher.
- **Timing:** loading a missed expert is assumed instant in the replay. Its
  time cost is modeled separately in `simulator.ncard`.
