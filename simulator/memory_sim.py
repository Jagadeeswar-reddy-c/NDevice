"""Illustrative P8S NVM-1 event model, not DDR timing or hardware data.

One transaction occupies each bank until completion. Reads use media then the
shared half-duplex payload bus; writes use the bus then media. No DRAM or payload
cache is modeled. Timing, energy and endurance inputs are assumptions.
"""
from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import random
from collections import deque
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from typing import Iterable


CLASSIFICATION = "illustrative simulation; not hardware measurements"
Time = int | Fraction


def _integer(name: str, value: int, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _finite(name: str, value: float, minimum: float = 0) -> None:
    try:
        valid = (not isinstance(value, bool) and isinstance(value, (int, float))
                 and math.isfinite(value) and value >= minimum)
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError(f"{name} must be finite and >= {minimum}")


@dataclass(frozen=True)
class Request:
    arrival_ns: int
    address: int
    write: bool = False
    size_bytes: int = 64


@dataclass(frozen=True)
class Result:
    completion_ns: Time
    latency_ns: Time
    bank: int
    start_ns: Time = 0
    service_ns: int = 0
    queue_ns: Time = 0
    media_start_ns: Time = 0
    media_finish_ns: Time = 0
    bus_start_ns: Time = 0
    bus_finish_ns: Time = 0
    bus_wait_ns: Time = 0
    turnaround_ns: int = 0
    write_cycles: int = 0
    endurance_exceeded: bool = False


@dataclass(frozen=True)
class SimulationConfig:
    banks: int = 4
    read_ns: int = 100
    write_ns: int = 150
    line_bytes: int = 64
    read_jitter_ns: int = 0
    write_jitter_ns: int = 0
    bus_gbps: float | None = None
    turnaround_ns: int = 0
    scheduler: str = "fifo"
    seed: int = 1
    capacity_bytes: int | None = None
    endurance_cycles: int | None = None
    write_amplification: int = 1
    read_energy_nj: float | None = None
    write_energy_nj: float | None = None
    bus_energy_pj_per_byte: float | None = None
    idle_power_mw: float | None = None
    cost_per_gb: float | None = None

    def __post_init__(self) -> None:
        for name in ("banks", "read_ns", "write_ns", "line_bytes", "write_amplification"):
            _integer(name, getattr(self, name), 1)
        for name in ("read_jitter_ns", "write_jitter_ns", "turnaround_ns"):
            _integer(name, getattr(self, name))
        if type(self.seed) is not int:
            raise ValueError("seed must be an integer")
        if self.read_jitter_ns >= self.read_ns or self.write_jitter_ns >= self.write_ns:
            raise ValueError("latency jitter must be smaller than its service latency")
        if self.scheduler not in ("fifo", "read-priority"):
            raise ValueError("scheduler must be fifo or read-priority")
        if self.bus_gbps is not None:
            _finite("bus_gbps", self.bus_gbps)
            if self.bus_gbps == 0:
                raise ValueError("bus_gbps must be positive, or None for unlimited")
        if self.capacity_bytes is not None:
            _integer("capacity_bytes", self.capacity_bytes, 1)
        if self.endurance_cycles is not None:
            _integer("endurance_cycles", self.endurance_cycles, 1)
        for name in ("read_energy_nj", "write_energy_nj", "bus_energy_pj_per_byte",
                     "idle_power_mw", "cost_per_gb"):
            value = getattr(self, name)
            if value is not None:
                _finite(name, value)


@dataclass(frozen=True)
class SimulationRun:
    config: SimulationConfig
    results: list[Result]
    summary: dict


def _latency_summary(results: list[Result]) -> dict:
    if not results:
        return dict(count=0, mean_ns=None, p50_ns=None, p95_ns=None, p99_ns=None,
                    max_ns=None, mean_service_ns=None, mean_queue_ns=None,
                    mean_bus_wait_ns=None)
    latencies = sorted(result.latency_ns for result in results)
    count = len(results)
    def percentile(fraction: float) -> float:
        return latencies[math.ceil(count * fraction) - 1]
    return dict(count=count, mean_ns=sum(latencies) / count, p50_ns=percentile(.5),
                p95_ns=percentile(.95), p99_ns=percentile(.99), max_ns=latencies[-1],
                mean_service_ns=sum(r.service_ns for r in results) / count,
                mean_queue_ns=sum(r.queue_ns for r in results) / count,
                mean_bus_wait_ns=sum(r.bus_wait_ns for r in results) / count)


def _summarize(requests: list[Request], results: list[Result],
               config: SimulationConfig, cycles: dict[int, int]) -> dict:
    duration = (max(r.completion_ns for r in results)
                - min(r.arrival_ns for r in requests)) if results else 0
    read_results = [r for req, r in zip(requests, results) if not req.write]
    write_results = [r for req, r in zip(requests, results) if req.write]
    read_bytes = sum(req.size_bytes for req in requests if not req.write)
    write_bytes = sum(req.size_bytes for req in requests if req.write)
    payload_bytes = read_bytes + write_bytes
    media = [0.0] * config.banks
    occupied = [0] * config.banks
    for result in results:
        media[result.bank] += result.service_ns
        occupied[result.bank] += result.completion_ns - result.start_ns
    bus_time = sum(r.bus_finish_ns - r.bus_start_ns + r.turnaround_ns for r in results)
    energy_inputs = (config.read_energy_nj, config.write_energy_nj,
                     config.bus_energy_pj_per_byte, config.idle_power_mw)
    energy = None
    if all(value is not None for value in energy_inputs):
        energy = (len(read_results) * config.read_energy_nj
                  + len(write_results) * config.write_energy_nj * config.write_amplification
                  + payload_bytes * config.bus_energy_pj_per_byte / 1000
                  + duration * config.idle_power_mw / 1000)
    cost = None
    if config.cost_per_gb is not None and config.capacity_bytes is not None:
        cost = dict(usd_per_gb=config.cost_per_gb,
                    assumed_media_cost_usd=config.capacity_bytes / 1e9 * config.cost_per_gb,
                    excludes="controller, PCB, ECC, packaging, yield and qualification")
    max_cycles = max(cycles.values(), default=0)
    return dict(
        count=len(results), duration_ns=duration,
        traffic_horizon_ns=(max(r.arrival_ns for r in requests)
                            - min(r.arrival_ns for r in requests)) if requests else 0,
        payload_bytes=payload_bytes, read_bytes=read_bytes, write_bytes=write_bytes,
        payload_gbps=payload_bytes / duration if duration else 0,
        read_gbps=read_bytes / duration if duration else 0,
        write_gbps=write_bytes / duration if duration else 0,
        reads=_latency_summary(read_results), writes=_latency_summary(write_results),
        all_requests=_latency_summary(results),
        bank_media_utilization=[value / duration if duration else 0 for value in media],
        bank_occupied_utilization=[value / duration if duration else 0 for value in occupied],
        bus_utilization=bus_time / duration if duration else 0,
        written_lines=len(cycles), write_cycles_total=sum(cycles.values()),
        max_line_write_cycles=max_cycles,
        worn_lines=sum(value > config.endurance_cycles for value in cycles.values())
                   if config.endurance_cycles is not None else None,
        over_budget_writes=sum(r.endurance_exceeded for r in write_results)
                           if config.endurance_cycles is not None else None,
        remaining_hottest_line_cycles=max(0, config.endurance_cycles - max_cycles)
                                      if config.endurance_cycles is not None else None,
        capacity_bytes=config.capacity_bytes, energy_nj=energy, cost_assumption=cost,
    )


def simulate_trace(requests: Iterable[Request],
                   config: SimulationConfig = SimulationConfig()) -> SimulationRun:
    """Run a reproducible, work-conserving event simulation.

    FIFO and read-priority select only already-arrived/ready requests and never
    preempt active phases. Per-line arrival order is preserved; priority applies
    across independent lines. Read-priority has no starvation bound. Results retain
    input order, even for unsorted arrivals. An over-budget write is flagged, but
    no bit error or failed operation is invented from an assumed cycle limit.
    """
    if not isinstance(config, SimulationConfig):
        raise ValueError("config must be a SimulationConfig")
    requests = list(requests)
    for req in requests:
        if not isinstance(req, Request):
            raise ValueError("each request must be a Request")
        _integer("arrival_ns", req.arrival_ns)
        _integer("address", req.address)
        _integer("size_bytes", req.size_bytes, 1)
        if type(req.write) is not bool:
            raise ValueError("write must be a bool")
        if req.address % config.line_bytes + req.size_bytes > config.line_bytes:
            raise ValueError("request must fit one modeled line; split crossing requests")
        if config.capacity_bytes is not None and req.address + req.size_bytes > config.capacity_bytes:
            raise ValueError("request exceeds capacity_bytes")

    # Sample before scheduling, keeping cell draws identical across bank sweeps.
    read_rng, write_rng = random.Random(config.seed), random.Random(config.seed + 1)
    state = []
    # Exact rational event times preserve sub-ns transfers at large timestamps.
    # A decimal GB/s input is interpreted by its displayed decimal representation.
    bus_rate = Fraction(str(config.bus_gbps)) if config.bus_gbps is not None else None
    events: list[tuple[Time, str, int]] = []
    queues: list[list[tuple[bool, int, int]]] = [[] for _ in range(config.banks)]
    # Only each line's oldest outstanding request is eligible for bank selection.
    # Including its active request prevents later reads bypassing an older write.
    line_pending: dict[int, deque[int]] = {}
    active: list[int | None] = [None] * config.banks
    bus_ready: list[tuple[bool, Time, int]] = []
    bus_active: int | None = None
    last_write: bool | None = None
    results: list[Result | None] = [None] * len(requests)
    cycles: dict[int, int] = {}
    for index, req in enumerate(requests):
        base, jitter, rng = ((config.write_ns, config.write_jitter_ns, write_rng)
                             if req.write else (config.read_ns, config.read_jitter_ns, read_rng))
        service = rng.randint(base - jitter, base + jitter)
        state.append(dict(bank=(req.address // config.line_bytes) % config.banks,
                          service_ns=service))
        heapq.heappush(events, (req.arrival_ns, "arrival", index))

    def start_media(index: int, time: Time) -> None:
        record = state[index]
        record["media_start_ns"] = time
        record["media_finish_ns"] = time + record["service_ns"]
        heapq.heappush(events, (record["media_finish_ns"], "media", index))

    def ready_bus(index: int, time: Time) -> None:
        state[index]["bus_ready_ns"] = time
        priority = requests[index].write if config.scheduler == "read-priority" else False
        heapq.heappush(bus_ready, (priority, time, index))

    def ready_bank(index: int) -> None:
        req = requests[index]
        priority = req.write if config.scheduler == "read-priority" else False
        heapq.heappush(queues[state[index]["bank"]], (priority, req.arrival_ns, index))

    def finish(index: int, time: Time) -> None:
        req, record = requests[index], state[index]
        line = req.address // config.line_bytes
        write_cycles = 0
        if req.write:
            cycles[line] = cycles.get(line, 0) + config.write_amplification
            write_cycles = cycles[line]
        results[index] = Result(
            completion_ns=time, latency_ns=time - req.arrival_ns, bank=record["bank"],
            start_ns=record["start_ns"], service_ns=record["service_ns"],
            queue_ns=record["start_ns"] - req.arrival_ns,
            media_start_ns=record["media_start_ns"], media_finish_ns=record["media_finish_ns"],
            bus_start_ns=record["bus_start_ns"], bus_finish_ns=record["bus_finish_ns"],
            bus_wait_ns=record["bus_start_ns"] - record["bus_ready_ns"],
            turnaround_ns=record["turnaround_ns"], write_cycles=write_cycles,
            endurance_exceeded=(config.endurance_cycles is not None
                                and write_cycles > config.endurance_cycles),
        )
        active[record["bank"]] = None
        pending = line_pending[line]
        pending.popleft()
        if pending:
            ready_bank(pending[0])
        else:
            del line_pending[line]

    while events:
        time = events[0][0]
        # Complete simultaneous events before dispatching new work.
        while events and events[0][0] == time:
            _, kind, index = heapq.heappop(events)
            req, record = requests[index], state[index]
            if kind == "arrival":
                pending = line_pending.setdefault(req.address // config.line_bytes, deque())
                pending.append(index)
                if len(pending) == 1:
                    ready_bank(index)
            elif kind == "media":
                if req.write:
                    finish(index, time)
                else:
                    ready_bus(index, time)
            else:
                bus_active = None
                if req.write:
                    start_media(index, time)
                else:
                    finish(index, time)

        for bank, queue in enumerate(queues):
            if active[bank] is not None or not queue:
                continue
            _, _, index = heapq.heappop(queue)
            active[bank] = index
            record = state[index]
            record["start_ns"] = time
            if requests[index].write:
                ready_bus(index, time)
            else:
                start_media(index, time)

        if bus_active is None and bus_ready:
            _, _, index = heapq.heappop(bus_ready)
            req, record = requests[index], state[index]
            turn = config.turnaround_ns if last_write is not None and last_write != req.write else 0
            transfer = Fraction(req.size_bytes) / bus_rate if bus_rate is not None else 0
            record["turnaround_ns"] = turn
            record["bus_start_ns"] = time + turn
            record["bus_finish_ns"] = time + turn + transfer
            bus_active, last_write = index, req.write
            heapq.heappush(events, (record["bus_finish_ns"], "bus", index))

    if any(result is None for result in results):
        raise RuntimeError("simulation stopped with incomplete requests")
    completed = [result for result in results if result is not None]
    try:
        summary = _json_metrics(_summarize(requests, completed, config, cycles))
    except OverflowError as exc:
        raise ValueError("derived metrics exceed finite numeric output range") from exc
    return SimulationRun(config, completed, summary)


def _json_metrics(value):
    """Convert exact-time aggregates to finite JSON numbers only at reporting."""
    if isinstance(value, dict):
        return {key: _json_metrics(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_metrics(item) for item in value]
    if isinstance(value, Fraction):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("derived metrics exceed finite numeric output range")
    return value


def simulate(requests: Iterable[Request], banks: int = 4, read_ns: int = 100,
             write_ns: int = 150, line_bytes: int = 64, **kwargs) -> list[Result]:
    """Compatibility wrapper; unlimited payload bus unless configured explicitly."""
    return simulate_trace(requests, SimulationConfig(
        banks=banks, read_ns=read_ns, write_ns=write_ns, line_bytes=line_bytes, **kwargs)).results


def _bank_counts(value: str) -> list[int]:
    try:
        counts = [int(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("bank counts must be comma-separated integers") from exc
    if not counts or any(count <= 0 for count in counts) or len(set(counts)) != len(counts):
        raise argparse.ArgumentTypeError("bank counts must be distinct positive integers")
    return counts


def _format(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def render_report(document: dict) -> str:
    """Render a bank comparison using only calculated outputs."""
    lines = ["# P8S NVM-1 bank-count comparison", "",
             "**Classification: illustrative simulation, not benchmarks or hardware measurements.**", "",
             "## Assumptions", "",
             "Workload and full model inputs are recorded below. Service latencies, jitter,",
             "bus rates, cycle limits, energy and prices are hypothetical unless independently sourced.",
             "Capacity is addressable modeled space, not fabricated device capacity.", "",
             "```json", json.dumps(document["workload"], indent=2), "```", "",
             "```json", json.dumps(document["runs"][0]["assumptions"], indent=2), "```", "",
             "The `banks` input varies as shown; every run replays the same requests and cell-service draws.", "",
             "## Calculated simulation results", "",
             "| Banks | Payload GB/s | Read GB/s | Write GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for run in document["runs"]:
        summary = run["summary"]
        reads, writes = summary["reads"], summary["writes"]
        lines.append(f"| {run['assumptions']['banks']} | {summary['payload_gbps']:.3f} | "
                     f"{summary['read_gbps']:.3f} | {summary['write_gbps']:.3f} | "
                     f"{_format(reads['mean_ns'])} / {_format(reads['p95_ns'])} | "
                     f"{_format(writes['mean_ns'])} / {_format(writes['p95_ns'])} | "
                     f"{summary['bus_utilization'] * 100:.2f} | {summary['max_line_write_cycles']} | "
                     f"{summary['over_budget_writes'] if summary['over_budget_writes'] is not None else 'n/a'} |")
    lines.extend(["", "GB/s uses decimal bytes/ns. The window runs from first arrival to last completion,",
                  "including queue drain. Read/write latency includes bank queueing, media service,",
                  "bus waiting and transfer; percentiles use nearest rank. Bus busy time includes",
                  "direction turnarounds. Raw media service and bank occupancy are separate in JSON.", "",
                  "## Interpretation and limits", "",
                  "Additional banks overlap media work when addresses expose independent banks.",
                  "The shared bus, offered traffic and hotspots can limit gains.",
                  "Read-priority can delay/starve writes under sustained reads; FIFO is the default.",
                  "Requests sharing a modeled line preserve arrival order; priority acts across independent lines.",
                  "Each bank remains occupied during bus waits; no controller payload cache is assumed.", "",
                  "Write amplification is an assumed integer cycle multiplier per line-sized wear unit.",
                  "Over-budget writes are accounting flags, not predicted errors or measured life.",
                  "Energy is unknown unless all four energy inputs are supplied. Cost, when supplied,",
                  "is an assumed media-only estimate; physical density, retention and recovery are unverified.", "",
                  "## Targets and physical evidence", "",
                  "DDR3-1600 target arithmetic: 1600 million transfers/s × 8 bytes = 12.8 GB/s",
                  "per 64-bit channel. This is a theoretical transfer ceiling, not a random-latency",
                  "requirement or achieved prototype result. DDR5-class behavior remains a later target.", "",
                  "**Vendor specifications used: none. Physical measurements or completed prototypes: none.**",
                  "Simulation cannot establish DIMM compatibility: it omits pinout, electrical levels,",
                  "JEDEC command/timing behavior, signal integrity, training, SPD/firmware and host boot.",
                  "Nonvolatile cells do not prove CPU flush ordering, durable writes in flight,",
                  "power-loss recovery, ECC or retention. Those need protocol review and physical tests.", ""])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from .artifacts import validate_artifact_paths
    from .workloads import generate_workload, load_trace
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--banks", type=int, default=4)
    parser.add_argument("--bank-counts", type=_bank_counts, help="replay trace across counts, e.g. 1,2,4,8,16")
    parser.add_argument("--trace", type=Path, help="CSV: arrival_ns,address,operation[,size_bytes]")
    parser.add_argument("--requests", type=int, default=1000)
    parser.add_argument("--read-ns", type=int, default=100, help="assumed read media service center")
    parser.add_argument("--write-ns", type=int, default=150, help="assumed write media service center")
    parser.add_argument("--read-jitter-ns", type=int, default=0, help="uniform integer +/- service range")
    parser.add_argument("--write-jitter-ns", type=int, default=0)
    parser.add_argument("--arrival-gap-ns", type=int, default=25)
    parser.add_argument("--write-ratio", type=float, default=.25, help="generated Bernoulli write probability")
    parser.add_argument("--write-every", type=int, help="legacy override: every Nth request writes; 0 disables writes")
    parser.add_argument("--locality", choices=("uniform", "sequential", "hotspot"), default="uniform")
    parser.add_argument("--working-set-bytes", type=int, default=1048576)
    parser.add_argument("--capacity-bytes", type=int, default=1048576)
    parser.add_argument("--line-bytes", type=int, default=64)
    parser.add_argument("--hotset-fraction", type=float, default=.1)
    parser.add_argument("--hot-probability", type=float, default=.9)
    parser.add_argument("--bus-gbps", type=float, default=12.8, help="assumed decimal payload GB/s; 0 = unlimited")
    parser.add_argument("--turnaround-ns", type=int, default=0)
    parser.add_argument("--scheduler", choices=("fifo", "read-priority"), default="fifo")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--endurance-cycles", type=int, help="assumed per-line cycle limit; omitted = unknown")
    parser.add_argument("--write-amplification", type=int, default=1)
    parser.add_argument("--read-energy-nj", type=float)
    parser.add_argument("--write-energy-nj", type=float, help="energy per assumed write cycle")
    parser.add_argument("--bus-energy-pj-per-byte", type=float)
    parser.add_argument("--idle-power-mw", type=float, help="module-wide background power assumption")
    parser.add_argument("--cost-per-gb", type=float, help="assumed media-only USD per decimal GB")
    parser.add_argument("--json", type=Path, help="save assumptions and metrics as JSON")
    parser.add_argument("--report", type=Path, help="save Markdown bank-count comparison")
    args = parser.parse_args(argv)
    try:
        protected = [Path(__file__), Path(__file__).with_name("workloads.py"),
                     Path(__file__).with_name("artifacts.py")]
        if args.trace is not None:
            protected.append(args.trace)
        validate_artifact_paths({"JSON": args.json, "report": args.report}, protected)
        if args.write_every is not None:
            _integer("write_every", args.write_every)
            if args.trace is not None:
                raise ValueError("write_every cannot override a supplied trace")
        counts = args.bank_counts or [args.banks]
        configs = [SimulationConfig(
            banks=count, read_ns=args.read_ns, write_ns=args.write_ns, line_bytes=args.line_bytes,
            read_jitter_ns=args.read_jitter_ns, write_jitter_ns=args.write_jitter_ns,
            bus_gbps=None if args.bus_gbps == 0 else args.bus_gbps,
            turnaround_ns=args.turnaround_ns, scheduler=args.scheduler, seed=args.seed,
            capacity_bytes=args.capacity_bytes, endurance_cycles=args.endurance_cycles,
            write_amplification=args.write_amplification, read_energy_nj=args.read_energy_nj,
            write_energy_nj=args.write_energy_nj, bus_energy_pj_per_byte=args.bus_energy_pj_per_byte,
            idle_power_mw=args.idle_power_mw, cost_per_gb=args.cost_per_gb) for count in counts]
        if args.trace is not None:
            requests = load_trace(args.trace, default_size_bytes=args.line_bytes)
            workload = dict(source="CSV trace", path=str(args.trace), requests=len(requests))
        else:
            requests = generate_workload(
                requests=args.requests, write_ratio=args.write_ratio, locality=args.locality,
                working_set_bytes=args.working_set_bytes, line_bytes=args.line_bytes,
                arrival_gap_ns=args.arrival_gap_ns, seed=args.seed,
                hotset_fraction=args.hotset_fraction, hot_probability=args.hot_probability)
            if args.write_every is not None:
                requests = [Request(req.arrival_ns, req.address,
                                    bool(args.write_every and i % args.write_every == 0), req.size_bytes)
                            for i, req in enumerate(requests)]
            workload = dict(source="synthetic open-loop trace", requests=args.requests,
                            write_ratio=args.write_ratio, write_every=args.write_every,
                            locality=args.locality, working_set_bytes=args.working_set_bytes,
                            line_bytes=args.line_bytes, arrival_gap_ns=args.arrival_gap_ns,
                            seed=args.seed, hotset_fraction=args.hotset_fraction,
                            hot_probability=args.hot_probability)
        if not requests:
            raise ValueError("workload must contain at least one request")
        workload["observed_write_ratio"] = sum(req.write for req in requests) / len(requests)
        fingerprint = hashlib.sha256()
        for req in requests:
            fingerprint.update(f"{req.arrival_ns},{req.address},{int(req.write)},{req.size_bytes}\n".encode("ascii"))
        workload["trace_sha256"] = fingerprint.hexdigest()
        runs = [simulate_trace(requests, config) for config in configs]
        source_hashes = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                         for name in ("memory_sim.py", "workloads.py", "artifacts.py")}
        document = dict(classification=CLASSIFICATION, workload=workload,
                        source_sha256=source_hashes,
                        physical_validation="none; no DIMM compatibility, retention or power-loss validation",
                        vendor_specifications_used=[],
                        runs=[dict(assumptions=asdict(run.config), summary=run.summary) for run in runs])
        for output_path, contents in ((args.json, json.dumps(document, indent=2, allow_nan=False) + "\n"),
                                      (args.report, render_report(document))):
            if output_path is not None:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(contents, encoding="utf-8")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("ILLUSTRATIVE SIMULATION ONLY - NOT HARDWARE MEASUREMENT OR DIMM VALIDATION")
    for run in runs:
        summary = run.summary
        print(f"banks={run.config.banks} requests={summary['count']} "
              f"payload_GB/s={summary['payload_gbps']:.3f} "
              f"read_mean_ns={_format(summary['reads']['mean_ns'])} "
              f"write_mean_ns={_format(summary['writes']['mean_ns'])} "
              f"max_line_cycles={summary['max_line_write_cycles']}")
    return 0


if __name__ == "__main__":
    # Workloads imports Request by its package name. Use that same module for
    # the CLI so executing with -m cannot create two incompatible Request types.
    from .memory_sim import main as package_main
    raise SystemExit(package_main())
