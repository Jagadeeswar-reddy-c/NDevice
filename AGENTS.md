# Agent instructions — P8S Moexa

You are engineering **P8S Moexa**, an exploratory local-LLM inference device by the company P8S
(product name per ADR 0015; internal codename NCARD, kept in code paths, `docs/ncard/` and dated records).
The earlier P8S NVM-1 work (an exploratory, DRAM-free nonvolatile main-memory module, not an SSD swap tool)
is a legacy research line.

## Active product: P8S Moexa (codename NCARD; ADR 0011, 2026-10-29; name ADR 0015, 2026-10-30)
First release: Moexa One Developer Edition, targeted for 31 March 2027, work starting 15 November 2026
(docs/ncard/release-plan-q1-2027.md).
Moexa is a networked local-LLM inference device: unified high-bandwidth memory per card,
a weight tier targeting nonvolatile memory, and RDMA-class links for multi-card models.
DRAM is permitted in Moexa (KV cache, activations, and weights until NVM qualifies).
The P8S DRAM-free DIMM work below is retained as reference; its no-DRAM rule applies to P8S NVM-1 only.

## Nonnegotiable constraints
- Moexa: evaluate memory bandwidth, capacity, link latency/bandwidth, power, cost and availability for every candidate; never present vendor tok/s claims as measurements.
- P8S NVM-1 only: no DDR DRAM chips or DRAM cache in the proposed memory module. Existing CPU SRAM caches are outside the module scope.
- P8S NVM-1 only: preserve the long-term objective of replacing external DDR RAM with nonvolatile cells; first research milestone is DDR3-class behavior, later DDR5-class.
- Keep **targets, assumptions, vendor specifications, simulation results and measured prototypes** clearly labeled separately.
- P8S NVM-1 only: never claim that DDR-derived MRAM devices are automatically pin/protocol/firmware compatible with commodity DIMM slots.
- Evaluate read AND write latency, bandwidth, endurance, density, capacity, cost, energy, data retention and power-loss recovery.
- Never invent datasheet numbers, citations, measurements or completed fabrication.
- Prefer first-principles calculations and small reproducible experiments.
- Do not order hardware, push to remote repositories or spend money without explicit user authorization.

## Coding conventions
- Python 3.10+ standard library initially; no dependencies required for starter.
- Add deterministic tests for all simulation logic.
- Expose assumptions as CLI parameters and label outputs as illustrative, not benchmarks.
- Keep architecture decision records in docs when making important choices.

## Current Moexa task
Execute the Moexa One release plan (docs/ncard/release-plan-q1-2027.md) from the 15 November 2026 start:
measure GPT-OSS-120B routing, build the expert-offload engine, then bring up the Orion O6N board.
Product code lives in the Moexa_* folders (ADR 0016): Moexa_OS, Moexa_Engine, Moexa_Kernels,
Moexa_Board (v2), Moexa_Chip (long term, not started), Moexa_CLI (plug-and-use laptop command, ADR 0017).
(Earlier tasks, the chip survey and the P8S NVM-1 trace simulator, are complete.)
