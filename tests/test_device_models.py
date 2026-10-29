"""First-principles arithmetic checks, not verification of any physical device."""

from dataclasses import FrozenInstanceError
import unittest

from simulator.device_models import ParallelTiming


class ParallelTimingTests(unittest.TestCase):
    def test_single_16_bit_chip_needs_32_cycles_for_64_bytes(self):
        timing = ParallelTiming()
        self.assertEqual(timing.bytes_per_beat, 2)
        self.assertEqual(timing.service_ns(64), 32 * 35)
        self.assertEqual(timing.service_ns(64, write=True), 32 * 35)
        self.assertAlmostEqual(timing.raw_payload_gbps(), 2 / 35)

    def test_four_chips_widen_each_beat_and_reduce_serialized_cycles(self):
        timing = ParallelTiming(data_width_bits=16, chips_per_bank=4)
        self.assertEqual(timing.bytes_per_beat, 8)
        self.assertEqual(timing.service_ns(64), 8 * 35)
        self.assertAlmostEqual(timing.raw_payload_gbps(), 8 / 35)

    def test_data_width_and_chip_count_both_contribute_to_beat_width(self):
        timing = ParallelTiming(data_width_bits=64, chips_per_bank=2)
        self.assertEqual(timing.bytes_per_beat, 16)
        self.assertEqual(timing.service_ns(64), 4 * 35)

    def test_read_and_write_cycles_are_separate(self):
        timing = ParallelTiming(read_cycle_ns=35, write_cycle_ns=70)
        self.assertEqual(timing.cycle_ns(), 35)
        self.assertEqual(timing.cycle_ns(write=True), 70)
        self.assertEqual(timing.service_ns(64), 1120)
        self.assertEqual(timing.service_ns(64, write=True), 2240)
        self.assertAlmostEqual(timing.raw_payload_gbps(write=True), 2 / 70)

    def test_clock_rounding_is_applied_to_every_device_cycle(self):
        for chips, expected in ((1, 1280), (4, 320)):
            with self.subTest(chips=chips):
                timing = ParallelTiming(chips_per_bank=chips, controller_clock_ns=10)
                self.assertEqual(timing.cycle_ns(), 40)
                self.assertEqual(timing.service_ns(64), expected)
                self.assertAlmostEqual(timing.raw_payload_gbps(), timing.bytes_per_beat / 40)

    def test_exact_clock_multiple_is_not_rounded_to_an_extra_cycle(self):
        timing = ParallelTiming(read_cycle_ns=30, write_cycle_ns=40, controller_clock_ns=10)
        self.assertEqual(timing.cycle_ns(), 30)
        self.assertEqual(timing.cycle_ns(write=True), 40)

    def test_controller_overhead_is_once_per_request_and_excluded_from_raw_rate(self):
        timing = ParallelTiming(controller_overhead_ns=7)
        self.assertEqual(timing.service_ns(64), 1127)
        self.assertEqual(timing.service_ns(2), 42)
        self.assertAlmostEqual(timing.raw_payload_gbps(), 2 / 35)

    def test_partial_unaligned_request_counts_every_touched_beat(self):
        timing = ParallelTiming()
        self.assertEqual(timing.service_ns(1), 35)
        self.assertEqual(timing.service_ns(2, address=1, write=True), 70)
        self.assertEqual(timing.service_ns(2, address=2, write=True), 35)
        self.assertEqual(timing.service_ns(64, address=1), 33 * 35)
        wide = ParallelTiming(chips_per_bank=4)
        self.assertEqual(wide.service_ns(2, address=7), 70)
        self.assertEqual(wide.service_ns(9, address=8), 70)

    def test_capacity_multiplies_per_device_capacity_by_chips_and_banks(self):
        timing = ParallelTiming(chips_per_bank=4)
        self.assertEqual(timing.capacity_bytes(4 * 1024 * 1024, banks=8), 128 * 1024 * 1024)
        self.assertEqual(timing.capacity_bytes(4096), 16384)

    def test_clock_rounding_keeps_large_integer_arithmetic_exact(self):
        timing = ParallelTiming(read_cycle_ns=10 ** 18 + 1, controller_clock_ns=10 ** 18)
        self.assertEqual(timing.cycle_ns(), 2 * 10 ** 18)
        self.assertEqual(timing.service_ns(2), 2 * 10 ** 18)

    def test_unrepresentable_raw_rate_fails_instead_of_returning_infinity(self):
        timing = ParallelTiming(data_width_bits=8 * 10 ** 400, read_cycle_ns=1)
        with self.assertRaises(ValueError):
            timing.raw_payload_gbps()

    def test_configuration_is_immutable(self):
        timing = ParallelTiming()
        with self.assertRaises(FrozenInstanceError):
            timing.chips_per_bank = 2

    def test_invalid_constructor_values_are_rejected(self):
        cases = [{"data_width_bits": 0}, {"data_width_bits": 7}, {"data_width_bits": True},
                 {"data_width_bits": 16.0}, {"chips_per_bank": 0}, {"chips_per_bank": True},
                 {"read_cycle_ns": 0}, {"write_cycle_ns": -1}, {"read_cycle_ns": True},
                 {"write_cycle_ns": 35.0}, {"controller_clock_ns": 0},
                 {"controller_clock_ns": True}, {"controller_clock_ns": 1.5},
                 {"controller_overhead_ns": -1}, {"controller_overhead_ns": True},
                 {"controller_overhead_ns": .5}]
        for settings in cases:
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    ParallelTiming(**settings)

    def test_invalid_request_and_capacity_arguments_are_rejected(self):
        timing = ParallelTiming()
        for value in (0, -1, True, 1.5, "64"):
            with self.subTest(size_or_capacity=value):
                with self.assertRaises(ValueError):
                    timing.service_ns(value)
                with self.assertRaises(ValueError):
                    timing.capacity_bytes(value)
                with self.assertRaises(ValueError):
                    timing.capacity_bytes(4096, banks=value)
        for address in (-1, True, 1.5, "0"):
            with self.subTest(address=address):
                with self.assertRaises(ValueError):
                    timing.service_ns(2, address=address)
        for write in (0, 1, None, "W"):
            with self.subTest(write=write):
                with self.assertRaises(ValueError):
                    timing.cycle_ns(write)
                with self.assertRaises(ValueError):
                    timing.service_ns(2, write=write)
                with self.assertRaises(ValueError):
                    timing.raw_payload_gbps(write)


if __name__ == "__main__":
    unittest.main()
