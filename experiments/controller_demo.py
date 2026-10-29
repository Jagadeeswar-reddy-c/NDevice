"""Reproducible controller handshake and power-interruption software experiment.

Exports phase/pin intentions and an explicit UNKNOWN-state fault sweep. It does
not run a soft CPU, synthesize RTL, measure hardware or verify durable writes.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path

from simulator.controller import BusRequest, Controller, ControllerConfig, Tick
from simulator.artifacts import validate_artifact_paths


ROOT = Path(__file__).resolve().parents[1]
MAX_DEMO_TICKS = 100_000
MAX_CUT_POSITIONS_PER_FAULT = 1000
MAX_DEMO_CAPACITY_BYTES = 4 * 2**20


class Driver:
    """Diagnostic requester; every data read/write passes through the controller."""

    def __init__(self, config: ControllerConfig):
        self.controller = Controller(config)
        self.ticks: list[Tick] = []
        self.transactions: list[dict] = []

    def step(self, **inputs) -> Tick:
        tick = self.controller.step(**inputs)
        self.ticks.append(tick)
        return tick

    def boot(self) -> None:
        self.step(power_good=True)
        self.ticks.append(self.controller.fast_forward_startup())

    def transact(self, request: BusRequest, hold_cycles: int = 0):
        if not self.controller.request_ready:
            raise ValueError("driver requires idle controller before a transaction")
        first = self.step(request=request, response_ready=False)
        if not first.request_accepted:
            raise RuntimeError("request not accepted")
        tick = first
        while tick.response is None:
            tick = self.step(response_ready=False)
        response = tick.response
        generated = tick.time_ns
        for _ in range(hold_cycles):
            held = self.step(response_ready=False)
            if held.response != response:
                raise RuntimeError("response changed under backpressure")
        consumed = self.step(response_ready=True)
        if consumed.consumed_response != response:
            raise RuntimeError("response handshake mismatch")
        self.transactions.append(dict(request=asdict(request), response=asdict(response),
                                      accepted_ns=first.time_ns, generated_ns=generated,
                                      consumed_ns=consumed.time_ns,
                                      response_latency_ns=generated - first.time_ns,
                                      acknowledgement_latency_ns=consumed.time_ns - first.time_ns))
        return response


def run_experiment(config: ControllerConfig, hold_cycles: int = 3) -> dict:
    if type(hold_cycles) is not int or hold_cycles < 0:
        raise ValueError("response-hold-cycles must be a nonnegative integer")
    if config.capacity_bytes < 8:
        raise ValueError("demo needs at least 8 bytes of modeled capacity")
    if config.capacity_bytes > MAX_DEMO_CAPACITY_BYTES:
        raise ValueError("demo capacity cannot exceed the selected 4 MiB part")
    # Validate the entire run before allocating media or stepping any driver.
    # Startup is fast-forwarded, so its guard does not add trace rows here.
    word_ticks = config.write_pulse_ticks + config.write_recovery_ticks
    cut_positions = word_ticks * 2 + 1
    if cut_positions > MAX_CUT_POSITIONS_PER_FAULT:
        raise ValueError("demo fault sweep exceeds 1000 cut positions per fault type; reduce cycle/clock ratio")
    turnaround_ticks = (config.turnaround_ns + config.clock_ns - 1) // config.clock_ns
    clean_ticks = 3 * word_ticks + 6 * config.read_ticks + 3 * turnaround_ticks + hold_cycles + 17
    fault_ticks = 2 * (cut_positions * (2 * word_ticks + 2 * config.read_ticks + 9)
                       + cut_positions * (cut_positions + 1) // 2)
    if clean_ticks + fault_ticks > MAX_DEMO_TICKS:
        raise ValueError("demo exceeds 100000 total clock/trace steps; reduce timing ratios or response hold")
    driver = Driver(config)
    driver.boot()
    driver.transact(BusRequest(0, 4, True, 0x11223344), hold_cycles)
    if driver.transact(BusRequest(0, 4)).data != 0x11223344:
        raise RuntimeError("32-bit readback mismatch")
    driver.transact(BusRequest(1, 1, True, 0xAA))
    if driver.transact(BusRequest(0, 4)).data != 0x1122AA44:
        raise RuntimeError("byte-lane readback mismatch")
    invalid = driver.transact(BusRequest(1, 2))
    if invalid.error != "misaligned_address":
        raise RuntimeError("misalignment was not rejected")
    driver.step(power_good=False)
    driver.boot()
    retained = driver.transact(BusRequest(0, 4))
    if retained.data != 0x1122AA44:
        raise RuntimeError("completed simulated write did not persist")

    # Reset and power-loss cuts are clock-edge events before that edge's phase
    # completion. No claim is made about analog/sub-clock interruption behavior.
    cuts = []
    for fault in ("power_loss", "reset"):
        for cut_cycle in range(1, cut_positions + 1):
            trial = Driver(config)
            trial.boot()
            baseline = trial.transact(BusRequest(0, 4, True, 0xAABBCCDD))
            if baseline.error is not None:
                raise RuntimeError("fault fixture initialization failed")
            accepted = trial.step(request=BusRequest(0, 4, True, 0x11223344), response_ready=False)
            for _ in range(1, cut_cycle):
                trial.step(response_ready=False)
            before = trial.controller.phase
            response_before = trial.controller.response
            cut = trial.step(response_ready=False, power_good=fault != "power_loss", reset=fault == "reset")
            after_cut = trial.controller.memory.read_bytes(0, 4)
            if fault == "power_loss":
                trial.boot()
            else:
                trial.step(reset=False)
                if trial.controller.phase == "STARTUP":
                    trial.ticks.append(trial.controller.fast_forward_startup())
            readback = trial.transact(BusRequest(0, 4))
            cuts.append(dict(fault=fault, cut_cycle=cut_cycle,
                             cut_offset_ns=cut.time_ns - accepted.time_ns,
                             phase_before_cut=before,
                             response_generated_before_cut=response_before is not None,
                             response_consumed=False, bytes_after_cut=after_cut,
                             readback=asdict(readback)))
    source_path = ROOT / "docs/devices/catalog.json"
    catalog = json.loads(source_path.read_text(encoding="utf-8"))
    source = catalog["sources"]["mr5a16a"]
    if hashlib.sha256((ROOT / source["local_path"]).read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("source PDF changed; review source catalog before experiment")
    return dict(
        classification="cycle-behavioral software simulation; not RTL or physical measurements",
        config=asdict(config), assumptions=dict(
            initial_media="UNKNOWN; diagnostic initialization uses modeled controller writes",
            byte_order="little endian", single_outstanding_request=True,
            commit_policy="modeled word commit at end of write recovery",
            interrupted_write_policy="current selected byte lanes UNKNOWN; earlier completed words retained",
            fault_sampling="clock edges before phase completion; analog waveform not represented",
            startup_fast_forward="inactive cycles skipped without shortening configured guard",
            response_hold_cycles=hold_cycles,
            demo_limits=dict(max_capacity_bytes=MAX_DEMO_CAPACITY_BYTES,
                             max_cut_positions_per_fault=MAX_CUT_POSITIONS_PER_FAULT,
                             max_total_steps=MAX_DEMO_TICKS),
            step_budget_upper_bound=clean_ticks + fault_ticks),
        vendor_reference=source,
        source_catalog_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
        implementation_sha256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in (Path(__file__), ROOT / "simulator/controller.py",
                                            ROOT / "simulator/artifacts.py")},
        clean_transactions=driver.transactions, pin_ticks=[asdict(tick) for tick in driver.ticks],
        media_events=[asdict(event) for event in driver.controller.events],
        final_clean_bytes=driver.controller.memory.read_bytes(0, 4), fault_sweep=cuts,
        physical_measurements=[], rtl_synthesized=False, soft_cpu_execution=False,
        limitations=["Digital phase intentions do not verify voltage, rise/fall, setup/hold, routing or FPGA timing.",
                     "UNKNOWN state is conservative bookkeeping, not a prediction of actual corrupted bits or failure rates.",
                     "Completed simulated writes do not establish hardware durability, retention or power-loss recovery.",
                     "No energy, endurance-lifetime, DDR3/DDR5 performance or DIMM compatibility is physically validated."])


def render_report(document: dict, json_reference: str, trace_reference: str) -> str:
    cfg = document["config"]
    arguments = [f"--{name.replace('_', '-')} {value}" for name, value in cfg.items()]
    hold_cycles = document["assumptions"]["response_hold_cycles"]
    arguments.append(f"--response-hold-cycles {hold_cycles}")
    command = "py -3.11 -m experiments.controller_demo " + " ".join(arguments)
    lines = ["# P8S NVM-1 behavioral controller experiment", "",
             "**Software simulation only: no synthesizable RTL, soft-CPU execution or physical measurements.**", "",
             "## Reproduce", "", "```powershell", command, "```", "",
             "The command reproduces these model inputs using default output locations; use --json, --report",
             "and --trace to choose other paths. The demo bounds capacity, cut positions and total steps",
             "before execution; these resource limits do not change the controller API.", "",
             f"Matching [JSON](<{json_reference}>) and [phase/pin trace](<{trace_reference}>) preserve the inputs and outputs.", "",
             "## Timing assumptions", "", "```json", json.dumps(cfg, indent=2), "```", "",
             "[The controller contract](../controller.md) separates source limits, configured margins and edge semantics.",
             "The media starts UNKNOWN and is initialized through controller transactions. Startup fast-forward",
             "skips inactive trace rows while retaining the full configured delay.", "",
             f"The first write response is held for {hold_cycles} additional clock cycles before acceptance.", "",
             "## Request/response simulation", "",
             "| Operation | Byte offset | Bytes | Generated-response latency ns | Consumed-response latency ns | Data | Error |",
             "|---|---:|---:|---:|---:|---|---|"]
    for transaction in document["clean_transactions"]:
        req, resp = transaction["request"], transaction["response"]
        data = "n/a" if resp["data"] is None else f"0x{resp['data']:0{req['size_bytes']*2}X}"
        lines.append(f"| {'write' if req['write'] else 'read'} | {req['address']} | {req['size_bytes']} | "
                     f"{transaction['response_latency_ns']} | {transaction['acknowledgement_latency_ns']} | "
                     f"{data} | {resp['error'] or 'none'} |")
    lines.extend(["", "Read and write word phases use the configured rounded delays. Four-byte requests",
                  "require two words; direction changes add the configured guard. Responses remain stable",
                  "under backpressure and can be consumed only on a later clock edge. This is diagnostic",
                  "driver traffic, not an application, CPU benchmark or electrical waveform.", "",
                  "## Interruption sweep", "",
                  "Each trial first initializes a known old value through the controller, then requests a",
                  "different four-byte value. The cut occurs before phase completion on the selected edge.",
                  "The recovery read exposes UNKNOWN rather than inventing old/new/partly programmed data.", "",
                  "| Fault | Cut ns after acceptance | Phase before cut | Bytes after cut, low address first | Read known mask | Response had been generated |",
                  "|---|---:|---|---|---|---|"])
    for cut in document["fault_sweep"]:
        values = " ".join("??" if byte is None else f"{byte:02X}" for byte in cut["bytes_after_cut"])
        lines.append(f"| {cut['fault']} | {cut['cut_offset_ns']} | {cut['phase_before_cut']} | {values} | "
                     f"0x{cut['readback']['known_mask']:08X} | {str(cut['response_generated_before_cut']).lower()} |")
    lines.extend(["", "A completed first word can survive while the second word becomes unknown. A response",
                  "lost after all word commits is a different case: modeled media contains the new data",
                  "despite loss of the volatile acknowledgement. This does not prove hardware atomicity",
                  "or justify claiming every unacknowledged request failed to take effect.", "",
                  "## Hardware boundary", "",
                  "[Board selection and partial BOM](../hardware/board-selection.md) record the current",
                  "pin, voltage, thermal and cost gates. No board, carrier or component has been ordered.",
                  "The next validation boundary is reviewed RTL, actual constraints/timing closure and",
                  "physical pin/rail/transaction measurements. The DDR3 bandwidth target and eventual",
                  "DDR5-class objective remain unachieved; ordinary DIMM compatibility is unresolved.", ""])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    defaults = ControllerConfig()
    for name in defaults.__dataclass_fields__:
        parser.add_argument("--" + name.replace("_", "-"), type=int, default=getattr(defaults, name))
    parser.add_argument("--response-hold-cycles", type=int, default=3)
    parser.add_argument("--json", type=Path, default=Path("docs/reports/controller-demo.json"))
    parser.add_argument("--report", type=Path, default=Path("docs/reports/controller-demo.md"))
    parser.add_argument("--trace", type=Path, default=Path("docs/reports/controller-pin-trace.csv"))
    args = parser.parse_args(argv)
    try:
        protected = [Path(__file__), ROOT / "simulator/controller.py", ROOT / "simulator/artifacts.py",
                     ROOT / "docs/devices/catalog.json", *(ROOT / "docs/sources").glob("*.pdf")]
        validate_artifact_paths({"JSON": args.json, "report": args.report, "trace": args.trace}, protected)
        config = ControllerConfig(**{name: getattr(args, name) for name in defaults.__dataclass_fields__})
        document = run_experiment(config, args.response_hold_cycles)
        def reference(path: Path) -> str:
            try:
                return os.path.relpath(path.resolve(), args.report.resolve().parent).replace("\\", "/")
            except ValueError:
                return path.resolve().as_posix()
        contents = ((args.json, json.dumps(document, indent=2, allow_nan=False) + "\n"),
                    (args.report, render_report(document, reference(args.json), reference(args.trace))))
        for path, value in contents:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8")
        args.trace.parent.mkdir(parents=True, exist_ok=True)
        fields = ["time_ns", "phase", "request_ready", "request_accepted", "response_valid",
                  "response_consumed", "word_address", "ce_n", "oe_n", "we_n", "lb_n", "ub_n",
                  "data_oe", "dq_out"]
        with args.trace.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for tick in document["pin_ticks"]:
                writer.writerow(dict(time_ns=tick["time_ns"], phase=tick["phase"],
                                     request_ready=tick["request_ready"], request_accepted=tick["request_accepted"],
                                     response_valid=tick["response"] is not None,
                                     response_consumed=tick["consumed_response"] is not None, **tick["pins"]))
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    print("CYCLE-BEHAVIORAL SOFTWARE SIMULATION - NO RTL OR HARDWARE MEASUREMENTS")
    print(f"clean_transactions={len(document['clean_transactions'])} "
          f"fault_cases={len(document['fault_sweep'])} "
          f"retained_simulated_bytes={document['final_clean_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
