# NCARD v1 prototype plan: what to buy and what to build

**Nothing has been ordered.** Purchases need the user's explicit
authorization (AGENTS.md). Prices are retail or launch prices seen
2026-10-29/30 and may have changed. "Not checked" means no price was
sourced. The design follows option A in
[ADR 0014](../decisions/0014-v1-single-device.md): a CIX P1-class SoC, 32 GB
and two striped PCIe 4.0 SSDs.

## Stage 1: test SSD striping on the existing PC (optional purchase)

| Item | Why | Price |
|---|---|---|
| 2 × PCIe 4.0 NVMe, **500 GB** rated at least about 6,800 MB/s read (for example WD SN7100 500 GB, rated 6,800 MB/s) | Measure two-drive striping in the Gigabyte Z690 UD PC, then reuse both drives in the prototype. The striped pair gives 1 TB, the same as Tiiny | SN7100 500 GB seen at $60 (2P; low for 2026, confirm); Crucial P310 500 GB $141.63. The 1 TB alternative is $199.99–237 each |

Drive notes, revised 2026-10-30: the flash tier is written once and then
read in large (4–16 MB) chunks.

- QLC flash's weaknesses, sustained writes and endurance, matter little here.
- DRAM-less (HMB) drives are weakest at small random reads.
- Cheap DRAM-less QLC drives are what a low-price product would ship, so they
  are a realistic test.
- Rated speeds are for sequential reads; measure the actual drives.

Candidate the user found: **Crucial P310 500 GB (CT500P310SSD801), €99.99 on
Amazon**, rated up to 6,600 MB/s read. Reviews (2P) report a Phison E27T
DRAM-less controller with HMB and Micron 232-layer QLC NAND. It is acceptable
for this test.

**User decision (2026-10-30): buy two PCIe 4.0 500 GB SSDs for this test.**
The user places the order; Claude does not order hardware.

The Z690 UD has three M.2 slots, all PCIe 4.0 x4: M2A_CPU, M2P_SB and M2Q_SB
(Gigabyte spec page). The PCIe 3.0 Samsung boot drive uses one, leaving two
free. The two SB slots go through the chipset's shared DMI link, which may
cap the combined rate slightly. Check the manual's lane-sharing table so the
SATA drive L: (this project) stays on an active port.

Test procedure after installation:

1. Format each new drive (for example as F: and G:).
2. Measure each drive alone:
   `py -3.11 -m tools.ssd_read_bench --dir F:\ --block-mb 4,16 --threads 1,4,8`
3. Measure both striped, with threads spread across the drives:
   `py -3.11 -m tools.ssd_read_bench --dir F:\ G:\ --block-mb 4,16 --threads 2,4,8,16 --json docs/reports/ssd-read-gen4-striped.json`
4. Compare with the 12 GB/s assumed in ADR 0014. Below about 10 GB/s, revisit
   option A versus B.

## Stage 2: prototype board bring-up

| Item | Why | Price |
|---|---|---|
| Radxa Orion O6N, 32 GB (CIX P1 family, CD8160) | 2 × M.2 PCIe Gen4 x4; 12 V DC or 20 V USB-C (65 W+) power | $199 launch price (cnx-software, 2P); **current stock and price unverified** |
| 12 V / 5 A power supply (5.5/2.5 mm) | Board power; was free during pre-order | not checked |
| The two SSDs from stage 1 | Striped flash tier | already counted |
| M.2 heatsinks and an active cooler | Sustained reads throttle hot drives | not checked |
| USB-C data cable (USB 3.x) | Laptop link (device mode) tests | not checked |
| Optional USB-C / DC power meter | Energy per token | not checked |

**Rough total, stages 1 and 2:** about $320–500 with 500 GB drives, or about $600–700 with 1 TB drives, plus the unchecked items.

**Checks before buying the board:**

- **Memory bandwidth of the CD8160** (O6N) versus the CD8180 (O6).
- **Whether CIX USB device mode works** on the O6N's USB-C ports. Linux
  patches were posted in Sept 2026.
- **Whether a 64 GB O6N exists**, for option B.

## Not needed yet

- custom PCB;
- enclosure;
- NCARD Link bridges;
- a USB vendor ID;
- FCC/CE certification;
- volume memory contracts.

These belong to the product stage.

## Software to build (no purchase)

Start from llama.cpp, which already runs GPT-OSS on Arm and x86 and provides:

- an OpenAI-compatible server (`llama-server`);
- a quantized (q8_0) KV cache;
- speculative decoding with a draft model.

New NCARD work:

1. **Expert offload engine:**
   - keep an LRU expert cache in DRAM;
   - read missed experts from striped NVMe in at least 4 MB requests, with
     several requests in flight (see [the SSD measurement](../reports/ssd-read.md));
   - measure the hit rate live.
2. **Expert prefetch:** predict the next layer's experts and read them early.
3. **MoE-aware speculative decoding:** limit extra expert loads per
   verification pass.
4. **Laptop link:** a USB gadget network (NCM) with the API; fall back to
   Ethernet or USB4 if device mode fails.
5. **Measurements on the board:**
   - memory bandwidth;
   - NVMe striping;
   - tok/s at 256 and 64K tokens of context;
   - energy, compared with Tiiny's reported figures.

Steps 1–3 can be developed and measured on the existing PC before any board
arrives.
