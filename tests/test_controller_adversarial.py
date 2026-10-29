"""Adversarial software checks against a byte-value and deadline oracle.

The oracle tracks known bytes independently of the controller's internal beats,
phases and event log. Passing these checks does not validate an electrical
waveform, actual programming, retention, physical atomicity, or DIMM behavior.
"""

import random
import unittest

from experiments.controller_demo import run_experiment
from simulator.controller import BusRequest, Controller, ControllerConfig, NvmArray


def rounded_ns(duration, clock):
    quotient, remainder = divmod(duration, clock)
    return (quotient + bool(remainder)) * clock


def word_duration(config, write):
    if not write:
        return rounded_ns(max(config.read_access_ns, config.read_cycle_ns), config.clock_ns)
    pulse = rounded_ns(config.write_pulse_ns, config.clock_ns)
    recovery = max(rounded_ns(config.write_recovery_ns, config.clock_ns),
                   rounded_ns(config.write_cycle_ns, config.clock_ns) - pulse)
    return pulse + recovery


def expected_after_write(values, request, guard_ns, per_word_ns, cut_offset=None):
    """Apply completed words, then invalidate a word interrupted before its end."""
    updated = values[:]
    first_word = request.address // 2
    last_word = (request.address + request.size_bytes - 1) // 2
    for ordinal, word in enumerate(range(first_word, last_word + 1)):
        start = guard_ns + ordinal * per_word_ns
        finish = start + per_word_ns
        selected = [address for address in range(request.address, request.address + request.size_bytes)
                    if address // 2 == word]
        if cut_offset is None or finish < cut_offset:
            for address in selected:
                updated[address] = (request.data >> (8 * (address - request.address))) & 255
        elif start < cut_offset <= finish:
            for address in selected:
                updated[address] = None
    return updated


class AdversarialControllerTests(unittest.TestCase):
    def check_pins(self, tick):
        pins = tick.pins
        self.assertFalse(pins.data_oe and not pins.oe_n)
        self.assertFalse(not pins.we_n and not pins.oe_n)
        if tick.phase == "READ":
            self.assertFalse(pins.ce_n)
            self.assertFalse(pins.oe_n)
            self.assertTrue(pins.we_n)
            self.assertFalse(pins.data_oe)
        elif tick.phase == "WRITE_PULSE":
            self.assertFalse(pins.ce_n)
            self.assertTrue(pins.oe_n)
            self.assertFalse(pins.we_n)
            self.assertTrue(pins.data_oe)
        elif tick.phase == "WRITE_RECOVERY":
            self.assertTrue(pins.oe_n)
            self.assertTrue(pins.we_n)
            self.assertTrue(pins.data_oe)
        else:
            self.assertEqual((pins.ce_n, pins.oe_n, pins.we_n, pins.lb_n, pins.ub_n),
                             (True, True, True, True, True))
            self.assertFalse(pins.data_oe)

    def step(self, controller, **inputs):
        edge = controller.time_ns
        tick = controller.step(**inputs)
        self.assertEqual(tick.time_ns, edge)
        self.assertEqual(controller.time_ns, edge + controller.config.clock_ns)
        self.check_pins(tick)
        return tick

    def boot(self, controller):
        first = self.step(controller)
        self.assertEqual(first.phase, "STARTUP")
        ready = controller.fast_forward_startup()
        self.assertEqual(ready.time_ns - first.time_ns,
                         rounded_ns(controller.config.startup_ns, controller.config.clock_ns))
        self.assertEqual(ready.phase, "IDLE")
        self.assertTrue(ready.request_ready)
        self.check_pins(ready)

    def check_response(self, response, request, values):
        self.assertEqual((response.address, response.size_bytes, response.write),
                         (request.address, request.size_bytes, request.write))
        if request.write:
            self.assertIsNone(response.data)
            self.assertIsNone(response.error)
            self.assertEqual(response.known_mask, (1 << (8 * request.size_bytes)) - 1)
        else:
            selected = values[request.address:request.address + request.size_bytes]
            known_mask = sum(255 << (8 * offset) for offset, value in enumerate(selected)
                             if value is not None)
            self.assertEqual(response.known_mask, known_mask)
            if None in selected:
                self.assertIsNone(response.data)
                self.assertEqual(response.error, "unknown_data")
            else:
                self.assertEqual(response.data, int.from_bytes(bytes(selected), "little"))
                self.assertIsNone(response.error)

    def hold_and_ack(self, controller, response, values, rng):
        blocked_write = BusRequest(0, size_bytes=1, write=True, data=0xFF)
        for _ in range(rng.randrange(6)):
            held = self.step(controller, request=blocked_write, response_ready=False)
            self.assertEqual(held.response, response)
            self.assertIsNone(held.consumed_response)
            self.assertFalse(held.request_accepted)
            self.assertFalse(held.request_ready)
            self.assertEqual(controller.memory.read_bytes(0, len(values)), values)
        acknowledged = self.step(controller, request=blocked_write, response_ready=True)
        self.assertEqual(acknowledged.consumed_response, response)
        self.assertIsNone(acknowledged.response)
        self.assertFalse(acknowledged.request_accepted)
        self.assertTrue(acknowledged.request_ready)
        self.assertEqual(controller.memory.read_bytes(0, len(values)), values)

    def restart_after_fault(self, controller, fault, cut, rng):
        if fault == "power_loss":
            for _ in range(rng.randrange(3)):
                self.assertEqual(self.step(controller, power_good=False).phase, "OFF")
            began = self.step(controller, power_good=True, request=BusRequest(0, write=True, data=1))
            self.assertFalse(began.request_accepted)
            deadline = began.time_ns + rounded_ns(controller.config.startup_ns, controller.config.clock_ns)
            ready = controller.fast_forward_startup()
        else:
            last_reset_time = cut.time_ns
            for _ in range(rng.randrange(3)):
                held = self.step(controller, reset=True)
                self.assertFalse(held.request_ready)
                last_reset_time = held.time_ns
            deadline = last_reset_time + rounded_ns(controller.config.startup_ns, controller.config.clock_ns)
            ready = self.step(controller, reset=False, request=BusRequest(0, write=True, data=1))
            self.assertFalse(ready.request_accepted)
            if ready.phase == "STARTUP":
                ready = controller.fast_forward_startup()
        self.assertEqual((ready.time_ns, ready.phase), (deadline, "IDLE"))
        self.assertTrue(ready.request_ready)
        self.check_pins(ready)

    def test_random_transactions_faults_and_backpressure_match_independent_byte_oracle(self):
        settings = [
            {"clock_ns": 1},
            {"clock_ns": 7, "read_access_ns": 43, "write_cycle_ns": 75,
             "write_pulse_ns": 25, "write_recovery_ns": 12, "turnaround_ns": 15},
            {"clock_ns": 11, "write_recovery_ns": 12, "turnaround_ns": 15},
            {"clock_ns": 53, "write_recovery_ns": 12},
            {"clock_ns": 2_000_001},
            {"clock_ns": 10, "read_access_ns": 55, "read_cycle_ns": 37,
             "write_pulse_ns": 31, "write_recovery_ns": 12},
        ]
        for case, overrides in enumerate(settings):
            config = ControllerConfig(capacity_bytes=64, startup_ns=2_000_000, **overrides)
            controller = Controller(config, NvmArray(64, initial_value=0xA5))
            self.boot(controller)
            rng = random.Random(8300 + case)
            values = [0xA5] * 64
            last_write = None
            for operation in range(400):
                size = rng.choice((1, 2, 4))
                address = (64 - size) if rng.random() < .25 else rng.randrange(64 // size) * size
                write = bool(rng.getrandbits(1))
                request = BusRequest(address, size, write, rng.getrandbits(size * 8))
                with self.subTest(settings=overrides, operation=operation, request=request):
                    guard = (rounded_ns(config.turnaround_ns, config.clock_ns)
                             if last_write is not None and last_write != write else 0)
                    per_word = word_duration(config, write)
                    words = 2 if size == 4 else 1
                    duration = guard + words * per_word
                    first = self.step(controller, request=request, response_ready=False)
                    self.assertTrue(first.request_accepted)
                    if rng.random() < .4:
                        cut_cycle = rng.randrange(1, duration // config.clock_ns + 4)
                        offset = cut_cycle * config.clock_ns
                        for _ in range(1, cut_cycle):
                            self.step(controller, response_ready=False)
                        self.assertEqual(controller.response is not None, offset > duration)
                        fault = rng.choice(("reset", "power_loss"))
                        cut = self.step(controller, response_ready=bool(rng.getrandbits(1)),
                                        power_good=fault != "power_loss", reset=fault == "reset")
                        self.assertEqual(cut.time_ns - first.time_ns, offset)
                        self.assertIsNone(cut.response)
                        self.assertIsNone(cut.consumed_response)
                        if write:
                            values = expected_after_write(values, request, guard, per_word, offset)
                        self.assertEqual(controller.memory.read_bytes(0, 64), values)
                        self.restart_after_fault(controller, fault, cut, rng)
                        self.assertEqual(controller.memory.read_bytes(0, 64), values)
                        last_write = None
                    else:
                        tick = first
                        for _ in range(duration // config.clock_ns):
                            self.assertIsNone(tick.response)
                            tick = self.step(controller, response_ready=False)
                        self.assertEqual(tick.time_ns - first.time_ns, duration)
                        self.assertIsNotNone(tick.response)
                        if write:
                            values = expected_after_write(values, request, guard, per_word)
                        self.check_response(tick.response, request, values)
                        self.assertEqual(controller.memory.read_bytes(0, 64), values)
                        self.hold_and_ack(controller, tick.response, values, rng)
                        last_write = write

    def test_invalid_boundary_requests_do_not_touch_cells_or_direction(self):
        controller = Controller(ControllerConfig(capacity_bytes=8), NvmArray(8, initial_value=0x19))
        self.boot(controller)
        cases = [BusRequest(8, 1, True, 1), BusRequest(7, 2, True, 1), BusRequest(6, 4, True, 1),
                 BusRequest(0, 1, True, 256), BusRequest(0, 2, True, 65536),
                 BusRequest(0, 4, True, 1 << 32), BusRequest(-2, 2, True, 1),
                 BusRequest(0, 0, True, 1), BusRequest(0, 8, True, 1)]
        values = [0x19] * 8
        rng = random.Random(9)
        for request in cases:
            with self.subTest(request=request):
                tick = self.step(controller, request=request, response_ready=False)
                self.assertTrue(tick.request_accepted)
                self.assertEqual(tick.phase, "RESPONSE")
                self.assertIsNotNone(tick.response.error)
                self.assertEqual(controller.memory.read_bytes(0, 8), values)
                self.hold_and_ack(controller, tick.response, values, rng)
        # No invalid write has touched a word, so the first real read has no guard.
        first = self.step(controller, request=BusRequest(7, 1), response_ready=False)
        self.assertEqual(first.phase, "READ")

    def test_one_clock_startup_after_reset_can_already_be_idle_on_release(self):
        config = ControllerConfig(capacity_bytes=8, clock_ns=3_000_000, startup_ns=2_000_000)
        controller = Controller(config)
        self.boot(controller)
        reset = self.step(controller, reset=True)
        released = self.step(controller, reset=False, request=BusRequest(0))
        self.assertEqual(released.time_ns - reset.time_ns, config.clock_ns)
        self.assertEqual(released.phase, "IDLE")
        self.assertTrue(released.request_ready)
        self.assertFalse(released.request_accepted)
        with self.assertRaises(ValueError):
            controller.fast_forward_startup()

    def test_demo_recovers_reset_when_one_clock_covers_the_entire_startup_guard(self):
        document = run_experiment(ControllerConfig(capacity_bytes=64, clock_ns=3_000_000,
                                                  startup_ns=2_000_000))
        self.assertEqual(document["final_clean_bytes"], [0x44, 0xAA, 0x22, 0x11])
        self.assertEqual(len(document["fault_sweep"]), 10)
        self.assertEqual(document["physical_measurements"], [])


if __name__ == "__main__":
    unittest.main()
