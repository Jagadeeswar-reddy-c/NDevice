# ADR 0013: NCARD Link, a dedicated PCIe peer connector

Status: **proposed**, 2026-10-29 (revised the same day). The user asked to
"try it in our way" and then confirmed that the peer link need not be USB-C:
"we can add extra slot that make transfer faster". **Connector decided by the
user: cards are stacked together and joined by a rigid bridge.** Nothing is
designed in detail, built or measured. All performance figures are targets or
estimates.

## Context

[ADR 0012](0012-usb-c-port-architecture.md) fixes the daisy chain (laptop →
card 1 → … → card N) and keeps **USB-C for the laptop port**. For the peer
link, reported Linux USB4 results (Soft-RoCE over `thunderbolt-net`) are
66.5 µs. Apple's RDMA over Thunderbolt is reported at roughly 5–50 µs. Both
ends of a peer link are NCARDs, so the link can be native PCIe on a dedicated
connector.

## Facts this depends on (sourced)

- **PCIe non-transparent bridging (NTB)** lets two hosts write into each
  other's memory:
  - Dolphin PXH830 (Broadcom Gen3): application-to-application latency as low
    as 0.54 µs.
  - Dolphin MXH918 (Microchip Switchtec Gen4): under 500 ns cut-through
    latency [Dolphin].
  - Linux supports NTB and Switchtec, and `ntb_perf` includes latency tests
    [kernel docs, LKML].
- **Connectors:**
  - **OCuLink** (SFF-8611/8612) carries PCIe 4.0 x4, about 64 Gbps. It is
    widely used for external GPUs, with typical cables of 25–80 cm (2P).
  - **CopprLink External** (PCI-SIG, May 2024) uses the SFF-TA-1032
    connector, is rated for PCIe 5.0/6.0 (32/64 GT/s) and reaches up to 2 m.
    Supported lane widths were not confirmed [PCI-SIG via press].
  - **Rigid bridges** join neighboring cards directly, for example
    Tenstorrent's Warp 100 bridge (100 Gb Ethernet) and NVIDIA NVLink bridges
    in fixed 2-, 3- and 4-slot spacings [Tenstorrent docs, NVIDIA].
- **SoC lanes:** the AMD-class candidate offers PCIe 4.0 x16 usable (2P,
  [chip survey](../ncard/chip-survey.md)). Two peer ports can therefore get
  at most **x8 each at Gen4**. Gen5 needs a different SoC (for example Jetson
  Thor: Gen5 x8).

## Why a wider link matters: prefill

While generating text, cards exchange one small activation vector per
all-reduce, so **latency** decides speed. When a prompt is read (prefill),
every all-reduce carries the activations of **all prompt tokens**, so
**bandwidth** decides the wait before the first token. `simulator.ncard` now
estimates prefill (`--prompt-tokens`).

Estimates: four AMD-class cards (273 GB/s, 163 GB usable, 50 TFLOPS peak at
50% assumed) in a chain, tensor parallel. Context and prompt are 8,192 tokens.
PCIe links assume 1 µs one-way latency (target). Bandwidth is computed as
lanes × GT/s × 128/130 ÷ 8.

| Peer link | GB/s/dir | 120B tok/s | 120B prefill | 1T tok/s | 1T prefill |
|---|---:|---:|---:|---:|---:|
| USB4 Soft-RoCE (66.5 µs, reported) | 0.53 | 26.2 | 39.3 s | 10.6 | 167.5 s |
| USB-C Alternate Mode, PCIe 4.0 x2 | 3.94 | 170.2 | 6.0 s | 34.4 | 27.1 s |
| OCuLink, PCIe 4.0 x4 | 7.88 | 179.8 | 3.4 s | 36.1 | 16.2 s |
| **PCIe 4.0 x8 (AMD-class maximum)** | **15.75** | **185.1** | **2.1 s** | **36.9** | **10.7 s** |
| PCIe 5.0 x8 (needs a Gen5 SoC) | 31.5 | 187.8 | 1.5 s | 37.4 | 8.0 s |
| Ref.: pipeline over USB4 Soft-RoCE | 0.53 | 50.8 | 3.6 s | 9.7 | 21.6 s |
| Ref.: one card, 120B | — | 51.9 | 3.3 s | — | — |

