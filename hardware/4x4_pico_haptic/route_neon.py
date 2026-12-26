"""Hand-engineered 45-degree planar bus routing by Gemini 4 Neon for 4x4_pico_haptic.

Uses remapped planar left-to-right Pico GPIOs (I2C1 on GP14/GP15, LED_DATA on GP16),
45-degree mitered buses, minimal vias, and stitched GND pours.

Run with KiCad 10's bundled Python:
    "C:\Program Files\KiCad\10.0\bin\python.exe" route_neon.py
"""
from pathlib import Path
import math
import subprocess
import xml.etree.ElementTree as ET
import pcbnew

ROOT = Path(__file__).resolve().parent
KICAD_BIN = Path(r"C:\Program Files\KiCad\10.0\bin")
KICAD_FP = Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints")
NAME = "4x4_pico_haptic"
LIB_DIR = ROOT / f"{NAME}.pretty"
CLI = KICAD_BIN / "kicad-cli.exe"

MM = pcbnew.FromMM
def mm(v): return pcbnew.ToMM(v)

GRID = [12.5, 37.5, 62.5, 87.5]
BUTTON_POS = [(x, y) for y in GRID for x in GRID]
LED_ORDER_RC = [
    (0, 0), (0, 1), (0, 2), (0, 3),
    (1, 3), (1, 2), (1, 1), (1, 0),
    (2, 0), (2, 1), (2, 2), (2, 3),
    (3, 3), (3, 2), (3, 1), (3, 0),
]
LED_POS = [(GRID[c], GRID[r]) for r, c in LED_ORDER_RC]
NUB_POS = [
    (12.5, 25.0), (37.5, 25.0), (62.5, 25.0), (87.5, 25.0),
    (12.5, 75.0), (37.5, 75.0), (62.5, 75.0), (87.5, 75.0),
    (25.0, 12.5), (25.0, 37.5), (25.0, 62.5), (25.0, 87.5),
    (75.0, 12.5), (75.0, 37.5), (75.0, 62.5), (75.0, 87.5),
]
M3_HOLE_POS = [
    (2.5, 2.5), (50.0, 2.5), (97.5, 2.5),
    (97.5, 50.0),
    (2.5, 97.5), (50.0, 97.5), (97.5, 97.5),
]


def export_xml_netlist():
    xml_path = ROOT / f"{NAME}_netlist.xml"
    subprocess.run(
        [str(CLI), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(xml_path), str(ROOT / f"{NAME}.kicad_sch")],
        check=True,
    )
    tree = ET.parse(xml_path)
    root = tree.getroot()
    comps = {}
    for c in root.findall("./components/comp"):
        ref = c.attrib["ref"]
        val = c.findtext("value", "")
        fp = c.findtext("footprint", "")
        lcsc = ""
        for f in c.findall("./fields/field"):
            if f.attrib.get("name") == "LCSC":
                lcsc = f.text or ""
        dnp = any(p.attrib.get("name") == "dnp" for p in c.findall("property"))
        ex_bom = any(p.attrib.get("name") == "exclude_from_bom" for p in c.findall("property"))
        sp = c.find("sheetpath")
        ts = c.findtext("tstamps", "")
        sp_ts = sp.attrib.get("tstamps", "/") if sp is not None else "/"
        full_path = sp_ts.rstrip("/") + "/" + ts.lstrip("/") if ts else ""
        comps[ref] = {"val": val, "fp": fp, "lcsc": lcsc, "dnp": dnp, "ex_bom": ex_bom, "path": full_path}
    nets = {}
    for n in root.findall("./nets/net"):
        nname = n.attrib["name"]
        if nname.startswith("unconnected-(") and "/" in nname:
            nname = nname.replace("/", "{slash}")
        nodes = [(nd.attrib["ref"], nd.attrib["pin"]) for nd in n.findall("node")]
        nets[nname] = nodes
    return comps, nets


