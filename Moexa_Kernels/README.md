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

## Next steps

1. **Measure llama.cpp's real decode bandwidth on the PC.** Use GPT-OSS-20B,
   with bytes read per token divided by time per token, and compare it with
   this ceiling.
2. **On the board:**
   - run `membw`;
   - pin threads to the 8 big and mid cores;
   - compare ik_llama.cpp and llama.cpp (KleidiAI) MXFP4 matrix-vector kernels.
3. **Write or tune the MXFP4 expert matrix-vector kernel for Armv9:**
   - SVE2 and int8 dot-product instructions;
   - prefetch distance;
   - large pages.
   - Target: decode bandwidth at 60% of peak or more.
