# Moexa Kernels

The largest speed lever for Moexa One is memory efficiency: the share of peak
memory bandwidth that decode actually uses. Orion O6 llama.cpp benchmarks
reported on the Radxa forum imply only about 35–45%
([market survey](../docs/reports/market-survey-2026-10.md)). Reaching 60%
would add 30–40% answer speed, more than the OS and board changes together
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status:** started 2026-10-30.

## Step 1: measure the ceiling (`membw.c`)

The tool measures plain multi-threaded streaming reads, the best case for
weight reads. The gap between this ceiling and llama.cpp's decode bandwidth
is what tuned kernels can recover.

```
gcc -O2 -std=c11 Moexa_Kernels/membw.c -o membw -lpthread
./membw 2048 1,2,4,8,12 5 <peak_gbs>
```

### Host PC result (measured 2026-10-30; this PC only, not the board)

- **Memory:** 2 × 16 GB DDR5-4800 (Kingston KF552C40-16), dual channel.
- **Theoretical peak:** 76.8 GB/s (computed: 4800 MT/s × 16 bytes).

| Threads | Read GB/s | Share of peak |
|---:|---:|---:|
| 1 | 18.7 | 24% |
| 2 | 35.2 | 46% |
| 4 | 50.7 | 66% |
| 8 | 62.2 | 81% |
| 12 | 65.6 | 85% |
| 16 | 65.1 | 85% |

A second run at 8, 12 and 16 threads gave 61.5–61.8 GB/s (80%), so the
run-to-run spread is about 5%.

**Reading:** on this PC, simple streaming reads reach about 80–85% of peak
with 8 or more threads. If the CIX P1 behaves similarly, llama.cpp's implied
35–45% leaves room to recover. **That is a hypothesis.** The first board task
is to run this tool and llama.cpp decode on the same Orion O6N:

- O6N peak at 5000–5500 MT/s on 128 bits: 80–88 GB/s (computed);
- pass the peak as `<peak_gbs>` to get the efficiency column.

## Step 2: llama.cpp's real decode bandwidth on the host PC (measured 2026-10-30)

Setup:

- **Model:** GPT-OSS-20B GGUF (MXFP4 experts; attention and output layers in
  BF16 in our conversion).
- **Bytes per token:** about 3.7 GB (computed from the GGUF tensor sizes:
  2.44 GB of non-expert tensors plus 4/32 of 10.18 GB of experts; the
  embedding table is a row lookup and is excluded).
- **Build:** llama.cpp build 36a0e2f, CPU backend, `llama-bench -p 512 -n 64 -r 2`.

| Threads | Decode (tg64) | Implied bandwidth | Share of 76.8 GB/s peak | Prompt (pp512) |
|---:|---:|---:|---:|---:|
| 8 | 8.15 tok/s | ≈ 30.3 GB/s | ≈ 39% | 70.4 tok/s |
| 12 | 7.30 tok/s | ≈ 27.1 GB/s | ≈ 35% | 80.6 tok/s |
| 16 | 6.26 tok/s | ≈ 23.3 GB/s | ≈ 30% | 93.2 tok/s |

Second run (2026-10-30, after a restart; `-r 3`). The model file sits on
the SATA drive, so the first pass after a restart reads it from disk; a warm
repeat gave:

| Threads | Decode (tg64) | Implied bandwidth | Share of 76.8 GB/s peak |
|---:|---:|---:|---:|
| 4 | 9.30 ± 0.28 tok/s | ≈ 34.5 GB/s | ≈ 45% |
| 6 | 9.65 ± 0.16 tok/s | ≈ 35.9 GB/s | ≈ 47% |
| 8 | 9.23 ± 0.15 tok/s | ≈ 34.3 GB/s | ≈ 45% |

The first run's lower numbers (8.15 tok/s at 8 threads) were probably not
fully warm, so the second run is the better figure.

**Finding:** llama.cpp decode uses about **45–47%** of peak on this PC at
its best thread count (4–8 threads). Plain streaming reads on the same
machine reach **80–85%**.

- **Cross-check:** this matches the 35–45% implied by the Orion O6 forum
  results, so the efficiency gap is real and not specific to one chip.
- **Opportunity:** recovering it is the biggest software lever.

Decode is best at 4–8 threads and gets slower at 12–16, while prompt reading
keeps getting faster up to 16 threads. The two need different thread counts,
which is the first, cheap tuning target.

## Step 3: prompt reading and saved-work reuse (measured 2026-10-30, host PC)

Setup:

- **Tool:** `prefill_bench.py` against `llama-server`.
- **Model:** GPT-OSS-20B.
- **Threads:** `-t 6` for answering, `-tb 16` for prompt reading;
  `--cache-reuse 256`.
- **Documents:** cut from a novel (Pride and Prejudice).
- **Method:** each document is sent with one question (cold), then with a
  different question. The second request shares the whole document as a
  prefix.
- **Timings:** the server's own (`prompt_n`, `prompt_ms`).

| Document | Cold: tokens read, time, rate | Reused: new tokens read, time |
|---:|---|---|
| 8,000 chars | 1,723 tok, 19.7 s, 87.3 tok/s | 8 tok, 0.45 s |
| 32,000 chars | 5,194 tok, 62.3 s, 83.4 tok/s | 8 tok, 0.63 s |
| 128,000 chars | 22,805 tok, 390.9 s, 58.3 tok/s | 8 tok, 1.89 s |

**Findings:**

- **Prompt reading slows as the document grows:** 87 → 58 tok/s at about
  23K tokens, because attention over the earlier tokens costs more.
- **Reusing saved work removes nearly the whole cost when the start of the
  prompt repeats:** 391 s → 1.9 s, about 200× for a 23K-token document.
  - **Repeats:** chat turns (each one appends), the same document asked
    again, and system prompts.
  - **Does not help:** a brand-new document pasted in, which still costs
    the full cold read.
  - So the Gate 1 requirement "a repeated document is not re-read" is met by
    llama-server's prompt cache. The cold rate is the open problem.
- **These are PC figures for the 20B.** The board with the 120B will be
  slower (estimated 15–49 tok/s cold, [market survey](../docs/reports/market-survey-2026-10.md)).

## Next steps

1. **Pin decode threads to the performance cores.** Use separate thread
   counts for prompt reading and decode.
2. **On the board:**
   - run `membw`;
   - pin threads to the 8 big and mid cores;
   - compare ik_llama.cpp and llama.cpp (KleidiAI) MXFP4 matrix-vector kernels.
3. **Write or tune the MXFP4 expert matrix-vector kernel for Armv9:**
   - SVE2 and int8 dot-product instructions;
   - prefetch distance;
   - large pages.
   - Target: decode bandwidth at 60% of peak or more.