def load_fp(fp_id: str):
    lib, name = fp_id.split(":")
    lib_path = str(LIB_DIR) if lib == NAME else str(KICAD_FP / f"{lib}.pretty")
    fp = pcbnew.FootprintLoad(lib_path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def add_edge_rect(board, x0, y0, x1, y1, r=1.0):
    def seg(ax, ay, bx, by):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        s.SetStart(pcbnew.VECTOR2I(MM(ax), MM(ay)))
        s.SetEnd(pcbnew.VECTOR2I(MM(bx), MM(by)))
        board.Add(s)

    def arc(cx, cy, a0, a1):
        am = 0.5 * (a0 + a1)
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        s.SetArcGeometry(
            pcbnew.VECTOR2I(MM(cx + r * math.cos(a0)), MM(cy + r * math.sin(a0))),
            pcbnew.VECTOR2I(MM(cx + r * math.cos(am)), MM(cy + r * math.sin(am))),
            pcbnew.VECTOR2I(MM(cx + r * math.cos(a1)), MM(cy + r * math.sin(a1))),
        )
        board.Add(s)

    seg(x0 + r, y0, x1 - r, y0)
    arc(x1 - r, y0 + r, -math.pi / 2, 0.0)
    seg(x1, y0 + r, x1, y1 - r)
    arc(x1 - r, y1 - r, 0.0, math.pi / 2)
    seg(x1 - r, y1, x0 + r, y1)
    arc(x0 + r, y1 - r, math.pi / 2, math.pi)
    seg(x0, y1 - r, x0, y0 + r)
    arc(x0 + r, y0 + r, math.pi, 1.5 * math.pi)


def add_stock_npth_hole(board, x, y, fp_name, ref_name):
    fp = pcbnew.FootprintLoad(str(KICAD_FP / "MountingHole.pretty"), fp_name)
    fp.SetReference(ref_name)
    fp.SetValue(fp_name)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    board.Add(fp)


def build_placements():
    """Place decoupling caps on the exact +5V pad side of every LED row for zero-crossing power buses."""
    pos = {}
    for i, (x, y) in enumerate(BUTTON_POS, start=1):
        pos[f"SW{i}"] = (x, y, 0.0, False)
    for i, ((r, c), (x, y)) in enumerate(zip(LED_ORDER_RC, LED_POS), start=1):
        rot = 0.0 if (r % 2 == 0) else 180.0
        pos[f"LED{i}"] = (x, y, rot, True)
        # Put 100nF cap on the EXACT same side as LED Pad 3 (+5V):
        # Rows 0 & 2 (rot=0): Pad 3 (+5V) is SOUTH (y+0.75) -> cap at y+4.0
        # Rows 1 & 3 (rot=180): Pad 3 (+5V) is NORTH (y-0.75) -> cap at y-4.0
        cy = y + 4.0 if r in (0, 2) else y - 4.0
        pos[f"C{100+i}"] = (x, cy, 0.0, True)

    pos["U1"] = (25.5, 50.0, 0.0, True)
    pos["U2"] = (62.0, 50.0, 0.0, True)
    pos["C2"] = (59.5, 53.5, 90.0, True)
    pos["C3"] = (66.5, 53.5, 90.0, True)
    pos["C19"] = (66.5, 46.5, 90.0, True)
    pos["R2"] = (54.5, 48.0, 180.0, True)
    pos["R3"] = (54.5, 50.5, 180.0, True)
    pos["Q1"] = (54.5, 55.0, 180.0, True)
    pos["R1"] = (53.0, 57.8, 0.0, True)
    pos["C20"] = (63.5, 56.5, 0.0, True)
    pos["J1"] = (70.5, 50.0, 0.0, True)

    for i, (x, y) in enumerate(M3_HOLE_POS, start=1):
        pos[f"MH{i}"] = (x, y, 0.0, False)
    return pos


class NeonRouter:
    def __init__(self, board, net_objs, fp_map):
        self.board = board
        self.net_objs = net_objs
        self.fp_map = fp_map

    def pad_xy(self, ref, pin):
        for p in self.fp_map[ref].Pads():
            if p.GetNumber() == str(pin):
                return mm(p.GetPosition().x), mm(p.GetPosition().y)
        raise KeyError(f"Pad {ref}.{pin} not found")

    def via(self, net, x, y, dia=0.50, drill=0.25):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetWidth(MM(dia))
        v.SetDrill(MM(drill))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net_objs[net])
        self.board.Add(v)
        return (x, y)

    def poly(self, net, layer, pts, width=0.22, miter=0.6):
        ni = self.net_objs[net]
        clean = [pts[0]]
        for p in pts[1:]:
            if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.01:
                clean.append(p)
        if len(clean) < 2:
            return
        out = [clean[0]]
        for i in range(1, len(clean) - 1):
            ax, ay = clean[i - 1]
            bx, by = clean[i]
            cx, cy = clean[i + 1]
            v1x, v1y = bx - ax, by - ay
            v2x, v2y = cx - bx, cy - by
            l1 = math.hypot(v1x, v1y)
            l2 = math.hypot(v2x, v2y)
            if l1 > 0.01 and l2 > 0.01:
                dot = (v1x * v2x + v1y * v2y) / (l1 * l2)
                if abs(dot) < 0.25 and miter > 0:
                    m = min(miter, l1 * 0.35, l2 * 0.35)
                    if m >= 0.15:
                        out.append((bx - v1x / l1 * m, by - v1y / l1 * m))
                        out.append((bx + v2x / l2 * m, by + v2y / l2 * m))
                        continue
            out.append((bx, by))
        out.append(clean[-1])

        for p0, p1 in zip(out, out[1:]):
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.01:
                continue
            tr = pcbnew.PCB_TRACK(self.board)
            tr.SetStart(pcbnew.VECTOR2I(MM(p0[0]), MM(p0[1])))
            tr.SetEnd(pcbnew.VECTOR2I(MM(p1[0]), MM(p1[1])))
            tr.SetWidth(MM(width))
            tr.SetLayer(layer)
            tr.SetNet(ni)
            self.board.Add(tr)

    def sw_ring_pt(self, sw_idx, deg):
        cx, cy = BUTTON_POS[sw_idx - 1]
        a = math.radians(deg)
        return (cx + 5.325 * math.cos(a), cy + 5.325 * math.sin(a))


