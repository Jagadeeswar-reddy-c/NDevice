"""Component arithmetic integration checks; no physical benchmark is performed."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKSPACE = Path(__file__).resolve().parents[1]


class DeviceFeasibilityTests(unittest.TestCase):
    def invoke(self, directory, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "experiments.device_feasibility", "--json",
             str(directory / "results.json"), "--report", str(directory / "report.md"),
             *map(str, arguments)],
            cwd=WORKSPACE, capture_output=True, text=True, timeout=20,
        )

    def load_successful_run(self, directory, *arguments):
        completed = self.invoke(directory, *arguments)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return json.loads((directory / "results.json").read_text(encoding="utf-8"))

    def test_default_lanes_have_exact_capacity_service_and_target_bank_arithmetic(self):
        with tempfile.TemporaryDirectory(prefix="p8s component experiment ") as temporary:
            directory = Path(temporary)
            document = self.load_successful_run(directory, "--requests", "12")
            self.assertEqual([run["timing_inputs"]["chips_per_bank"] for run in document["runs"]],
                             [1, 2, 4])
            for run, chips, service, banks_needed in zip(document["runs"], (1, 2, 4),
                                                        (1120, 560, 280), (224, 112, 56)):
                with self.subTest(chips=chips):
                    calculation = run["calculation"]
                    self.assertEqual(calculation["capacity_bytes"], chips * 4 * 1024 * 1024)
                    self.assertEqual(calculation["read_request_service_ns"], service)
                    self.assertEqual(calculation["write_request_service_ns"], service)
                    self.assertAlmostEqual(calculation["raw_read_ceiling_gbps"], chips * 2 / 35)
                    self.assertAlmostEqual(calculation["raw_write_ceiling_gbps"], chips * 2 / 35)
                    self.assertEqual(calculation["minimum_independent_banks_for_read_target"], banks_needed)
                    self.assertEqual(calculation["minimum_independent_banks_for_write_target"], banks_needed)
                    assumptions, simulation = run["simulation_assumptions"], run["illustrative_simulation"]
                    self.assertEqual(assumptions["banks"], 1)
                    self.assertIsNone(assumptions["bus_gbps"])
                    self.assertIsNone(assumptions["endurance_cycles"])
                    self.assertEqual(simulation["count"], 12)
                    self.assertEqual(simulation["bus_utilization"], 0)
                    self.assertIsNone(simulation["worn_lines"])
            self.assertEqual(document["physical_measurements"], [])
            self.assertIn("theoretical calculations", document["classification"])
            self.assertIn("not hardware measurements", document["classification"])
            self.assertEqual(document["vendor_specification"]["classification"],
                             "vendor specifications; not prototype measurements")
            self.assertIsNone(document["vendor_specification"]["endurance_cycles"])
            self.assertEqual(document["target"]["payload_gbps"], 12.8)
            self.assertIn("research target", document["target"]["classification"])
            report = (directory / "report.md").read_text(encoding="utf-8").lower()
            self.assertIn("no hardware measurements", report)
            self.assertIn("does not establish", report)

    def test_clock_rounded_service_matches_unqueued_read_and_write_latency(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            document = self.load_successful_run(
                directory, "--requests", "16", "--working-set-bytes", "4096",
                "--arrival-gap-ns", "2000", "--write-ratio", ".5",
                "--controller-clock-ns", "10",
            )
            for run, service, banks_needed in zip(document["runs"], (1280, 640, 320), (256, 128, 64)):
                calculation, simulation = run["calculation"], run["illustrative_simulation"]
                self.assertEqual(calculation["read_cycle_ns"], 40)
                self.assertEqual(calculation["write_cycle_ns"], 40)
                self.assertEqual(calculation["read_request_service_ns"], service)
                self.assertEqual(calculation["write_request_service_ns"], service)
                self.assertEqual(calculation["minimum_independent_banks_for_read_target"], banks_needed)
                for operation in ("reads", "writes"):
                    self.assertGreater(simulation[operation]["count"], 0)
                    self.assertEqual(simulation[operation]["mean_ns"], service)
                    self.assertEqual(simulation[operation]["mean_queue_ns"], 0)
            self.assertEqual(document["workload"]["requests"], 16)
            self.assertEqual(document["workload"]["working_set_bytes"], 4096)
            # Clock rounding is a controller assumption, leaving source values intact.
            self.assertEqual(document["vendor_specification"]["read_cycle_min_ns"], 35)
            self.assertEqual(document["vendor_specification"]["write_cycle_min_ns"], 35)

    def test_slower_write_assumption_and_explicit_host_bus_add_distinct_costs(self):
        with tempfile.TemporaryDirectory() as temporary:
            document = self.load_successful_run(
                Path(temporary), "--requests", "16", "--chip-counts", "4",
                "--working-set-bytes", "4096", "--arrival-gap-ns", "2000",
                "--write-ratio", ".5", "--write-cycle-ns", "70",
                "--controller-overhead-ns", "3", "--host-bus-gbps", "12.8",
            )
            run = document["runs"][0]
            self.assertEqual(run["calculation"]["read_request_service_ns"], 283)
            self.assertEqual(run["calculation"]["write_request_service_ns"], 563)
            self.assertEqual(run["illustrative_simulation"]["reads"]["mean_ns"], 288)
            self.assertEqual(run["illustrative_simulation"]["writes"]["mean_ns"], 568)
            self.assertEqual(run["simulation_assumptions"]["bus_gbps"], 12.8)
            self.assertEqual(document["vendor_specification"]["write_cycle_min_ns"], 35)
            self.assertEqual(document["physical_measurements"], [])

    def test_catalog_sources_and_output_provenance_match_local_file_hashes(self):
        catalog_path = WORKSPACE / "docs/devices/catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for name, source in catalog["sources"].items():
            with self.subTest(source=name):
                content = (WORKSPACE / source["local_path"]).read_bytes()
                self.assertEqual(hashlib.sha256(content).hexdigest(), source["sha256"])
        with tempfile.TemporaryDirectory() as temporary:
            document = self.load_successful_run(Path(temporary), "--requests", "12")
            self.assertEqual(document["source_catalog_sha256"],
                             hashlib.sha256(catalog_path.read_bytes()).hexdigest())
            source = document["source"]
            self.assertEqual(source, catalog["sources"][document["vendor_specification"]["source"]])
            for relative_path, digest in document["implementation_sha256"].items():
                self.assertEqual(hashlib.sha256((WORKSPACE / relative_path).read_bytes()).hexdigest(), digest)

    def test_cli_rejects_source_timing_violations_and_invalid_mappings(self):
        cases = [
            (("--read-cycle-ns", "34"), "datasheet minimums"),
            (("--write-cycle-ns", "34"), "datasheet minimums"),
            (("--line-bytes", "2", "--request-bytes", "2", "--working-set-bytes", "80"),
             "multiple of the combined device beat width"),
            (("--host-bus-gbps", "nan"), "bus_gbps"),
            (("--request-bytes", "65"), "request-bytes"),
            (("--chip-counts", "1,unknown"), "counts must"),
            (("--chip-counts", "1,1"), "distinct positive integers"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for arguments, diagnostic in cases:
                with self.subTest(arguments=arguments):
                    completed = self.invoke(directory, "--requests", "12", *arguments)
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertIn(diagnostic, completed.stderr)
                    self.assertFalse((directory / "results.json").exists())
                    self.assertFalse((directory / "report.md").exists())


if __name__ == "__main__":
    unittest.main()
