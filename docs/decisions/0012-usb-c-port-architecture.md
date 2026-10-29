# ADR 0012: USB-C ports and the daisy-chain topology

Status: user-specified requirement, 2026-10-29 (revised the same day after the
user clarified the chain). Electrical design, controller selection and the
peer protocol are not done. Nothing is built or measured.

## Requirement (user)

Each NCARD has three USB-C ports: one for power and two for data. Cards form
a **daisy chain**. Only the first card connects to the laptop or PC, and the
last card's downstream port stays empty:

```
Laptop ── NCARD 1 ── NCARD 2 ── NCARD 3 ── NCARD 4 ── (empty)
          (+power)   (+power)   (+power)   (+power)
```

Each card's **upstream** data port faces the laptop side: the laptop for card
1, the previous card otherwise. Its **downstream** port faces the next card.
Every card has its own power supply.

## Facts this depends on (sourced)

- USB PD 3.1 Extended Power Range allows at most **240 W** (48 V × 5 A) on one
  USB-C input [GRL, Renesas]. Standard (SPR) chargers stop at 100 W.
- Discrete USB4/Thunderbolt controllers:
  - Intel JHL9580 (Thunderbolt 5) uses a PCIe 4.0 x4 host interface, so data
    is limited to about 64 Gbps. Intel's recommended price is $19
    [Intel, TechPowerUp].
  - ASMedia ASM4242 (USB4, Thunderbolt 4 certified) also uses PCIe 4.0 x4 and
    provides **two** USB4 ports, enough for upstream and downstream on one
    chip [EE Times Asia].
- Linux supports host-to-host USB4/Thunderbolt connections (XDomain). It moves
  data through the host controller's high-speed DMA rings, and
  `thunderbolt-net` runs IP on top. Newer hosts can bond lanes beyond 20 Gbps
  [Linux kernel sources, Phoronix]. **No latency figure was found.**
- Apple ships RDMA over Thunderbolt 5 (macOS 26.2+). Press reports latency
  under 50 µs versus about 300 µs over TCP (secondary; Apple-only).

## Decisions

1. **Power:** each card stays at or below 240 W. Fitting a common 100 W
   charger is a stretch target. This excludes 300 W accelerator cards.
2. **Symmetric data ports:** both data ports are USB4 and can talk
   card-to-card, so cables can go either way round. The port that faces the
   laptop also needs a fallback for laptops without USB4: **USB device
   (peripheral) mode**, so the laptop sees NCARD as a USB network device
   running an inference API. This is the same pattern as the Tiiny Pocket
   Lab. Device-mode support is unverified on every candidate.
3. **Card 1 coordinates.** The laptop talks only to card 1. Card 1 discovers
   the chain, loads model slices onto each card and returns tokens to the
   laptop. Other cards see only their neighbors.
4. **Pipeline parallelism is the default.** It matches the chain naturally:
   each card holds a contiguous block of layers, and activations only move
   between neighbors. The sampled token then travels back up the chain to
   card 1. Tensor parallelism is used only when the measured link latency is
   very low.

## Expected behavior (estimates from `simulator.ncard --topology chain`)

Assumptions: an AMD-class card with a 273 GB/s pool and 192 GB (163 GB
usable), an 8 GB/s link and 8,192 tokens of context. "1T MoE" is a
hypothetical shape: 1T total / 32B active parameters at 4-bit, 61 layers,
hidden 7,168 and 100 kB of KV per token.

| Model | Cards | Tensor 5 µs | Tensor 20 µs | Tensor 50 µs | Tensor 300 µs | Pipeline 5–300 µs |
|---|---:|---:|---:|---:|---:|---:|
| 120B MoE | 1 | 51.9 | 51.9 | 51.9 | 51.9 | 51.9 |
| 120B MoE | 2 | 96.2 | 79.6 | 59.2 | 18.9 | 51.9–50.4 |
| 120B MoE | 4 | 137.3 | 72.7 | 37.4 | 7.4 | 51.9–47.5 |
| 1T MoE (needs 4) | 4 | 32.6 | 24.0 | 15.7 | 4.1 | 9.7–9.6 |

Readings:

