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

# Targets (not derived from any datasheet): outline, copper layers.
BOARD_W, BOARD_H = 130.0, 100.0
COPPER_LAYERS = 10  # placeholder until the P1 package and LPDDR5 guidelines are known
# Socket positions (socket footprint origin). Cards extend +Y about 80 mm.
SOCKETS = {"J1": (82.0, 10.0), "J2": (110.0, 10.0)}
M2_CARD_LEN = 80.0  # M.2 type 2280 card length
MOUNT_INSET = 4.0
STAGING_X = BOARD_W + 30.0  # unplaced power parts wait to the right of the outline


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
    fp = pcbnew.FootprintLoad(str(SHARE / "footprints" / f"{lib}.pretty"), name)
    if fp is None:
        raise FileNotFoundError(lib_fp)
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


def placement(comps: dict) -> dict[str, tuple[float, float, float]]:
    """(x, y, rotation) per reference. Groups follow the schematic sheets."""
    pos = {ref: (*xy, 0.0) for ref, xy in SOCKETS.items()}

    def on(sheet, prefix=None, value=None, exclude_value=None):
        refs = [r for r, c in comps.items() if c["sheetname"] == sheet and c["footprint"]
                and (prefix is None or re.match(prefix + r"\d", r))
                and (value is None or c["value"].startswith(value))
                and (exclude_value is None or not c["value"].startswith(exclude_value))]
        return sorted(refs, key=lambda r: (re.match(r"\D+", r).group(0), int(re.search(r"\d+", r).group(0))))

    # AC-coupling caps: one column per slot, between the SoC area and the sockets.
    for i, ref in enumerate(on("NVMe x2", "C", value="220nF")):
        slot, k = divmod(i, 8)
        pos[ref] = (58.0 + 7.0 * slot, 20.0 + 3.0 * k, 90.0)
    # Slot decoupling: beside each socket, outside the card area.
    for i, ref in enumerate(on("NVMe x2", "C", exclude_value="220nF")):
        slot, k = divmod(i, 3)
        sx, sy = SOCKETS[f"J{slot + 1}"]
        pos[ref] = (sx - 14.0, sy + 2.0 + 4.0 * k, 90.0)
    # Clock and REXT resistors between the SoC and the sockets.
    for i, ref in enumerate(on("SoC PCIe", "R")):
        row, col = divmod(i, 4)
        pos[ref] = (54.0 + 3.5 * col, 64.0 + 3.0 * row, 0.0)
    # Memory ZQ resistors and reset gating, in a column beside the SoC per memory sheet.
    for col, sheet in enumerate(("Memory PHY0-1", "Memory PHY2-3")):
        for i, ref in enumerate(on(sheet)):
            pos[ref] = (5.0 + 6.0 * col, 28.0 + 5.0 * i, 0.0)
    # Memory PMIC passives: a block below the clock resistors (the SC6301 footprint is TBD).
    for i, ref in enumerate(on("Power memory rails")):
        row, col = divmod(i, 5)
        pos[ref] = (52.0 + 4.0 * col, 74.0 + 3.6 * row, 0.0)
    # Power-tree parts (USB-C input and the O6N regulators): a staging area beside the board, one
    # block per sheet, until the floorplan is decided. They are not placed on the board yet.
    y, big_x = 20.0, STAGING_X
    for sheet in sorted({c["sheetname"] for c in comps.values() if c["sheetname"].startswith("Power:")}):
        refs = on(sheet)
        large = [r for r in refs if comps[r]["footprint"].startswith(("Connector_USB", "Package_DFN_QFN"))]
        for ref in large:  # connectors and QFNs in their own row above the grid
            pos[ref] = (big_x, 0.0, 0.0)
            big_x += 20.0
        small = [r for r in refs if r not in large]
        for i, ref in enumerate(small):
            row, col = divmod(i, 20)
            pos[ref] = (STAGING_X + 5.0 * col, y + 5.0 * row, 0.0)
        y += 5.0 * ((len(small) + 19) // 20) + 12.0
    missing = [r for r, c in comps.items() if c["footprint"] and r not in pos]
    if missing:
        raise ValueError(f"no placement rule for {missing}")
    return pos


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

    pos = placement(comps)
    placed, skipped = [], []
    for ref, c in sorted(comps.items()):
        if not c["footprint"]:
            skipped.append(ref)  # CIX P1 (package not public); power flags have no footprint
            continue
        fp = load_fp(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(f"{c['sheet']}{c['uuid']}"))
        x, y, rot = pos[ref]
        fp.SetPosition(mm(x, y))
        fp.SetOrientationDegrees(rot)
        if ref.startswith("Q"):  # SOT-323 reference sits on its own outline at this text size
            fp.Reference().SetPosition(mm(x + 2.8, y))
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

    # Keep-outs for parts without footprints yet.
    add_rect(board, 16, 31, 48, 61, pcbnew.Cmts_User, 0.15)
    add_text(board, 17, 32, "U1 CIX P1 (package drawing TBD;\nsize is a placeholder)")
    # Four x32 LPDDR5 packages, two above and two below the SoC (sizes are placeholders).
    for ref, (x0, y0) in zip(("U2", "U3", "U4", "U5"), ((16, 9), (33, 9), (16, 66), (33, 66))):
        add_rect(board, x0, y0, x0 + 15, y0 + 18, pcbnew.Cmts_User, 0.15)
        add_text(board, x0 + 0.5, y0 + 1, f"{ref} LPDDR5\nx32 16 GB\nfootprint TBD", size=1.0)
    add_text(board, 2, BOARD_H + 3,
             f"Moexa Board v2 PCB draft 0 - placement only, not routed. {BOARD_W:g} x {BOARD_H:g} mm and "
             f"{COPPER_LAYERS} layers are targets. Generated by Moexa_Board/tools/gen_pcb.py.", size=1.5)

    out.parent.mkdir(parents=True, exist_ok=True)
    board.Save(str(out))
    return dict(placed=placed, skipped=skipped, nets=len(nets))


if __name__ == "__main__":
    result = build()
    print(f"placed {len(result['placed'])} footprints, {result['nets']} nets; "
          f"no footprint yet: {', '.join(r for r in result['skipped'] if not r.startswith('#'))}")
    sys.exit(0)
