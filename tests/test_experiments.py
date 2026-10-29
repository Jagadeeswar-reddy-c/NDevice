"""Integration checks for the reproducible illustrative bank-count experiment."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKSPACE = Path(__file__).resolve().parents[1]
SCENARIOS = (
    "uniform-mixed", "sequential-mixed", "uniform-reads", "uniform-writes",
    "single-line-hotspot",
)


class ExperimentTests(unittest.TestCase):
    def invoke(self, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "experiments.compare_banks", *map(str, arguments)],
            cwd=WORKSPACE, capture_output=True, text=True, timeout=20,
        )

    def test_suite_reproducibly_records_forwarded_assumptions_and_scenario_metrics(self):
        with tempfile.TemporaryDirectory(prefix="p8s bank experiment ") as temporary:
            directory = Path(temporary)
            arguments = (
                "--output-dir", directory, "--requests", "20", "--bank-counts", "1,2",
                "--seed", "23", "--endurance-cycles", "1000", "--read-energy-nj", "2",
                "--write-energy-nj", "3", "--bus-energy-pj-per-byte", "10",
                "--idle-power-mw", "5", "--cost-per-gb", "7",
            )
            completed = self.invoke(*arguments)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            expected_files = {f"{name}.json" for name in SCENARIOS} | {
                "bank-comparison.md", "experiment-manifest.json",
            }
            self.assertEqual({path.name for path in directory.iterdir()}, expected_files)
            first_artifacts = {name: (directory / name).read_bytes() for name in expected_files}
            expected_hashes = {
                name: hashlib.sha256((WORKSPACE / "simulator" / name).read_bytes()).hexdigest()
                for name in ("memory_sim.py", "workloads.py", "artifacts.py")
            }
            documents = {}
            for scenario in SCENARIOS:
                with self.subTest(scenario=scenario):
                    document = json.loads((directory / f"{scenario}.json").read_text(encoding="utf-8"))
                    documents[scenario] = document
                    self.assertEqual(document["source_sha256"], expected_hashes)
                    self.assertEqual(document["classification"],
                                     "illustrative simulation; not hardware measurements")
                    self.assertEqual(document["workload"]["requests"], 20)
                    self.assertEqual(document["workload"]["seed"], 23)
                    self.assertEqual([run["assumptions"]["banks"] for run in document["runs"]], [1, 2])
                    for run in document["runs"]:
                        assumptions, summary = run["assumptions"], run["summary"]
                        for name, value in {
                            "endurance_cycles": 1000, "read_energy_nj": 2,
                            "write_energy_nj": 3, "bus_energy_pj_per_byte": 10,
                            "idle_power_mw": 5, "cost_per_gb": 7, "seed": 23,
                        }.items():
                            self.assertEqual(assumptions[name], value)
                        self.assertEqual(summary["count"], 20)
                        self.assertEqual(summary["reads"]["count"] + summary["writes"]["count"], 20)
                        self.assertEqual(summary["write_cycles_total"], summary["writes"]["count"])
                        self.assertIsNotNone(summary["energy_nj"])
                        self.assertEqual(summary["cost_assumption"]["usd_per_gb"], 7)
            for run in documents["uniform-reads"]["runs"]:
                self.assertEqual((run["summary"]["reads"]["count"],
                                  run["summary"]["writes"]["count"]), (20, 0))
            for run in documents["uniform-writes"]["runs"]:
                self.assertEqual((run["summary"]["reads"]["count"],
                                  run["summary"]["writes"]["count"]), (0, 20))
            report = (directory / "bank-comparison.md").read_text(encoding="utf-8")
            self.assertIn("**1000-cycle wear limit is hypothetical**", report)
            self.assertNotIn("inputs are unset", report.lower())
            manifest = json.loads((directory / "experiment-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([entry["scenario"] for entry in manifest["scenarios"]], list(SCENARIOS))
            for entry in manifest["scenarios"]:
                self.assertEqual(entry["data"], documents[entry["scenario"]])
            repeated = self.invoke(*arguments)
            self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
            self.assertEqual(first_artifacts,
                             {name: (directory / name).read_bytes() for name in expected_files})

    def test_suite_rejects_overrides_that_change_its_fixed_scenarios(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "results"
            for arguments in (
                ("--trace", "custom.csv"), ("--locality", "uniform"),
                ("--write-ratio=.5",), ("--write-every", "2"),
                ("--json", "results.json"), ("--report", "report.md"), ("--banks=4",),
            ):
                with self.subTest(arguments=arguments):
                    completed = self.invoke("--output-dir", output, "--requests", "20", *arguments)
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertIn("use simulator.memory_sim for a custom workload", completed.stderr)
                    self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
