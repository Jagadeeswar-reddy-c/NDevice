# Memory-side endpoint IP review

Observed: **2026-10-15**. **Public manufacturer evidence review, not P8S
measurements.** No endpoint IP has been selected, evaluated under license,
implemented, purchased or physically qualified. No supplier contact occurred.

The [module contract](module-contract.md) requires a DDR3 **memory-device
endpoint**: the stock CPU supplies clocks, commands and addresses; the module
captures writes and returns read data/strobes at the programmed deadline.
An application-side AXI slave, conventional DDR memory controller, protocol
model or nominal PHY data rate does not establish this role and its electrical
implementation. This review did not identify a publicly documented DDR3
endpoint ready to qualify for the selected H81 host.

## Green Mountain Semiconductor: concrete custom-development lead

The manufacturer's [Interface Solutions page](https://www.greenmountainsemi.com/interface-solutions),
read on the observation date, explicitly advertises **secondary/slave,
memory-side LPDDR4X/5/5X PHYs**. It describes emerging NVM applications with
appropriate modifications, TSMC 7 nm implementation and porting to other logic
processes. The entries are dated 2024-05-01; that is the page's publication
date, not a P8S evaluation date.

This is evidence of the correct interface **role** and a specific potential
custom-design supplier. The advertised protocols are LPDDR, while P8S's
selected fixture requires DDR3. A process port does not by itself change
protocol, signaling, initialization or training behavior. No published offering
on that page establishes a DDR3 1.5 V SSTL endpoint, x64 implementation, package,
pin timing over PVT, stock-host boot or a price/license available to this project.
Its [Our IP page](https://www.greenmountainsemi.com/our-ip) offers IP-development
services and access by contact; no request was submitted.

Treat GMS as an **unqualified custom DDR3 endpoint development candidate**.
Require a written statement of the memory-device role, DDR3 feature coverage,
compatible I/O/process and pin timing, initialization readiness, complete
read/write backend timing, physical verification evidence and production
license/deliverables. Do not select a board or substitute its LPDDR PHY into
the H81 DDR3 interface on the strength of this listing.

## SmartDV: synthesizable verification transactor

The [DDR3 Synthesizable Transactor product page](https://www.smart-dv.com/simxl/ddr3.html),
read on 2026-10-15, describes memory-component verification on emulators and
custom FPGA platforms. Advertised model functions include DDR3 commands,
eight banks, mode registers, data masks, configurable latency, and training/
termination behavior. Its deliverables include verification examples and tests.

The manufacturer's [SimXL explanation](https://www.smart-dv.com/newsletters/2021-q2.html),
dated Q2 2021 and read on the observation date, describes synthesizable RTL
linked to the emulated DUT and controlled by a verification testbench.

This is a concrete **verification/model inquiry lead**. Neither synthesis nor
the model's advertised speed-grade coverage proves at-speed operation at
physical DIMM pins. The reviewed pages establish no DDR3-1333/1600 electrical
PHY, selected FPGA/package, timing closure, unchanged-motherboard boot or
production deployment rights. An evaluation request is offered; none was made.
If considered later, distinguish protocol-model licensing from permission and
deliverables for a shipping physical memory endpoint.

## Samsung AxDIMM: excluded research reference

Samsung's [2021-08-24 announcement](https://news.samsung.com/global/samsung-brings-in-memory-processing-power-to-wider-range-of-applications),
read on 2026-10-15, describes processing in a module containing DRAM and testing
on customer servers. It supplies no standalone DDR3 endpoint IP offer, license
or implementation package for P8S. It is a research reference, not a DRAM-free
replacement candidate or evidence of compatibility with this host. Detailed
PHY claims from a follow-on PDF that could not be retrieved are excluded.

## Qualification disposition

Keep the physical endpoint gate open. GMS supplies a specific custom-development
lead; SmartDV supplies a specific verification lead. Neither closes the NVM
array timing, endurance, power or capacity gates, and neither establishes a
fabrication-ready module. Pair any future endpoint proposal with a specific
NVM array and verify the complete [hardware route requirements](route-selection.md)
before schematic or fabrication commitment.

[The source ledger](endpoint-sources.json) records scope/access limits;
[the endpoint specification](endpoint-architecture.md) and
[unsent supplier packet](supplier-packet.md) turn the role gap into a concrete
custom-development inquiry.
