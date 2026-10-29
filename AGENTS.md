# Agent instructions — NCARD

You are engineering NCARD, an exploratory networked local-LLM inference card.
The earlier P8S work (an exploratory, DRAM-free nonvolatile main-memory module, not an SSD swap tool) is a legacy sub-project.

## Active product: NCARD (ADR 0011, 2026-10-29)
NCARD is a networked local-LLM inference card: unified high-bandwidth memory per card,
a weight tier targeting nonvolatile memory, and RDMA-class links for multi-card models.
DRAM is permitted in NCARD (KV cache, activations, and weights until NVM qualifies).
The P8S DRAM-free DIMM work below is retained as reference; its no-DRAM rule applies to P8S only.

## Nonnegotiable constraints
- NCARD: evaluate memory bandwidth, capacity, link latency/bandwidth, power, cost and availability for every candidate; never present vendor tok/s claims as measurements.
- P8S only: no DDR DRAM chips or DRAM cache in the proposed memory module. Existing CPU SRAM caches are outside the module scope.
- P8S only: preserve the long-term objective of replacing external DDR RAM with nonvolatile cells; first research milestone is DDR3-class behavior, later DDR5-class.
- Keep **targets, assumptions, vendor specifications, simulation results and measured prototypes** clearly labeled separately.
- P8S only: never claim that DDR-derived MRAM devices are automatically pin/protocol/firmware compatible with commodity DIMM slots.
- Evaluate read AND write latency, bandwidth, endurance, density, capacity, cost, energy, data retention and power-loss recovery.
- Never invent datasheet numbers, citations, measurements or completed fabrication.
- Prefer first-principles calculations and small reproducible experiments.
- Do not order hardware, push to remote repositories or spend money without explicit user authorization.

## Coding conventions
- Python 3.10+ standard library initially; no dependencies required for starter.
- Add deterministic tests for all simulation logic.
- Expose assumptions as CLI parameters and label outputs as illustrative, not benchmarks.
- Keep architecture decision records in docs when making important choices.

## Current NCARD task
Survey candidate compute chips and RDMA links with sourced specifications, then evaluate them with simulator/ncard.py.
(The original P8S first task, a trace simulator and bank-count report, is complete.)
