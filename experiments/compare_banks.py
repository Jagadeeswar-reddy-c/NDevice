"""Replay contrasting traffic across bank counts and write an illustrative report.

Extra options are forwarded to simulator.memory_sim, so every model assumption
can be overridden, for example --read-ns 200 or --endurance-cycles 1000.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path

from simulator.memory_sim import main as simulate_cli
from simulator.artifacts import validate_artifact_paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output-dir", type=Path, default=Path("docs/reports"))
    parser.add_argument("--requests", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--bank-counts", default="1,2,4,8,16,32,64")
    args, overrides = parser.parse_known_args(argv)
    controlled = {"--trace", "--write-ratio", "--write-every", "--locality", "--json", "--report", "--banks"}
    if any(option.split("=", 1)[0] in controlled for option in overrides):
        parser.error("suite controls operation mixes, locality, trace and output files; "
                     "use simulator.memory_sim for a custom workload")
    common = ["--requests", str(args.requests), "--seed", str(args.seed),
              "--bank-counts", args.bank_counts, "--read-ns", "100", "--write-ns", "150",
              "--read-jitter-ns", "20", "--write-jitter-ns", "30",
              "--arrival-gap-ns", "4", "--bus-gbps", "12.8", "--turnaround-ns", "3",
              "--line-bytes", "64", "--working-set-bytes", "65536",
              "--capacity-bytes", "1048576", "--scheduler", "fifo",
              "--endurance-cycles", "100", "--write-amplification", "1"]
    scenarios = [
        ("uniform-mixed", ["--locality", "uniform", "--write-ratio", ".25"]),
        ("sequential-mixed", ["--locality", "sequential", "--write-ratio", ".25"]),
        ("uniform-reads", ["--locality", "uniform", "--write-ratio", "0"]),
        ("uniform-writes", ["--locality", "uniform", "--write-ratio", "1"]),
        ("single-line-hotspot", ["--locality", "hotspot", "--write-ratio", ".25",
                                 "--hotset-fraction", str(1 / 1024), "--hot-probability", ".95"]),
    ]
    outputs = {name: args.output_dir / f"{name}.json" for name, _ in scenarios}
    outputs.update(report=args.output_dir / "bank-comparison.md",
                   manifest=args.output_dir / "experiment-manifest.json")
    root = Path(__file__).resolve().parents[1]
    protected = [Path(__file__), *(root / "simulator").glob("*.py")]
    try:
        validate_artifact_paths(outputs, protected)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for name, scenario in scenarios:
        output = args.output_dir / f"{name}.json"
        arguments = common + scenario + overrides + ["--json", str(output)]
        with contextlib.redirect_stdout(io.StringIO()):
            simulate_cli(arguments)
        document = json.loads(output.read_text(encoding="utf-8"))
        records.append(dict(scenario=name, command_arguments=arguments, data=document))
        print(f"completed illustrative scenario={name}")

    invocation = list(argv) if argv is not None else sys.argv[1:]
    reproduce = "py -3.11 -m experiments.compare_banks"
    if invocation:
        reproduce += " " + " ".join("'" + item.replace("'", "''") + "'" for item in invocation)
    limit = records[0]["data"]["runs"][0]["assumptions"]["endurance_cycles"]
    report = ["# P8S NVM-1: illustrative MRAM bank-count experiment", "",
              "**Software simulation results only. No vendor specifications or physical measurements used.**", "",
              "These experiments treat each bank as hypothetical nonvolatile media. They make no",
              "claim about an available MRAM device or compatibility with a motherboard DIMM slot.", "",
              "## Reproduce", "", "Run from the repository root with Python 3.10 or newer:", "",
              "```powershell", reproduce, "```", "",
              "Override inputs with the simulator's CLI options, for example:", "",
              "```powershell", "py -3.11 -m experiments.compare_banks --read-ns 200 --write-ns 300 --scheduler read-priority", "```", "",
              "## Assumptions", "", "All scenarios share these hypothetical model inputs (banks vary):", "",
              "```json", json.dumps(records[0]["data"]["runs"][0]["assumptions"], indent=2), "```", "",
              f"The configured **{limit}-cycle wear limit is hypothetical**; the default 100-cycle",
              "budget is deliberately diagnostic. Neither is an MRAM rating. Service jitter is bounded",
              "variation around the stated centers, not a measured probability distribution.", "",
              "Each scenario JSON retains its actual assumptions, workload fingerprint, and raw metrics.",
              "Each bank sweep uses identical requests and identical sampled cell-service times.",
              "Changing working-set or hotspot options can change the number of hot lines.", ""]
    for record in records:
        name, document = record["scenario"], record["data"]
        report.extend([f"## {name}", "", f"Raw metrics: [{name}.json]({name}.json).", "",
                       "```json", json.dumps(document["workload"], indent=2), "```", "",
                       "| Banks | Payload GB/s | Read mean / p95 ns | Write mean / p95 ns | Bus busy % | Max cycles/line | Over-budget writes |",
                       "|---:|---:|---:|---:|---:|---:|---:|"])
        def number(value: float | None) -> str:
            return "n/a" if value is None else f"{value:.2f}"
        for run in document["runs"]:
            summary = run["summary"]
            reads, writes = summary["reads"], summary["writes"]
            report.append(f"| {run['assumptions']['banks']} | {summary['payload_gbps']:.3f} | "
                          f"{number(reads['mean_ns'])} / {number(reads['p95_ns'])} | "
                          f"{number(writes['mean_ns'])} / {number(writes['p95_ns'])} | "
                          f"{summary['bus_utilization'] * 100:.2f} | {summary['max_line_write_cycles']} | "
                          f"{summary['over_budget_writes'] if summary['over_budget_writes'] is not None else 'n/a'} |")
        first, last = document["runs"][0], document["runs"][-1]
        report.extend(["", f"Calculated payload rate changes from {first['summary']['payload_gbps']:.3f} "
                       f"to {last['summary']['payload_gbps']:.3f} GB/s for "
                       f"{first['assumptions']['banks']} to {last['assumptions']['banks']} banks.", ""])
    report.extend(["## Interpretation", "",
                   "A broad address distribution provides independent bank work; a concentrated",
                   "hotspot repeatedly queues at the same bank and concentrates writes on the same line.",
                   "Media parallelism eventually encounters the shared payload bus and direction changes.",
                   "Read-only and write-only cases isolate those operation assumptions; the mixed case",
                   "also pays turnarounds. These are open-loop arrival traces with unbounded queues,",
                   "so high latency under overload does not represent a backpressured CPU workload.", "",
                   "Payload GB/s uses decimal bytes/ns over first arrival through last completion.",
                   "Read/write latency includes queueing, media, transfer and bus waiting; p95 uses nearest rank.",
                   "Bus utilization includes turnaround time. Each bank remains occupied until its request",
                   "finishes. More banks do not reduce sampled cell service latency; a hot line remains",
                   "on a single bank under this mapping. Per-line arrival order is preserved under both policies.", "",
                   "Wear counters remain independent of bank count because physical line identities and",
                   "write traffic are unchanged. A strict crossing above the assumed budget is flagged;",
                   "no error, device failure, wear leveling or remaining physical lifetime is predicted.", "",
                   "## Targets and evidence limits", "",
                   "DDR3-1600 target arithmetic is 1600 million transfers/s × 8 bytes = 12.8 GB/s",
                   "for a 64-bit channel. The configured bus rate borrows that numerical target as an",
                   "assumption; it does not validate a DDR interface. DDR5-class behavior remains a later target.", "",
                   "Energy and price estimates, if supplied, remain hypothetical; raw JSON records their inputs.",
                   "Density, realizable capacity,",
                   "cost, energy, retention and power-loss recovery require the evidence described in",
                   "[the evidence register](../evidence.md). No physical prototype measurements exist here.", "",
                   "A discrete-event simulation cannot establish pin, voltage, timing, protocol, training,",
                   "SPD/firmware, signal-integrity or host boot compatibility. Modeled write completion",
                   "also cannot prove durable CPU stores, torn-write handling or recovery after power loss.", ""])
    (args.output_dir / "bank-comparison.md").write_text("\n".join(report), encoding="utf-8")
    (args.output_dir / "experiment-manifest.json").write_text(
        json.dumps(dict(classification="illustrative simulation; not hardware measurements",
                        implementation_sha256={
                            str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                            for path in (Path(__file__).resolve(), root / "simulator/artifacts.py")},
                        scenarios=records), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
