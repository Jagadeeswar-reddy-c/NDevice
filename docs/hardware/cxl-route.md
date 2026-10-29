# CXL route: useful research interface, unqualified full replacement

Date: 2026-10-15. **Primary-source hardware review; no P8S fabrication,
boot test or performance measurement.** This note does not change
[ADR 0005](../decisions/0005-hardware-only-product.md), select a replacement
host or authorize a purchase.

CXL Type-3 is a credible interface category for investigating an NVM memory
endpoint. The reviewed evidence does **not** establish that a stock Xeon or
EPYC computer can cold-boot and operate with all external DDR removed. A
demonstration that adds CXL capacity to a DDR-equipped server would be an
expansion experiment, not completion of the P8S RAM-replacement objective.

## What changes at the hardware interface

The [CXL 3.0 specification](https://computeexpresslink.org/wp-content/uploads/2024/02/CXL-3.0-Specification.pdf),
section 13 and Table 13-2, describes request/response latency targets and
explicitly accommodates longer latency for slower persistent media. Its
80 ns read and 40 ns write-response targets apply to the listed simple
DDR-backed Type-3 case, not every NVM device. They are device-interface
recommendations, not CPU load latency measurements or a P8S performance claim.

**Engineering inference:** a CXL endpoint avoids having to return every new
read at the selected DDR3 CAS deadline. It still needs bounded service,
credit/buffer provisioning, ordering, error handling and host timeout
compatibility. It cannot postpone accesses indefinitely or convert slow
cells into a fast array. CXL capability alone establishes neither nonvolatility
nor a DRAM-free implementation.

The first performance objective remains DDR3-class behavior; DDR5-class is
later. The existing 12.8 GB/s DDR3-1600 channel reference remains a theoretical
target. CXL link rate must not be reported as delivered NVM read/write bandwidth.
Any future CXL trial must compare cold CPU loads, writes and mixed traffic
against an actual DDR3 baseline and disclose link, queue and backend costs.

## Unchanged applications are only one acceptance condition

[Linux early-boot documentation](https://www.kernel.org/doc/html/latest/driver-api/cxl/linux/early-boot.html)
explains that EFI/BIOS memory attributes, kernel build choices and boot policy
determine whether CXL capacity becomes ordinary SystemRAM or is reserved for
driver management. Conventional memory can enter the normal page allocator;
specific-purpose memory may instead be deferred. Firmware CEDT/SRAT information
also determines the corresponding NUMA representation.

Consequently, an existing stock OS can potentially allocate CXL capacity to
ordinary applications without application changes. This is conditional on
that exact installed OS, its existing drivers/configuration and the platform's
existing firmware mappings. The word “CXL” is not evidence that those conditions
already hold. This review establishes no Windows configuration or universal
Linux distribution guarantee.

For this product, inventory what is already present. Automatic operation of
drivers already shipped in the unchanged OS is distinct from adding a driver,
rebuilding a kernel, changing boot parameters, running a special allocator, or
requiring a manual memory-online procedure. A route requiring those changes
does not yet satisfy the strict hardware-only contract. Exposing only a
device-specific mapping to an application would not provide ordinary main
memory allocation. Record required BIOS setup dependencies separately; do not
silently treat a BIOS update or special configuration as qualified stock use.

## Removing every DDR DIMM is still an open gate

The official [Supermicro SYS-122C-TN memory support table](https://www.supermicro.com/support/manuals/product/system/sys-122c-tn/Content/component-installation/memory-support-installation/memory-support-x14dbhm.htm)
lists CXL configurations for Xeon 6700 E-core and P-core processors. Those
entries all specify native DDR5 alongside CXL capacity. Their listed CXL media
are DDR-backed. The documented separate-tier, heterogeneous and hardware-managed
flat modes therefore do not establish a P8S DRAM-free system.

This is a concrete countercheck against assuming that any current CXL server
is a complete replacement host. It is **not** proof that every possible
Xeon/EPYC platform is incapable of CXL-only boot. No exact stock motherboard,
CPU, firmware release and endpoint combination reviewed here has documented
and demonstrated cold boot with zero external DDR. Boot-time enumeration or
an EFI RAM map also does not by itself prove that firmware can perform its
earlier initialization without DDR scratch memory.

## Endpoint/controller roles and implementation risk

The official [R-Tile FPGA PCIe user guide, document 683501](https://www.intel.com/programmable/technical-pdfs/683501.pdf),
section 2.1, separates PCIe, PIPE bypass and CXL modes. It refers the CXL
implementation and example guides to RDC assets 763328 and 763513. A generic
PCIe endpoint or DMA engine is not thereby a CXL.mem memory endpoint. PIPE
bypass exports a lower interface and leaves a custom protocol implementation;
it is not a completed memory controller.

Agilex R-Tile is therefore an endpoint research lead, not a selected P8S
controller. Its exact accessible IP revision, backend interface, buffers,
license/access terms, FPGA resources and board design remain unqualified.
Any evaluation kit containing external DDR or HBM must disclose those cells;
using them for payload/cache would violate the module requirement. Internal
controller memories must be identified rather than assumed to be SRAM.

An [Altera employee support reply](https://community.altera.com/discussions/ip-and-transceiver/pcie-enumeration-failure-for-cxl-ip/349586/replies/351159)
reports that a particular R-Tile CXL solution/AMD BIOS combination needs a BIOS
modification because link training and enumeration advertise different CXL
levels. This is a scoped interoperability warning, not a claim about every
current EPYC or IP release. It makes exact revision matching a purchase gate;
this review has not verified a later resolution.

## Evidence required to promote this route

| Gate | Eligible evidence | Present disposition |
|---|---|---|
| Complete external-RAM replacement | Exact stock host explicitly supports zero-DDR cold/warm boot; physically reproduce it without hidden DDR elsewhere | Unestablished; no host selected |
| Ordinary unchanged software use | Existing firmware and stock OS automatically expose all required NVM as ordinary allocator RAM, including kernel/DMA needs | Conditional mechanism exists; no exact configuration verified |
| Correct endpoint role | CXL.mem Type-3 implementation with documented NVM backend, legal responses, RAS and revision interoperability | Research lead only |
| DRAM-free module | Full schematic/BOM plus controller and cell-buffer technology disclosure; no DDR/HBM payload or cache dependency | Unverified |
| Performance and durability | Guaranteed array/service budget, then physical read/write latency and bandwidth, endurance, energy, retention and power-loss tests | No P8S measurements |
| Cost and capacity | Usable-cell/ECC/spare budget, complete controller/board/IP/power cost, density and thermal feasibility | Unqualified |

Do not acquire a CXL server or development board as a supposedly solved RAM
replacement. Continue the existing DDR3 endpoint/array investigation. Retain
CXL as a documented alternative only if its full-replacement and unchanged-host
gates can be met; otherwise its justified role is a separately labeled future
expansion experiment requiring an explicit product-scope decision.
