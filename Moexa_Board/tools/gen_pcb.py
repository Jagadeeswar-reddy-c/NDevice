"""Generate the Moexa Board v2 PCB draft from the schematic (ADR 0016).

Run with KiCad's own Python, which provides the pcbnew module:

    "C:/Program Files/KiCad/10.0/bin/python.exe" Moexa_Board/tools/gen_pcb.py

Steps:
1. export the schematic netlist with kicad-cli;
2. load each part's footprint from the installed KiCad library, assign nets
   and link it to its schematic symbol (so KiCad's "Update PCB from
   schematic" keeps working);
3. place parts, draw the outline, mounting holes and keep-out areas for parts
   that have no footprint yet (the CIX P1 and the LPDDR5 packages);
4. save Moexa_Board/kicad/moexa_board.kicad_pcb.

This is a placement draft: nothing is routed. Board size, layer count and the
M.2 standoff positions are targets or approximations, labeled on the board.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
KICAD_DIR = HERE.parent / "kicad"
SHARE = Path("C:/Program Files/KiCad/10.0/share/kicad")
CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
PCB = KICAD_DIR / "moexa_board.kicad_pcb"

# Targets (not derived from any datasheet): outline, copper layers. 160 x 120 mm, parts on the top side
# only (decided 2026-10-30: cheaper assembly and easier bring-up for the first board).
BOARD_W, BOARD_H = 160.0, 150.0  # 120 -> 140 (boot sheet) -> 150 (fan, key, LED); real inductors fit after the skyline packer
COPPER_LAYERS = 10  # placeholder until the P1 package and LPDDR5 guidelines are known
# Socket positions (socket footprint origin). Cards extend +Y about 80 mm.
SOCKETS = {"J1": (112.0, 10.0), "J2": (140.0, 10.0)}
M2_CARD_LEN = 80.0  # M.2 type 2280 card length
MOUNT_INSET = 4.0
GAP = 0.4  # mm between packed courtyards

# Floorplan (mm, top-left origin). Keep-outs for parts without footprints yet; sizes are placeholders.
SOC_BOX = (42, 36, 74, 68)
DRAM_BOXES = {"U2": (42, 10, 57, 28), "U3": (59, 10, 74, 28), "U4": (42, 76, 57, 94), "U5": (59, 76, 74, 94)}
VCORE_BOX = (76, 30, 99, 74)       # core power stages and their inductors, beside the SoC
# Packing zones per group of schematic sheets; a group overflows into its next zone.
ZONES = {
    "xtal": [(40, 29, 76, 35.5), (40, 68.5, 76, 75.5)],  # 24 MHz crystals and load caps: first on the SoC ring
    "pcie": [(76, 8, 99, 28), (101, 92, 151, 117)],
    "socpwr": [(40, 29, 76, 35.5), (40, 68.5, 76, 75.5), (8, 9, 40, 74), (101, 92, 151, 117)],
    "memory": [(8, 9, 40, 74)],
    "input": [(14, 78, 40, 117), (18, 119, 40, 136)],  # 12 V jack circuit and both USB-C ports
    # VCORE_BOX first: the chosen core inductors and bulk capacitors; the AU4851 stages join them once
    # they have footprints (pinouts not public)
    "vcore": [(76.5, 32, 99, 74), (42, 96, 99, 117), (76, 76, 99, 95), (8, 78, 11.5, 112),
              (42, 119, 151, 136)],  # overflow: the real inductors and 7343 bulk caps are large
    "aux": [(101, 92, 151, 117), (152, 30, 158, 88), (152, 89, 158, 130), (42, 119, 151, 136),
            (8, 138, 151, 146), (18, 119, 40, 136),  # bottom strip (fan, key, LED), then beside the DC jack
            (8, 148, 152, BOARD_H - 2),  # strip added with the real inductors and bulk capacitors
            (8, 9, 40, 74), (42, 96, 99, 117), (76, 76, 99, 95), (14, 78, 40, 117)],  # then what other groups left
    "boot": [(42, 119, 151, 136), (101, 92, 151, 117), (8, 138, 151, 146), (18, 119, 40, 136)],  # crystals and flash: to move next to the SoC once its footprint exists
}
EDGE_Y = {"usb": (88.0, 104.0), "dc": 122.0}  # left-edge connectors: USB-C 1 (laptop), USB-C 2, 12 V jack
# No case yet (2026-10-31): the left edge is the front. Side-operated key and side-view LED face out of it, so they
# work on the bare board and a case button or light pipe can reach them later. Fan header on the top edge by the SoC.
FRONT = {"EVQP7A01P": 62.0, "EASV3015RGBA0": 68.0}  # value -> y on the left edge
FAN_HEADER = ("FAN_4P_2D54", 84.0, 3.0)  # value, x, y (centre), row along the top edge


def mm(x: float, y: float) -> "pcbnew.VECTOR2I":
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def export_netlist(sch: Path, out: Path) -> str:
    subprocess.run([str(CLI), "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out), str(sch)],
                   check=True, capture_output=True)
    return out.read_text(encoding="utf-8")


def parse_netlist(text: str):
    comps = {}
    for chunk in re.split(r"\(comp\s+\(ref", text)[1:]:
        ref = re.match(r'\s*"([^"]*)"', chunk).group(1)
        fp = re.search(r'\(footprint "([^"]*)"\)', chunk)
        comps[ref] = dict(
            value=re.search(r'\(value "([^"]*)"\)', chunk).group(1),
            footprint=fp.group(1) if fp else "",
            sheetname=re.search(r'\(sheetpath\s+\(names "([^"]*)"\)', chunk).group(1).strip("/"),
            sheet=re.search(r'\(sheetpath\s+\(names "[^"]*"\)\s+\(tstamps "([^"]*)"\)', chunk).group(1),
            uuid=re.search(r'\)\s*\(tstamps "([^"]*)"\)', chunk).group(1),
        )
    nets = {}
    for chunk in re.split(r"\(net\s+\(code", text.split("(nets", 1)[1])[1:]:
        name = re.search(r'\(name "([^"]*)"\)', chunk).group(1)
        nets[name] = re.findall(r'\(node\s+\(ref "([^"]*)"\)\s+\(pin "([^"]*)"\)', chunk)
    return comps, nets


def load_fp(lib_fp: str):
    lib, name = lib_fp.split(":", 1)
    # Moexa_FP: our own footprints (tools/gen_footprints.py), kept beside the board
    path = KICAD_DIR / "moexa.pretty" if lib == "Moexa_FP" else SHARE / "footprints" / f"{lib}.pretty"
    fp = pcbnew.FootprintLoad(str(path), name)
    if fp is None:
        raise FileNotFoundError(lib_fp)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))  # FootprintLoad leaves the library name empty
    return fp


def add_rect(board, x0, y0, x1, y1, layer, width=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(mm(x0, y0))
    s.SetEnd(mm(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    board.Add(s)


def add_text(board, x, y, text, layer=pcbnew.Cmts_User, size=1.2):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(mm(x, y))
    t.SetLayer(layer)
    t.SetTextSize(mm(size, size))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(t)


def group_of(sheet: str) -> str:
    if sheet in ("SoC PCIe", "NVMe x2") or sheet.startswith("Power: SSD sideband"):
        return "pcie"  # slot sideband shifters and slot power next to the slots
    if sheet.startswith("Memory") or sheet == "Power memory rails":
        return "memory"
    if "boot" in sheet:
        return "boot"
    if sheet.startswith("Power: SoC"):
        return "socpwr"  # SoC supply decoupling: as close around the SoC as the keep-outs allow
    if "USB-C" in sheet or "DC input" in sheet:
        return "input"
    if "VCORE" in sheet:
        return "vcore"
    return "aux"


def fp_box(fp):
    """Courtyard box (x0, y0, x1, y1) of a footprint at the origin, in mm."""
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    if str(fp.GetFPID().GetLibNickname()).startswith("Connector"):
        bb.Merge(fp.Reference().GetBoundingBox())  # header labels sit outside the courtyard: keep them off pads
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


SKY: dict[tuple, list] = {}  # zone -> skyline [(x0, x1, y)]: zones shared by several groups fill in turn
OBSTACLES: list[tuple] = []  # boxes no packed part may touch: edge connectors, sockets, holes, keep-outs


def hits(x0, y0, x1, y1):
    return [o for o in OBSTACLES if x0 < o[2] and o[0] < x1 and y0 < o[3] and o[1] < y1]


def sky_fit(zone: tuple, w: float, h: float):
    """Lowest, then leftmost, (x, y) where a w x h box sits on the zone's skyline; None if it does not fit."""
    zx0, zy0, zx1, zy1 = zone
    segs = SKY.setdefault(zone, [(zx0, zx1, zy0)])
    best = None
    for x in sorted({s[0] for s in segs} | {s[1] - w for s in segs}):
        if x < zx0 - 1e-9 or x + w > zx1 + 1e-9:
            continue
        y = max(s[2] for s in segs if s[0] < x + w - 1e-9 and s[1] > x + 1e-9)
        while hits(x, y, x + w, y + h):  # step below whatever is in the way
            y = max(o[3] for o in hits(x, y, x + w, y + h))
        if y + h <= zy1 + 1e-9 and (best is None or (y + h, x) < (best[1] + h, best[0])):
            best = (x, y)
    return best


