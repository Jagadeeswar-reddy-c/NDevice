# Shared-array address mapper: hardware logic verification

Run date: 2026-10-15. **Formal RTL verification and generic synthesis only;
no physical P8S measurement, FPGA bitstream or DDR4 compatibility result.**

The [implemented mapper](../../hardware/rtl/p8s_backing_address.sv) converts
normalized channel, socket, rank, bank-group/bank, row, column and lane fields
into the proposed 37-bit backing-byte namespace. It is combinational wiring.
The namespace spans four distinct 32 GiB ranges, not four copies of one range.

| Check | Observed tool result |
|---|---|
| Parse/elaborate and structural checks | PASS |
| 28 source assertions: field recovery, independent widened arithmetic, module ranges, zero/max boundaries, equality/injectivity | PASS for all defined pairs of input tuples under the two-state combinational harness |
| Zero and maximum address witness | SAT model found with output zero and `0x1FFFFFFFFF` |
| Generic synthesis and driver/loop checks | PASS; mapper reduces to wiring, with no sequential state or target-cell implementation |
| Negative control: discard channel/socket bits | Expected assertion failure; different A1/A2 identities at the same offset map to zero in the deliberately broken copy |

The negative control returned tool exit code 1 with an actual SAT assertion
failure. It did not pass merely because a tool was missing or a parser failed.
The production RTL was not mutated; the disposable fault copy is under `.tools/`.

Tool: Yosys 0.70, Git `28ba3cb92`, via the pinned workspace-local YoWASP package.
The first run exposed a tool-cell compatibility issue (`$check` needed lowering);
the checked script now lowers formal cells before SAT. The final positive run
and intentional-fault run are distinct in [the machine record](shared-address-proof.json).
That record includes all checked source hashes and log hashes:

- [Assertion proof and boundary model](shared-address-proof.log)
- [Generic synthesis](shared-address-synthesis.log)
- [Expected negative-control failure](shared-address-negative-control.log)

Reproduce from the workspace root:

```powershell
py -3.11 hardware/verify_address_map.py --yosys .tools/hdl-venv/Scripts/yowasp-yosys.exe
```

Use [the hardware README](../../hardware/README.md) for optional tool setup.
The verification runner is development tooling, not a host driver or memory
implementation. No simulator/application/OS/firmware code is changed.

## Limits

This proof assumes already normalized, fully defined logical fields. It
does not verify ACT/open-row tracking, address mirroring, burst decoding,
metastability, startup, electrical waveforms, physical propagation delay,
SPD, training, dual-channel scheduling or actual backing capacity. Two
simultaneously mapped inputs are not proof of two simultaneous physical reads.
It proves no ECC/wear, endurance, retention, power-loss behavior or performance.

[The preliminary controller design](../hardware/shared-array-controller.md)
and [service budget](../hardware/shared-array-service.md) record those remaining
requirements. No NVM array, memory-side PHY, package or fabricated module is
qualified by this result.
