"""Physical bank capacity must support the component experiment's line mapping."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DeviceCapacityAdversarialTests(unittest.TestCase):
    def test_nondividing_line_mapping_rejected_before_replay_or_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            completed = subprocess.run(
                [sys.executable, "-m", "experiments.device_feasibility", "--chip-counts", "1",
                 "--bank-counts", "3", "--line-bytes", "192", "--request-bytes", "192",
                 "--working-set-bytes", "12582912", "--requests", "2", "--json",
                 str(directory / "results.json"), "--report", str(directory / "report.md")],
                cwd=ROOT, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("divide each physical bank capacity", completed.stderr)
            self.assertEqual(list(directory.iterdir()), [])

    def test_valid_interleaving_covers_full_bank_capacity_without_overrun(self):
        # Exhaustively check the mapping, independent of queue/timing behavior.
        for chip_capacity, chips, banks, line_bytes in (
            (64, 1, 3, 16), (64, 4, 7, 32), (64, 2, 2, 8),
        ):
            per_bank = chip_capacity * chips
            total = per_bank * banks
            spans = [[] for _ in range(banks)]
            for address in range(0, total, line_bytes):
                global_line = address // line_bytes
                bank = global_line % banks
                local = global_line // banks * line_bytes
                self.assertLessEqual(local + line_bytes, per_bank)
                spans[bank].extend(range(local, local + line_bytes))
            for bank_span in spans:
                self.assertEqual(bank_span, list(range(per_bank)))


if __name__ == "__main__":
    unittest.main()
