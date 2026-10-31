# Moexa Board v2: cost per board (paper plan, 2026-10-31)

**Status: incomplete estimate. Do not use as a quote.** Base part prices only (no tax, duty or
shipping, per the paper-plan rule until January 2027). Nothing has been ordered and no quotes were
requested. All prices were seen on 2026-10-31; the sources are in the two CSV files beside this one.

## What is priced

| Block | Per board (USD) | Basis | Source |
|---|---|---|---|
| Named parts: 44 of 56 lines (ICs, transistors, connectors, coils, chosen capacitors) | **115.95** at qty 1; 82.93 at qty 10 | Distributor list prices (41 from DigiKey US, 3 from LCSC) | `priced_named_2026-10-31.csv` |
| Generic passives: 937 parts | **23.61** | One representative LCSC part per class at the 100-piece break, rated at or above each line's need, so it leans high | `priced_passives_2026-10-31.csv` |
| **Subtotal of what can be priced** | **≈ 139.56** | | |

Most expensive named lines (qty 1): 12 × Panasonic 2R5TPE330M9 polymer caps, USD 34.20; then
45 × Samsung 47 µF 0805, USD 15.30.

## What is not priced, and why

| Item | Finding |
|---|---|
| **CIX P1** | No public price or sale. |
| **LPDDR5 4 × Micron MT62F4G32D8DV-026 WT:C** | DigiKey lists only a **full tray of 1,050 at USD 601.40 each**, with no 1- or 10-piece price. The part is marked **Last Time Buy (last order 30 Jun 2027)**. Four chips at that price would be USD 2,405.60, but one board would mean buying a whole tray. |
| AU4683 ×2, AU4851 ×6, SC6301, JW5229 ×2 | No public listing; likely direct quote or NDA. |
| MESD5V0UF06B, ETA5060V0DBI, JW7107S, SY83088ARHC | Not found at DigiKey or LCSC. Silergy's site shows only SY83088**B**RHC. |
| Abracon ABM8-24.000MHZ-15-B1U-T | DigiKey has no 15 pF part under this code; the 12 pF version is USD 0.46. The order code needs checking. |
| Bare PCB (160 × 150 mm, 10 layers, impedance control, 0.2 mm drill, maybe HDI) | No reliable current price for this specification. The only figures found are a JLCPCB 2022 offer for 10 × 10 cm boards and a competitor's 2026 marketing estimate for 10 × 10 cm. A real figure needs a manufacturer's own calculator. |
| Assembly, BGA X-ray, stencil | Not priced. |

## Reference: buying the Radxa Orion O6N instead

| Seller | Price (USD) | Status |
|---|---|---|
| [Arace](https://arace.tech/products/radxa-orion-o6n) | 16 GB 329.00; 24 GB 489.00; 32 GB 649.00 | 16/24 GB unavailable; 32 GB pre-order (5000–5500 MT/s version) |
| [Allnet China](https://shop.allnetchina.cn/products/radxa-orion-o6n) | 24 GB 429.00; 32 GB 549.00 | unavailable |
| [Radxa](https://radxa.com/products/orion/o6n/) | "up to 64 GB", no prices | sends buyers to approved partners |

**No 64 GB O6N was on sale at any seller checked.**

## What this means

- For a **first unit**, the O6N wins by a wide margin. A 32 GB board costs USD 549–649. On our own
  board, the memory alone cannot be bought in ones, and the SoC cannot be bought at all.
- The parts we *can* price (≈ USD 140) are not where the cost is. Cost and feasibility sit in
  three items: the SoC, the memory and the core power ICs.
- **The memory choice needs revisiting before v2.** Its Last Time Buy date (Jun 2027) falls
  before the v2 timeframe (late 2027). Look for a current 16 GB x32 LPDDR5/5X part that is sold in
  small quantities, and ask Radxa which part their 64 GB board uses (`../vendor_requests/radxa.md`,
  item 5).
