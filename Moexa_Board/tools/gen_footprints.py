"""Custom footprints for Moexa Board v2, drawn from the manufacturers' recommended land patterns.

Every dimension below is a printed value from the datasheet page named in the footprint's description.
Coordinates are KiCad's (mm, y down, origin at the package centre, top view). Writes kicad/moexa.pretty/.

    python Moexa_Board/tools/gen_footprints.py
"""
from __future__ import annotations

import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "kicad" / "moexa.pretty"
LIB = "Moexa_FP"
NS = uuid.UUID("6f1c2d3e-5a4b-4c3d-8e9f-0a1b2c3d4e5f")
SMD = '(layers "F.Cu" "F.Paste" "F.Mask")'


def num(v: float) -> str:
    return f"{round(v, 4):g}"


class Footprint:
    def __init__(self, name: str, descr: str, body: tuple[float, float]):
        self.name, self.descr, self.body = name, descr, body
        self.pads: list[str] = []
        self.extent = [-body[0] / 2, -body[1] / 2, body[0] / 2, body[1] / 2]  # x0 y0 x1 y1

    def uid(self, *key) -> str:
        return str(uuid.uuid5(NS, "/".join(map(str, (self.name, *key)))))

    def grow(self, x0, y0, x1, y1):
        e = self.extent
        self.extent = [min(e[0], x0), min(e[1], y0), max(e[2], x1), max(e[3], y1)]

    def rect(self, number: str, x: float, y: float, w: float, h: float, chamfer: str = ""):
        """Rectangular pad centred at (x, y); `chamfer` names corners cut at 45 degrees (KiCad's limit, ratio 0.5)."""
        extra = f" (chamfer_ratio 0.5) (chamfer {chamfer})" if chamfer else ""
        self.pads.append(f'(pad "{number}" smd roundrect (at {num(x)} {num(y)}) (size {num(w)} {num(h)}) {SMD} '
                         f'(roundrect_rratio 0){extra} (uuid "{self.uid("pad", number, x, y)}"))')
        self.grow(x - w / 2, y - h / 2, x + w / 2, y + h / 2)

    def circle(self, number: str, x: float, y: float, d: float):
        """Round SMD pad (BGA ball land)."""
        self.pads.append(f'(pad "{number}" smd circle (at {num(x)} {num(y)}) (size {num(d)} {num(d)}) {SMD} '
                         f'(uuid "{self.uid("pad", number)}"))')
        self.grow(x - d / 2, y - d / 2, x + d / 2, y + d / 2)

    def poly(self, number: str, pts: list[tuple[float, float]], anchor: tuple[float, float]):
        """Custom-shape pad: polygon in board coordinates, a small anchor at `anchor` (inside the polygon)."""
        ax, ay = anchor
        xy = " ".join(f"(xy {num(px - ax)} {num(py - ay)})" for px, py in pts)
        self.pads.append(f'(pad "{number}" smd custom (at {num(ax)} {num(ay)}) (size 0.2 0.2) {SMD} '
                         f'(options (clearance outline) (anchor rect)) '
                         f'(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid "{self.uid("pad", number)}"))')
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.grow(min(xs), min(ys), max(xs), max(ys))

    def render(self) -> str:
        bw, bh = self.body
        x0, y0, x1, y1 = (round(v + d, 2) for v, d in zip(self.extent, (-0.25, -0.25, 0.25, 0.25)))
        fx0, fy0 = -bw / 2, -bh / 2
        silk_y = round(y0 - 0.15, 2)
        lines = [
            f'(footprint "{self.name}" (version 20260206) (generator "moexa_gen_footprints") (layer "F.Cu")',
            f'  (descr "{self.descr}") (tags "Moexa custom")',
            f'  (property "Reference" "REF**" (at 0 {num(y0 - 0.9)} 0) (layer "F.SilkS") '
            f'(effects (font (size 0.8 0.8) (thickness 0.12))))',
            f'  (property "Value" "{self.name}" (at 0 {num(y1 + 0.9)} 0) (layer "F.Fab") '
            f'(effects (font (size 0.6 0.6) (thickness 0.09))))',
            '  (attr smd)',
            f'  (fp_rect (start {num(fx0)} {num(fy0)}) (end {num(-fx0)} {num(-fy0)}) (stroke (width 0.1) (type solid)) '
            f'(fill no) (layer "F.Fab") (uuid "{self.uid("fab")}"))',
            f'  (fp_line (start {num(fx0)} {num(fy0 + 0.4)}) (end {num(fx0 + 0.4)} {num(fy0)}) '
            f'(stroke (width 0.1) (type solid)) (layer "F.Fab") (uuid "{self.uid("fab1")}"))',
            f'  (fp_rect (start {num(x0)} {num(y0)}) (end {num(x1)} {num(y1)}) (stroke (width 0.05) (type solid)) '
            f'(fill no) (layer "F.CrtYd") (uuid "{self.uid("crtyd")}"))',
            # pin-1 dot outside the copper, top-left
            f'  (fp_circle (center {num(x0 - 0.05)} {num(silk_y)}) (end {num(x0 + 0.05)} {num(silk_y)}) '
            f'(stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS") (uuid "{self.uid("pin1")}"))',
        ]
        lines += ["  " + p for p in self.pads]
        return "\n".join(lines) + "\n)\n"


