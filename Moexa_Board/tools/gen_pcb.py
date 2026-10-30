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
    caps = sorted((r for r, c in comps.items() if r.startswith("C") and c["value"].startswith("220nF")),
                  key=lambda r: int(r[1:]))
    # AC-coupling caps: one column per slot, between the SoC area and the sockets.
    for i, ref in enumerate(caps):
        slot, k = divmod(i, 8)
        pos[ref] = (58.0 + 7.0 * slot, 20.0 + 3.0 * k, 90.0)
    # Slot decoupling: beside each socket, outside the card area.
    dec = sorted((r for r, c in comps.items() if r.startswith("C") and r not in caps), key=lambda r: int(r[1:]))
    for i, ref in enumerate(dec):
        slot, k = divmod(i, 3)
        sx, sy = SOCKETS[f"J{slot + 1}"]
        pos[ref] = (sx - 14.0, sy + 2.0 + 4.0 * k, 90.0)
    # Clock and REXT resistors near the SoC keep-out.
    res = sorted((r for r in comps if r.startswith("R")), key=lambda r: int(r[1:]))
    for i, ref in enumerate(res):
        row, col = divmod(i, 6)
        pos[ref] = (12.0 + 3.0 * col, 72.0 + 3.0 * row, 0.0)
    return pos


def build(sch: Path = KICAD_DIR / "moexa_board.kicad_sch", out: Path = PCB) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        comps, nets = parse_netlist(export_netlist(sch, Path(tmp) / "board.net"))

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(COPPER_LAYERS)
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
    add_rect(board, 15, 25, 45, 55, pcbnew.Cmts_User, 0.15)
    add_text(board, 16, 26, "U1 CIX P1 (package drawing TBD;\nsize is a placeholder)")
    for i, y0 in enumerate((8, 58)):
        add_rect(board, 15, y0, 45, y0 + 13, pcbnew.Cmts_User, 0.15)
        add_text(board, 16, y0 + 1, f"LPDDR5 315-ball package {i + 1} (32 GB)\nfootprint TBD")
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
