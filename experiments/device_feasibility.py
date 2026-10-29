"""Datasheet-informed parallel MRAM arithmetic and illustrative trace replay.

This experiment maps logical request bytes to device-word cycles. It does not
measure hardware or simulate an electrical interface, DDR protocol or recovery.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

from simulator.device_models import ParallelTiming
from simulator.artifacts import validate_artifact_paths
from simulator.memory_sim import Request, SimulationConfig, simulate_trace
from simulator.workloads import generate_workload


ROOT = Path(__file__).resolve().parents[1]


def _counts(text: str) -> list[int]:
    try:
        counts = [int(item) for item in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("counts must be comma-separated integers") from exc
    if not counts or any(count <= 0 for count in counts) or len(set(counts)) != len(counts):
        raise argparse.ArgumentTypeError("counts must be distinct positive integers")
    return counts


def build_experiment(args: argparse.Namespace) -> dict:
    catalog_path = ROOT / "docs/devices/catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    device = catalog["devices"]["MR5A16ACYS35"]
    source = catalog["sources"][device["source"]]
    pdf_path = ROOT / source["local_path"]
    if hashlib.sha256(pdf_path.read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("source PDF changed; review it and update the evidence catalog before replay")
    read_cycle = device["read_cycle_min_ns"] if args.read_cycle_ns is None else args.read_cycle_ns
    write_cycle = device["write_cycle_min_ns"] if args.write_cycle_ns is None else args.write_cycle_ns
    if read_cycle < device["read_cycle_min_ns"] or write_cycle < device["write_cycle_min_ns"]:
        raise ValueError("configured device cycles must meet the verified datasheet minimums")
    if type(args.request_bytes) is not int or args.request_bytes <= 0 or args.request_bytes > args.line_bytes:
        raise ValueError("request-bytes must be positive and fit line-bytes")
    if not math.isfinite(args.target_gbps) or args.target_gbps <= 0:
        raise ValueError("target-gbps must be finite and positive")
    # Generate once. All chip-width/bank experiments reuse exactly these requests.
    generated = generate_workload(
        requests=args.requests, write_ratio=args.write_ratio, locality=args.locality,
        working_set_bytes=args.working_set_bytes, line_bytes=args.line_bytes,
        arrival_gap_ns=args.arrival_gap_ns, seed=args.seed,
        hotset_fraction=args.hotset_fraction, hot_probability=args.hot_probability)
    requests = [Request(req.arrival_ns, req.address, req.write, args.request_bytes) for req in generated]
    fingerprint = hashlib.sha256()
    for req in requests:
        fingerprint.update(f"{req.arrival_ns},{req.address},{int(req.write)},{req.size_bytes}\n".encode("ascii"))
    records = []
    chip_capacity = device["capacity_bits"] // 8
    for chips in args.chip_counts:
        timing = ParallelTiming(
            data_width_bits=device["data_width_bits"], chips_per_bank=chips,
            read_cycle_ns=read_cycle, write_cycle_ns=write_cycle,
            controller_clock_ns=args.controller_clock_ns,
            controller_overhead_ns=args.controller_overhead_ns)
        # Constant request service is valid only when every generated line begins
        # on a complete device beat. Reject a wider-than-line/misaligned mapping.
        if args.line_bytes % timing.bytes_per_beat:
            raise ValueError("line-bytes must be a multiple of the combined device beat width")
        if timing.capacity_bytes(chip_capacity) % args.line_bytes:
            raise ValueError("line-bytes must divide each physical bank capacity for this interleaved mapping")
        min_read_banks = math.ceil(Fraction(str(args.target_gbps))
                                   * timing.cycle_ns(False) / timing.bytes_per_beat)
        min_write_banks = math.ceil(Fraction(str(args.target_gbps))
                                    * timing.cycle_ns(True) / timing.bytes_per_beat)
        for banks in args.bank_counts:
            config = SimulationConfig(
                banks=banks, read_ns=timing.service_ns(args.request_bytes),
                write_ns=timing.service_ns(args.request_bytes, write=True), line_bytes=args.line_bytes,
                capacity_bytes=timing.capacity_bytes(chip_capacity, banks),
                bus_gbps=None if args.host_bus_gbps == 0 else args.host_bus_gbps,
                scheduler=args.scheduler, seed=args.seed,
                # MR5 has no vendor finite cycle limit; do not invent one.
                endurance_cycles=None)
            run = simulate_trace(requests, config)
            records.append(dict(
                timing_inputs=asdict(timing), simulation_assumptions=asdict(config),
                calculation=dict(
                    chips_total=chips * banks, capacity_bytes=config.capacity_bytes,
                    bytes_per_beat=timing.bytes_per_beat,
                    read_cycle_ns=timing.cycle_ns(), write_cycle_ns=timing.cycle_ns(True),
                    read_request_service_ns=config.read_ns, write_request_service_ns=config.write_ns,
                    raw_read_ceiling_gbps=banks * timing.raw_payload_gbps(),
                    raw_write_ceiling_gbps=banks * timing.raw_payload_gbps(True),
                    minimum_independent_banks_for_read_target=min_read_banks,
                    minimum_independent_banks_for_write_target=min_write_banks),
                illustrative_simulation=run.summary))
    return dict(
        classification="datasheet-informed theoretical calculations and illustrative simulation; not hardware measurements",
        candidate="MR5A16ACYS35", retrieved_on=catalog["retrieved_on"], vendor_specification=device,
        source=source, source_catalog_sha256=hashlib.sha256(catalog_path.read_bytes()).hexdigest(),
        implementation_sha256={
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__), ROOT / "simulator/device_models.py", ROOT / "simulator/memory_sim.py",
                         ROOT / "simulator/workloads.py", ROOT / "simulator/artifacts.py")},
        workload=dict(requests=args.requests, request_bytes=args.request_bytes, line_bytes=args.line_bytes,
                      write_ratio=args.write_ratio, actual_write_ratio=sum(req.write for req in requests) / len(requests),
                      locality=args.locality, working_set_bytes=args.working_set_bytes,
                      arrival_gap_ns=args.arrival_gap_ns, seed=args.seed,
                      hotset_fraction=args.hotset_fraction, hot_probability=args.hot_probability,
                      trace_sha256=fingerprint.hexdigest()),
        target=dict(payload_gbps=args.target_gbps,
                    classification="research target; default is DDR3-1600 64-bit peak arithmetic"),
        physical_measurements=[], runs=records,
        limitations=[
            "Request service includes device word transfers; only an explicitly configured separate host bus adds transfer time.",
            "Chip lanes operate in lockstep; bank-count increases assume independent interfaces and controllers, not shared-bus chip selects.",
            "Interleaved modeled lines must divide each combined physical bank capacity; no partial final-line mapping is implemented.",
            "Controller clock rounding and overhead are assumptions; setup/hold, routing, direction changes and timing closure are unverified.",
            "Per-line simulated wear counters do not constitute a physical MR5 endurance measurement or a finite vendor limit.",
            "No power-loss recovery, retention, density, price, energy or DIMM compatibility has been validated."])


def render_report(document: dict, json_reference: str = "device-feasibility.json") -> str:
    source = document["source"]
    lines = ["# MR5A16ACYS35 component feasibility", "",
             "**Datasheet-informed theoretical calculations and illustrative replay; no hardware measurements.**", "",
             "## Vendor evidence", "",
             f"Source: [Everspin MR5 datasheet]({source['url']}), {source['revision']}; retrieved {document['retrieved_on']}.",
             "The exact industrial TSOP part and word-cycle parameters are recorded in",
             "[the catalog](../devices/catalog.json). Capacity and request-cost conversions below are calculations.", "",
             "## Workload and assumptions", "", "```json", json.dumps(document["workload"], indent=2), "```", "",
             "All requests are aligned at modeled line boundaries. A bank combines chip lanes in lockstep.",
             "Line size must divide each combined physical bank capacity for this interleaved mapping.",
             "Independent banks are a hypothetical controller/interconnect choice. Raw ceilings exclude",
             "controller overhead, direction-change margins and board/host effects. Full inputs and hashes",
             f"are retained in [the matching JSON](<{json_reference}>).", "",
             "```json", json.dumps([dict(timing=run['timing_inputs'], simulation=run['simulation_assumptions'])
                                     for run in document['runs']], indent=2), "```", "",
             "## Calculated request cost and trace results", "",
             "| Chips/bank | Independent banks | Total chips | Capacity MiB | Read/write request service ns | Raw read/write ceiling GB/s | Replayed payload GB/s | Read/write mean latency ns |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for run in document["runs"]:
        timing, config, calc, sim = (run["timing_inputs"], run["simulation_assumptions"],
                                    run["calculation"], run["illustrative_simulation"])
        def value(number):
            return "n/a" if number is None else f"{number:.2f}"
        lines.append(f"| {timing['chips_per_bank']} | {config['banks']} | {calc['chips_total']} | "
                     f"{calc['capacity_bytes'] / 2**20:.2f} | {calc['read_request_service_ns']} / {calc['write_request_service_ns']} | "
                     f"{calc['raw_read_ceiling_gbps']:.6f} / {calc['raw_write_ceiling_gbps']:.6f} | "
                     f"{sim['payload_gbps']:.6f} | {value(sim['reads']['mean_ns'])} / {value(sim['writes']['mean_ns'])} |")
    lines.extend(["", "## Arithmetic and interpretation", "",
                  "Combined beat bytes = device width / 8 × chips per bank.",
                  "Request service = touched beats × rounded word-cycle time + assumed controller overhead.",
                  "One x16 chip moves two bytes per cycle; four chip lanes form one x64 bank.",
                  "The device interface is included in service, so the default adds no second device-bus charge.", "",
                  "The original 100/150 ns simulation inputs describe hypothetical complete logical requests.",
                  "They were not exact-part timings and should not be presented as MR5 request performance.",
                  "Queueing latency also depends on the offered trace; this replay has no CPU backpressure.", "",
                  "| Chips/bank | Minimum ideal independent banks for read target | For write target |",
                  "|---:|---:|---:|"])
    seen = set()
    for run in document["runs"]:
        chips, calc = run["timing_inputs"]["chips_per_bank"], run["calculation"]
        if chips not in seen:
            seen.add(chips)
            lines.append(f"| {chips} | {calc['minimum_independent_banks_for_read_target']} | "
                         f"{calc['minimum_independent_banks_for_write_target']} |")
    lines.extend(["", f"Target = {document['target']['payload_gbps']} GB/s. These counts are necessary ideal",
                  "wire-width arithmetic, not a sufficient architecture, routable board or achievable",
                  "bandwidth. Shared address/data buses, FPGA I/O limits, power and signal integrity",
                  "prevent treating a large software bank count as a free hardware speedup.", "",
                  "## Physical validation and product status", "",
                  "This part is a provisional functional prototype candidate. It does not establish",
                  "DDR3-class bandwidth or an eventual DDR5-class product. Density scaling, actual",
                  "prices, energy, retention and interrupted-write recovery remain separate evidence gates.",
                  "No physical prototype has been built, tested or ordered. See [the prototype plan](../prototype-plan.md).", ""])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--chip-counts", type=_counts, default=[1, 2, 4])
    parser.add_argument("--bank-counts", type=_counts, default=[1])
    parser.add_argument("--requests", type=int, default=1000)
    parser.add_argument("--request-bytes", type=int, default=64)
    parser.add_argument("--line-bytes", type=int, default=64)
    parser.add_argument("--working-set-bytes", type=int, default=65536)
    parser.add_argument("--arrival-gap-ns", type=int, default=25)
    parser.add_argument("--write-ratio", type=float, default=.25)
    parser.add_argument("--locality", choices=("uniform", "sequential", "hotspot"), default="uniform")
    parser.add_argument("--hotset-fraction", type=float, default=.1)
    parser.add_argument("--hot-probability", type=float, default=.9)
    parser.add_argument("--read-cycle-ns", type=int)
    parser.add_argument("--write-cycle-ns", type=int)
    parser.add_argument("--controller-clock-ns", type=int)
    parser.add_argument("--controller-overhead-ns", type=int, default=0)
    parser.add_argument("--host-bus-gbps", type=float, default=0, help="optional separate host payload bus; 0 means omitted")
    parser.add_argument("--target-gbps", type=float, default=12.8)
    parser.add_argument("--scheduler", choices=("fifo", "read-priority"), default="fifo")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--json", type=Path, default=Path("docs/reports/device-feasibility.json"))
    parser.add_argument("--report", type=Path, default=Path("docs/reports/device-feasibility.md"))
    args = parser.parse_args(argv)
    try:
        protected = [Path(__file__), ROOT / "simulator/device_models.py", ROOT / "simulator/memory_sim.py",
                     ROOT / "simulator/workloads.py", ROOT / "simulator/artifacts.py",
                     ROOT / "docs/devices/catalog.json", *(ROOT / "docs/sources").glob("*.pdf")]
        validate_artifact_paths({"JSON": args.json, "report": args.report}, protected)
        document = build_experiment(args)
        try:
            json_reference = os.path.relpath(args.json.resolve(), args.report.resolve().parent).replace("\\", "/")
        except ValueError:  # Windows paths on different volumes cannot be relative.
            json_reference = args.json.resolve().as_posix()
        for path, contents in ((args.json, json.dumps(document, indent=2, allow_nan=False) + "\n"),
                               (args.report, render_report(document, json_reference))):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents, encoding="utf-8")
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    print("DATASHEET-INFORMED CALCULATIONS / ILLUSTRATIVE REPLAY - NO HARDWARE MEASUREMENTS")
    for run in document["runs"]:
        calc = run["calculation"]
        print(f"chips={calc['chips_total']} banks={run['simulation_assumptions']['banks']} "
              f"capacity_MiB={calc['capacity_bytes']/2**20:.1f} "
              f"read_service_ns={calc['read_request_service_ns']} write_service_ns={calc['write_request_service_ns']} "
              f"simulated_GB/s={run['illustrative_simulation']['payload_gbps']:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
