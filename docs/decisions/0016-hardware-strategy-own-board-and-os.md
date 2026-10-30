# ADR 0016: Hardware strategy: own OS and software now, own board in v2, own chip later

**Date:** 2026-10-30.
**Status:** accepted (user decision).

## Context

The [market survey](../reports/market-survey-2026-10.md) shows where
Moexa One loses:

- **Prompt reading:** 10–60× slower than 128 GB boxes.
- **Answer speed:** 2–4× slower than $3,000+ boxes.
- **Memory:** 32 GB.

The user asked whether P8S should design its own CPU, motherboard, RAM and
OS, as the market leaders do.

Feasibility by layer:

| Layer | Feasible for P8S | Effect on Moexa's weak spots |
|---|---|---|
| CPU / AI chip | Not now. A modern SoC typically needs tens of millions of dollars and 2–4 years (rough industry figure, not sourced). Tiiny also buys its chips (CIX P1 plus a discrete NPU, per bay41) | Would fix bandwidth and prefill, at chip-company cost |
| DRAM chips | No. Only Samsung, SK hynix, Micron (and CXMT) make DRAM | None |
| Motherboard | Yes, around a bought SoC or module | Removes unneeded I/O. Can add up to 4 SSDs (the CIX P1 has 16 PCIe Gen4 lanes, 2P) and an accelerator slot. Cannot raise the SoC's own bandwidth or compute |
| Operating system | Yes | Frees about 1–1.5 GB of RAM for the expert cache and reduces jitter (estimate) |
| Software kernels and engine | Yes, the core | Memory efficiency is measured at 35–45% on this chip, and 60% would add 30–40% speed. This is the largest lever |

## Decision

A staircase, with each work stream in its own top-level folder:

1. **Now (Q1 2027 release):**
   - **`Moexa_OS/`:** a minimal, headless Linux image tuned for inference.
   - **`Moexa_Engine/`:** the expert-streaming engine.
   - **`Moexa_Kernels/`:** memory-efficiency measurement and tuned kernels.
2. **v2 (late 2027):** **`Moexa_Board/`**, our own motherboard around a
   bought SoC or module.
   - Remove display, camera and cellular I/O.
   - Add up to 4 M.2 SSD slots, an accelerator slot and a USB-C device port.
   - Choose the SoC from measured results.
3. **Later, with revenue:** **`Moexa_Chip/`**, our own accelerator. This
   connects to the P8S NVM-1 research ([overview](../p8s.md)).

## Consequences

- The Q1 2027 release plan gains Moexa OS as a deliverable.
- `docs/ncard/` and `simulator/` stay the research and estimation layer.
  Product code lives in the `Moexa_*` folders.
- No hardware is ordered and no money is spent without explicit user
  authorization (AGENTS.md).
