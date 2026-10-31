"""Tests for the Moexa Board v2 schematic generator (ADR 0016).

The pure checks always run. The KiCad checks (ERC and netlist connectivity)
run when kicad-cli and the KiCad library are installed, and are skipped otherwise.
"""

import csv
from collections import Counter
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Moexa_Board" / "tools"))
sys.dont_write_bytecode = True
import gen_kicad  # noqa: E402

KICAD_CLI = shutil.which("kicad-cli") or str(gen_kicad.DEFAULT_SHARE.parent.parent / "bin" / "kicad-cli.exe")
HAVE_KICAD = Path(KICAD_CLI).exists() and (gen_kicad.DEFAULT_SHARE / "symbols").exists()


def parse_nets(netlist: str) -> dict[str, set[tuple[str, str]]]:
    nets = {}
    for chunk in re.split(r"\(net\s+\(code", netlist)[1:]:
        name = re.search(r'\(name "([^"]*)"\)', chunk).group(1)
        nets[name] = set(re.findall(r'\(node\s+\(ref "([^"]*)"\)\s+\(pin "([^"]*)"\)', chunk))
    return nets


class BallMapTests(unittest.TestCase):
    def test_ball_map_is_complete_and_unique(self):
        with gen_kicad.BALLS_CSV.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 83)  # 64 lane pins + 3 REXT + QR + 10 REFCLK + 5 CLK_REQ
        mem = gen_kicad.read_mem_balls()
        self.assertEqual(len(mem), 284)  # 4 PHYs x (67 signals + ZQ + RESET_L + 2 CKE)
        self.assertFalse({b for b, _ in mem.values()} & {r["ball"] for r in rows})  # no ball used twice
        ballout = gen_kicad.read_dram_ballout()
        # The full 15 x 21 matrix: 303 balls from the O6N, 12 more from the Micron data sheet (Figure 12).
        self.assertEqual(len(ballout), 315)
        self.assertEqual(len({b for b, _ in ballout.values()}), 315)
        for pin in ("VDD2H_54", "VDD2H_61", "VDDQ_41", "VDDQ_43"):
            self.assertIn(pin, ballout)
        dup = [b for b, n in Counter(r["ball"] for r in rows).items() if n > 1]
        self.assertEqual(dup, [])
        self.assertTrue(all(r["source"].startswith("Radxa Orion O6N schematic v1.11") for r in rows))
        balls = {r["signal"]: r["ball"] for r in rows}
        # Spot checks against the schematic image (sheet 04) and raw text (sheet 08).
        self.assertEqual(balls["PCIE0_RX0_P"], "BN11")
        self.assertEqual(balls["PCIE1_TX0_P"], "BG19")
        self.assertEqual(balls["PCIE_REFCLK_P_4"], "BL5")

    def test_every_signal_is_on_the_symbol(self):
        left, right = gen_kicad.p1_pin_order(gen_kicad.read_balls())
        names = [n for n in left + right if n]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), set(gen_kicad.read_balls()))


class LanePlanTests(unittest.TestCase):
    def test_no_lane_or_clock_is_used_twice(self):
        lanes = [(s["ctrl"], l) for s in gen_kicad.SLOTS for l in s["lanes"]]
        self.assertEqual(len(lanes), len(set(lanes)))
        clocks = [s["clk"] for s in gen_kicad.SLOTS]
        self.assertEqual(len(clocks), len(set(clocks)))
        self.assertFalse(set(clocks) & set(gen_kicad.UNUSED_CLK))

    def test_lanes_exist_on_the_p1(self):
        balls = gen_kicad.read_balls()
        for s in gen_kicad.SLOTS:
            for l in s["lanes"]:
                for d in ("TX", "RX"):
                    self.assertIn(f"{s['ctrl']}_{d}{l}_P", balls)
            self.assertIn(len(s["lanes"]), (1, 2, 4))

    def test_two_ssds_on_lanes_proven_by_the_o6n(self):
        # Moexa stripes two SSDs; both slots use wiring the Orion O6N already ships.
        self.assertEqual([(s["ref"], s["ctrl"], s["lanes"]) for s in gen_kicad.SLOTS],
                         [("J1", "PCIE1", [0, 1, 2, 3]), ("J2", "PCIE0", [0, 1, 2, 3])])
        self.assertTrue(all("as Orion O6N" in s["basis"] for s in gen_kicad.SLOTS))


