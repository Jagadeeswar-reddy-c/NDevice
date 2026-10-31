# Draft request to CIX Technology (not sent)

Status: **draft for the user to review and send.** Nothing has been sent; contacting a vendor
needs the user's approval (AGENTS.md). Fill in the bracketed fields before sending.

- To: CIX Technology business contact (via https://www.cixtech.com or a CIX distributor)
- Subject: CIX P1 (CD8180/CD8160) hardware documentation for a custom board

---

Hello,

I am [name], [role] at P8S. We are designing a custom board around the CIX P1 for on-device
LLM inference. Our design follows the public Radxa Orion O6N schematic (v1.11): 128-bit LPDDR5,
two NVMe SSDs on PCIE0 and PCIE1, USB-C, and the AU4683/AU4851 core power solution.

Could you please share, under NDA if needed:

1. The P1 **package outline drawing** and the **full ball map**, with the recommended PCB land
   pattern, and the hardware design guide (stack-up, LPDDR5 and PCIe routing rules, power
   integrity and decoupling).
2. **LPDDR5 support:** we plan to use four Micron MT62F4G32D8DV-026 (16 GB x32 each, 64 GB
   total, 315-ball). These packages use eight byte-mode (x8) dies in two ranks. Does the P1
   memory controller support byte-mode devices and this configuration? Is there a qualified
   memory list?
3. The **reference schematic and layout** for the P1, and any errata.
4. Whether the **USB0 port supports device mode** in hardware, for a USB-C link to a laptop.
5. **Availability** of the P1 for prototype volumes (about [N] boards), and the ordering part
   number (CD8180 or CD8160) to match the O6N.

Best regards,
[name]
P8S
[contact details]

---

## Why we ask (for P8S, not for the email)

- **Item 1** blocks the SoC footprint, the hand floorplan, the stack-up and all routing (see
  `../STATUS.md`).
- **Item 2:** Radxa ships the P1 with up to 64 GB (O6N product brief v1.4), but does not name its
  16 GB part. Byte-mode support is therefore unconfirmed (`../parts_selection.md`).
- **Item 4** is open question 4 in `../README.md`.
