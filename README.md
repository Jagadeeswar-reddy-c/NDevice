# NCARD: networked local-inference card

NCARD is an exploratory design for a compact card that runs large language
models locally and links to peer cards over an RDMA-class fabric, so several
cards can serve models bigger than one card holds. It aims to improve on
split-memory edge devices such as the Tiiny AI Pocket Lab. The design uses one
unified high-bandwidth memory pool per card, a weight tier that targets
nonvolatile memory, and low-latency links between cards.

**v1 plan** ([ADR 0014](docs/decisions/0014-v1-single-device.md)): base design is a CIX P1-class SoC with 32 GB and two striped PCIe 4.0 SSDs; a single
low-price device on a low-cost Arm SoC, built software-first. The software
includes flash expert offload with prefetch, an 8-bit KV cache and MoE-aware
speculative decoding. The memory size (32 or 64 GB) will be chosen near
production, when memory prices are known.

**Later, multi-card design** ([ADR 0012](docs/decisions/0012-usb-c-port-architecture.md),
[ADR 0013](docs/decisions/0013-ncard-link-pcie-peer-connector.md)): each card has
USB-C power, a USB-C port to the laptop (used on card 1 only), and two NCARD Link
ports carrying PCIe 4.0 x8. Cards are stacked and daisy-chained through rigid
bridges: laptop → card 1 → card 2 → … → card N.

**Status:** research and first-principles modeling only. No hardware has been
selected, ordered, built or measured. See
[ADR 0011](docs/decisions/0011-ncard-pivot.md).

## Why the design looks like this

Single-stream LLM decoding is bandwidth-bound: every active weight is read once
per token. Splitting a model across cards adds capacity, but tensor
parallelism needs about a thousand small all-reduce messages per token, so
**link latency, not link bandwidth, decides whether more cards help**. In
[the scaling estimate](docs/reports/ncard-scaling.md), TCP-class latency makes
8 cards slower than 1, while RDMA-class latency lets throughput scale.

## Quick start

Python 3.10+ with the standard library only.

```powershell
py -3.11 -m unittest discover -s tests -v
py -3.11 -m simulator.ncard --help
py -3.11 -m simulator.ncard --card-counts 1,2,4,8 --link-latency-us 5
```

Every model, card and link value is a command-line assumption. Outputs are
illustrative estimates, not benchmarks.

## Layout

- `simulator/ncard.py`: multi-card decode estimator (weight tier, KV tier,
  pipeline and tensor parallelism over a link).
- `docs/decisions/`: architecture decision records. ADR 0011 onward cover NCARD.
- `docs/reports/`: generated and written reports.
- **Legacy P8S** (ADR 0001–0010): the DRAM-free DDR3/DDR4 memory-module research
  that preceded NCARD, including its trace simulator (`simulator/memory_sim.py`),
  RTL and formal proofs (`hardware/`). See [the P8S overview](docs/p8s.md). The
  NVM findings feed NCARD's weight-tier research.

## Ground rules

Targets, assumptions, vendor specifications, simulation results and
measurements stay separately labeled. No datasheet numbers are invented. No
hardware is ordered and no money is spent without explicit authorization.
