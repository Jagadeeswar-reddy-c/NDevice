"""Generate the Moexa Board v2 KiCad schematic (ADR 0016).

Writes Moexa_Board/kicad/: a project file, a symbol library (CIX P1, LPDDR5
315-ball package), and a hierarchical schematic:

    moexa_board.kicad_sch   root: lane plan, notes, sheet symbols
    soc_pcie.kicad_sch      CIX P1 PCIe unit, reference clocks, REXT resistors
    nvme.kicad_sch          two M.2 M-key slots with AC-coupling and decoupling
    memory_a.kicad_sch      LPDDR5 PHY0-1: two x32 packages, ZQ and reset
    memory_b.kicad_sch      LPDDR5 PHY2-3: two x32 packages, ZQ and reset

Ball numbers and the memory wiring come from data/*.csv, read from the public
Radxa Orion O6N schematic v1.11. Standard parts (M.2 socket, R, C, power) are
copied from the KiCad library installed on this PC, so the files open without
extra libraries. UUIDs are derived from names, so the output is deterministic.

    python Moexa_Board/tools/gen_kicad.py [--kicad-share DIR]

This is a schematic draft, not a fabrication-ready design. Open items are
listed on the root sheet and in Moexa_Board/README.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent
OUT = BOARD / "kicad"
BALLS_CSV = BOARD / "data" / "cix_p1_pcie_balls.csv"
MEM_BALLS_CSV = BOARD / "data" / "cix_p1_lpddr5_balls.csv"
DRAM_BALLOUT_CSV = BOARD / "data" / "lpddr5_315_ballout.csv"
DRAM_WIRING_CSV = BOARD / "data" / "o6n_lpddr5_wiring.csv"
PROJECT = "moexa_board"
# Board rules (targets for an HDI 10-layer board, to confirm with the PCB maker): the TPS25730D WQFN has
# 0.4 mm pitch and 0.2 mm thermal vias; the LPDDR5 and P1 BGAs will need at least this.
BOARD_RULES = {"min_clearance": 0.1, "min_track_width": 0.1, "min_through_hole_diameter": 0.2,
               "min_via_diameter": 0.4, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.2,
               "min_copper_edge_clearance": 0.25}
NETCLASS_DEFAULT = {"name": "Default", "clearance": 0.1, "track_width": 0.1, "via_diameter": 0.4,
                    "via_drill": 0.2, "microvia_diameter": 0.3, "microvia_drill": 0.1}
DEFAULT_SHARE = Path("C:/Program Files/KiCad/10.0/share/kicad")
NS = uuid.UUID("6f1c2b1e-5a8e-4c1e-9d55-6d6f65786101")

# Lane plan. ctrl/lanes are P1 PCIe controllers and lanes; clk is the P1
# reference clock output used for the slot. "basis" says why we believe it works.
SLOTS = [
    dict(ref="J1", name="SSD0", ctrl="PCIE1", lanes=[0, 1, 2, 3], clk=1,
         basis="as Orion O6N M.2 NVMe slot (PCIE1 x4)", rail="+3.3V_RUN", clkreq="INT_M2_SSD0_CLKREQ_L"),
    dict(ref="J2", name="SSD1", ctrl="PCIE0", lanes=[0, 1, 2, 3], clk=0,
         basis="as Orion O6N M-key slot (PCIE0 lanes 0-3)", rail="+3.3V_MKEY", clkreq="INT_GXF_CLKREQ_L"),
]
# Moexa One stripes two SSDs (ADR 0014); v2 keeps two. Extra slots can be added
# later from PCIE0 lanes 4-7 (needs the x8 split, unconfirmed) or PCIE2 x2.
# P1 interfaces not used on this revision (ethernet sheet pending).
UNUSED_CTRL = ("PCIE2", "PCIE3", "PCIE4")
UNUSED_CLK = (2, 3, 4)

# M.2 Socket 3 key M pin numbers (KiCad Connector:Bus_M.2_Socket_M).
M2_PER = {0: ("43", "41"), 1: ("31", "29"), 2: ("19", "17"), 3: ("7", "5")}  # (p, n)
M2_PET = {0: ("49", "47"), 1: ("37", "35"), 2: ("25", "23"), 3: ("13", "11")}
M2_REFCLK = ("55", "53")
M2_SIDEBAND = {"50": "PERST_L", "52": "CLKREQ_L", "54": "PEWAKE_L"}  # 3.3 V slot side; shifters on m2_sideband

FOOTPRINTS = {
    "Connector:Bus_M.2_Socket_M": "Connector_PCBEdge:TE_M.2_M_2x38-1MP_P0.5mm",
    "Device:C_Small": "Capacitor_SMD:C_0402_1005Metric",
    "Device:R_Small": "Resistor_SMD:R_0402_1005Metric",
    "Transistor_FET:Q_NMOS_GSD": "Package_TO_SOT_SMD:SOT-323_SC-70",
    "Connector:TestPoint": "TestPoint:TestPoint_Pad_D1.0mm",
}

# Memory: 4 x32 LPDDR5 packages, one per P1 PHY (O6N: U1701, U1702, U1801, U1802).
# 64 GB target = 4 x 16 GB packages; the part number is open (vendor datasheet).
DRAM_REFS = {0: "U2", 1: "U3", 2: "U4", 3: "U5"}
DRAM_O6N_REFS = {0: "U1701", 1: "U1702", 2: "U1801", 3: "U1802"}
# Chosen 2026-10-31 ("fast enough, in budget"): 16 GB x32, 315-ball LFBGA, LPDDR5X/LPDDR5 interface, 7500 Mb/s bin
# (the P1 runs LPDDR5 at 5000 or 6000 MT/s per the Radxa O6N product brief v1.4). Micron Y52P data sheet Rev. H.
DRAM_VALUE = "MT62F4G32D8DV-026 WT:C"
DRAM_FOOTPRINT = "Moexa_FP:Micron_LFBGA-315_12.4x15mm_Layout15x21_P0.8x0.7mm"
DRAM_FIELDS = {"MPN": "Micron MT62F4G32D8DV-026 WT:C",
               "Choice_Source": "https://www.farnell.com/datasheets/4530575.pdf"}
# Rails as drawn on O6N v1.11 sheet 14 (checked on the rendered sheet); VSS is ground.
DRAM_RAILS = {"VDD1": "+MEM_1.8V_SUS", "VDD2H": "+SOC_VDDIO_MEM_SUS", "VDD2L": "+SOC_VDDIO_MEM_SUS",
              "VDDQ": "+SOC_MEMQ_SUS"}


# ---------------------------------------------------------------- s-expr utils
def block(text: str, start: int) -> str:
    """Return the balanced (...) block starting at text[start]."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced s-expression")


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def num(v: float) -> str:
    return f"{round(v, 4):g}"


FONT = "(effects (font (size 1.27 1.27)))"
FONT_HIDE = "(effects (font (size 1.27 1.27)) (hide yes))"


# ---------------------------------------------------------------- symbols
class LibSymbol:
    """A library symbol: its text (renamed to lib_id) and its pins."""

    def __init__(self, lib_id: str, text: str):
        self.lib_id = lib_id
        name = lib_id.split(":", 1)[1]
        self.text = text.replace(f"(symbol {q(name)}", f"(symbol {q(lib_id)}", 1)
        self.pins = []  # (number, name, x, y, angle, unit); unit 0 = common to all units
        for u in re.finditer(r'\(symbol "[^"]*_(\d+)_\d+"', text):
            sub = block(text, u.start())
            for m in re.finditer(r"\(pin \w+ \w+", sub):
                p = block(sub, m.start())
                at = re.search(r"\(at ([-\d.]+) ([-\d.]+) (\d+)\)", p)
                pname = re.search(r'\(name "([^"]*)"', p).group(1)
                pnum = re.search(r'\(number "([^"]*)"', p).group(1)
                self.pins.append((pnum, pname, float(at.group(1)), float(at.group(2)), int(at.group(3)),
                                  int(u.group(1))))

    def pin(self, number: str):
        for p in self.pins:
            if p[0] == number:
                return p
        raise KeyError(f"{self.lib_id} has no pin {number}")


def load_symbol(share: Path, lib_id: str) -> LibSymbol:
    lib, name = lib_id.split(":", 1)
    text = (share / "symbols" / f"{lib}.kicad_sym").read_text(encoding="utf-8")
    start = text.index(f"(symbol {q(name)}")
    body = block(text, start)
    if "(extends" in body:
        raise ValueError(f"{lib_id} is a derived symbol; pick its parent")
    return LibSymbol(lib_id, body)


