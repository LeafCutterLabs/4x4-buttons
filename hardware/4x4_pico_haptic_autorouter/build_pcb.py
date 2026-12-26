"""Build, place, route, and zone-fill the 100x100 mm 2-layer KiCad 10 PCB.

Run with KiCad 10's bundled Python:
    "C:\Program Files\KiCad\10.0\bin\python.exe" build_pcb.py
"""
from pathlib import Path
import heapq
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
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_id} from {lib_path}")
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


def clean_led_silkscreen(fp):
    """Move stock SK6812MINI-E silkscreen graphics that clip pads/cutouts onto B.Fab, keeping clean polarity mark."""
    for gi in list(fp.GraphicalItems()):
        if gi.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            gi.SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)


def build_placements():
    pos = {}
    for i, (x, y) in enumerate(BUTTON_POS, start=1):
        pos[f"SW{i}"] = (x, y, 0.0, False)

    for i, ((r, c), (x, y)) in enumerate(zip(LED_ORDER_RC, LED_POS), start=1):
        rot = 0.0 if (r % 2 == 0) else 180.0
        pos[f"LED{i}"] = (x, y, rot, True)
        # 100nF cap offset 4.3 mm away from LED center (leaves wide GND pour highway between LED and cap!)
        cy = y - 4.3 if r in (0, 1) else y + 4.3
        pos[f"C{100+i}"] = (x, cy, 0.0, True)

    pos["U1"] = (25.5, 50.0, 0.0, True)
    pos["U2"] = (62.0, 50.0, 0.0, True)
    pos["C2"] = (57.5, 53.5, 90.0, True)     # 1uF REG
    pos["C3"] = (66.5, 53.5, 90.0, True)     # 1uF VDD
    pos["C19"] = (66.5, 46.5, 90.0, True)    # 10uF 3V3 bulk
    pos["R2"] = (54.5, 48.0, 0.0, True)      # 4.7k SDA pull-up
    pos["R3"] = (54.5, 50.5, 0.0, True)      # 4.7k SCL pull-up

    pos["Q1"] = (54.5, 55.0, 0.0, True)
    pos["R1"] = (59.0, 56.5, 180.0, True)
    pos["C20"] = (63.5, 56.5, 0.0, True)

    # Shifted left to X=70.5 so 0619AAC LRA (72.7..94.2 mm) cleanly clears right-center M3 hole at (97.5, 50.0)
    pos["J1"] = (70.5, 50.0, 0.0, True)

    for i, (x, y) in enumerate(M3_HOLE_POS, start=1):
        pos[f"MH{i}"] = (x, y, 0.0, False)

    return pos


