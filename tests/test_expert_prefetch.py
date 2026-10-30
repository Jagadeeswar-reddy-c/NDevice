"""Deterministic, hand-checked tests for expert prefetch prediction."""

import unittest

from simulator.expert_prefetch import evaluate

# Two layers, four experts, one routed per token, no cache (every access misses).
# Layer 0: 0 1 0 1; layer 1: 2 3 2 3. Tokens 0-1 are warm-up (0 -> 2, 1 -> 3).
ROWS = [(t, 0, (t % 2,)) for t in range(4)] + [(t, 1, (2 + t % 2,)) for t in range(4)]


def run(predictor, budget=1, ranked=None):
    (r,) = evaluate(ROWS, 4, 0.0, [budget], 1, [predictor], 0.5, ranked=ranked)
    return r["misses"], r["covered"], r["prefetched"]


class PrefetchTests(unittest.TestCase):
    def test_popular_by_hand(self):
        # Ties broken by id: expert 0 for layer 0 and 2 for layer 1; covers token 2 only.
        self.assertEqual(run("popular"), (4, 2, 4))

    def test_cross_layer_follows_the_warmup_transitions(self):
        # Layer 1 is predicted from layer 0 (0 -> 2, 1 -> 3); layer 0 falls back to popularity.
        self.assertEqual(run("cross-layer"), (4, 3, 4))

    def test_router_rankings_and_fallback(self):
        ranked = {(2, 1): (2, 3, 0, 1), (3, 1): (3, 2, 0, 1)}
        self.assertEqual(run("router", ranked=ranked), (4, 3, 4))
        with self.assertRaises(ValueError):
            evaluate(ROWS, 4, 0.0, [1], 1, ["router"], 0.5)

    def test_router_gated_fetches_only_uncached_top_predictions(self):
        # No cache: layer 1's top-1 prediction is fetched and correct; layer 0 falls back to
        # popularity (expert 0), right for token 2 only.
        ranked = {(2, 1): (2, 3, 0, 1), (3, 1): (3, 2, 0, 1)}
        self.assertEqual(run("router-gated", ranked=ranked), (4, 3, 4))
        # Full cache: everything predicted is already cached, so nothing is fetched.
        (r,) = evaluate(ROWS, 4, 1.0, [2], 1, ["router-gated"], 0.5, ranked=ranked)
        self.assertEqual((r["misses"], r["prefetched"]), (0, 0))

    def test_budget_zero_and_full(self):
        self.assertEqual(run("popular", budget=0), (4, 0, 0))
        self.assertEqual(run("random", budget=4), (4, 4, 16))

    def test_cached_experts_are_not_misses_and_extra_prefetches_are_waste(self):
        # A full cache: after warm-up nothing misses. Each layer has cached its two used experts,
        # so a budget of 2 fetches the two never-used ones: 2 x 2 tokens x 2 layers, all wasted.
        (r,) = evaluate(ROWS, 4, 1.0, [2], 1, ["popular"], 0.5)
        self.assertEqual((r["misses"], r["prefetched"], r["coverage"], r["waste"]), (0, 8, 0.0, 1.0))

    def test_invalid_inputs(self):
        for kwargs in [dict(lookahead=0), dict(budgets=[-1]), dict(predictors=["oracle"])]:
            args = dict(rows=ROWS, experts_per_layer=4, cache_fraction=0.0, budgets=[1])
            args.update(kwargs)
            with self.assertRaises(ValueError):
                evaluate(**args)


if __name__ == "__main__":
    unittest.main()
