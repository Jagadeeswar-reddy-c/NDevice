# ADR 0010: Add normalized per-bank row metadata

Status: implemented logical HDL sub-block, 2026-10-15; physical implementation
and complete DDR4 behavior remain unqualified.

## Decision

Advance beyond [ADR 0009's](0009-shared-array-controller.md) address wiring by
implementing active-row metadata for one logical channel. Instantiate 64 bank
cells: two sockets × two ranks × four bank groups × four banks. Each holds a
17-bit row and one open bit. This is **1,152 control bits per channel**, or
288 bytes of logical metadata for two channels. The RTL describes flip-flops,
not payload memory, a row-data cache, DRAM or a fabricated array. No two-channel
top-level implementation or physical storage technology is selected here.

Accept four normalized command positions in order within a logical frame.
This preserves ordering for a possible frontend that delivers several CK
positions together. It does not select a PHY or establish a clock rate. A
four-CK frame at the rounded DDR4-2133 rate would span 3.750586 ns, requiring
266.625 million frame updates/s if used continuously. That is a **calculated
target**, not an achieved operating frequency. Command collection, decoding,
the four-position combinational path and register/launch delays must all fit
the eventual per-command deadline, measured from the original pin event.

Keep a channel's state in its own domain. These modules contain no channel
crossing, shared-array arbiter, data capture, DDR strobes or host wait signal.
Their issue outputs are internal metadata indications, not completed memory
transactions. They are not wired to the backing-address mapper in a complete
endpoint yet.

## Supported logical subset

The custom three-bit opcodes describe NOP, ACT, READ, WRITE, single-bank PRE
and rank-scoped PREA. They are not raw DDR4 encodings. ACT on a closed bank
saves the row. READ/WRITE use the previously saved row. PRE closes one bank;
PREA closes the sixteen banks of the selected socket and rank. A synchronous
controller reset clears metadata and suppresses issue indications. It is not
the complete DDR4 RESET_n, startup, persistent-data recovery or training flow.

A second ACT while open, an access while closed, an unsupported opcode or an
auto-precharge access raises a diagnostic fault. Such an access is not issued;
a second ACT does not overwrite the saved row. Closing an already closed bank
is a logical no-op. Faults are per-position pulses rather than a sticky host
error or a permission to stall a DIMM transaction. The production endpoint
must implement every advertised legal operation; this subset cannot boot a PC.

Auto-precharge is explicitly unsupported rather than immediately clearing a
bank on READ/WRITE. Its scheduled close must eventually honor read, write,
minimum-active and precharge timing. Raw command decoding, refresh/mode and
training behavior, additive latency, burst/chop/column interpretation, timing
legality, byte masks and payload ordering remain outside this block. The
frontend must not silently turn unimplemented legal commands into NOPs.

## Verification and consequences

Use [the hardware-only verification runner](../../hardware/verify_open_rows.py)
for bank-cell transition/output proofs, 64 separate channel bank-state proofs,
single-bank issue-routing checks and generic synthesis. The partitioned
channel checks leave normalized command values and metadata-target addresses
unconstrained. Separate routing checks target one constant bank per case; they
do not establish all mixed-bank issue-output behavior. Deliberate unsupported-
AP acceptance and cross-slot PREA faults must produce actual counterexamples.

[The verification report](../reports/open-rows-proof.md) records the result and
limits. Formal steps carry no physical time. Even ACT followed immediately by
READ is tested as logical input ordering; passing that check does not make it
a legal DDR4 pin sequence. There is no new NVM timing, density, cost, energy,
endurance, retention or power-loss measurement. Resolving the actual array and
memory-side PHY remains the product's critical feasibility gate.