def sky_add(zone: tuple, x: float, w: float, top: float):
    """Raise the skyline to `top` over [x, x + w]."""
    out = []
    for s0, s1, y in SKY[zone]:
        if s1 <= x or s0 >= x + w:
            out.append((s0, s1, y))
            continue
        if s0 < x:
            out.append((s0, x, y))
        if s1 > x + w:
            out.append((x + w, s1, y))
    out.append((x, x + w, top))
    out.sort()
    merged = [out[0]]
    for s in out[1:]:  # join neighbours at the same height
        if abs(s[2] - merged[-1][2]) < 1e-9 and abs(s[0] - merged[-1][1]) < 1e-9:
            merged[-1] = (merged[-1][0], s[1], s[2])
        else:
            merged.append(s)
    SKY[zone] = merged


def pack(refs: list[str], zones: list[tuple], boxes: dict) -> dict[str, tuple[float, float, float]]:
    """Skyline-pack footprints, tallest first, each into the first of the zones where it fits; raise if not."""
    out = {}
    order = sorted(refs, key=lambda r: (-(boxes[r][3] - boxes[r][1]), -(boxes[r][2] - boxes[r][0]), r))
    for ref in order:
        bx0, by0, bx1, by1 = boxes[ref]
        w, h = bx1 - bx0 + GAP, by1 - by0 + GAP
        for zone in zones:
            spot = sky_fit(zone, w, h)
            if spot:
                break
        else:
            raise ValueError(f"zones full: {len(out)} of {len(refs)} placed ({ref} {w:.1f} x {h:.1f} mm)")
        x, y = spot
        sky_add(zone, x, w, y + h)
        out[ref] = (x - bx0 + GAP / 2, y - by0 + GAP / 2, 0.0)
    return out