@unittest.skipUnless(HAVE_KICAD, "KiCad 10 not installed")
class KicadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        gen_kicad.generate(out=cls.out)
        sch = str(cls.out / "moexa_board.kicad_sch")
        cls.erc = subprocess.run([KICAD_CLI, "sch", "erc", "--severity-all", "-o", str(cls.out / "erc.rpt"), sch],
                                 capture_output=True, text=True)
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr",
                        "-o", str(cls.out / "board.net"), sch], check=True, capture_output=True)
        netlist = (cls.out / "board.net").read_text(encoding="utf-8")
        cls.nets = parse_nets(netlist)
        cls.values = dict(re.findall(r'\(comp\s+\(ref "([^"]*)"\)\s+\(value "([^"]*)"\)', netlist))
        cls.sources = {}
        for chunk in re.split(r"\(comp\s+\(ref", netlist)[1:]:
            src = re.search(r'\(name "Source_Ref"\)\s*"([^"]*)"', chunk)
            if src:
                ref = re.match(r'\s*"([^"]*)"', chunk).group(1)
                sheet = re.search(r'\(sheetpath\s+\(names "([^"]*)"', chunk).group(1).strip("/")
                cls.sources[ref] = (sheet, src.group(1))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def net_of(self, ref, pin):
        found = [n for n, nodes in self.nets.items() if (ref, pin) in nodes]
        self.assertEqual(len(found), 1, f"{ref}.{pin} is on {found}")
        return found[0]

    def test_erc_is_clean(self):
        # No errors. The only warnings allowed are one-pin labels on signals that go to sheets
        # not drawn yet, listed in gen_kicad.EXTERNAL_NETS.
        report = (self.out / "erc.rpt").read_text(encoding="utf-8")
        self.assertRegex(report, r"Errors 0 ")
        kinds = set(re.findall(r"^\[(\w+)\]", report, re.M))
        self.assertLessEqual(kinds, {"isolated_pin_label"}, report[:2000])
        isolated = set(re.findall(r"Label '([^']+)'", report))
        self.assertLessEqual(isolated, gen_kicad.EXTERNAL_NETS)

    def test_every_sheet_fits_its_paper(self):
        # Placed items (outside the symbol library block) stay on the paper, clear of the edges.
        size = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}
        for f in self.out.glob("*.kicad_sch"):
            text = f.read_text(encoding="utf-8")
            start = text.find("(lib_symbols")
            depth, end = 0, start
            for end in range(start, len(text)):
                depth += {"(": 1, ")": -1}.get(text[end], 0)
                if depth == 0:
                    break
            placed = text[:start] + text[end + 1:]
            w, h = size[re.search(r'\(paper "([^"]+)"', text).group(1)]
            for x, y in re.findall(r"\(at (-?[\d.]+) (-?[\d.]+)", placed):
                self.assertTrue(5 <= float(x) <= w - 5 and 5 <= float(y) <= h - 5, (f.name, x, y))

    def test_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as other:
            gen_kicad.generate(out=Path(other))
            for name in ("moexa_board.kicad_sch", "soc_pcie.kicad_sch", "nvme.kicad_sch", "moexa.kicad_sym"):
                self.assertEqual((self.out / name).read_bytes(), (Path(other) / name).read_bytes(), name)

    def test_every_global_label_has_two_ends(self):
        text = "".join((self.out / f).read_text(encoding="utf-8") for f in ("soc_pcie.kicad_sch", "nvme.kicad_sch"))
        names = set(re.findall(r'\(global_label "([^"]*)"', text))
        self.assertTrue(names)
        # The other end may be on any sheet (the SSD sideband signals end on their level-shifter sheet).
        every = "".join(f.read_text(encoding="utf-8") for f in self.out.glob("*.kicad_sch"))
        counts = Counter(n for n in re.findall(r'\(global_label "([^"]*)"', every) if n in names)
        self.assertEqual({k: v for k, v in counts.items() if v < 2}, {})

    def test_every_slot_lane_reaches_the_right_p1_balls(self):
        balls = gen_kicad.read_balls()
        for s in gen_kicad.SLOTS:
            for i, lane in enumerate(s["lanes"]):
                for j, pol in enumerate("PN"):
                    # Slot transmit -> P1 receive, direct.
                    self.assertEqual(self.net_of(s["ref"], gen_kicad.M2_PET[i][j]),
                                     self.net_of("U1", balls[f"{s['ctrl']}_RX{lane}_{pol}"][0]))
                    # P1 transmit -> 220 nF -> slot receive.
                    tx_net = self.net_of("U1", balls[f"{s['ctrl']}_TX{lane}_{pol}"][0])
                    rx_net = self.net_of(s["ref"], gen_kicad.M2_PER[i][j])
                    caps = {r for r, _ in self.nets[tx_net] if r.startswith("C")}
                    self.assertEqual(len(caps), 1)
                    cap = caps.pop()
                    self.assertEqual({(cap, "1"), (cap, "2")} & (self.nets[tx_net] | self.nets[rx_net]),
                                     {(cap, "1"), (cap, "2")})
            # Reference clock: P1 ball -> 33R -> slot, with 49.9R to ground on the slot side.
            for j, (pol, m) in enumerate((("P", "P"), ("N", "M"))):
                ball_net = self.net_of("U1", balls[f"PCIE_REFCLK_{m}_{s['clk']}"][0])
                slot_net = self.net_of(s["ref"], gen_kicad.M2_REFCLK[j])
                self.assertNotEqual(ball_net, slot_net)
                series = {r for r, _ in self.nets[ball_net] if r.startswith("R")}
                self.assertEqual(len(series), 1)
                self.assertTrue(any(r in series for r, _ in self.nets[slot_net]))

    def test_every_memory_wire_matches_the_o6n(self):
        # Each of the 268 LPDDR5 signals: DRAM ball on U2-U5 and P1 ball on U1 share one net,
        # exactly as wired on the Orion O6N (data/o6n_lpddr5_wiring.csv).
        soc_ball = {net: ball for ball, net in gen_kicad.read_mem_balls().values() if net}
        ballout = gen_kicad.read_dram_ballout()
        rows = gen_kicad.read_dram_wiring()
        self.assertEqual(len(rows), 296)  # 74 signal pins x 4 packages (CA pins shared by both channels)
        for r in rows:
            ref = gen_kicad.DRAM_REFS[int(r["phy"])]
            self.assertEqual(self.net_of(ref, ballout[r["pin"]][0]), self.net_of("U1", soc_ball[r["net"]]),
                             f"{ref}.{r['pin']} -> {r['net']}")

    def test_memory_rails_and_calibration(self):
        ballout = gen_kicad.read_dram_ballout()
        for phy, ref in gen_kicad.DRAM_REFS.items():
            for pin, (ball, _) in ballout.items():
                rail = re.match(r"(VDD1|VDD2H|VDD2L|VDDQ|VSS)_", pin)
                if rail:
                    want = "GND" if rail.group(1) == "VSS" else gen_kicad.DRAM_RAILS[rail.group(1)]
                    self.assertEqual(self.net_of(ref, ball), want, f"{ref}.{pin}")
            # DRAM ZQ: 240R to VDDQ. P1 ZQ: 240R to GND.
            zq = self.nets[self.net_of(ref, ballout["ZQ"][0])]
            (res,) = {r for r, _ in zq if r.startswith("R")}
            other = self.net_of(res, "2" if (res, "1") in zq else "1")
            self.assertEqual(other, "+SOC_MEMQ_SUS")
            p1_zq = self.nets[self.net_of("U1", gen_kicad.read_mem_balls()[f"M{phy}_ZQ"][0])]
            (res,) = {r for r, _ in p1_zq if r.startswith("R")}
            self.assertEqual(self.net_of(res, "2" if (res, "1") in p1_zq else "1"), "GND")

    def test_memory_pmic_matches_the_o6n(self):
        # SC6301 (U6) as O6N sheet 40: which rail each output feeds, through which part.
        def via(pin, kind, value=None):
            """Net on the far side of the single `kind` part on the net of U6.pin."""
            net = self.net_of("U6", pin)
            parts = {r for r, _ in self.nets[net] if r.startswith(kind) and r != "U6"}
            if value:
                parts = {r for r in parts if self.values[r] == value}
            self.assertEqual(len(parts), 1, (pin, kind, parts))
            (part,) = parts
            return self.net_of(part, "2" if (part, "1") in self.nets[net] else "1")
        self.assertEqual(self.net_of("U6", "1"), "+12V_RUN")                              # VIN
        self.assertEqual(self.net_of("U6", "15"), "+3.3V_ALW")                            # VDDQIN
        self.assertEqual(via("10", "L"), "+SOC_VDDIO_MEM_SUS")                            # SW -> L20
        self.assertEqual(via("6", "R"), "+SOC_VDDIO_MEM_SUS")                             # VDD2 feedback
        self.assertEqual(via("16", "L"), "+SOC_MEMQ_SUS")                                 # VDDQSW -> L19
        self.assertEqual(via("14", "R"), "+SOC_MEMQ_SUS")                                 # VDDQ feedback
        self.assertEqual(via("7", "R"), "+MEM_1.8V_SUS")                                  # VDD1 -> FB4
        self.assertEqual(via("8", "R"), "+1.8V_ALW")                                      # 1V8IN <- FB3
        self.assertEqual(via("3", "R"), "+3.3V_DS5")                                      # 3V3 <- 5.1R
        self.assertEqual(via("11", "C"), self.net_of("U6", "10"))                         # bootstrap BST-SW
        for pin in ("2", "4", "17"):
            self.assertEqual(self.net_of("U6", pin), "GND")
        bulk = [r for r, _ in self.nets["+SOC_VDDIO_MEM_SUS"] if r.startswith("C") and self.values[r] == "22uF 16V"]
        self.assertEqual(len(bulk), 5)  # C797-C801

    # ------------------------------------------------------------ power tree
    def by_source(self, sheet_title, source_ref):
        refs = [r for r, (sh, src) in self.sources.items() if sh == sheet_title and src == source_ref]
        self.assertEqual(len(refs), 1, (sheet_title, source_ref, refs))
        return refs[0]

    def test_every_transcribed_part_is_placed_once(self):
        for name in gen_kicad.POWER_SHEETS:
            doc = gen_kicad.read_power_sheet(name)
            title = f"Power: {doc['title']}"
            placed = sorted(src for sh, src in self.sources.values() if sh == title)
            soc = {src for _, src in gen_kicad.SOC_POWER_UNITS}  # these become units of U1
            self.assertEqual(placed, sorted(p["ref"] for p in doc["parts"] if p["ref"] not in soc), name)

    def test_every_transcribed_part_has_a_value(self):
        # A part without a value cannot be bought. SoC units, test points and short pins carry none.
        for name in gen_kicad.POWER_SHEETS:
            for p in gen_kicad.read_power_sheet(name)["parts"]:
                if not p["ref"].startswith(("U160", "TP", "JP")):
                    self.assertTrue(p.get("value"), (name, p["ref"]))
                if p["ref"].startswith("Q"):  # a transistor needs all three pins (gates the extractor missed)
                    self.assertGreaterEqual(len(p["pins"]), 3, (name, p["ref"]))
        title = "Power: " + gen_kicad.read_power_sheet("o6n_sheet38")["title"]
        self.assertEqual(self.net_of(self.by_source(title, "Q3303"), "1"), "+VDDA_OSC_EN")
        # O6N "L" parts drawn as resistors are 0R links, and get R references (sheet 10 L28 and others).
        self.assertTrue(any(v == "0R 1%" and r.startswith("R") and self.sources[r][1].startswith("L")
                            for r, v in self.values.items() if r in self.sources))

    def test_dram_balls_missing_from_the_o6n_symbol_are_powered(self):
        # 8 VDD2H and 3 VDDQ balls were not on the O6N symbol (Micron Figure 12 has them): on their rails now.
        for ref in ("U2", "U3", "U4", "U5"):
            for ball in ("AA7", "AA8", "AA9", "V8", "W7", "W9", "Y7", "Y9"):
                self.assertEqual(self.net_of(ref, ball), self.net_of(ref, "A7"), (ref, ball))  # A7 = VDD2H
            for ball in ("F15", "G14", "G15"):
                self.assertEqual(self.net_of(ref, ball), self.net_of(ref, "A3"), (ref, ball))  # A3 = VDDQ
        self.assertEqual(self.values["U2"], gen_kicad.DRAM_VALUE)

    def test_power_good_inverter(self):
        # O6N sheet 33: SYS_S0_PG -> Q3400 half A (pins 3-5, missed by the extractor) -> gate of half B -> PWR_GD.
        # Without half A the gate sat on its 200K pull-up and PWR_GD could never rise.
        q = self.by_source("Power: " + gen_kicad.read_power_sheet("o6n_sheet33")["title"], "Q3400")
        self.assertEqual(self.net_of(q, "5"), "SYS_S0_PG")
        self.assertEqual(self.net_of(q, "3"), self.net_of(q, "2"))  # drain A drives gate B
        self.assertEqual(self.net_of(q, "6"), "PWR_GD")
        self.assertEqual((self.net_of(q, "1"), self.net_of(q, "4")), ("GND", "GND"))

    def test_jtag_test_points(self):
        # O6N sheet 07 TP3-TP9: one probe per JTAG signal (the extractor had merged them into one part).
        tps = {self.net_of(r, "1") for r, (sh, src) in self.sources.items()
               if src in ("TP3", "TP4", "TP5", "TP6", "TP7", "TP8", "TP9") and "boot" in sh}
        self.assertEqual(tps, {"SOC_JTAG_TDI", "SOC_JTAG_TDO", "SOC_JTAG_TCK", "SOC_JTAG_TMS", "SOC_JTAG_TRST_L",
                               "SOC_JTAG_DBG_RST_L", "SOC_JTAG_RESET_L"})

    def test_unfitted_parts_are_dnp(self):
        # O6N "NC" parts keep their pads but are marked do-not-populate, so the BOM leaves them out.
        text = "".join(f.read_text(encoding="utf-8") for f in self.out.glob("pwr_*.kicad_sch"))
        symbols = re.findall(r'\(dnp (yes|no)\)[^\n]*\n\s*\(property "Reference"[^\n]*\n\s*\(property "Value" "([^"]*)"', text)
        self.assertGreater(len(symbols), 500)
        for dnp, value in symbols:
            self.assertEqual(dnp == "yes", gen_kicad.unfitted(value), value)

    def test_chosen_parts(self):
        # O6N value-only parts get a chosen part (gen_kicad.CHOICES, datasheet cited); polymer caps: + on the rail.
        chosen = [r for r, v in self.values.items() if gen_kicad.choice(v)]
        self.assertGreater(len(chosen), 70)  # 13 inductors, 12 + 1 polymer, 47 MLCC, 2 crystals
        for r in chosen:
            if gen_kicad.choice(self.values[r])[3]:
                self.assertNotEqual(self.net_of(r, "1"), "GND", r)
                self.assertEqual(self.net_of(r, "2"), "GND", r)

    def test_usb_c_data_reaches_the_soc(self):
        # Connector pin -> 220 nF (SuperSpeed) or common-mode choke (USB 2) -> SoC USB0 ball (O6N sheets 09, 25).
        u = next(p for p in gen_kicad.read_power_sheet("o6n_sheet09")["parts"] if p["ref"] == "U160G")
        ball = {q["name"]: q["number"] for q in u["pins"]}
        conn = self.by_source("Power: USB-C 1: laptop link (device mode)", "J1")
        lanes = {"A2": "USB0_TX0_P", "A3": "USB0_TX0_N", "B11": "USB0_RX0_P", "B10": "USB0_RX0_N",
                 "B2": "USB0_TX1_P", "B3": "USB0_TX1_N", "A11": "USB0_RX1_P", "A10": "USB0_RX1_N"}
        for pin, soc in lanes.items():
            near = self.nets[self.net_of(conn, pin)]
            caps = [r for r, _ in near if r.startswith("C")]
            self.assertEqual(len(caps), 1, pin)
            far = {self.net_of(caps[0], "1"), self.net_of(caps[0], "2")} - {self.net_of(conn, pin)}
            self.assertEqual(far, {self.net_of("U1", ball[soc])}, pin)
            self.assertTrue(any(r.startswith("D") for r, _ in near), f"{pin} has no ESD diode")
        for pin, soc in (("A6", "USB0_HS_DP"), ("A7", "USB0_HS_DN")):
            choke = [r for r, _ in self.nets[self.net_of(conn, pin)] if r.startswith("L")]
            self.assertEqual(len(choke), 1, pin)
            self.assertTrue(any(r == choke[0] for r, _ in self.nets[self.net_of("U1", ball[soc])]), pin)

    def test_soc_boots_from_flash_with_clocks_and_straps(self):
        def ball(src, name):
            sheet = {"U160E": "o6n_sheet07", "U160F": "o6n_sheet08"}[src]
            u = next(p for p in gen_kicad.read_power_sheet(sheet)["parts"] if p["ref"] == src)
            return next(q["number"] for q in u["pins"] if q["name"] == name)
        title = "Power: SoC boot: clocks, reset, straps, SPI flash, debug UART"
        flash = self.by_source(title, "U61")
        # QSPI: SoC ball -> 0R -> flash pin (O6N sheets 08 and 32).
        for soc_pin, flash_pin in (("SE_QSPI_CLK/QSPI_CLK", "6"), ("SE_QSPI_DATA0/QSPI_DATA0", "5"),
                                   ("SE_QSPI_DATA1/QSPI_DATA1", "2")):
            soc_net = self.nets[self.net_of("U1", ball("U160F", soc_pin))]
            (r,) = [x for x, _ in soc_net if x.startswith("R")]
            far = {self.net_of(r, "1"), self.net_of(r, "2")}
            self.assertIn(self.net_of(flash, flash_pin), far, soc_pin)
        self.assertEqual(self.net_of(flash, "8"), "+1.8V_ALW")
        # 24 MHz crystals on XTAL_IN/OUT with load capacitors to ground.
        for name in ("XTAL_IN", "XTAL_OUT", "XTAL_IN_1", "XTAL_OUT_1"):
            net = self.nets[self.net_of("U1", ball("U160F", name))]
            self.assertTrue(any(r.startswith("X") for r, _ in net), name)
            self.assertTrue(any(r.startswith("C") for r, _ in net), name)
        # STRAP[1:0] = 00 (boot ROM) through 10K to ground, as the O6N.
        for name in ("STRAP0", "STRAP1"):
            net = self.nets[self.net_of("U1", ball("U160E", name))]
            (r,) = [x for x, _ in net if x.startswith("R")]
            self.assertIn("GND", (self.net_of(r, "1"), self.net_of(r, "2")))
        # Debug header carries the UEFI console (UART2) after the 1.8 V -> 3.3 V shifter.
        hdr = self.by_source(title, "J1")
        self.assertEqual(self.net_of(hdr, "1"), "GND")
        self.assertTrue(self.net_of(hdr, "2").endswith("UART2_UEFI_TXD_3V3"))

    def test_soc_power_and_ground_balls(self):
        # Every SoC ball from the O6N (PCIe, LPDDR5, power, ground) is on a net, each ball once.
        u1 = [p for n, nodes in self.nets.items() for r, p in nodes if r == "U1"]
        self.assertEqual(len(u1), len(set(u1)))
        expected = 83 + 284 + sum(len(next(q for q in gen_kicad.read_power_sheet(sh)["parts"] if q["ref"] == src)["pins"])
                                  for sh, src in gen_kicad.SOC_POWER_UNITS) - len(gen_kicad.PCIE_DUPLICATES)
        self.assertEqual(len(u1), expected)
        ground = [p for n, nodes in self.nets.items() if n == "GND" for r, p in nodes if r == "U1"]
        self.assertGreater(len(ground), 800)  # O6N sheet 12 plus the VSSA analog grounds
        # A rail drawn with two names is one net: VDDA_PLL is +1.8V_RUN on the O6N sheet 11.
        self.assertEqual(gen_kicad.NET_ALIAS.get("VDDA_PLL"), "+1.8V_RUN")

    def test_outside_connectors_are_dc_jack_and_two_usb_c(self):
        # Decided 2026-10-30: one 12 V jack, USB-C 1 to the laptop, USB-C 2 spare; nothing else outside.
        outside = sorted(self.values[r] for r, (sh, src) in self.sources.items()
                         if r.startswith("J") and ("USB-C" in sh or "DC input" in sh))
        self.assertEqual(outside, ["DC_5525 (5.5 x 2.5 mm, 12 V)", "USB-C 1 (laptop, data)", "USB-C 2 (spare, host)"])

    def test_dc_jack_soft_start_feeds_12v_run(self):
        # O6N sheet 42: jack -> AONR21357 P-FET (gate RC via 100K/220nF, switched by 2N7002) -> +12V_RUN.
        jack = self.by_source("Power: 12 V DC input", "J1")
        q7 = self.by_source("Power: 12 V DC input", "Q7")
        self.assertEqual(self.net_of(jack, "2"), "GND")
        self.assertEqual(self.net_of(q7, "1"), self.net_of(jack, "1"))  # source on the jack
        self.assertEqual(self.net_of(q7, "5"), "+12V_RUN")              # drain on the board rail

    def test_usb_c_roles(self):
        # USB-C 1 is a device (Rd 5.1K on CC to ground); USB-C 2 is a host (Rp 56K to 5 V, VBUS from SY6282).
        for sheet, rail in (("Power: USB-C 1: laptop link (device mode)", "GND"),
                            ("Power: USB-C 2: spare host port", "+5V_ALW")):
            conn = self.by_source(sheet, "J1")
            for cc in ("A5", "B5"):
                (r,) = [x for x, _ in self.nets[self.net_of(conn, cc)] if x.startswith("R")]
                self.assertIn(rail, (self.net_of(r, "1"), self.net_of(r, "2")), (sheet, cc))
        sw = self.by_source("Power: USB-C 2: spare host port", "U1")
        host = self.by_source("Power: USB-C 2: spare host port", "J1")
        self.assertEqual(self.net_of(sw, "5"), "+5V_ALW")
        self.assertEqual(self.net_of(sw, "1"), self.net_of(host, "A4"))

    def test_usb_c_2_data_reaches_soc_usb1(self):
        u = next(p for p in gen_kicad.read_power_sheet("o6n_sheet09")["parts"] if p["ref"] == "U160G")
        ball = {q["name"]: q["number"] for q in u["pins"]}
        conn = self.by_source("Power: USB-C 2: spare host port", "J1")
        for pin, soc in {"A2": "USB1_TX0_P", "B11": "USB1_RX0_P", "B2": "USB1_TX1_P", "A11": "USB1_RX1_P"}.items():
            (c,) = [r for r, _ in self.nets[self.net_of(conn, pin)] if r.startswith("C")]
            far = {self.net_of(c, "1"), self.net_of(c, "2")} - {self.net_of(conn, pin)}
            self.assertEqual(far, {self.net_of("U1", ball[soc])}, pin)

    def test_fan_key_and_led(self):
        title = "Power: Fan, power key and status LED"
        f08 = next(p for p in gen_kicad.read_power_sheet("o6n_sheet08")["parts"] if p["ref"] == "U160F")
        fan_pwm = next(q["number"] for q in f08["pins"] if q["net"] == "FAN_PWM")
        fan_tach = next(q["number"] for q in f08["pins"] if q["net"] == "FAN_TACH")
        # Fan PWM: SoC 1.8 V -> SN74LVC1T45 B -> A (5 V side) -> 120R -> header pin 1 (O6N sheet 30).
        shifter, fan = self.by_source(title, "U38"), self.by_source(title, "CON21")
        self.assertEqual(self.net_of(shifter, "4"), self.net_of("U1", fan_pwm))
        r475 = self.by_source(title, "R475")
        self.assertEqual({self.net_of(r475, "1"), self.net_of(r475, "2")},
                         {self.net_of(shifter, "3"), self.net_of(fan, "1")})
        self.assertEqual(self.net_of(shifter, "5"), "GND")  # DIR low: B -> A
        self.assertEqual(self.net_of(fan, "3"), "+12V_RUN")
        # Tach: header pin 2 -> 0R -> SoC, pulled up to 1.8 V.
        r21 = self.by_source(title, "R21")
        self.assertEqual({self.net_of(r21, "1"), self.net_of(r21, "2")},
                         {self.net_of(fan, "2"), self.net_of("U1", fan_tach)})
        # Power key and auto power-on both pull PWRBTN_L low (O6N sheet 45).
        key, q14 = self.by_source(title, "SW1"), self.by_source(title, "Q14")
        r927 = self.by_source(title, "R927")
        self.assertEqual({self.net_of(r927, "1"), self.net_of(r927, "2")}, {self.net_of(key, "1"), "PWRBTN_L"})
        self.assertEqual(self.net_of(key, "2"), "GND")  # Panasonic EVQP7A01P: switch between terminals 1 and 2
        self.assertEqual((self.net_of(q14, "3"), self.net_of(q14, "2")), ("PWRBTN_L", "GND"))
        # Status LED: common anode on +3.3V_ALW; each cathode switched by a SoC GPIO (sheet 07 balls).
        led = self.by_source(title, "D28")
        self.assertEqual(self.net_of(led, "1"), "+3.3V_ALW")  # Everlight EASV3015RGBA0: 1 = common anode
        g = self.by_source(title, "R220")  # green: 510R for the 3.3 V InGaN die (4.7K would leave it almost dark)
        self.assertEqual(self.values[g], "510R 1%")
        self.assertIn(self.net_of(led, "3"), (self.net_of(g, "1"), self.net_of(g, "2")))
        for ball, net in (("AA3", "PWR_LED_EN"), ("AA9", "GPIO008_STATE_LED"), ("Y2", "GPIO6_USER_LED")):
            self.assertEqual(self.net_of("U1", ball), net)

    def test_o6n_regulator_spot_checks(self):
        # Sheet 36: TPS51285B VO1 (pin 14) on +5V_ALW; L15 from the 3.3 V switch node to +3.3V_DS5.
        u92 = self.by_source("Power: +5V_ALW / +3.3V_DS5", "U92")
        self.assertEqual(self.net_of(u92, "14"), "+5V_ALW")
        l15 = self.by_source("Power: +5V_ALW / +3.3V_DS5", "L15")
        self.assertIn("+3.3V_DS5", (self.net_of(l15, "1"), self.net_of(l15, "2")))
        # Sheet 35: each controller's analog ground joins GND through one 0R (R29, R387).
        for src in ("R29", "R387"):
            r = self.by_source("Power: VCORE controllers", src)
            nets = {self.net_of(r, "1"), self.net_of(r, "2")}
            self.assertIn("GND", nets)
            self.assertTrue(any(n.endswith("_AGND") for n in nets), nets)

    def test_slots_are_powered(self):
        # As the O6N: SSD0 on +3.3V_RUN (sheet 18); SSD1 on +3.3V_MKEY from an SY6282 switch (sheet 24).
        for s in gen_kicad.SLOTS:
            self.assertEqual(self.net_of(s["ref"], "2"), s["rail"])
            self.assertEqual(self.net_of(s["ref"], "1"), "GND")
        sw = self.by_source("Power: SSD sideband: reset, clock request, wake, slot power", "U36")
        self.assertEqual((self.net_of(sw, "5"), self.net_of(sw, "1")), ("+3.3V_DS5", "+3.3V_MKEY"))
        r433 = self.by_source("Power: SSD sideband: reset, clock request, wake, slot power", "R433")
        self.assertEqual({self.net_of(r433, "1"), self.net_of(r433, "2")}, {self.net_of("U1", "Y7"), self.net_of(sw, "4")})

    def test_every_sy6282_has_its_current_limit_resistor(self):
        # SY6282 pin 3 is ISET: ILIM = 6800 / RSET (Silergy datasheet p.2). Left open, the limit is undefined.
        switches = [r for r, v in self.values.items() if v.startswith("SY6282")]
        self.assertEqual(len(switches), 2)  # USB-C 2 VBUS, SSD1 slot power
        for u in switches:
            (r,) = [x for x, _ in self.nets[self.net_of(u, "3")] if x != u]
            self.assertIn("GND", (self.net_of(r, "1"), self.net_of(r, "2")), u)
            self.assertIn(self.values[r], ("3.4K 1%", "2.7K 1%"), u)  # O6N sheets 25 and 24

    def test_vcore_controllers_drive_their_stages(self):
        # Aurasemi AU4683 Datashort p.2: PWMn -> stage PWM, CSn <- stage CS. On the O6N each link has a 0R.
        # Each controller uses phases 1, 6 and 8 (one stage per rail); PWM and CS of a phase meet the same stage.
        def far(ref, pin):
            nets = {self.net_of(ref, pin)}
            for r, _ in self.nets[self.net_of(ref, pin)]:
                if r.startswith("R") and self.values[r].startswith("0R"):
                    nets |= {self.net_of(r, "1"), self.net_of(r, "2")}
            return {r: p for n in nets for r, p in self.nets[n] if self.values.get(r, "").startswith("AU4851")}
        controllers = [r for r, v in self.values.items() if v.startswith("AU4683")]
        self.assertEqual(len(controllers), 2)
        pwm = {1: "7", 6: "2", 8: "52"}  # PWMn pin numbers (O6N symbol, names checked against the Datashort)
        stages = set()
        for u in controllers:
            for k, pin in pwm.items():
                (stage, spin), = far(u, pin).items()
                self.assertEqual(spin, "15", (u, k))  # AU4851 PWM
                self.assertEqual(far(u, str(32 + k)), {stage: "18"}, (u, k))  # CSn -> AU4851 CS
                stages.add(stage)
        self.assertEqual(len(stages), 6)

    def test_ssd_sideband_is_level_shifted(self):
        # PERST# and CLKREQ#: SoC 1.8 V pin -> FDV301N (gate on 1.8 V) -> slot pin pulled up to the slot rail.
        title = "Power: SSD sideband: reset, clock request, wake, slot power"
        cases = (("J1", "T4", "Q226", "50"), ("J2", "U8", "Q24", "50"),     # PERST#: GPIO004, GPIO002
                 ("J1", "BK5", "Q265", "52"), ("J2", "BJ4", "Q38", "52"))   # CLKREQ#: CLK_REQ1, CLK_REQ0
        rail = {s["ref"]: s["rail"] for s in gen_kicad.SLOTS}
        for slot, ball, fet, pin in cases:
            q = self.by_source(title, fet)
            self.assertTrue(self.net_of(q, "1").startswith("+1.8V"), fet)
            soc = self.net_of("U1", ball)
            src = self.net_of(q, "2")
            if src != soc:  # through a 0R or a series diode (RB751V40 on SSD0 reset)
                self.assertTrue({r for r, _ in self.nets[soc]} & {r for r, _ in self.nets[src]}, fet)
            slot_net = self.net_of(slot, pin)
            pull = [r for r, _ in self.nets[slot_net] if r.startswith("R")
                    and rail[slot] in (self.net_of(r, "1"), self.net_of(r, "2"))]
            self.assertTrue(pull, (slot, pin))
            if slot == "J1":
                self.assertEqual(self.net_of(q, "3"), slot_net)
        # SSD1 wake: slot PEWAKE# -> 0R -> SoC GPIO031 (U160G N7), pulled up to 1.8 V.
        self.assertTrue(any(r.startswith("R") for r, _ in self.nets[self.net_of("J2", "54")]))
        self.assertEqual(self.net_of("U1", "N7"), "MKEY_WAKE")


