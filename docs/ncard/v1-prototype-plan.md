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
| 2 × PCIe 4.0 NVMe, 1 TB (for example Crucial P310) | Measure two-drive striping in the Gigabyte Z690 UD PC, then reuse both drives in the prototype | $199.99 each (Micro Center/Newegg, 2P), about $400 total |

Before buying, check the Z690 UD manual for two free PCIe 4.0 M.2 slots. The
installed Samsung NVMe drive is PCIe 3.0 and stays as the boot drive.

## Stage 2: prototype board bring-up

| Item | Why | Price |
|---|---|---|
| Radxa Orion O6N, 32 GB (CIX P1 family, CD8160) | 2 × M.2 PCIe Gen4 x4; 12 V DC or 20 V USB-C (65 W+) power | $199 launch price (cnx-software, 2P); **current stock and price unverified** |
| 12 V / 5 A power supply (5.5/2.5 mm) | Board power; was free during pre-order | not checked |
| The two SSDs from stage 1 | Striped flash tier | already counted |
| M.2 heatsinks and an active cooler | Sustained reads throttle hot drives | not checked |
| USB-C data cable (USB 3.x) | Laptop link (device mode) tests | not checked |
| Optional USB-C / DC power meter | Energy per token | not checked |

**Rough total, stages 1 and 2:** about $600–700 plus the unchecked items.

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
