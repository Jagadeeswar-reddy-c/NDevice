"""Generate the Moexa Board v2 KiCad schematic (ADR 0016).

Writes Moexa_Board/kicad/: a project file, a symbol library with the CIX P1
PCIe interface, and a hierarchical schematic:

    moexa_board.kicad_sch   root: lane plan, notes, sheet symbols
    soc_pcie.kicad_sch      CIX P1 PCIe unit, reference clocks, REXT resistors
    nvme.kicad_sch          four M.2 M-key slots with AC-coupling and decoupling

The P1 ball numbers come from data/cix_p1_pcie_balls.csv, read from the public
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
PROJECT = "moexa_board"
DEFAULT_SHARE = Path("C:/Program Files/KiCad/10.0/share/kicad")
NS = uuid.UUID("6f1c2b1e-5a8e-4c1e-9d55-6d6f65786101")

# Lane plan. ctrl/lanes are P1 PCIe controllers and lanes; clk is the P1
# reference clock output used for the slot. "basis" says why we believe it works.
SLOTS = [
    dict(ref="J1", name="SSD0", ctrl="PCIE1", lanes=[0, 1, 2, 3], clk=1,
         basis="as Orion O6N M.2 NVMe slot (PCIE1 x4)"),
    dict(ref="J2", name="SSD1", ctrl="PCIE0", lanes=[0, 1, 2, 3], clk=0,
         basis="as Orion O6N M-key slot (PCIE0 lanes 0-3)"),
    dict(ref="J3", name="SSD2", ctrl="PCIE0", lanes=[4, 5, 6, 7], clk=4,
         basis="ASSUMPTION: PCIE0 x8 splits into x4+x4; unused on O6N; confirm in CIX P1 TRM"),
    dict(ref="J4", name="SSD3", ctrl="PCIE2", lanes=[0, 1], clk=2,
         basis="PCIE2 x2 (O6N Wi-Fi port); half the bandwidth of x4"),
]
# P1 interfaces not used on this revision (ethernet sheet pending).
UNUSED_CTRL = ("PCIE3", "PCIE4")
UNUSED_CLK = (3,)

# M.2 Socket 3 key M pin numbers (KiCad Connector:Bus_M.2_Socket_M).
M2_PER = {0: ("43", "41"), 1: ("31", "29"), 2: ("19", "17"), 3: ("7", "5")}  # (p, n)
M2_PET = {0: ("49", "47"), 1: ("37", "35"), 2: ("25", "23"), 3: ("13", "11")}
M2_REFCLK = ("55", "53")

FOOTPRINTS = {
    "Connector:Bus_M.2_Socket_M": "Connector_PCBEdge:TE_M.2_M_2x38-1MP_P0.5mm",
    "Device:C_Small": "Capacitor_SMD:C_0402_1005Metric",
    "Device:R_Small": "Resistor_SMD:R_0402_1005Metric",
}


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
        self.pins = []  # (number, name, x, y, angle)
        for m in re.finditer(r"\(pin \w+ \w+", text):
            p = block(text, m.start())
            at = re.search(r"\(at ([-\d.]+) ([-\d.]+) (\d+)\)", p)
            pname = re.search(r'\(name "([^"]*)"', p).group(1)
            pnum = re.search(r'\(number "([^"]*)"', p).group(1)
            self.pins.append((pnum, pname, float(at.group(1)), float(at.group(2)), int(at.group(3))))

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


def p1_symbol_text(balls: dict) -> str:
    """Symbol for the P1 PCIe unit, pins named by signal and numbered by ball."""
    left, right = p1_pin_order(balls)
    rows = max(len(left), len(right))
    half_h = (rows + 1) * 2.54 / 2
    top = round(half_h / 2.54) * 2.54
    pins = []
    for side, names in ((-1, left), (1, right)):
        for i, name in enumerate(names):
            if not name:
                continue
            ball, kind = balls[name]
            x = side * 25.4
            y = top - 2.54 * (i + 1)
            pins.append(
                f"(pin {kind} line (at {num(x)} {num(y)} {0 if side < 0 else 180}) (length 2.54) "
                f"(name {q(name)} {FONT}) (number {q(ball)} {FONT}))")
    name = "CIX_P1_PCIe"
    return (
        f"(symbol {q(name)} (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        f"  (property \"Reference\" \"U\" (at 0 {num(top + 2.54)} 0) {FONT})\n"
        f"  (property \"Value\" \"CIX_P1_PCIe\" (at 0 {num(-top - 2.54)} 0) {FONT})\n"
        f"  (property \"Footprint\" \"\" (at 0 0 0) {FONT_HIDE})\n"
        f"  (property \"Datasheet\" \"https://dl.radxa.com/orion/o6n/docs/hw/radxa_orion_o6n_schematic_v1.11.pdf\" (at 0 0 0) {FONT_HIDE})\n"
        f"  (property \"Description\" \"CIX P1 (CD8180) PCIe unit; balls from Radxa Orion O6N schematic v1.11 sheets 04 and 08. Package footprint not public: TBD.\" (at 0 0 0) {FONT_HIDE})\n"
        f"  (symbol \"{name}_0_1\" (rectangle (start -22.86 {num(top)}) (end 22.86 {num(-top)}) "
        f"(stroke (width 0.254) (type default)) (fill (type background))))\n"
        f"  (symbol \"{name}_1_1\"\n    " + "\n    ".join(pins) + "))")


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

    def place(self, lib_id, x, y, ref, value, footprint=None):
        """Place a symbol (rotation 0); return {pin number: (x, y, label angle)}."""
        sym = self.d.symbol(lib_id)
        self.used[lib_id] = sym
        footprint = footprint if footprint is not None else FOOTPRINTS.get(lib_id, "")
        hide_ref = ref.startswith("#")
        uid = self.uid("sym", ref)
        # Reference and value beside small parts, above and below large ones.
        (rx, ry), (vx, vy), just = (x + 2.54, y - 1.27), (x + 2.54, y + 1.27), " (justify left)"
        if len(sym.pins) > 10:
            ys = [p[3] for p in sym.pins]
            (rx, ry), (vx, vy), just = (x, y - max(ys) - 5.08), (x, y - min(ys) + 5.08), ""
        pins = "".join(f"(pin {q(n)} (uuid {q(self.uid('pin', ref, n))}))"
                       for n in sorted({p[0] for p in sym.pins}))
        self.items.append(
            f"(symbol (lib_id {q(lib_id)}) (at {num(x)} {num(y)} 0) (unit 1) (exclude_from_sim no) "
            f"(in_bom {'no' if hide_ref else 'yes'}) (on_board {'no' if hide_ref else 'yes'}) (dnp no) (uuid {q(uid)})\n"
            f"  (property \"Reference\" {q(ref)} (at {num(rx)} {num(ry)} 0) "
            f"(effects (font (size 1.27 1.27)){just}{' (hide yes)' if hide_ref else ''}))\n"
            f"  (property \"Value\" {q(value)} (at {num(vx)} {num(vy)} 0) "
            f"(effects (font (size 1.27 1.27)){just}))\n"
            f"  (property \"Footprint\" {q(footprint)} (at {num(x)} {num(y)} 0) {FONT_HIDE})\n"
            f"  (property \"Datasheet\" \"\" (at {num(x)} {num(y)} 0) {FONT_HIDE})\n"
            f"  {pins}\n"
            f"  (instances (project {q(PROJECT)} (path {q(self.path)} (reference {q(ref)}) (unit 1)))))")
        out = {}
        away = {0: 180, 180: 0, 90: 270, 270: 90}  # pin direction -> label direction
        for n, _, px, py, ang in sym.pins:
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
        self.p1_lib = p1_symbol_text(balls)
        self._symbols["Moexa:CIX_P1_PCIe"] = LibSymbol("Moexa:CIX_P1_PCIe", self.p1_lib)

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
    pins = sh.place("Moexa:CIX_P1_PCIe", 160.02, 160.02, "U1", "CIX_P1_PCIe", footprint="")
    by_name = {p[1]: p[0] for p in d.symbol("Moexa:CIX_P1_PCIe").pins}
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
            sh.no_connect(x, y)  # 1.8 V SoC side; level shifter sheet pending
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
    origins = [(30.48, 45.72), (325.12, 45.72), (30.48, 240.03), (325.12, 240.03)]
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
        # Power: stacked GND and 3.3V pins share one point each.
        seen_pts = set()
        for n, name, px, py, ang in m2.pins:
            pt = (round(sx + px, 3), round(sy - py, 3))
            if n in done:
                continue
            if name == "GND":
                if pt not in seen_pts:
                    sh.power("power:GND", *pt)
            elif name == "3.3V":
                if pt not in seen_pts:
                    sh.power("power:+3V3", *pt)
            elif pt not in seen_pts:
                sh.no_connect(*pt)
            seen_pts.add(pt)
        # Bulk and high-frequency decoupling per slot.
        for k, val in enumerate(("22uF 10V", "22uF 10V", "100nF 16V")):
            c = sh.place("Device:C_Small", bx + 213.36 + 12.7 * k, by + 12.7, d.next_ref("C"), val,
                         footprint="Capacitor_SMD:C_0805_2012Metric" if "uF" in val else None)
            sh.power("power:+3V3", *c["1"][:2])
            sh.power("power:GND", *c["2"][:2])
        sh.text(bx, by - 10.16, f"{slot['ref']} {slot['name']}: {slot['ctrl']} lanes "
                f"{','.join(map(str, slot['lanes']))} -> slot lanes 0-{len(slot['lanes']) - 1}, "
                f"REFCLK{slot['clk']}. Basis: {slot['basis']}.", size=1.524)
    # The power sheet (USB-C PD input, regulators) is pending; flag the rails as driven.
    for i, rail in enumerate(("power:+3V3", "power:GND")):
        x, y = 30.48 + 25.4 * i, 383.54
        sh.power(rail, x, y)
        sh.place("power:PWR_FLAG", x, y, d.next_ref("#FLG"), "PWR_FLAG", footprint="")
    sh.text(30.48, 400.05,
            "Not connected on this revision (marked X): PERST#, CLKREQ#, PEWAKE# need 1.8 V <-> 3.3 V level shifting "
            "and GPIO assignment;\nSMBus, SUSCLK, LED, DEVSLP, PEDET unused. 3.3 V rail sizing: up to 4 SSDs x ~2.5 A "
            "peak (target, check SSD datasheets).")


def build_root(d: Design, sh: Sheet, subs: list[Sheet]) -> str:
    lines = ["Moexa Board v2.0 - lane plan (CIX P1: PCIE0 x8, PCIE1 x4, PCIE2 x2, PCIE3 x1, PCIE4 x1 = 16 lanes)", ""]
    for s in SLOTS:
        lines.append(f"{s['ref']} {s['name']}: {s['ctrl']} x{len(s['lanes'])} (lanes {s['lanes'][0]}-{s['lanes'][-1]}), "
                     f"REFCLK{s['clk']} - {s['basis']}")
    lines += ["PCIE3 x1: 2.5 GbE (sheet pending).  PCIE4 x1: unused (its REFCLK4 feeds J3).", "",
              "Source of P1 ball numbers: Radxa Orion O6N schematic v1.11 (public), sheets 04 and 08;",
              "Moexa_Board/data/cix_p1_pcie_balls.csv.", "",
              "Open before layout: CIX P1 TRM (bifurcation, refclk mapping), package footprint, LPDDR5,",
              "power tree (USB-C PD in), sideband level shifting, USB-C device port, ethernet, debug UART."]
    sh.text(25.4, 25.4, "\n".join(lines), size=1.524)
    extra = []
    for i, sub in enumerate(subs):
        x, y, w, h = 50.8 + 101.6 * i, 120.65, 76.2, 38.1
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
    root = Sheet(d, f"{PROJECT}.kicad_sch", "Moexa Board v2", "A3", "/")
    soc = Sheet(d, "soc_pcie.kicad_sch", "SoC PCIe", "A3", f"/{root.uuid}/{d.uid('sheet', 'soc')}")
    nvme = Sheet(d, "nvme.kicad_sch", "NVMe x4", "A2", f"/{root.uuid}/{d.uid('sheet', 'nvme')}")
    build_soc(d, soc)
    build_nvme(d, nvme)
    # The sheet symbol UUID is the last element of each child's instance path.
    soc.sheet_uuid, nvme.sheet_uuid = d.uid("sheet", "soc"), d.uid("sheet", "nvme")
    root_text = build_root(d, root, [soc, nvme])
    files = {
        f"{PROJECT}.kicad_sch": root_text,
        "soc_pcie.kicad_sch": soc.render(),
        "nvme.kicad_sch": nvme.render(),
        "moexa.kicad_sym": f"(kicad_symbol_lib (version 20241209) (generator \"moexa_gen_kicad\") (generator_version \"10.0\")\n{d.p1_lib}\n)\n",
        "sym-lib-table": "(sym_lib_table\n  (version 7)\n  (lib (name \"Moexa\") (type \"KiCad\") (uri \"${KIPRJMOD}/moexa.kicad_sym\") (options \"\") (descr \"P8S Moexa board symbols\"))\n)\n",
        f"{PROJECT}.kicad_pro": json.dumps({"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3},
                                           "sheets": [[root.uuid, "Root"], [soc.uuid, "SoC PCIe"], [nvme.uuid, "NVMe x4"]]},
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