def route_all_final(nr: NeonRouter):
    F = pcbnew.F_Cu
    B = pcbnew.B_Cu

    # =========================================================================
    # 1) HAPTIC & LEVEL SHIFTER CLUSTER (zero crossings, minimal vias)
    # =========================================================================
    # U2.1 (REG) -> C2.1 (59.5, 53.98) on B.Cu (0 vias!)
    nr.poly("Net-(U2-REG)", B, [(59.9, 51.0), (60.6, 51.0), (60.6, 53.98), (59.5, 53.98)], width=0.20, miter=0.3)

    # Haptic OUT+ / OUT- (U2.7 -> J1.1 on B.Cu, U2.9 -> J1.2 hopping cleanly on F.Cu)
    nr.poly("Net-(J1-Pin_1)", B, [(64.1, 49.5), (68.2, 49.5), (70.5, 51.8)], width=0.28, miter=0.0)
    nr.poly("Net-(J1-Pin_2)", B, [(64.1, 50.5), (65.4, 50.5)], width=0.20, miter=0.0)
    nr.via("Net-(J1-Pin_2)", 65.4, 50.5)
    nr.poly("Net-(J1-Pin_2)", F, [(65.4, 50.5), (65.4, 48.2), (68.8, 48.2)], width=0.30, miter=0.5)
    nr.via("Net-(J1-Pin_2)", 68.8, 48.2)
    nr.poly("Net-(J1-Pin_2)", B, [(68.8, 48.2), (70.5, 48.2)], width=0.30, miter=0.0)

    # +3V3: R2.1 (55.01, 48.0) & R3.1 (55.01, 50.5) connect on F.Cu via (56.5, 47.6) -> (56.5, 51.2) -> left at Y=51.2 to U1.36!
    nr.poly("+3V3", B, [(66.5, 47.27), (61.3, 47.27), (61.3, 49.0), (59.9, 49.0)], width=0.22, miter=0.4)
    nr.poly("+3V3", B, [(59.9, 49.0), (58.8, 49.0), (58.8, 47.6), (55.01, 47.6), (55.01, 48.0)], width=0.22, miter=0.3)
    nr.poly("+3V3", B, [(64.1, 51.0), (65.0, 51.0), (65.0, 53.98), (66.5, 53.98)], width=0.22, miter=0.3)
    nr.poly("+3V3", B, [(65.0, 53.98), (64.2, 53.98), (64.2, 51.8)], width=0.22, miter=0.3)
    nr.via("+3V3", 64.2, 51.8)
    nr.poly("+3V3", F, [(64.2, 51.8), (64.2, 47.27)], width=0.26, miter=0.0)
    nr.via("+3V3", 64.2, 47.27)
    # Connect R2.1 (56.5, 47.6) -> F.Cu -> R3.1 (55.01, 50.5) & Pico U1.36 (11.53, 59.3) & Q1.1 (55.44, 54.05)
    nr.via("+3V3", 56.5, 47.6)
    nr.poly("+3V3", F, [(56.5, 47.6), (56.5, 51.2), (11.53, 51.2)], width=0.30, miter=0.5)
    nr.via("+3V3", 11.53, 51.2)
    nr.poly("+3V3", B, [(11.53, 51.2), (11.53, 59.3)], width=0.32, miter=0.0)
    nr.via("+3V3", 55.01, 51.2)
    nr.poly("+3V3", B, [(55.01, 51.2), (55.01, 50.5)], width=0.22, miter=0.0)
    # Q1.1 (+3V3 at 55.44, 54.05 when rot=180) goes straight UP to R3.1 (55.01, 51.2) on B.Cu!
    nr.poly("+3V3", B, [(55.44, 54.05), (55.44, 51.6), (55.01, 51.2)], width=0.22, miter=0.0)

    # /I2C_SDA (U1.19 at 47.09, 40.7 -> tiny F.Cu hop -> R2.2 at 53.99, 48.0 -> B.Cu at Y=49.2 -> U2.3 at 59.9, 50.0)
    nr.poly("/I2C_SDA", B, [(47.09, 40.7), (47.09, 43.2)], width=0.20, miter=0.0)
    nr.via("/I2C_SDA", 47.09, 43.2)
    nr.poly("/I2C_SDA", F, [(47.09, 43.2), (51.8, 43.2)], width=0.20, miter=0.0)
    nr.via("/I2C_SDA", 51.8, 43.2)
    nr.poly("/I2C_SDA", B, [
        (51.8, 43.2), (51.8, 48.0), (53.99, 48.0), (53.99, 49.2), (57.2, 49.2), (58.0, 50.0), (59.9, 50.0),
    ], width=0.20, miter=0.3)
    # /I2C_SCL (U1.20 at 49.63, 40.7 -> R3.2 at 53.99, 50.5 -> B.Cu -> U2.2 at 59.9, 50.5): 100% B.Cu, 0 VIAS!
    nr.poly("/I2C_SCL", B, [
        (49.63, 40.7), (49.63, 50.5), (53.99, 50.5), (53.99, 49.8), (57.0, 49.8), (57.7, 50.5), (59.9, 50.5),
    ], width=0.20, miter=0.25)

    # /LED_DATA_3V3 (U1.21 at 49.63, 59.3 -> Q1.2 at 55.44, 55.95): 100% B.Cu below R1 (53.0, 57.8), 0 VIAS!
    nr.poly("/LED_DATA_3V3", B, [
        (49.63, 59.3), (54.4, 59.3), (54.4, 57.0), (55.44, 55.95),
    ], width=0.20, miter=0.4)

    # /LED_DIN_01: Q1.3 (53.56, 55.0) -> R1.2 (53.51, 57.8) & via (53.56, 52.0) -> F.Cu Y=52.0 -> X=2.8 -> LED1.2!
    nr.poly("/LED_DIN_01", B, [(53.56, 55.0), (53.51, 57.8)], width=0.22, miter=0.0)
    nr.poly("/LED_DIN_01", B, [(53.56, 55.0), (53.56, 52.0)], width=0.20, miter=0.0)
    nr.via("/LED_DIN_01", 53.56, 52.0)
    nr.poly("/LED_DIN_01", F, [
        (53.56, 52.0), (2.8, 52.0), (2.8, 13.25), (6.0, 13.25),
    ], width=0.22, miter=0.6)
    nr.via("/LED_DIN_01", 6.0, 13.25)
    nr.poly("/LED_DIN_01", B, [(6.0, 13.25), (9.78, 13.25)], width=0.22, miter=0.0)

    # =========================================================================
    # 2) SERPENTINE LED_DIN_02..16 (100% B.Cu except 1 hop across Pico — 0 crossings!)
    # =========================================================================
    # Row 0 (Y=12.5, L->R): LED_DIN runs NORTH at Y=9.5 (caps & +5V are SOUTH at Y=16.5/18.0!)
    for idx, (c0, c1) in enumerate([(12.5, 37.5), (37.5, 62.5), (62.5, 87.5)], start=2):
        nr.poly(f"/LED_DIN_{idx:02d}", B, [
            (c0 + 2.725, 11.75), (c0 + 4.4, 9.5), (c1 - 4.4, 9.5), (c1 - 4.4, 13.25), (c1 - 2.725, 13.25)
        ], width=0.22, miter=0.5)
    nr.poly("/LED_DIN_05", B, [(90.225, 11.75), (94.2, 11.75), (94.2, 36.75), (90.225, 36.75)], width=0.22, miter=0.8)

    # Row 1 (Y=37.5, R->L): LED_DIN runs SOUTH at Y=39.8 (caps & +5V are NORTH at Y=33.5/32.0!)
    # Wait: Pico starts at Y=39.5 for X<=51.0! So for LED5->6 (87.5->62.5) run SOUTH at Y=40.5,
    # and for LED6->7 (62.5->37.5) & LED7->8 (37.5->12.5) dip NORTH at Y=35.3 (between NUB 37.5 and C10x 33.5)!
    for idx, (c0, c1) in enumerate([(87.5, 62.5), (62.5, 37.5), (37.5, 12.5)], start=6):
        nr.poly(f"/LED_DIN_{idx:02d}", B, [
            (c0 - 2.725, 38.25), (c0 - 4.4, 38.25), (c0 - 4.4, 35.2), (c1 + 4.4, 35.2), (c1 + 2.725, 36.75)
        ], width=0.22, miter=0.5)

    # Turn LED8 -> LED9 (B.Cu out to X=0.85, F.Cu straight down X=0.85 to Y=63.25, return to B.Cu at X=4.2!)
    nr.poly("/LED_DIN_09", B, [(9.775, 38.25), (0.85, 38.25)], width=0.22, miter=0.0)
    nr.via("/LED_DIN_09", 0.85, 38.25)
    nr.poly("/LED_DIN_09", F, [(0.85, 38.25), (0.85, 63.25), (4.2, 63.25)], width=0.22, miter=0.5)
    nr.via("/LED_DIN_09", 4.2, 63.25)
    nr.poly("/LED_DIN_09", B, [(4.2, 63.25), (9.775, 63.25)], width=0.22, miter=0.0)

    # Row 2 (Y=62.5, L->R): LED_DIN runs at Y=64.8 (between NUB 62.5 and C109-112 at 66.5!)
    for idx, (c0, c1) in enumerate([(12.5, 37.5), (37.5, 62.5), (62.5, 87.5)], start=10):
        nr.poly(f"/LED_DIN_{idx:02d}", B, [
            (c0 + 2.725, 61.75), (c0 + 4.4, 61.75), (c0 + 4.4, 64.8), (c1 - 4.4, 64.8), (c1 - 2.725, 63.25)
        ], width=0.22, miter=0.5)
    nr.poly("/LED_DIN_13", B, [(90.225, 61.75), (94.2, 61.75), (94.2, 86.75), (90.225, 86.75)], width=0.22, miter=0.8)

    # Row 3 (Y=87.5, R->L): LED_DIN runs SOUTH at Y=91.0, turning up at c1+7.6 (outside GND via at c1+6.5!)
    for idx, (c0, c1) in enumerate([(87.5, 62.5), (62.5, 37.5), (37.5, 12.5)], start=14):
        nr.poly(f"/LED_DIN_{idx:02d}", B, [
            (c0 - 2.725, 88.25), (c0 - 4.4, 88.25), (c0 - 4.4, 91.0), (c1 + 7.6, 91.0), (c1 + 7.6, 86.75), (c1 + 2.725, 86.75)
        ], width=0.22, miter=0.5)

    # =========================================================================
    # 3) CLEAN +5V POWER SPINE (0.38 mm horizontal B.Cu buses, ZERO LED crossings!)
    # =========================================================================
    # Row 0 bus SOUTH at Y=18.0 -> C101..104 (16.5) & LED1..4 Pad 3 (13.25)
    nr.poly("+5V", B, [(12.02, 18.0), (90.225, 18.0)], width=0.38, miter=0.0)
    for cx in GRID:
        nr.poly("+5V", B, [(cx - 0.48, 18.0), (cx - 0.48, 16.5)], width=0.28, miter=0.0)
        nr.poly("+5V", B, [(cx + 2.725, 18.0), (cx + 2.725, 13.25)], width=0.26, miter=0.0)
    # Row 1 bus NORTH at Y=33.5 (right through C105..108 Pad 1 +5V so Pad 2 GND opens straight UP into GND pour!)
    # Run bus at Y=32.5 ONLY between caps, stepping around C105..108 Pad 2 GND (cx+0.48, 33.5) -> keep bus at Y=33.5? No, C10x Pad 2 is at Y=33.5!
    # Put C105..108 GND via straight UP at (cx+0.48, 30.5) on F.Cu? Even simpler: put Row 1 +5V bus at Y=32.0 AND add 1 GND via at (cx+0.48, 34.3) -> wait, SW5..SW8 GND via IS at (cx, 35.0) already on F.Cu!
    # Why was SW5..SW7 GND unconnected? Because SW5..SW7's inner ring on F.Cu is isolated by the circular button ring!
    # Adding a B.Cu trace from (cx+0.48, 33.5) straight RIGHT to (cx+6.5, 38.25) connects SW5..SW7 straight to the open B.Cu GND!
    # Wait: even cleaner — put Row 1 +5V bus at Y=32.0 and connect C105..C108 Pad 2 GND (cx+0.48, 33.5) -> (cx+0.48, 34.4) -> (cx+6.5, 34.4) -> via (cx+6.5, 38.25)!
    nr.poly("+5V", B, [(9.775, 32.0), (87.02, 32.0)], width=0.38, miter=0.0)
    for cx in GRID:
        nr.poly("+5V", B, [(cx - 0.48, 32.0), (cx - 0.48, 33.5)], width=0.28, miter=0.0)
        nr.poly("+5V", B, [(cx - 2.725, 32.0), (cx - 2.725, 36.75)], width=0.26, miter=0.0)
        # Connect SW5..8 GND pocket (cx+0.48, 33.5) directly to open GND via (use cx+4.0 for cx=87.5 to clear LED_DIN_05 at 94.2!)
        gx_r1 = 93.3 if cx > 80.0 else cx + 6.5
        nr.poly("GND", B, [(cx + 0.48, 33.5), (gx_r1, 33.5)], width=0.25, miter=0.0)
        nr.via("GND", gx_r1, 33.5)
    # Row 2 bus SOUTH at Y=68.0 -> C109..112 (66.5) & LED9..12 Pad 3 (63.25)
    nr.poly("+5V", B, [(12.02, 68.0), (90.225, 68.0)], width=0.38, miter=0.0)
    for cx in GRID:
        nr.poly("+5V", B, [(cx - 0.48, 68.0), (cx - 0.48, 66.5)], width=0.28, miter=0.0)
        nr.poly("+5V", B, [(cx + 2.725, 68.0), (cx + 2.725, 63.25)], width=0.26, miter=0.0)
    # Row 3 bus NORTH at Y=82.0 -> C113..116 (83.5) & LED13..16 Pad 3 (86.75) + GND pocket tie!
    nr.poly("+5V", B, [(9.775, 82.0), (87.02, 82.0)], width=0.38, miter=0.0)
    for cx in GRID:
        nr.poly("+5V", B, [(cx - 0.48, 82.0), (cx - 0.48, 83.5)], width=0.28, miter=0.0)
        nr.poly("+5V", B, [(cx - 2.725, 82.0), (cx - 2.725, 86.75)], width=0.26, miter=0.0)
        if cx < 80.0:
            nr.poly("GND", B, [(cx + 0.48, 83.5), (cx + 6.5, 83.5)], width=0.25, miter=0.0)
            nr.via("GND", cx + 6.5, 83.5)
        else:
            nr.poly("GND", B, [(cx + 0.48, 83.5), (91.3, 83.5), (91.3, 80.0)], width=0.25, miter=0.0)
            nr.via("GND", 91.3, 80.0)

    # Vertical +5V central spine: Row 0 <-> Row 1 at X=50.0, Row 2 <-> Row 3 at X=50.0,
    # Row 1 <-> Row 2 along right margin on F.Cu (X=95.4, clears B.Cu LED turns at 94.2 & M3 at 97.5!),
    # and R1/C20 <-> Row 2 hopping over LED_DIN_11 cleanly on F.Cu at X=55.5!
    nr.poly("+5V", B, [(50.0, 18.0), (50.0, 32.0)], width=0.40, miter=0.0)
    nr.poly("+5V", B, [(50.0, 68.0), (50.0, 82.0)], width=0.40, miter=0.0)
    nr.poly("+5V", B, [(87.02, 32.0), (92.5, 32.0), (92.5, 31.0)], width=0.38, miter=0.3)
    nr.via("+5V", 92.5, 31.0)
    nr.poly("+5V", F, [(92.5, 31.0), (95.4, 31.0), (95.4, 46.5), (93.8, 48.1), (93.8, 51.9), (95.4, 53.5), (95.4, 65.1), (92.5, 68.0)], width=0.38, miter=0.6)
    nr.via("+5V", 92.5, 68.0)
    nr.poly("+5V", B, [(92.5, 68.0), (90.225, 68.0)], width=0.38, miter=0.0)
    # R1.1 (52.49, 57.8) -> via (51.3, 57.8) -> F.Cu right to (55.5, 57.8) -> down to Row 2 +5V (55.5, 68.0); C20.1 ties on B.Cu!
    nr.poly("+5V", B, [(52.49, 57.8), (51.3, 57.8)], width=0.30, miter=0.0)
    nr.via("+5V", 51.3, 57.8)
    nr.poly("+5V", F, [(51.3, 57.8), (55.5, 57.8), (55.5, 68.0)], width=0.36, miter=0.5)
    nr.via("+5V", 55.5, 57.8)
    nr.poly("+5V", B, [(55.5, 57.8), (62.73, 57.8), (62.73, 56.5)], width=0.32, miter=0.4)
    nr.via("+5V", 55.5, 68.0)
    # Pico U1.40 VBUS (1.37, 59.3) straight down to Row 2 +5V bus (12.02, 68.0) on B.Cu (0 vias!)
    nr.poly("+5V", B, [(1.37, 59.3), (1.37, 68.0), (12.02, 68.0)], width=0.40, miter=0.8)

    # =========================================================================
    # 4) 16x PLANAR DIRECT BUTTON SIGNALS (1 via per button, ZERO F.Cu crossings!)
    # =========================================================================
    def btn_route(net, u1_pin, vy, f_pts, sw_idx, ring_deg):
        px, py = nr.pad_xy("U1", u1_pin)
        nr.poly(net, B, [(px, py), (px, vy)], width=0.20, miter=0.0)
        nr.via(net, px, vy)
        rx, ry = nr.sw_ring_pt(sw_idx, ring_deg)
        nr.poly(net, F, [(px, vy)] + f_pts + [(rx, ry)], width=0.20, miter=0.6)

    # --- Top Rows (SW1..SW8) — strict planar non-crossing lanes ---
    # Escape BTN_01 via slightly right to X=2.0 to leave wide clearance to LED_DIN_09 at X=0.85!
    nr.poly("/BTN_01", B, [(1.37, 40.7), (2.0, 41.33), (2.0, 43.4)], width=0.20, miter=0.0)
    nr.via("/BTN_01", 2.0, 43.4)
    nr.poly("/BTN_01", F, [(2.0, 43.4), (2.0, 12.5), nr.sw_ring_pt(1, 180)], width=0.20, miter=0.6)
    btn_route("/BTN_05", 2,  43.4, [(12.5, 43.4)], 5, 90)
    btn_route("/BTN_02", 4,  44.2, [(20.5, 44.2), (20.5, 29.8), (29.8, 29.8), (29.8, 12.5)], 2, 180)
    btn_route("/BTN_06", 5,  45.0, [(21.5, 45.0), (21.5, 34.0), (30.0, 34.0), (30.0, 37.5)], 6, 180)
    btn_route("/BTN_03", 11, 44.2, [(44.5, 44.2), (44.5, 12.5)], 3, 180)
    btn_route("/BTN_04", 14, 45.0, [(45.3, 45.0), (45.3, 29.8), (79.5, 29.8), (79.5, 12.5)], 4, 180)
    btn_route("/BTN_07", 12, 45.8, [(46.1, 45.8), (46.1, 37.5)], 7, 180)
    btn_route("/BTN_08", 15, 46.6, [(87.5, 46.6)], 8, 90)

    # --- Bottom Rows (SW9..SW16) — strict planar non-crossing lanes (all >= 0.70 mm pitch!) ---
    btn_route("/BTN_09", 34, 54.8, [(12.5, 54.8)], 9, -90)
    btn_route("/BTN_13", 32, 54.8, [(21.69, 70.2), (19.8, 70.2), (19.8, 87.5)], 13, 0)
    btn_route("/BTN_10", 31, 54.0, [(28.0, 54.0), (28.0, 62.5)], 10, 180)
    btn_route("/BTN_14", 29, 55.6, [(46.5, 55.6), (46.5, 87.5)], 14, 0)
    btn_route("/BTN_11", 27, 53.6, [(62.5, 53.6)], 11, -90)
    btn_route("/BTN_15", 26, 55.0, [(47.3, 55.0), (47.3, 87.5)], 15, 180)
    btn_route("/BTN_12", 25, 52.8, [(87.5, 52.8)], 12, -90)
    btn_route("/BTN_16", 24, 54.4, [(48.1, 54.4), (48.1, 70.2), (79.5, 70.2), (79.5, 87.5)], 16, 180)

    # =========================================================================
    # 5) CLEAN GND STITCHING
    # =========================================================================
    for idx, (cx, cy) in enumerate(BUTTON_POS):
        r = idx // 4
        if r in (0, 2):
            vx, vy, ay = cx, cy + 2.50, cy + 3.825
            cap_y = cy + 4.0
        else:
            vx, vy, ay = cx, cy - 2.50, cy - 3.825
            cap_y = cy - 4.0
        nr.via("GND", vx, vy)
        nr.poly("GND", F, [(vx, vy), (cx, ay)], width=0.30, miter=0.0)
        nr.poly("GND", B, [(vx, vy), (cx + 0.48, cap_y)], width=0.25, miter=0.0)
        # Also ground every Row 1 & Row 3 LED Pad 1 [GND] (cx+2.725, cy+0.75) directly to a via outside the ring!
        if r in (1, 3):
            nr.poly("GND", B, [(cx + 2.725, cy + 0.75), (cx + 6.5, cy + 0.75)], width=0.25, miter=0.0)
            nr.via("GND", cx + 6.5, cy + 0.75)

    for vx, vy in [
        (25.0, 4.0), (75.0, 4.0), (25.0, 96.0), (75.0, 96.0),
        (25.0, 25.0), (75.0, 25.0), (25.0, 75.0), (75.0, 75.0),
        (52.5, 22.0), (52.5, 78.0), (88.0, 29.0), (88.0, 71.0),
        (12.5, 29.0), (37.5, 29.0), (62.5, 29.0),
        (12.5, 72.0), (37.5, 72.0), (62.5, 72.0),
        (6.45, 42.3), (19.15, 43.0), (31.85, 43.0), (43.2, 42.3),
        (6.45, 57.0), (31.85, 57.0), (44.55, 57.0),
        (82.0, 46.0), (82.0, 54.0), (91.5, 46.0), (91.5, 54.0),
        # Unify Row 0 & Row 2 B.Cu GND pockets directly into main F.Cu GND plane (0 unconnected items!)
        (28.5, 16.5), (52.5, 16.5), (77.5, 16.5),
        (26.5, 66.5), (52.5, 66.5), (77.5, 66.5),
    ]:
        nr.via("GND", vx, vy)