- **What the chain buys you:** pipeline lets four cards run a model about four
  times larger at almost one card's speed, whatever the link latency.
- **Tensor parallelism across four chained cards needs ≤ 5–20 µs.** At 20 µs,
  four cards are already slower than two on the 120B shape. A chain has no
  return link, so every all-reduce crosses all three links twice.
- **Target:** ≤ 20 µs one-way per peer link; ≤ 5 µs makes four-card tensor
  parallelism worthwhile.

## Consequences

- **Chip selection favors native USB4.**
  - **AMD Ryzen AI Max+ PRO 495 / Max+ 395:** 128–192 GB at 256–273 GB/s and
    45–120 W. The Framework board shows two USB4 ports (1P), which match the
    upstream/downstream pair.
  - **Jetson Thor:** no USB4 listed. It would need an ASM4242 or JHL9580 on
    its PCIe lanes, and Jetson Linux support for that is unknown.
  - **GB10:** its 140 W TDP inside a 240 W system supply leaves little margin.
- **Each card forwards traffic for the cards behind it.** In pipeline mode,
  that is only the small token on its way back.
- **Failure handling:** a chain breaks if any middle card or cable fails.
  Card 1 must detect a broken chain and report it to the laptop.
- **Open questions:**
  1. Does the chosen SoC support USB device mode on a USB-C port?
  2. What is the measured latency of a custom XDomain DMA service?
  3. How long is the chain and how many cards does it hold?

## Linux evidence and why Apple is ahead (added 2026-10-29)

Apple's RDMA over Thunderbolt is its own kernel driver on its own integrated
controller, delivered with macOS and MLX. On Linux, the hardware building
blocks (XDomain and DMA rings) exist, but the low-latency software layer is
new:

- A forum test of two Strix Halo (Ryzen AI Max+ 395) systems on one USB4
  cable (2P, user-reported) used Soft-RoCE: software RDMA emulated on top of
  IP over `thunderbolt-net`. Reported figures:
  - 66.50 µs RDMA send latency for 2-byte messages
  - 4.27 Gbit/s RDMA send bandwidth for 64 KB messages
  - 8.85 Gbit/s TCP
  - about 0.5 ms ping

  The tester also reports AMD cross-domain USB4 limited to a single lane, and
  vLLM TP=2 working over TCP without a published speedup.
- Intel's **USB4STREAM** was merged into Linux 7.2 (June 2026). It sends raw
  packets between USB4-connected hosts through `/dev/tbstreamX`, bypassing the
  IP stack. A later patch adds a busy-poll option for lower latency at the cost
  of CPU (2P headline). No latency figures were found.

At the reported Soft-RoCE figures (66.5 µs, 0.53 GB/s), the chain estimate
gives the following for the AMD-class card above:

| Cards | Tensor parallel | Pipeline |
|---:|---:|---:|
| 2 | 50.0 tok/s | 51.6 tok/s |
| 4 | 26.2 tok/s | 50.8 tok/s |

So pipeline works today, and tensor parallelism needs the USB4STREAM path, or
better, to approach Apple-class latency. The next step is to measure
USB4STREAM with busy-poll between two USB4 Linux machines.

## Sources
- https://forum.level1techs.com/t/ryzen-ai-halo-usb4-clustering-with-rdma-testing-notes/253117
- https://www.phoronix.com/news/USB4STREAM-In-Linux-7.2
- https://phoronix.com/news/USB4STREAM-Lower-Latency

- https://www.graniteriverlabs.com/en-us/technical-blog/usb-power-delivery-specification-3-1
- https://www.renesas.com/en/document/apn/usb-c-240w-power-delivery-31-extended-power-range-protocol
- https://www.intel.com/content/www/us/en/products/sku/225921/intel-jhl9580-thunderbolt-5-controller/ordering.html
- https://techpowerup.com/news-tags/JHL9580
- https://www.eetasia.com/?p=62625 (ASMedia ASM4242)
- https://lkml.iu.edu/hypermail/linux/kernel/1709.2/01066.html (Linux Thunderbolt networking)
- https://www.phoronix.com/news/Thunderbolt-XDomain-Bonding
- https://www.hardware-corner.net/mac-rdma-over-thunderbolt-llm/
- https://frame.work/desktop
