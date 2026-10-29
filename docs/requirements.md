# Engineering requirements (draft)

| ID | Requirement | Status / acceptance |
|---|---|---|
| R1 | No DRAM dies on external memory module | Design constraint; inspect bill of materials |
| R2 | Nonvolatile retention across removal of module power | Future physical power-cycle test |
| R3 | Byte-addressable semantics for CPU memory | Behavioral 1/2/4-byte controller model exists; CPU/host integration remains unimplemented |
| R4 | Random reads approach DDR3-class system latency | Stretch target; measure physical end-to-end latency |
| R5 | Random writes approach DDR3-class behavior | Stretch target; include endurance and persistence semantics |
| R6 | DDR3-1600 class bandwidth, 12.8 GB/s theoretical on one 64-bit channel | Stretch target; measure sustainable bandwidth |
| R7 | Host compatibility with commodity systems | Open research problem; not assumed |
| R8 | ECC, wear/reliability management, power-loss integrity | Design and test plan required |
| R9 | Initial capacity 4–32 MB for feasibility, progressively larger | Milestone targets, not promises |
| R10 | Technology choices supported with primary source datasheets | Evidence table with dates and links |
| R11 | Density and realizable capacity | Exact-part/package evidence and integration/yield analysis; simulated address space is insufficient |
| R12 | Cost per usable capacity | Dated part/assembly quotes and controller/ECC/yield overhead; optional simulation prices are assumptions |
| R13 | Read, write and background energy | Disclosed model inputs plus later workload power/energy measurements |
| R14 | Retention and recoverability after interrupted writes | Temperature/aging retention evidence and physical interruption/recovery tests |
| R15 | Reproducible simulation | Deterministic trace replay, random seeds, validated inputs, bank/bus scheduling tests, and recorded assumptions |
| R16 | DDR5-class eventual behavior | Long-term research objective; choose a numerical target and interface before defining acceptance tests |
| R17 | Hardware replacement with unchanged applications, OS/kernel, drivers and host firmware | User-directed target; stock-host boot, memory discovery/training and ordinary memory operation must be physically demonstrated |
| R18 | Start host investigation with DDR4 and a slower supported mode; target 128 GB-class total ordinary RAM | ADR 0009 working accounting: 128 GiB usable across four logical modules; DDR4-2133 fixture candidate; physical cells/endpoint/capacity unqualified |
| R19 | P8S supplies all external main memory in product acceptance | Stock boot and normal RAM enumeration/allocation with every reference DDR DRAM DIMM removed; smaller prototypes do not satisfy the 128 GB target |
| R20 | Shared-array address mapping has distinct real backing for every logical module | ADR 0009 working target: 4 × 32 GiB = 128 GiB payload; mapper RTL formal checks pass, physical array/endpoint still unqualified |
| R21 | Commands use the correct saved row and preserve bank/socket/rank isolation | ADR 0010 normalized row-state subset; formal evidence has explicit state/routing scope; complete DDR4 behavior, timing and physical validation remain open |

Do not conflate DIMM transfer bandwidth with full-system application speed.

[ADR 0005](decisions/0005-hardware-only-product.md) makes hardware-only use the
active product boundary. [ADR 0008](decisions/0008-ddr4-first-host.md) and
[the DDR4 transition review](hardware/ddr4-transition.md) supersede the
earlier DDR3 test computer and organization. The earlier FPGA/soft-CPU prototype is a
laboratory experiment and cannot satisfy R17 by itself. No mandatory driver,
swap mechanism, application API or software recovery routine is part of this
product scope. Ordinary reboot is not automatic recovery of retained application state.
The user clarified that the product is completely RAM; the active
[DDR4 product contract](hardware/ddr4-module-contract.md) defines full ordinary
main-memory acceptance. Donor-SSD identification is not a pending requirement.
The user subsequently authorized development of the shared-array candidate.
[ADR 0009](decisions/0009-shared-array-controller.md) selects explicit byte
accounting and a proposed map. [The implemented mapper's formal proof](reports/shared-address-proof.md)
is hardware-logic evidence only; it does not satisfy physical capacity,
latency, bandwidth, endurance or stock-host acceptance.
The [interface review](hardware/interface-feasibility.md) separates stock-host
DIMM organization and timing requirements from the small MR5 bench experiment.

## Acceptance boundaries

The present software addresses R15 and offers assumption-driven experiments
for R4–R6, R8, R11–R13. It does not satisfy those physical requirements.
See [the evidence register](evidence.md) for the missing evidence in each area.
Selected exact-part MRAM primary specifications are now recorded in
[the catalog](devices/catalog.json), with source-to-model conversion limits.
The [controller experiment](reports/controller-demo.md) checks a proposed
request/response and interruption contract in software. The
[board review](hardware/board-selection.md) and partial BOM record sourced
public board/chip prices; electrical review and a complete cost remain open.
No physical prototype measurement is recorded. Keep targets, assumptions, specifications, simulated
results and measured results separately labeled in every report.

DDR3-class read/write latency still needs an explicit system boundary, workload,
concurrency and acceptance threshold. The 12.8 GB/s target is theoretical
DDR3-1600 channel arithmetic, not evidence of sustainable performance.
