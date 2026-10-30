"""Measure how well expert misses can be predicted for SSD prefetch (ADR 0014).

The estimator's `--overlap-flash` assumes flash reads for missed experts run
fully in parallel with DRAM reads. That only works if the device knows which
experts a layer will need before it gets there. This replays a token,layer,
experts trace (see simulator.expert_cache) with a per-layer LRU DRAM cache and,
for every (token, layer), lets a predictor choose `budget` experts that are
*not* cached to read from flash early. Predictions made while processing
layer l for layer l + lookahead may only use information available then:
experts routed at layers <= l for the current token, and anything from earlier
tokens.

Predictors (scores learned on the warm-up part of the trace only):

* popular: the most used experts of the target layer (a static baseline).
* cross-layer: experts that most often followed the current token's experts at
  layer l, at layer l + lookahead (a transition count table).
* random: a uniformly random choice among uncached experts (seeded baseline).
* router: rankings from a prediction file (--predictions; written by
  tools/llama_routing/ncard_routing with PRED.csv): layer l + lookahead's router
  applied to the hidden state entering layer l's FFN. Layers without a
  prediction (l < lookahead) fall back to popularity.
* router-gated: the router's top `budget` predictions, but only those not
  already cached are fetched. Fetches vary per layer (often zero), so waste
  stays low; `budget` = top-k reproduces the predicted routing.

Metrics, counted after warm-up:

* coverage: share of DRAM misses that were prefetched in time.
* waste: share of prefetched experts that the layer did not use; each one costs
  a flash read for nothing.

Outputs are measurements of the given trace only, not of any device.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

from simulator.expert_cache import read_trace

PREDICTORS = ("popular", "cross-layer", "random", "router", "router-gated")


def read_predictions(path: Path, lookahead: int) -> dict[tuple[int, int], tuple[int, ...]]:
    """(token, target layer) -> experts ranked best first, for one lookahead."""
    import csv
    ranked = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if int(row["lookahead"]) == lookahead:
                ranked[(int(row["token"]), int(row["layer"]))] = tuple(int(e) for e in row["ranked"].split())
    if not ranked:
        raise ValueError(f"no predictions with lookahead {lookahead}")
    return ranked


def _tables(rows, warmup_tokens: int, lookahead: int):
    """Warm-up statistics: per-layer popularity and layer -> layer+lookahead transitions."""
    by_token: dict[int, dict[int, tuple[int, ...]]] = defaultdict(dict)
    for token, layer, experts in rows:
        by_token[token][layer] = experts
    popular: dict[int, Counter] = defaultdict(Counter)
    trans: dict[tuple[int, int], Counter] = defaultdict(Counter)  # (layer, expert) -> experts at layer+lookahead
    for token, layers in by_token.items():
        if token >= warmup_tokens:
            continue
        for layer, experts in layers.items():
            popular[layer].update(experts)
            target = layers.get(layer + lookahead)
            if target:
                for e in experts:
                    trans[(layer, e)].update(target)
    return by_token, popular, trans


def evaluate(rows, experts_per_layer: int, cache_fraction: float, budgets: list[int],
             lookahead: int = 1, predictors: list[str] | None = None, warmup_fraction: float = 0.2,
             seed: int = 0, ranked: dict | None = None) -> list[dict]:
    predictors = list(predictors or [p for p in PREDICTORS if not p.startswith("router") or ranked is not None])
    if any(p not in PREDICTORS for p in predictors):
        raise ValueError(f"predictors must be among {', '.join(PREDICTORS)}")
    if any(p.startswith("router") for p in predictors) and ranked is None:
        raise ValueError("the router predictor needs predictions")
    if lookahead < 1 or any(b < 0 for b in budgets) or not 0 <= cache_fraction <= 1:
        raise ValueError("need lookahead >= 1, budgets >= 0 and cache fraction in [0, 1]")
    if not 0 <= warmup_fraction < 1:
        raise ValueError("warmup fraction must be in [0, 1)")
    tokens = sorted({t for t, _, _ in rows})
    warmup_tokens = tokens[int(len(tokens) * warmup_fraction)] if warmup_fraction else tokens[0]
    by_token, popular, trans = _tables(rows, warmup_tokens, lookahead)
    capacity = round(cache_fraction * experts_per_layer)
    results = []
    for predictor in predictors:
        for budget in budgets:
            rng = random.Random(seed)
            caches: dict[int, OrderedDict] = defaultdict(OrderedDict)
            misses = covered = fetched = 0
            for token in tokens:
                layers = by_token[token]
                for layer in sorted(layers):
                    experts = layers[layer]
                    cache = caches[layer]
                    source = layers.get(layer - lookahead)
                    uncached = [e for e in range(experts_per_layer) if e not in cache]
                    if predictor == "router-gated":
                        order = ranked.get((token, layer))
                        if order is None:  # no prediction: fall back to the most popular experts
                            pop = popular.get(layer, Counter())
                            order = sorted(range(experts_per_layer), key=lambda e: (-pop[e], e))
                        chosen = {e for e in order[:budget] if e not in cache}
                    elif predictor == "random":
                        chosen = set(rng.sample(uncached, min(budget, len(uncached))))
                    else:
                        score: Counter = Counter()
                        if predictor == "router":
                            order = ranked.get((token, layer), ())
                            # Higher score = ranked earlier.
                            score = Counter({e: len(order) - i for i, e in enumerate(order)})
                        elif predictor == "cross-layer" and source:
                            for e in source:
                                score.update(trans.get((layer - lookahead, e), {}))
                        pop = popular.get(layer, Counter())
                        # Primary score, then popularity, then id, for a deterministic ranking.
                        candidates = sorted(uncached, key=lambda e: (-score[e], -pop[e], e))
                        chosen = set(candidates[:budget])
                    counted = token >= warmup_tokens
                    for e in experts:
                        if e in cache:
                            cache.move_to_end(e)
                            continue
                        if counted:
                            misses += 1
                            covered += e in chosen
                        if capacity:
                            if len(cache) >= capacity:
                                cache.popitem(last=False)
                            cache[e] = True
                    if counted:
                        fetched += len(chosen)
            results.append(dict(predictor=predictor, budget=budget, lookahead=lookahead,
                                cache_fraction=cache_fraction, capacity_per_layer=capacity,
                                misses=misses, covered=covered, prefetched=fetched,
                                coverage=covered / misses if misses else 0.0,
                                waste=(fetched - covered) / fetched if fetched else 0.0))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--experts-per-layer", type=int, required=True)
    parser.add_argument("--cache-fraction", type=float, default=0.5)
    parser.add_argument("--budgets", type=lambda t: [int(x) for x in t.split(",")], default=[1, 2, 4, 8])
    parser.add_argument("--lookaheads", type=lambda t: [int(x) for x in t.split(",")], default=[1, 2])
    parser.add_argument("--predictors", default=",".join(PREDICTORS))
    parser.add_argument("--warmup-fraction", type=float, default=0.2)
    parser.add_argument("--predictions", type=Path, help="router prediction CSV (enables the router predictor)")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    predictors = args.predictors.split(",")
    if not args.predictions:
        predictors = [p for p in predictors if not p.startswith("router")]
    try:
        rows = read_trace(args.trace)
        results = [r for d in args.lookaheads
                   for r in evaluate(rows, args.experts_per_layer, args.cache_fraction, args.budgets, d,
                                     predictors, args.warmup_fraction,
                                     ranked=read_predictions(args.predictions, d) if args.predictions else None)]
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("measured on the given routing trace; not a device measurement")
    print(f"{'lookahead':>9} {'predictor':>12} {'budget':>6} {'coverage':>9} {'waste':>6}")
    for r in results:
        print(f"{r['lookahead']:>9} {r['predictor']:>12} {r['budget']:>6} {r['coverage']:>9.3f} {r['waste']:>6.3f}")
    if args.json:
        args.json.write_text(json.dumps(dict(trace=str(args.trace), experts_per_layer=args.experts_per_layer,
                                             warmup_fraction=args.warmup_fraction, results=results),
                                        indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
