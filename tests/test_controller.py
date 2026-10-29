"""Deterministic interface-reference tests; no board timing is measured here."""

import unittest

from simulator.controller import BusRequest, Controller, ControllerConfig, NvmArray


class ControllerTests(unittest.TestCase):
    def boot(self, memory=None, **settings):
        settings.setdefault("capacity_bytes", 64)
        controller = Controller(ControllerConfig(**settings), memory=memory)
        controller.step()
        tick = controller.fast_forward_startup()
        self.assertEqual(tick.phase, "IDLE")
        self.assertTrue(controller.request_ready)
        return controller

    def finish(self, controller, request):
        ticks = [controller.step(request=request, response_ready=False)]
        self.assertTrue(ticks[0].request_accepted)
        for _ in range(100):
            if ticks[-1].response is not None:
                return ticks[-1].response, ticks
            ticks.append(controller.step(response_ready=False))
        self.fail("bounded reference-controller request did not finish")

    def acknowledge(self, controller, response):
        tick = controller.step()
        self.assertEqual(tick.consumed_response, response)
        self.assertIsNone(tick.response)
        self.assertTrue(controller.request_ready)
        return tick

    def assert_pins_inactive(self, pins):
        self.assertEqual((pins.ce_n, pins.oe_n, pins.we_n, pins.lb_n, pins.ub_n), (1, 1, 1, 1, 1))
        self.assertFalse(pins.data_oe)

    def test_startup_blocks_requests_through_exact_guard_deadline(self):
        controller = Controller(ControllerConfig(capacity_bytes=8, clock_ns=500_000,
                                                  startup_ns=2_000_000))
        request = BusRequest(0, size_bytes=2)
        for edge in (0, 500_000, 1_000_000, 1_500_000):
            tick = controller.step(request=request)
            self.assertEqual(tick.time_ns, edge)
            self.assertEqual(tick.phase, "STARTUP")
            self.assertFalse(tick.request_accepted)
            self.assertFalse(tick.request_ready)
            self.assert_pins_inactive(tick.pins)
        ready = controller.step(request=request)
        self.assertEqual(ready.time_ns, 2_000_000)
        self.assertEqual(ready.phase, "IDLE")
        self.assertTrue(ready.request_ready)
        self.assertFalse(ready.request_accepted)
        self.assertTrue(controller.step(request=request).request_accepted)

    def test_fast_forward_startup_preserves_deadline_and_rejects_active_phase(self):
        controller = Controller(ControllerConfig(capacity_bytes=8, clock_ns=500_000,
                                                  startup_ns=2_000_000))
        controller.step()
        tick = controller.fast_forward_startup()
        self.assertEqual((tick.time_ns, tick.phase), (2_000_000, "IDLE"))
        self.assertEqual(controller.time_ns, 2_500_000)
        with self.assertRaises(ValueError):
            controller.fast_forward_startup()
        controller.step(request=BusRequest(0, size_bytes=2))
        with self.assertRaises(ValueError):
            controller.fast_forward_startup()

    def test_uninitialized_read_returns_unknown_data_and_mask(self):
        controller = self.boot()
        response, _ = self.finish(controller, BusRequest(0))
        self.assertEqual(response.error, "unknown_data")
        self.assertIsNone(response.data)
        self.assertEqual(response.known_mask, 0)

    def test_known_upper_byte_read_ignores_unknown_unselected_lane(self):
        memory = NvmArray(64)
        memory.load(1, b"\xCA")
        controller = self.boot(memory)
        response, ticks = self.finish(controller, BusRequest(1, size_bytes=1))
        self.assertIsNone(response.error)
        self.assertEqual(response.data, 0xCA)
        self.assertEqual(response.known_mask, 0xFF)
        self.assertEqual((ticks[0].pins.word_address, ticks[0].pins.lb_n, ticks[0].pins.ub_n),
                         (0, 1, 0))

    def test_initialized_32_bit_read_is_little_endian_and_uses_two_word_addresses(self):
        memory = NvmArray(64)
        memory.load(4, b"\x11\x22\x33\x44")
        controller = self.boot(memory)
        response, ticks = self.finish(controller, BusRequest(4))
        self.assertEqual(response.data, 0x44332211)
        self.assertEqual(response.known_mask, 0xFFFFFFFF)
        self.assertEqual(ticks[-1].time_ns - ticks[0].time_ns, 80)
        addresses = [tick.pins.word_address for tick in ticks if tick.pins.oe_n == 0]
        self.assertEqual(sorted(set(addresses)), [2, 3])
        self.assertEqual(addresses, sorted(addresses))

    def test_native_byte_lanes_preserve_neighbor_and_shift_upper_byte_data(self):
        memory = NvmArray(64, initial_value=0)
        controller = self.boot(memory)
        lower, lower_ticks = self.finish(controller, BusRequest(0, size_bytes=1, write=True, data=0xAA))
        self.assertEqual((lower_ticks[0].pins.lb_n, lower_ticks[0].pins.ub_n), (0, 1))
        self.assertEqual(lower_ticks[0].pins.word_address, 0)
        self.assertEqual(lower_ticks[0].pins.dq_out, 0x00AA)
        self.assertEqual(memory.read_bytes(0, 2), [0xAA, 0])
        self.acknowledge(controller, lower)
        upper, upper_ticks = self.finish(controller, BusRequest(1, size_bytes=1, write=True, data=0xBB))
        self.assertEqual((upper_ticks[0].pins.lb_n, upper_ticks[0].pins.ub_n), (1, 0))
        self.assertEqual(upper_ticks[0].pins.word_address, 0)
        self.assertEqual(upper_ticks[0].pins.dq_out, 0xBB00)
        self.assertEqual(memory.read_bytes(0, 2), [0xAA, 0xBB])
        self.assertIsNone(upper.error)

    def test_32_bit_write_serializes_two_16_bit_words(self):
        memory = NvmArray(64, initial_value=0)
        controller = self.boot(memory)
        response, ticks = self.finish(controller, BusRequest(4, write=True, data=0x88776655))
        self.assertIsNone(response.error)
        self.assertIsNone(response.data)
        self.assertEqual(response.known_mask, 0xFFFFFFFF)
        self.assertEqual(memory.read(4, 4), (0x88776655, 0xFFFFFFFF))
        self.assertEqual(ticks[-1].time_ns - ticks[0].time_ns, 80)
        pulse_words = {(tick.pins.word_address, tick.pins.dq_out)
                       for tick in ticks if tick.pins.we_n == 0}
        self.assertEqual(pulse_words, {(2, 0x6655), (3, 0x8877)})

    def test_write_commits_only_after_complete_pulse_and_recovery(self):
        memory = NvmArray(64, initial_value=0x5A)
        controller = self.boot(memory)
        first = controller.step(request=BusRequest(0, size_bytes=2, write=True, data=0x1234),
                                response_ready=False)
        self.assertEqual(first.phase, "WRITE_PULSE")
        for offset, phase in ((10, "WRITE_PULSE"), (20, "WRITE_RECOVERY"), (30, "WRITE_RECOVERY")):
            tick = controller.step(response_ready=False)
            self.assertEqual(tick.time_ns - first.time_ns, offset)
            self.assertEqual(tick.phase, phase)
            self.assertEqual(memory.read_bytes(0, 2), [0x5A, 0x5A])
        done = controller.step(response_ready=False)
        self.assertEqual(done.time_ns - first.time_ns, 40)
        self.assertEqual(done.phase, "RESPONSE")
        self.assertEqual(memory.read_bytes(0, 2), [0x34, 0x12])

    def test_cycle_and_access_guards_round_up_independently(self):
        for settings, write, expected in (({"read_access_ns": 45}, False, 50),
                                          ({"read_cycle_ns": 55}, False, 60),
                                          ({"write_cycle_ns": 75, "write_recovery_ns": 12}, True, 80),
                                          ({"write_pulse_ns": 35, "write_recovery_ns": 12}, True, 60)):
            with self.subTest(settings=settings):
                controller = self.boot(**settings)
                _, ticks = self.finish(controller, BusRequest(0, size_bytes=2, write=write, data=1))
                self.assertEqual(ticks[-1].time_ns - ticks[0].time_ns, expected)

    def test_direction_change_adds_full_guard_with_inactive_pins(self):
        controller = self.boot()
        first, _ = self.finish(controller, BusRequest(0, size_bytes=2))
        self.acknowledge(controller, first)
        response, ticks = self.finish(controller, BusRequest(0, size_bytes=2, write=True, data=1))
        self.assertEqual(ticks[0].phase, "TURNAROUND")
        self.assertEqual(ticks[-1].time_ns - ticks[0].time_ns, 60)
        for tick in ticks:
            if tick.phase == "TURNAROUND":
                self.assert_pins_inactive(tick.pins)
        self.acknowledge(controller, response)
        _, same_direction = self.finish(controller, BusRequest(2, size_bytes=2, write=True, data=2))
        self.assertEqual(same_direction[-1].time_ns - same_direction[0].time_ns, 40)

    def test_backpressure_is_stable_and_ack_edge_does_not_accept_another_request(self):
        memory = NvmArray(64, initial_value=0x6B)
        controller = self.boot(memory)
        response, _ = self.finish(controller, BusRequest(0, size_bytes=2))
        next_request = BusRequest(2, size_bytes=2, write=True, data=0xABCD)
        for _ in range(3):
            blocked = controller.step(request=next_request, response_ready=False)
            self.assertEqual(blocked.response, response)
            self.assertIsNone(blocked.consumed_response)
            self.assertFalse(blocked.request_accepted)
            self.assertFalse(blocked.request_ready)
            self.assert_pins_inactive(blocked.pins)
        acknowledged = controller.step(request=next_request)
        self.assertEqual(acknowledged.consumed_response, response)
        self.assertFalse(acknowledged.request_accepted)
        self.assertIsNone(acknowledged.response)
        self.assertTrue(acknowledged.request_ready)
        self.assertEqual(memory.read_bytes(2, 2), [0x6B, 0x6B])
        self.assertTrue(controller.step(request=next_request).request_accepted)

    def test_data_bus_drive_and_read_output_enable_never_conflict(self):
        controller = self.boot()
        all_ticks = []
        for request in (BusRequest(0), BusRequest(4, write=True, data=0x12345678), BusRequest(4)):
            response, ticks = self.finish(controller, request)
            all_ticks.extend(ticks)
            all_ticks.append(self.acknowledge(controller, response))
        for tick in all_ticks:
            pins = tick.pins
            self.assertFalse(pins.oe_n == 0 and pins.data_oe)
            self.assertFalse(pins.oe_n == 0 and pins.we_n == 0)
            if pins.we_n == 0:
                self.assertTrue(pins.data_oe)
                self.assertEqual(pins.ce_n, 0)
            if pins.oe_n == 0:
                self.assertFalse(pins.data_oe)
                self.assertEqual(pins.ce_n, 0)
            if tick.phase in ("IDLE", "TURNAROUND", "RESPONSE"):
                self.assert_pins_inactive(pins)

    def test_invalid_requests_return_errors_without_mutating_memory(self):
        requests = [BusRequest(-1), BusRequest(64), BusRequest(True), BusRequest(0.5),
                    BusRequest(0, size_bytes=3), BusRequest(0, size_bytes=True),
                    BusRequest(1, size_bytes=2), BusRequest(2, size_bytes=4),
                    BusRequest(0, write="write"), BusRequest(0, size_bytes=1, write=True, data=256),
                    BusRequest(0, write=True, data=-1), BusRequest(0, write=True, data=True)]
        for request in requests:
            with self.subTest(request=request):
                memory = NvmArray(64, initial_value=0x59)
                controller = self.boot(memory)
                response, ticks = self.finish(controller, request)
                self.assertIsNotNone(response.error)
                self.assertEqual(memory.read_bytes(0, 64), [0x59] * 64)
                for tick in ticks:
                    self.assert_pins_inactive(tick.pins)

    def test_invalid_write_request_does_not_change_physical_direction_history(self):
        controller = self.boot(NvmArray(64, initial_value=0x31))
        read, _ = self.finish(controller, BusRequest(0, size_bytes=2))
        self.acknowledge(controller, read)
        rejected, _ = self.finish(controller, BusRequest(0, size_bytes=1, write=True, data=256))
        self.assertEqual(rejected.error, "invalid_data")
        self.acknowledge(controller, rejected)
        _, ticks = self.finish(controller, BusRequest(2, size_bytes=2))
        self.assertEqual(ticks[0].phase, "READ")
        self.assertEqual(ticks[-1].time_ns - ticks[0].time_ns, 40)

    def test_power_cut_in_write_pulse_invalidates_only_selected_byte(self):
        memory = NvmArray(64, initial_value=0x5A)
        controller = self.boot(memory)
        controller.step(request=BusRequest(1, size_bytes=1, write=True, data=0xAB))
        cut = controller.step(power_good=False)
        self.assertEqual(cut.phase, "OFF")
        self.assertIsNone(cut.response)
        self.assert_pins_inactive(cut.pins)
        self.assertEqual(memory.read_bytes(0, 3), [0x5A, None, 0x5A])

    def test_power_cut_during_write_recovery_keeps_current_word_unknown(self):
        memory = NvmArray(64, initial_value=0x31)
        controller = self.boot(memory)
        controller.step(request=BusRequest(0, size_bytes=2, write=True, data=0xBEEF))
        controller.step()
        recovery = controller.step()
        self.assertEqual(recovery.phase, "WRITE_RECOVERY")
        controller.step(power_good=False)
        self.assertEqual(memory.read_bytes(0, 4), [None, None, 0x31, 0x31])
        controller.step(power_good=True)
        controller.fast_forward_startup()
        response, _ = self.finish(controller, BusRequest(0, size_bytes=2))
        self.assertIsNone(response.data)
        self.assertEqual(response.known_mask, 0)

    def test_interrupted_32_bit_write_retains_completed_first_word_only(self):
        memory = NvmArray(64, initial_value=0x5A)
        controller = self.boot(memory)
        tick = controller.step(request=BusRequest(0, write=True, data=0x44332211))
        for _ in range(20):
            if tick.phase == "WRITE_PULSE" and tick.pins.word_address == 1:
                break
            tick = controller.step(response_ready=False)
        else:
            self.fail("second write word did not start")
        self.assertEqual(memory.read_bytes(0, 4), [0x11, 0x22, 0x5A, 0x5A])
        controller.step(power_good=False)
        self.assertEqual(memory.read_bytes(0, 4), [0x11, 0x22, None, None])
        self.assertEqual(memory.read(0, 4), (None, 0xFFFF))

    def test_power_cut_during_read_does_not_mutate_nonvolatile_array(self):
        memory = NvmArray(64, initial_value=0xA6)
        controller = self.boot(memory)
        controller.step(request=BusRequest(0))
        controller.step(power_good=False)
        self.assertEqual(memory.read_bytes(0, 64), [0xA6] * 64)

    def test_completed_write_survives_lost_response_ack_and_power_cycle(self):
        memory = NvmArray(64, initial_value=0)
        controller = self.boot(memory)
        response, _ = self.finish(controller, BusRequest(0, size_bytes=2, write=True, data=0xCAFE))
        self.assertIsNone(response.error)
        cut = controller.step(power_good=False, response_ready=False)
        self.assertIsNone(cut.response)
        self.assertIsNone(cut.consumed_response)
        self.assertEqual(memory.read(0, 2), (0xCAFE, 0xFFFF))
        self.assertEqual(controller.step(power_good=False).phase, "OFF")
        returning = controller.step(power_good=True)
        self.assertEqual(returning.phase, "STARTUP")
        self.assert_pins_inactive(returning.pins)
        controller.fast_forward_startup()
        readback, ticks = self.finish(controller, BusRequest(0, size_bytes=2))
        self.assertEqual(ticks[0].phase, "READ")
        self.assertEqual(readback.data, 0xCAFE)

    def test_reset_cancels_write_invalidates_current_word_and_restarts_guard(self):
        memory = NvmArray(64, initial_value=0x92)
        controller = self.boot(memory)
        controller.step(request=BusRequest(0, size_bytes=2, write=True, data=0x1234))
        reset_tick = controller.step(reset=True)
        self.assertEqual(reset_tick.phase, "STARTUP")
        self.assertIsNone(reset_tick.response)
        self.assert_pins_inactive(reset_tick.pins)
        self.assertEqual(memory.read_bytes(0, 4), [None, None, 0x92, 0x92])
        held = controller.step(reset=True)
        self.assertEqual(held.phase, "STARTUP")
        self.assertFalse(held.request_ready)
        with self.assertRaises(ValueError):
            controller.fast_forward_startup()
        controller.step(reset=False)
        controller.fast_forward_startup()
        _, ticks = self.finish(controller, BusRequest(0, size_bytes=2))
        self.assertEqual(ticks[0].phase, "READ")

    def test_reset_in_second_word_recovery_preserves_completed_first_word(self):
        memory = NvmArray(64, initial_value=0x5A)
        controller = self.boot(memory)
        tick = controller.step(request=BusRequest(0, write=True, data=0x44332211))
        for _ in range(20):
            if tick.phase == "WRITE_RECOVERY" and tick.pins.word_address == 1:
                break
            tick = controller.step(response_ready=False)
        else:
            self.fail("second write word did not enter recovery")
        reset_tick = controller.step(reset=True)
        self.assertEqual(reset_tick.phase, "STARTUP")
        self.assertIsNone(reset_tick.response)
        self.assertEqual(memory.read_bytes(0, 4), [0x11, 0x22, None, None])
        controller.step(reset=False)
        controller.fast_forward_startup()
        response, _ = self.finish(controller, BusRequest(0))
        self.assertEqual(response.error, "unknown_data")
        self.assertIsNone(response.data)
        self.assertEqual(response.known_mask, 0xFFFF)


