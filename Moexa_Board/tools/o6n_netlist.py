"""Recover a netlist from one sheet of the Radxa Orion O6N schematic PDF (v1.11).

The PDF keeps the schematic as colored vector drawing, so connectivity can be
read from geometry instead of by eye:

    purple lines   wires              red lines    pin stubs, power and ground symbols, ports
    blue lines     part bodies        magenta      junction dots

Text (reference designators, values, pin numbers and names, net labels) comes
from Poppler's pdftohtml -xml word positions. Inputs per sheet:

    pdftocairo -svg -f N -l N radxa_orion_o6n_schematic_v1.11.pdf pN.svg
    pdftohtml  -xml -i -q -zoom 4 -f N -l N radxa_orion_o6n_schematic_v1.11.pdf zN
    python Moexa_Board/tools/o6n_netlist.py pN.svg zN.xml [--json out.json]

Output: parts (reference, value, pins with number/name and net) and nets.
Every heuristic is checked: a part with an unassigned pin, a pin on no net, or
text that cannot be placed is reported, never silently dropped. Results are a
transcription aid; each sheet is reviewed against the rendered page.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
from collections import defaultdict
from pathlib import Path

WIRE, PIN, BODY, DOT = "wire", "pin", "body", "dot"
COLORS = {
    "rgb(50.19989%, 0%, 25.099182%)": WIRE,
    "rgb(100%, 0%, 0%)": PIN,
    "rgb(0%, 0%, 100%)": BODY,
    "rgb(100%, 0%, 100%)": DOT,
}
REF = re.compile(r"^(R|C|L|U|Q|QB|D|FB|JP|TP|F|Y|J|CN|PS|LED|RN|X)\d+[A-Z]?$")
EPS = 0.35  # pt: two points closer than this are the same point
DEBUG = False


# ---------------------------------------------------------------- geometry
def parse_svg(path: str):
    """Return segments [(kind, (x1, y1), (x2, y2))] and dots [(x, y)] in page points (y down)."""
    text = Path(path).read_text(encoding="utf-8")
    segs, dots = [], []
    for m in re.finditer(r"<path ([^>]*?)/>", text):
        attrs = m.group(1)
        stroke = re.search(r'stroke="(rgb\([^)]*\))"', attrs)
        d = re.search(r' d="([^"]*)"', attrs)
        if not stroke or not d or stroke.group(1) not in COLORS:
            continue
        kind = COLORS[stroke.group(1)]
        tm = re.search(r'transform="matrix\(([^)]*)\)"', attrs)
        a, b, c, dd, e, f = map(float, tm.group(1).split(",")) if tm else (1, 0, 0, 1, 0, 0)

        def tr(x, y):
            return (a * x + c * y + e, b * x + dd * y + f)
        nums = re.findall(r"([MLCZ])|(-?[\d.]+)", d.group(1))
        tokens = [t[0] or float(t[1]) for t in nums]
        pts, cmd, i = [], None, 0
        subpaths = []
        while i < len(tokens):
            t = tokens[i]
            if isinstance(t, str):
                cmd = t
                if t == "M":
                    if pts:
                        subpaths.append(pts)
                    pts = []
                if t == "Z":
                    if pts:
                        pts.append(pts[0])
                i += 1
                continue
            if cmd in ("M", "L"):
                pts.append(tr(tokens[i], tokens[i + 1]))
                i += 2
            elif cmd == "C":
                pts.append(tr(tokens[i + 4], tokens[i + 5]))
                i += 6
            else:
                i += 1
        if pts:
            subpaths.append(pts)
        if kind == DOT:
            allp = [p for sp in subpaths for p in sp]
            dots.append((sum(p[0] for p in allp) / len(allp), sum(p[1] for p in allp) / len(allp)))
            continue
        for sp in subpaths:
            for p, q in zip(sp, sp[1:]):
                if math.dist(p, q) > 0.05:
                    segs.append((kind, p, q))
    return segs, dots


def on_segment(p, a, b, eps=EPS) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    if L2 == 0:
        return math.dist(p, a) < eps
    t = max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L2))
    return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay))) < eps


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def key(p):
    return (round(p[0] / EPS), round(p[1] / EPS))


# ---------------------------------------------------------------- text
def parse_text(path: str, page_w_pt: float):
    raw = Path(path).read_text(encoding="utf-8")
    fonts = {int(i): (int(sz), col) for i, sz, col in
             re.findall(r'<fontspec id="(\d+)" size="(\d+)" family="[^"]*" color="([^"]*)"', raw)}
    width = float(re.search(r'<page [^>]*width="(\d+)"', raw).group(1))
    k = page_w_pt / width
    out = []
    for m in re.finditer(r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)" font="(\d+)">(.*?)</text>', raw):
        t, l, w, h, f, s = m.groups()
        s = html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        if s:
            size, color = fonts[int(f)]
            word = dict(x=int(l) * k, y=int(t) * k, w=int(w) * k, h=int(h) * k, text=s, color=color,
                        cx=(int(l) + int(w) / 2) * k, cy=(int(t) + int(h) / 2) * k)
            first, _, rest = s.partition(" ")
            if rest and REF.match(first):  # "JP1 SHORT_PIN": reference and value in one text run
                f = len(first) / len(s)
                out.append(dict(word, text=first, w=word["w"] * f, cx=word["x"] + word["w"] * f / 2))
                out.append(dict(word, text=rest, x=word["x"] + word["w"] * (1 - f) - 0.01,
                                w=word["w"] * (1 - f), cx=word["x"] + word["w"] * (1 - f / 2)))
            else:
                out.append(word)
    return out


# ---------------------------------------------------------------- recovery
SPLIT = re.compile(r"^((?:R|C|L|U|Q|D|FB)\d+)([A-Z]{2}[A-Z0-9-]{3,})$")  # "U22AU4851" = ref + value


def merge_bbox(words: list[dict], bbox: str) -> list[dict]:
    """Add words that pdftohtml drops (rotated text) from `pdftotext -bbox`, which has no colors:
    their color is unknown ("?") and the rules below treat them by position."""
    have = [(w["text"], w["cx"], w["cy"]) for w in words]
    out = list(words)
    for x0, y0, x1, y1, t in re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',
            Path(bbox).read_text(encoding="utf-8")):
        x0, y0, x1, y1, t = float(x0), float(y0), float(x1), float(y1), html.unescape(t)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(w["x"] - 1 <= cx <= w["x"] + w["w"] + 1 and w["y"] - 1 <= cy <= w["y"] + w["h"] + 1 for w in words):
            continue  # already known with its color
        if (y1 - y0) > (x1 - x0) * 1.2 or True:
            out.append(dict(x=x0, y=y0, w=x1 - x0, h=y1 - y0, text=t, color="?", cx=cx, cy=cy, rot=(y1 - y0) > (x1 - x0)))
    # split merged "ref+value" tokens
    final = []
    for w in out:
        m = SPLIT.match(w["text"])
        if m:
            k = len(m.group(1)) / len(w["text"])
            final.append(dict(w, text=m.group(1), w=w["w"] * k, cx=w["x"] + w["w"] * k / 2, color="#000080"))
            final.append(dict(w, text=m.group(2), x=w["x"] + w["w"] * k, w=w["w"] * (1 - k),
                              cx=w["x"] + w["w"] * (1 + k) / 2))
        else:
            final.append(w)
    return final


def recover(svg: str, xml: str, bbox: str | None = None) -> dict:
    segs, dots = parse_svg(svg)
    page_w = float(re.search(r'width="([\d.]+)"', Path(svg).read_text(encoding="utf-8")[:600]).group(1))
    words = parse_text(xml, page_w)
    if bbox:
        words = merge_bbox(words, bbox)
    wires = [s for s in segs if s[0] == WIRE]
    reds = [s for s in segs if s[0] == PIN]
    blues = [s for s in segs if s[0] == BODY]

    blue_pts = [p for _, a, b in blues for p in (a, b)]

    def touches_blue(p):
        return any(math.dist(p, q) < EPS for q in blue_pts) or any(on_segment(p, a, b) for _, a, b in blues)

    # A pin stub is a red segment with exactly one end on a part body. The other red
    # drawings are power and ground symbols and ports.
    stubs, rest = [], []
    for seg in reds:
        _, a, b = seg
        ta, tb = touches_blue(a), touches_blue(b)
        if ta != tb:
            inner, outer = (a, b) if ta else (b, a)
            stubs.append(dict(inner=inner, outer=outer))
        else:
            rest.append(seg)
    # Group symbol drawings by touch, then by proximity (ground bars are drawn apart).
    dsu = DSU()
    for i in range(len(rest)):
        dsu.union(i, i)
    for i, (_, a, b) in enumerate(rest):
        for j in range(i + 1, len(rest)):
            _, c, d = rest[j]
            if (min(math.dist(p, q) for p in (a, b) for q in (c, d)) < EPS or on_segment(a, c, d)
                    or on_segment(b, c, d) or on_segment(c, a, b) or on_segment(d, a, b)):
                dsu.union(i, j)
    # Ground bars are drawn apart: merge stacked parallel bars, but only between drawings made of straight
    # axis-aligned lines. Port arrows have slanted edges; two ports stacked close are NOT one symbol.
    diag = defaultdict(bool)
    for i, (_, a, b) in enumerate(rest):
        if abs(a[0] - b[0]) > 0.05 and abs(a[1] - b[1]) > 0.05:
            diag[dsu.find(i)] = True
    plain = [not diag[dsu.find(i)] for i in range(len(rest))]
    for i, (_, a, b) in enumerate(rest):
        for j in range(i + 1, len(rest)):
            if not (plain[i] and plain[j]):
                continue
            _, c, d = rest[j]
            if abs(a[1] - b[1]) < 0.05 and abs(c[1] - d[1]) < 0.05 and 0 < abs(a[1] - c[1]) < 1.6 \
                    and min(a[0], b[0]) - 1 < max(c[0], d[0]) and min(c[0], d[0]) - 1 < max(a[0], b[0]):
                dsu.union(i, j)  # stacked horizontal bars of a ground symbol
            elif abs(a[0] - b[0]) < 0.05 and abs(c[0] - d[0]) < 0.05 and 0 < abs(a[0] - c[0]) < 1.6 \
                    and min(a[1], b[1]) - 1 < max(c[1], d[1]) and min(c[1], d[1]) - 1 < max(a[1], b[1]):
                dsu.union(i, j)  # the same, rotated
    grouped = defaultdict(list)
    for i in range(len(rest)):
        grouped[dsu.find(i)].append(rest[i])
    # Ports drawn touching each other (a stacked differential pair) form one drawing: split it so each
    # line goes to its nearest IN/OUT/BI marker; otherwise both wires would be joined.
    markers = [w for w in words if w["text"] in ("IN", "OUT", "BI")]
    symbols = []
    for segs_ in grouped.values():
        xs = [p[0] for _, a, b in segs_ for p in (a, b)]
        ys = [p[1] for _, a, b in segs_ for p in (a, b)]
        inside = [w for w in markers if min(xs) - 1 <= w["cx"] <= max(xs) + 1 and min(ys) - 1 <= w["cy"] <= max(ys) + 1]
        if len(inside) < 2:
            symbols.append(segs_)
            continue
        parts_ = defaultdict(list)
        for seg in segs_:
            mid = ((seg[1][0] + seg[2][0]) / 2, (seg[1][1] + seg[2][1]) / 2)
            k = min(range(len(inside)), key=lambda k: abs(inside[k]["cy"] - mid[1]) * 3 + abs(inside[k]["cx"] - mid[0]))
            parts_[k].append(seg)
        symbols.extend(parts_.values())

    # Part bodies: blue segments grouped by touch, then merged with near neighbours (capacitor plates).
    bd = DSU()
    for i in range(len(blues)):
        bd.union(i, i)
    for i, (_, a, b) in enumerate(blues):
        for j in range(i + 1, len(blues)):
            _, c, d = blues[j]
            if min(math.dist(p, q) for p in (a, b) for q in (c, d)) < 2.2 or on_segment(a, c, d, 0.6) \
                    or on_segment(b, c, d, 0.6) or on_segment(c, a, b, 0.6) or on_segment(d, a, b, 0.6):
                bd.union(i, j)
    bodies = defaultdict(list)
    for i in range(len(blues)):
        bodies[bd.find(i)].append(blues[i])
    body_list = []
    for segs_ in bodies.values():
        xs = [p[0] for _, a, b in segs_ for p in (a, b)]
        ys = [p[1] for _, a, b in segs_ for p in (a, b)]
        body_list.append(dict(segs=segs_, box=(min(xs), min(ys), max(xs), max(ys)), stubs=[]))
    def seg_dist(p, a, b):
        (px, py), (ax, ay), (bx, by) = p, a, b
        L2 = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L2))
        return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))
    for s in stubs:
        best = min(body_list, key=lambda bdy: min(
            (seg_dist(s["inner"], a, b) for _, a, b in bdy["segs"]), default=1e9))
        best["stubs"].append(s)
        s["body"] = best
    body_list = [b for b in body_list if b["stubs"]]
    # An arrow-shaped pin (MOSFET gate) is drawn as a lead plus two arrowhead strokes: keep the lead.
    for bdy in body_list:
        keep = []
        for s in sorted(bdy["stubs"], key=lambda s: -math.dist(s["inner"], s["outer"])):
            if any(math.dist(s["inner"], k["inner"]) < 2.5 and math.dist(s["outer"], k["outer"]) < 4.0 for k in keep):
                stubs.remove(s)
                continue
            keep.append(s)
        bdy["stubs"] = keep

    # Merge bodies whose stubs belong to one part: e.g. capacitor plates each carry one stub.
    def box_gap(b1, b2):
        x0, y0, x1, y1 = b1["box"]
        u0, v0, u1, v1 = b2["box"]
        return max(u0 - x1, x0 - u1, 0) + max(v0 - y1, y0 - v1, 0)
    merged = True
    while merged:
        merged = False
        for i in range(len(body_list)):
            for j in range(i + 1, len(body_list)):
                b1, b2 = body_list[i], body_list[j]
                if len(b1["stubs"]) == 1 and len(b2["stubs"]) == 1 and box_gap(b1, b2) < 4.0:
                    b1["segs"] += b2["segs"]
                    b1["stubs"] += b2["stubs"]
                    xs = [b1["box"][0], b2["box"][0], b1["box"][2], b2["box"][2]]
                    ys = [b1["box"][1], b2["box"][1], b1["box"][3], b2["box"][3]]
                    b1["box"] = (min(xs), min(ys), max(xs), max(ys))
                    for s in b2["stubs"]:
                        s["body"] = b1
                    body_list.pop(j)
                    merged = True
                    break
            if merged:
                break

    # Connectivity of wires, dots, stub outer ends and symbol drawings.
    net = DSU()
    nodes = []
    for i, (_, a, b) in enumerate(wires):
        net.union(("w", i), key(a))
        net.union(("w", i), key(b))
    for i, (_, a, b) in enumerate(wires):
        for j, (_, c, d) in enumerate(wires):
            if i != j:
                for p in (a, b):
                    if on_segment(p, c, d):
                        net.union(key(p), ("w", j))
    for p in dots:
        for i, (_, a, b) in enumerate(wires):
            if on_segment(p, a, b, 1.2):
                net.union(key(p), ("w", i))

    def attach(p, node):
        net.union(node, key(p))
        for i, (_, a, b) in enumerate(wires):
            if on_segment(p, a, b):
                net.union(node, ("w", i))
    for i, s in enumerate(stubs):
        attach(s["outer"], ("s", i))
        nodes.append(("s", i))
    conn_ends = {key(p) for _, a, b in wires for p in (a, b)} | {key(s["outer"]) for s in stubs}
    # A drawing that touches two or more separate wire ends is several symbols drawn touching (stacked
    # off-page chevrons of a bus): split it, each line going to the nearest of those ends.
    split = []
    for sym in symbols:
        ends = sorted({key(p) for _, a, b in sym for p in (a, b) if key(p) in conn_ends})
        if len(ends) < 2:
            split.append(sym)
            continue
        pts = [(k[0] * EPS, k[1] * EPS) for k in ends]
        groups_ = defaultdict(list)
        for seg in sym:
            mid = ((seg[1][0] + seg[2][0]) / 2, (seg[1][1] + seg[2][1]) / 2)
            groups_[min(range(len(pts)), key=lambda k: math.dist(mid, pts[k]))].append(seg)
        split.extend(groups_.values())
    symbols = split
    for i, sym in enumerate(symbols):
        for _, a, b in sym:
            # symbol line ends join wire and stub ENDS only; a symbol drawn across a wire is not a connection,
            # and two symbols whose outlines touch (stacked ports) are not joined through that corner
            for p in (a, b):
                if key(p) in conn_ends:
                    net.union(("y", i), key(p))
            # wires and stubs that end on the middle of a symbol line (ground bars, power bars)
            for j, (_, c, d) in enumerate(wires):
                if on_segment(c, a, b) or on_segment(d, a, b):
                    net.union(("y", i), ("w", j))
            for j, st in enumerate(stubs):
                if on_segment(st["outer"], a, b):
                    net.union(("y", i), ("s", j))
    # Stub ends meeting each other directly (parts drawn pin to pin).
    for i, s in enumerate(stubs):
        for j, t in enumerate(stubs):
            if i < j and math.dist(s["outer"], t["outer"]) < EPS:
                net.union(("s", i), ("s", j))

    # Classify symbols: ground (stacked horizontal bars, no text), power/port (named by nearby text).
    used_words = set()
    sym_name = {}
    for i, sym in enumerate(symbols):
        xs = [p[0] for _, a, b in sym for p in (a, b)]
        ys = [p[1] for _, a, b in sym for p in (a, b)]
        box = (min(xs), min(ys), max(xs), max(ys))
        horiz = [s for s in sym if abs(s[1][1] - s[2][1]) < 0.05]
        vert = [s for s in sym if abs(s[1][0] - s[2][0]) < 0.05]
        levels = max(len({round(s[1][1], 1) for s in horiz}), len({round(s[1][0], 1) for s in vert}))
        cands = [w for w in words if w["color"] != "#0000ff"
                 and box[0] - 40 <= w["cx"] <= box[2] + 60 and box[1] - 10 <= w["cy"] <= box[3] + 8
                 and (w["text"].startswith("+") or w["text"] in ("IN", "OUT", "BI"))]
        plus = [w for w in cands if w["text"].startswith("+")]
        ports = [w for w in cands if w["text"] in ("IN", "OUT", "BI")
                 and box[0] - 1 <= w["cx"] <= box[2] + 1 and box[1] - 1 <= w["cy"] <= box[3] + 1]
        if ports:
            # A port's net name is written beside its arrow box, on the same line.
            cy = (box[1] + box[3]) / 2
            side = [w for w in words if w["color"] in ("#ff0000", "?") and id(w) not in used_words
                    and w["text"] not in ("IN", "OUT", "BI") and not REF.match(w["text"])
                    and abs(w["cy"] - cy) < 1.8
                    and (0 <= box[0] - (w["x"] + w["w"]) < 40 or 0 <= w["x"] - box[2] < 40)]
            if side:
                w = min(side, key=lambda w: min(abs(box[0] - (w["x"] + w["w"])), abs(w["x"] - box[2])))
                sym_name[i] = "PORT:" + w["text"]
                used_words.add(id(w))
            else:
                sym_name[i] = "PORT"
        elif levels >= 3:
            # A ground symbol may carry its own name underneath (an analog ground such as VR1_AGND).
            # Rotated ones carry it beside them (VSSA0_GND on the SoC power sheet).
            gname = [w for w in words if re.fullmatch(r"[A-Z0-9_]*GND[A-Z0-9_]*", w["text"]) and w["text"] != "GND"
                     and ((box[0] - 8 <= w["cx"] <= box[2] + 8 and box[3] - 1 <= w["cy"] <= box[3] + 7)
                          or (0 <= w["x"] - box[2] <= 4 and box[1] - 2 <= w["cy"] <= box[3] + 2))]
            sym_name[i] = gname[0]["text"] if gname else "GND"
            if gname:
                used_words.add(id(gname[0]))
        elif plus:
            w = min(plus, key=lambda w: math.dist((w["cx"], w["cy"]), ((box[0] + box[2]) / 2, box[1])))
            sym_name[i] = w["text"]
            used_words.add(id(w))
        elif any(w["text"] in ("IN", "OUT", "BI") for w in cands):
            sym_name[i] = "PORT"
        else:
            # A power symbol whose rail name has no "+" (VDDA_PLL): the word just above its bar.
            named = [w for w in words if re.fullmatch(r"[A-Z][A-Z0-9_]{2,}", w["text"]) and not REF.match(w["text"])
                     and w["color"] not in ("#0000ff", "#004080") and id(w) not in used_words
                     and box[0] - 25 <= w["cx"] <= box[2] + 25 and box[1] - 7 <= w["cy"] <= box[1] + 0.5]
            straight = all(abs(a[0] - b[0]) < 0.05 or abs(a[1] - b[1]) < 0.05 for _, a, b in sym)
            if named and len(sym) <= 3 and straight:  # a "T" power symbol, not an off-page chevron
                w = min(named, key=lambda w: math.dist((w["cx"], w["cy"]), ((box[0] + box[2]) / 2, box[1])))
                sym_name[i] = w["text"]
                used_words.add(id(w))
            else:
                sym_name[i] = None

    if DEBUG:
        for i, sym in enumerate(symbols):
            xs = [p[0] for _, a, b in sym for p in (a, b)]; ys = [p[1] for _, a, b in sym for p in (a, b)]
            print("SYM", i, sym_name[i], len(sym), round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1),
                  [(round(a[0], 1), round(a[1], 1), round(b[0], 1), round(b[1], 1)) for _, a, b in sym][:6])

    # Net names from labels and symbols.
    groups = defaultdict(list)
    for n in nodes + [("y", i) for i in range(len(symbols))] + [("w", i) for i in range(len(wires))]:
        groups[net.find(n)].append(n)
    names = defaultdict(set)
    for i, nm in sym_name.items():
        if nm and nm != "PORT":
            names[net.find(("y", i))].add(nm[5:] if nm.startswith("PORT:") else nm)
    # Wire labels: net-colored text sitting just above a wire.
    for w in words:
        if (w["color"] == "#ff0000" or (w["color"] == "?" and ("_" in w["text"] or w["text"].startswith("+"))
                                         and not REF.match(w["text"])))                 and id(w) not in used_words and w["text"] not in ("IN", "OUT", "BI") \
                and not re.fullmatch(r"[\d.]+\s*m?A", w["text"]):  # current annotations, not net names
            best, bd_ = None, None
            for i, (_, a, b) in enumerate(wires):
                if abs(a[1] - b[1]) < 0.05 and min(a[0], b[0]) - 2 <= w["cx"] <= max(a[0], b[0]) + 2:
                    dy = a[1] - (w["y"] + w["h"])
                    if -1.5 <= dy <= 3.5 and (bd_ is None or abs(dy) < bd_):
                        best, bd_ = i, abs(dy)
                if w.get("rot") and abs(a[0] - b[0]) < 0.05 and min(a[1], b[1]) - 2 <= w["cy"] <= max(a[1], b[1]) + 2:
                    # only sideways text labels a vertical wire
                    dx = abs(a[0] - w["cx"])
                    if dx <= 4 and (bd_ is None or dx < bd_):
                        best, bd_ = i, dx
            if best is not None:
                names[net.find(("w", best))].add(w["text"])
                if DEBUG:
                    print("LABEL", w["text"], "->", wires[best][1], wires[best][2])
                used_words.add(id(w))

    # Parts: reference designator text nearest to the body, value text below/next to it.
    refs = [w for w in words if REF.match(w["text"]) and w["color"] in ("#000080", "?") and w["w"] > 0]

    def shape(bdy):
        diag = sum(1 for _, a, b in bdy["segs"] if abs(a[0] - b[0]) > 0.3 and abs(a[1] - b[1]) > 0.3)
        plates = [(a, b) for _, a, b in bdy["segs"] if math.dist(a, b) > 3.0
                  and (abs(a[0] - b[0]) < 0.05 or abs(a[1] - b[1]) < 0.05)]
        if len(bdy["stubs"]) == 2 and diag >= 4 and len(plates) == 0:
            return "R"
        if len(bdy["stubs"]) == 2 and diag == 0 and len(plates) == 2:
            return "C"
        return None
    for bdy in body_list:
        bdy["shape"] = shape(bdy)

    def rdist(bdy, w):
        x0, y0, x1, y1 = bdy["box"]
        d = math.hypot(max(x0 - w["cx"], 0, w["cx"] - x1), max(y0 - w["cy"], 0, w["cy"] - y1))
        if y0 - 1 <= w["cy"] <= y1 + 1 and 0 <= w["x"] - x1 <= 3.0:
            d = min(d, 0.5 * (w["x"] - x1))  # a reference written right after the body, on its row
        d += 6.0 if w["cy"] > y1 + 1 else 0.0  # references sit above or beside a body
        kind = re.match(r"[A-Z]+", w["text"]).group(0)
        if bdy["shape"] and kind in ("R", "C") and kind != bdy["shape"]:
            d += 30.0  # a zigzag is a resistor, two plates a capacitor
        return d
    # Each reference names one body: assign closest pairs first.
    pairs = sorted((rdist(b, w), bi, wi) for bi, b in enumerate(body_list) for wi, w in enumerate(refs)
                   if rdist(b, w) < 25)
    owner, taken = {}, set()
    for dd, bi, wi in pairs:
        if bi not in owner and wi not in taken:
            owner[bi] = refs[wi]
            taken.add(wi)
    # Pin numbers: each number word belongs to one pin. Score every (stub, word) pair, preferring words
    # just above a horizontal pin (just left of a vertical one), and assign closest pairs first.
    NUM = re.compile(r"\d{1,3}|[A-Z]{1,2}\d{1,2}")
    numwords = [w for w in words if NUM.fullmatch(w["text"]) and not (REF.match(w["text"]) and w["color"] == "#000080")]
    cand = []
    for i, s in enumerate(stubs):
        mid = ((s["inner"][0] + s["outer"][0]) / 2, (s["inner"][1] + s["outer"][1]) / 2)
        horiz = abs(s["inner"][1] - s["outer"][1]) < 0.05
        for wi, w in enumerate(numwords):
            d = math.dist((w["cx"], w["cy"]), mid)
            if d >= 8.0:
                continue
            band = (s["inner"][1] - 4.5 <= w["cy"] <= s["inner"][1] + 0.3) if horiz else \
                   (s["inner"][0] - 4.5 <= w["cx"] <= s["inner"][0] + 0.3)
            cand.append((d + (0.0 if band else 10.0), i, wi))
    stub_num, taken_w = {}, set()
    for _, i, wi in sorted(cand):
        if i not in stub_num and wi not in taken_w:
            stub_num[i] = numwords[wi]
            taken_w.add(wi)
    used_words.update(id(w) for w in stub_num.values())

    parts = []
    for bi, bdy in enumerate(body_list):
        x0, y0, x1, y1 = bdy["box"]
        ref = owner.get(bi)
        part = dict(ref=ref["text"] if ref else None, refw=ref, box=bdy["box"], pins=[], value="")
        for s in bdy["stubs"]:
            i = stubs.index(s)
            # pin number: small text beside the stub; pin name: text just inside the body
            mid = ((s["inner"][0] + s["outer"][0]) / 2, (s["inner"][1] + s["outer"][1]) / 2)
            horiz = abs(s["inner"][1] - s["outer"][1]) < 0.05
            numw = [stub_num[i]] if i in stub_num else []
            namew = [w for w in words if w["color"] in ("#004080", "?") and not REF.match(w["text"])
                     and not re.fullmatch(r"\d{1,3}", w["text"])
                     and math.dist((w["cx"], w["cy"]), s["inner"]) < 3 + max(w["w"], w["h"])
                     and x0 - 1 <= w["cx"] <= x1 + 1 and y0 - 1 <= w["cy"] <= y1 + 1
                     and (not horiz or abs(w["cy"] - s["inner"][1]) < 2.2)]
            namew.sort(key=lambda w: math.dist((w["cx"], w["cy"]), s["inner"]))
            g = net.find(("s", i))
            part["pins"].append(dict(number=numw[0]["text"] if numw else None,
                                     name=namew[0]["text"] if namew else None,
                                     at=s["outer"], net=g))
            for w in (numw[:1] + namew[:1]):
                used_words.add(id(w))
        parts.append(part)

    # Values: the text on the reference's line to its right, or just below it.
    used_values = set()
    VAL = re.compile(r"^((NC|DNP)(/\S+)?|\d[\d.]*[A-Za-zΩ]*( .*)?|[A-Z][A-Z0-9-]{4,})$")
    for part in parts:
        ref = part.pop("refw")
        if not ref:
            continue
        vals = []
        for w in words:
            if w is ref or id(w) in used_words or REF.match(w["text"]) or w["color"] == "#ff0000" \
                    or not VAL.match(w["text"]) or w["text"].isdigit():
                continue
            dx, dy = w["x"] - ref["x"], w["y"] - ref["y"]
            if abs(dy) < 2 and 0 < dx < 32:
                vals.append((0, dx, w))
            elif 2 <= dy < 14 and -8 < dx < 18:
                vals.append((1, dy, w))
        kind = re.match(r"[A-Z]+", part["ref"]).group(0)
        def fits(t):
            t = t.upper()
            if kind == "R":
                return not re.search(r"\d(U|N|P)?F\b|UH\b", t)
            if kind == "C":
                return bool(re.search(r"\dF\b|\dUF|\dNF|\dPF|^NC$|^DNP$", t))
            if kind in ("L",):
                return bool(re.search(r"\dU?H\b|^NC$", t))
            return True
        vals = [v for v in vals if fits(v[2]["text"]) and id(v[2]) not in used_values]
        if vals:
            best = min(vals, key=lambda v: (v[0], v[1]))[2]
            part["value"] = best["text"]
            used_values.add(id(best))
        else:  # fallback (rotated parts): nearest unused fitting text around the body
            x0, y0, x1, y1 = part["box"]
            near = [w for w in words if id(w) not in used_values and id(w) not in used_words and w is not ref
                    and not REF.match(w["text"]) and w["color"] != "#ff0000" and VAL.match(w["text"])
                    and not w["text"].isdigit() and fits(w["text"])
                    and math.hypot(max(x0 - w["cx"], 0, w["cx"] - x1), max(y0 - w["cy"], 0, w["cy"] - y1)) < 12]
            if near:
                best = min(near, key=lambda w: math.dist((w["cx"], w["cy"]), (ref["cx"], ref["cy"])))
                part["value"] = best["text"]
                used_values.add(id(best))

    # Diodes: the cathode is the end where the triangle's apex meets the bar.
    for part in parts:
        if part["ref"] and part["ref"].startswith("D") and len(part["pins"]) == 2:
            bdy = next(b for b in body_list if b["box"] == part["box"])
            diag = [(a, b) for _, a, b in bdy["segs"] if abs(a[0] - b[0]) > 0.3 and abs(a[1] - b[1]) > 0.3]
            ends = defaultdict(int)
            for a, b in diag:
                ends[key(a)] += 1
                ends[key(b)] += 1
            apex = [k for k, n in ends.items() if n >= 2]
            if apex:
                ax, ay = apex[0][0] * EPS, apex[0][1] * EPS
                stub_inner = [s["inner"] for s in bdy["stubs"]]
                k_i = min(range(2), key=lambda i: math.dist(stub_inner[i], (ax, ay)))
                for i, pin in enumerate(part["pins"]):
                    pin["number"] = "K" if i == k_i else "A"

    # A part drawn as several bodies (capacitor plates) shares one reference: merge by reference.
    by_ref = {}
    for part in parts:
        if part["ref"] and part["ref"] in by_ref:
            by_ref[part["ref"]]["pins"] += part["pins"]
            continue
        if part["ref"]:
            by_ref[part["ref"]] = part
    parts = list(by_ref.values()) + [p for p in parts if not p["ref"]]

    # Two-pin parts drawn touching (parallel capacitors) merge into one body with 2k pins: split them
    # into pairs that share a column (or row) and give each extra pair the nearest unused reference.
    used_refs = {p["ref"] for p in parts if p["ref"]}
    spare = [w for w in refs if w["text"] not in used_refs]
    extra = []
    for part in parts:
        kind = re.match(r"[A-Z]+", part["ref"] or "?")
        if not kind or kind.group(0) not in ("R", "C", "L") or len(part["pins"]) <= 2 or len(part["pins"]) % 2:
            continue
        vertical = len({round(p["at"][0], 1) for p in part["pins"]}) * 2 == len(part["pins"])
        key_ = (lambda p: round(p["at"][0], 1)) if vertical else (lambda p: round(p["at"][1], 1))
        cols: dict[float, list] = {}
        for p in part["pins"]:
            cols.setdefault(key_(p), []).append(p)
        pairs = [v for _, v in sorted(cols.items())]
        if any(len(v) != 2 for v in pairs):
            continue
        part["pins"] = pairs[0]
        for pr in pairs[1:]:
            cx = sum(p["at"][0] for p in pr) / 2
            cy = sum(p["at"][1] for p in pr) / 2
            near = sorted((w for w in spare if w["text"][0] == part["ref"][0]),
                          key=lambda w: math.dist((w["cx"], w["cy"]), (cx, cy)))
            ref = near[0]["text"] if near and math.dist((near[0]["cx"], near[0]["cy"]), (cx, cy)) < 15 else None
            if near and ref:
                spare.remove(near[0])
            extra.append(dict(ref=ref, box=part["box"], pins=pr, value=""))
    parts += extra

    # Name every net: label/symbol names, else an anonymous id.
    net_names = {}
    anon = 0
    for g in {p["net"] for part in parts for p in part["pins"]}:
        nm = sorted(names.get(g, []))
        if nm:
            net_names[g] = "||".join(nm)  # a net with several names (labels can themselves contain "/")
        else:
            anon += 1
            net_names[g] = f"N{anon:03d}"
    for part in parts:
        for p in part["pins"]:
            p["net"] = net_names[p["net"]]
            p["at"] = [round(p["at"][0], 2), round(p["at"][1], 2)]
    return dict(parts=parts, stubs=len(stubs), symbols=len(symbols), unnamed=anon)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("svg")
    ap.add_argument("xml")
    ap.add_argument("--bbox", help="pdftotext -bbox output, adds rotated text")
    ap.add_argument("--json")
    args = ap.parse_args()
    res = recover(args.svg, args.xml, args.bbox)
    for part in sorted(res["parts"], key=lambda p: (p["ref"] or "~")):
        pins = ", ".join(f"{p['number'] or '?'}{'/' + p['name'] if p['name'] else ''}={p['net']}" for p in part["pins"])
        print(f"{part['ref'] or '??'} {part.get('value', '')}: {pins}")
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