KICAD_PY = Path(KICAD_CLI).parent / "python.exe"


@unittest.skipUnless(HAVE_KICAD and KICAD_PY.exists(), "KiCad 10 Python not installed")
class PcbTests(unittest.TestCase):
    def test_pcb_draft_builds_with_clean_drc(self):
        with tempfile.TemporaryDirectory() as tmp:
            pcb = Path(tmp) / "moexa_board.kicad_pcb"
            # Board rules (HDI clearances) live in the project file beside the board.
            shutil.copy(ROOT / "Moexa_Board" / "kicad" / "moexa_board.kicad_pro", Path(tmp) / "moexa_board.kicad_pro")
            # Our footprint library, so DRC can compare the board's Moexa_FP footprints with it.
            pretty = (ROOT / "Moexa_Board" / "kicad" / "moexa.pretty").as_posix()
            (Path(tmp) / "fp-lib-table").write_text(
                f'(fp_lib_table (version 7) (lib (name "Moexa_FP") (type "KiCad") (uri "{pretty}") (options "") (descr "")))\n',
                encoding="utf-8")
            script = ("import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); "
                      "import gen_pcb; from pathlib import Path; "
                      "r = gen_pcb.build(out=Path(sys.argv[2])); import pcbnew; "
                      "b = pcbnew.LoadBoard(sys.argv[2]); W, H = gen_pcb.BOARD_W, gen_pcb.BOARD_H; "
                      "out = [f.GetReference() for f in b.GetFootprints() if (lambda bb: pcbnew.ToMM(bb.GetLeft()) < -1.5 "
                      "or pcbnew.ToMM(bb.GetTop()) < 0 or pcbnew.ToMM(bb.GetRight()) > W or pcbnew.ToMM(bb.GetBottom()) > H)"
                      "(f.GetCourtyard(pcbnew.F_CrtYd).BBox())]; "
                      "import re; net = Path(sys.argv[3]).read_text(encoding='utf-8'); pins = {}; "
                      "[pins.setdefault(m[0], set()).add(m[1]) for m in "
                      "re.findall(r'\(node\s+\(ref \"([^\"]+)\"\)\s+\(pin \"([^\"]+)\"\)', net)]; "
                      "nopad = [f'{f.GetReference()}.{n}' for f in b.GetFootprints() "
                      "for n in sorted(pins.get(f.GetReference(), set()) - {p.GetNumber() for p in f.Pads()})]; "
                      "print(len(pins), ' '.join(nopad), '|', len(r['placed']), r['skipped'], '|', ' '.join(out))")
            netlist = Path(tmp) / "board.net"
            subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(netlist),
                            str(ROOT / "Moexa_Board" / "kicad" / "moexa_board.kicad_sch")], check=True, capture_output=True)
            run = subprocess.run([str(KICAD_PY), "-c", script, str(ROOT / "Moexa_Board" / "tools"), str(pcb), str(netlist)],
                                 capture_output=True, text=True, check=True)
            pads, head, outside = run.stdout.rsplit("|", 2)
            # Every schematic pin of a footprinted part exists as a pad (a pin without a pad is silently unrouted).
            n_refs, *nopad = pads.split()
            self.assertGreater(int(n_refs), 1000)
            self.assertEqual(nopad, [])
            placed, skipped = head.strip().split(" ", 1)
            self.assertGreater(int(placed), 600)  # every footprinted part, power tree included
            # Floorplan: every courtyard inside the 160 x 120 mm outline (the USB-C shell may overhang the edge).
            self.assertEqual(outside.split(), [])
            for ref in ("U1", "U6"):  # P1 and SC6301: package drawings pending (LPDDR5 now Micron DV)
                self.assertIn(f"'{ref}'", skipped)
            drc = subprocess.run([KICAD_CLI, "pcb", "drc", "--severity-all", "-o", str(Path(tmp) / "drc.rpt"), str(pcb)],
                                 capture_output=True, text=True)
            self.assertIn("Found 0 violations", drc.stdout, drc.stdout)
            board = pcb.read_text(encoding="utf-8")
            # The 24 MHz crystals sit beside the SoC keep-out (within 10 mm of it), not in the overflow strips.
            x0, y0, x1, y1 = 42, 36, 74, 68  # gen_pcb.SOC_BOX (gen_pcb needs KiCad's Python to import)
            xtals = re.findall(r'\(footprint "Crystal:[^"]*"[^(]*\(layer "F\.Cu"\)[^(]*\(uuid "[^"]*"\)\s*\(at ([-\d.]+) ([-\d.]+)', board)
            self.assertEqual(len(xtals), 2)
            for x, y in xtals:
                self.assertTrue(x0 - 10 <= float(x) <= x1 + 10 and y0 - 10 <= float(y) <= y1 + 10, (x, y))
            # Footprints keep their library name, so "Update PCB from schematic" can match them.
            self.assertEqual([n for n in re.findall(r'\(footprint "([^"]*)"', board) if ":" not in n], [])
            # Every slot lane pad carries a net (spot check: J1 lane 0 receive pair).
            pad43 = re.findall(r'\(pad "43" smd roundrect\s*\(at[^)]*\)\s*\(size[^)]*\)\s*\(layers[^)]*\)'
                               r'\s*\(roundrect_rratio[^)]*\)\s*\(net "([^"]*)"\)', board)
            self.assertEqual(sorted(pad43), ["/NVMe x2/SSD0_PER0_P", "/NVMe x2/SSD1_PER0_P"])


if __name__ == "__main__":
    unittest.main()
