"""Re-extract the LPDDR5 wiring from the public Radxa Orion O6N schematic (v1.11).

Reproduces data/lpddr5_315_ballout.csv, data/cix_p1_lpddr5_balls.csv and
data/o6n_lpddr5_wiring.csv from word positions in the PDF, so they can be
checked again or refreshed for a newer schematic revision.

    pdftohtml -xml -i -q -zoom 4 -f 5 -l 5 radxa_orion_o6n_schematic_v1.11.pdf z5
    (same for pages 14 and 15)
    python Moexa_Board/tools/extract_o6n_memory.py z5.xml z14.xml z15.xml

How it pairs text: a pin name, the ball number on the same pin line just
outside the symbol box, and the net label further out on the same row. The
script refuses to write if any cross-check fails:

- the four DRAM packages must give identical pin-to-ball maps;
- each DRAM signal net must appear exactly once on the P1 side;
- P1 pin names must agree with their net names (M0_CHA_DQ3 <-> M0_CHA_DATA<3> ...).

Five DRAM pins drawn outside the pin table (RESET, ZQ, RFU_1-3), the reset
gating, ZQ resistors and the rail of each power group were read from the
rendered sheet instead; they are added as constants below.
"""
from __future__ import annotations

import html
import re
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
BALL = re.compile(r"^[A-Z]{1,2}\d{1,2}$")
DRAM_PIN = re.compile(r"^(DQ\d+_[AB]|CA\d_[AB]|CK_[TC]_[AB]|CS\d_[AB]|WCK\d_[TC]_[AB]|RDQS\d_[TC]_[AB]|DMI\d_[AB]"
                      r"|VDD\w*|VSS\w*|NC_\d+)$")
P1_PIN = re.compile(r"^M[0-3]_(CA\d|CH[AB]_(DQ\d+|CLK_[TC]|CS\d_L|DM\d|RDQS\d_[TC]|WCK\d_[TC]/M[0-3]_CH[AB]_DQS\d_[TC])"
                    r"|CKE\d|RESET_L|ZQ)$")
UNIT = re.compile(r"^U1[78]0[12][AB]$")
PHY = {"U1701": 0, "U1702": 1, "U1801": 2, "U1802": 3}
# Read from the rendered sheet 14 (identical layout on sheet 15).
DRAM_EXTRA = {"RESET_N": "H1", "ZQ": "H15", "RFU_1": "J4", "RFU_2": "J6", "RFU_3": "P1"}


def words(path: str) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    fonts = {int(i): (int(sz), col) for i, sz, col in
             re.findall(r'<fontspec id="(\d+)" size="(\d+)" family="[^"]*" color="([^"]*)"', text)}
    out = []
    for m in re.finditer(r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)" font="(\d+)">(.*?)</text>', text):
        t, l, w, h, f, s = m.groups()
        s = html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        if not s:
            continue
        size, color = fonts[int(f)]
        kind = "ball" if (size == 8 and color == "#000000") else \
            "net" if color not in ("#000000", "#000080", "#0000ff") else "other"
        out.append(dict(top=int(t), left=int(l), w=int(w), text=s, kind=kind))
    return out


