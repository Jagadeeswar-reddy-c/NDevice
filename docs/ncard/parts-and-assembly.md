# Moexa One Developer Edition: parts, where to buy (Europe and India), assembly

**Status: checked 2026-10-30.**

- Prices and stock change quickly; confirm before ordering.
- **Nothing has been ordered.** The user places all orders (AGENTS.md).
- Board facts come from the Radxa Orion O6N Product Brief v1.6 (2026-06-17,
  1P): https://dl.radxa.com/orion/o6n/docs/radxa_orion_o6n_product_brief_en.pdf

## What the build needs (from the Radxa O6N brief)

- **Board:** Radxa Orion O6N, Nano-ITX (120 × 120 mm), CIX P1, LPDDR5 on a
  128-bit bus. We need the **32 GB** version.
- **Storage:** 2 × M.2 M-key slots, PCIe Gen4 x4 each.
  - One slot is on the top (front panel) and one on the underside.
  - The top slot can alternatively take an M.2 AI accelerator card (V1.20).
- **Power:** 12 V DC through a 5.5 × 2.5 mm (5525) barrel jack, **at least
  60 W (12 V / 5 A)**.
  - Typical draw is about 15 W idle and about 55 W at full load.
  - **Never connect the barrel jack and the internal ATX 4-pin input at the
    same time.**
- **Cooling:** 4-pin PWM fan headers (one on V1.11, two on V1.20) and a
  75 × 75 mm heatsink mounting pattern. Radxa lists the **8420B heatsink**
  (with fan) for the O6N.
- **Laptop link:** 1 × USB-C (USB 3.2 Gen 2 data plus DP Alt Mode) and
  2 × 2.5 GbE.
- **Availability:** Radxa guarantees the O6N until at least September 2029.

## Bill of materials

