"""Deterministic, hand-checked tests for the MoE expert-cache replay."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simulator.expert_cache import hit_rates, pass_union_factors, read_trace


WORKSPACE = Path(__file__).resolve().parents[1]
# One layer, four experts, two routed per token. Access sequence:
# t0: 0 1 | t1: 0 2 | t2: 0 1 | t3: 3 0
ROWS = [(0, 0, (0, 1)), (1, 0, (0, 2)), (2, 0, (0, 1)), (3, 0, (3, 0))]


def rate(rows, policy, fraction=0.5, warmup=0.0, experts=4):
    (result,) = hit_rates(rows, experts, [fraction], [policy], warmup)
    return result["hits"], result["accesses"]


class PolicyTests(unittest.TestCase):
    def test_lru_by_hand(self):
        # Cache of 2: hits only on t1's 0 and t2's 0.
        self.assertEqual(rate(ROWS, "lru"), (2, 8))

    def test_lfu_keeps_the_frequent_expert(self):
        # Expert 0 is never evicted, so it also hits at t3.
        self.assertEqual(rate(ROWS, "lfu"), (3, 8))

    def test_optimal_is_an_upper_bound(self):
        self.assertEqual(rate(ROWS, "optimal"), (4, 8))
        for policy in ("lru", "lfu"):
            self.assertLessEqual(rate(ROWS, policy)[0], rate(ROWS, "optimal")[0])

    def test_static_pins_warmup_favourites_and_counts_only_after_warmup(self):
        # Warm-up = tokens 0-1: counts 0:2, 1:1, 2:1 -> pin {0, 1} (tie broken by id).
        self.assertEqual(rate(ROWS, "static", warmup=0.5), (3, 4))

    def test_warmup_tokens_fill_cache_but_are_not_counted(self):
        self.assertEqual(rate(ROWS, "lru", warmup=0.5), (1, 4))

    def test_full_and_empty_caches(self):
        # Everything cached: only the four first-ever accesses miss.
        self.assertEqual(rate(ROWS, "lru", fraction=1.0), (4, 8))
        self.assertEqual(rate(ROWS, "lru", fraction=0.0), (0, 8))

    def test_layers_have_separate_caches_and_are_summed(self):
        rows = ROWS + [(t, 1, experts) for t, _, experts in ROWS]
        self.assertEqual(rate(rows, "lru"), (4, 16))

    def test_invalid_inputs_are_rejected(self):
        bad = [
            dict(experts=3),  # expert id 3 out of range
            dict(warmup=1.0),
            dict(fraction=1.5),
        ]
        for kwargs in bad:
            with self.subTest(**kwargs), self.assertRaises(ValueError):
                rate(ROWS, "lru", **kwargs)
        with self.assertRaises(ValueError):
            hit_rates(ROWS, 4, [0.5], ["fifo"], 0)


class PassUnionTests(unittest.TestCase):
    def test_union_by_hand(self):
        # w=2: {0,1,2} and {0,1,3} -> 3 experts vs 2 per token; w=3: {0,1,2}, t3 dropped; w=4: all four.
        got = {u["window"]: (u["passes"], u["mean_union"], u["union_factor"])
               for u in pass_union_factors(ROWS, [1, 2, 3, 4])}
        self.assertEqual(got, {1: (4, 2.0, 1.0), 2: (2, 3.0, 1.5), 3: (1, 3.0, 1.5), 4: (1, 4.0, 2.0)})

    def test_layers_are_separate(self):
        rows = ROWS + [(t, 1, (5, 6)) for t in range(4)]
        (u,) = pass_union_factors(rows, [2])
        self.assertEqual((u["passes"], u["mean_union"], u["union_factor"]), (4, 2.5, 1.25))

    def test_invalid_windows(self):
        with self.assertRaises(ValueError):
            pass_union_factors(ROWS, [0])
        with self.assertRaises(ValueError):
            pass_union_factors(ROWS, [5])


class TraceFileTests(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_reads_rows(self):
        path = self.write("token,layer,experts\n0,0,3 1\n1,0,2 0\n")
        self.assertEqual(read_trace(path), [(0, 0, (3, 1)), (1, 0, (2, 0))])

    def test_rejects_malformed_traces(self):
        for text in ("a,b\n1,2\n", "token,layer,experts\n", "token,layer,experts\n0,0,1 1\n",
                     "token,layer,experts\n0,0,x\n", "token,layer,experts\n0,-1,1\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_trace(self.write(text))

    def test_cli_writes_json(self):
        trace = self.write("token,layer,experts\n0,0,0 1\n1,0,0 2\n2,0,0 1\n3,0,3 0\n")
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "out.json"
            completed = subprocess.run(
                [sys.executable, "-m", "simulator.expert_cache", str(trace), "--experts-per-layer", "4",
                 "--cache-fractions", "0.5", "--policies", "lru,optimal", "--warmup-fraction", "0",
                 "--json", str(output)],
                cwd=WORKSPACE, capture_output=True, text=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            document = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([r["hit_rate"] for r in document["results"]], [0.25, 0.5])


if __name__ == "__main__":
    unittest.main()
