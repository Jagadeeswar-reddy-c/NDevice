# Normalized open-row metadata: hardware verification

Run date: 2026-10-15. **Formal RTL verification and generic synthesis only;
no physical measurement or DDR4 compatibility/performance result.**

The [bank cell](../../hardware/rtl/p8s_row_bank.sv) and
[64-bank channel assembly](../../hardware/rtl/p8s_open_rows.sv) implement the
logical subset defined in [ADR 0010](../decisions/0010-normalized-row-tracking.md).
They remember row addresses and open/closed flags, with no payload storage.
The two-channel accounting is 288 bytes of control metadata; a complete
two-channel endpoint has not been implemented.

**Final run: PASS for all five verification stages**, including 64 successful
channel-partition induction results and both expected assertion failures.
[The machine record](open-rows-proof.json) contains the checked source/log
hashes, tool version and individual results. The checks have the following scope:

| Check | Scope |
|---|---|
| Bank-cell temporal induction | 28 expanded assertions: four ordered positions, correct read/write row, faults, nonoverlap, next-state and reset; arbitrary defined commands, selects and initial metadata |
| Channel temporal induction, 64 bank partitions | Two next-state properties for each fixed bank with arbitrary target addresses and commands; includes PRE/PREA isolation across all sockets/ranks/banks |
| Single-bank routing in all 64 partitions | Four vector comparisons: read issue, write issue, issue row and fault, when all four positions target the partition's fixed bank |
| Generic synthesis and structural checks | Synthesizable one-channel logic; no target-cell mapping, placement, routing or clock qualification |
| Negative control: accept AP | A deliberately broken bank cell must fail the assertion proof |
| Negative control: ignore socket in PREA | A deliberately broken channel decoder must fail the bank-state proof |

These proofs are two-state logical checks. The cell proof explicitly requires
defined inputs/initial registers. Channel partitions use Yosys's Boolean SAT
semantics, arbitrary initial metadata and no command-sequence assumptions;
they do not model X propagation. Induction establishes the stated transition
properties beyond a finite example trace. Each partition must produce its
own successful induction result; a partial set cannot count as PASS.

The routing check deliberately has a narrower scope than the state check:
arbitrary mixed-bank issue-output sequences still require a complete
integration proof. No proof here checks command timing legality. A four-
position frame is logical ordering, not evidence that the implementation can
run at DDR4-2133. No command capture/collection delay is measured.

The first attempted monolithic reference table exceeded the practical limits
of the current WASM verification tool. The checked partitioned harness reduces
each state question to one bank while retaining free command addresses. The
source revision and expanded 64-partition script hash distinguish the checked
method. Tool/parsing failures and timeouts cannot satisfy either negative
control: the runner requires the actual assertion-failure marker.

The four independent groups contain sixteen bank partitions each and run in
parallel. The initial serial runner timed out before completing all cases;
that run remained FAIL. An earlier synthesis result was also conservatively
rejected because the runner expected a fixed marker count while the tool
emitted three structural checks. The final runner requires a clean tool exit,
a successful structural-check marker and its explicit `check -assert` command.
Neither event was
counted as a hardware failure or a successful proof.

Generic synthesis reported 18 positive-edge logical flip-flops per bank cell,
64 cells per channel, and 1,152 state bits per channel. These are generic
netlist counts; 288 bytes is the two-channel row-metadata accounting, **not**
the area, total storage, cost or size of a complete controller/module. No
technology mapping or target-clock achievement is established. The tool was
Yosys 0.70, Git `28ba3cb92`, using the pinned optional YoWASP installation.

Reproduce from the workspace root:

```powershell
py -3.11 hardware/verify_open_rows.py --yosys .tools/hdl-venv/Scripts/yowasp-yosys.exe
```

Optional development tools are described in [the hardware README](../../hardware/README.md).
The runner writes source/log hashes and tool version to the machine record.
The full checked logs are:

- [Bank-cell proof](open-rows-bank-proof.log)
- [All 64 channel partitions](open-rows-channel-proof.log)
- [Generic synthesis](open-rows-synthesis.log)
- [Expected unsupported-AP counterexample](open-rows-negative-ap.log)
- [Expected cross-slot PREA counterexample](open-rows-negative-slot.log)

The module is incomplete for ordinary RAM service. Auto-precharge, complete
command/mode/training behavior, PHY/SPD, burst data/masks, deadlines, shared-array
scheduling, ECC/wear, actual NVM capacity and power-loss recovery remain open.
There is no host backpressure permitting its diagnostic faults to substitute
for correct legal DDR4 behavior. No hardware was ordered, programmed or measured.