| # | Part | Qty | Why |
|---|---|---|---|
| 1 | Radxa Orion O6N **32 GB** (5000–5500 MT/s) | 1 | Compute and memory |
| 2 | PCIe 4.0 NVMe M.2 2280 SSD, 500 GB (Crucial P310 CT500P310SSD8, or WD SN7100 500 GB) | 2 | Striped flash tier (1 TB) |
| 3 | Radxa Heatsink 8420B (with fan) | 1 | SoC cooling under sustained load |
| 4 | 12 V DC adapter, ≥ 5 A (≥ 60 W), 5.5 × 2.5 mm plug, centre positive | 1 | Board power. 6 A or more gives headroom for two SSDs (our suggestion, not Radxa's) |
| 5 | Case: Radxa O6N Clear Case, or a third-party 3D-printed case listed in the Radxa docs | 1 | Protection. Check that the underside SSD fits |
| 6 | M.2 2280 SSD heatsinks or thermal pads | 2 | Sustained reads heat the drives. Check clearance, especially underneath |
| 7 | USB-C to USB-C cable, USB 3.2 Gen 2 (10 Gbps), 1 m | 1 | Laptop link tests |
| 8 | Ethernet cable (Cat 6) | 1 | Fallback laptop link and setup |
| 9 | USB stick ≥ 8 GB, HDMI or DP monitor, USB keyboard | — | First OS install (borrowable) |
| 10 | Optional: plug-in AC energy meter | 1 | Energy per token at the wall (the board is powered through the barrel jack, so a USB-C meter does not see its power) |

## Buying in Europe (user location so far)

| Part | Where | Price seen |
|---|---|---|
| Orion O6N 32 GB | Arace (Radxa partner store): https://arace.tech/products/radxa-orion-o6n | **$649, in stock** (only the 32 GB / 5000–5500 MT/s variant; all others sold out). Import duties are paid by the buyer |
| Crucial P310 500 GB | Amazon.de: https://www.amazon.de/dp/B0DC8K6KQD | €99.99 |
| 8420B heatsink, O6N Clear Case | Radxa approved partners: https://radxa.com/products/accessories/heatsink-8420b/ and https://radxa.com/products/accessories/o6n-clear-case | not checked |
| 12 V ≥ 5 A supply, M.2 heatsinks, cables | any reputable brand | not checked |

## Buying in India

**The board has to be imported.** Evelta (Mumbai) lists only the Orion O6
with 8 GB, and it is out of stock: https://evelta.com/radxa-orion-o6-open-source-arm-v9-motherboard/
No Indian seller of the O6N 32 GB was found.

| Part | Where (India) | Price seen 2026-10-30 | Status |
|---|---|---|---|
| Orion O6N 32 GB | Import from Arace: https://arace.tech/products/radxa-orion-o6n. Ask support@arace.tech for the shipping cost and time to India | $649 + shipping | Checked: in stock; buyer pays duties |
| India import tax on the board | Customs at delivery | **About 18% IGST** on board + freight if classified as a motherboard (HSN 8473 30 20, basic duty 0%). Courier clearance fees are extra | Secondary source; customs may classify it differently |
| Crucial P310 500 GB (CT500P310SSD8) | OnlySSD: https://onlyssd.com/buy/crucial-500gb-p310-pcie-4-0-x4-m-2-internal-ssd-ct500p310ssd8/ | **₹13,143** | Checked: in stock |
| Same drive, other stores | Flipkart: https://www.flipkart.com/crucial-p310-500-gb-all-one-pc-s-desktop-laptop-black-pcie-nvme-internal-solid-state-drive-ssd-ct500p310ssd8/p/itm29c59784a9b6a · MD Computers: https://mdcomputers.in/product/crucial-p310-500gb-nvme-ssd-ct500p310ssd8 · PrimeABGB: https://www.primeabgb.com/online-price-reviews-india/crucial-500gb-p310-pcie-4-0-x4-m-2-internal-ssd-ct500p310ssd8/ · Amazon.in: https://www.amazon.in/dp/B0DC8K6KQD | ₹9,408 / ₹9,730 (out of stock) / ₹12,499 / ₹14,919 | Seen in search results only; not confirmed on the pages |
| Alternative: WD SN7100 500 GB (WDS500G4X0E) | PrimeABGB: https://www.primeabgb.com/online-price-reviews-india/western-digital-wd-black-sn7100-500gb-gen-4-nvme-m-2-internal-ssd-wds500g4x0e/ | ₹11,899 | Checked: out of stock |
| 12 V 5 A adapter, 5.5 × 2.5 mm | Robu.in, Pro-Range 12V 5A: https://robu.in/?p=1164998 · also Makers Electronics: https://makerselectronics.com/product/adapter-12v-5a-with-single-jack-5-5x2-5mm/ | ₹1,199 (Robu) | Seen in search results |
| M.2 2280 SSD heatsinks | Amazon.in (search "M.2 2280 SSD heatsink") | about ₹500 each | Seen in search results |
| 8420B heatsink, O6N Clear Case | Order with the board from Arace, or ask Radxa for an Indian partner | not checked | — |
| USB-C 10 Gbps cable, Ethernet cable, USB stick | Amazon.in, Flipkart, local stores | not checked | — |

**Rough India total (estimate):**

- board ≈ ₹57,100 (assumed rate ₹88 per US$; check the day's rate);
- import IGST ≈ ₹10,300;
- 2 SSDs ₹26,286 (OnlySSD price);
- adapter ₹1,199;
- M.2 heatsinks ≈ ₹1,000.

That comes to **about ₹96,000**, plus shipping from Arace, clearance fees,
the SoC cooler, the case and cables (not checked), so roughly **₹1.0–1.1
lakh**.

That is more than the European build (about $870), mainly because:

- Indian prices for the P310 are higher (₹13,143 vs €99.99);
- IGST is added to the imported board.

If someone travels from Europe, buying the SSDs there (€99.99 each) may be
cheaper; compare at the day's exchange rate.

## Assembly

Follow Radxa's own guides where linked; this is the order that fits our build.

1. **Prepare.** Work on an anti-static mat or ground yourself first.
   - Check the board revision printed on the PCB (V1.11 or V1.20). V1.20 has
     two fan headers.
   - Keep all power disconnected until step 7.
2. **Underside SSD first.** Turn the board over.
   - Insert the first NVMe drive into the underside M.2 M-key slot at about
     30°, press it flat and fix it with its screw.
   - Use a thin heatsink or a thermal pad only if the case leaves room.
3. **Top SSD.** Turn the board back.
   - Insert the second drive into the top (front-panel) M.2 M-key slot and
     fix it.
   - Add its heatsink if it clears the SoC cooler and the case.
4. **SoC cooler.** Fit the 8420B heatsink on the 75 × 75 mm holes and plug
   its fan into a 4-pin fan header:
   https://docs.radxa.com/en/orion/o6n/accessory-use/heatsink-8240b
5. **Case.** Mount the board on the case standoffs with M2.5 screws
   - Clear Case: https://radxa.com/products/accessories/o6n-clear-case
   - 3D-printed options: https://docs.radxa.com/en/orion/o6n/accessory-use/3d-case
6. **Cables.** Connect a monitor (HDMI or DP), a USB keyboard and Ethernet.
7. **Power.** Plug in the 12 V ≥ 60 W adapter at the barrel jack only, then
   press the power button.
8. **Operating system.** Install Debian 13 arm64 per Radxa's guide.
   - Write the installer to a USB stick (Balena Etcher, Rufus or `dd`).
   - Choose USB boot in the BIOS boot menu.
   - Install to the **top** NVMe drive.
   - Guides: https://docs.radxa.com/en/orion/o6n/other-os/debian13 and
     https://docs.radxa.com/en/orion/o6n/getting-started/install-system/nvme-system/no-nvme-reader
   - Leave space on both drives for the striped model partition.
9. **Bring-up checks** (these feed Gate 1 of the release plan):
   - **Drive links:** both drives appear (`lsblk`) and link at PCIe Gen4 x4
     (`sudo lspci -vv`: LnkSta 16GT/s, Width x4).
   - **Memory bandwidth:** measure it; 80–88 GB/s is the computed figure.
   - **SSD speed:** single-drive and striped random reads of 4–16 MB.
     `tools/ssd_read_bench.py` is Windows-only today; a Linux O_DIRECT port is
     a week 1 task.
   - **Thermals:** temperatures under a 30-minute load (`sensors`). Watch the
     underside SSD.
   - **Power:** idle and load draw at the wall (Radxa states about 15 W and
     55 W).
10. **Laptop link.** Use Ethernet first. The USB-C device mode needs the new
    CIX Linux patches and is a December task.

## Before ordering

- Confirm the 32 GB variant (the only one Arace has in stock), the shipping
  cost and time to India, and the duty estimate.
- Confirm which case fits two SSDs with heatsinks, especially the underside
  slot.
- Prefer a drive seller that shows stock and a GST invoice, so warranty claims
  are possible.
