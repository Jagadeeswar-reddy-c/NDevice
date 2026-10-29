# P8S hardware logic

The implemented blocks are `rtl/p8s_backing_address.sv` (address wiring),
`rtl/p8s_row_bank.sv` and `rtl/p8s_open_rows.sv` (normalized active-row metadata
for one channel). They are **not** a complete DDR4 controller, PHY, payload
memory, SPD implementation or FPGA bitstream. Their inputs are normalized
internal fields, not DDR4 command pins. The blocks are not yet integrated into
a complete endpoint.

`formal/p8s_backing_address_formal.sv` checks field recovery, arithmetic mapping,
disjoint module ranges, address boundaries and injectivity for two arbitrary
defined tuples. It has no assumptions constraining the request values.
`verify_address_map.py` invokes Yosys, runs generic synthesis and requires an
intentional module-alias mutation to fail the assertion proof. This Python
file is a development verification runner, not product/host software.

With an existing compatible Yosys on PATH:

```powershell
py -3.11 hardware/verify_address_map.py
py -3.11 hardware/verify_open_rows.py
```

The optional workspace-local tool setup used for the checked report is:

```powershell
py -3.11 -m venv .tools/hdl-venv
.\.tools\hdl-venv\Scripts\python.exe -m pip install -r hardware/verification-requirements.txt
py -3.11 hardware/verify_address_map.py --yosys .tools/hdl-venv/Scripts/yowasp-yosys.exe
py -3.11 hardware/verify_open_rows.py --yosys .tools/hdl-venv/Scripts/yowasp-yosys.exe
```

The simulator still requires only Python's standard library. This optional
tool is for hardware development; it changes no product host configuration.
Temporary tools, the generic netlist and mutated test copy remain under
`.tools/`, excluded from Git. No target-device placement or timing is run.

Evidence is written to [the verification record](../docs/reports/shared-address-proof.json)
with source/log hashes and tool version. [The human-readable report](../docs/reports/shared-address-proof.md)
states the exact limits. [The controller design](../docs/hardware/shared-array-controller.md)
separates this implemented block from the remaining hardware.

The row-state runner checks the bank cell, all 64 fixed-bank state partitions,
single-bank issue routing and generic synthesis without technology mapping.
Two deliberate faults must fail: accepting unsupported auto-precharge and
closing another socket's rank on PREA. See [ADR 0010](../docs/decisions/0010-normalized-row-tracking.md)
for the supported subset and [the row-state report](../docs/reports/open-rows-proof.md)
for the exact proof scope. The two-channel logical metadata total is 288 B;
there is no payload cache. Physical command capture, timing, auto-precharge,
mode/training, data/masks and NVM service remain open. Formal command positions
are not nanoseconds, and faults are not a permitted host wait mechanism.
