# Selected PC host: NVM interface feasibility gates

**Historical DDR3 fixture:** [ADR 0008](../decisions/0008-ddr4-first-host.md)
changes the active investigation to [DDR4](ddr4-transition.md). The H81 timing
and capacity limits below are preserved as reference, not current DDR4 limits.

Status: **hardware requirements and source-based calculations; no compatible
P8S module, routed schematic or physical measurements**, 2026-10-14.

The [basic host](basic-host.md) is ASUS H81M-K with Intel Core i3-4130. Its
selection is for a DDR3 compatibility investigation. Under
[ADR 0005](../decisions/0005-hardware-only-product.md), applications, OS, drivers
and host firmware must use the replacement hardware unchanged.

## Host requirements and current gap

Primary interface source: Intel desktop 4th-generation processor datasheet,
[328897-010, March 2015](https://cdrdv2-public.intel.com/328897/4th-gen-core-family-desktop-vol-1-datasheet.pdf),
printed pp18-20, section 2.1 and Tables 3, 4, 6. This is the family interface
document; the exact CPU and motherboard limits are checked in the host plan.

| Boundary | Published host interface | P8S hardware status |
|---|---|---|
| Signaling/protocol | Desktop DDR3/DDR3L at 1.5 V, 64-bit channel, burst length 8 | MR5 is a 3.0-3.6 V x16 asynchronous device; direct connection or a passive pin adapter is insufficient |
| Module organization | Supported non-ECC UDIMM configurations begin at 1 GB, with x8 device geometries | The 4 MiB MR5 bench is outside those listed configurations; stock-firmware acceptance is unproved |
| Read/write timing | 1333 or 1600 MT/s; Table 6 lists supported read, activate/precharge and write timing combinations | No NVM path/controller has established compliance |
| Discovery/boot | Standard DIMM discovery and memory initialization must succeed on the actual board | SPD contents, electrical training, reset behavior and boot remain unimplemented/unverified |
| Ordinary memory use | Existing CPU memory interface remains the host boundary | Caches, DMA, ordering, atomics and sustained read/write behavior need physical validation |

At 1600 MT/s, the memory clock period is 2 / (1.6 transfers/ns) = 1.25 ns.
Table 6's CL10/11 therefore gives 12.5/13.75 ns from a READ command to first
data. These are interface-timing
calculations, not CPU load latency. The
[MR5 source](../sources/mr5a16a-v1.1.pdf) specifies 35 ns maximum address access;
its single x16 path needs 32 word cycles to move 64 B. **Inference:** a direct
MR5 hookup or a controller that simply forwards an arbitrary cold READ after
receiving its address does not establish this host's timing. A different
qualified data path is needed; declaring timings in SPD cannot make cells
respond faster.

The 1 GB lowest listed UDIMM organization is a host investigation boundary,
not proof that a 1 GB NVM module will work. The 4-32 MB research milestone remains
valid for component tests but cannot be presented as stock-PC acceptance.

## Hardware work before acquisition

1. Establish a realizable nonvolatile cell/bank organization with enough usable
   capacity and separate cold-read, write and burst timing budgets. Disclose
   every internal buffer and verify the prohibition on DRAM.
2. Define a DDR3-facing hardware controller/PHY or other demonstrated stock-host
   interface. Check command/address mapping, row/bank behavior, data/strobes,
   termination, supported timing bins and reset/initialization. This document
   is not a full JEDEC electrical/protocol compliance study.
3. Review SPD organization and actual stock-firmware discovery/training without
   a patched BIOS, driver or application. A working boot with ordinary reference
   DRAM does not establish NVM boot.
4. Complete connector/power, supervision, power-off isolation, thermal and
   layout budgets. Confirm component/source availability and full costs only
   after the interface architecture is credible.
5. Build and measure the hardware, then demonstrate the selected stock host
   booting and using P8S as main memory. Reference DRAM must not silently hold
   the working set or cache NVM traffic in the replacement acceptance test.

The Cmod/MR5 fixture can investigate component transactions and supply behavior
separately. It is not the DDR3-facing controller in this design. No hardware
order, module fabrication, modified host software or compatibility result is
recorded here.

The subsequent [hardware decision](feasibility-decision.md) rejects the
unqualified direct/glue-only MR5 route and records the1 GiB target contract,
additional ST-DDR3 candidate evidence and memory-endpoint controller gap.
