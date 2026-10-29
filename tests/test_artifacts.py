"""Adversarial artifact collisions must fail without damaging experiment inputs."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simulator.artifacts import validate_artifact_paths


ROOT = Path(__file__).resolve().parents[1]


class ArtifactTests(unittest.TestCase):
    def invoke(self, module, *arguments):
        return subprocess.run([sys.executable, "-m", module, *map(str, arguments)],
                              cwd=ROOT, capture_output=True, text=True, timeout=20)

    def test_normalized_outputs_are_rejected_before_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            first = directory / "results.json"
            second = directory / "missing" / ".." / "results.json"
            with self.assertRaisesRegex(ValueError, "distinct files"):
                validate_artifact_paths({"JSON": first, "report": second})
            self.assertEqual(list(directory.iterdir()), [])

    def test_hardlink_and_symbolic_link_outputs_cannot_replace_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "input.csv"
            source.write_bytes(b"original trace")
            hardlink = directory / "output.json"
            hardlink.hardlink_to(source)
            with self.assertRaisesRegex(ValueError, "experiment input"):
                validate_artifact_paths({"JSON": hardlink}, [source])
            self.assertEqual(source.read_bytes(), b"original trace")
            symlink = directory / "symlink.json"
            try:
                symlink.symlink_to(source)
            except OSError:
                return  # Windows may deny unprivileged symlink creation.
            with self.assertRaisesRegex(ValueError, "experiment input"):
                validate_artifact_paths({"JSON": symlink}, [source])
            self.assertEqual(source.read_bytes(), b"original trace")

    def test_directory_and_containing_outputs_are_invalid(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with self.assertRaisesRegex(ValueError, "not a directory"):
                validate_artifact_paths({"report": directory})
            with self.assertRaisesRegex(ValueError, "cannot contain"):
                validate_artifact_paths({"JSON": directory / "file",
                                         "report": directory / "file" / "report.md"})

    def test_all_single_experiment_clis_reject_shared_outputs_without_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            output = directory / "shared.json"
            for module, extra in (
                ("simulator.memory_sim", ["--requests", "2"]),
                ("experiments.device_feasibility", ["--requests", "2"]),
                ("experiments.controller_demo", ["--capacity-bytes", "64", "--trace", directory / "pins.csv"]),
            ):
                with self.subTest(module=module):
                    completed = self.invoke(module, *extra, "--json", output, "--report", output)
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertIn("distinct files", completed.stderr)
                    self.assertEqual(list(directory.iterdir()), [])

    def test_trace_output_alias_is_rejected_and_trace_bytes_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "input.csv"
            original = b"arrival_ns,address,operation\n0,0,R\n"
            source.write_bytes(original)
            alias = directory / "output.json"
            alias.hardlink_to(source)
            for output in (source, alias):
                with self.subTest(output=output):
                    completed = self.invoke("simulator.memory_sim", "--trace", source,
                                            "--json", output, "--report", directory / "report.md")
                    self.assertNotEqual(completed.returncode, 0)
                    self.assertIn("experiment input", completed.stderr)
                    self.assertEqual(source.read_bytes(), original)
                    self.assertEqual(alias.read_bytes(), original)
                    self.assertFalse((directory / "report.md").exists())

    def test_invalid_report_directory_does_not_leave_partial_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            completed = self.invoke("simulator.memory_sim", "--requests", "2",
                                    "--json", directory / "results.json", "--report", directory)
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("not a directory", completed.stderr)
            self.assertEqual(list(directory.iterdir()), [])

    def test_suite_preflights_all_scenario_outputs_before_first_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            scenario = directory / "uniform-mixed.json"
            scenario.write_bytes(b"preserve old experiment")
            manifest = directory / "experiment-manifest.json"
            manifest.hardlink_to(scenario)
            completed = self.invoke("experiments.compare_banks", "--requests", "2", "--output-dir", directory)
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("distinct files", completed.stderr)
            self.assertEqual(scenario.read_bytes(), b"preserve old experiment")
            self.assertEqual(manifest.read_bytes(), b"preserve old experiment")
            self.assertEqual(len(list(directory.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
