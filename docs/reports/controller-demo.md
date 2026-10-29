# P8S NVM-1 behavioral controller experiment

**Software simulation only: no synthesizable RTL, soft-CPU execution or physical measurements.**

## Reproduce

```powershell
py -3.11 -m experiments.controller_demo --capacity-bytes 4194304 --clock-ns 10 --read-access-ns 35 --read-cycle-ns 35 --write-cycle-ns 35 --write-pulse-ns 20 --write-recovery-ns 20 --turnaround-ns 20 --startup-ns 3000000 --response-hold-cycles 3
```

The command reproduces these model inputs using default output locations; use --json, --report
and --trace to choose other paths. The demo bounds capacity, cut positions and total steps
before execution; these resource limits do not change the controller API.

Matching [JSON](<controller-demo.json>) and [phase/pin trace](<controller-pin-trace.csv>) preserve the inputs and outputs.

## Timing assumptions

```json
{
  "capacity_bytes": 4194304,
  "clock_ns": 10,
  "read_access_ns": 35,
  "read_cycle_ns": 35,
  "write_cycle_ns": 35,
  "write_pulse_ns": 20,
  "write_recovery_ns": 20,
  "turnaround_ns": 20,
  "startup_ns": 3000000
}
```

[The controller contract](../controller.md) separates source limits, configured margins and edge semantics.
The media starts UNKNOWN and is initialized through controller transactions. Startup fast-forward
skips inactive trace rows while retaining the full configured delay.

The first write response is held for 3 additional clock cycles before acceptance.

## Request/response simulation

| Operation | Byte offset | Bytes | Generated-response latency ns | Consumed-response latency ns | Data | Error |
|---|---:|---:|---:|---:|---|---|
| write | 0 | 4 | 80 | 120 | n/a | none |
| read | 0 | 4 | 100 | 110 | 0x11223344 | none |
| write | 1 | 1 | 60 | 70 | n/a | none |
| read | 0 | 4 | 100 | 110 | 0x1122AA44 | none |
| read | 1 | 2 | 0 | 10 | n/a | misaligned_address |
| read | 0 | 4 | 80 | 90 | 0x1122AA44 | none |

Read and write word phases use the configured rounded delays. Four-byte requests
require two words; direction changes add the configured guard. Responses remain stable
under backpressure and can be consumed only on a later clock edge. This is diagnostic
driver traffic, not an application, CPU benchmark or electrical waveform.

## Interruption sweep

Each trial first initializes a known old value through the controller, then requests a
different four-byte value. The cut occurs before phase completion on the selected edge.
The recovery read exposes UNKNOWN rather than inventing old/new/partly programmed data.

| Fault | Cut ns after acceptance | Phase before cut | Bytes after cut, low address first | Read known mask | Response had been generated |
|---|---:|---|---|---|---|
| power_loss | 10 | WRITE_PULSE | ?? ?? BB AA | 0xFFFF0000 | false |
| power_loss | 20 | WRITE_PULSE | ?? ?? BB AA | 0xFFFF0000 | false |
| power_loss | 30 | WRITE_RECOVERY | ?? ?? BB AA | 0xFFFF0000 | false |
| power_loss | 40 | WRITE_RECOVERY | ?? ?? BB AA | 0xFFFF0000 | false |
| power_loss | 50 | WRITE_PULSE | 44 33 ?? ?? | 0x0000FFFF | false |
| power_loss | 60 | WRITE_PULSE | 44 33 ?? ?? | 0x0000FFFF | false |
| power_loss | 70 | WRITE_RECOVERY | 44 33 ?? ?? | 0x0000FFFF | false |
| power_loss | 80 | WRITE_RECOVERY | 44 33 ?? ?? | 0x0000FFFF | false |
| power_loss | 90 | RESPONSE | 44 33 22 11 | 0xFFFFFFFF | true |
| reset | 10 | WRITE_PULSE | ?? ?? BB AA | 0xFFFF0000 | false |
| reset | 20 | WRITE_PULSE | ?? ?? BB AA | 0xFFFF0000 | false |
| reset | 30 | WRITE_RECOVERY | ?? ?? BB AA | 0xFFFF0000 | false |
| reset | 40 | WRITE_RECOVERY | ?? ?? BB AA | 0xFFFF0000 | false |
| reset | 50 | WRITE_PULSE | 44 33 ?? ?? | 0x0000FFFF | false |
| reset | 60 | WRITE_PULSE | 44 33 ?? ?? | 0x0000FFFF | false |
| reset | 70 | WRITE_RECOVERY | 44 33 ?? ?? | 0x0000FFFF | false |
| reset | 80 | WRITE_RECOVERY | 44 33 ?? ?? | 0x0000FFFF | false |
| reset | 90 | RESPONSE | 44 33 22 11 | 0xFFFFFFFF | true |

A completed first word can survive while the second word becomes unknown. A response
lost after all word commits is a different case: modeled media contains the new data
despite loss of the volatile acknowledgement. This does not prove hardware atomicity
or justify claiming every unacknowledged request failed to take effect.

## Hardware boundary

[Board selection and partial BOM](../hardware/board-selection.md) record the current
pin, voltage, thermal and cost gates. No board, carrier or component has been ordered.
The next validation boundary is reviewed RTL, actual constraints/timing closure and
physical pin/rail/transaction measurements. The DDR3 bandwidth target and eventual
DDR5-class objective remain unachieved; ordinary DIMM compatibility is unresolved.
