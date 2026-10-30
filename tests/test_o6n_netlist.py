"""Tests for the O6N schematic netlist recovery (Moexa_Board/tools/o6n_netlist.py).

A tiny synthetic sheet in the same drawing style as the Radxa PDF: a resistor between
a +5V power symbol and a ground symbol, with a wire label on a second net.
"""

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Moexa_Board" / "tools"))
sys.dont_write_bytecode = True
import o6n_netlist  # noqa: E402

WIRE = 'stroke="rgb(50.19989%, 0%, 25.099182%)"'
RED = 'stroke="rgb(100%, 0%, 0%)"'
BLUE = 'stroke="rgb(0%, 0%, 100%)"'


def path(color, *pts):
    d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
    return f'<path fill="none" {color} d="{d}"/>'


def svg(*paths):
    return ('<svg width="841.89" height="595.276" viewBox="0 0 841.89 595.276">'
            + "".join(paths) + "</svg>")


def xml(*words):
    # pdftohtml -xml at 1 unit per point: page width 841 wide.
    fonts = ('<fontspec id="1" size="8" family="A" color="#000080"/>'
             '<fontspec id="2" size="8" family="A" color="#ff0000"/>'
             '<fontspec id="3" size="8" family="A" color="#000000"/>')
    body = "".join(f'<text top="{t}" left="{l}" width="{w}" height="4" font="{f}">{s}</text>'
                   for t, l, w, f, s in words)
    return f'<page number="1" height="595" width="842">{fonts}{body}</page>'


class RecoverTests(unittest.TestCase):
    def recover(self, svg_text, xml_text):
        with tempfile.TemporaryDirectory() as tmp:
            s, x = Path(tmp) / "p.svg", Path(tmp) / "z.xml"
            s.write_text(svg_text, encoding="utf-8")
            x.write_text(xml_text, encoding="utf-8")
            return o6n_netlist.recover(str(s), str(x))

    def test_resistor_between_power_and_ground(self):
        # Vertical resistor at x=100: zigzag body from y=110 to y=120, stubs to y=105 and y=125.
        zig = [(100, 110), (102, 111.5), (98, 113.5), (102, 115.5), (98, 117.5), (100, 120)]
        parts = [
            path(BLUE, *zig),
            path(RED, (100, 110), (100, 105)),          # pin stub, top
            path(RED, (100, 120), (100, 125)),          # pin stub, bottom
            path(WIRE, (100, 105), (100, 95)),          # wire up to the power symbol
            path(RED, (100, 95), (100, 90)),            # power symbol stem ...
            path(RED, (97.5, 90), (102.5, 90)),         # ... and bar
            path(WIRE, (100, 125), (100, 130)),         # wire down to ground
            path(RED, (95, 130), (105, 130)),           # ground: three stacked bars
            path(RED, (96.5, 131.5), (103.5, 131.5)),
            path(RED, (98, 133), (102, 133)),
        ]
        words = [(84, 95, 6, 3, "+5V"), (112, 104, 6, 1, "R1"), (116, 104, 10, 1, "10K 1%")]
        res = self.recover(svg(*parts), xml(*words))
        (r1,) = [p for p in res["parts"] if p["ref"] == "R1"]
        self.assertEqual(r1["value"], "10K 1%")
        self.assertEqual(sorted(p["net"] for p in r1["pins"]), ["+5V", "GND"])

    def test_wire_label_names_a_net_and_crossing_is_not_a_join(self):
        zig = [(200, 110), (202, 111.5), (198, 113.5), (202, 115.5), (198, 117.5), (200, 120)]
        parts = [
            path(BLUE, *zig),
            path(RED, (200, 110), (200, 105)),
            path(RED, (200, 120), (200, 125)),
            path(WIRE, (200, 105), (240, 105)),         # labelled net
            path(WIRE, (220, 95), (220, 125)),          # crosses the labelled wire without a dot
            path(WIRE, (200, 125), (210, 125)),
        ]
        words = [(100, 225, 20, 2, "EN_SIGNAL"), (112, 204, 6, 1, "R2"), (116, 204, 6, 1, "0R")]
        res = self.recover(svg(*parts), xml(*words))
        (r2,) = [p for p in res["parts"] if p["ref"] == "R2"]
        nets = sorted(p["net"] for p in r2["pins"])
        self.assertIn("EN_SIGNAL", nets)
        self.assertEqual(len(set(nets)), 2)

    def test_on_segment(self):
        self.assertTrue(o6n_netlist.on_segment((5, 0), (0, 0), (10, 0)))
        self.assertFalse(o6n_netlist.on_segment((5, 1), (0, 0), (10, 0)))


if __name__ == "__main__":
    unittest.main()
