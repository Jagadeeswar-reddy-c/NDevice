# P8S DDR4 product contract: complete ordinary main memory

Status: **user-confirmed functional target**, 2026-10-15. Unbuilt and unmeasured.
The user clarified that the 128 GB product is completely RAM. This contract
supersedes the historical DDR3 organization in [the old contract](module-contract.md).
It does not select a cell, endpoint IP or manufacturable module.

## Required product behavior

- Provide **128 GB-class total ordinary system RAM**, backed by nonvolatile
  cells, replacing all external DDR DRAM in the acceptance configuration.
- Existing CPU loads/stores, program code, stack, heap and ordinary memory
  allocation must use P8S. Normal CPU SRAM caches remain available.
- Existing host firmware, OS/kernel, drivers and application binaries remain
  unchanged. No special allocation, storage/block interface, swap layer or
  mandatory persistence API provides the claimed main-memory capacity.
- The P8S module contains no DRAM chips or DRAM cache. Any bounded SRAM
  transactions, tags or row buffers must be disclosed and cannot hold a hidden
  full volatile copy of the working set.
- Nonvolatile payload and controller state must have a documented power-loss
  boundary. Retained bytes alone do not restore application execution after
  the normal OS boot process.

The functional clarification resolves the earlier SSD interpretation. No SSD
model or NAND donor identification is needed to define this product. The
cell technology remains an engineering selection and must meet the RAM
interface and reliability requirements.

## DDR4 investigation and capacity

[The DDR4 fixture review](ddr4-transition.md) provisionally selects the original
ASUS PRIME B460M-A and non-F Core i3-10100, investigating DDR4-2133. Its four
slots and listed 128 GB total limit are standard-DRAM vendor evidence, not
P8S compatibility. A possible target population is four 32 GB-class P8S modules;
neither that organization nor a single-module capacity is physically qualified.

The user also proposed one shared 128 GB device/array on a custom assembly
connected to all four sockets. [The shared-array candidate](shared-array-four-slots.md)
records that idea and the required explicit module identities, mapping and
two-channel endpoint behavior. The motherboard does not perform that conversion
automatically. This candidate does not select SSD/NAND as a qualified backend.

Record exact usable bytes before final address/SPD design; GB and GiB must not
be interchanged silently. Internal ECC, spares and metadata need additional raw
capacity. Normal host-reserved memory must be distinguished from module payload
capacity when reporting installed versus application-available memory.

[ADR 0009](../decisions/0009-shared-array-controller.md) now chooses **128 GiB
usable payload** for working engineering accounting: four 32 GiB logical modules,
137,438,953,472 bytes total, with ECC/spares/metadata additional. The
[controller design](shared-array-controller.md) states the internal mapping;
its formal logic checks do not establish actual cells or host compatibility.

## Product acceptance

| Gate | Required evidence |
|---|---|
| Full replacement | Stock cold/warm boot and training with only P8S providing external main memory; remove all reference DDR DRAM DIMMs |
| Ordinary RAM use | Stock firmware/OS enumerate real installed RAM and existing applications allocate/read/write it through the normal allocator |
| Capacity and correctness | Real independently backed addresses, correct byte masks, ordering, read-after-write, multi-core/atomic and DMA behavior across the claimed capacity |
| Timing and service | Guaranteed cold reads, complete bursts and sustainable writes for supported legal DDR4 traffic, including ECC/remap/maintenance; no invented wait handshake |
| Physical value | Measure read/write latency, delivered bandwidth, energy/thermal behavior and power-cut recovery; qualify endurance, retention, density and full cost separately |
| Evidence integrity | Keep targets, vendor specifications, calculations/simulation and measured results distinct; no physical result exists yet |

A smaller prototype can investigate cells or the endpoint; it does not satisfy
the 128 GB product target. The existing C/D/H staged test structure remains
useful, but [the prior test plan](physical-acceptance.md) needs DDR4-specific
limits and host cases before execution. The immediate gate is still a specific
qualified NVM array plus a DDR4 memory-side endpoint, followed by circuitry,
power, layout, complete costs and physical validation. No software, hardware
purchase or supplier communication is authorized by this clarification.
