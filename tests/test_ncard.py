"""Deterministic checks for the first-principles NCARD decode estimator."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simulator.ncard import Card, Link, Model, estimate, prefill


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
        # One 2000 B activation hop forward plus one 4 B token hop back.
        self.assertAlmostEqual(result["comm_s"], (5e-6 + 2e-7) + (5e-6 + 4e-10))

    def test_chain_pipeline_returns_the_token_over_every_link(self):
        ring = estimate(MODEL, CARD, LINK, 4, "pipeline", 0, "ring")
        chain = estimate(MODEL, CARD, LINK, 4, "pipeline", 0, "chain")
        self.assertAlmostEqual(ring["comm_s"], 3 * (5e-6 + 2e-7) + 1 * (5e-6 + 4e-10))
        self.assertAlmostEqual(chain["comm_s"], 3 * (5e-6 + 2e-7) + 3 * (5e-6 + 4e-10))
        self.assertEqual(chain["topology"], "chain")

    def test_chain_allreduce_moves_the_whole_vector_each_step(self):
        ring = estimate(MODEL, CARD, LINK, 4, "tensor", 0, "ring")
        chain = estimate(MODEL, CARD, LINK, 4, "tensor", 0, "chain")
        # 4 layers x 2 all-reduces x 2(4-1) steps; ring step 500 B, chain step 2000 B.
        self.assertAlmostEqual(ring["comm_s"], 48 * (5e-6 + 5e-8))
        self.assertAlmostEqual(chain["comm_s"], 48 * (5e-6 + 2e-7))
        self.assertEqual(ring["memory_s"], chain["memory_s"])

    def test_two_card_ring_and_chain_are_identical(self):
        for mode in ("pipeline", "tensor"):
            with self.subTest(mode=mode):
                ring = estimate(MODEL, CARD, LINK, 2, mode, 1000, "ring")
                chain = estimate(MODEL, CARD, LINK, 2, mode, 1000, "chain")
                self.assertAlmostEqual(ring["token_s"], chain["token_s"])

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
        with self.assertRaises(ValueError):
            estimate(MODEL, CARD, LINK, 2, "tensor", 0, "star")


class FlashOffloadTests(unittest.TestCase):
    def offload(self, hit, flash_gbs=5, capacity=4):
        return Card(weight_capacity_gb=capacity, weight_gbs=100, kv_capacity_gb=1, kv_gbs=50,
                    efficiency=0.5, overlap_tiers=False, dram_hit_rate=hit, flash_gbs=flash_gbs)

    def test_misses_are_read_from_flash(self):
        # 2 GB active: 90% from DRAM at 50 GB/s, 10% from flash at 5 GB/s.
        result = estimate(MODEL, self.offload(0.9), LINK, 1, "tensor", 0)
        self.assertAlmostEqual(result["memory_s"], 1.8e9 / 50e9 + 0.2e9 / 5e9)

    def test_full_hit_rate_matches_no_offload(self):
        plain = estimate(MODEL, CARD, LINK, 1, "tensor", 1000)
        full = estimate(MODEL, Card(**{**CARD.__dict__, "dram_hit_rate": 1.0, "flash_gbs": 5}),
                        LINK, 1, "tensor", 1000)
        self.assertEqual(plain["token_s"], full["token_s"])
        self.assertEqual(full["weights_on_flash_gb"], 0)

    def test_offload_lets_weights_exceed_dram_and_reports_the_flash_share(self):
        result = estimate(MODEL, self.offload(0.9), LINK, 1, "tensor", 0)
        self.assertTrue(result["fits"])  # 8 GB of weights, 4 GB DRAM budget
        self.assertAlmostEqual(result["weights_on_flash_gb"], 4)
        self.assertFalse(estimate(MODEL, self.offload(1.0, capacity=4), LINK, 1, "tensor", 0)["fits"])

    def test_lower_hit_rate_or_slower_flash_is_slower(self):
        def speed(hit, flash):
            return estimate(MODEL, self.offload(hit, flash), LINK, 1, "tensor", 0)["tokens_per_s"]
        self.assertGreater(speed(0.95, 5), speed(0.8, 5))
        self.assertGreater(speed(0.8, 20), speed(0.8, 5))

    def test_prefetch_overlaps_flash_with_dram(self):
        card = Card(**{**self.offload(0.9).__dict__, "overlap_flash": True})
        result = estimate(MODEL, card, LINK, 1, "tensor", 0)
        self.assertAlmostEqual(result["memory_s"], max(1.8e9 / 50e9, 0.2e9 / 5e9))

    def test_imperfect_prefetch_reads_unpredicted_misses_afterwards(self):
        # DRAM 36 ms, flash 40 ms. Half predicted plus 0.5 wasted: max(36, 40) + 20 ms.
        card = Card(**{**self.offload(0.9).__dict__, "overlap_flash": True,
                       "prefetch_coverage": 0.5, "prefetch_waste": 0.5})
        result = estimate(MODEL, card, LINK, 1, "tensor", 0)
        self.assertAlmostEqual(result["memory_s"], 0.040 + 0.020)
        # No coverage and no waste is the same as no prefetch.
        none = Card(**{**card.__dict__, "prefetch_coverage": 0.0, "prefetch_waste": 0.0})
        self.assertAlmostEqual(estimate(MODEL, none, LINK, 1, "tensor", 0)["memory_s"], 0.036 + 0.040)
        with self.assertRaises(ValueError):
            estimate(MODEL, Card(**{**card.__dict__, "prefetch_coverage": 1.5}), LINK, 1, "tensor", 0)

    def test_speculative_pass_yields_several_tokens_but_reads_more_experts(self):
        # 3 tokens per pass, each pass reads 1.5x the single-token weights: 2x speed-up.
        card = Card(**{**CARD.__dict__, "tokens_per_pass": 3, "pass_read_factor": 1.5})
        base = estimate(MODEL, CARD, LINK, 1, "tensor", 0)
        spec = estimate(MODEL, card, LINK, 1, "tensor", 0)
        self.assertAlmostEqual(spec["memory_s"], 1.5 * base["memory_s"])
        self.assertAlmostEqual(spec["tokens_per_s"], 2 * base["tokens_per_s"])

    def test_invalid_offload_inputs_are_rejected(self):
        for hit, flash in ((1.5, 5), (-0.1, 5), (0.9, 0)):
            with self.subTest(hit=hit, flash=flash), self.assertRaises(ValueError):
                estimate(MODEL, self.offload(hit, flash), LINK, 1, "tensor", 0)
        for field, value in (("tokens_per_pass", 0.5), ("pass_read_factor", 0.9)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                estimate(MODEL, Card(**{**CARD.__dict__, field: value}), LINK, 1, "tensor", 0)


class PrefillTests(unittest.TestCase):
    # 10 peak TFLOPS at 50% = 5e12 FLOP/s; 1000-token prompt = 2 x 2e9 x 1000 = 4e12 FLOPs.
    def run_prefill(self, cards, mode="tensor", topology="ring"):
        return prefill(MODEL, CARD, LINK, cards, mode, 1000, 10, 0.5, topology)

    def test_single_card_is_compute_or_weight_read_bound(self):
        result = self.run_prefill(1)
        self.assertAlmostEqual(result["compute_s"], 0.8)
        self.assertAlmostEqual(result["memory_s"], 0.16)  # 8 GB / 50 GB/s
        self.assertAlmostEqual(result["prefill_s"], 0.8)
        self.assertEqual(result["comm_s"], 0)

    def test_tensor_prefill_moves_the_whole_prompt_activation(self):
        # Activation = 1000 tokens x 1000 x 2 B = 2 MB per all-reduce.
        ring = self.run_prefill(2)
        self.assertAlmostEqual(ring["compute_s"], 0.4)
        self.assertAlmostEqual(ring["comm_s"], 16 * (5e-6 + 1e6 / 10e9))
        chain = self.run_prefill(4, topology="chain")
        self.assertAlmostEqual(chain["comm_s"], 48 * (5e-6 + 2e6 / 10e9))
        self.assertAlmostEqual(chain["prefill_s"], 0.2 + 48 * (5e-6 + 2e-4))

    def test_pipeline_prefill_is_not_split_but_sends_one_activation_per_hop(self):
        result = self.run_prefill(2, mode="pipeline")
        self.assertAlmostEqual(result["compute_s"], 0.8)
        self.assertAlmostEqual(result["comm_s"], (5e-6 + 2e-4) + (5e-6 + 4e-10))

    def test_faster_link_shortens_tensor_prefill(self):
        slow = prefill(MODEL, CARD, Link(gbs=1, latency_us=5), 4, "tensor", 1000, 10, 0.5, "chain")
        fast = prefill(MODEL, CARD, Link(gbs=30, latency_us=5), 4, "tensor", 1000, 10, 0.5, "chain")
        self.assertLess(fast["prefill_s"], slow["prefill_s"])

    def test_invalid_prefill_inputs_are_rejected(self):
        for args in ((0, 10, 0.5), (1000, 0, 0.5), (1000, 10, 1.5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                prefill(MODEL, CARD, LINK, 2, "tensor", *args)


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
