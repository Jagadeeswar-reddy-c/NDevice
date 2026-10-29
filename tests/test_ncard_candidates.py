"""Deterministic checks for the NCARD candidate evaluation experiment."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from experiments.ncard_candidates import evaluate, required_cards
from simulator.ncard import Model


WORKSPACE = Path(__file__).resolve().parents[1]
# 10 GB of weights at 1 byte/param, 1 kB of KV per token.
MODEL = Model(total_params=10e9, active_params=10e9, bytes_per_param=1, layers=8,
              hidden=1000, activation_bytes=2, kv_bytes_per_token=1000)


def options(**overrides):
    values = dict(usable_fraction=1.0, context_tokens=0, max_cards=4, efficiency=0.5,
                  assumed_link_gbs=12.5, link_latency_us=5)
    values.update(overrides)
    return argparse.Namespace(**values)


def candidate(**overrides):
    values = dict(name="x", category="test", bandwidth_gbs=100, capacity_gb=10,
                  price_usd=1000, power_w=50, link_gbs=None)
    values.update(overrides)
    return values


class RequiredCardsTests(unittest.TestCase):
    def test_counts_weights_plus_kv_against_pooled_capacity(self):
        self.assertEqual(required_cards(MODEL, 10, 0, 4), 1)
        self.assertEqual(required_cards(MODEL, 10, 1_000_000, 4), 2)  # 10 GB + 1 GB KV
        self.assertEqual(required_cards(MODEL, 3, 0, 4), 4)
        self.assertIsNone(required_cards(MODEL, 2, 0, 4))


class EvaluateTests(unittest.TestCase):
    def test_single_card_uses_pool_bandwidth_and_efficiency(self):
        row = evaluate(candidate(), MODEL, options())
        self.assertEqual(row["cards"], 1)
        self.assertAlmostEqual(row["tokens_per_s"], 5.0)  # 10 GB / (100 GB/s x 0.5)
        self.assertEqual((row["total_price_usd"], row["total_power_w"]), (1000, 50))
        self.assertAlmostEqual(row["usd_per_token_s"], 200.0)
        self.assertEqual(row["flags"], [])

    def test_usable_fraction_can_force_a_second_card_and_assumed_nic(self):
        row = evaluate(candidate(), MODEL, options(usable_fraction=0.9))
        self.assertEqual(row["cards"], 2)
        self.assertEqual(row["total_price_usd"], 2000)
        self.assertIn("assumed add-in NIC", row["flags"])

    def test_sourced_link_is_not_flagged(self):
        row = evaluate(candidate(link_gbs=100), MODEL, options(usable_fraction=0.9))
        self.assertNotIn("assumed add-in NIC", row["flags"])

    def test_unknowns_are_skipped_or_flagged_never_guessed(self):
        self.assertIn("skipped", evaluate(candidate(bandwidth_gbs=None), MODEL, options()))
        self.assertIn("skipped", evaluate(candidate(capacity_gb=None), MODEL, options()))
        self.assertIn("skipped", evaluate(candidate(capacity_gb=1), MODEL, options()))
        row = evaluate(candidate(price_usd=None), MODEL, options())
        self.assertIsNone(row["total_price_usd"])
        self.assertIn("price unknown", row["flags"])


class CliTests(unittest.TestCase):
    def test_cli_report_is_deterministic_and_labelled(self):
        catalog = {"candidates": [candidate(name="fast", bandwidth_gbs=400, capacity_gb=128),
                                  candidate(name="unknown-bw", bandwidth_gbs=None)]}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            reports = []
            for name in ("a", "b"):
                completed = subprocess.run(
                    [sys.executable, "-m", "experiments.ncard_candidates",
                     "--catalog", str(directory / "catalog.json"), "--models", "dense-8b",
                     "--report", str(directory / f"{name}.md"), "--json", str(directory / f"{name}.json")],
                    cwd=WORKSPACE, capture_output=True, text=True, timeout=20)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                reports.append((directory / f"{name}.md").read_text(encoding="utf-8"))
            self.assertEqual(reports[0].replace("a.md", "").replace("a.json", ""),
                             reports[1].replace("b.md", "").replace("b.json", ""))
            self.assertIn("not hardware measurements", reports[0])
            self.assertIn("skipped: bandwidth or capacity unknown", reports[0])
            document = json.loads((directory / "a.json").read_text(encoding="utf-8"))
            self.assertEqual(document["results"]["dense-8b"][0]["cards"], 1)

    def test_cli_rejects_unknown_model(self):
        completed = subprocess.run([sys.executable, "-m", "experiments.ncard_candidates", "--models", "gpt-9"],
                                   cwd=WORKSPACE, capture_output=True, text=True, timeout=20)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("unknown model", completed.stderr)


if __name__ == "__main__":
    unittest.main()
