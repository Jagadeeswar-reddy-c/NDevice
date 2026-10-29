"""Run hardware-only formal checks; this is not a host memory implementation."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(tool, arguments):
    return subprocess.run(
        [tool, *arguments], cwd=ROOT, text=True, capture_output=True, check=False
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yosys", default="yosys", help="Native or YoWASP Yosys executable")
    args = parser.parse_args()
    work = ROOT / ".tools/hdl-work"
    work.mkdir(parents=True, exist_ok=True)
    reports = ROOT / "docs/reports"
    reports.mkdir(parents=True, exist_ok=True)
    rtl = ROOT / "hardware/rtl/p8s_backing_address.sv"
    harness = ROOT / "hardware/formal/p8s_backing_address_formal.sv"
    proof = ROOT / "hardware/formal/prove_backing_address.ys"
    synthesis = ROOT / "hardware/formal/synthesize_backing_address.ys"
    manifest_path = reports / "shared-address-proof.json"
    record = {
        "evidence_class": "formal RTL verification and generic synthesis; not a physical measurement",
        "physical_measurements": [],
        "tool_version": "",
        "stages": {},
        "overall": "NOT_COMPLETED",
        "source_sha256": {
            str(p.relative_to(ROOT)).replace("\\", "/"): digest(p)
            for p in (rtl, harness, proof, synthesis, Path(__file__).resolve(),
                      ROOT / "hardware/verification-requirements.txt")
        },
    }

    def stage(name, script, expected_failure=False):
        result = run(args.yosys, ["-Q", "-T", "-s", str(script.relative_to(ROOT))])
        log = result.stdout + result.stderr
        log_path = reports / ("shared-address-" + name + ".log")
        log_path.write_text(log, encoding="utf-8")
        if expected_failure:
            # A parser error, absent tool or unsupported cell is NOT fault detection.
            passed = result.returncode != 0 and "proof did fail" in log
        elif name == "proof":
            passed = (result.returncode == 0 and
                      "SAT proof finished - no model found: SUCCESS!" in log and
                      "SAT solving finished - model found:" in log)
        else:
            passed = result.returncode == 0
        record["stages"][name] = {
            "status": "PASS" if passed else "FAIL",
            "tool_exit_code": result.returncode,
            "expected_assertion_failure": expected_failure,
            "log": str(log_path.relative_to(ROOT)).replace("\\", "/"),
            "log_sha256": digest(log_path),
        }
        if not passed:
            raise RuntimeError(name + " failed; inspect " + str(log_path))

    try:
        version = run(args.yosys, ["-V"])
        if version.returncode:
            raise RuntimeError("Yosys version check failed")
        record["tool_version"] = (version.stdout + version.stderr).strip()
        stage("proof", proof)
        stage("synthesis", synthesis)

        # A disposable mutation removes the two logical-module address bits.
        # Force A1 and A2 to request identical offsets: both would alias at zero.
        original = "{channel, slot, rank, bg, ba, row, col, byte_lane}"
        source = rtl.read_text(encoding="utf-8")
        if source.count(original) != 1:
            raise RuntimeError("Expected exactly one mapper assignment for the negative control")
        mutant = work / "dropped_module_bits.sv"
        mutant.write_text(source.replace(original,
                         "{2'b00, rank, bg, ba, row, col, byte_lane}"), encoding="utf-8")
        bad_script = work / "negative_control.ys"
        bad_script.write_text(
            "read_verilog -formal -sv .tools/hdl-work/dropped_module_bits.sv\n"
            "read_verilog -formal -sv hardware/formal/p8s_backing_address_formal.sv\n"
            "prep -top p8s_backing_address_formal -flatten\n"
            "chformal -cover -remove\nchformal -lower\n"
            "sat -prove-asserts -verify -set-def-inputs "
            "-set request_a 37'd0 -set request_b 37'h0800000000 "
            "-show request_a -show request_b -show address_a -show address_b\n",
            encoding="utf-8",
        )
        record["negative_control"] = {
            "mutation": "Zero channel and slot contribution, causing distinct module identities to alias",
            "request_a": "0x0000000000",
            "request_b": "0x0800000000",
            "mutant_sha256": digest(mutant),
            "script_sha256": digest(bad_script),
        }
        stage("negative-control", bad_script, expected_failure=True)
        record["overall"] = "PASS"
    except (OSError, RuntimeError) as error:
        record["overall"] = "FAIL"
        record["error"] = str(error)
    finally:
        manifest_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Hardware address-map verification:", record["overall"])
    print("Evidence: docs/reports/shared-address-proof.json")
    return 0 if record["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
