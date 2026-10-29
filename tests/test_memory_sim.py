import unittest
from simulator.memory_sim import Request, simulate

class MemorySimTests(unittest.TestCase):
    def test_same_bank_serialization(self):
        result = simulate([Request(0, 0), Request(0, 0)], banks=2, read_ns=100)
        self.assertEqual([r.completion_ns for r in result], [100, 200])

    def test_parallel_banks(self):
        result = simulate([Request(0, 0), Request(0, 64)], banks=2, read_ns=100)
        self.assertEqual([r.completion_ns for r in result], [100, 100])

    def test_write_latency(self):
        result = simulate([Request(5, 0, True)], write_ns=150)
        self.assertEqual(result[0].latency_ns, 150)

    def test_invalid_settings(self):
        with self.assertRaises(ValueError):
            simulate([], banks=0)

if __name__ == '__main__':
    unittest.main()
