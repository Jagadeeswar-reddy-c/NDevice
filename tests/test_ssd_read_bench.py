"""Checks for the SSD benchmark's pure helpers (no disk I/O)."""

import unittest

from tools.ssd_read_bench import ALIGN, MB, offsets, summarize


class OffsetTests(unittest.TestCase):
    def test_offsets_are_deterministic_aligned_and_in_range(self):
        first = offsets(64 * MB, 4 * MB, 100, seed=3)
        self.assertEqual(first, offsets(64 * MB, 4 * MB, 100, seed=3))
        self.assertNotEqual(first, offsets(64 * MB, 4 * MB, 100, seed=4))
        for off in first:
            self.assertEqual(off % (4 * MB), 0)
            self.assertLessEqual(off + 4 * MB, 64 * MB)

    def test_invalid_blocks_are_rejected(self):
        for file_bytes, block in ((64 * MB, ALIGN + 1), (64 * MB, 0), (MB, 4 * MB)):
            with self.subTest(block=block), self.assertRaises(ValueError):
                offsets(file_bytes, block, 1, seed=1)


class SummaryTests(unittest.TestCase):
    def test_throughput_and_percentiles(self):
        # 4 reads of 1 MiB in 0.002 s wall time.
        r = summarize(MB, 2, [0.001, 0.002, 0.003, 0.004], 0.002)
        self.assertAlmostEqual(r["gb_per_s"], 4 * MB / 0.002 / 1e9)
        self.assertAlmostEqual(r["latency_ms_p50"], 3.0)
        self.assertAlmostEqual(r["latency_ms_p99"], 4.0)
        self.assertAlmostEqual(r["latency_ms_mean"], 2.5)

    def test_empty_runs_are_rejected(self):
        with self.assertRaises(ValueError):
            summarize(MB, 1, [], 1.0)


if __name__ == "__main__":
    unittest.main()
