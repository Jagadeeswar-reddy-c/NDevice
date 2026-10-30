# Moexa Engine

The expert-streaming inference engine for Moexa One. It runs GPT-OSS-120B on
32 GB by keeping hot experts in DRAM and reading the rest from striped NVMe.
See [ADR 0014](../docs/decisions/0014-v1-single-device.md) and
[ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md).

**Status:** started 2026-10-30. The building blocks below are tested on the
host PC. Nothing runs a model yet.

## Plan (from the release plan, weeks 1–6)

| Part | What | Evidence behind it | Status |
|---|---|---|---|
| Expert cache | Byte-budget LRU with pinning | LRU hit rates 0.80–0.85 measured on GPT-OSS-20B routing | **Done:** `include/moexa/expert_cache.hpp`, tested |
| Striped layout | Whole experts dealt round-robin over N drives, aligned for `O_DIRECT` | 4–16 MB random reads near the drive limit (measured, PCIe 3.0) | **Done:** `include/moexa/expert_layout.hpp`, tested |
| NVMe reader | Direct (`O_DIRECT`) reads with several in flight per drive (io_uring on Linux) | Same SSD measurement | Next |
| Router prefetch | Next layer's router on the current hidden state; fetch uncached top-4 | Covers 65–67% of misses, 39–42% wasted (measured on GPT-OSS-20B) | Next, inside llama.cpp |
| Speculative decoding | EAGLE-3, 2-token drafts | 2.10 tokens per pass (measured) | llama.cpp already supports it |
| Prompt reading | ik_llama.cpp kernels; KV-cache reuse on the SSD | About 2× prompt speed reported on the Orion O6 | Next |
| API | OpenAI-compatible server (`moexa-server`) | — | Later, based on llama-server |

## Build and test

```
cmake -S Moexa_Engine -B .tools/build-engine -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .tools/build-engine
ctest --test-dir .tools/build-engine
```

On this Windows PC, put `.tools/w64devkit/bin` on PATH first. The code is
C++17 with no dependencies, so it builds the same way on the arm64 board.