# ---------------------------------------------------------------------------
# Fast 2-Layer 0.25 mm Grid A* Router
# ---------------------------------------------------------------------------
class FastGridRouter:
    def __init__(self, board, pitch=0.25):
        self.board = board
        self.pitch = pitch
        self.nx = int(round(100.0 / pitch)) + 1
        self.ny = int(round(100.0 / pitch)) + 1
        self.stride = self.ny * self.nx
        self.owner = [0] * (2 * self.stride)
        self.halo = [0] * (2 * self.stride)
        self.via_blk = bytearray(self.stride)
        self.net_ids = {}
        self._rasterize_static()

    def nid(self, name):
        if name not in self.net_ids:
            self.net_ids[name] = len(self.net_ids) + 1
        return self.net_ids[name]

    def to_grid(self, x, y):
        return int(round(x / self.pitch)), int(round(y / self.pitch))

    def to_mm(self, gx, gy):
        return gx * self.pitch, gy * self.pitch

    def _idx(self, l, gx, gy):
        return l * self.stride + gy * self.nx + gx

    def _mark_solid_circle(self, cx, cy, r, layers, block_via=True):
        gx0 = max(0, int(math.floor((cx - r) / self.pitch)))
        gx1 = min(self.nx - 1, int(math.ceil((cx + r) / self.pitch)))
        gy0 = max(0, int(math.floor((cy - r) / self.pitch)))
        gy1 = min(self.ny - 1, int(math.ceil((cy + r) / self.pitch)))
        r2 = r * r
        nx, stride = self.nx, self.stride
        owner, vblk = self.owner, self.via_blk
        for gy in range(gy0, gy1 + 1):
            yy = gy * self.pitch
            row = gy * nx
            for gx in range(gx0, gx1 + 1):
                xx = gx * self.pitch
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r2:
                    pos = row + gx
                    for l in layers:
                        owner[l * stride + pos] = -1
                    if block_via:
                        vblk[pos] = 1

    def _mark_solid_rect(self, x0, y0, x1, y1, layers, block_via=True):
        gx0 = max(0, int(math.floor(x0 / self.pitch)))
        gx1 = min(self.nx - 1, int(math.ceil(x1 / self.pitch)))
        gy0 = max(0, int(math.floor(y0 / self.pitch)))
        gy1 = min(self.ny - 1, int(math.ceil(y1 / self.pitch)))
        nx, stride = self.nx, self.stride
        owner, vblk = self.owner, self.via_blk
        for gy in range(gy0, gy1 + 1):
            row = gy * nx
            for gx in range(gx0, gx1 + 1):
                pos = row + gx
                for l in layers:
                    owner[l * stride + pos] = -1
                if block_via:
                    vblk[pos] = 1

    def _mark_pad_rect(self, x0, y0, x1, y1, layers, net_id):
        gx0 = max(0, int(math.floor(x0 / self.pitch)))
        gx1 = min(self.nx - 1, int(math.ceil(x1 / self.pitch)))
        gy0 = max(0, int(math.floor(y0 / self.pitch)))
        gy1 = min(self.ny - 1, int(math.ceil(y1 / self.pitch)))
        nx, stride = self.nx, self.stride
        owner, vblk = self.owner, self.via_blk
        for gy in range(gy0, gy1 + 1):
            row = gy * nx
            for gx in range(gx0, gx1 + 1):
                pos = row + gx
                for l in layers:
                    k = l * stride + pos
                    cur = owner[k]
                    if cur == 0:
                        owner[k] = net_id
                    elif cur != net_id:
                        owner[k] = -1
                vblk[pos] = 1

    def _rasterize_static(self):
        self._mark_solid_rect(0.0, 0.0, 100.0, 0.6, [0, 1])
        self._mark_solid_rect(0.0, 99.4, 100.0, 100.0, [0, 1])
        self._mark_solid_rect(0.0, 0.0, 0.6, 100.0, [0, 1])
        self._mark_solid_rect(99.4, 0.0, 100.0, 100.0, [0, 1])

        for x, y in LED_POS:
            self._mark_solid_rect(x - 2.05, y - 1.85, x + 2.05, y + 1.85, [0, 1])
            self._mark_solid_circle(x, y, 6.20, [0], block_via=True)

        for x, y in NUB_POS:
            self._mark_solid_circle(x, y, 2.45, [0, 1], block_via=True)
        for x, y in M3_HOLE_POS:
            self._mark_solid_circle(x, y, 2.75, [0, 1], block_via=True)

        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            if ref.startswith("SW") or ref.startswith("NUB") or ref.startswith("MH") or ref.startswith("H"):
                continue
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                m = 0.14 if (ref == "U2" or ref.startswith("LED")) else 0.25
                x0, y0 = mm(bb.GetLeft()) - m, mm(bb.GetTop()) - m
                x1, y1 = mm(bb.GetRight()) + m, mm(bb.GetBottom()) + m
                nname = pad.GetNetname()
                nid = self.nid(nname) if nname else -1
                lset = pad.GetLayerSet()
                layers = []
                if lset.Contains(pcbnew.F_Cu):
                    layers.append(0)
                if lset.Contains(pcbnew.B_Cu):
                    layers.append(1)
                self._mark_pad_rect(x0, y0, x1, y1, layers, nid)

    def _free_for(self, k, nid):
        v = self.owner[k]
        if v != 0 and v != nid:
            return False
        h = self.halo[k]
        if h != 0 and h != nid:
            return False
        return True

    def stamp_via(self, gx, gy, nid):
        nx, ny, stride = self.nx, self.ny, self.stride
        owner, halo, vblk = self.owner, self.halo, self.via_blk
        for l in (0, 1):
            base = l * stride
            owner[base + gy * nx + gx] = nid
            # Keep other nets >= 0.70 mm center-to-center from a 0.46 mm via -> >= 0.35 mm gap!
            for dy in (-2, -1, 0, 1, 2):
                ny_ = gy + dy
                if 0 <= ny_ < ny:
                    row = ny_ * nx
                    for dx in (-2, -1, 0, 1, 2):
                        if dx * dx + dy * dy > 8:
                            continue
                        nx_ = gx + dx
                        if 0 <= nx_ < nx:
                            k = base + row + nx_
                            if halo[k] == 0:
                                halo[k] = nid
                            elif halo[k] != nid:
                                halo[k] = -1
                            vblk[row + nx_] = 1

    def stamp_track_cell(self, l, gx, gy, nid, halo_r=1):
        nx, ny, stride = self.nx, self.ny, self.stride
        base = l * stride
        owner, halo = self.owner, self.halo
        owner[base + gy * nx + gx] = nid
        for dy in range(-halo_r, halo_r + 1):
            ny_ = gy + dy
            if 0 <= ny_ < ny:
                row = ny_ * nx
                for dx in range(-halo_r, halo_r + 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx_ = gx + dx
                    if 0 <= nx_ < nx:
                        k = base + row + nx_
                        if halo[k] == 0:
                            halo[k] = nid
                        elif halo[k] != nid:
                            halo[k] = -1
        # Also block vias of OTHER nets within +/-2 cells (0.50 mm) of this track cell in O(1)!
        vblk = self.via_blk
        for dy in (-2, -1, 0, 1, 2):
            ny_ = gy + dy
            if 0 <= ny_ < ny:
                row = ny_ * nx
                for dx in (-2, -1, 0, 1, 2):
                    if dx * dx + dy * dy > 5:
                        continue
                    nx_ = gx + dx
                    if 0 <= nx_ < nx:
                        vblk[row + nx_] = 1

    def find_entry(self, x, y, preferred_layer, nid, max_r=10):
        gx0, gy0 = self.to_grid(x, y)
        nx, ny, stride = self.nx, self.ny, self.stride
        base = preferred_layer * stride
        best = None
        for r in range(max_r + 1):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r:
                        continue
                    gx, gy = gx0 + dx, gy0 + dy
                    if 1 <= gx < nx - 1 and 1 <= gy < ny - 1:
                        if self._free_for(base + gy * nx + gx, nid):
                            d = dx * dx + dy * dy
                            if best is None or d < best[0]:
                                best = (d, gx, gy)
            if best is not None:
                return (preferred_layer, best[1], best[2])
        return None

    def route_pair(self, start_node, end_node, nid):
        sl, sx, sy = start_node
        el, ex, ey = end_node
        nx, ny, stride = self.nx, self.ny, self.stride
        owner, halo, vblk = self.owner, self.halo, self.via_blk
        start_k = sl * stride + sy * nx + sx
        end_k = el * stride + ey * nx + ex
        pq = [(abs(sx - ex) + abs(sy - ey), 0.0, start_k)]
        dist = {start_k: 0.0}
        prev = {}
        while pq:
            _, g, k = heapq.heappop(pq)
            if k == end_k:
                path = []
                cur = k
                while cur in prev:
                    l = cur // stride
                    rem = cur - l * stride
                    y = rem // nx
                    x = rem - y * nx
                    path.append((l, x, y))
                    cur = prev[cur]
                l = cur // stride
                rem = cur - l * stride
                y = rem // nx
                x = rem - y * nx
                path.append((l, x, y))
                path.reverse()
                return path
            if g > dist.get(k, 1e18):
                continue
            l = k // stride
            rem = k - l * stride
            y = rem // nx
            x = rem - y * nx
            for dx, dy, dk in ((1, 0, 1), (-1, 0, -1), (0, 1, nx), (0, -1, -nx)):
                nx_, ny_ = x + dx, y + dy
                if 1 <= nx_ < nx - 1 and 1 <= ny_ < ny - 1:
                    nk = k + dk
                    ov = owner[nk]
                    if ov != 0 and ov != nid:
                        continue
                    hv = halo[nk]
                    if hv != 0 and hv != nid:
                        continue
                    if ov == nid:
                        step = 0.2
                    else:
                        step = 1.0 + (0.06 if (l == 0 and dx != 0) or (l == 1 and dy != 0) else 0.0)
                    ng = g + step
                    if ng < dist.get(nk, 1e18):
                        dist[nk] = ng
                        prev[nk] = k
                        h = 1.35 * (abs(nx_ - ex) + abs(ny_ - ey) + (6.0 if l != el else 0.0))
                        heapq.heappush(pq, (ng + h, ng, nk))
            if not vblk[rem]:
                nk = (1 - l) * stride + rem
                ov = owner[nk]
                hv = halo[nk]
                if (ov == 0 or ov == nid) and (hv == 0 or hv == nid):
                    ng = g + 9.0
                    if ng < dist.get(nk, 1e18):
                        dist[nk] = ng
                        prev[nk] = k
                        h = 1.35 * (abs(x - ex) + abs(y - ey))
                        heapq.heappush(pq, (ng + h, ng, nk))
        return None

    def commit_path(self, path, net_obj, width_mm):
        nid = self.nid(net_obj.GetNetname())
        halo_r = 2 if width_mm >= 0.30 else 1
        layer_id = [pcbnew.F_Cu, pcbnew.B_Cu]
        for idx, (l, gx, gy) in enumerate(path):
            is_via = (idx > 0 and path[idx - 1][0] != l) or (idx + 1 < len(path) and path[idx + 1][0] != l)
            if is_via:
                self.stamp_via(gx, gy, nid)
            else:
                self.stamp_track_cell(l, gx, gy, nid, halo_r=halo_r)
        i = 0
        while i < len(path) - 1:
            l0, x0, y0 = path[i]
            l1, x1, y1 = path[i + 1]
            if l0 != l1:
                via = pcbnew.PCB_VIA(self.board)
                via.SetPosition(pcbnew.VECTOR2I(MM(x0 * self.pitch), MM(y0 * self.pitch)))
                via.SetWidth(MM(0.50))
                via.SetDrill(MM(0.25))
                via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                via.SetNet(net_obj)
                self.board.Add(via)
                i += 1
                continue
            dx, dy = x1 - x0, y1 - y0
            j = i + 1
            while j + 1 < len(path) and path[j + 1][0] == l0 and (path[j + 1][1] - path[j][1], path[j + 1][2] - path[j][2]) == (dx, dy):
                j += 1
            lx, ly = path[j][1], path[j][2]
            tr = pcbnew.PCB_TRACK(self.board)
            tr.SetStart(pcbnew.VECTOR2I(MM(x0 * self.pitch), MM(y0 * self.pitch)))
            tr.SetEnd(pcbnew.VECTOR2I(MM(lx * self.pitch), MM(ly * self.pitch)))
            tr.SetWidth(MM(width_mm))
            tr.SetLayer(layer_id[l0])
            tr.SetNet(net_obj)
            self.board.Add(tr)
            i = j

    def add_stub(self, x1, y1, x2, y2, layer_idx, net_obj, width_mm):
        if math.hypot(x1 - x2, y1 - y2) < 0.01:
            return
        tr = pcbnew.PCB_TRACK(self.board)
        tr.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        tr.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        tr.SetWidth(MM(width_mm))
        tr.SetLayer(pcbnew.F_Cu if layer_idx == 0 else pcbnew.B_Cu)
        tr.SetNet(net_obj)
        self.board.Add(tr)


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

    router = FastGridRouter(board, pitch=0.25)
    gnd_net = net_objs["GND"]
    gnd_nid = router.nid("GND")

    def stamp_line(l, x1, y1, x2, y2, nid, halo_r=1):
        steps = max(2, int(math.ceil(math.hypot(x2 - x1, y2 - y1) / 0.15)))
        for s in range(steps + 1):
            t = s / steps
            gx, gy = router.to_grid(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
            router.stamp_track_cell(l, gx, gy, nid, halo_r=halo_r)

    # 1) Pre-place SW1..SW16 GND vias inside each button inner ring BEFORE routing!
    # Rows 0 & 1 (Y=12.5, 37.5): NORTH side (cy-2.50, away from Pico at Y=39.5)
    # Rows 2 & 3 (Y=62.5, 87.5): SOUTH side (cy+2.50, away from Pico at Y=60.5)
    for idx, (cx, cy) in enumerate(BUTTON_POS):
        r = idx // 4
        if r in (0, 1):
            vx, vy = cx, cy - 2.50
            ay = cy - 3.825
        else:
            vx, vy = cx, cy + 2.50
            ay = cy + 3.825
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
        via.SetWidth(MM(0.50))
        via.SetDrill(MM(0.25))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(gnd_net)
        board.Add(via)
        router.add_stub(vx, vy, cx, ay, 0, gnd_net, 0.30)
        if r in (1, 2):
            target_cy = cy - 4.3 if r == 1 else cy + 4.3
            for cref, cfp in fp_map.items():
                if cref.startswith("C10") or cref.startswith("C11"):
                    if abs(mm(cfp.GetPosition().x) - cx) < 0.2 and abs(mm(cfp.GetPosition().y) - target_cy) < 0.2:
                        for cpad in cfp.Pads():
                            if cpad.GetNetname() == "GND":
                                cpx, cpy = mm(cpad.GetPosition().x), mm(cpad.GetPosition().y)
                                router.add_stub(vx, vy, cpx, cpy, 1, gnd_net, 0.25)
                                stamp_line(1, vx, vy, cpx, cpy, gnd_nid, halo_r=1)
        else:
            for lref, lfp in fp_map.items():
                if lref.startswith("LED"):
                    if abs(mm(lfp.GetPosition().x) - cx) < 0.2 and abs(mm(lfp.GetPosition().y) - cy) < 0.2:
                        for lpad in lfp.Pads():
                            if lpad.GetNetname() == "GND":
                                lpx, lpy = mm(lpad.GetPosition().x), mm(lpad.GetPosition().y)
                                router.add_stub(lpx, lpy, lpx, vy, 1, gnd_net, 0.22)
                                router.add_stub(lpx, vy, vx, vy, 1, gnd_net, 0.22)
                                stamp_line(1, lpx, lpy, lpx, vy, gnd_nid, halo_r=1)
                                stamp_line(1, lpx, vy, vx, vy, gnd_nid, halo_r=1)
        gx, gy = router.to_grid(vx, vy)
        router.stamp_via(gx, gy, gnd_nid)

    # Pre-tie R2 & R3 +3V3 pads (2.5 mm vertical straight line on B.Cu)
    v33_net = net_objs["+3V3"]
    v33_nid = router.nid("+3V3")
    r2_p1 = next(p for p in fp_map["R2"].Pads() if p.GetNetname() == "+3V3")
    r3_p1 = next(p for p in fp_map["R3"].Pads() if p.GetNetname() == "+3V3")
    router.add_stub(mm(r2_p1.GetPosition().x), mm(r2_p1.GetPosition().y), mm(r3_p1.GetPosition().x), mm(r3_p1.GetPosition().y), 1, v33_net, 0.25)
    stamp_line(1, mm(r2_p1.GetPosition().x), mm(r2_p1.GetPosition().y), mm(r3_p1.GetPosition().x), mm(r3_p1.GetPosition().y), v33_nid, halo_r=1)

    # Pre-tie each Row 1 decoupling cap C105..C108 +5V pad directly to its LED's +5V pad on B.Cu!
    v5_net = net_objs["+5V"]
    v5_nid = router.nid("+5V")
    for i in range(5, 9):
        lfp = fp_map[f"LED{i}"]
        cfp = fp_map[f"C{100+i}"]
        lp = next(p for p in lfp.Pads() if p.GetNetname() == "+5V")
        cp = next(p for p in cfp.Pads() if p.GetNetname() == "+5V")
        lx_, ly_ = mm(lp.GetPosition().x), mm(lp.GetPosition().y)
        cx_, cy_ = mm(cp.GetPosition().x), mm(cp.GetPosition().y)
        # L-bend outside LED body: (cx_, cy_) -> (lx_, cy_) -> (lx_, ly_)
        router.add_stub(cx_, cy_, lx_, cy_, 1, v5_net, 0.25)
        router.add_stub(lx_, cy_, lx_, ly_, 1, v5_net, 0.25)
        stamp_line(1, cx_, cy_, lx_, cy_, v5_nid, halo_r=1)
        stamp_line(1, lx_, cy_, lx_, ly_, v5_nid, halo_r=1)

    # Drop a dedicated GND via right outside LED5..LED8 Pad 1 [GND] (on the +X side at lx + 6.50, clear of +5V!)
    for i in range(5, 9):
        ref = f"LED{i}"
        lx, ly = mm(fp_map[ref].GetPosition().x), mm(fp_map[ref].GetPosition().y)
        for pad in fp_map[ref].Pads():
            if pad.GetNetname() == "GND":
                px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
                side = -1.0 if px < lx else 1.0
                gvx = round((lx + side * 6.50) * 4.0) / 4.0
                gvy = round(py * 4.0) / 4.0
                router.add_stub(px, py, gvx, gvy, 1, gnd_net, 0.22)
                stamp_line(1, px, py, gvx, gvy, gnd_nid, halo_r=1)
                via = pcbnew.PCB_VIA(board)
                via.SetPosition(pcbnew.VECTOR2I(MM(gvx), MM(gvy)))
                via.SetWidth(MM(0.50))
                via.SetDrill(MM(0.25))
                via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                via.SetNet(gnd_net)
                board.Add(via)
                gx, gy = router.to_grid(gvx, gvy)
                router.stamp_via(gx, gy, gnd_nid)
        # Also reserve SW Pad 1 exit stub at (cx, cy - 6.50) on F.Cu so no other trace crosses it!
        sw_ref = f"SW{idx+1}"
        sw_net = next(p.GetNetname() for p in fp_map[sw_ref].Pads() if p.GetNumber() == "1")
        sw_nid = router.nid(sw_net)
        for sy_step in (cy - 5.50, cy - 5.75, cy - 6.00, cy - 6.25, cy - 6.50):
            sgx, sgy = router.to_grid(cx, sy_step)
            router.stamp_track_cell(0, sgx, sgy, sw_nid, halo_r=1)

    # 2) Fan out LED1..LED16 DIN/DOUT/+5V pads outward in X (+/-4.25 mm from LED center)
    led_fanout = {}
    for i in range(1, 17):
        ref = f"LED{i}"
        lx, ly = mm(fp_map[ref].GetPosition().x), mm(fp_map[ref].GetPosition().y)
        for pad in fp_map[ref].Pads():
            pnum = pad.GetNumber()
            nname = pad.GetNetname()
            if not nname or nname == "GND" or nname.startswith("unconnected-"):
                continue
            px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
            side = -1.0 if px < lx else 1.0
            fx = round((lx + side * 4.25) * 4.0) / 4.0
            fy = round(py * 4.0) / 4.0
            ni = net_objs[nname]
            router.add_stub(px, py, fx, fy, 1, ni, 0.20)
            gx, gy = router.to_grid(fx, fy)
            router.stamp_track_cell(1, gx, gy, router.nid(nname), halo_r=1)
            led_fanout[(ref, pnum)] = (fx, fy)

    # 3) Dynamic non-crossing fanout for 0.5 mm pitch U2 (DRV2605LDGSR at 62.0, 50.0)
    u2_fanout = {}
    u2_cx, u2_cy = 62.0, 50.0
    for pad in fp_map["U2"].Pads():
        pnum = pad.GetNumber()
        px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        nname = pad.GetNetname()
        if not nname or nname == "GND" or nname.startswith("unconnected-"):
            continue
        side = -1.0 if px < u2_cx else 1.0
        dy = py - u2_cy
        fx = u2_cx + side * 3.5
        fy = round((u2_cy + dy * 2.2) * 4.0) / 4.0
        mid_x = px + side * 0.75
        ni = net_objs[nname]
        nid = router.nid(nname)
        router.add_stub(px, py, mid_x, py, 1, ni, 0.18)
        router.add_stub(mid_x, py, fx, fy, 1, ni, 0.18)
        stamp_line(1, px, py, mid_x, py, nid, halo_r=1)
        stamp_line(1, mid_x, py, fx, fy, nid, halo_r=1)
        u2_fanout[pnum] = (fx, fy)

    # 4) Escape U1 (Pico) button pins with STAGGERED Y (no horizontal via wall!)
    u1_btn_escape = {}
    top_idx, bot_idx = 0, 0
    for pad in fp_map["U1"].Pads():
        nname = pad.GetNetname()
        if not nname.lstrip("/").startswith("BTN_"):
            continue
        pnum = pad.GetNumber()
        px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        vx = round(px * 4.0) / 4.0
        if py < 50.0:
            vy = [44.5, 46.0, 47.5, 49.0][top_idx % 4]
            top_idx += 1
        else:
            vy = [55.0, 53.5, 52.0, 50.5][bot_idx % 4]
            bot_idx += 1
        ni = net_objs[nname]
        nid = router.nid(nname)
        router.add_stub(px, py, vx, vy, 1, ni, 0.20)
        stamp_line(1, px, py, vx, vy, nid, halo_r=1)
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
        via.SetWidth(MM(0.50))
        via.SetDrill(MM(0.25))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(ni)
        board.Add(via)
        gx, gy = router.to_grid(vx, vy)
        router.stamp_via(gx, gy, nid)
        u1_btn_escape[pnum] = (vx, vy)

    # Precompute pad-pair distances so BTN_ nets route shortest-first (inner buttons never get boxed in!)
    def net_priority(n):
        b = n.lstrip("/")
        if b in ("I2C_SDA", "I2C_SCL", "LED_DATA_3V3") or b.startswith("Net-"):
            return (0, 0.0, b)
        if b.startswith("LED_DIN_"):
            return (1, 0.0, b)
        if b.startswith("BTN_"):
            pts = []
            for ref, pin in nets[n]:
                for pad in fp_map[ref].Pads():
                    if pad.GetNumber() == pin:
                        pts.append((mm(pad.GetPosition().x), mm(pad.GetPosition().y)))
            d = math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]) if len(pts) >= 2 else 999.0
            return (2, d, b)
        if b in ("+3V3", "+5V"):
            return (3, 0.0, b)
        return (4, 0.0, b)

    failed = []
    for nname in sorted(nets.keys(), key=net_priority):
        if nname == "GND" or nname.startswith("unconnected-"):
            continue
        ni = net_objs[nname]
        nid = router.nid(nname)
        pads = []
        for ref, pin in nets[nname]:
            for pad in fp_map[ref].Pads():
                if pad.GetNumber() == pin:
                    px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
                    pref_l = 0 if pad.GetLayerSet().Contains(pcbnew.F_Cu) and not pad.GetLayerSet().Contains(pcbnew.B_Cu) else 1
                    if ref.startswith("SW"):
                        cx, cy = mm(fp_map[ref].GetPosition().x), mm(fp_map[ref].GetPosition().y)
                        ex, ey = cx, cy - 6.50
                        pads.append((ref, pin, px, py, ex, ey, 0))
                    elif (ref, pin) in led_fanout:
                        fx, fy = led_fanout[(ref, pin)]
                        pads.append((ref, pin, fx, fy, fx, fy, 1))
                    elif ref == "U1" and pin in u1_btn_escape:
                        vx, vy = u1_btn_escape[pin]
                        pads.append((ref, pin, vx, vy, vx, vy, 0))
                    elif ref == "U2" and pin in u2_fanout:
                        fx, fy = u2_fanout[pin]
                        pads.append((ref, pin, fx, fy, fx, fy, 1))
                    else:
                        pads.append((ref, pin, px, py, px, py, pref_l))
        if len(pads) < 2:
            continue

        width = 0.30 if nname in ("+5V", "+3V3") or nname.startswith("Net-(J1") else 0.20

        connected = [0]
        remaining = list(range(1, len(pads)))
        while remaining:
            pairs = []
            for i in connected:
                for j in remaining:
                    d = math.hypot(pads[i][4] - pads[j][4], pads[i][5] - pads[j][5])
                    pairs.append((d, i, j))
            pairs.sort(key=lambda t: t[0])
            target_j = pairs[0][2]
            cand_is = [i for _, i, j in pairs if j == target_j][:4]
            routed_ok = False
            for i in cand_is:
                pA, pB = pads[i], pads[target_j]
                nA = router.find_entry(pA[4], pA[5], pA[6], nid)
                nB = router.find_entry(pB[4], pB[5], pB[6], nid)
                if nA is None or nB is None:
                    continue
                path = router.route_pair(nA, nB, nid)
                if path is not None:
                    router.commit_path(path, ni, width)
                    ax, ay = router.to_mm(nA[1], nA[2])
                    bx, by = router.to_mm(nB[1], nB[2])
                    if pA[0].startswith("SW"):
                        router.add_stub(pA[2], pA[3], pA[4], pA[5], 0, ni, width)
                        router.add_stub(pA[4], pA[5], ax, ay, 0, ni, width)
                    else:
                        router.add_stub(pA[2], pA[3], ax, ay, pA[6], ni, width)
                    if pB[0].startswith("SW"):
                        router.add_stub(pB[2], pB[3], pB[4], pB[5], 0, ni, width)
                        router.add_stub(pB[4], pB[5], bx, by, 0, ni, width)
                    else:
                        router.add_stub(pB[2], pB[3], bx, by, pB[6], ni, width)
                    routed_ok = True
                    break
            if not routed_ok:
                failed.append((nname, pads[cand_is[0]][0], pads[target_j][0], "no_path"))
            remaining.remove(target_j)
            connected.append(target_j)

    # Dense GND stitching grid across open areas + near every LED, cap, Pico GND pad & known pockets!
    stitch_pts = [
        (88.0, 29.0), (89.5, 29.0), (88.0, 20.0),
        (88.0, 66.5), (90.0, 66.5), (85.0, 66.5),
        (37.5, 20.0), (37.5, 29.0), (29.0, 65.5), (52.0, 65.5),
    ]
    for i in range(1, 17):
        ref = f"LED{i}"
        lx, ly = mm(fp_map[ref].GetPosition().x), mm(fp_map[ref].GetPosition().y)
        for pad in fp_map[ref].Pads():
            if pad.GetNetname() == "GND":
                px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
                side = -1.0 if px < lx else 1.0
                stitch_pts.append((lx + side * 4.5, py))
                stitch_pts.append((lx + side * 6.5, py))
    for pad in fp_map["U1"].Pads():
        if pad.GetNetname() == "GND":
            px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
            stitch_pts.append((px, py + (2.2 if py < 50.0 else -2.2)))
    # Also stitch near every decoupling/bulk cap & U2 GND pad so no B.Cu GND pocket is ever isolated!
    for ref, fp in fp_map.items():
        if ref.startswith("C") or ref == "U2":
            for pad in fp.Pads():
                if pad.GetNetname() == "GND":
                    px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
                    for dx, dy in ((0.0, -1.25), (0.0, 1.25), (-1.25, 0.0), (1.25, 0.0)):
                        stitch_pts.append((round((px + dx) * 4.0) / 4.0, round((py + dy) * 4.0) / 4.0))
    for y in range(4, 98, 4):
        for x in range(4, 98, 4):
            stitch_pts.append((float(x), float(y)))

    for vx, vy in stitch_pts:
        gx, gy = router.to_grid(vx, vy)
        if 4 <= gx < router.nx - 4 and 4 <= gy < router.ny - 4:
            if not router.via_blk[gy * router.nx + gx]:
                ok_v = True
                for vdy in (-2, -1, 0, 1, 2):
                    for vdx in (-2, -1, 0, 1, 2):
                        if vdx * vdx + vdy * vdy > 5:
                            continue
                        k0 = router._idx(0, gx + vdx, gy + vdy)
                        k1 = router._idx(1, gx + vdx, gy + vdy)
                        if not (router._free_for(k0, gnd_nid) and router._free_for(k1, gnd_nid)):
                            ok_v = False; break
                    if not ok_v:
                        break
                if ok_v:
                    via = pcbnew.PCB_VIA(board)
                    via.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
                    via.SetWidth(MM(0.50))
                    via.SetDrill(MM(0.25))
                    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                    via.SetNet(gnd_net)
                    board.Add(via)
                    router.stamp_via(gx, gy, gnd_nid)

    add_gnd_zones(board, gnd_net)

    # Save, reload so KiCad 10 initializes board constraints cleanly, then fill zones,
    # automatically stitch any remaining disconnected GND zone islands, and re-fill!
    pcb_path = ROOT / f"{NAME}.kicad_pcb"
    pcbnew.SaveBoard(str(pcb_path), board)
    board2 = pcbnew.LoadBoard(str(pcb_path))
    pcbnew.ZONE_FILLER(board2).Fill(board2.Zones())
    gnd2 = board2.FindNet("GND")
    added_vias = 0
    for z in board2.Zones():
        ps = z.GetFilledPolysList(z.GetLayer())
        for i in range(ps.OutlineCount()):
            outline = ps.Outline(i)
            bb = outline.BBox()
            x0, y0 = mm(bb.GetLeft()), mm(bb.GetTop())
            x1, y1 = mm(bb.GetRight()), mm(bb.GetBottom())
            if (x1 - x0) > 85.0 and (y1 - y0) > 85.0:
                continue
            # Scan every 0.25 mm grid point inside this island for one that is free on both layers
            placed = False
            for gy in range(max(4, int(y0 / 0.25)), min(router.ny - 4, int(y1 / 0.25) + 1)):
                for gx in range(max(4, int(x0 / 0.25)), min(router.nx - 4, int(x1 / 0.25) + 1)):
                    if router.via_blk[gy * router.nx + gx]:
                        continue
                    pt = pcbnew.VECTOR2I(MM(gx * 0.25), MM(gy * 0.25))
                    if not outline.PointInside(pt):
                        continue
                    ok_v = True
                    for vdy in (-2, -1, 0, 1, 2):
                        for vdx in (-2, -1, 0, 1, 2):
                            if vdx * vdx + vdy * vdy > 5:
                                continue
                            k0 = router._idx(0, gx + vdx, gy + vdy)
                            k1 = router._idx(1, gx + vdx, gy + vdy)
                            if not (router._free_for(k0, gnd_nid) and router._free_for(k1, gnd_nid)):
                                ok_v = False; break
                        if not ok_v:
                            break
                    if ok_v:
                        via = pcbnew.PCB_VIA(board2)
                        via.SetPosition(pt)
                        via.SetWidth(MM(0.50))
                        via.SetDrill(MM(0.25))
                        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                        via.SetNet(gnd2)
                        board2.Add(via)
                        router.stamp_via(gx, gy, gnd_nid)
                        added_vias += 1
                        placed = True
                        break
                if placed:
                    break
    if added_vias:
        pcbnew.ZONE_FILLER(board2).Fill(board2.Zones())
    pcbnew.SaveBoard(str(pcb_path), board2)
    print(f"Saved {pcb_path} | Failed routes: {len(failed)} | Auto-stitched islands: {added_vias}")
    for f in failed:
        print("  FAIL:", f)


if __name__ == "__main__":
    main()
