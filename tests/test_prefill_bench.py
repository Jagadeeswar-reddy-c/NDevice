"""Deterministic test for the prefill benchmark's timing summary."""

from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Moexa_Kernels"))
from prefill_bench import summarize  # noqa: E402


class PrefillSummaryTests(unittest.TestCase):
    def test_rate_from_server_timings(self):
        s = summarize({"prompt_n": 2000, "prompt_ms": 25000.0})
        self.assertEqual((s["prompt_tokens"], s["prompt_s"], s["prompt_tok_s"]), (2000, 25.0, 80.0))

    def test_fully_cached_prompt_has_no_rate(self):
        self.assertEqual(summarize({"prompt_n": 0, "prompt_ms": 0.0})["prompt_tok_s"], 0.0)
        self.assertEqual(summarize({})["prompt_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