def read_balls(path: Path = BALLS_CSV) -> dict[str, tuple[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["signal"]: (r["ball"], r["type"]) for r in csv.DictReader(f)}


def p1_pin_order(balls: dict) -> tuple[list[str], list[str]]:
    """Left side: PCIE0-2 lanes. Right side: PCIE3-4, clocks, CLKREQ, REXT."""
    left, right = [], []
    for c, n in (("PCIE0", 8), ("PCIE1", 4), ("PCIE2", 2)):
        for lane in range(n):
            left += [f"{c}_TX{lane}_P", f"{c}_TX{lane}_N", f"{c}_RX{lane}_P", f"{c}_RX{lane}_N"]
        left.append("")
    for c in ("PCIE3", "PCIE4"):
        right += [f"{c}_TX0_P", f"{c}_TX0_N", f"{c}_RX0_P", f"{c}_RX0_N", ""]
    for k in range(5):
        right += [f"PCIE_REFCLK_P_{k}", f"PCIE_REFCLK_M_{k}"]
    right.append("")
    right += sorted(s for s in balls if s.startswith("CLK_REQ")) + [""]
    right += ["PCIE0_REXT", "PCIE1_REXT", "PCIE2_REXT", "QR_ABKBCHAR_PCIE"]
    used = {s for s in left + right if s}
    missing = set(balls) - used
    if missing:
        raise ValueError(f"P1 signals not placed on the symbol: {sorted(missing)}")
    return left[:-1], right


def box_symbol(name: str, value: str, description: str, units: list, half_w: float = 25.4) -> str:
    """Multi-unit box symbol. units: [(left, right)]; each entry is (pin name, number, type),
    "" for a gap, or a list of such tuples drawn as one stacked pin (power rails)."""
    parts = []
    for u, (left, right) in enumerate(units, start=1):
        top = round((max(len(left), len(right)) + 1) * 2.54 / 2 / 2.54) * 2.54
        pins = []
        for side, entries in ((-1, left), (1, right)):
            for i, entry in enumerate(entries):
                if not entry:
                    continue
                x, y = side * half_w, top - 2.54 * (i + 1)
                for k, (pname, number, kind) in enumerate(entry if isinstance(entry, list) else [entry]):
                    hide = ""
                    if k > 0:  # stacked: one visible pin, the rest hidden passive (as KiCad's own library)
                        kind, hide = "passive", " (hide yes)"
                    pins.append(
                        f"(pin {kind} line (at {num(x)} {num(y)} {0 if side < 0 else 180}) (length 2.54){hide} "
                        f"(name {q(pname)} {FONT}) (number {q(number)} {FONT}))")
        parts.append(
            f"  (symbol \"{name}_{u}_1\" (rectangle (start {num(-half_w + 2.54)} {num(top)}) "
            f"(end {num(half_w - 2.54)} {num(-top)}) (stroke (width 0.254) (type default)) (fill (type background)))\n    "
            + "\n    ".join(pins) + ")")
    return (
        f"(symbol {q(name)} (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        f"  (property \"Reference\" \"U\" (at 0 2.54 0) {FONT})\n"
        f"  (property \"Value\" {q(value)} (at 0 -2.54 0) {FONT})\n"
        f"  (property \"Footprint\" \"\" (at 0 0 0) {FONT_HIDE})\n"
        f"  (property \"Datasheet\" \"https://dl.radxa.com/orion/o6n/docs/hw/radxa_orion_o6n_schematic_v1.11.pdf\" (at 0 0 0) {FONT_HIDE})\n"
        f"  (property \"Description\" {q(description)} (at 0 0 0) {FONT_HIDE})\n"
        + "\n".join(parts) + ")")


def natural(s: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def read_mem_balls(path: Path = MEM_BALLS_CSV) -> dict[str, tuple[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["signal"]: (r["ball"], r["net"]) for r in csv.DictReader(f)}


def read_dram_ballout(path: Path = DRAM_BALLOUT_CSV) -> dict[str, tuple[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["pin"]: (r["ball"], r["type"]) for r in csv.DictReader(f)}


def read_dram_wiring(path: Path = DRAM_WIRING_CSV) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def net_name(o6n_net: str) -> str:
    """O6N nets use <n> and [n]; KiCad reads those as bus syntax, so write _n."""
    return re.sub(r"[<\[](\d+)[>\]]", r"_\1", o6n_net)


def mem_type(signal: str) -> str:
    if re.search(r"_DQ\d+$|_DM\d$|RDQS|WCK", signal):
        return "bidirectional"
    return "passive" if signal.endswith("ZQ") else "output"


def p1_phy_pin_order(phy: int) -> tuple[list[str], list[str]]:
    """P1 LPDDR5 PHY unit: control on the left, data on the right."""
    m = f"M{phy}_"
    left = [m + f"CA{i}" for i in range(7)] + [""]
    left += [m + f"CH{c}_CLK_{p}" for c in "AB" for p in "TC"] + [""]
    left += [m + f"CH{c}_CS{k}_L" for c in "AB" for k in "01"] + [""]
    left += [m + f"CH{c}_WCK{k}_{p}/{m}CH{c}_DQS{k}_{p}" for c in "AB" for k in "01" for p in "TC"] + [""]
    left += [m + f"CH{c}_RDQS{k}_{p}" for c in "AB" for k in "01" for p in "TC"] + [""]
    left += [m + f"CH{c}_DM{k}" for c in "AB" for k in "01"] + [""]
    left += [m + "ZQ", m + "RESET_L", m + "CKE0", m + "CKE1"]
    right = [m + f"CH{c}_DQ{k}" for c in "AB" for k in range(16)]
    return left, right


def p1_symbol_text(balls: dict, mem: dict) -> str:
    """CIX P1: unit 1 PCIe, units 2-5 LPDDR5 PHY0-3. Pins named by signal, numbered by ball."""
    left, right = p1_pin_order(balls)
    units = [([(n, *balls[n]) if n else "" for n in left], [(n, *balls[n]) if n else "" for n in right])]
    for phy in range(4):
        l, r = p1_phy_pin_order(phy)
        units.append(([(n, mem[n][0], mem_type(n)) if n else "" for n in l],
                      [(n, mem[n][0], mem_type(n)) if n else "" for n in r]))
    placed = {e[0] for lr in units[1:] for side in lr for e in side if e}
    if placed != set(mem):
        raise ValueError(f"P1 memory pins not placed: {sorted(set(mem) - placed)}")
    # Units 6+: power and ground balls from the O6N SoC power sheets (10-12), one unit per source unit.
    seen = {b for b, _ in balls.values()} | {b for b, _ in mem.values()}
    for sheet, src in SOC_POWER_UNITS:
        part = next(p for p in read_power_sheet(sheet)["parts"] if p["ref"] == src)
        pins = sorted(part["pins"], key=lambda q: natural(q["name"] or q["number"]))
        # U160F repeats the PCIe reference-clock and CLK_REQ balls already in unit 1: keep those there only.
        allowed = PCIE_DUPLICATES if src == "U160F" else set()
        clash = {q["number"] for q in pins} & seen
        if clash - allowed or len({q["number"] for q in pins}) != len(pins):
            raise ValueError(f"P1 {src}: duplicate balls {sorted(clash - allowed)[:5]}")
        pins = [q for q in pins if q["number"] not in clash]
        seen |= {q["number"] for q in pins}
        entries = [(q["name"] or q["number"], q["number"], "passive") for q in pins]
        half = (len(entries) + 1) // 2
        units.append((entries[:half], entries[half:]))
    return box_symbol("CIX_P1", "CIX_P1",
                      "CIX P1 (CD8180). Unit 1 PCIe, units 2-5 LPDDR5 PHY0-3, units 6+ power and ground. Balls from "
                      "the Radxa Orion O6N schematic v1.11 sheets 04, 05, 08, 10, 11, 12. Package footprint not "
                      "public: TBD.", units)


PCIE_DUPLICATES = {"BC1", "BC2", "BD1", "BD2", "BE1", "BE2", "BG1", "BG2", "BL4", "BL5",
                   "BJ4", "BK5", "BK4", "BG7", "BH7"}  # PCIE_REFCLK_P/M_0-4, CLK_REQ0-4 (sheet 08)
# O6N SoC units (sheet data file, source reference) -> CIX_P1 units 6, 7, ...
SOC_POWER_UNITS = [("o6n_sheet10", "U160H"), ("o6n_sheet11", "U160I"), ("o6n_sheet12", "U160J"),
                   ("o6n_sheet12", "U160K"), ("o6n_sheet12", "U160L"), ("o6n_sheet12", "U160M"),
                   ("o6n_sheet12", "U160N"), ("o6n_sheet09", "U160G"),  # U160G: SoC USB (unit 13)
                   ("o6n_sheet07", "U160E"), ("o6n_sheet08", "U160F")]  # control, clocks, UART, QSPI


def dram_symbol_text(ballout: dict) -> str:
    """LPDDR5 315-ball x32 package: unit 1 signals, unit 2 power (stacked per rail)."""
    def pin(n):
        return (n, *ballout[n])
    left = [pin(f"CA{i}_{c}") for c in "AB" for i in range(7)] + [""]
    left += [pin(f"CK_{p}_{c}") for c in "AB" for p in "TC"] + [""]
    left += [pin(f"CS{i}_{c}") for c in "AB" for i in "01"] + [""]
    left += [pin(f"WCK{i}_{p}_{c}") for c in "AB" for i in "01" for p in "TC"] + [""]
    left += [pin(f"RDQS{i}_{p}_{c}") for c in "AB" for i in "01" for p in "TC"] + [""]
    left += [pin(f"DMI{i}_{c}") for c in "AB" for i in "01"] + ["", pin("RESET_N"), pin("ZQ")]
    right = [pin(f"DQ{i}_{c}") for c in "AB" for i in range(16)] + [""] + [pin(f"RFU_{i}") for i in (1, 2, 3, 4)]
    groups: dict[str, list] = {}
    for n in sorted(ballout, key=natural):
        g = re.match(r"(VDD1|VDD2H|VDD2L|VDDQ|VSS)_\d+$", n)
        if g:
            groups.setdefault(g.group(1), []).append(pin(n))
    pleft = [groups["VDD1"], "", groups["VDD2H"], "", groups["VDD2L"], "", groups["VDDQ"]]
    pright = [groups["VSS"], ""] + [pin(n) for n in sorted(ballout, key=natural) if re.match(r"NC_\d+$", n)]
    used = {p[0] for e in left + right + pleft + pright if e for p in (e if isinstance(e, list) else [e])}
    if used != set(ballout):
        raise ValueError(f"LPDDR5 pins not placed: {sorted(set(ballout) - used)}")
    return box_symbol("LPDDR5_315", "LPDDR5_315",
                      "LPDDR5 315-ball x32 (two x16 channels). Ballout as drawn on the Radxa Orion O6N schematic "
                      "v1.11 sheets 14-15 (303 balls); the other 12 (8 VDD2H, 3 VDDQ, 1 RFU) from the Micron Y52P "
                      "data sheet Figure 12, which matches the O6N on all 303.", [(left, right), (pleft, pright)], half_w=20.32)


# ---------------------------------------------------------------- sheet builder
class Sheet:
    def __init__(self, design: "Design", filename: str, title: str, paper: str, path: str):
        self.d, self.filename, self.title, self.paper, self.path = design, filename, title, paper, path
        self.uuid = design.uid(filename)
        self.items: list[str] = []
        self.used: dict[str, LibSymbol] = {}

    def uid(self, *parts) -> str:
        return self.d.uid(self.filename, *parts)

    def text(self, x, y, s, size=1.27):
        self.items.append(
            f"(text {q(s)} (exclude_from_sim no) (at {num(x)} {num(y)} 0) "
            f"(effects (font (size {size} {size})) (justify left top)) (uuid {q(self.uid('text', x, y))}))")

    def label(self, x, y, name, angle, kind=None):
        """Local label (kind None) or global label at a pin end, pointing away from it."""
        just = "right" if angle == 180 else "left"
        if angle in (90, 270):
            just = "left"
        uid = q(self.uid("label", x, y, name))
        if kind is None:
            self.items.append(
                f"(label {q(name)} (at {num(x)} {num(y)} {angle}) "
                f"(effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {uid}))")
        else:
            self.items.append(
                f"(global_label {q(name)} (shape {kind}) (at {num(x)} {num(y)} {angle}) "
                f"(effects (font (size 1.27 1.27)) (justify {just})) (uuid {uid}) "
                f"(property \"Intersheetrefs\" \"${{INTERSHEET_REFS}}\" (at {num(x)} {num(y)} 0) {FONT_HIDE}))")

    def no_connect(self, x, y):
        self.items.append(f"(no_connect (at {num(x)} {num(y)}) (uuid {q(self.uid('nc', x, y))}))")

    def place(self, lib_id, x, y, ref, value, footprint=None, unit=1, dnp=False, fields=None):
        """Place one unit of a symbol (rotation 0); return {pin number: (x, y, label angle)}."""
        extra = "".join(f"  (property {q(k)} {q(v)} (at {num(x)} {num(y)} 0) {FONT_HIDE})\n"
                        for k, v in (fields or {}).items())
        sym = self.d.symbol(lib_id)
        self.used[lib_id] = sym
        footprint = footprint if footprint is not None else FOOTPRINTS.get(lib_id, "")
        hide_ref = ref.startswith("#")
        uid = self.uid("sym", ref) if unit == 1 else self.uid("sym", ref, unit)
        upins = [p for p in sym.pins if p[5] in (0, unit)]
        # Reference and value beside small parts, above and below large ones.
        (rx, ry), (vx, vy), just = (x + 2.54, y - 1.27), (x + 2.54, y + 1.27), " (justify left)"
        if len(upins) > 10:
            ys = [p[3] for p in upins]
            (rx, ry), (vx, vy), just = (x, y - max(ys) - 5.08), (x, y - min(ys) + 5.08), ""
        pins = "".join(f"(pin {q(n)} (uuid {q(self.uid('pin', ref, n))}))"
                       for n in sorted({p[0] for p in upins}))
        self.items.append(
            f"(symbol (lib_id {q(lib_id)}) (at {num(x)} {num(y)} 0) (unit {unit}) (exclude_from_sim no) "
            f"(in_bom {'no' if hide_ref else 'yes'}) (on_board {'no' if hide_ref else 'yes'}) "
            f"(dnp {'yes' if dnp else 'no'}) (uuid {q(uid)})\n"
            f"  (property \"Reference\" {q(ref)} (at {num(rx)} {num(ry)} 0) "
            f"(effects (font (size 1.27 1.27)){just}{' (hide yes)' if hide_ref else ''}))\n"
            f"  (property \"Value\" {q(value)} (at {num(vx)} {num(vy)} 0) "
            f"(effects (font (size 1.27 1.27)){just}))\n"
            f"  (property \"Footprint\" {q(footprint)} (at {num(x)} {num(y)} 0) {FONT_HIDE})\n"
            f"  (property \"Datasheet\" \"\" (at {num(x)} {num(y)} 0) {FONT_HIDE})\n"
            f"{extra}"
            f"  {pins}\n"
            f"  (instances (project {q(PROJECT)} (path {q(self.path)} (reference {q(ref)}) (unit {unit})))))")
        out = {}
        away = {0: 180, 180: 0, 90: 270, 270: 90}  # pin direction -> label direction
        for n, _, px, py, ang, _u in upins:
            out[n] = (x + px, y - py, away[ang])
        return out

    def power(self, lib_id, x, y):
        ref = self.d.next_ref("#PWR")
        value = lib_id.split(":")[1]
        self.place(lib_id, x, y, ref, value, footprint="")

    def render(self, extra: str = "") -> str:
        libs = "\n".join(s.text for s in self.used.values())
        return (
            f"(kicad_sch (version 20250610) (generator \"moexa_gen_kicad\") (generator_version \"10.0\")\n"
            f"(uuid {q(self.uuid)})\n(paper {q(self.paper)})\n"
            f"(title_block (title {q(self.title)}) (date \"2026-10-30\") (rev \"v2.0-draft0\") "
            f"(company \"P8S\") (comment 1 \"Moexa Board v2 (ADR 0016). Schematic draft, not for fabrication.\") "
            f"(comment 2 \"Generated by Moexa_Board/tools/gen_kicad.py; edit the generator, not this file.\"))\n"
            f"(lib_symbols\n{libs}\n)\n" + "\n".join(self.items) + "\n" + extra + "\n(embedded_fonts no)\n)\n")


class Design:
    def __init__(self, share: Path, balls: dict):
        self.share = share
        self.balls = balls
        self._symbols: dict[str, LibSymbol] = {}
        self._refs: dict[str, int] = {}
        self.generic: dict[str, tuple[str, str]] = {}  # generated box symbols: name -> (pin signature, text)
        self.global_nets: set[str] = set()  # named nets shared between data-driven sheets
        self.p1_lib = p1_symbol_text(balls, read_mem_balls())
        self.dram_lib = dram_symbol_text(read_dram_ballout())
        self._symbols["Moexa:CIX_P1"] = LibSymbol("Moexa:CIX_P1", self.p1_lib)
        self._symbols["Moexa:LPDDR5_315"] = LibSymbol("Moexa:LPDDR5_315", self.dram_lib)
        self.sc6301_lib = sc6301_symbol_text()
        self._symbols["Moexa:SC6301"] = LibSymbol("Moexa:SC6301", self.sc6301_lib)

    def uid(self, *parts) -> str:
        return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))

    def symbol(self, lib_id: str) -> LibSymbol:
        if lib_id not in self._symbols:
            self._symbols[lib_id] = load_symbol(self.share, lib_id)
        return self._symbols[lib_id]

    def next_ref(self, prefix: str) -> str:
        self._refs[prefix] = self._refs.get(prefix, 0) + 1
        width = 3 if prefix == "#PWR" else 0
        return f"{prefix}{self._refs[prefix]:0{width}d}"

    @staticmethod
    def paper_w(paper: str) -> float:
        return {"A4": 297, "A3": 420, "A2": 594, "A1": 841, "A0": 1189}[paper]

    @staticmethod
    def paper_h(paper: str) -> float:
        return {"A4": 210, "A3": 297, "A2": 420, "A1": 594, "A0": 841}[paper]


# ---------------------------------------------------------------- sheets
def slot_nets(slot: dict) -> dict:
    """Global net names a slot uses on the P1 side."""
    c = slot["ctrl"]
    return {
        "tx": [(f"{c}_TX{l}_P", f"{c}_TX{l}_N") for l in slot["lanes"]],
        "rx": [(f"{c}_RX{l}_P", f"{c}_RX{l}_N") for l in slot["lanes"]],
        "clk": (f"REFCLK{slot['clk']}_P", f"REFCLK{slot['clk']}_N"),
    }


def build_soc(d: Design, sh: Sheet):
    pins = sh.place("Moexa:CIX_P1", 160.02, 160.02, "U1", "CIX_P1", footprint="")
    by_name = {p[1]: p[0] for p in d.symbol("Moexa:CIX_P1").pins if p[5] == 1}
    used_ctrl = {s["ctrl"] for s in SLOTS}
    used_clk = {s["clk"] for s in SLOTS}

    for sig, ball in by_name.items():
        x, y, ang = pins[ball]
        m = re.fullmatch(r"(PCIE\d)_(TX|RX)(\d)_([PN])", sig)
        if m:
            ctrl = m.group(1)
            lanes_used = {l for s in SLOTS if s["ctrl"] == ctrl for l in s["lanes"]}
            if ctrl in used_ctrl and int(m.group(3)) in lanes_used:
                kind = "output" if m.group(2) == "TX" else "input"
                sh.label(x, y, sig, ang, kind)
            else:
                sh.no_connect(x, y)
            continue
        m = re.fullmatch(r"PCIE_REFCLK_([PM])_(\d)", sig)
        if m:
            k = int(m.group(2))
            if k in used_clk:
                sh.label(x, y, f"REFCLK{k}_{'P' if m.group(1) == 'P' else 'N'}_R", ang)
            else:
                sh.no_connect(x, y)
            continue
        if sig.startswith("CLK_REQ"):
            k = int(re.search(r"\d", sig).group())
            slot = next((s for s in SLOTS if s["clk"] == k), None)
            if slot:  # 1.8 V SoC side; FET level shifter on the SSD sideband sheet (O6N sheets 18, 24)
                sh.label(x, y, slot["clkreq"], ang, "bidirectional")
            else:
                sh.no_connect(x, y)
            continue
        sh.label(x, y, sig, ang)  # REXT / QR: local label to its resistor

    # Reference clock source network, as on O6N sheet 08: 33R series, 49.9R to GND.
    x0, y0 = 250.19, 50.8
    for i, k in enumerate(sorted(used_clk)):
        for j, pol in enumerate("PN"):
            x = x0 + 35.56 * j
            y = y0 + 25.4 * i
            rs = sh.place("Device:R_Small", x, y, d.next_ref("R"), "33R 1%")
            sh.label(*rs["1"][:2], f"REFCLK{k}_{pol}_R", 90)
            sh.label(*rs["2"][:2], f"REFCLK{k}_{pol}", 270, "output")
            rt = sh.place("Device:R_Small", x + 12.7, y, d.next_ref("R"), "49.9R 1%")
            sh.label(*rt["1"][:2], f"REFCLK{k}_{pol}", 90, "output")
            sh.power("power:GND", *rt["2"][:2])

    # PHY calibration resistors to GND, values as O6N sheet 04.
    for i, (sig, val) in enumerate((("PCIE0_REXT", "3.01K 1%"), ("PCIE1_REXT", "3.01K 1%"),
                                    ("PCIE2_REXT", "3.01K 1%"), ("QR_ABKBCHAR_PCIE", "453R 1%"))):
        r = sh.place("Device:R_Small", 250.19 + 25.4 * i, 170.18, d.next_ref("R"), val)
        sh.label(*r["1"][:2], sig, 90)
        sh.power("power:GND", *r["2"][:2])

    sh.text(240.03, 30.48, "Reference clocks (HCSL): 33R series + 49.9R to GND, as Orion O6N v1.11 sheet 08.\n"
            "REFCLK3 (ethernet) unused on this revision.")
    sh.text(240.03, 152.4, "PCIe PHY calibration resistors to GND (Orion O6N v1.11 sheet 04 uses 3.01K 5%;\n"
            "1% specified here for margin). PCIE3/PCIE4 lanes: ethernet sheet pending.\n"
            "CLK_REQ0-4: 1.8 V; 3.3 V slot side needs level shifting (O6N: FDV301N + RB751V40). Pending.")


def build_nvme(d: Design, sh: Sheet):
    m2 = d.symbol("Connector:Bus_M.2_Socket_M")
    origins = [(25.4, 33.02), (25.4, 149.86)]
    for slot, (bx, by) in zip(SLOTS, origins):
        nets = slot_nets(slot)
        sx, sy = bx + 160.02, by + 60.96
        pins = sh.place("Connector:Bus_M.2_Socket_M", sx, sy, slot["ref"], f"M.2 M-key {slot['name']}")
        done = set()
        for i, (txp_n) in enumerate(nets["tx"]):
            for j in range(2):
                pnum = M2_PER[i][j]
                x, y, ang = pins[pnum]
                local = f"{slot['name']}_PER{i}_{'PN'[j]}"
                sh.label(x, y, local, ang)
                # AC coupling cap on the host transmit side: P1 TX -> 220 nF -> slot PER.
                cx = bx + 7.62 + 30.48 * j
                cy = by + 12.7 * i + 12.7
                c = sh.place("Device:C_Small", cx, cy, d.next_ref("C"), "220nF 25V")
                sh.label(*c["1"][:2], txp_n[j], 90, "input")
                sh.label(*c["2"][:2], local, 270)
                done.add(pnum)
        for i, rxp_n in enumerate(nets["rx"]):
            for j in range(2):
                pnum = M2_PET[i][j]
                x, y, ang = pins[pnum]
                sh.label(x, y, rxp_n[j], ang, "output")
                done.add(pnum)
        for j in range(2):
            x, y, ang = pins[M2_REFCLK[j]]
            sh.label(x, y, nets["clk"][j], ang, "input")
            done.add(M2_REFCLK[j])
        for pnum, sig in M2_SIDEBAND.items():
            x, y, ang = pins[pnum]
            sh.label(x, y, f"{slot['name']}_{sig}", ang, "bidirectional")
            done.add(pnum)
        # Power: stacked GND and 3.3V pins share one point each.
        seen_pts = set()
        for n, name, px, py, ang, _u in m2.pins:
            pt = (round(sx + px, 3), round(sy - py, 3))
            if n in done:
                continue
            if name == "GND":
                if pt not in seen_pts:
                    sh.power("power:GND", *pt)
            elif name == "3.3V":
                if pt not in seen_pts:
                    sh.label(*pt, slot["rail"], pins[n][2], "passive")
            elif pt not in seen_pts:
                sh.no_connect(*pt)
            seen_pts.add(pt)
        sh.text(bx, by - 10.16, f"{slot['ref']} {slot['name']}: {slot['ctrl']} lanes "
                f"{','.join(map(str, slot['lanes']))} -> slot lanes 0-{len(slot['lanes']) - 1}, "
                f"REFCLK{slot['clk']}. Basis: {slot['basis']}.", size=1.524)
    # The slot rails come from regulators drawn as generic symbols (passive pins): flag them as driven.
    for i, rail in enumerate(["GND"] + [s["rail"] for s in SLOTS]):
        x, y = 30.48 + 25.4 * i, 269.24
        sh.place("power:PWR_FLAG", x, y, d.next_ref("#FLG"), "PWR_FLAG", footprint="")
        connect(sh, x, y, rail, 270)
    sh.text(30.48, 276.86,
            "Slot power: SSD0 on +3.3V_RUN, SSD1 on +3.3V_MKEY (SY6282 switch), as the O6N. PERST#, CLKREQ# and "
            "PEWAKE# go to\nthe level shifters on the SSD sideband sheet. SMBus, SUSCLK, LED, DEVSLP, PEDET unused.")


def build_memory(d: Design, sh: Sheet, phys: tuple[int, int]):
    """Two P1 PHYs and their x32 LPDDR5 packages, wired exactly as the O6N."""
    mem = read_mem_balls()
    wiring = read_dram_wiring()
    p1 = d.symbol("Moexa:CIX_P1")
    for col, phy in enumerate(phys):
        px = 30.48 + 406.4 * col
        m = f"M{phy}_"
        # P1 PHY unit.
        pins = sh.place("Moexa:CIX_P1", px + 50.8, 231.14, "U1", "CIX_P1", footprint="", unit=2 + phy)
        for n, sig, *_rest in [p for p in p1.pins if p[5] == 2 + phy]:
            x, y, ang = pins[n]
            if re.search(r"CKE\d$", sig):
                sh.no_connect(x, y)  # not used by LPDDR5; unconnected on the O6N
            elif sig.endswith("ZQ"):
                sh.label(x, y, m + "ZQ", ang)
            elif sig.endswith("RESET_L"):
                sh.label(x, y, m + "RESET_L", ang)
            else:
                sh.label(x, y, net_name(mem[sig][1]), ang)
        # DRAM signals (unit 1) and power (unit 2).
        ref = DRAM_REFS[phy]
        nets = {r["pin"]: r["net"] for r in wiring if r["package"] == DRAM_O6N_REFS[phy]}
        pins = sh.place("Moexa:LPDDR5_315", px + 215.9, 231.14, ref, DRAM_VALUE, footprint=DRAM_FOOTPRINT, unit=1,
                        fields=DRAM_FIELDS)
        dram = d.symbol("Moexa:LPDDR5_315")
        for n, pname, *_rest in [p for p in dram.pins if p[5] == 1]:
            x, y, ang = pins[n]
            if pname in nets:
                sh.label(x, y, net_name(nets[pname]), ang)
            elif pname == "RESET_N":
                sh.label(x, y, m + "RESET_R_L", ang)
            elif pname == "ZQ":
                sh.label(x, y, m + "DRAM_ZQ", ang)
            else:
                sh.no_connect(x, y)  # RFU
        pins = sh.place("Moexa:LPDDR5_315", px + 215.9, 431.8, ref, DRAM_VALUE, footprint=DRAM_FOOTPRINT, unit=2,
                        fields=DRAM_FIELDS)
        done = set()
        for n, pname, px_, py_, ang_, _u in [p for p in dram.pins if p[5] == 2]:
            x, y, ang = pins[n]
            if (x, y) in done:
                continue
            done.add((x, y))
            g = re.match(r"(VDD1|VDD2H|VDD2L|VDDQ|VSS)_\d+$", pname)
            if g and g.group(1) == "VSS":
                sh.power("power:GND", x, y)
            elif g:
                sh.label(x, y, DRAM_RAILS[g.group(1)], ang, "passive")
        # ZQ calibration and reset gating, as O6N sheets 05 and 14.
        cx, cy = px + 299.72, 182.88
        r = sh.place("Device:R_Small", cx, cy, d.next_ref("R"), "240R 1%")      # P1 ZQ to GND
        sh.label(*r["1"][:2], m + "ZQ", 90)
        sh.power("power:GND", *r["2"][:2])
        r = sh.place("Device:R_Small", cx + 15.24, cy, d.next_ref("R"), "240R 1%")  # DRAM ZQ to VDDQ
        sh.label(*r["1"][:2], m + "DRAM_ZQ", 90)
        sh.label(*r["2"][:2], DRAM_RAILS["VDDQ"], 270, "passive")
        q_ = sh.place("Transistor_FET:Q_NMOS_GSD", cx + 2.54, cy + 30.48, d.next_ref("Q"), "2SK3018")
        sh.label(*q_["1"][:2], "VDD_DDRPHY_GATE", 180, "input")
        sh.label(*q_["2"][:2], m + "RESET_L", 270)
        sh.label(*q_["3"][:2], m + "RESET_R_L", 90)
        r = sh.place("Device:R_Small", cx + 22.86, cy + 30.48, d.next_ref("R"), "1K 1%")
        sh.label(*r["1"][:2], DRAM_RAILS["VDD2H"], 90, "passive")
        sh.label(*r["2"][:2], m + "RESET_R_L", 270)
        c = sh.place("Device:C_Small", cx + 35.56, cy + 30.48, d.next_ref("C"), "10nF 50V")
        sh.label(*c["1"][:2], m + "RESET_R_L", 90)
        sh.power("power:GND", *c["2"][:2])
        sh.text(px, 152.4, f"PHY{phy}: P1 unit {2 + phy} <-> {ref} (O6N {DRAM_O6N_REFS[phy]}). "
                f"Wiring copied from Orion O6N v1.11 sheets 05 and {14 + phy // 2}, including its byte-lane order.",
                size=1.524)
        sh.text(cx - 5.08, cy - 15.24, "ZQ: P1 240R to GND; DRAM 240R to VDDQ.\n"
                "Reset: 2SK3018 isolates the DRAM reset while the PHY is unpowered,\n"
                "1K pull-up to VDD2, 10nF filter (O6N sheet 14).")
    if phys[0] == 0:
        # Rails and the reset gate come from the power sheet (pending): flag them as driven here.
        for i, rail in enumerate(sorted(set(DRAM_RAILS.values())) + ["VDD_DDRPHY_GATE"]):
            x, y = 30.48 + 50.8 * i, 543.56
            if rail == "VDD_DDRPHY_GATE":
                tp = sh.place("Connector:TestPoint", x, y, d.next_ref("TP"), "VDD_DDRPHY_GATE")
                sh.label(*tp["1"][:2], rail, 90, "output")
                continue
            sh.place("power:PWR_FLAG", x, y, d.next_ref("#FLG"), "PWR_FLAG", footprint="")
            sh.label(x, y, rail, 270, "passive")
        sh.text(30.48, 556.26, "Memory rails are made by U6 SC6301 (sheet 'Power memory rails'); PWR_FLAGs mark the "
                "inductor outputs as driven. VDD_DDRPHY_GATE comes from sequencing (O6N sheet 33, pending). "
                "64 GB = 4 x 16 GB x32 packages; part number open.",
                size=1.524)


# SC6301DFHR LPDDR5 memory PMIC, pin numbers and names as drawn on O6N v1.11
# sheet 40 (U119, read from the rendered sheet). Package footprint TBD (datasheet).
SC6301_PINS = {
    "left": [("VIN", "1", "power_in"), ("EN", "12", "input"), ("VDDQEN", "13", "input"), ("3V3", "3", "power_in"),
             ("MODE", "9", "input"), "", ("AGND", "4", "power_in"), ("PGND", "2", "power_in"),
             ("VDDQGND", "17", "power_in")],
    "right": [("SW", "10", "output"), ("BST", "11", "passive"), ("VDD2", "6", "input"), "",
              ("VDD1", "7", "power_out"), ("1V8IN", "8", "power_in"), ("PG", "5", "open_collector"), "",
              ("VDDQSW", "16", "output"), ("VDDQ", "14", "input"), ("VDDQIN", "15", "power_in")],
}
GLOBAL_SIGNALS = ("DDR_S3_PWREN", "PNB705_PG")  # to and from power sequencing (O6N sheet 33)


def sc6301_symbol_text() -> str:
    return box_symbol("SC6301", "SC6301DFHR",
                      "LPDDR5 memory PMIC (VDD2 buck, VDDQ buck, VDD1 path). Pins as drawn on the Radxa Orion O6N "
                      "schematic v1.11 sheet 40 (U119). Footprint TBD from the datasheet.",
                      [(SC6301_PINS["left"], SC6301_PINS["right"])], half_w=15.24)


def connect(sh: Sheet, x: float, y: float, net: str, angle: int):
    """Attach a pin end to a net: GND symbol, global label for rails and shared signals, else local label."""
    if net == "GND":
        sh.power("power:GND", x, y)
    elif net.startswith("+"):
        sh.label(x, y, net, angle, "passive")
    elif net in GLOBAL_SIGNALS or net == "VDD_DDRPHY_GATE" or net in sh.d.global_nets:
        sh.label(x, y, net, angle, "bidirectional")
    else:
        sh.label(x, y, net, angle)


def two_pin(d: Design, sh: Sheet, lib_id: str, x: float, y: float, prefix: str, value: str, top: str, bottom: str,
            footprint=None, dnp=False):
    """A vertical two-pin part between nets `top` (pin 1) and `bottom` (pin 2)."""
    if choice(value):
        footprint = choice(value)[1]
    p = sh.place(lib_id, x, y, d.next_ref(prefix), value, footprint=footprint, dnp=dnp,
                 fields=choice_fields(value) or None)
    connect(sh, *p["1"][:2], top, 90)
    connect(sh, *p["2"][:2], bottom, 270)


def build_power_mem(d: Design, sh: Sheet):
    """Memory rails from one SC6301, transcribed from O6N v1.11 sheet 40."""
    big = "Capacitor_SMD:C_0805_2012Metric"  # 22 uF 16 V: 0805 is our choice, not from the O6N
    u = sh.place("Moexa:SC6301", 200.66, 152.4, "U6", "SC6301DFHR", footprint="")
    nets = {"VIN": "+12V_RUN", "EN": "SC6301_PWREN", "VDDQEN": "SC6301_VDDQEN", "3V3": "SC6301_3V3",
            "MODE": "SC6301_MODE", "AGND": "GND", "PGND": "GND", "VDDQGND": "GND", "SW": "SC6301_SW",
            "BST": "SC6301_BST", "VDD2": "SC6301_VDD2_FB", "VDD1": "SC6301_VDD1", "1V8IN": "SC6301_1V8IN",
            "PG": "PNB705_PG", "VDDQSW": "SC6301_VDDQSW", "VDDQ": "SC6301_VDDQ_FB", "VDDQIN": "+3.3V_ALW"}
    for entry in SC6301_PINS["left"] + SC6301_PINS["right"]:
        if entry:
            name, number, _ = entry
            x, y, ang = u[number]
            connect(sh, x, y, nets[name], ang)
    C, R, L = "Device:C_Small", "Device:R_Small", "Device:L_Small"
    # VIN: 12 V input bank (C804-C808).
    two_pin(d, sh, C, 38.1, 50.8, "C", "100nF 25V", "+12V_RUN", "GND")
    for i in range(4):
        two_pin(d, sh, C, 50.8 + 12.7 * i, 50.8, "C", "22uF 16V", "+12V_RUN", "GND", big)
    # Enable: DDR_S3_PWREN -> 0R -> EN, 1M pull-down, 0R to VDDQEN (R177, R2902, R447).
    two_pin(d, sh, R, 38.1, 88.9, "R", "0R 1%", "DDR_S3_PWREN", "SC6301_PWREN")
    two_pin(d, sh, R, 50.8, 88.9, "R", "1M 1%", "SC6301_PWREN", "GND")
    two_pin(d, sh, R, 63.5, 88.9, "R", "0R 1%", "SC6301_PWREN", "SC6301_VDDQEN")
    # 3V3 bias: 5.1R from +3.3V_DS5, 2.2 uF (R153, C366).
    two_pin(d, sh, R, 38.1, 127.0, "R", "5.1R 1%", "+3.3V_DS5", "SC6301_3V3")
    two_pin(d, sh, C, 50.8, 127.0, "C", "2.2uF 10V", "SC6301_3V3", "GND")
    # MODE: footprint for a pull-down, not populated on the O6N (R152 NC).
    two_pin(d, sh, R, 63.5, 127.0, "R", "DNP", "SC6301_MODE", "GND", dnp=True)
    # Power good: 100K pull-up to +3.3V_ALW (R1139).
    two_pin(d, sh, R, 76.2, 127.0, "R", "100K 1%", "+3.3V_ALW", "PNB705_PG")
    # VDD2 buck (12 V in): bootstrap 220 nF, L20 1 uH 5 A, 5 x 22 uF + 100 nF, 0R feedback (C796, L20, C797-C802, R155).
    two_pin(d, sh, C, 279.4, 50.8, "C", "220nF 25V", "SC6301_BST", "SC6301_SW")
    two_pin(d, sh, L, 292.1, 50.8, "L", "1uH 5.0A", "SC6301_SW", "+SOC_VDDIO_MEM_SUS", footprint="")
    for i in range(5):
        two_pin(d, sh, C, 304.8 + 12.7 * i, 50.8, "C", "22uF 16V", "+SOC_VDDIO_MEM_SUS", "GND", big)
    two_pin(d, sh, C, 368.3, 50.8, "C", "100nF 25V", "+SOC_VDDIO_MEM_SUS", "GND")
    two_pin(d, sh, R, 381.0, 50.8, "R", "0R 1%", "+SOC_VDDIO_MEM_SUS", "SC6301_VDD2_FB")
    # VDD1: 1V8IN from +1.8V_ALW through 0R with 22 uF; VDD1 out with 2 x 22 uF, 0R to the rail (FB3, C369, C371, C373, FB4).
    two_pin(d, sh, R, 279.4, 101.6, "R", "0R 1%", "+1.8V_ALW", "SC6301_1V8IN")
    two_pin(d, sh, C, 292.1, 101.6, "C", "22uF 16V", "SC6301_1V8IN", "GND", big)
    two_pin(d, sh, C, 304.8, 101.6, "C", "22uF 16V", "SC6301_VDD1", "GND", big)
    two_pin(d, sh, C, 317.5, 101.6, "C", "22uF 16V", "SC6301_VDD1", "GND", big)
    two_pin(d, sh, R, 330.2, 101.6, "R", "0R 1%", "SC6301_VDD1", "+MEM_1.8V_SUS")
    # VDDQ buck (3.3 V in): VDDQIN 22 uF, L19 1 uH 5 A, 3 x 22 uF, 0R feedback (C795, L19, C1286, C791, C792, R154).
    two_pin(d, sh, C, 279.4, 152.4, "C", "22uF 16V", "+3.3V_ALW", "GND", big)
    two_pin(d, sh, L, 292.1, 152.4, "L", "1uH 5.0A", "SC6301_VDDQSW", "+SOC_MEMQ_SUS", footprint="")
    for i in range(3):
        two_pin(d, sh, C, 304.8 + 12.7 * i, 152.4, "C", "22uF 16V", "+SOC_MEMQ_SUS", "GND", big)
    two_pin(d, sh, R, 342.9, 152.4, "R", "0R 1%", "+SOC_MEMQ_SUS", "SC6301_VDDQ_FB")
    # Inputs from the not-yet-drawn regulators and sequencing: flag them as driven, test points on the signals.
    flags = ["+12V_RUN", "+3.3V_DS5", "+3.3V_ALW", "+1.8V_ALW", "SC6301_3V3", "SC6301_1V8IN"]
    for i, net in enumerate(flags):
        x, y = 38.1 + 30.48 * i, 228.6
        sh.place("power:PWR_FLAG", x, y, d.next_ref("#FLG"), "PWR_FLAG", footprint="")
        connect(sh, x, y, net, 270)
    for i, net in enumerate(GLOBAL_SIGNALS):
        tp = sh.place("Connector:TestPoint", 228.6 + 30.48 * i, 228.6, d.next_ref("TP"), net)
        connect(sh, *tp["1"][:2], net, 90)
    sh.text(38.1, 25.4, "LPDDR5 rails from one SC6301 (O6N v1.11 sheet 40, U119): VDD2 buck from +12V_RUN -> "
            "+SOC_VDDIO_MEM_SUS (also feeds VDD2L);\nVDDQ buck from +3.3V_ALW -> +SOC_MEMQ_SUS; VDD1 from +1.8V_ALW -> "
            "+MEM_1.8V_SUS. Values copied from the O6N; output voltages are set inside the SC6301 (datasheet).",
            size=1.524)
    sh.text(38.1, 241.3, "Pending sheets: +12V_RUN (input), +3.3V_DS5 / +3.3V_ALW / +1.8V_ALW regulators (O6N sheets 36, "
            "37, 43), and sequencing (sheet 33: DDR_S3_PWREN, PNB705_PG).\nPWR_FLAGs mark these as driven until then. "
            "Inductor footprints TBD (1 uH, 5 A rating as on the O6N).", size=1.524)


# ---------------------------------------------------------------- transcribed / data-driven sheets
POWER_DIR = BOARD / "data" / "power"
# Sheets drawn from data/power/*.json: Radxa Orion O6N power sheets recovered by tools/o6n_netlist.py, and the
# Moexa I/O: 12 V DC jack (O6N sheet 42), USB-C 1 laptop link (device), USB-C 2 spare host (decided 2026-10-30).
POWER_SHEETS = ["o6n_sheet10", "o6n_sheet11", "o6n_sheet12", "dc_input", "usb_c_data", "usb_c2_host", "soc_boot", "fan_key_led", "o6n_sheet36", "o6n_sheet37", "o6n_sheet39", "o6n_sheet41", "o6n_sheet38",
                "o6n_sheet43", "o6n_sheet33", "o6n_sheet35", "o6n_sheet34", "m2_sideband"]
# Signals that leave the drawn sheets for parts not drawn yet (SoC USB/PMIC/sleep pins, SoC-side
# +3.3V_LDO loads). KiCad warns that their labels have one pin; the tests allow exactly these.
EXTERNAL_NETS: set[str] = set()  # none left: every label reaches a second pin
# O6N parts Moexa leaves out, with the reason (design decisions, not transcription changes).
REMOVED = {
    ("o6n_sheet36", "R1218"): "0R from the TPS51285B VREG3 LDO to +3.3V_LDO, which only fed the O6N RTC "
                              "(sheet 08, not taken); VREG3 keeps its own 10 uF (C884)",
}
TWO_PIN = {"R": "Device:R_Small", "C": "Device:C_Small", "L": "Device:L_Small", "FB": "Device:FerriteBead_Small",
           "JP": "Device:R_Small", "D": "Device:D_Small"}


def read_power_sheet(name: str) -> dict:
    doc = json.loads((POWER_DIR / f"{name}.json").read_text(encoding="utf-8"))
    doc["parts"] = [p for p in doc["parts"] if (name, p["ref"]) not in REMOVED]
    return doc


def part_kind(ref: str) -> str:
    return re.match(r"[A-Z]+", ref).group(0)


# Packages fixed by the part number itself (suffix or family), no datasheet numbers involved.
# Parts whose package varies by variant (power ICs with exposed pads, ESD arrays, bulk polymer
# capacitors, inductors) wait for a part choice.
PACKAGES = {
    "FDV301N": "Package_TO_SOT_SMD:SOT-23", "SI2301CDS": "Package_TO_SOT_SMD:SOT-23",
    "SI2333CDS": "Package_TO_SOT_SMD:SOT-23", "BSH111": "Package_TO_SOT_SMD:SOT-23",
    "BZX84": "Package_TO_SOT_SMD:SOT-23", "MMST3904": "Package_TO_SOT_SMD:SOT-323_SC-70",
    "NTK3043N": "Package_TO_SOT_SMD:SOT-723", "RB751V40": "Diode_SMD:D_SOD-323",
    "SY6282": "Package_TO_SOT_SMD:TSOT-23-5",  # TSOT23-5 (Silergy SY6282 datasheet p.1)
    # Exposed pad = last pin number, on GND in our data (TI SLVSBX0 p.8, p.30; TI SBVS337A p.3, p.32)
    "TPS51285B": "Package_DFN_QFN:Texas_RUK0020B_WQFN-20-1EP_3x3mm_P0.4mm_EP1.7x1.7mm",
    "TPS74601PBDRV": "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
    # Our footprints from the datasheet land patterns (tools/gen_footprints.py; sources in each description)
    "SY83088A": "Moexa_FP:Silergy_QFN-16-1EP_2.5x2.5mm_P0.45mm_EP0.7x0.8mm",
    "JW7107S": "Moexa_FP:Joulwatt_DFN-14-1EP_2x3mm_P0.4mm_EP0.8x2.5mm",
    "ETA5060V0DBI": "Moexa_FP:ETA_DFN-8-1EP_1.2x1.6mm_P0.4mm_EP0.35x1.4mm",
    "PI4ULS3V304A": "Moexa_FP:Diodes_UQFN-12_1.7x2mm_P0.4mm",
    "FDPC5030SG": "Moexa_FP:onsemi_PQFN-8-2EP_5x6mm_P1.27mm_PowerClip56",
    "ESDL2012": "Moexa_FP:onsemi_X4DFN-2_0.6x0.3mm_P0.36mm",
    "AONR21357": "Moexa_FP:AOS_DFN-8-1EP_3x3mm_P0.65mm_DFN3x3A",
}


def package_footprint(value: str) -> str:
    return next((fp for part, fp in PACKAGES.items() if (value or "").startswith(part)), "")


VISHAY = "https://www.vishay.com/docs/"
# Parts chosen for O6N values that give only a value and a current rating (parts_selection.md, section 2).
# Each passes: datasheet saturation (20% drop) and heating (40 C rise) current >= the O6N rating.
# value (upper case) -> (part, KiCad footprint, datasheet, polarized)
CHOICES = {
    "0.15UH 38A": ("Vishay IHLP-5050FD-01 0.15uH", "Inductor_SMD:L_Vishay_IHLP-5050",
                   VISHAY + "34123/ihlp5050fd-01.pdf", False),        # 55 A heat, 118 A sat
    "0.22UH 9A": ("Vishay IHLP-2020CZ-01 0.22uH", "Inductor_SMD:L_Vishay_IHLP-2020",
                  VISHAY + "34280/ihlp-2020cz-01.pdf", False),        # 15.5 A heat, 21 A sat
    "0.68UH 7.4A": ("Vishay IHLP-2020CZ-01 0.68uH", "Inductor_SMD:L_Vishay_IHLP-2020",
                    VISHAY + "34280/ihlp-2020cz-01.pdf", False),      # 10.2 A heat, 13.5 A sat
    "0.47UH 19.7A": ("Vishay IHLP-3232DZ-01 0.47uH", "Inductor_SMD:L_Vishay_IHLP-3232",
                     VISHAY + "34316/ihlp3232dz-01.pdf", False),      # 25 A heat, 31.5 A sat
    # 2020CZ rather than 1616BZ: the SY83088A current limit (8 A or more) is far above the O6N's 4.1 A
    "470NH 4.1A": ("Vishay IHLP-2020CZ-01 0.47uH", "Inductor_SMD:L_Vishay_IHLP-2020",
                   VISHAY + "34280/ihlp-2020cz-01.pdf", False),       # 12.2 A heat, 16 A sat
    "1UH 12A": ("Vishay IHLP-3232DZ-01 1.0uH", "Inductor_SMD:L_Vishay_IHLP-3232",
                VISHAY + "34316/ihlp3232dz-01.pdf", False),           # 18 A heat, 24 A sat
    "2.2UH 10A": ("Vishay IHLP-4040DZ-01 2.2uH", "Inductor_SMD:L_Vishay_IHLP-4040",
                  VISHAY + "34193/ihlp-4040dz-01.pdf", False),        # 12 A heat, 25.6 A sat
    "1UH 5.0A": ("Vishay IHLP-2020CZ-01 1.0uH", "Inductor_SMD:L_Vishay_IHLP-2020",
                 VISHAY + "34280/ihlp-2020cz-01.pdf", False),         # 9.2 A heat, 12 A sat
    "330UF 2.5V": ("Panasonic 2R5TPE330M9", "Capacitor_Tantalum_SMD:CP_EIA-7343-20_Kemet-V",
                   "https://na.industrial.panasonic.com/products/capacitors/polymer-capacitors/lineup/"
                   "poscap-tantalum-polymer/series/13064/model/13085", True),   # 9 mOhm max ESR
    "220UF 6.3V": ("Panasonic 6TPE220MI", "Capacitor_Tantalum_SMD:CP_EIA-7343-20_Kemet-V",
                   "https://na.industrial.panasonic.com/products/capacitors/polymer-capacitors/lineup/"
                   "poscap-tantalum-polymer/series/13064/model/13133", True),
    "47UF 6.3V": ("Samsung CL21A476MQYNNN", "Capacitor_SMD:C_0805_2012Metric",
                  "https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL21A476MQYNNN", False),
    "47UF 6.3V(NC)": ("Samsung CL21A476MQYNNN", "Capacitor_SMD:C_0805_2012Metric",
                      "https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL21A476MQYNNN", False),
    # 60 R at 100 MHz +-25 %, 5.1 A rated (40 K rise), 15 mOhm max, 0603 (Wurth datasheet; the O6N asks 2 A)
    "60R 2A": ("Wurth 74279228600 (WE-MPSB)", "Inductor_SMD:L_0603_1608Metric",
               "https://www.we-online.com/components/products/datasheet/74279228600.pdf", False),
    # pads 1, 3 = crystal, 2, 4 = GND as the KiCad footprint; order code from the ABM8 ordering table
    "24MHZ_15PF_10PPM": ("Abracon ABM8-24.000MHZ-15-B1U-T", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                         "https://abracon.com/Resonators/abm8.pdf", False),
}


def unfitted(value: str) -> bool:
    """O6N marks a part not fitted as "NC", "NC/10K", "22NF(NC)" or "BSH111_215/NC": pads stay, part not bought."""
    return bool(re.search(r"(^|[/(])NC($|[/)])", (value or "").upper()))


def choice(value: str):
    return CHOICES.get((value or "").upper())


def choice_fields(value: str) -> dict:
    c = choice(value)
    return {"MPN": c[0], "Choice_Source": c[2]} if c else {}


def cap_footprint(value: str) -> str:
    """Our default package by capacitance (not from the O6N): <1 uF 0402, 1-22 uF 0805, larger TBD."""
    v = value.upper()
    if v == "NC":  # unfitted on the O6N, value not printed: our assumption, the smallest common case
        return "Capacitor_SMD:C_0402_1005Metric"
    m = re.match(r"(?:NC/)?([\d.]+)\s*(P|N|U)F", v)  # "NC/1NF": unfitted, footprint for 1 nF
    if not m or "POLYMER" in v:
        return ""
    farads = float(m.group(1)) * {"P": 1e-12, "N": 1e-9, "U": 1e-6}[m.group(2)]
    if farads < 1e-6:
        return "Capacitor_SMD:C_0402_1005Metric"
    return "Capacitor_SMD:C_0805_2012Metric" if farads <= 22e-6 else ""


def generic_symbol(d: Design, part: dict) -> str:
    """A box symbol for an IC or transistor, pins in number order, all passive (types not transcribed)."""
    pins = sorted(part["pins"], key=lambda p: natural(p["number"] or ""))
    sig = "|".join(f"{p['number']}:{p['name']}" for p in pins)
    base = re.sub(r"[^A-Za-z0-9_]", "_", part["value"] or part["ref"])[:40] or "PART"
    name = f"X_{base}"
    while name in d.generic and d.generic[name][0] != sig:
        name += "_b"
    if name not in d.generic:
        entries = [(p["name"] or p["number"], p["number"], "passive") for p in pins]
        half = (len(entries) + 1) // 2
        text = box_symbol(name, part["value"] or name,
                          f"Transcribed from the Radxa Orion O6N schematic v1.11 ({part['ref']}); pin types not transcribed.",
                          [(entries[:half], entries[half:])],
                          half_w=max(15.24, 2.54 * round((max(len(e[0]) for e in entries) * 1.0 + 8) / 2.54)))
        d.generic[name] = (sig, text)
        d._symbols[f"Moexa:{name}"] = LibSymbol(f"Moexa:{name}", text)
    return f"Moexa:{name}"


NET_ALIAS: dict[str, str] = {}  # every name of a multi-name net -> one canonical name (built in generate)
# Design choice (not from the O6N schematic, which draws them as separately named power symbols): the SoC's
# analog grounds VSSA0-6_GND join the main ground. To confirm with the CIX P1 hardware design guide.
GROUND_ALIASES = {f"VSSA{i}_GND": "GND" for i in range(7)}


def build_aliases(docs: list[dict]) -> None:
    """A net drawn with two names (a rail with two power symbols, "+1.8V_RUN||VDDA_PLL") is one net:
    union all its names and map each to one name, a "+" rail if it has one."""
    parent: dict[str, str] = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for doc in docs:
        for p in doc["parts"]:
            for pin in p["pins"]:
                names = pin["net"].split("||") if not re.fullmatch(r"N\d{3}", pin["net"]) else []
                for a in names[1:]:
                    parent[find(a)] = find(names[0])
    for a, g in GROUND_ALIASES.items():
        parent[find(a)] = find(g)
    groups: dict[str, list[str]] = {}
    for a in list(parent):
        groups.setdefault(find(a), []).append(a)
    NET_ALIAS.clear()
    for members in groups.values():
        rails = sorted(m for m in members if m.startswith("+"))
        if len(rails) > 1:  # two different rails joined would be an extraction error
            raise ValueError(f"net with two rails: {members}")
        canon = "GND" if "GND" in members else min(members, key=lambda m: (not m.startswith("+"), len(m), m))
        for m in members:
            NET_ALIAS[m] = canon


def power_net(sheet_key: str, net: str) -> str:
    """Anonymous nets stay local to their sheet; named ones go through the alias map."""
    if re.fullmatch(r"N\d{3}", net):
        return f"{sheet_key}_{net}"
    first = net.split("||")[0]
    # "/" is KiCad's sheet-path separator: O6N labels such as SOC_I2C3_SCL/I3C1_SCL become SOC_I2C3_SCL_I3C1_SCL
    return NET_ALIAS.get(first, first).replace(" ", "_").replace("/", "_")


def build_transcribed(d: Design, sh: Sheet, doc: dict, key: str) -> float:
    """Draw a data-driven sheet; return the lowest y used (mm), so the caller can check it fits the paper."""
    parts = doc["parts"]
    # An unnamed net on a single pin is an unconnected pin (marked X on the source sheet).
    counts: dict[str, int] = {}
    for p in parts:
        for pin in p["pins"]:
            counts[pin["net"]] = counts.get(pin["net"], 0) + 1
    for p in parts:
        for pin in p["pins"]:
            if re.fullmatch(r"N\d{3}", pin["net"]) and counts[pin["net"]] == 1:
                pin["net"] = "NC"
    big = [p for p in parts if p.get("lib") is None and not (part_kind(p["ref"]) in TWO_PIN and len(p["pins"]) == 2)
           and part_kind(p["ref"]) != "TP"]
    small = [p for p in parts if p not in big]
    x, y_top = 38.1, 50.8
    row_h = 0.0
    # ICs, transistors and connectors along the top.
    soc_units = {src: 6 + i for i, (sheet, src) in enumerate(SOC_POWER_UNITS)}  # SoC units by source reference
    for p in big + [p for p in small if p.get("lib") and p.get("lib") != "Connector:TestPoint"]:
        unit = soc_units.get(p["ref"], 1)
        lib = "Moexa:CIX_P1" if p["ref"] in soc_units else (p.get("lib") or generic_symbol(d, p))
        sym = d.symbol(lib)
        ys = [q[3] for q in sym.pins if q[5] in (0, unit)] or [0]
        xs = [q[2] for q in sym.pins if q[5] in (0, unit)] or [0]
        h = max(ys) - min(ys) + 10.16
        w = max(xs) - min(xs) + 76.2
        if x + w > d.paper_w(sh.paper) - 30:
            x, y_top = 38.1, y_top + row_h + 25.4
            row_h = 0.0
        cy = y_top + max(ys) + 5.08
        cx = x + w / 2
        cx, cy = round(cx / 2.54) * 2.54, round(cy / 2.54) * 2.54
        fp = p.get("footprint") or package_footprint(p["value"]) or (choice(p["value"]) or ("", ""))[1]
        if p["ref"] in soc_units:  # the SoC itself: a unit of U1
            pins = sh.place(lib, cx, cy, "U1", "CIX_P1", footprint="", unit=unit)
        else:
            prefix = {"QB": "Q", "SW": "U"}.get(part_kind(p["ref"]), part_kind(p["ref"]))  # keep the part's kind
            # O6N "L" parts drawn as a resistor (0R link) or a bead: name them by what they are
            prefix = {"Device:R_Small": "R", "Device:FerriteBead_Small": "FB"}.get(p.get("lib"), prefix)
            pins = sh.place(lib, cx, cy, d.next_ref(prefix), p["value"], footprint=fp, dnp=unfitted(p["value"]),
                            fields={"Source_Ref": p["ref"], **choice_fields(p["value"])})
        for q in p["pins"]:
            if q["number"] in pins:
                px, py, ang = pins[q["number"]]
                net = power_net(key, q["net"])
                if net == "NC":
                    sh.no_connect(px, py)
                else:
                    connect(sh, px, py, net, ang)
        x += w
        row_h = max(row_h, h)
    # Two-pin parts and test points in a grid below.
    y0 = y_top + row_h + 38.1
    cols = int((d.paper_w(sh.paper) - 60) // 15.24)
    for i, p in enumerate([p for p in small if not p.get("lib") or p.get("lib") == "Connector:TestPoint"]):
        r, c = divmod(i, cols)
        px, py = 38.1 + 15.24 * c, y0 + 55.88 * r
        kind = part_kind(p["ref"])
        if kind == "TP" or p.get("lib") == "Connector:TestPoint":
            if len(p["pins"]) != 1:  # stacked test points the extractor merged: split them in the data first
                raise ValueError(f"{doc['title']}: test point {p['ref']} has {len(p['pins'])} pins")
            tp = sh.place("Connector:TestPoint", px, py, d.next_ref("TP"), p["value"] or p["pins"][0]["net"],
                          fields={"Source_Ref": p["ref"]})
            connect(sh, *tp["1"][:2], power_net(key, p["pins"][0]["net"]), 90)
            continue
        lib = p.get("lib") or TWO_PIN[kind]
        nets = [power_net(key, q["net"]) for q in p["pins"]]
        numbers = ["1", "2"]
        if kind == "D":  # cathode K = pin 1, anode A = pin 2 of Device:D_Small
            numbers = ["1" if q["number"] == "K" else "2" for q in p["pins"]]
        fp = p.get("footprint")
        if fp is None:
            fp = cap_footprint(p["value"]) if kind == "C" else \
                "Resistor_SMD:R_0402_1005Metric" if kind in ("R", "JP", "FB") else ""
        fp = fp or package_footprint(p["value"])  # also when the data leaves it empty
        if choice(p["value"]):
            fp = choice(p["value"])[1]
            if choice(p["value"])[3]:  # polarized: + (pin 1) on the rail, - on ground
                lib = "Device:C_Polarized_Small"
                if nets[0] == "GND":
                    nets = nets[::-1]
        value = p["value"] or ("SHORT_PIN" if kind == "JP" else "?")
        prefix = {"JP": "R", "FB": "FB"}.get(kind, kind)
        pins = sh.place(lib, px, py, d.next_ref(prefix), value, footprint=fp, dnp=unfitted(p["value"]),
                        fields={"Source_Ref": p["ref"], **choice_fields(p["value"])})
        for num_, net in zip(numbers, nets):
            qx, qy, ang = pins[num_]
            if net == "NC":
                sh.no_connect(qx, qy)
            else:
                connect(sh, qx, qy, net, ang)
    sh.text(38.1, 25.4, f"{doc['title']}. Source: {doc['source']}.\nMethod: {doc['method']}. "
            "Source_Ref on each part is its reference on the source schematic.", size=1.524)
    n_small = len([p for p in small if not p.get("lib") or p.get("lib") == "Connector:TestPoint"])
    return max(y_top + row_h, y0 + 55.88 * ((n_small + cols - 1) // cols) - 25.4 if n_small else 0)


def build_root(d: Design, sh: Sheet, subs: list[Sheet]) -> str:
    lines = ["Moexa Board v2.0 - lane plan (CIX P1: PCIE0 x8, PCIE1 x4, PCIE2 x2, PCIE3 x1, PCIE4 x1 = 16 lanes)", ""]
    for s in SLOTS:
        lines.append(f"{s['ref']} {s['name']}: {s['ctrl']} x{len(s['lanes'])} (lanes {s['lanes'][0]}-{s['lanes'][-1]}), "
                     f"REFCLK{s['clk']} - {s['basis']}")
    lines += ["PCIE3 x1: 2.5 GbE (sheet pending).  Unused: PCIE0 lanes 4-7, PCIE2 x2, PCIE4 x1.", "",
              "Memory: 4 x32 LPDDR5 packages (U2-U5), 128-bit, one per P1 PHY; 64 GB = 4 x 16 GB (part TBD).", "",
              "Source of ball numbers and memory wiring: Radxa Orion O6N schematic v1.11 (public),",
              "sheets 04, 05, 08, 14, 15; Moexa_Board/data/*.csv.", "",
              "Power: 12 V DC jack -> soft-start P-FET -> +12V_RUN, then the O6N power tree",
              "(sheets 33-41, 43) recovered from its PDF; memory rails drawn by hand (sheet 40).", "",
              "Open before layout: P1 and LPDDR5 package footprints, DRAM part number, inductor and",
              "IC footprints, routing rules and stack-up."]
    sh.text(25.4, 25.4, "\n".join(lines), size=1.524)
    extra = []
    for i, sub in enumerate(subs):
        row, col = divmod(i, int((d.paper_w(sh.paper) - 25.4) // 76.2))
        x, y, w, h = 25.4 + 76.2 * col, 120.65 + 50.8 * row, 63.5, 38.1
        extra.append(
            f"(sheet (at {num(x)} {num(y)}) (size {num(w)} {num(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) "
            f"(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid {q(sub.sheet_uuid)})\n"
            f"  (property \"Sheetname\" {q(sub.title)} (at {num(x)} {num(y - 0.7)} 0) "
            f"(effects (font (size 1.27 1.27)) (justify left bottom)))\n"
            f"  (property \"Sheetfile\" {q(sub.filename)} (at {num(x)} {num(y + h + 0.6)} 0) "
            f"(effects (font (size 1.27 1.27)) (justify left top)))\n"
            f"  (instances (project {q(PROJECT)} (path {q('/' + sh.uuid)} (page {q(str(i + 2))})))))")
    extra.append("(sheet_instances (path \"/\" (page \"1\")))")
    return sh.render("\n".join(extra))


def generate(share: Path = DEFAULT_SHARE, out: Path = OUT) -> list[Path]:
    d = Design(share, read_balls())
    root = Sheet(d, f"{PROJECT}.kicad_sch", "Moexa Board v2", "A2", "/")
    soc = Sheet(d, "soc_pcie.kicad_sch", "SoC PCIe", "A3", f"/{root.uuid}/{d.uid('sheet', 'soc')}")
    nvme = Sheet(d, "nvme.kicad_sch", "NVMe x2", "A3", f"/{root.uuid}/{d.uid('sheet', 'nvme')}")
    mem_a = Sheet(d, "memory_a.kicad_sch", "Memory PHY0-1", "A1", f"/{root.uuid}/{d.uid('sheet', 'memory_a')}")
    mem_b = Sheet(d, "memory_b.kicad_sch", "Memory PHY2-3", "A1", f"/{root.uuid}/{d.uid('sheet', 'memory_b')}")
    build_soc(d, soc)
    build_nvme(d, nvme)
    build_memory(d, mem_a, (0, 1))
    build_memory(d, mem_b, (2, 3))
    pwr_mem = Sheet(d, "power_mem.kicad_sch", "Power memory rails", "A3", f"/{root.uuid}/{d.uid('sheet', 'power_mem')}")
    build_power_mem(d, pwr_mem)
    subs = [(soc, "soc"), (nvme, "nvme"), (mem_a, "memory_a"), (mem_b, "memory_b"), (pwr_mem, "power_mem")]
    docs = [read_power_sheet(name) for name in POWER_SHEETS]
    for name, doc in zip(POWER_SHEETS, docs):
        doc["name"] = name
    build_aliases(docs)
    for doc in docs:  # named nets are shared between sheets; anonymous ones stay local
        for p in doc["parts"]:
            for pin in p["pins"]:
                net = power_net("", pin["net"])
                if not re.fullmatch(r"_N\d{3}|NC|GND", net) and not net.startswith("+"):
                    d.global_nets.add(net)
    # References fixed by hand above (U1 P1, U2-U5 DRAM, U6 SC6301, J1-J2 slots): continue after them.
    d._refs["U"] = max(d._refs.get("U", 0), 6)
    d._refs["J"] = max(d._refs.get("J", 0), 2)
    for name, doc in zip(POWER_SHEETS, docs):
        first = "A2" if len(doc["parts"]) <= 60 else "A1" if len(doc["parts"]) <= 140 else "A0"
        papers = ["A2", "A1", "A0"]
        for paper in papers[papers.index(first):]:  # the next size up when the drawing runs off the page
            refs = dict(d._refs)
            sh = Sheet(d, f"pwr_{name}.kicad_sch", f"Power: {doc['title']}", paper,
                       f"/{root.uuid}/{d.uid('sheet', name)}")
            bottom = build_transcribed(d, sh, doc, f"S{doc['sheet']}" if isinstance(doc["sheet"], int) else "IN")
            if bottom <= d.paper_h(paper) - 45:  # clear of the title block
                break
            d._refs = refs
        else:
            raise ValueError(f"{name}: does not fit on A0")
        subs.append((sh, name))
    # The sheet symbol UUID is the last element of each child's instance path.
    for sub, key in subs:
        sub.sheet_uuid = d.uid("sheet", key)
    root_text = build_root(d, root, [s for s, _ in subs])
    files = {
        f"{PROJECT}.kicad_sch": root_text,
        **{sub.filename: sub.render() for sub, _ in subs},
        "moexa.kicad_sym": "(kicad_symbol_lib (version 20241209) (generator \"moexa_gen_kicad\") (generator_version \"10.0\")\n"
                           f"{d.p1_lib}\n{d.dram_lib}\n{d.sc6301_lib}\n"
                           + "\n".join(t for _, t in d.generic.values()) + "\n)\n",
        "sym-lib-table": "(sym_lib_table\n  (version 7)\n  (lib (name \"Moexa\") (type \"KiCad\") (uri \"${KIPRJMOD}/moexa.kicad_sym\") (options \"\") (descr \"P8S Moexa board symbols\"))\n)\n",
        # Our footprints (tools/gen_footprints.py) live in kicad/moexa.pretty; a build elsewhere points back there.
        "fp-lib-table": "(fp_lib_table\n  (version 7)\n  (lib (name \"Moexa_FP\") (type \"KiCad\") (uri \""
                        + ("${KIPRJMOD}/moexa.pretty" if Path(out).resolve() == OUT.resolve()
                           else (OUT / "moexa.pretty").resolve().as_posix())
                        + "\") (options \"\") (descr \"Moexa custom footprints, generated by tools/gen_footprints.py\"))\n)\n",
        f"{PROJECT}.kicad_pro": json.dumps({"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3},
                                           "board": {"design_settings": {"rules": BOARD_RULES}},
                                           "net_settings": {"classes": [dict(NETCLASS_DEFAULT)]},
                                           "sheets": [[root.uuid, "Root"]] + [[s.uuid, s.title] for s, _ in subs]},
                                          indent=2) + "\n",
    }
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in files.items():
        p = out / name
        p.write_bytes(content.encode("utf-8"))
        written.append(p)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kicad-share", type=Path, default=DEFAULT_SHARE)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    for p in generate(args.kicad_share, args.out):
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
