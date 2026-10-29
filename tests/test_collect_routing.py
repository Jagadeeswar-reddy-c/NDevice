"""Checks for the routing collector's pure helpers (no torch needed)."""

from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from simulator.expert_cache import read_trace
from tools.collect_routing import moe_shape, write_trace


class CollectorHelperTests(unittest.TestCase):
    def test_written_trace_round_trips_through_the_replay_reader(self):
        rows = [(0, 0, [3, 1]), (0, 1, [0, 2]), (1, 0, [1, 2])]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "trace.csv"
            self.assertEqual(write_trace(path, rows), 3)
            self.assertEqual(read_trace(path), [(t, l, tuple(e)) for t, l, e in rows])

    def test_moe_shape_reads_common_config_names(self):
        self.assertEqual(moe_shape(SimpleNamespace(num_experts=64, num_experts_per_tok=8)), (64, 8))
        self.assertEqual(moe_shape(SimpleNamespace(num_local_experts=32, num_experts_per_tok=4)), (32, 4))
        with self.assertRaises(ValueError):
            moe_shape(SimpleNamespace(hidden_size=4096))


if __name__ == "__main__":
    unittest.main()
