# Basic DDR3 compatibility-test host

**Historical fixture selection:** superseded by the user's DDR4 request in
[ADR 0008](../decisions/0008-ddr4-first-host.md). See the active
[DDR4 fixture review](ddr4-transition.md); no hardware was purchased.

Status: **selected laboratory fixture plan, unbuilt and unmeasured**,
2026-10-14. Use **ASUS H81M-K + Intel Core i3-4130** as the first reference
PC for a future hardware-only P8S memory replacement. No order, spending,
firmware change or software installation has been performed. Establish an
implementable NVM host interface before acquiring this fixture.

## Selected hardware and source evidence

| Item | Selection | Evidence and remaining gate |
|---|---|---|
| Motherboard | ASUS H81M-K, exact model | [ASUS CPU support](https://www.asus.com/supportonly/h81m-k/helpdesk_cpu/) lists i3-4130 for all PCB revisions from BIOS **0304**. Inspect actual revision/socket and require a stock compatible BIOS already installed. |
| Processor | Intel Core i3-4130 | [Intel specifications](https://www.intel.com/content/www/us/en/products/sku/77480/intel-core-i34130-processor-3m-cache-3-40-ghz/specifications.html): FCLGA1150, 2 cores/4 threads, 3.40 GHz, 54 W TDP, DDR3-1333/1600 and HD Graphics 4400. Intel lists it discontinued. |
| Reference DRAM | **One Kingston KVR16N11S8/4** | [Kingston's H81M-K compatibility list](https://www.kingston.com/unitedkingdom/en/memory/search/model/88842/asus-h81m-k-motherboard) includes this exact part. [Its datasheet](https://www.kingston.com/dataSheets/KVR16N11S8_4.pdf), VALUERAM1234-001.D00, p1: 4 GiB, 1Rx8, non-ECC unbuffered, 240-pin DDR3-1600 CL11, JEDEC 11-11-11 at 1.5 V. Listed discontinued; verify actual module/revision and bring-up. |
| CPU cooler | ARCTIC Alpine 12, **ACALP00027A**, provisional example | [Manufacturer sheet](https://www.arctic.de/media/dd/66/b2/1611651730/spec_sheet_Alpine_12_210104_r4_EN.pdf), 210104_r4_EN, p2: Intel 115X/1200, recommended up to 95 W, PWM fan, 66 mm installation height; [official part identification](https://support.arctic.de/products/alpine12/CE/Alpine%2012%20-%20COO%20-%202018-11-08.pdf). [ARCTIC lists it end-of-life](https://www.arctic.de/en/products/end-of-life/); inspect condition, mounts and case clearance, or select a currently obtainable equivalent with verified LGA1150 support. No cooling measurement claimed. |
| Power supply | ATX PSU category; exact model/quote pending | [ASUS manual](https://dlcdnets.asus.com/pub/ASUS/mb/LGA1150/H81M-K/E8601_H81M-K.pdf), E8601 first edition August 2013, p1-17: ATX12V 2.0-compliant, at least 300 W, native 24-pin motherboard and 4-pin CPU power connections. Future NVM rail/current budget remains separate. |
| Boot storage | 2.5-inch SATA SSD; **Kingston A400 SA400S37/240G** is a sourced example | The [Kingston host compatibility page](https://www.kingston.com/unitedkingdom/en/memory/search/model/88842/asus-h81m-k-motherboard) lists this 240 GB SATA model. Capacity, actual stock, condition and quote require confirmation. Use for ordinary boot/software/data storage, not as the replacement memory. |
| Other fixture items | Micro-ATX case or insulated bench fixture, airflow, SATA data/power cables, matching display/cable, keyboard/mouse | Exact models, availability and all prices unknown. Use the board's DVI-D/VGA outputs with the processor graphics; a discrete graphics card is not planned. |

The [ASUS board specifications](https://www.asus.com/au/motherboards-components/motherboards/business/h81mk/techspec/)
and manual ppvi-vii, 1-7 describe two 64-bit DDR3 DIMM slots, maximum
**16 GB**, non-ECC unbuffered DDR3-1600/1333/1066, and two SATA 6 Gb/s plus
two SATA 3 Gb/s ports. These platform limits govern the fixture even though
the CPU specification lists a larger memory maximum and ECC capability.
Manufacturer sources were reviewed on 2026-10-14; the regional specs URL was
intermittently inaccessible, with the ASUS manual providing corroboration.

## Baseline and replacement boundary

One reference DIMM provides a simple single-channel DDR3 baseline. Record
actual trained speed/timings, recognized capacity, CPU/board revisions and
firmware/settings alongside measurements. DDR3-1600 arithmetic is
1,600 million transfers/s times 8 bytes = **12.8 GB/s per channel**; it is
not a measured sustained rate. A later two-DIMM dual-channel result must be
labeled separately rather than compared silently with that one-channel target.

The reference DDR3 module is a comparator outside the P8S module design.
For the full replacement acceptance test, **remove all reference DDR DRAM
DIMMs**: ordinary program/data/stack/heap memory must be provided by the
DRAM-free NVM replacement. Retaining a DRAM module supports only a clearly
labeled partial or baseline experiment. The SATA boot disk supplies software
and files; its capacity, paging or transfer performance cannot count as NVM
main-memory capacity or bandwidth.

Freeze the stock host firmware image/settings, OS, drivers and application
binaries for baseline versus replacement. No custom memory driver, kernel
patch, firmware patch, application rewrite or special persistence API may be
required. Normal CPU caching remains available. The initial software image
must first be shown to work on this legacy fixture; this selection does not
establish compatibility with every existing OS/application.

## What this selection does not validate

CPU/motherboard support is **not NVM-module compatibility**. MR5A16ACYS35
and the Cmod FPGA experiment have a custom asynchronous interface and are
not directly pluggable DDR3 DIMMs. ASUS documents 1/2/4/8 GB DIMM
configurations (manual p1-7); the current 4 MiB component experiment does not
establish sufficient stock-host capacity, training or boot behavior. Host
signaling, commands/timing, SPD, voltage, recovery and usable capacity need a
separate reviewed hardware architecture and physical validation.

This is a legacy laboratory fixture. Used-part authenticity/condition, actual
BIOS version, stock, cooling, power, software compatibility and all delivered
prices remain unverified. No host subtotal or complete budget is claimed;
do not reuse the separate FPGA/chip partial BOM as a PC price. Acquisition
must await the interface/capacity design gate and a concrete supplier/condition
and cost review. No supplier contact, cart action or purchase was made.
