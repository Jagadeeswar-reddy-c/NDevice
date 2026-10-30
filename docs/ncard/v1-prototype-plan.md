# Moexa One prototype plan: what to buy and what to build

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
| Radxa Orion O6N, 32 GB, 5000–5500 MT/s (CIX P1 family, CD8160) | 2 × M.2 PCIe Gen4 x4; 12 V DC (5.5 × 2.5 mm) power | **$649, in stock** at Arace on 2026-10-30 (1P store). The launch price was $199 (2P). Import duties are paid by the buyer. The 6000 MT/s and 48 GB variants are sold out, and no 64 GB variant is listed |
| 12 V / 5 A power supply (5.5/2.5 mm) | Board power; was free during pre-order | not checked |
| The two SSDs from stage 1 | Striped flash tier | already counted |
| M.2 heatsinks and an active cooler | Sustained reads throttle hot drives | not checked |
| USB-C data cable (USB 3.x) | Laptop link (device mode) tests | not checked |
| Optional USB-C / DC power meter | Energy per token | not checked |

**Rough total, stages 1 and 2:** about €200 for two P310 500 GB drives plus
$649 for the O6N 32 GB board, so about $870 plus the power supply, import
duties and the unchecked items.

The board's price has more than tripled since launch, in line with 2026
memory prices.

**The in-stock O6N runs its memory slower than assumed.** At 5000–5500 MT/s
on a 128-bit bus it gives about 80–88 GB/s (computed), not the 100 GB/s
assumed. Option A estimates (hit rate 0.75, 12 GB/s flash, full software)
fall to:

- **17.3–18.0 / 12.9–13.6 tok/s without prefetch** (256 / 64K tokens of
  context), barely above Tiiny's reported 16.85 at short context;
- **about 30.3 / 18.8–19.5 tok/s with prefetch.**

## Where to buy (links checked 2026-10-30)

The current parts list with India sources, cost per build and assembly steps
is in [parts-and-assembly.md](parts-and-assembly.md).

- **Crucial P310 500 GB (CT500P310SSD801), Amazon.de, €99.99:**
  https://www.amazon.de/dp/B0DC8K6KQD
- **Radxa Orion O6N, Arace (Radxa partner store), $649 for 32 GB:**
  https://arace.tech/products/radxa-orion-o6n
- **Radxa product page** (specifications and regional partners):
  https://www.radxa.com/products/orion/o6n/
- **12 V DC power supply,** 5.5 × 2.5 mm barrel and at least 5 A (60 W):
  any reputable brand; no specific listing checked.

Prices and stock change quickly; confirm before ordering.

**Checks before buying the board:**

- **Memory bandwidth of the CD8160** (O6N) versus the CD8180 (O6). The in-stock 5000–5500 MT/s variant computes to about 80–88 GB/s; measure it.
- **Whether CIX USB device mode works** on the O6N's USB-C ports. Linux
  patches were posted in Sept 2026.
- **Option B on the O6N:** no 64 GB variant is listed, and 48 GB is sold out.

## Not needed yet

- custom PCB;
- enclosure;
- Moexa Link bridges;
- a USB vendor ID;
- FCC/CE certification;
- volume memory contracts.

These belong to the product stage.

## Software to build (no purchase)

Start from llama.cpp, which already runs GPT-OSS on Arm and x86 and provides:

- an OpenAI-compatible server (`llama-server`);
- a quantized (q8_0) KV cache;
- speculative decoding with a draft model.

New Moexa work:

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
