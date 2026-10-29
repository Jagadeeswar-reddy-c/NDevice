"""CLI integration checks; outputs are software results, not measurements."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKSPACE = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def invoke(self, *arguments):
        return subprocess.run([sys.executable, "-m", "simulator.memory_sim", *map(str, arguments)],
                              cwd=WORKSPACE, capture_output=True, text=True, timeout=20)

    def test_csv_trace_bank_sweep_writes_classified_json_and_report(self):
        with tempfile.TemporaryDirectory(prefix="p8s simulation ") as temporary:
            directory = Path(temporary)
            trace = directory / "input trace.csv"
            output_json = directory / "results.json"
            report = directory / "report.md"
            trace.write_text("arrival_ns,address,operation,size_bytes\n10,0,R,64\n10,64,W,64\n",
                             encoding="utf-8")
            completed = self.invoke("--trace", trace, "--bank-counts", "1,2",
                                    "--read-ns", "100", "--write-ns", "150",
                                    "--bus-gbps", "0", "--json", output_json, "--report", report)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            payload = json.loads(output_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["classification"], "illustrative simulation; not hardware measurements")
            self.assertIn("physical_validation", payload)
            self.assertIn("workload", payload)
            self.assertEqual(len(payload["runs"]), 2)
            self.assertEqual([run["assumptions"]["banks"] for run in payload["runs"]], [1, 2])
            self.assertEqual([run["summary"]["duration_ns"] for run in payload["runs"]], [250, 150])
            for run in payload["runs"]:
                self.assertEqual(run["summary"]["reads"]["count"], 1)
                self.assertEqual(run["summary"]["writes"]["count"], 1)
            report_text = report.read_text(encoding="utf-8").lower()
            self.assertIn("illustrative", report_text)
            self.assertIn("compatibility", report_text)
            self.assertIn("ddr", report_text)

    def test_seeded_generated_workload_cli_is_reproducible(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            paths = [directory / "first.json", directory / "second.json"]
            for path in paths:
                completed = self.invoke("--requests", "40", "--banks", "4", "--seed", "23",
                                        "--read-jitter-ns", "10", "--write-jitter-ns", "20",
                                        "--write-ratio", ".4", "--locality", "hotspot",
                                        "--working-set-bytes", "4096", "--json", path)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            first, second = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
            self.assertEqual(first, second)
            self.assertEqual(first["runs"][0]["summary"]["count"], 40)

    def test_invalid_cli_model_or_workload_settings_fail(self):
        cases = [("--banks", "0"), ("--requests", "0"), ("--write-ratio", "1.1"),
                 ("--read-jitter-ns", "100"), ("--bus-gbps", "nan"),
                 ("--working-set-bytes", "65"), ("--bank-counts", "1,0"),
                 ("--turnaround-ns", "-1")]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                completed = self.invoke(*arguments)
                self.assertNotEqual(completed.returncode, 0)
                self.assertTrue(completed.stderr.strip())

    def test_malformed_and_out_of_capacity_traces_fail_with_a_diagnostic(self):
        with tempfile.TemporaryDirectory() as temporary:
            trace = Path(temporary) / "trace.csv"
            cases = [("arrival_ns,address,operation\n0,0,X\n", ()),
                     ("arrival_ns,address,operation\n0,64,W\n", ("--capacity-bytes", "100"))]
            for contents, arguments in cases:
                with self.subTest(contents=contents):
                    trace.write_text(contents, encoding="utf-8")
                    completed = self.invoke("--trace", trace, *arguments)
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertTrue(completed.stderr.strip())


if __name__ == "__main__":
    unittest.main()
