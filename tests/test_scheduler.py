"""Hand-calculated checks for the illustrative, non-DDR event model."""

import math
import random
import unittest

from simulator.memory_sim import Request, SimulationConfig, simulate, simulate_trace


class SchedulingTests(unittest.TestCase):
    def test_results_remain_in_input_order_after_arrival_sort(self):
        requests = [Request(100, 0), Request(0, 0), Request(50, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=1, read_ns=10))
        self.assertEqual([result.completion_ns for result in run.results], [110, 10, 60])
        self.assertEqual([result.latency_ns for result in run.results], [10, 10, 10])

    def test_fifo_serializes_reads_and_writes_on_one_bank(self):
        requests = [Request(5, 0), Request(7, 0, True), Request(9, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=1, read_ns=100, write_ns=150))
        self.assertEqual([result.start_ns for result in run.results], [5, 105, 255])
        self.assertEqual([result.completion_ns for result in run.results], [105, 255, 355])
        self.assertEqual([result.queue_ns for result in run.results], [0, 98, 246])

    def test_read_priority_is_nonpreemptive_and_only_considers_arrived_requests(self):
        requests = [Request(0, 0, True), Request(1, 64, True), Request(2, 128)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [0, 250, 150])
        self.assertEqual([result.completion_ns for result in run.results], [150, 400, 250])

    def test_read_priority_does_not_wait_for_a_future_read(self):
        requests = [Request(0, 0, True), Request(151, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [0, 151])
        self.assertEqual([result.completion_ns for result in run.results], [150, 251])

    def test_initial_read_priority_considers_all_simultaneous_arrivals(self):
        requests = [Request(0, 0, True), Request(0, 64)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [100, 0])
        self.assertEqual([result.completion_ns for result in run.results], [250, 100])

    def test_read_priority_preserves_older_write_before_same_line_read(self):
        requests = [Request(0, 64), Request(1, 0, True), Request(2, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [0, 100, 250])
        self.assertEqual([result.completion_ns for result in run.results], [100, 250, 350])

    def test_same_line_simultaneous_arrivals_preserve_input_order(self):
        requests = [Request(0, 0, True), Request(0, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [0, 150])
        self.assertEqual([result.completion_ns for result in run.results], [150, 250])

    def test_same_line_dependencies_follow_arrivals_for_unsorted_input(self):
        requests = [Request(20, 0), Request(10, 0, True), Request(0, 64)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [250, 100, 0])
        self.assertEqual([result.completion_ns for result in run.results], [350, 250, 100])

    def test_partial_accesses_in_same_line_keep_line_order(self):
        requests = [Request(0, 64, size_bytes=16), Request(1, 0, True, size_bytes=8),
                    Request(2, 16, size_bytes=8)]
        run = simulate_trace(requests, SimulationConfig(banks=1, scheduler="read-priority"))
        self.assertEqual([result.start_ns for result in run.results], [0, 100, 250])
        self.assertEqual([result.completion_ns for result in run.results], [100, 250, 350])

    def test_address_line_mapping_allows_parallel_banks(self):
        requests = [Request(0, 0), Request(0, 64), Request(0, 128), Request(0, 192)]
        run = simulate_trace(requests, SimulationConfig(banks=2, read_ns=10))
        self.assertEqual([result.bank for result in run.results], [0, 1, 0, 1])
        self.assertEqual([result.completion_ns for result in run.results], [10, 10, 20, 20])

    def test_bus_serializes_payloads_after_parallel_read_media(self):
        requests = [Request(0, 0), Request(0, 64)]
        run = simulate_trace(requests, SimulationConfig(banks=2, read_ns=100, bus_gbps=1))
        self.assertEqual([result.media_start_ns for result in run.results], [0, 0])
        self.assertEqual([result.media_finish_ns for result in run.results], [100, 100])
        self.assertEqual([result.bus_start_ns for result in run.results], [100, 164])
        self.assertEqual([result.bus_finish_ns for result in run.results], [164, 228])
        self.assertEqual([result.bus_wait_ns for result in run.results], [0, 64])
        self.assertEqual([result.completion_ns for result in run.results], [164, 228])

    def test_write_bus_precedes_write_media(self):
        requests = [Request(0, 0, True), Request(0, 64, True)]
        run = simulate_trace(requests, SimulationConfig(banks=2, write_ns=150, bus_gbps=1))
        self.assertEqual([result.bus_start_ns for result in run.results], [0, 64])
        self.assertEqual([result.bus_finish_ns for result in run.results], [64, 128])
        self.assertEqual([result.media_start_ns for result in run.results], [64, 128])
        self.assertEqual([result.media_finish_ns for result in run.results], [214, 278])
        self.assertEqual([result.completion_ns for result in run.results], [214, 278])

    def test_bank_stays_occupied_until_bus_finishes_read(self):
        requests = [Request(0, 0), Request(0, 64), Request(0, 0)]
        run = simulate_trace(requests, SimulationConfig(banks=2, read_ns=100, bus_gbps=1))
        self.assertEqual([result.start_ns for result in run.results], [0, 0, 164])
        self.assertEqual([result.completion_ns for result in run.results], [164, 228, 328])

    def test_bus_transfer_time_uses_request_bytes(self):
        requests = [Request(0, 0, size_bytes=16), Request(0, 64, size_bytes=32)]
        run = simulate_trace(requests, SimulationConfig(banks=2, read_ns=10, bus_gbps=2))
        self.assertEqual([result.bus_finish_ns - result.bus_start_ns for result in run.results], [8, 16])
        self.assertEqual([result.completion_ns for result in run.results], [18, 34])

    def test_read_priority_reorders_bus_work_that_is_already_ready(self):
        requests = [Request(0, 0, True), Request(0, 64, True), Request(0, 128)]
        fifo = simulate_trace(requests, SimulationConfig(banks=3, read_ns=10, bus_gbps=1))
        priority = simulate_trace(requests, SimulationConfig(banks=3, read_ns=10, bus_gbps=1,
                                                              scheduler="read-priority"))
        self.assertEqual([result.completion_ns for result in fifo.results], [214, 278, 192])
        self.assertEqual([result.completion_ns for result in priority.results], [214, 342, 128])

    def test_direction_change_adds_explicit_bus_turnaround(self):
        requests = [Request(0, 0, True), Request(0, 64)]
        run = simulate_trace(requests, SimulationConfig(banks=2, bus_gbps=1, turnaround_ns=7))
        self.assertEqual([result.turnaround_ns for result in run.results], [0, 7])
        self.assertEqual([result.bus_start_ns for result in run.results], [0, 107])
        self.assertEqual([result.completion_ns for result in run.results], [214, 171])
        self.assertAlmostEqual(run.summary["bus_utilization"], (64 + 64 + 7) / 214)

    def test_legacy_api_preserves_default_behavior(self):
        results = simulate([Request(5, 0), Request(5, 64, True)], banks=2)
        self.assertEqual([result.completion_ns for result in results], [105, 155])

    def test_large_absolute_timestamps_preserve_short_latency_exactly(self):
        config = SimulationConfig(banks=1, read_ns=100, bus_gbps=12.8)
        for arrival in (0, 2 ** 53, 10 ** 18):
            with self.subTest(arrival=arrival):
                request = Request(arrival, 0)
                run = simulate_trace([request], config)
                result = run.results[0]
                self.assertEqual(result.media_finish_ns - result.media_start_ns, 100)
                self.assertEqual(result.bus_finish_ns - result.bus_start_ns, 5)
                self.assertEqual(result.completion_ns - request.arrival_ns, 105)
                self.assertEqual(result.latency_ns, 105)
                self.assertEqual(run.summary["duration_ns"], 105)


class ServiceDistributionTests(unittest.TestCase):
    def test_seeded_service_samples_match_separate_read_and_write_streams(self):
        requests = [Request(0, index * 64, bool(index % 2)) for index in range(12)]
        config = SimulationConfig(read_ns=100, write_ns=150, read_jitter_ns=7,
                                  write_jitter_ns=13, seed=19)
        read_rng, write_rng = random.Random(19), random.Random(20)
        expected = [write_rng.randint(137, 163) if request.write else read_rng.randint(93, 107)
                    for request in requests]
        first = simulate_trace(requests, config)
        second = simulate_trace(requests, config)
        self.assertEqual([result.service_ns for result in first.results], expected)
        self.assertEqual(first.results, second.results)

    def test_service_samples_are_invariant_to_bank_count(self):
        requests = [Request(index % 3, index * 64, bool(index % 2)) for index in range(40)]
        services = []
        for banks in (1, 4, 16):
            config = SimulationConfig(banks=banks, read_jitter_ns=30, write_jitter_ns=20, seed=5)
            services.append([result.service_ns for result in simulate_trace(requests, config).results])
        self.assertEqual(services[0], services[1])
        self.assertEqual(services[0], services[2])

    def test_zero_jitter_keeps_exact_configured_service_times(self):
        run = simulate_trace([Request(0, 0), Request(0, 64, True)],
                             SimulationConfig(read_ns=17, write_ns=31))
        self.assertEqual([result.service_ns for result in run.results], [17, 31])

    def test_negative_seed_is_supported_and_reproducible(self):
        requests = [Request(0, index * 64, bool(index % 2)) for index in range(12)]
        config = SimulationConfig(read_ns=11, write_ns=23, read_jitter_ns=3,
                                  write_jitter_ns=5, seed=-17)
        read_rng, write_rng = random.Random(-17), random.Random(-16)
        expected = [write_rng.randint(18, 28) if request.write else read_rng.randint(8, 14)
                    for request in requests]
        first = simulate_trace(requests, config)
        self.assertEqual([result.service_ns for result in first.results], expected)
        self.assertEqual(first.results, simulate_trace(requests, config).results)


class ResourceInvariantTests(unittest.TestCase):
    def test_mixed_jittered_traces_preserve_resource_and_latency_accounting(self):
        rng = random.Random(91)
        requests = [Request(rng.randrange(31), rng.randrange(16) * 64,
                            bool(rng.getrandbits(1)), rng.choice((8, 16, 32, 64)))
                    for _ in range(80)]
        for policy in ("fifo", "read-priority"):
            for bus_gbps in (.125, 3.2):
                with self.subTest(policy=policy, bus_gbps=bus_gbps):
                    config = SimulationConfig(banks=4, read_ns=19, write_ns=31,
                                              read_jitter_ns=5, write_jitter_ns=7,
                                              bus_gbps=bus_gbps, turnaround_ns=3,
                                              scheduler=policy, seed=17)
                    run = simulate_trace(requests, config)
                    self.assertEqual(len(run.results), len(requests))
                    bank_intervals = [[] for _ in range(config.banks)]
                    media_intervals = [[] for _ in range(config.banks)]
                    bus_intervals = []
                    for request, result in zip(requests, run.results):
                        self.assertGreaterEqual(result.start_ns, request.arrival_ns)
                        self.assertGreaterEqual(result.bus_wait_ns, result.turnaround_ns)
                        self.assertAlmostEqual(result.queue_ns, result.start_ns - request.arrival_ns)
                        self.assertAlmostEqual(result.service_ns,
                                               result.media_finish_ns - result.media_start_ns)
                        transfer_ns = request.size_bytes / config.bus_gbps
                        self.assertAlmostEqual(result.bus_finish_ns - result.bus_start_ns, transfer_ns)
                        # bus_wait_ns includes direction turnaround, so count it once.
                        self.assertAlmostEqual(result.latency_ns,
                                               result.queue_ns + result.service_ns
                                               + result.bus_wait_ns + transfer_ns)
                        if request.write:
                            self.assertEqual(result.media_start_ns, result.bus_finish_ns)
                            self.assertEqual(result.completion_ns, result.media_finish_ns)
                        else:
                            self.assertEqual(result.media_start_ns, result.start_ns)
                            self.assertGreaterEqual(result.bus_start_ns, result.media_finish_ns)
                            self.assertEqual(result.completion_ns, result.bus_finish_ns)
                        bank_intervals[result.bank].append((result.start_ns, result.completion_ns))
                        media_intervals[result.bank].append((result.media_start_ns, result.media_finish_ns))
                        bus_intervals.append((result.bus_start_ns - result.turnaround_ns, result.bus_finish_ns))
                    for intervals in [*bank_intervals, *media_intervals, bus_intervals]:
                        ordered = sorted(intervals)
                        for earlier, later in zip(ordered, ordered[1:]):
                            self.assertLessEqual(earlier[1], later[0] + 1e-9)
                    self.assertLessEqual(run.summary["payload_gbps"], config.bus_gbps + 1e-9)
                    for name in ("bank_media_utilization", "bank_occupied_utilization"):
                        for utilization in run.summary[name]:
                            self.assertGreaterEqual(utilization, 0)
                            self.assertLessEqual(utilization, 1 + 1e-9)
                    self.assertLessEqual(run.summary["bus_utilization"], 1 + 1e-9)


class EnduranceTests(unittest.TestCase):
    def test_repeated_line_writes_use_line_granularity_and_amplification(self):
        requests = [Request(0, 0, True, 8), Request(0, 16, True, 8),
                    Request(0, 0), Request(0, 64, True)]
        run = simulate_trace(requests, SimulationConfig(banks=1, endurance_cycles=3,
                                                        write_amplification=2))
        self.assertEqual([result.write_cycles for result in run.results], [2, 4, 0, 2])
        self.assertEqual([result.endurance_exceeded for result in run.results], [False, True, False, False])
        self.assertEqual(run.summary["max_line_write_cycles"], 4)
        self.assertEqual(run.summary["worn_lines"], 1)
        self.assertEqual(run.summary["over_budget_writes"], 1)
        self.assertEqual(run.summary["write_cycles_total"], 6)

    def test_exact_endurance_budget_is_allowed_and_accounting_continues(self):
        requests = [Request(0, 0, True) for _ in range(4)]
        run = simulate_trace(requests, SimulationConfig(banks=1, endurance_cycles=2))
        self.assertEqual([result.write_cycles for result in run.results], [1, 2, 3, 4])
        self.assertEqual([result.endurance_exceeded for result in run.results], [False, False, True, True])
        self.assertEqual(run.summary["over_budget_writes"], 2)
        self.assertEqual(run.summary["worn_lines"], 1)

    def test_reads_do_not_consume_write_cycles(self):
        run = simulate_trace([Request(0, 0), Request(0, 0)], SimulationConfig(endurance_cycles=1))
        self.assertEqual(run.summary["write_cycles_total"], 0)
        self.assertEqual(run.summary["max_line_write_cycles"], 0)
        self.assertEqual(run.summary["over_budget_writes"], 0)


class SummaryTests(unittest.TestCase):
    def test_empty_trace_has_zero_totals_and_undefined_latency(self):
        run = simulate_trace([])
        self.assertEqual(run.results, [])
        self.assertEqual(run.summary["count"], 0)
        self.assertEqual(run.summary["duration_ns"], 0)
        self.assertEqual(run.summary["payload_gbps"], 0)
        self.assertEqual(run.summary["reads"]["count"], 0)
        self.assertIsNone(run.summary["reads"]["mean_ns"])
        self.assertIsNone(run.summary["writes"]["p99_ns"])
        self.assertIsNone(run.summary["energy_nj"])

    def test_read_write_bandwidth_and_latency_use_simulated_elapsed_time(self):
        requests = [Request(10, 0), Request(10, 64, True)]
        run = simulate_trace(requests, SimulationConfig(banks=2, read_ns=100, write_ns=150))
        summary = run.summary
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["duration_ns"], 150)
        self.assertEqual(summary["payload_bytes"], 128)
        self.assertEqual(summary["read_bytes"], 64)
        self.assertEqual(summary["write_bytes"], 64)
        self.assertAlmostEqual(summary["payload_gbps"], 128 / 150)
        self.assertAlmostEqual(summary["read_gbps"], 64 / 150)
        self.assertAlmostEqual(summary["write_gbps"], 64 / 150)
        for key, latency in (("reads", 100), ("writes", 150)):
            self.assertEqual(summary[key]["count"], 1)
            for statistic in ("mean_ns", "p50_ns", "p95_ns", "p99_ns", "max_ns", "mean_service_ns"):
                self.assertEqual(summary[key][statistic], latency)
            self.assertEqual(summary[key]["mean_queue_ns"], 0)
            self.assertEqual(summary[key]["mean_bus_wait_ns"], 0)

    def test_bank_and_bus_utilization_have_separate_denominators(self):
        run = simulate_trace([Request(0, 0), Request(0, 64)],
                             SimulationConfig(banks=2, read_ns=100, bus_gbps=1))
        self.assertEqual(len(run.summary["bank_media_utilization"]), 2)
        self.assertEqual(len(run.summary["bank_occupied_utilization"]), 2)
        for utilization in run.summary["bank_media_utilization"]:
            self.assertAlmostEqual(utilization, 100 / 228)
        self.assertAlmostEqual(run.summary["bank_occupied_utilization"][0], 164 / 228)
        self.assertAlmostEqual(run.summary["bank_occupied_utilization"][1], 1)
        self.assertAlmostEqual(run.summary["bus_utilization"], 128 / 228)

    def test_energy_estimate_uses_operation_payload_and_elapsed_time_assumptions(self):
        run = simulate_trace([Request(0, 0), Request(0, 64, True)],
                             SimulationConfig(banks=2, read_ns=100, write_ns=150,
                                              read_energy_nj=2, write_energy_nj=3,
                                              bus_energy_pj_per_byte=10, idle_power_mw=4))
        self.assertAlmostEqual(run.summary["energy_nj"], 2 + 3 + 128 * 10 / 1000 + 150 * 4 / 1000)

    def test_missing_energy_assumptions_leave_energy_unestimated(self):
        run = simulate_trace([Request(0, 0)], SimulationConfig(read_energy_nj=2))
        self.assertIsNone(run.summary["energy_nj"])

    def test_media_cost_uses_assumed_capacity_in_decimal_gigabytes(self):
        run = simulate_trace([], SimulationConfig(capacity_bytes=1_000_000_000, cost_per_gb=7))
        self.assertEqual(run.summary["cost_assumption"]["usd_per_gb"], 7)
        self.assertEqual(run.summary["cost_assumption"]["assumed_media_cost_usd"], 7)


class ValidationTests(unittest.TestCase):
    def assert_config_rejected(self, **settings):
        with self.assertRaises(ValueError):
            simulate_trace([], SimulationConfig(**settings))

    def test_invalid_config_values_are_rejected(self):
        invalid = [
            {"banks": 0}, {"banks": True}, {"banks": 1.5},
            {"line_bytes": 0}, {"line_bytes": True},
            {"read_ns": 0}, {"write_ns": -1}, {"read_ns": True},
            {"read_jitter_ns": -1}, {"write_jitter_ns": 150}, {"read_jitter_ns": 100},
            {"read_jitter_ns": True}, {"bus_gbps": -1}, {"bus_gbps": math.inf},
            {"bus_gbps": math.nan}, {"turnaround_ns": -1}, {"turnaround_ns": True},
            {"scheduler": "unknown"}, {"seed": True}, {"capacity_bytes": 0},
            {"capacity_bytes": True}, {"endurance_cycles": 0}, {"endurance_cycles": True},
            {"write_amplification": 0}, {"write_amplification": math.inf},
            {"read_energy_nj": -1}, {"write_energy_nj": math.nan},
            {"bus_energy_pj_per_byte": math.inf}, {"idle_power_mw": -1},
            {"cost_per_gb": math.nan},
        ]
        for settings in invalid:
            with self.subTest(settings=settings):
                self.assert_config_rejected(**settings)

    def test_invalid_requests_are_rejected(self):
        invalid = [Request(-1, 0), Request(0, -1), Request(True, 0), Request(0, True),
                   Request(0.5, 0), Request(0, 0.5), Request(0, 0, "write"),
                   Request(0, 0, size_bytes=0), Request(0, 0, size_bytes=True),
                   Request(0, 0, size_bytes=1.5), Request(0, 0, size_bytes=65),
                   Request(0, 63, size_bytes=2)]
        for request in invalid:
            with self.subTest(request=request):
                with self.assertRaises(ValueError):
                    simulate_trace([request])

    def test_request_must_fit_capacity_even_when_line_is_in_range(self):
        with self.assertRaises(ValueError):
            simulate_trace([Request(0, 64)], SimulationConfig(capacity_bytes=100))
        with self.assertRaises(ValueError):
            simulate_trace([Request(0, 128, size_bytes=1)], SimulationConfig(capacity_bytes=128))
        run = simulate_trace([Request(0, 64, size_bytes=36)], SimulationConfig(capacity_bytes=100))
        self.assertEqual(len(run.results), 1)

    def test_tiny_finite_bus_rate_rejects_out_of_range_derived_metrics(self):
        with self.assertRaises(ValueError):
            simulate_trace([Request(0, 0)], SimulationConfig(bus_gbps=1e-309))

    def test_finite_energy_inputs_reject_overflowing_energy_total(self):
        config = SimulationConfig(banks=1, read_energy_nj=1e308, write_energy_nj=0,
                                  bus_energy_pj_per_byte=0, idle_power_mw=0)
        with self.assertRaises(ValueError):
            simulate_trace([Request(0, 0), Request(0, 0)], config)


if __name__ == "__main__":
    unittest.main()