def quad(fp: Footprint, n_side: int, pitch: float, centre: float, w: float, l: float, chamfer_corners: bool):
    """QFN pads numbered anticlockwise from the top of the left side (top view). `centre` = pad centre offset."""
    span = (n_side - 1) * pitch / 2
    k = 1
    sides = [("L", lambda i: (-centre, -span + i * pitch), (l, w)),
             ("B", lambda i: (-span + i * pitch, centre), (w, l)),
             ("R", lambda i: (centre, span - i * pitch), (l, w)),
             ("T", lambda i: (span - i * pitch, -centre), (w, l))]
    # inner corner of each end pad, nearest the package corner (as Silergy's drawing)
    cut = {("L", 0): "top_right", ("L", 1): "bottom_right", ("B", 0): "top_left", ("B", 1): "top_right",
           ("R", 0): "bottom_left", ("R", 1): "top_left", ("T", 0): "bottom_right", ("T", 1): "bottom_left"}
    for side, pos, (pw, ph) in sides:
        for i in range(n_side):
            x, y = pos(i)
            end = 0 if i == 0 else 1 if i == n_side - 1 else None
            fp.rect(str(k), x, y, pw, ph, cut[(side, end)] if chamfer_corners and end is not None else "")
            k += 1


def dual(fp: Footprint, n_side: int, pitch: float, centre: float, w: float, l: float, first: int = 1):
    """DFN pads: pins 1..n down the left side, n+1..2n up the right side (top view)."""
    span = (n_side - 1) * pitch / 2
    for i in range(n_side):
        fp.rect(str(first + i), -centre, -span + i * pitch, l, w)
        fp.rect(str(first + n_side + i), centre, span - i * pitch, l, w)


