# GPT-OSS-20B expert prefetch prediction (2026-10-30)

**Classification:**

- **Measured:** prediction accuracy on GPT-OSS-20B routing and hidden states,
  recorded on the host PC through llama.cpp.
- **Estimated:** NCARD tok/s, with `simulator.ncard`. The estimator now takes
  prefetch coverage and waste as inputs instead of assuming perfect
  prediction.

## Question

Flash offload is only fast if missed experts are read from the SSD before the
layer needs them. How many misses can be predicted in time, and how many
reads are wasted on wrong guesses?

## Method

1. **Recording.** `tools/llama_routing/ncard_routing` (new optional
   `PRED.csv` output) takes the residual stream entering each layer's FFN
   (`ffn_inp-l`). It normalizes that stream with layer l+d's post-attention
   norm, applies layer l+d's router (weights read from the GGUF) and ranks all
   32 experts.
   - Run: 20,000 tokens of the mixed corpus, 1,024-token chunks, d = 0–3.
   - Routing matches the earlier trace exactly.
   - Self-check: at d = 0 the predicted top-4 equals the real routing in all
     480,000 cases.
2. **Replay.** `simulator.expert_prefetch` replays the trace with a per-layer
   LRU DRAM cache and counts:
   - **Coverage:** the share of misses fetched early.
   - **Waste:** the share of fetched experts that were not used.
   - Warm-up is the first 20% of tokens.
3. **Cache sizes.** The device runs at hit rates of 0.80–0.84, so the gated
   runs use 37.5% and 43.75% of experts cached. Those give LRU hit rates of
   0.796 and 0.848 on this trace.

Reproduce:

```
ncard_routing gpt-oss-20b.gguf mixed.txt routing.csv 20000 1024 0 pred.csv 3
python -m simulator.expert_prefetch routing.csv --experts-per-layer 32 --cache-fraction 0.375 \
    --budgets 4,5,6,8 --lookaheads 1,2 --predictors router-gated --predictions pred.csv
```

## Results (measured)

**How well the router predicts the next layers' experts:** recall of the real
top-4.

| Layers ahead | 1 | 2 | 3 |
|---|---:|---:|---:|
| Top-4 recall | 0.837 | 0.758 | 0.699 |

**Fixed budget per layer** (50% cached, hit 0.889). Every layer fetches
`budget` uncached experts.

| Predictor, 1 layer ahead | Budget 1 coverage / waste | Budget 2 | Budget 4 |
|---|---|---|---|
| Random | 0.061 / 0.973 | 0.120 / 0.973 | 0.243 / 0.973 |
| Most popular | 0.092 / 0.959 | 0.179 / 0.960 | 0.345 / 0.962 |
| Routing history (cross-layer) | 0.147 / 0.935 | 0.271 / 0.940 | 0.445 / 0.950 |
| **Router on hidden state** | **0.570 / 0.746** | 0.741 / 0.835 | 0.833 / 0.907 |

Routing history alone is nearly useless. The hidden state is what makes
prediction work.

**Gated by the router** (fetch the router's top-b predictions only when not
already cached):

| Hit rate | Layers ahead | b = 4 coverage / waste | b = 5 | b = 6 | b = 8 |
|---|---:|---|---|---|---|
| 0.796 | 1 | **0.666 / 0.386** | 0.738 / 0.518 | 0.780 / 0.621 | 0.827 / 0.749 |
| 0.796 | 2 | 0.562 / 0.551 | 0.627 / 0.637 | 0.672 / 0.704 | 0.735 / 0.792 |
| 0.848 | 1 | **0.653 / 0.421** | 0.726 / 0.550 | 0.770 / 0.651 | 0.820 / 0.773 |
| 0.848 | 2 | 0.545 / 0.591 | 0.611 / 0.671 | 0.657 / 0.734 | 0.721 / 0.816 |

Raw results: [gptoss20b-prefetch.json](gptoss20b-prefetch.json) (fixed
budgets, all predictors) and
[gptoss20b-prefetch-gated.json](gptoss20b-prefetch-gated.json).

## Option A re-estimate (estimated)

Assumptions: O6N at 80–88 GB/s, 12 GB/s flash, efficiency 0.6, 8-bit KV.
Prefetch coverage and waste come from the matching gated run, 1 layer ahead,
b = 4. Waste per miss byte is 0.420 at hit 0.80 and 0.475 at hit 0.84.
Speculative decoding uses the measured 2.10 tokens per pass at a 1.874 read
factor. Values are decode tok/s at 256 / 64K tokens of context:

| | Hit 0.80 | Hit 0.84 |
|---|---|---|
| Prefetch (measured accuracy) | 16.5 / 9.0–9.4 | 17.7–19.0 / 9.4–10.2 |
| **Prefetch + speculative** | **18.5 / 12.9–13.2** | **19.8–21.4 / 13.5–14.6** |
| Same, perfect prediction (upper bound) | 26.3 / 16.2–16.8 | 25.1–27.6 / 15.7–17.2 |

Tiiny's reported figures (2P): 16.85 / 4.47.

**Fetching more guesses always lowered speed.** b = 5 already drops below
b = 4, and fixed budgets of 2 or more per layer are slower than no prefetch.
The SSD is the bottleneck, so a wrong guess costs as much as a miss.

## Findings

- **Option A stays ahead of Tiiny with measured prediction:** about 10–27%
  faster at short context and about 3× at 64K (estimates).
- **Use the router on the hidden state, fetch only uncached top-k
  predictions, one layer ahead.** Looking two layers ahead gives more time
  but lower accuracy, and costs about 2 tok/s.
- **Remaining gap to perfect prefetch:** about 7 tok/s at short context. Two
  ways to close it:
  - better predictors, for example a small learned predictor or a
    confidence threshold;
  - spare flash bandwidth.

## Limits

- **Model:** GPT-OSS-20B (32 experts per layer) stands in for the 120B (128
  experts per layer, 2026-10-30 config check). With more experts, a top-4
  guess may be less accurate.
- **Timing:** the estimator overlaps flash and DRAM reads over a whole token.
  One layer ahead leaves about 1/36 of a token's time:
  - about 1.4 ms per layer at 20 tok/s;
  - fetching one ≈13 MB 120B expert at 12 GB/s takes about 1.1 ms.
  - This fits only narrowly, and SSD latency spikes would push reads onto
    the critical path. It needs measurement on the board.
- **Speculative passes:** verification passes need several tokens' experts.
  Their prediction is not measured here.
- **Text:** the corpus is one small mixed-topic sample. Teacher-forced text
  stands in for generated text.