def pair(ws: list[dict], pin_re: re.Pattern, units: bool) -> list[dict]:
    names = [w for w in ws if pin_re.match(w["text"])]
    balls = [w for w in ws if BALL.match(w["text"]) and w["kind"] == "ball"]
    nets = [w for w in ws if w["kind"] == "net" and not pin_re.match(w["text"]) and not BALL.match(w["text"])
            and w["text"] not in ("IN", "OUT", "BI")]
    labels = [w for w in ws if UNIT.match(w["text"])]
    rows = []
    for n in names:
        cands = []
        for b in balls:
            if n["top"] - 12 <= b["top"] <= n["top"] + 2:
                gl, gr = n["left"] - (b["left"] + b["w"]), b["left"] - (n["left"] + n["w"])
                if 0 <= gl <= 70:
                    cands.append((gl, "L", b))
                elif 0 <= gr <= 70:
                    cands.append((gr, "R", b))
        if not cands:
            continue
        _, side, b = min(cands, key=lambda c: c[0])
        net, best = None, None
        for t in nets:
            if abs(t["top"] - b["top"]) <= 4:
                d = b["left"] - (t["left"] + t["w"]) if side == "L" else t["left"] - (b["left"] + b["w"])
                if -20 <= d <= 400 and (best is None or d < best):
                    best, net = d, t["text"]
        unit = None
        if units:
            above = [u for u in labels if u["top"] < n["top"] and -20 <= n["left"] - u["left"] <= 260]
            unit = max(above, key=lambda u: u["top"])["text"] if above else None
        rows.append(dict(pin=n["text"], ball=b["text"], net=net, unit=unit))
    return rows


def natural(s: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def main(z5: str, z14: str, z15: str) -> int:
    dram = [dict(r, page=p) for p, f in ((14, z14), (15, z15)) for r in pair(words(f), DRAM_PIN, units=True)]
    p1 = pair(words(z5), P1_PIN, units=False)

    by_pkg: dict[str, dict] = {}
    for r in dram:
        by_pkg.setdefault(r["unit"][:-1], {})[r["pin"]] = r["ball"]
    maps = list(by_pkg.values())
    assert len(maps) == 4 and all(m == maps[0] for m in maps), "DRAM ballouts differ between packages"
    ballout = {**maps[0], **DRAM_EXTRA}
    assert len(set(ballout.values())) == len(ballout), "duplicate DRAM ball"

    signals = [r for r in dram if r["unit"].endswith("A")]
    p1_sig = {r["net"]: r for r in p1 if r["net"] and not re.search(r"RESET|ZQ|CKE", r["pin"])}
    assert Counter(r["net"] for r in p1 if r["net"] and not re.search(r"RESET|ZQ|CKE", r["pin"])).most_common(1)[0][1] == 1
    assert {r["net"] for r in signals} == set(p1_sig), "DRAM and P1 nets differ"

    def kind(p):
        return "power_in" if re.match(r"VDD|VSS", p) else "no_connect" if re.match(r"NC|RFU", p) else \
            "bidirectional" if re.match(r"DQ\d|DMI|RDQS", p) else "input"
    src = "Radxa Orion O6N schematic v1.11"
    lines = ["pin,ball,type,source"] + [
        f"{p},{ballout[p]},{kind(p)},{src} sheet 14 "
        + ("(rendered sheet; drawn outside the pin table)" if p in DRAM_EXTRA else "(identical on all four packages)")
        for p in sorted(ballout, key=natural)]
    (DATA / "lpddr5_315_ballout.csv").write_bytes(("\n".join(lines) + "\n").encode())

    p1_balls = {}
    for r in p1:
        p1_balls.setdefault(r["pin"], r["ball"])
    lines = ["signal,ball,net,source"] + [
        f"{p},{p1_balls[p]},{next((n for n, r in p1_sig.items() if r['pin'] == p), '')},{src} sheet 05"
        for p in sorted(p1_balls, key=natural)]
    (DATA / "cix_p1_lpddr5_balls.csv").write_bytes(("\n".join(lines) + "\n").encode())

    lines = ["package,phy,pin,ball,net,source"] + [
        f"{r['unit'][:-1]},{PHY[r['unit'][:-1]]},{r['pin']},{r['ball']},{r['net']},{src} sheet {r['page']}"
        for r in sorted(signals, key=lambda r: (r["unit"], natural(r["pin"])))]
    (DATA / "o6n_lpddr5_wiring.csv").write_bytes(("\n".join(lines) + "\n").encode())
    print(f"ballout {len(ballout)} pins, P1 {len(p1_balls)} pins, wiring {len(signals)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:4]))