def footprints() -> list[Footprint]:
    out = []
    # Silergy SY83088A, QFN2.5x2.5-16: datasheet Rev 1.0 p.6 recommended PCB layout: 3.20 overall, pads 0.25 x 0.80,
    # pitch 0.45, EP 0.70 x 0.80; corner pads chamfered 0.15 (drawn here at KiCad's maximum 0.125). Pinout p.2.
    fp = Footprint("Silergy_QFN-16-1EP_2.5x2.5mm_P0.45mm_EP0.7x0.8mm",
                   "Silergy SY83088A QFN2.5x2.5-16, recommended PCB layout (SY83088A datasheet Rev 1.0 p.6, pinout p.2)",
                   (2.5, 2.5))
    quad(fp, 4, 0.45, 1.6 - 0.4, 0.25, 0.80, chamfer_corners=True)
    fp.rect("17", 0, 0, 0.70, 0.80)
    out.append(fp)
    # Joulwatt JW7107S, DFN3x2-14: datasheet Rev 0.22 p.13 minimum footprint: 7 pads per long side, 0.20 wide,
    # pitch 0.40, 0.20 outside + 0.25 inside the 3.00 x 2.00 body; EP 2.50 x 0.80 (0.35 to the pads). Drawn with
    # the long sides vertical: pins 1-7 down the left, 8-14 up the right, EP = 15.
    fp = Footprint("Joulwatt_DFN-14-1EP_2x3mm_P0.4mm_EP0.8x2.5mm",
                   "Joulwatt JW7107S DFN3x2-14, minimum footprint layout (JW7107S datasheet Rev 0.22 p.13)", (2.0, 3.0))
    dual(fp, 7, 0.40, 1.0 + 0.20 - 0.225, 0.20, 0.45)
    fp.rect("15", 0, 0, 0.80, 2.50)
    out.append(fp)
    # ETA Solutions ETA5060 DFN1.2x1.6-8: datasheet p.12 recommended land pattern: D 1.85, D1 0.35 (EP width),
    # E1 1.4 (EP length), L 0.55, b 0.2, e 0.4, k 0.2. Pinout p.3 (DFN1.2x1.6-8 column): EP = 9.
    fp = Footprint("ETA_DFN-8-1EP_1.2x1.6mm_P0.4mm_EP0.35x1.4mm",
                   "ETA Solutions ETA5060 DFN1.2x1.6-8, recommended land pattern (ETA5060 datasheet p.12, pinout p.3)",
                   (1.2, 1.6))
    dual(fp, 4, 0.40, 1.85 / 2 - 0.55 / 2, 0.20, 0.55)
    fp.rect("9", 0, 0, 0.35, 1.40)
    out.append(fp)
    # Diodes PI4ULS3V304AZMAEX, U-QFN1720-12 (Type A): DS41826 Rev 3-2 p.11 suggested pad layout: C 0.40, X 0.25,
    # X1 1.30, X2 2.00, Y 0.70, Y1 1.60, Y2 1.85, Y3 2.30. Pins 1-5 left (top down), 6 bottom centre,
    # 7-11 right (bottom up), 12 top centre (p.2).
    fp = Footprint("Diodes_UQFN-12_1.7x2mm_P0.4mm",
                   "Diodes PI4ULS3V304A U-QFN1720-12 Type A, suggested pad layout (DS41826 Rev 3-2 p.11, pinout p.2)",
                   (1.7, 2.0))
    for i in range(5):
        fp.rect(str(1 + i), -0.65, -0.8 + 0.4 * i, 0.70, 0.25)
        fp.rect(str(7 + i), 0.65, 0.8 - 0.4 * i, 0.70, 0.25)
    fp.rect("6", 0, 2.30 / 2 - 0.35, 0.25, 0.70)
    fp.rect("12", 0, -(2.30 / 2 - 0.35), 0.25, 0.70)
    out.append(fp)
    # onsemi FDPC5030SG, Power Clip 56 PQFN-8 5x6 (CASE 483AR): recommended land pattern on the mechanical case
    # outline (datasheet p.12). Pads 1-4 bottom (left to right), 5-8 top (right to left), 0.75 x 0.82 at 1.27 pitch,
    # rows 2.48-3.30 from the centre; pad 9 4.20 x 1.01 (1.07-2.08 below the centre); pad 10 L-shaped
    # (1.98 above to 0.67 below the centre, notch for pin 8); overall width 4.56.
    fp = Footprint("onsemi_PQFN-8-2EP_5x6mm_P1.27mm_PowerClip56",
                   "onsemi FDPC5030SG Power Clip 56, PQFN-8 5x6 CASE 483AR, recommended land pattern (datasheet p.12)",
                   (5.0, 6.0))
    xs = (-1.905, -0.635, 0.635, 1.905)
    for i, x in enumerate(xs):
        fp.rect(str(1 + i), x, 2.89, 0.75, 0.82)
    for i, x in enumerate(reversed(xs[1:])):
        fp.rect(str(5 + i), x, -2.89, 0.75, 0.82)
    fp.poly("8", [(-2.28, -3.30), (-1.53, -3.30), (-1.53, -2.48), (-1.48, -2.48), (-1.48, -1.43), (-2.28, -1.43)],
            (-1.905, -2.89))
    fp.rect("9", 0, 1.575, 4.20, 1.01)
    fp.poly("10", [(-1.08, -1.98), (2.28, -1.98), (2.28, 0.67), (-2.28, 0.67), (-2.28, -0.83), (-1.08, -0.83)], (0, 0))
    out.append(fp)
    # onsemi ESDL2012, X4DFN-2 0.60 x 0.30 (CASE 152AX, 98AON06808G): recommended mounting footprint, two pads
    # 0.26 x 0.27, 0.65 overall. Bidirectional; pin 1 is the hatched end.
    fp = Footprint("onsemi_X4DFN-2_0.6x0.3mm_P0.36mm",
                   "onsemi ESDL2012 X4DFN-2 CASE 152AX, recommended mounting footprint (98AON06808G, datasheet p.6)",
                   (0.60, 0.30))
    for n, x in (("1", -(0.65 / 2 - 0.13)), ("2", 0.65 / 2 - 0.13)):
        fp.rect(n, x, 0, 0.26, 0.27)
    out.append(fp)
    # AOS AONR21357, DFN3x3A_8L_EP1_P (PO-00047 rev G) recommended land pattern, drawn as printed (top view,
    # drain at the top): pads 1-3 = S, 4 = G (0.35 x 0.50 at 0.65 pitch, 1.40 below the centre); the drain leads
    # 5-8 and the exposed pad are one copper shape (2.45 wide, 0.40 fingers, 0.43 x 0.38 side tabs), numbered 5
    # as our symbol's single drain pin. Pin order from the AONR21357 datasheet top view (p.1).
    fp = Footprint("AOS_DFN-8-1EP_3x3mm_P0.65mm_DFN3x3A",
                   "AOS AONR21357 DFN 3x3 EP, DFN3x3A_8L_EP1_P recommended land pattern (AOS PO-00047 rev G); "
                   "drain leads 5-8 and EP merged into pad 5", (3.0, 3.0))
    for n, x in (("1", -0.975), ("2", -0.325), ("3", 0.325), ("4", 0.975)):
        fp.rect(n, x, 1.40, 0.35, 0.50)
    top = []
    for c in (-0.975, -0.325, 0.325, 0.975):  # fingers 0.40 wide, notches 0.25 wide and 0.30 deep
        top += [(c - 0.20, -1.35), (c - 0.20, -1.65), (c + 0.20, -1.65), (c + 0.20, -1.35)]
    fp.poly("5", [(-1.225, -1.35)] + top + [(1.225, -1.35), (1.225, -0.215), (1.605, -0.215), (1.605, 0.215),
                                             (1.225, 0.215), (1.225, 0.63), (-1.225, 0.63), (-1.225, 0.215),
                                             (-1.605, 0.215), (-1.605, -0.215), (-1.225, -0.215)], (0, 0))
    out.append(fp)
    # Micron 315-ball LFBGA, package code DV (Y52P data sheet Rev. H, Figure 17): 12.4 x 15.0 mm, 15 columns at
    # 0.8 mm (11.2 CTR) x 21 rows A..AA at 0.7 mm (14.0 CTR), full matrix, balls 0.475 on 0.48 SMD package pads.
    # PCB pad 0.40 mm: our assumption (not in the data sheet), to check against Micron's PCB design guidance.
    rows = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "R", "T", "U", "V", "W", "Y", "AA"]
    fp = Footprint("Micron_LFBGA-315_12.4x15mm_Layout15x21_P0.8x0.7mm",
                   "Micron 315-ball LFBGA (package code DV), Y52P LPDDR5X data sheet Rev. H Figure 17; "
                   "0.40 mm pads are an assumption", (12.4, 15.0))
    for r, row in enumerate(rows):
        for c in range(15):
            fp.circle(f"{row}{c + 1}", -5.6 + 0.8 * c, -7.0 + 0.7 * r, 0.40)
    out.append(fp)
    return out


def main(out: Path = OUT) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for fp in footprints():
        p = out / f"{fp.name}.kicad_mod"
        p.write_bytes(fp.render().encode())
        paths.append(p)
    return paths


if __name__ == "__main__":
    for p in main():
        print(p)
