# ADR 0004: Preserve experiment inputs and exact address geometry

Status: software validation decision, 2026-10-14; no hardware validation.

## Context

An adversarial audit found successful CLI exits that left Markdown/CSV where
JSON was requested, or replaced the input trace. Float-based hotset sizing
failed for large valid address spaces. The component replay also accepted
interleaved line geometry that overfilled an individual physical bank while
remaining inside its total configured capacity.

## Decision

Preflight every known output/input set before writing artifacts. Outputs must
be distinct files and cannot alias known trace, code or source evidence inputs.
Use resolved paths plus existing-file identity to catch relative spellings,
symbolic links and hard links. The bank suite checks its full output set before
its first scenario. Existing ordinary output files can still be regenerated.
This is not a multi-file atomic commit or a defense against concurrent path
changes; filesystem failures can still interrupt publication.

Use exact rational hotset geometry with the fraction's displayed decimal
meaning, matching the existing payload-rate convention. Compute the ceiling
with integer arithmetic rather than converting a large line count to float.
These enormous spaces are software boundary tests, not density/capacity claims.

The MR5 component experiment's line size must both be a multiple of the
combined beat width and divide the combined capacity of every physical bank.
This restriction makes whole-line round-robin interleaving tile the reported
physical banks without an overrun. Supporting partial final lines would need
an explicit alternate address mapping. The generic workload simulator retains
its abstract capacity and line assumptions.

Reset recovery in the diagnostic driver must fast-forward startup only while
the controller remains in STARTUP. One sufficiently long clock tick can
already finish the guard; the controller API's existing precondition remains.

## Validation boundary

Deterministic regressions preserve input bytes under output collisions, check
large geometry and exact interleaving, and exercise coarse-clock recovery.
Randomized traces and controller byte-state oracles check software invariants.
The [audit report](../reports/adversarial-audit.md) records findings and limits.
None of these checks verifies physical cells, electrical timing, retention,
endurance, power-loss atomicity, DDR performance or DIMM compatibility.
