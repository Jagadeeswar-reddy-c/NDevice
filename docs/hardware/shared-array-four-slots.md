# Proposed shared 128 GB array across four DIMM sockets

Recorded 2026-10-15. **User-proposed packaging/architecture candidate; unbuilt,
unmeasured and not selected for fabrication.** The proposal is one custom
assembly containing a shared 128 GB-class device/array and connections to all
four motherboard DIMM sockets. The required product behavior remains
[complete ordinary main memory](ddr4-module-contract.md).

The user subsequently authorized developing this candidate. The
[controller design](shared-array-controller.md) now fixes a proposed byte-accurate
geometry and includes a formally checked address-wiring block. The
[service budget](shared-array-service.md) and unqualified physical frontend/array
remain separate gates; this is still not selected for fabrication.

The physical assembly is a research idea. The motherboard will not discover
an SSD's capacity and automatically divide it into RAM modules. That behavior
would have to be implemented by the custom hardware, with compatible cells.

## What the hardware must implement

| Responsibility | Required behavior |
|---|---|
| Four logical module identities | Supply truthful per-module SPD information and supported organizations, potentially 32 GB-class each; a DIMM identity is not the same thing as one rank |
| Two channel-facing DDR4 interfaces | The chosen board has A1/A2 on channel A and B1/B2 on channel B; shared-channel chip selection, termination and bus ownership must remain correct |
| Explicit backing-store mapping | Map each logical module's addresses to a different portion of real cells; aliasing the same cells four times does not create 128 GB usable capacity |
| Shared-array scheduling | Serve both channels' legal requests and overlapping work with guaranteed cold-read, write, ECC and maintenance bounds; a shared bottleneck does not gain four times the service rate from four connectors |
| Complete endpoint behavior | Handle initialization/training, strobes, bursts, masks, mode/power commands and fixed deadlines; capacity identification alone is insufficient |
| Physical implementation | Prove connector fit, loading/routing, references/termination, power/sequencing and startup readiness; no mechanical carrier or pinout is approved here |

A central controller could implement several responsibilities. Four connectors
do not inherently require four independent controllers, and the four sockets
are not four independent CPU memory channels. The precise logical ranks,
mapping and controller partitions remain to be designed.

Source: [ASUS PRIME B460M-A manual](https://dlcdnets.asus.com/pub/ASUS/mb/LGA1200/PRIME_B460M-A/E16754_PRIME_B460M-A_UM_v2_WEB.pdf),
E16754, revised v2 May 2020, System Memory: channel grouping and SPD-based
default memory parameters. These are standard-DRAM host features, not evidence
that the proposed assembly works.

## Capacity mapping does not resolve NAND timing

Even a correct logical split must return data at each advertised DDR4 deadline.
An ordinary SSD/NAND backend remains unqualified for this direct RAM path;
the cold page, write/erase and wear costs described in
[the DDR4 review](ddr4-transition.md) are not removed by the custom PCB.
A bounded SRAM cache cannot guarantee every requested address hits. The module
still cannot contain a DRAM cache or a hidden full volatile copy of its payload.

Before advancing this candidate, identify the actual backing device/array and
demonstrate a complete service budget with the memory-side endpoint. An SSD
capacity label, four SPD capacity declarations or a drawing of four plugs
does not establish functional RAM. No hardware, supplier contact, expenditure,
host software change or physical measurement occurred in this review.
