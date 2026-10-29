"""Integration checks for software-only handshake and interruption artifacts."""

import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


WORKSPACE = Path(__file__).resolve().parents[1]


class ControllerDemoTests(unittest.TestCase):
    def invoke(self, directory, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "experiments.controller_demo", "--capacity-bytes", "64",
             "--json", str(directory / "results.json"), "--report", str(directory / "report.md"),
             "--trace", str(directory / "pin trace.csv"), *map(str, arguments)],
            cwd=WORKSPACE, capture_output=True, text=True, timeout=20,
        )

    def load_success(self, directory, *arguments):
        completed = self.invoke(directory, *arguments)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return json.loads((directory / "results.json").read_text(encoding="utf-8"))

    def test_default_faults_handshake_source_provenance_and_csv_match_json(self):
        with tempfile.TemporaryDirectory(prefix="p8s controller experiment ") as temporary:
            directory = Path(temporary)
            document = self.load_success(directory)
            self.assertEqual(document["classification"],
                             "cycle-behavioral software simulation; not RTL or physical measurements")
            self.assertEqual(document["physical_measurements"], [])
            self.assertFalse(document["rtl_synthesized"])
            self.assertFalse(document["soft_cpu_execution"])
            transactions = document["clean_transactions"]
            self.assertEqual(len(transactions), 6)
            first = transactions[0]
            self.assertEqual(first["response_latency_ns"], 80)
            self.assertEqual(first["acknowledgement_latency_ns"], 120)
            self.assertEqual(first["generated_ns"] - first["accepted_ns"], 80)
            self.assertEqual(first["consumed_ns"] - first["accepted_ns"], 120)
            self.assertEqual(transactions[4]["response"]["error"], "misaligned_address")
            self.assertEqual(transactions[5]["response"]["data"], 0x1122AA44)
            self.assertEqual(document["final_clean_bytes"], [0x44, 0xAA, 0x22, 0x11])

            held = [tick for tick in document["pin_ticks"]
                    if first["generated_ns"] <= tick["time_ns"] < first["consumed_ns"]]
            self.assertEqual(len(held), 4)
            for tick in held:
                self.assertEqual(tick["phase"], "RESPONSE")
                self.assertEqual(tick["response"], first["response"])
                self.assertIsNone(tick["consumed_response"])
                self.assertFalse(tick["request_ready"])
                self.assertFalse(tick["pins"]["data_oe"])
                for signal in ("ce_n", "oe_n", "we_n", "lb_n", "ub_n"):
                    self.assertTrue(tick["pins"][signal])

            self.assertEqual(len(document["fault_sweep"]), 18)
            for fault in ("reset", "power_loss"):
                trials = {trial["cut_offset_ns"]: trial for trial in document["fault_sweep"]
                          if trial["fault"] == fault}
                self.assertEqual(sorted(trials), list(range(10, 100, 10)))
                self.assertEqual(trials[10]["bytes_after_cut"], [None, None, 0xBB, 0xAA])
                self.assertEqual(trials[50]["bytes_after_cut"], [0x44, 0x33, None, None])
                self.assertEqual(trials[50]["readback"]["known_mask"], 0xFFFF)
                self.assertEqual(trials[50]["readback"]["error"], "unknown_data")
                self.assertFalse(trials[50]["response_generated_before_cut"])
                self.assertEqual(trials[90]["bytes_after_cut"], [0x44, 0x33, 0x22, 0x11])
                self.assertTrue(trials[90]["response_generated_before_cut"])
                self.assertFalse(trials[90]["response_consumed"])
                self.assertEqual(trials[90]["readback"]["data"], 0x11223344)
                self.assertIsNone(trials[90]["readback"]["error"])

            catalog_path = WORKSPACE / "docs/devices/catalog.json"
            self.assertEqual(document["source_catalog_sha256"],
                             hashlib.sha256(catalog_path.read_bytes()).hexdigest())
            source = document["vendor_reference"]
            self.assertEqual(source["sha256"],
                             hashlib.sha256((WORKSPACE / source["local_path"]).read_bytes()).hexdigest())
            for relative_path, digest in document["implementation_sha256"].items():
                self.assertEqual(digest, hashlib.sha256((WORKSPACE / relative_path).read_bytes()).hexdigest())
            with (directory / "pin trace.csv").open(newline="", encoding="utf-8") as handle:
                actual_rows = list(csv.DictReader(handle))
            expected_rows = []
            for tick in document["pin_ticks"]:
                row = {"time_ns": tick["time_ns"], "phase": tick["phase"],
                       "request_ready": tick["request_ready"], "request_accepted": tick["request_accepted"],
                       "response_valid": tick["response"] is not None,
                       "response_consumed": tick["consumed_response"] is not None, **tick["pins"]}
                expected_rows.append({key: "" if value is None else str(value) for key, value in row.items()})
            self.assertEqual(actual_rows, expected_rows)
            report = (directory / "report.md").read_text(encoding="utf-8").lower()
            self.assertIn("software simulation only", report)
            self.assertIn("results.json", report)
            self.assertIn("pin trace.csv", report)

    def test_changed_clock_pulse_and_cycle_expand_the_fault_sweep_consistently(self):
        with tempfile.TemporaryDirectory() as temporary:
            document = self.load_success(
                Path(temporary), "--clock-ns", "7", "--write-pulse-ns", "25",
                "--write-cycle-ns", "60", "--response-hold-cycles", "2",
                "--startup-ns", "2000000",
            )
            first = document["clean_transactions"][0]
            # Pulse rounds to 4 clocks; the cycle guard extends recovery to 5.
            self.assertEqual(first["response_latency_ns"], 2 * (4 + 5) * 7)
            self.assertEqual(first["acknowledgement_latency_ns"], 126 + (2 + 1) * 7)
            self.assertEqual(document["assumptions"]["response_hold_cycles"], 2)
            self.assertEqual(document["config"]["write_cycle_ns"], 60)
            self.assertEqual(len(document["fault_sweep"]), 38)
            for fault in ("reset", "power_loss"):
                trials = {trial["cut_offset_ns"]: trial for trial in document["fault_sweep"]
                          if trial["fault"] == fault}
                self.assertEqual(sorted(trials), list(range(7, 134, 7)))
                self.assertEqual(trials[70]["bytes_after_cut"], [0x44, 0x33, None, None])
                self.assertEqual(trials[133]["bytes_after_cut"], [0x44, 0x33, 0x22, 0x11])
                self.assertTrue(trials[133]["response_generated_before_cut"])
            self.assertEqual(document["clean_transactions"][-1]["response"]["data"], 0x1122AA44)
            report = (Path(temporary) / "report.md").read_text(encoding="utf-8")
            for argument in ("--clock-ns 7", "--write-pulse-ns 25", "--write-cycle-ns 60",
                             "--response-hold-cycles 2"):
                self.assertIn(argument, report)

    def test_invalid_guard_or_demo_inputs_create_no_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            cases = (("--write-pulse-ns", "19"), ("--response-hold-cycles", "-1"),
                     ("--capacity-bytes", "6"), ("--write-cycle-ns", "1000000000"),
                     ("--read-cycle-ns", "1000000000"),
                     ("--response-hold-cycles", "1000000000"),
                     ("--capacity-bytes", "8388608"))
            for arguments in cases:
                with self.subTest(arguments=arguments):
                    completed = self.invoke(directory, *arguments)
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertTrue(completed.stderr.strip())
                    self.assertEqual(list(directory.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
