# Draft request to Aura Semiconductor (not sent)

Status: **draft for the user to review and send.** Nothing has been sent; contacting a vendor
needs the user's approval (AGENTS.md). Fill in the bracketed fields before sending.

- To: Aura Semiconductor sales or support, via the contact form or address on https://www.aurasemi.com
- Subject: Datasheet and package drawing request: AU4683 and AU4851

---

Hello,

I am [name], [role] at P8S. We are designing an evaluation board around the CIX P1 SoC, using
your AU4683 3-rail, 8-phase SVI3 controller with AU4851 smart power stages for the core rails.
This is the same combination used on the Radxa Orion O6N.

We have the AU4683 Datashort V1.0. To draw our PCB footprints and check our design, could you
please share:

1. The full AU4683 and AU4851 datasheets, including pin numbering, pin functions and electrical
   ratings.
2. The package outline drawings and recommended PCB land patterns:
   - AU4683: 52-pin QFN, 6 × 6 mm;
   - AU4851: 21-pin TQFN, 3 × 5 mm.
3. The meaning of the ordering suffixes **BC201** and **BC202** (AU4683BC201-QMR,
   AU4683BC202-QMR). The Datashort lists only AU4683B-QMR and AU4683B0000-QMR. Are BC201 and
   BC202 factory NVM configurations for the CIX P1? If so, can we order them, or the tools and
   configuration files to program a blank part?
4. Any reference design or layout guidelines for the CIX P1 core rails.
5. Availability and minimum order quantities for prototype volumes (about [N] boards).

We are happy to sign an NDA if needed.

Best regards,
[name]
P8S
[contact details]

---

## Why we ask (for P8S, not for the email)

- The Datashort gives pin names and the application diagram, but no pin numbers, pitch, pad or
  exposed-pad sizes, so no footprint can be drawn yet (see `../parts_selection.md`).
- Our pin numbers come from the O6N schematic symbol. Every name matches the Datashort, and the
  wiring matches its diagram (test `test_vcore_controllers_drive_their_stages`). The numbers
  themselves are unconfirmed until we have the datasheet.
- The fallback, if Aura cannot supply: redesign the core rails around a controller with public
  documentation. This is a large change to the most complex part of the power tree.
