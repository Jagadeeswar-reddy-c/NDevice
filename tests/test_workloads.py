import math
import tempfile
import unittest
from pathlib import Path

from simulator.memory_sim import Request
from simulator.workloads import generate_workload, load_trace


class WorkloadTests(unittest.TestCase):
    def load_csv(self, contents, **kwargs):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.csv"
            path.write_text(contents, encoding="utf-8")
            return load_trace(path, **kwargs)

    def test_seed_is_reproducible_and_changes_random_workload(self):
        first = generate_workload(seed=17)
        self.assertEqual(first, generate_workload(seed=17))
        self.assertNotEqual(first, generate_workload(seed=18))

    def test_line_bounds_sizes_and_arrivals(self):
        for locality in ("uniform", "sequential", "hotspot"):
            with self.subTest(locality=locality):
                workload = generate_workload(
                    requests=200, locality=locality, working_set_bytes=640,
                    line_bytes=64, arrival_gap_ns=7,
                )
                self.assertEqual([r.arrival_ns for r in workload], list(range(0, 1400, 7)))
                self.assertTrue(all(r.address % 64 == 0 for r in workload))
                self.assertTrue(all(0 <= r.address <= 576 for r in workload))
                self.assertTrue(all(r.size_bytes == 64 for r in workload))

    def test_write_mix_extremes(self):
        self.assertFalse(any(r.write for r in generate_workload(write_ratio=0)))
        self.assertTrue(all(r.write for r in generate_workload(write_ratio=1)))

    def test_write_stream_is_independent_of_address_options(self):
        baseline = [r.write for r in generate_workload(seed=6, requests=200)]
        for locality in ("uniform", "sequential", "hotspot"):
            workload = generate_workload(
                seed=6, requests=200, locality=locality, working_set_bytes=128,
                hot_probability=0.1, hotset_fraction=0.5,
            )
            self.assertEqual(baseline, [r.write for r in workload])

    def test_sequential_wrap(self):
        workload = generate_workload(requests=8, locality="sequential", working_set_bytes=192)
        self.assertEqual([r.address for r in workload], [0, 64, 128, 0, 64, 128, 0, 64])

    def test_hot_and_cold_probability_extremes(self):
        hot = generate_workload(
            locality="hotspot", working_set_bytes=640, hotset_fraction=0.2,
            hot_probability=1,
        )
        cold = generate_workload(
            locality="hotspot", working_set_bytes=640, hotset_fraction=0.2,
            hot_probability=0,
        )
        self.assertTrue(all(r.address in {0, 64} for r in hot))
        self.assertTrue(all(128 <= r.address <= 576 for r in cold))

    def test_hotset_rounds_up_and_handles_full_set(self):
        rounded = generate_workload(
            locality="hotspot", working_set_bytes=640, hotset_fraction=0.21,
            hot_probability=1,
        )
        self.assertEqual({r.address for r in rounded}, {0, 64, 128})
        for probability in (0, 1):
            one_line = generate_workload(
                locality="hotspot", working_set_bytes=64, hotset_fraction=1,
                hot_probability=probability,
            )
            self.assertTrue(all(r.address == 0 for r in one_line))

    def test_generation_validation(self):
        cases = [
            {"requests": 0}, {"requests": 1.5}, {"requests": True},
            {"working_set_bytes": 0}, {"working_set_bytes": 65},
            {"working_set_bytes": 32}, {"line_bytes": 0}, {"line_bytes": 1.5},
            {"arrival_gap_ns": -1}, {"arrival_gap_ns": 0.5},
            {"seed": 1.5}, {"seed": True}, {"locality": "nearby"}, {"locality": []},
        ]
        for name in ("write_ratio", "hotset_fraction", "hot_probability"):
            for invalid in (-0.1, 1.1, math.inf, -math.inf, math.nan, True, "0.5", 10 ** 1000):
                cases.append({name: invalid})
        cases.append({"hotset_fraction": 0})
        for settings in cases:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                generate_workload(**settings)

    def test_zero_arrival_gap_and_negative_seed_are_valid(self):
        self.assertTrue(all(r.arrival_ns == 0 for r in generate_workload(arrival_gap_ns=0, seed=-3)))

    def test_trace_preserves_unsorted_file_order_and_defaults(self):
        workload = self.load_csv("arrival_ns,address,operation\n20,0x40,w\n0,000128,R\n")
        self.assertEqual(workload, [Request(20, 64, True, 64), Request(0, 128, False, 64)])

    def test_trace_optional_sizes_reordered_columns_and_empty_lines(self):
        workload = self.load_csv(
            "operation,size_bytes,address,arrival_ns\n\nR,16,0,10\nW,128,0XFF,4\n"
        )
        self.assertEqual(workload, [Request(10, 0, False, 16), Request(4, 255, True, 128)])
        self.assertEqual(
            self.load_csv("arrival_ns,address,operation\n0,0,R\n", default_size_bytes=32),
            [Request(0, 0, False, 32)],
        )

    def test_trace_rejects_invalid_headers(self):
        for header in (
            "arrival_ns,address", "arrival_ns,address,operation,bank",
            "arrival_ns,address,operation,address", "arrival_ns,address,operation,",
            " arrival_ns,address,operation", "",
        ):
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "row 1"):
                self.load_csv(header + "\n")

    def test_trace_rejects_invalid_rows_with_row_numbers(self):
        for row in (
            "0,0", "0,0,R,64", "-1,0,R", "1.5,0,R", "0,-1,R",
            "0,0xGG,R", "0,1.5,R", "0,0,read", "0,,R", ",,", "   ",
            "0,1_000,R", "0,0,\"unterminated",
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "row 2"):
                self.load_csv("arrival_ns,address,operation\n" + row + "\n")
        for size in ("0", "-1", "1.5", "", "0x10"):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "row 2"):
                self.load_csv("arrival_ns,address,operation,size_bytes\n0,0,R," + size + "\n")

    def test_trace_rejects_empty_traces_and_bad_default_size(self):
        for contents in ("", "arrival_ns,address,operation\n", "arrival_ns,address,operation\n\n"):
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                self.load_csv(contents)
        for size in (0, -1, 1.5, True):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.load_csv("arrival_ns,address,operation\n0,0,R\n", default_size_bytes=size)


if __name__ == "__main__":
    unittest.main()
