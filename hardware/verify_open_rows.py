"""Verify normalized row-tracking HDL, not physical DDR4 performance."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yosys", default="yosys")
    args = parser.parse_args()
    work = ROOT / ".tools/hdl-work"
    work.mkdir(parents=True, exist_ok=True)
    reports = ROOT / "docs/reports"
    reports.mkdir(parents=True, exist_ok=True)
    paths = [
        "hardware/rtl/p8s_row_bank.sv", "hardware/rtl/p8s_open_rows.sv",
        "hardware/formal/p8s_row_bank_formal.sv",
        "hardware/formal/p8s_open_rows_formal.sv",
        "hardware/formal/prove_open_rows.ys",
        "hardware/formal/prove_open_rows_channel.ys",
        "hardware/formal/synthesize_open_rows.ys",
        "hardware/verify_open_rows.py", "hardware/verification-requirements.txt",
    ]
    manifest = reports / "open-rows-proof.json"
    record = {
        "run_date": date.today().isoformat(),
        "evidence_class": "formal RTL verification and generic synthesis only",
        "physical_measurements": [],
        "overall": "NOT_COMPLETED",
        "logic_scope": "one normalized four-phase channel, 64 logical banks",
        "source_sha256": {p: digest(ROOT / p) for p in paths},
        "stages": {},
    }

    def save():
        manifest.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    def run(arguments):
        return subprocess.run([args.yosys, *arguments], cwd=ROOT, text=True,
                              capture_output=True, check=False, timeout=180)

    def stage(name, script, marker, expected_failure=False, expected_count=1):
        scripts = script if isinstance(script, list) else [script]
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(lambda item: run(["-Q", "-T", "-s", str(item)]), scripts))
        log = "\n".join(result.stdout + result.stderr for result in results)
        log_path = reports / ("open-rows-" + name + ".log")
        log_path.write_text(log, encoding="utf-8")
        marker_ok = (log.count(marker) >= 1 if expected_count is None
                     else log.count(marker) == expected_count)
        passed = marker_ok and all(
            (result.returncode != 0) if expected_failure else (result.returncode == 0)
            for result in results)
        record["stages"][name] = {
            "status": "PASS" if passed else "FAIL",
            "tool_exit_codes": [result.returncode for result in results],
            "expected_assertion_failure": expected_failure,
            "required_marker_count": expected_count,
            "marker_policy": "at_least_one" if expected_count is None else "exact",
            "observed_marker_count": log.count(marker),
            "log": log_path.relative_to(ROOT).as_posix(),
            "log_sha256": digest(log_path),
        }
        save()
        print(name + ": " + record["stages"][name]["status"], flush=True)
        if not passed:
            raise RuntimeError(name + " failed; inspect " + str(log_path))

    save()
    try:
        version = run(["-V"])
        if version.returncode:
            raise RuntimeError("Yosys version check failed")
        record["tool_version"] = (version.stdout + version.stderr).strip()
        stage("bank-proof", "hardware/formal/prove_open_rows.ys",
              "Induction step proven: SUCCESS!")
        template = (ROOT / "hardware/formal/prove_open_rows_channel.ys").read_text(
            encoding="utf-8").splitlines()
        body = [line for line in template[1:] if line and not line.startswith("#")]
        batches = []
        for group in range(4):
            expanded = ["tee -q " + template[0], "tee -q design -save source"]
            for bank in range(group*16, (group+1)*16):
                expanded += ["log Checking bank " + str(bank), "tee -q design -load source"]
                for line in body:
                    line = line.replace("WATCH_BANK 0", "WATCH_BANK " + str(bank))
                    expanded.append(line if line.startswith("sat ") else "tee -q " + line)
            batch = work / ("prove-row-banks-" + str(group) + ".ys")
            batch.write_text("\n".join(expanded) + "\n", encoding="utf-8")
            batches.append(batch.relative_to(ROOT).as_posix())
        record["bank_partitions"] = list(range(64))
        record["expanded_script_sha256"] = {p: digest(ROOT / p) for p in batches}
        # Both controls require an actual assertion counterexample. A timeout,
        # unsupported cell, parser error or missing tool never counts as PASS.
        mutations = [
            ("negative-ap", "hardware/rtl/p8s_row_bank.sv",
             " || auto_precharge[phase]", "",
             "hardware/formal/prove_open_rows.ys",
             "Accept unsupported AP reads/writes without a fault"),
            ("negative-slot", "hardware/rtl/p8s_open_rows.sv",
             "target[phase*6+4 +: 2] == (bank / 16)",
             "target[phase*6+4] == ((bank / 16) % 2)",
             "hardware/formal/prove_open_rows_channel.ys",
             "Drop slot from PREA rank decode, closing the other slot's rank too"),
        ]
        record["negative_controls"] = {}
        for name, source_path, old, new, script_path, description in mutations:
            source = (ROOT / source_path).read_text(encoding="utf-8")
            if source.count(old) != 1:
                raise RuntimeError("Expected exactly one mutation site: " + name)
            mutant = work / (name + ".sv")
            mutant.write_text(source.replace(old, new), encoding="utf-8")
            script = work / (name + ".ys")
            script.write_text((ROOT / script_path).read_text(encoding="utf-8").replace(
                source_path, mutant.relative_to(ROOT).as_posix()), encoding="utf-8")
            record["negative_controls"][name] = {
                "mutation": description,
                "mutant_sha256": digest(mutant),
                "script_sha256": digest(script),
            }
            stage(name, script.relative_to(ROOT).as_posix(), "proof did fail",
                  expected_failure=True)
        stage("channel-proof", batches,
              "Induction step proven: SUCCESS!", expected_count=64)
        stage("synthesis", "hardware/formal/synthesize_open_rows.ys",
              "Found and reported 0 problems.", expected_count=None)
        record["overall"] = "PASS"
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        record["overall"] = "FAIL"
        record["error"] = str(error)
    save()
    print("Hardware row-tracking verification: " + record["overall"])
    print("Evidence: docs/reports/open-rows-proof.json")
    return 0 if record["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
