"""Deterministic tests for the speculative-decoding acceptance parser."""

import unittest

from tools.spec_bench import combine, parse_summary, pass_stats

LOG = """encoded   83 tokens in    1.741 seconds
I n_draft   = 3
I n_predict = 132
I n_drafted = 132
I n_accept  = 88
I accept    = 66.667%
"""


class SpecBenchTests(unittest.TestCase):
    def test_parse_summary(self):
        self.assertEqual(parse_summary(LOG), dict(n_predict=132, n_drafted=132, n_accept=88))
        with self.assertRaises(ValueError):
            parse_summary("no summary here")

    def test_pass_stats_by_hand(self):
        # 132 tokens, 88 accepted drafts -> 44 passes of 3 tokens each.
        stats = pass_stats(132, 132, 88)
        self.assertEqual(stats["passes"], 44)
        self.assertAlmostEqual(stats["accept_rate"], 2 / 3)
        self.assertAlmostEqual(stats["tokens_per_pass"], 3.0)
        self.assertEqual(pass_stats(10, 0, 0)["tokens_per_pass"], 1.0)

    def test_invalid_counts(self):
        for args in [(0, 0, 0), (10, 5, 6), (10, 20, 10)]:
            with self.assertRaises(ValueError):
                pass_stats(*args)

    def test_combine_pools_counts(self):
        runs = [dict(n_predict=132, n_drafted=132, n_accept=88), dict(n_predict=20, n_drafted=20, n_accept=0)]
        pooled = combine(runs)
        self.assertEqual((pooled["n_predict"], pooled["n_accept"], pooled["passes"]), (152, 88, 64))
        self.assertAlmostEqual(pooled["tokens_per_pass"], 152 / 64)


if __name__ == "__main__":
    unittest.main()
