# P8S Moexa: local large-model inference device

**P8S Moexa** ([ADR 0015](docs/decisions/0015-product-name-p8s-moexa.md)) is
an exploratory design by P8S for a compact device that runs large language
models locally next to a laptop, and later links to peer devices so several
can serve models bigger than one holds. "NCARD" is its internal codename, kept
in code paths (`simulator/ncard.py`, `docs/ncard/`) and in the dated records.

**First release:** the **Moexa One Developer Edition**, targeted for
31 March 2027 with work starting 15 November 2026
([release plan](docs/ncard/release-plan-q1-2027.md)).

It aims to improve on
split-memory edge devices such as the Tiiny AI Pocket Lab. The design uses one
unified high-bandwidth memory pool per card, a weight tier that targets
nonvolatile memory, and low-latency links between cards.

**Moexa One plan** ([ADR 0014](docs/decisions/0014-v1-single-device.md)): base design is a CIX P1-class SoC with 32 GB and two striped PCIe 4.0 SSDs; a single
low-price device on a low-cost Arm SoC, built software-first. The software
includes flash expert offload with prefetch, an 8-bit KV cache and MoE-aware
speculative decoding. A 64 GB, single-SSD variant is the upgrade path if
the two-SSD design falls short.

**Later, multi-device design** ([ADR 0012](docs/decisions/0012-usb-c-port-architecture.md),
[ADR 0013](docs/decisions/0013-ncard-link-pcie-peer-connector.md)): each card has
USB-C power, a USB-C port to the laptop (used on card 1 only), and two Moexa Link
ports carrying PCIe 4.0 x8. Cards are stacked and daisy-chained through rigid
bridges: laptop → card 1 → card 2 → … → card N.

**Status:** research, first-principles modeling and host-PC measurements
with GPT-OSS-20B as a stand-in (expert-cache hit rates, SSD reads,
speculative decoding, prefetch prediction). No device hardware has been
ordered, built or measured. See [ADR 0011](docs/decisions/0011-ncard-pivot.md)
and [the comparison with Tiiny](docs/reports/ncard-vs-tiiny.html).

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

Product work streams ([ADR 0016](docs/decisions/0016-hardware-strategy-own-board-and-os.md)):

- `Moexa_OS/`: minimal headless Linux image tuned for inference.
- `Moexa_Engine/`: the expert-streaming engine (C++; expert cache and SSD layout so far).
- `Moexa_Kernels/`: memory-efficiency measurement and tuned kernels.
- `Moexa_CLI/`: the `moexa` plug-and-use command for laptops ([ADR 0017](docs/decisions/0017-plug-and-use-cli.md)).
- `Moexa_Board/`: v2 motherboard requirements (our own board around a bought SoC).
- `Moexa_Chip/`: long-term accelerator silicon (not started, by decision).

Research and estimation:

- `simulator/ncard.py`: multi-card decode estimator (weight tier, KV tier,
  pipeline and tensor parallelism over a link).
- `simulator/expert_cache.py`, `simulator/expert_prefetch.py`: replay MoE
  routing traces for DRAM cache hit rates and prefetch prediction.
- `tools/`: routing recorders (llama.cpp and Hugging Face), SSD read benchmark,
  speculative-decoding acceptance benchmark.
- `docs/decisions/`: architecture decision records. ADR 0011 onward cover
  Moexa (codename NCARD).
- `docs/reports/`: generated and written reports.
- **P8S NVM-1, legacy research** (ADR 0001–0010): the DRAM-free DDR3/DDR4
  memory-module research that preceded Moexa, including its trace simulator (`simulator/memory_sim.py`),
  RTL and formal proofs (`hardware/`). See [the P8S overview](docs/p8s.md). The
  NVM findings feed Moexa's weight-tier research.

## Ground rules

Targets, assumptions, vendor specifications, simulation results and
measurements stay separately labeled. No datasheet numbers are invented. No
hardware is ordered and no money is spent without explicit authorization.