class NvmArrayTests(unittest.TestCase):
    def test_unknown_initial_state_partial_initialization_and_bit_mask(self):
        memory = NvmArray(8)
        self.assertEqual(memory.read_bytes(0, 4), [None] * 4)
        self.assertEqual(memory.read(0, 4), (None, 0))
        memory.load(1, b"\x12\x34")
        self.assertEqual(memory.read_bytes(0, 4), [None, 0x12, 0x34, None])
        self.assertEqual(memory.read(0, 4), (None, 0x00FFFF00))
        memory.load(0, b"\xAB")
        memory.load(3, b"\xCD")
        self.assertEqual(memory.read(0, 4), (0xCD3412AB, 0xFFFFFFFF))

    def test_array_bounds_and_initial_byte_validation(self):
        for capacity in (0, -2, 3, True, 4.5):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValueError):
                    NvmArray(capacity)
        for value in (-1, 256, True, 1.5):
            with self.subTest(initial_value=value):
                with self.assertRaises(ValueError):
                    NvmArray(8, initial_value=value)
        memory = NvmArray(8)
        for address, size in ((-1, 1), (8, 1), (7, 2), (0, 0), (True, 1), (0, True)):
            with self.subTest(address=address, size=size):
                with self.assertRaises(ValueError):
                    memory.read(address, size)
        with self.assertRaises(ValueError):
            memory.load(7, b"\x11\x22")


class ControllerConfigTests(unittest.TestCase):
    def test_guard_minimums_and_integer_validation(self):
        cases = [{"capacity_bytes": 0}, {"capacity_bytes": 3}, {"clock_ns": 0},
                 {"read_access_ns": 34}, {"read_cycle_ns": 34}, {"write_cycle_ns": 34},
                 {"write_pulse_ns": 19}, {"write_recovery_ns": 11}, {"turnaround_ns": 14},
                 {"startup_ns": 1_999_999}]
        cases.extend({name: True} for name in ("capacity_bytes", "clock_ns", "read_access_ns",
                                             "read_cycle_ns", "write_cycle_ns", "write_pulse_ns",
                                             "write_recovery_ns", "turnaround_ns", "startup_ns"))
        cases.extend(({"clock_ns": 10.0}, {"startup_ns": 2_000_000.0}))
        for settings in cases:
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    ControllerConfig(**settings)


if __name__ == "__main__":
    unittest.main()