def crystal_parts(comps: dict, nets: dict) -> set[str]:
    """The SoC crystals and the parts on their two crystal pins (load capacitors): they belong beside the SoC."""
    xtal = {r for r, c in comps.items() if c["footprint"].startswith("Crystal:")}
    near = set(xtal)
    for nodes in nets.values():
        if any(r in xtal and p in ("1", "3") for r, p in nodes):
            near |= {r for r, _ in nodes if r.startswith("C")}
    return near


def placement(comps: dict, boxes: dict, nets: dict) -> dict[str, tuple[float, float, float]]:
    """(x, y, rotation) per reference, by floorplan zone."""
    pos = {ref: (*xy, 0.0) for ref, xy in SOCKETS.items()}
    groups: dict[str, list[str]] = {}
    near_soc = crystal_parts(comps, nets)
    for ref, c in comps.items():
        if c["footprint"] and ref not in pos and ref not in FIXED:
            groups.setdefault("xtal" if ref in near_soc else group_of(c["sheetname"]), []).append(ref)
    SKY.clear()
    for g in ("xtal", "pcie", "memory", "socpwr", "input", "vcore", "boot", "aux"):  # the SoC ring fills before the overflow zones
        if g in groups:
            pos.update(pack(groups[g], ZONES[g], boxes))
    return pos


FIXED = set()  # references placed by hand in build() (the USB-C receptacle)


