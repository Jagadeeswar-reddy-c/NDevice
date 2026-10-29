"""Deterministic checks for the first-principles NCARD decode estimator."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simulator.ncard import Card, Link, Model, estimate


WORKSPACE = Path(__file__).resolve().parents[1]
# Round numbers so every expected value below can be checked by hand.
MODEL = Model(total_params=8e9, active_params=2e9, bytes_per_param=1, layers=4,
              hidden=1000, activation_bytes=2, kv_bytes_per_token=1000)
CARD = Card(weight_capacity_gb=8, weight_gbs=100, kv_capacity_gb=1, kv_gbs=50,
            efficiency=0.5, overlap_tiers=False)
LINK = Link(gbs=10, latency_us=5)


class EstimateTests(unittest.TestCase):
    def test_single_card_sums_weight_and_kv_tier_time(self):
        result = estimate(MODEL, CARD, LINK, 1, "tensor", 1000)
        # 2e9 B / 50e9 B/s + 1e6 B / 25e9 B/s
        self.assertAlmostEqual(result["memory_s"], 0.04 + 4e-5)
        self.assertEqual(result["comm_s"], 0)
        self.assertAlmostEqual(result["tokens_per_s"], 1 / 0.04004)
        self.assertTrue(result["fits"])

    def test_overlapped_tiers_take_the_slower_tier(self):
        card = Card(**{**CARD.__dict__, "overlap_tiers": True})
        self.assertAlmostEqual(estimate(MODEL, card, LINK, 1, "tensor", 1000)["memory_s"], 0.04)

    def test_tensor_parallel_divides_memory_and_adds_allreduce(self):
        result = estimate(MODEL, CARD, LINK, 2, "tensor", 1000)
        self.assertAlmostEqual(result["memory_s"], 0.02 + 2e-5)
        # 4 layers x 2 all-reduces x 2 steps x (5 us + 1000 B / 10 GB/s)
        self.assertAlmostEqual(result["comm_s"], 16 * (5e-6 + 1e-7))

    def test_pipeline_keeps_single_stream_memory_time_and_adds_hops(self):
        result = estimate(MODEL, CARD, LINK, 2, "pipeline", 1000)
        self.assertAlmostEqual(result["memory_s"], 0.04004)
        self.assertAlmostEqual(result["comm_s"], 5e-6 + 2e-7)

    def test_capacity_check_splits_weights_and_kv_across_cards(self):
        self.assertFalse(estimate(MODEL, CARD, LINK, 1, "tensor", 2_000_000)["fits"])  # 2 GB KV
        self.assertTrue(estimate(MODEL, CARD, LINK, 2, "tensor", 2_000_000)["fits"])
        small = Card(**{**CARD.__dict__, "weight_capacity_gb": 4})
        self.assertFalse(estimate(MODEL, small, LINK, 1, "tensor", 0)["fits"])
        self.assertTrue(estimate(MODEL, small, LINK, 2, "tensor", 0)["fits"])

    def test_latency_dominated_link_can_make_tensor_parallel_slower(self):
        # TCP-class 300 us latency, 36 layers: 72 all-reduces x 14 steps ~ 0.3 s/token.
        deep = Model(**{**MODEL.__dict__, "layers": 36})
        slow = Link(gbs=10, latency_us=300)
        one = estimate(deep, CARD, slow, 1, "tensor", 0)["tokens_per_s"]
        eight = estimate(deep, CARD, slow, 8, "tensor", 0)["tokens_per_s"]
        self.assertLess(eight, one)

    def test_invalid_inputs_are_rejected(self):
        bad = [
            (MODEL, CARD, LINK, 0, "tensor"),
            (MODEL, CARD, LINK, 2, "ring"),
            (Model(**{**MODEL.__dict__, "active_params": 9e9}), CARD, LINK, 1, "tensor"),
            (MODEL, Card(**{**CARD.__dict__, "efficiency": 0}), LINK, 1, "tensor"),
            (MODEL, CARD, Link(gbs=0, latency_us=5), 2, "tensor"),
            (MODEL, CARD, LINK, 5, "pipeline"),  # more cards than layers
        ]
        for model, card, link, cards, mode in bad:
            with self.subTest(cards=cards, mode=mode), self.assertRaises(ValueError):
                estimate(model, card, link, cards, mode, 0)


class CliTests(unittest.TestCase):
    def test_cli_writes_labelled_deterministic_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            outputs = []
            for name in ("a.json", "b.json"):
                path = Path(temporary) / name
                completed = subprocess.run(
                    [sys.executable, "-m", "simulator.ncard", "--card-counts", "1,4",
                     "--context-tokens", "256", "--json", str(path)],
                    cwd=WORKSPACE, capture_output=True, text=True, timeout=20)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertIn("illustrative", completed.stdout)
                outputs.append(path.read_bytes())
            self.assertEqual(outputs[0], outputs[1])
            document = json.loads(outputs[0])
            self.assertEqual(document["classification"],
                             "illustrative first-principles estimate; not hardware measurements")
            self.assertEqual([r["cards"] for r in document["results"]], [1, 4])

    def test_cli_rejects_invalid_assumptions(self):
        completed = subprocess.run([sys.executable, "-m", "simulator.ncard", "--efficiency", "2"],
                                   cwd=WORKSPACE, capture_output=True, text=True, timeout=20)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("efficiency", completed.stderr)


if __name__ == "__main__":
    unittest.main()
