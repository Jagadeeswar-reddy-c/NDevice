"""Deterministic adversarial checks of scheduling and accounting contracts."""

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
import random
import unittest

from simulator.memory_sim import Request, SimulationConfig, simulate_trace
from simulator.workloads import generate_workload


class SimulatorAdversarialTests(unittest.TestCase):
    def assert_disjoint(self, intervals):
        ordered = sorted(intervals)
        for previous, following in zip(ordered, ordered[1:]):
            self.assertLessEqual(previous[1], following[0])

    def check_run(self, requests, config, run):
        self.assertEqual(len(run.results), len(requests))
        rate = Fraction(str(config.bus_gbps)) if config.bus_gbps is not None else None
        bank_intervals = defaultdict(list)
        media_intervals = defaultdict(list)
        line_requests = defaultdict(list)
        bus_intervals = []
        for index, (request, result) in enumerate(zip(requests, run.results)):
            self.assertEqual(result.bank, request.address // config.line_bytes % config.banks)
            self.assertGreaterEqual(result.start_ns, request.arrival_ns)
            self.assertEqual(result.queue_ns, result.start_ns - request.arrival_ns)
            self.assertEqual(result.media_finish_ns - result.media_start_ns, result.service_ns)
            center = config.write_ns if request.write else config.read_ns
            jitter = config.write_jitter_ns if request.write else config.read_jitter_ns
            self.assertLessEqual(center - jitter, result.service_ns)
            self.assertLessEqual(result.service_ns, center + jitter)
            transfer = Fraction(request.size_bytes) / rate if rate is not None else 0
            self.assertEqual(result.bus_finish_ns - result.bus_start_ns, transfer)
            self.assertGreaterEqual(result.bus_wait_ns, result.turnaround_ns)
            self.assertEqual(result.latency_ns, result.completion_ns - request.arrival_ns)
            self.assertEqual(result.latency_ns,
                             result.queue_ns + result.service_ns + result.bus_wait_ns + transfer)
            if request.write:
                self.assertGreaterEqual(result.bus_start_ns - result.turnaround_ns, result.start_ns)
                self.assertEqual(result.media_start_ns, result.bus_finish_ns)
                self.assertEqual(result.completion_ns, result.media_finish_ns)
            else:
                self.assertEqual(result.media_start_ns, result.start_ns)
                self.assertGreaterEqual(result.bus_start_ns - result.turnaround_ns, result.media_finish_ns)
                self.assertEqual(result.completion_ns, result.bus_finish_ns)
            bank_intervals[result.bank].append((result.start_ns, result.completion_ns, index))
            media_intervals[result.bank].append((result.media_start_ns, result.media_finish_ns, index))
            bus_intervals.append((result.bus_start_ns - result.turnaround_ns, result.bus_finish_ns, index))
            line_requests[request.address // config.line_bytes].append(index)
        for intervals in [*bank_intervals.values(), *media_intervals.values(), bus_intervals]:
            self.assert_disjoint(intervals)
        for indices in line_requests.values():
            order = sorted(indices, key=lambda index: (requests[index].arrival_ns, index))
            for previous, following in zip(order, order[1:]):
                self.assertLessEqual(run.results[previous].completion_ns, run.results[following].start_ns)
        if rate is not None:
            bus_order = [interval[2] for interval in sorted(bus_intervals)]
            for position, index in enumerate(bus_order):
                expected = (config.turnaround_ns if position and
                            requests[bus_order[position - 1]].write != requests[index].write else 0)
                self.assertEqual(run.results[index].turnaround_ns, expected)
            self.assertLessEqual(run.summary["payload_gbps"], float(rate) + 1e-12)
        duration = max(result.completion_ns for result in run.results) - min(r.arrival_ns for r in requests)
        self.assertAlmostEqual(run.summary["duration_ns"], float(duration))
        self.assertAlmostEqual(run.summary["payload_gbps"], sum(r.size_bytes for r in requests) / duration)
        for key in ("bank_media_utilization", "bank_occupied_utilization"):
            self.assertEqual(len(run.summary[key]), config.banks)
            for utilization in run.summary[key]:
                self.assertGreaterEqual(utilization, 0)
                self.assertLessEqual(utilization, 1 + 1e-12)
        self.assertGreaterEqual(run.summary["bus_utilization"], 0)
        self.assertLessEqual(run.summary["bus_utilization"], 1 + 1e-12)

        expected_cycles = defaultdict(int)
        exceeded = 0
        for index in sorted(range(len(requests)), key=lambda i: (requests[i].arrival_ns, i)):
            request, result = requests[index], run.results[index]
            if request.write:
                line = request.address // config.line_bytes
                expected_cycles[line] += config.write_amplification
                self.assertEqual(result.write_cycles, expected_cycles[line])
                crossing = expected_cycles[line] > config.endurance_cycles
                self.assertEqual(result.endurance_exceeded, crossing)
                exceeded += crossing
            else:
                self.assertEqual(result.write_cycles, 0)
                self.assertFalse(result.endurance_exceeded)
        self.assertEqual(run.summary["write_cycles_total"], sum(expected_cycles.values()))
        self.assertEqual(run.summary["written_lines"], len(expected_cycles))
        self.assertEqual(run.summary["max_line_write_cycles"], max(expected_cycles.values(), default=0))
        self.assertEqual(run.summary["over_budget_writes"], exceeded)
        self.assertEqual(run.summary["worn_lines"],
                         sum(cycles > config.endurance_cycles for cycles in expected_cycles.values()))
        read_count = sum(not request.write for request in requests)
        write_count = len(requests) - read_count
        energy = (read_count * config.read_energy_nj
                  + write_count * config.write_energy_nj * config.write_amplification
                  + sum(r.size_bytes for r in requests) * config.bus_energy_pj_per_byte / 1000
                  + duration * config.idle_power_mw / 1000)
        self.assertAlmostEqual(run.summary["energy_nj"], float(energy))

    def test_randomized_unsorted_overlapping_traces_obey_exact_invariants(self):
        for case in range(24):
            rng = random.Random(2000 + case)
            line_bytes = rng.choice((16, 64, 128))
            base_time = 2 ** 100 if case % 4 == 0 else 0
            requests = []
            for _ in range(50):
                size = rng.randint(1, line_bytes)
                address = rng.randrange(9) * line_bytes + rng.randrange(line_bytes - size + 1)
                requests.append(Request(base_time + rng.randrange(15), address,
                                        bool(rng.getrandbits(1)), size))
            requests.extend((Request(base_time, 0, True, 2), Request(base_time, 1, False, 1)))
            rng.shuffle(requests)
            for scheduler in ("fifo", "read-priority"):
                for banks in (1, 3, 7):
                    with self.subTest(case=case, scheduler=scheduler, banks=banks):
                        config = SimulationConfig(
                            banks=banks, line_bytes=line_bytes, read_ns=17, write_ns=29,
                            read_jitter_ns=16, write_jitter_ns=28,
                            bus_gbps=(None, .3, 1.1, 12.8)[case % 4],
                            turnaround_ns=case % 5, scheduler=scheduler, seed=case,
                            capacity_bytes=line_bytes * 9, endurance_cycles=5,
                            write_amplification=1 + case % 3,
                            read_energy_nj=2.3, write_energy_nj=5.6,
                            bus_energy_pj_per_byte=7.1, idle_power_mw=3.2,
                        )
                        self.check_run(requests, config, simulate_trace(requests, config))

    def test_single_bank_matches_an_independent_serial_reference(self):
        rng = random.Random(77)
        requests = [Request(rng.randrange(20), rng.randrange(6) * 64,
                            bool(rng.getrandbits(1)), rng.randrange(1, 65)) for _ in range(35)]
        for policy in ("fifo", "read-priority"):
            config = SimulationConfig(banks=1, scheduler=policy, read_ns=7, write_ns=11,
                                      bus_gbps=1.3, turnaround_ns=4)
            remaining = set(range(len(requests)))
            time = min(request.arrival_ns for request in requests)
            last_write = None
            expected = {}
            while remaining:
                eligible = []
                for index in remaining:
                    request = requests[index]
                    older = any(requests[other].address // 64 == request.address // 64 and
                                (requests[other].arrival_ns, other) < (request.arrival_ns, index)
                                for other in remaining)
                    if request.arrival_ns <= time and not older:
                        eligible.append(index)
                if not eligible:
                    time = min(requests[index].arrival_ns for index in remaining)
                    continue
                index = min(eligible, key=lambda i: (
                    requests[i].write if policy == "read-priority" else False,
                    requests[i].arrival_ns, i))
                request = requests[index]
                start = time
                turn = config.turnaround_ns if last_write is not None and request.write != last_write else 0
                time += (config.write_ns if request.write else config.read_ns)
                time += Fraction(request.size_bytes) / Fraction("1.3") + turn
                expected[index] = (start, time)
                last_write = request.write
                remaining.remove(index)
            run = simulate_trace(requests, config)
            self.assertEqual([(r.start_ns, r.completion_ns) for r in run.results],
                             [expected[index] for index in range(len(requests))])

    def test_service_draws_do_not_depend_on_banks_policy_bus_or_absolute_time(self):
        requests = generate_workload(requests=75, seed=8, arrival_gap_ns=0,
                                     working_set_bytes=512, write_ratio=.4)
        config = SimulationConfig(read_ns=31, write_ns=43, read_jitter_ns=30,
                                  write_jitter_ns=42, seed=29)
        baseline = simulate_trace(requests, config)
        for banks in (1, 2, 9):
            for policy in ("fifo", "read-priority"):
                alternate = simulate_trace(requests, replace(config, banks=banks, scheduler=policy,
                                                            bus_gbps=.7, turnaround_ns=9))
                self.assertEqual([r.service_ns for r in baseline.results],
                                 [r.service_ns for r in alternate.results])
        shift = 2 ** 120
        shifted = [replace(request, arrival_ns=request.arrival_ns + shift) for request in requests]
        shifted_run = simulate_trace(shifted, config)
        self.assertEqual(baseline.summary, shifted_run.summary)
        for original, translated in zip(baseline.results, shifted_run.results):
            self.assertEqual(translated.start_ns, original.start_ns + shift)
            self.assertEqual(translated.completion_ns, original.completion_ns + shift)
            self.assertEqual(translated.latency_ns, original.latency_ns)

    def test_full_hotset_does_not_round_above_large_working_set(self):
        working_set = ((1 << 53) + 3) * 64
        workload = generate_workload(requests=5, locality="hotspot", working_set_bytes=working_set,
                                     hotset_fraction=1.0, hot_probability=0)
        self.assertTrue(all(0 <= request.address <= working_set - 64 for request in workload))

    def test_large_integer_geometry_does_not_require_float_conversion(self):
        workload = generate_workload(requests=3, locality="sequential", working_set_bytes=64 * 10 ** 400)
        self.assertEqual([request.address for request in workload], [0, 64, 128])
        hot = generate_workload(requests=3, locality="hotspot", working_set_bytes=64 * 10 ** 400,
                                hotset_fraction=.1, hot_probability=1)
        self.assertTrue(all(request.address < 64 * 10 ** 399 for request in hot))

    def test_hotset_fraction_uses_displayed_decimal_meaning(self):
        workload = generate_workload(requests=30, locality="hotspot", working_set_bytes=640,
                                     hotset_fraction=.1, hot_probability=1)
        self.assertEqual({request.address for request in workload}, {0})

    def test_empty_trace_with_known_zero_energy_has_finite_zero_accounting(self):
        run = simulate_trace([], SimulationConfig(bus_gbps=.3, turnaround_ns=7,
                                                 endurance_cycles=1, read_energy_nj=0,
                                                 write_energy_nj=0, bus_energy_pj_per_byte=0,
                                                 idle_power_mw=0))
        self.assertEqual(run.summary["energy_nj"], 0)
        self.assertEqual(run.summary["bus_utilization"], 0)
        self.assertEqual(run.summary["bank_media_utilization"], [0] * 4)
        self.assertEqual(run.summary["over_budget_writes"], 0)


if __name__ == "__main__":
    unittest.main()
