# DDR4 starting point: 128 GB of ordinary main memory

Reviewed 2026-10-15. **User target, vendor specifications and calculations;
no P8S physical measurements.** [ADR 0008](../decisions/0008-ddr4-first-host.md)
makes DDR4 the active host investigation. The DDR3 design notes are historical;
they are not a DDR4 pinout or a qualified replacement module.

The user has clarified that the product is **completely RAM**: 128 GB-class
ordinary main memory, replacing external DDR while existing software remains
unchanged. [The active DDR4 product contract](ddr4-module-contract.md) records
that requirement. SSD reuse is no longer an unresolved interpretation.

## Provisional motherboard and CPU

| Item | Selection / manufacturer evidence | Qualification still needed |
|---|---|---|
| Motherboard | Original **ASUS PRIME B460M-A**, four DDR4 UDIMM slots, non-ECC unbuffered, dual channel, maximum 128 GB total; DDR4-2133 is the lowest advertised rate | Exact delivered model/revision, condition, stock, quote and actual operation; do not silently substitute R2.0 |
| CPU | **Intel Core i3-10100, non-F**, LGA1200, integrated UHD 630; Intel lists maximum 128 GB and DDR4-2666 | Actual unit and working stock firmware/image; a listed CPU maximum is not NVM compatibility |
| Firmware | ASUS CPU list validates this CPU on all PCB revisions from **0401** | Require compatible stock BIOS already installed; no BIOS patch/flash is part of acceptance |
| Slow-mode investigation | Start qualification at **2133 MT/s** using a truthful supported SPD profile | The board lists this rate; exact CPU/BIOS/SPD training and legal timing still require physical proof |
| Capacity organization | Board manual lists 2/4/8/16/32 GB non-ECC unbuffered DIMMs; 128 GB total corresponds to **4 × 32 GB** | No single 128 GB UDIMM or custom NVM organization is qualified |
| Initial reference | One 4 or 8 GB standard reference DRAM module in A2; exact qualified part not selected | Baseline only; all reference DDR must be removed for full P8S replacement acceptance |

