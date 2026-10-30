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
| NVMe reader | Direct (unbuffered) reads, per-drive worker pools with one file handle per worker; Windows and Linux. An io_uring backend can follow on the board | Same SSD measurement | **Done:** `include/moexa/direct_reader.hpp`, tested; benchmark `tools/read_bench.cpp` |
| Router prefetch | Next layer's router on the current hidden state; fetch uncached top-4 | Covers 65–67% of misses, 39–42% wasted (measured on GPT-OSS-20B) | Next, inside llama.cpp |
| Speculative decoding | EAGLE-3, 2-token drafts | 2.10 tokens per pass (measured) | llama.cpp already supports it |
| Prompt reading | ik_llama.cpp kernels; KV-cache reuse on the SSD | About 2× prompt speed reported on the Orion O6 | Next |
| API | OpenAI-compatible server (`moexa-server`) | — | Later, based on llama-server |

## Read benchmark (measured 2026-10-30, host PC NVMe C:, PCIe 3.0 Samsung)

```
moexa_read_bench --create 4 FILE                     # incompressible test file
moexa_read_bench EXPERT_MB BATCHES BATCH THREADS FILE [FILE...]
```

A batch is the 4 experts of one layer, all in flight at once. 13 MB is about
one GPT-OSS-120B expert.

| Expert size | Threads per drive | Throughput | Batch latency p50 / p99 |
|---|---:|---:|---|
| 13 MB | 1 | 1.68 GB/s | 31.1 / 96.3 ms |
| 13 MB | 2 | 2.28 GB/s | 24.2 / 31.4 ms |
| 13 MB | 4 | 2.37 GB/s | 21.5 / 57.7 ms |
| 16 MB | 4 | 2.60 GB/s | 25.6 / 62.4 ms |

- **Cross-check:** the Python tool on the same drive the same day gave
  2.52 GB/s (16 MB, 4 threads). The C++ reader matches it.
- **The drive is slower today than on 29 October:** 3.42 GB/s then,
  2.5–2.6 GB/s now in both tools. The cause is unknown; possibilities are
  drive state, temperature or background activity on the boot drive.
- **Bug found and fixed:** the first version shared one Windows file handle
  per drive and reached only 1.6 GB/s. Non-overlapped handles serialize I/O,
  so each worker now opens its own handle.

## Build and test

```
cmake -S Moexa_Engine -B .tools/build-engine -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .tools/build-engine
ctest --test-dir .tools/build-engine
```

On this Windows PC, put `.tools/w64devkit/bin` on PATH first. The code is
C++17 with no dependencies, so it builds the same way on the arm64 board.
