# ADR 0011: Pivot to NCARD, a networked local-inference card

Status: proposed direction and first estimator, 2026-10-29. No hardware
selected, ordered, built or measured.

## Context

On 2026-10-29 the user asked to rework the project toward a local LLM
inference device in the class of the Tiiny AI Pocket Lab, made "more effective
and more advanced", and named it **NCARD**. They added a requirement: cards
communicate over RDMA so several devices can run models larger than one card
holds.

Reported Pocket Lab configuration (press and one independent analysis, not
first-party specifications; the vendor site returned HTTP 403):

- 12-core Armv9.2 SoC plus a discrete NPU; about 160–190 TOPS reported.
- "80 GB LPDDR5X" is two pools: 32 GB on the SoC side and 48 GB on the NPU
  side, joined by PCIe Gen4 x4 (about 8 GB/s by the analysis's estimate).
- Headline: GPT-OSS-120B at about 20 tok/s. That is a mixture-of-experts
  model with about 5.1B active parameters per token.
- The independent analysis attributes 16.85 tok/s at 256 tokens of context and
  4.47 tok/s at 65K, and points to the split pools as the bottleneck.

Prior art for multi-device inference: Mac Studio clusters that run exo over
RDMA on Thunderbolt 5 (macOS 26.2). Reported round-trip latency is 5–50 µs,
versus about 300 µs over TCP.

## Decision

1. The active product becomes **NCARD**: a local inference card with
   (a) one unified high-bandwidth memory pool per card, avoiding the
   Pocket Lab's split-pool design, (b) a memory tier for read-mostly model
   weights that targets nonvolatile memory once a part can meet bandwidth, and
   (c) an RDMA-class link between cards for tensor-parallel inference.
2. **DRAM is permitted in NCARD** for the KV cache, activations and, until an
   NVM part qualifies, weights. This relaxes the earlier "no DRAM in the
   module" rule. The user answered "yes" to the question of relaxing it. The
   weights-in-NVM goal keeps the nonvolatile-memory research objective alive.
3. P8S DDR3/DDR4 module work (ADR 0001–0010) is retained as reference. It is
   not deleted. Its simulator, RTL and proofs remain valid within their scope.

## First-principles basis

Single-stream decode reads every active weight once per token, so it is
bandwidth-bound. `simulator/ncard.py` models a token as weight-tier traffic,
KV-tier traffic and link traffic. It covers pipeline parallelism (layers split
across cards) and tensor parallelism (each layer split, two ring all-reduces
per layer). See [the scaling report](../reports/ncard-scaling.md).

Illustrative findings under the stated assumptions:

- **Link latency, not link bandwidth, decides multi-card scaling.** Each
  all-reduce carries only one activation vector (KB-scale). With 36 layers and
  8 cards, a token needs 72 all-reduces of 14 steps, about 1,000 latency hops.
  At 300 µs (TCP-class), adding cards makes decode slower. At 1–5 µs
  (RDMA-class), it scales. RDMA is therefore a requirement for tensor
  parallelism, not an optional feature.
- **Pipeline parallelism adds capacity, not single-stream speed.**
- **NVM weights need parallel cards or much faster parts.** A 25 GB/s weight
  tier gives single-digit tok/s on one card under these assumptions.

## Consequences and open items

- NCARD hardware is unselected: SoC/NPU, memory type, link PHY (RoCE Ethernet,
  Thunderbolt/USB4 or PCIe) and enclosure are all open.
- Next: replace assumed card numbers with sourced candidate SoC/memory specs,
  model batching and prefill, and survey NVM bandwidth for the weight tier.
- No hardware may be ordered and no money spent without explicit user
  authorization.
- A simulation cannot establish that any device, link or software stack works.

## Sources

- bay41, "I Reverse-Engineered the TiinyAI Pocket Lab From Marketing Photos":
  https://bay41.com/posts/tiiny-ai-pocket-lab-review/
- Notebookcheck, Pocket Lab 80 GB LPDDR5X announcement:
  https://www.notebookcheck.net/Tiiny-AI-Pocket-Lab-Mini-PC-with-12-core-ARM-CPU-and-80-GB-LPDDR5X-memory-unveiled-ahead-of-CES.1182794.0.html
- hardware-corner.net, RDMA over Thunderbolt for Mac LLM clusters:
  https://www.hardware-corner.net/mac-rdma-over-thunderbolt-llm/
- PowerInfer (arXiv 2312.12456): https://arxiv.org/abs/2312.12456