def build(sch: Path = KICAD_DIR / "moexa_board.kicad_sch", out: Path = PCB) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        comps, nets = parse_netlist(export_netlist(sch, Path(tmp) / "board.net"))

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(COPPER_LAYERS)
    # HDI-class rules for a 10-layer board: TI's WQFN footprint uses 0.2 mm thermal vias.
    board.GetDesignSettings().m_MinThroughDrill = pcbnew.FromMM(0.2)
    netinfo = {}
    for name in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        netinfo[name] = n
    pad_net = {(ref, pin): name for name, nodes in nets.items() for ref, pin in nodes}

    # Load every footprint first: packing needs their courtyard sizes.
    fps, skipped = {}, []
    for ref, c in sorted(comps.items()):
        if not c["footprint"]:
            skipped.append(ref)  # P1, LPDDR5, regulators and inductors without a chosen package; power flags
            continue
        fp = load_fp(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(f"{c['sheet']}{c['uuid']}"))
        fps[ref] = fp
    boxes = {ref: fp_box(fp) for ref, fp in fps.items()}

    # Outside connectors on the left edge (decided 2026-10-30: 12 V jack + USB-C 1 laptop + USB-C 2 spare).
    usb = sorted((r for r, c in comps.items() if c["footprint"].startswith("Connector_USB")),
                 key=lambda r: comps[r]["sheetname"])
    for ref, y in zip(usb, EDGE_Y["usb"]):
        FIXED.add(ref)
        fp = fps[ref]
        fp.SetOrientationDegrees(270)
        fp.SetPosition(mm(0, 0))
        pads = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        if pcbnew.ToMM(pads["A1"].x) < 0:  # signal pads must be inboard of the opening (footprint +Y side)
            fp.SetOrientationDegrees(90)
        fp.SetPosition(mm(5.25, y))  # fab body front (5.23 mm from origin) flush with the edge
    for ref in (r for r, c in comps.items() if c["footprint"].startswith("Connector_BarrelJack")):
        FIXED.add(ref)
        fp = fps[ref]
        best = None
        for rot in (0, 90, 180, 270):  # pads inboard, so the plug opening faces out of the left edge
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(mm(0, 0))
            mean_x = sum(pcbnew.ToMM(p.GetPosition().x) for p in fp.Pads()) / max(1, len(list(fp.Pads())))
            if best is None or mean_x > best[0]:
                best = (mean_x, rot)
        fp.SetOrientationDegrees(best[1])
        fp.SetPosition(mm(0, 0))
        left = pcbnew.ToMM(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetLeft())
        fp.SetPosition(mm(-left + 0.3, EDGE_Y["dc"]))  # courtyard just inside the edge

    # Key and status LED on the front (left) edge: body, knob or lens towards the edge.
    for ref in (r for r, c in comps.items() if c["value"] in FRONT and r in fps):
        FIXED.add(ref)
        fp = fps[ref]
        best = None
        for rot in (0, 90, 180, 270):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(mm(0, 0))
            bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            pads = list(fp.Pads())
            px = sum(pcbnew.ToMM(q.GetPosition().x) for q in pads) / len(pads)
            reach = px - pcbnew.ToMM(bb.GetCenter().x)  # > 0: the body sticks out past the pads on the -x side
            if best is None or reach > best[0]:
                best = (reach, rot)
        fp.SetOrientationDegrees(best[1])
        fp.SetPosition(mm(0, 0))
        left = pcbnew.ToMM(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetLeft())
        fp.SetPosition(mm(-left + 0.3, FRONT[comps[ref]["value"]]))
        fp.Reference().SetVisible(False)  # its label would sit past the board edge
    for ref in (r for r, c in comps.items() if c["value"] == FAN_HEADER[0] and r in fps):
        FIXED.add(ref)
        fps[ref].SetOrientationDegrees(90)  # pin row along the top edge
        fps[ref].SetPosition(mm(0, 0))
        bb = fps[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        cx, cy = pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y)
        fps[ref].SetPosition(mm(FAN_HEADER[1] - cx, FAN_HEADER[2] - cy))

    # LPDDR5 packages (Micron 315-ball LFBGA, 12.4 x 15 mm) at the centres of their boxes beside the SoC.
    for ref, (x0, y0, x1, y1) in DRAM_BOXES.items():
        if ref in fps:
            FIXED.add(ref)
            fps[ref].SetPosition(mm((x0 + x1) / 2, (y0 + y1) / 2))

    # Everything the packer must keep clear of (courtyards, holes, card areas, keep-out boxes).
    OBSTACLES.clear()
    for ref in FIXED - set(DRAM_BOXES):  # DRAM boxes are added below as keep-outs
        bb = fps[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        OBSTACLES.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                          pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
    for ref, (sx, sy) in SOCKETS.items():
        bx0, by0, bx1, by1 = boxes[ref]
        OBSTACLES.append((sx + bx0, sy + by0, sx + bx1, sy + by1))
        OBSTACLES.append((sx - 11, sy, sx + 11, sy + M2_CARD_LEN))  # the SSD card itself
    for x, y in ((MOUNT_INSET, MOUNT_INSET), (BOARD_W - MOUNT_INSET, MOUNT_INSET),
                 (MOUNT_INSET, BOARD_H - MOUNT_INSET), (BOARD_W - MOUNT_INSET, BOARD_H - MOUNT_INSET)):
        OBSTACLES.append((x - 3.6, y - 3.6, x + 3.6, y + 3.6))  # M3 hole courtyard
    for sx, sy in SOCKETS.values():
        y = sy + M2_CARD_LEN - 2.0
        OBSTACLES.append((sx - 2.6, y - 2.6, sx + 2.6, y + 2.6))  # M2 standoff courtyard
    OBSTACLES.extend([SOC_BOX, *DRAM_BOXES.values()])
    pos = placement(comps, boxes, nets)
    placed = []
    for ref, fp in fps.items():
        if ref not in FIXED:
            x, y, rot = pos[ref]
            fp.SetPosition(mm(x, y))
            fp.SetOrientationDegrees(rot)
            if not ref.startswith("J"):
                fp.Reference().SetVisible(False)  # dense packing: references stay on the fab layer
        board.Add(fp)
        for pad in fp.Pads():
            name = pad_net.get((ref, pad.GetNumber()))
            if name:
                pad.SetNet(netinfo[name])
        placed.append(ref)

    # Outline and mounting holes (M3, inset from the corners).
    add_rect(board, 0, 0, BOARD_W, BOARD_H, pcbnew.Edge_Cuts, 0.1)
    for i, (x, y) in enumerate(((MOUNT_INSET, MOUNT_INSET), (BOARD_W - MOUNT_INSET, MOUNT_INSET),
                                (MOUNT_INSET, BOARD_H - MOUNT_INSET), (BOARD_W - MOUNT_INSET, BOARD_H - MOUNT_INSET))):
        h = load_fp("MountingHole:MountingHole_3.2mm_M3")
        h.SetReference(f"H{i + 1}")
        h.Reference().SetVisible(False)
        h.SetPosition(mm(x, y))
        board.Add(h)

    # M.2 2280 card areas and standoffs (M2). Standoff offset is approximate:
    # verify against the TE socket drawing before layout freeze.
    for i, (ref, (sx, sy)) in enumerate(SOCKETS.items()):
        add_rect(board, sx - 11, sy, sx + 11, sy + M2_CARD_LEN, pcbnew.Dwgs_User, 0.12)
        add_text(board, sx - 10, sy + 40, f"{ref}: M.2 2280 card area", pcbnew.Dwgs_User)
        h = load_fp("MountingHole:MountingHole_2.2mm_M2")
        h.SetReference(f"H{5 + i}")
        h.SetPosition(mm(sx, sy + M2_CARD_LEN - 2.0))
        board.Add(h)

    # Keep-outs for parts without footprints yet (sizes are placeholders).
    add_rect(board, *SOC_BOX, pcbnew.Cmts_User, 0.15)
    add_text(board, SOC_BOX[0] + 1, SOC_BOX[1] + 1, "U1 CIX P1 (package drawing TBD;\nsize is a placeholder)")
    for ref, box in DRAM_BOXES.items():
        add_rect(board, *box, pcbnew.Cmts_User, 0.15)
        add_text(board, box[0] + 0.5, box[1] + 1, f"{ref} LPDDR5 16 GB" if ref in fps
                 else f"{ref} LPDDR5\nx32 16 GB\nfootprint TBD", size=1.0)
    add_rect(board, *VCORE_BOX, pcbnew.Cmts_User, 0.15)
    add_text(board, VCORE_BOX[0] + 0.5, VCORE_BOX[1] + 1, "Core inductors + bulk caps;\npower stages: footprints TBD", size=1.0)
    for name, zones in ZONES.items():
        for z in zones:
            add_rect(board, *z, pcbnew.Dwgs_User, 0.05)
        add_text(board, zones[0][0], zones[0][1] - 1.2, f"zone: {name}", pcbnew.Dwgs_User, size=0.8)
    add_text(board, 2, BOARD_H + 3,
             f"Moexa Board v2 PCB draft 0 - placement only, not routed. {BOARD_W:g} x {BOARD_H:g} mm, top side only, "
             f"{COPPER_LAYERS} layers (targets). Generated by Moexa_Board/tools/gen_pcb.py.", size=1.5)

    out.parent.mkdir(parents=True, exist_ok=True)
    board.Save(str(out))
    return dict(placed=placed, skipped=skipped, nets=len(nets))


if __name__ == "__main__":
    result = build()
    print(f"placed {len(result['placed'])} footprints, {result['nets']} nets; "
          f"no footprint yet: {', '.join(r for r in result['skipped'] if not r.startswith('#'))}")
    sys.exit(0)