Readings:

- Going from x2 to x8 adds only about 9% decode speed, but cuts prefill
  about 3×.
- Below about x4, tensor-parallel prefill is slower than pipeline or a single
  card, so a narrow link wastes the cards on long prompts.

## Proposal

1. **Ports per card:**
   - one USB-C for power;
   - one USB-C for the laptop or PC (USB device mode, ADR 0012);
   - **two dedicated NCARD Link ports**, upstream and downstream, carrying
     **PCIe 4.0 x8** each.

   In the chain, card 1's NCARD Link upstream port is unused, because the
   laptop attaches through USB-C. This supersedes the two-USB-C data-port plan
   for peer traffic.
2. **Connector: rigid bridge (user decision, 2026-10-29).** Cards are
   stacked at a fixed spacing, and each neighboring pair is joined by a short
   rigid bridge PCB carrying PCIe 4.0 x8. Like an NVLink bridge, this gives the
   shortest path and best signal integrity, with no loose cables. Still to be
   designed:
   - card spacing and the mechanical/thermal stack (airflow between cards);
   - the board-edge connector part;
   - whether one bridge type serves every position in the chain.

   CopprLink External cables remain the alternative if cards must ever sit
   apart. OCuLink x4 may still be used for the first bench prototype only.
3. **Per card:** a PCIe switch with NTB (Switchtec class) links the SoC's x16
   root port to both peer ports. Card 1 then reaches card 3 through card 2's
   switch by address-window routing, without card 2's CPU. This is possible in
   principle and must be verified on a specific part.
4. **Software:** tensor-parallel all-reduce writes straight into the
   neighbor's memory window over Linux NTB plus a small NCARD transport layer.
   It falls back to pipeline when the link is degraded.
5. **Fallback:** if the dedicated link fails, peer traffic can still run as
   USB4 host-to-host (ADR 0012) over a USB-C port.

## Costs and risks

- **Extra parts per card:** a PCIe switch, two high-speed connectors, and
  probably redrivers or retimers. These add board area, cost and power.
  Nothing is priced yet.
- **PCIe hot-plug:** unplugging a live cable must not crash either card. NTB
  isolates the two hosts better than transparent PCIe, but recovery must be
  designed.
- **Proprietary link:** NCARD Link works only between NCARDs. That is
  intended.
- **Wide traffic hits the SoC's lanes:** the SoC's x16 uplink is shared by
  both directions of traffic that ends at this card. Traffic only passing
  through stays inside the switch.
- **Model assumptions:** the prefill model assumes 50 TFLOPS at 50% and no
  overlap of compute with communication. Real results need measurement.

## Validation plan (nothing ordered; spending needs user approval)

1. **Software only:** add PCIe-switch hop latency and compute/communication
   overlap to the estimator.
2. **Bench:** two Linux machines joined by an off-the-shelf PCIe NTB link,
   measuring latency and bandwidth with `ntb_perf` and a prototype
   all-reduce.
3. **Bridge:** a signal-integrity test of a prototype bridge at PCIe 4.0 x8,
   plus the thermal behavior of stacked cards.
4. **Only then:** a custom NCARD PCB.

## Sources

- https://www.ecrin.com/datasheets/DOLPHIN/PXH830.pdf
- https://www.dolphinics.com/download/MX/OPEN_DOC/MXH918ProductBrief.pdf
- https://docs.kernel.org/6.6/driver-api/switchtec.html
- https://lkml.iu.edu/2204.2/00581.html (`ntb_perf` latency tests)
- https://evezone.evetech.co.za/deep-dives/the-right-oculink-cable-and-adapter-for-your-egpu-sff-8612-explained (OCuLink)
- https://www.businesswire.com/news/home/20240501529875/en/ (PCI-SIG CopprLink announcement)
- https://www.tomshardware.com/desktops/servers/pci-sig-unveils-copprlink-cables-for-pcie-5-and-6-connections-pcie-70-versions-are-under-development
- https://docs.tenstorrent.com/aibs/warp100.html
- https://www.nvidia.com/en-in/design-visualization/nvlink-bridges/
- https://ti.com/lit/pdf/slly021 (USB-C Alternate Mode, the previous option)
