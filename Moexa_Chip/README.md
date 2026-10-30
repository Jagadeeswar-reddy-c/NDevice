# Moexa Chip (long term)

P8S's own accelerator silicon
([ADR 0016](../docs/decisions/0016-hardware-strategy-own-board-and-os.md)).

**Status:** not started, by decision. A modern SoC or accelerator typically
needs tens of millions of dollars and 2–4 years (rough industry figure, not
sourced). That only makes sense with revenue from the board and software.

## Scope when it starts

- **An inference accelerator, not a general CPU.** It would target the two
  limits the market survey found:
  - weight bandwidth during decode;
  - compute during prompt reading.
- **Nonvolatile weight tier:** the P8S NVM-1 research ([overview](../docs/p8s.md))
  studies nonvolatile memory cells for main memory. A chip that reads weights
  from nonvolatile memory at high bandwidth is that research line's long-term
  connection to Moexa (ADR 0011).

## Before starting

1. Moexa One and the Moexa Board ship and show demand.
2. Measured data from the field: which models, context lengths and bottlenecks
   users hit.
3. **A feasibility study:**
   - process node;
   - IP licensing;
   - memory interface;
   - estimated cost (NRE) and unit cost.