def add_gnd_zones(board, gnd_net):
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetNet(gnd_net)
        zone.SetLayer(layer)
        zone.SetLocalClearance(MM(0.18))
        zone.SetMinThickness(MM(0.15))
        zone.SetThermalReliefGap(MM(0.18))
        zone.SetThermalReliefSpokeWidth(MM(0.22))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if layer == pcbnew.B_Cu else pcbnew.ZONE_CONNECTION_THERMAL)
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        poly = zone.Outline()
        poly.NewOutline()
        for x, y in [(0.3, 0.3), (99.7, 0.3), (99.7, 99.7), (0.3, 99.7)]:
            poly.Append(MM(x), MM(y))
        board.Add(zone)


def main():
    comps, nets = export_xml_netlist()
    board = pcbnew.NewBoard(str(ROOT / f"{NAME}.kicad_pcb"))
    board.SetCopperLayerCount(2)

    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.15)
    ds.m_ViasMinSize = MM(0.45)
    ds.m_ViasMinDrill = MM(0.25)
    ds.m_CopperEdgeClearance = MM(0.20)
    ds.m_HoleClearance = MM(0.25)
    ds.m_MinClearance = MM(0.15)

    add_edge_rect(board, 0.0, 0.0, 100.0, 100.0, r=1.0)

    net_objs = {}
    for nname in sorted(nets.keys()):
        ni = pcbnew.NETINFO_ITEM(board, nname)
        board.Add(ni)
        net_objs[nname] = ni

    placements = build_placements()
    fp_map = {}
    for ref, info in comps.items():
        x, y, rot, is_bot = placements[ref]
        fp = load_fp(info["fp"])
        fp.SetReference(ref)
        fp.SetValue(info["val"])
        if info["path"]:
            fp.SetPath(pcbnew.KIID_PATH(info["path"]))
        if info["lcsc"]:
            fp.SetField("LCSC", info["lcsc"])
            for fld in fp.GetFields():
                if fld.GetName() == "LCSC":
                    fld.SetVisible(False)
        if info["dnp"]:
            fp.SetDNP(True)
        if info["ex_bom"] or info["dnp"]:
            fp.SetExcludedFromBOM(True)
        fp.Value().SetVisible(False)
        if ref not in ("U1", "U2", "J1"):
            fp.Reference().SetVisible(False)
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        board.Add(fp)
        if is_bot:
            fp.Flip(pcbnew.VECTOR2I(MM(x), MM(y)), True)
        if rot != 0.0:
            fp.SetOrientationDegrees(rot)
        fp_map[ref] = fp

    for nname, nodes in nets.items():
        ni = net_objs[nname]
        for ref, pin in nodes:
            for pad in fp_map[ref].Pads():
                if pad.GetNumber() == pin:
                    pad.SetNet(ni)

    for i, (x, y) in enumerate(NUB_POS, start=1):
        add_stock_npth_hole(board, x, y, "MountingHole_3.2mm_M3", f"NUB{i}")

    nr = NeonRouter(board, net_objs, fp_map)
    route_all_final(nr)

    # Add matching top (F.SilkS) & bottom (B.SilkS, mirrored) button/LED index labels ("1".."16" = LED1..LED16)
    for led_idx, (lx, ly) in enumerate(LED_POS, start=1):
        for layer, mirrored in ((pcbnew.F_SilkS, False), (pcbnew.B_SilkS, True)):
            ty = ly + 5.6 if (layer == pcbnew.B_SilkS and ly > 50.0) else ly - 5.6
            txt = pcbnew.PCB_TEXT(board)
            txt.SetText(str(led_idx))
            txt.SetLayer(layer)
            txt.SetPosition(pcbnew.VECTOR2I(MM(lx - 5.6), MM(ty)))
            txt.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2)))
            txt.SetTextThickness(MM(0.20))
            txt.SetMirrored(mirrored)
            board.Add(txt)

    add_gnd_zones(board, net_objs["GND"])

    pcb_path = ROOT / f"{NAME}.kicad_pcb"
    pcbnew.SaveBoard(str(pcb_path), board)
    board2 = pcbnew.LoadBoard(str(pcb_path))
    pcbnew.ZONE_FILLER(board2).Fill(board2.Zones())
    pcbnew.SaveBoard(str(pcb_path), board2)
    print(f"Saved Neon-routed board to {pcb_path}")


if __name__ == "__main__":
    main()
