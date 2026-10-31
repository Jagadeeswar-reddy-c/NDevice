# Draft request to Radxa (not sent)

Status: **draft for the user to review and send.** Nothing has been sent; contacting a vendor
needs the user's approval (AGENTS.md). Fill in the bracketed fields before sending.

- To: Radxa business or sales contact (via https://radxa.com, "Contact us" / business enquiries)
- Subject: Orion O6N for an on-device LLM product: modules, components or design licence

---

Hello,

I am [name], [role] at P8S. We are building Moexa, a local LLM inference device. Our first
version (Moexa One, target March 2027) uses the Radxa Orion O6N directly. For a later version we
would like a board of our own around the CIX P1, with two NVMe SSDs and 64 GB LPDDR5.

We would like to work with Radxa rather than around it. Could you tell us which of these is
possible?

1. **Orion O6N 64 GB in volume:** pricing and lead time for about [N] boards per [quarter/year],
   and whether a version without the parts we do not use (Ethernet, displays, SATA) can be made.
2. **A CIX P1 compute module or SoM** from Radxa, if one exists or is planned, so that we design
   only the carrier board.
3. **Components:** whether Radxa can supply the CIX P1 and its core power parts (Aura AU4683 and
   AU4851) for our own board, or introduce us to CIX or a CIX distributor.
4. **A design licence or design service:** the O6N layout files, or Radxa designing a variant
   for us, under NDA.
5. **Memory:** which 16 GB LPDDR5 part the O6N 64 GB uses.

We are happy to sign an NDA.

Best regards,
[name]
P8S
[contact details]

---

## Why we ask (for P8S, not for the email)

- **Item 1** is the fastest path to a product: Moexa One already uses the O6N.
- **Items 2–4** each remove the blocks listed in `../STATUS.md`: the P1 package drawing, the
  VCORE datasheets and the stack-up.
- **Item 5** settles the byte-mode question for our chosen Micron part (`../parts_selection.md`).