Primary sources: [ASUS specifications](https://www.asus.com/motherboards-components/motherboards/prime/prime-b460m-a/techspec/),
[ASUS E16754 English manual](https://dlcdnets.asus.com/pub/ASUS/mb/LGA1200/PRIME_B460M-A/E16754_PRIME_B460M-A_UM_v2_WEB.pdf),
specification summary and p1-9; [ASUS T16754 manual](https://dlcdnets.asus.com/pub/ASUS/mb/LGA1200/PRIME_B460M-A/T16754_PRIME_B460M-A_UM_v2_12P_WEB.pdf),
second edition May 2020, printed p2 for module capacities;
[ASUS CPU support](https://www.asus.com/us/supportonly/prime%20b460m-a/helpdesk_cpu/);
[Intel CPU specifications](https://www.intel.com/content/www/us/en/products/sku/199283/intel-core-i310100-processor-6m-cache-up-to-4-30-ghz/specifications.html).
These sources establish standard DRAM fixture features, not a working NVM module.
No live availability, delivered price or exact 4 × 32 GB QVL kit is established.

## What slower DDR4 does and does not change

A DDR4 module still receives commands and must return data at the programmed
deadline. It cannot request arbitrary SSD-style delays on a cold read.
A lower supported clock can ease part of an electrical timing budget; it does
not convert a request/response storage controller into a DDR memory endpoint.

For a concrete **reference specification**, Kingston's
[KVR21N15S8/8 datasheet](https://www.kingston.com/dataSheets/KVR21N15S8_8.pdf),
VALUERAM1499-001.A00, 2016-03-03, gives DDR4-2133 CL15, 15-15-15 timing at
1.2 V and a 288-pin module. Its
[manufacturer status page](https://www.kingston.com/unitedkingdom/en/memory/search/discontinuedmodels?partid=KVR21N15S8%2F8)
lists it discontinued; it is a timing reference, not an order-ready baseline.

```text
Nominal clock period at 2133 MT/s ≈ 2000 / 2133 = 0.938 ns
CL15 READ-to-first-data (AL=0)   ≈ 15 × 0.938 = 14.1 ns
Theoretical x64 payload ceiling  = 2133 million × 8 B = 17.064 GB/s
```

This is representative reference timing with additive latency disabled,
not an observed trained mode. These calculations exclude detailed strobe tolerances and controller/board
effects and are not CPU load latency or sustained bandwidth. A new row also
requires activation/precharge as applicable. This 2133 reference does not
provide microseconds for an uncached storage read. Stock firmware selecting a
different timing must be budgeted separately; do not invent an SPD latency or
an unsupported very low clock to accommodate NAND.

DDR4 needs its own electrical, command/bank-group, training, mode and power
qualification. The existing DDR3 114-conductor example, eight-bank mapping and
1.5 V assumptions must not be copied. [The endpoint role review](endpoint-ip-review.md)
still applies conceptually, but neither LPDDR IP nor a DDR3 protocol model
establishes a DDR4 memory-side implementation.

## Background: why the SSD shortcut was not selected

The confirmed target is ordinary NVM main memory. No SSD/controller/NAND donor
identification is required. The following analysis is retained as background
for the earlier storage interpretation; it does not define the product or
select NAND cells. A drive's capacity and absence of DRAM alone do not establish
ordinary memory-interface behavior.

NAND page reads/programming, block erases, ECC, bad-block management, mapping
and wear handling must fit the real memory service requirements. An adapter
cannot remove the time spent fetching an arbitrary uncached page. A bounded
SRAM cache may help hits but cannot guarantee that every ordinary RAM access
hits it. A full DRAM cache would violate the module constraint. Extra NAND
channels can improve aggregate throughput without fixing one cold page miss.

One **illustrative NAND specification**, not a selected P8S component, is
Winbond [W25N01GV Rev R, 2023-07-03](https://www.winbond.com/resource-files/W25N01GV%20Rev%20R%20070323.pdf).
Its printed pp6,39-40,61 distinguish array access from its serial page buffer:

| Vendor specification for this example | Value |
|---|---:|
| Page read, ECC disabled / enabled, maximum | 25 / 60 microseconds |
| Page program, typical / maximum | 250 / 700 microseconds |
| Block erase, typical / maximum | 2 / 10 milliseconds |
| Capacity / page / erase block | 128 MiB / 2 KiB / 128 KiB |
| Endurance | 100,000 program/erase cycles under specified ECC conditions |
| Retention | 10 years under the datasheet conditions |

The 60 us ECC-enabled array-read bound is about 4,300 times the nominal
14.1 ns READ window above, **before** serial output, adapter or host overhead.
This compares specification budgets, not measured CPU latency or a physical
minimum for every NAND read. It does not establish any timing or endurance
for an unspecified 128 GB SSD. Page programming, erase/garbage collection and
wear/ECC work also need service bounds; hiding them in a finite SRAM queue
does not make the worst-case DDR4 path feasible.

JEDEC's [2015 announcement, hosted by SNIA](https://www.snia.org/news_events/newsroom/jedec-announces-support-nvdimm-hybrid-memory-modules)
distinguishes NVDIMM-N's DRAM with NAND backup from NVDIMM-F's block storage.
Neither historical category supplies the requested DRAM-free ordinary-RAM
replacement merely because it uses a DDR4 socket. This is historical taxonomy,
not a current product availability or universal OS-support claim.

The requested units also need care: 128 decimal GB is about 119.21 GiB.
A four-module 128 GiB-class RAM configuration is a different byte count.
ECC, spares and controller metadata consume additional raw capacity. No exact
usable-byte target or fabrication-ready organization is claimed yet.

## Active next gate

Proceed with DDR4 fixture qualification, but keep the cell technology open.
Require an actual DDR4 memory-side endpoint and NVM array with guaranteed
cold reads, sustainable masked/random writes, endurance, density/capacity,
cost, energy, retention and power-loss recovery. The reviewed ST-DDR4 MRAM's
modified timing and persistence rules remain gaps in
[its exact-part review](../devices/candidates.md); its name does not establish
compatibility with this board.

Start with one real supported module capacity after the bank/endpoint is
credible, then scale toward 128 GB-class total capacity. Do not purchase or
fabricate a four-module system around unresolved media timing. Existing
software remains frozen; ordinary storage is not counted as RAM, and no
swap/driver solution is substituted for the hardware objective.

Source retrieval: the Winbond public PDF was successfully read without an
account or contact; browser extraction failed and a later fetch returned
transient 403. Successful full-PDF SHA-256 was
`d627d80b04cbd9bb6a9b307c8fa5ab079ff8e699af59a0986e0d2654b53f50ee`.
This review does not add it to the local archived PDF set. All linked source
claims above were reviewed on 2026-10-15; no stock, quote or P8S measurement
is inferred from source availability.
