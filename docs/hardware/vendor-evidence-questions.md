# Evidence needed to select the NVM bank and memory-side controller

Prepared 2026-10-14 for review. **Not sent to any supplier.** These questions
describe the missing hardware evidence; they are not answered specifications.

For any proposed bank/controller, request:

1. Exact orderable codes, speed/temperature grades, current datasheet/errata,
   package/IBIS information, lifecycle, availability and quantity-specific cost.
2. A documented memory-side DDR3 endpoint suitable for 1.5 V desktop UDIMM
   operation at 1333/1600MT/s. Distinguish controller-master IP from a DIMM
   endpoint. Identify any physically tested hosts and their unchanged firmware.
3. Guaranteed cold-read, row-conflict, write/masked-write, burst and direction
   timing over voltage, temperature and load. Specify sustained worst-case
   service and queue bounds, not only peak cache-hit or streaming rates.
4. Realizable1 GiB usable organization with no address aliasing, and explicit
   ECC/spare/metadata overhead. Identify all device-internal buffers and their
   storage technology; confirm no DRAM dies or DRAM cache in the module.
5. Durability completion, precharge/STORE/scrub requirements, startup and
   interrupted-write behavior. State what survives an abrupt cut without a
   software flush, and what requires hardware hold-up.
6. Read/write endurance units and failure criteria, temperature-dependent
   passive retention and any powered maintenance. Provide mode-specific
   maximum rail power/current and relevant thermal conditions.
7. For endpoint IP, identify required process/FPGA packages, license and
   integration costs, timing constraints, configuration readiness and
   qualification evidence. No production or fabrication budget is inferred.

No supplier contact or expenditure is authorized by preparation of this file.
Preserve each response as vendor evidence; a claim of compatibility still
needs the physical acceptance in [the module contract](module-contract.md).

The 2026-10-15 [supplier packet](supplier-packet.md) supplies a concrete unsent
Avalanche inquiry and an embedded-MRAM/endpoint matrix. The expanded
[route decision](route-selection.md) adds write-service and lifetime screening;
a research read result alone is insufficient.
