"""Replay MoE expert-routing traces through DRAM cache policies (ADR 0014).

Answers the v1 gating question: how often is a needed expert already in DRAM?
The resulting hit rate feeds `simulator.ncard --dram-hit-rate`.

Trace CSV columns: token,layer,experts. `experts` is a space-separated list of
expert ids routed for that token at that layer, for example "3 17 42 60".
Each layer has its own cache holding `capacity` experts. All experts in a layer
are assumed to be the same size, so access hit rate equals byte hit rate.

The trace is split: the first --warmup-fraction of tokens warms the caches (and
profiles the static policy) without being counted; hit rates are measured on
the rest. Policies:

* lru: evict the least recently used expert.
* lfu: evict the least frequently used expert (ties: least recent).
* static: pin the experts most used during warm-up; never change them.
* optimal: Belady's MIN, which evicts the expert needed furthest in the
  future. It needs the future, so it is an upper bound, not a real policy.

--pass-windows also reports the pass union factor: a speculative verification
pass over w consecutive tokens needs the union of their experts in each layer.
The factor is that union's mean size divided by one token's expert count; it
bounds `simulator.ncard --pass-read-factor` from above, because attention and
other shared weights are read once per pass regardless of w.

Outputs are measurements of the given trace only, not of any device.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

POLICIES = ("lru", "lfu", "static", "optimal")


def read_trace(path: Path) -> list[tuple[int, int, tuple[int, ...]]]:
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or not {"token", "layer", "experts"} <= set(reader.fieldnames):
            raise ValueError("trace needs columns token,layer,experts")
        for line, row in enumerate(reader, start=2):
            try:
                experts = tuple(int(item) for item in row["experts"].split())
                record = (int(row["token"]), int(row["layer"]), experts)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"line {line}: malformed row") from exc
            if not experts or record[0] < 0 or record[1] < 0 or min(experts) < 0:
                raise ValueError(f"line {line}: token, layer and expert ids must be >= 0")
            if len(set(experts)) != len(experts):
                raise ValueError(f"line {line}: duplicate expert id")
            rows.append(record)
    if not rows:
        raise ValueError("trace is empty")
    return rows


def per_layer_requests(rows) -> dict[int, list[tuple[int, tuple[int, ...]]]]:
    """Group (token, experts) by layer, in token order."""
    layers: dict[int, list[tuple[int, tuple[int, ...]]]] = defaultdict(list)
    for token, layer, experts in sorted(rows):
        layers[layer].append((token, experts))
    return dict(layers)


def _replay(requests, capacity: int, policy: str, warmup_tokens: int) -> tuple[int, int]:
    """Return (hits, accesses) counted on tokens >= warmup_tokens for one layer."""
    # Flatten to a sequence of (token, expert); experts of one token are needed together.
    sequence = [(token, expert) for token, experts in requests for expert in experts]
    hits = accesses = 0
    if policy == "static":
        warm = Counter(expert for token, expert in sequence if token < warmup_tokens)
        # Most used first; ties broken by the smaller id for determinism.
        pinned = {e for e, _ in sorted(warm.items(), key=lambda item: (-item[1], item[0]))[:capacity]}
        for token, expert in sequence:
            if token >= warmup_tokens:
                accesses += 1
                hits += expert in pinned
        return hits, accesses

    if policy == "optimal":
        next_use = [0] * len(sequence)
        seen: dict[int, int] = {}
        for index in range(len(sequence) - 1, -1, -1):
            expert = sequence[index][1]
            next_use[index] = seen.get(expert, len(sequence))
            seen[expert] = index
    cache: OrderedDict[int, int] = OrderedDict()  # expert -> next use (optimal) or unused
    counts: Counter[int] = Counter()
    for index, (token, expert) in enumerate(sequence):
        counted = token >= warmup_tokens
        accesses += counted
        counts[expert] += 1
        if expert in cache:
            hits += counted
            cache.move_to_end(expert)
            if policy == "optimal":
                cache[expert] = next_use[index]
            continue
        if capacity == 0:
            continue
        if len(cache) >= capacity:
            if policy == "lru":
                cache.popitem(last=False)
            elif policy == "lfu":
                # Least frequent; among equals, the least recently used (earliest in order).
                victim = min(cache, key=lambda e: counts[e])
                del cache[victim]
            else:  # optimal: evict the expert whose next use is furthest away
                victim = max(cache, key=lambda e: cache[e])
                if cache[victim] < next_use[index]:
                    continue  # bypass: this expert is needed later than everything cached
                del cache[victim]
        cache[expert] = next_use[index] if policy == "optimal" else 0
    return hits, accesses


def hit_rates(rows, experts_per_layer: int, fractions: list[float], policies: list[str],
              warmup_fraction: float) -> list[dict]:
    if experts_per_layer < 1:
        raise ValueError("experts per layer must be >= 1")
    if not 0 <= warmup_fraction < 1:
        raise ValueError("warmup fraction must be in [0, 1)")
    if any(not 0 <= f <= 1 for f in fractions):
        raise ValueError("cache fractions must be in [0, 1]")
    if any(p not in POLICIES for p in policies):
        raise ValueError(f"policies must be among {', '.join(POLICIES)}")
    if max(e for _, _, experts in rows for e in experts) >= experts_per_layer:
        raise ValueError("trace has an expert id >= experts per layer")
    tokens = sorted({token for token, _, _ in rows})
    warmup_tokens = tokens[int(len(tokens) * warmup_fraction)] if warmup_fraction else tokens[0]
    layers = per_layer_requests(rows)
    results = []
    for fraction in fractions:
        capacity = round(fraction * experts_per_layer)
        for policy in policies:
            hits = accesses = 0
            for requests in layers.values():
                h, a = _replay(requests, capacity, policy, warmup_tokens)
                hits += h
                accesses += a
            if accesses == 0:
                raise ValueError("no accesses after warm-up; lower --warmup-fraction")
            results.append(dict(cache_fraction=fraction, capacity_per_layer=capacity,
                                policy=policy, hits=hits, accesses=accesses,
                                hit_rate=hits / accesses))
    return results


def pass_union_factors(rows, windows: list[int]) -> list[dict]:
    """Mean experts per layer needed by a pass over `w` consecutive tokens, relative to one token.

    Each layer's token sequence is cut into non-overlapping windows of w tokens;
    a trailing partial window is dropped.
    """
    if any(w < 1 for w in windows):
        raise ValueError("pass windows must be >= 1")
    layers = per_layer_requests(rows)
    results = []
    for w in windows:
        union = single = passes = 0
        for requests in layers.values():
            for start in range(0, len(requests) - w + 1, w):
                window = requests[start:start + w]
                union += len({e for _, experts in window for e in experts})
                single += sum(len(experts) for _, experts in window) / w
                passes += 1
        if passes == 0:
            raise ValueError(f"trace too short for a pass window of {w}")
        results.append(dict(window=w, passes=passes, mean_union=union / passes,
                            union_factor=union / single))
    return results


def _fractions(text: str) -> list[float]:
    try:
        return [float(item) for item in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected comma-separated numbers") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--experts-per-layer", type=int, required=True)
    parser.add_argument("--cache-fractions", type=_fractions, default=[0.25, 0.5, 0.75, 0.9])
    parser.add_argument("--policies", default=",".join(POLICIES))
    parser.add_argument("--warmup-fraction", type=float, default=0.2)
    parser.add_argument("--pass-windows", type=lambda t: [int(x) for x in t.split(",")], default=[],
                        help="comma-separated verification pass sizes, for example 1,2,4,8")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    try:
        rows = read_trace(args.trace)
        results = hit_rates(rows, args.experts_per_layer, args.cache_fractions,
                            args.policies.split(","), args.warmup_fraction)
        unions = pass_union_factors(rows, args.pass_windows)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("measured on the given routing trace; not a device measurement")
    print(f"{'cached':>7} {'per layer':>9} {'policy':>8} {'hit rate':>9}")
    for r in results:
        print(f"{r['cache_fraction']:>7.2f} {r['capacity_per_layer']:>9} {r['policy']:>8} "
              f"{r['hit_rate']:>9.3f}")
    if unions:
        print(f"{'pass window':>11} {'mean experts':>12} {'union factor':>12}")
        for u in unions:
            print(f"{u['window']:>11} {u['mean_union']:>12.2f} {u['union_factor']:>12.3f}")
    if args.json:
        document = dict(trace=str(args.trace), experts_per_layer=args.experts_per_layer,
                        warmup_fraction=args.warmup_fraction, results=results)
        if unions:
            document["pass_unions"] = unions
        args.json.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
