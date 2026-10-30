# ADR 0015: Product name P8S Moexa

**Date:** 2026-10-30.
**Status:** accepted (user decision). The trademark check is still pending.

## Context

- "NCARD" and "NDevice" are already used by others, according to the user.
- **P8S** is the user's company name.
- Five candidates were screened with a quick web search on 2026-10-30.
  - **No AI product found:** Moexa, Ondra, Oxbow, Moebi.
  - **Close to an existing name:** Strativ, near Strativa AI.
  - **Already used:** Lokai, Kairn, Hearth and Tarn were dropped.
- A web search is not a trademark clearance.

## Decision

- **Company:** P8S.
- **Product family:** **P8S Moexa**. The name combines MoE (mixture of
  experts, the model type the device is built to run) with "exa".
  - **Moexa One:** the v1 Developer Edition, targeted for 31 March 2027
    ([release plan](../ncard/release-plan-q1-2027.md)).
  - **Moexa Pro 64:** a v2 candidate with 64 GB.
  - **Moexa Link:** the multi-device peer bridges, formerly NCARD Link
    ([ADR 0013](0013-ncard-link-pcie-peer-connector.md)).
- **P8S NVM-1:** the earlier DRAM-free memory-module research
  ([overview](../p8s.md)) remains a legacy research line of the same company.

## What changes and what does not

- **Renamed:** user-facing text in the README, AGENTS.md, the release plan,
  the v1 prototype plan, the roadmap note and both published pages.
- **Kept as the internal codename "NCARD":**
  - code and paths: `simulator/ncard.py`, `experiments/ncard_candidates.py`,
    `tools/llama_routing/ncard_routing.cpp`, `docs/ncard/`;
  - report file names;
  - the dated ADRs 0011–0014 and the dated measurement reports.
  - This keeps every recorded reproduce command working.
- **Not done by Claude:** renaming the GitHub repository (currently NDevice),
  registering trademarks or buying domains. These need the user.

## Before public use

Check trademark registers for electronics and software (Nice classes 9 and
42):

- USPTO;
- EUIPO;
- India's IP office, if selling there.

Also check the .com and .ai domains and the social-media handles.
