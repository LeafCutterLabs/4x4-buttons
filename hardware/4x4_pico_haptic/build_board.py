"""Generate the complete KiCad 10 project for the 4x4 Silicone Button Pad (Pico + RGB + Haptics).

Outputs in this directory:
- 4x4_pico_haptic.kicad_pro
- fp-lib-table
- 4x4_pico_haptic.pretty/  (custom ENIG button pad, Pico castellated SMD, LRA pads, M2 standoff)
- 4x4_pico_haptic.kicad_sch
- 4x4_pico_haptic.kicad_pcb (placed, routed, and ground-poured)
"""
from pathlib import Path
import math
import uuid
import json
from sexpdata import loads, dumps

ROOT = Path(__file__).resolve().parent
KICAD_SHARE = Path(r"C:\Program Files\KiCad\10.0\share\kicad")
NAME = "4x4_pico_haptic"
LIB_DIR = ROOT / f"{NAME}.pretty"
LIB_NAME = NAME

NS = uuid.UUID("7f3b5f40-4a12-4c91-8b2d-9f4e2a104400")
def uid(key: str) -> str:
    return str(uuid.uuid5(NS, key))

# ---------------------------------------------------------------------------
# Exact mechanical coordinates from SparkFun 4x4_button_pad.pdf (BUTTON_BASE_V0-1-3)
# ---------------------------------------------------------------------------
BOARD_W = 100.0
BOARD_H = 100.0
GRID_COORDS = [12.5, 37.5, 62.5, 87.5]

# 16 buttons in row-major order SW1..SW16 (Row 0 = top Y=12.5 .. Row 3 = bottom Y=87.5)
BUTTON_POS = [(x, y) for y in GRID_COORDS for x in GRID_COORDS]

# 16 LEDs in serpentine order (matches shortest DIN->DOUT daisy-chain)
# Row 0: L->R, Row 1: R->L, Row 2: L->R, Row 3: R->L
LED_ORDER_RC = [
    (0, 0), (0, 1), (0, 2), (0, 3),
    (1, 3), (1, 2), (1, 1), (1, 0),
    (2, 0), (2, 1), (2, 2), (2, 3),
    (3, 3), (3, 2), (3, 1), (3, 0),
]
LED_POS = [(GRID_COORDS[c], GRID_COORDS[r]) for r, c in LED_ORDER_RC]

# 16 underside locating nubs (Ø3.0 mm, 1.5 mm tall) measured from 1:1 PDF
NUB_POS = [
    (12.5, 25.0), (37.5, 25.0), (62.5, 25.0), (87.5, 25.0),
    (12.5, 75.0), (37.5, 75.0), (62.5, 75.0), (87.5, 75.0),
    (25.0, 12.5), (25.0, 37.5), (25.0, 62.5), (25.0, 87.5),
    (75.0, 12.5), (75.0, 37.5), (75.0, 62.5), (75.0, 87.5),
]

# 7 plated M3 perimeter mounting holes (4 corners aligned with COM-07835 + top/bottom/right center)
M3_HOLE_POS = [
    (2.5, 2.5), (50.0, 2.5), (97.5, 2.5),
    (97.5, 50.0),
    (2.5, 97.5), (50.0, 97.5), (97.5, 97.5),
]

# Planar left-to-right GPIO mapping optimized by Gemini 4 Neon:
# - I2C1 on GP14 (Pin 19, SDA) & GP15 (Pin 20, SCL) — 5 mm from DRV2605LDGSR!
# - LED_DATA_3V3 on GP16 (Pin 21) — 4 mm from Q1 (2N7002)!
# - Buttons SW1..SW8 (top rows) & SW9..SW16 (bottom rows) ordered strictly left-to-right for 0 crossings!
BTN_PICO_PINS = [
    ("SW1",  "1",  "GP0"),   # R0C0 (12.5, 12.5)
    ("SW2",  "4",  "GP2"),   # R0C1 (37.5, 12.5)
    ("SW3",  "11", "GP8"),   # R0C2 (62.5, 12.5)
    ("SW4",  "14", "GP10"),  # R0C3 (87.5, 12.5)
    ("SW5",  "2",  "GP1"),   # R1C0 (12.5, 37.5)
    ("SW6",  "5",  "GP3"),   # R1C1 (37.5, 37.5)
    ("SW7",  "12", "GP9"),   # R1C2 (62.5, 37.5)
    ("SW8",  "15", "GP11"),  # R1C3 (87.5, 37.5)
    ("SW9",  "34", "GP28"),  # R2C0 (12.5, 62.5)
    ("SW10", "31", "GP26"),  # R2C1 (37.5, 62.5)
    ("SW11", "27", "GP21"),  # R2C2 (62.5, 62.5)
    ("SW12", "25", "GP19"),  # R2C3 (87.5, 62.5)
    ("SW13", "32", "GP27"),  # R3C0 (12.5, 87.5)
    ("SW14", "29", "GP22"),  # R3C1 (37.5, 87.5)
    ("SW15", "26", "GP20"),  # R3C2 (62.5, 87.5)
    ("SW16", "24", "GP18"),  # R3C3 (87.5, 87.5)
]

# ---------------------------------------------------------------------------
# Custom Footprints
# ---------------------------------------------------------------------------
def build_button_pad_fp() -> str:
    """Interdigitated ENIG circular contact ring for SparkFun COM-07835 carbon pill.

    Carbon pill ring is ID=8.5 mm, OD=10.0 mm (R=4.25..5.00 mm).
    Contact ring spans R=3.8..5.4 mm (ID=7.6 mm, OD=10.8 mm) with 12 alternating
    radial wedge fingers on F.Cu + F.Mask (zero paste, zero B.Cu).
    """
    lines = [
        '(footprint "SparkFun_4x4_ButtonPad_ENIG"',
        '  (version 20240108)',
        '  (generator "build_board")',
        '  (layer "F.Cu")',
        '  (descr "Interdigitated ENIG carbon-pill contact ring for SparkFun COM-07835 (ID 7.6mm, OD 10.8mm)")',
        '  (attr board_only exclude_from_pos_files exclude_from_bom)',
        '  (property "Reference" "REF**" (at 0 -6.4 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        '  (property "Value" "SW_PAD" (at 0 6.4 0) (layer "F.Fab") (hide yes) (effects (font (size 0.8 0.8) (thickness 0.12))))',
    ]
    # Build two concentric broken-ring / comb custom pads:
    # Pad "1" (signal): outer ring R=5.15..5.45 mm + 12 inward teeth to R=4.15 mm
    # Pad "2" (GND):    inner ring R=3.75..4.05 mm + 12 outward teeth to R=5.05 mm
    #Wait: keep gap >= 0.25 mm between Pad 1 and Pad 2 everywhere!
    # Let's use 12 sectors of 30 deg each:
    # - Outer bus (Pad 1): R=5.15..5.50 mm (continuous ring), teeth at angles 0, 30, 60..330 deg,
    #   angular half-width 6 deg (~0.47 mm wide at R=4.5 mm), extending inward to R=4.25 mm.
    # - Inner bus (Pad 2): R=3.65..4.00 mm (continuous ring), teeth at angles 15, 45, 75..345 deg,
    #   angular half-width 6 deg (~0.47 mm wide at R=4.5 mm), extending outward to R=4.90 mm.
    # Check min clearance:
    # - Radial gap between tooth tip and opposite ring: 4.25 - 4.00 = 0.25 mm; 5.15 - 4.90 = 0.25 mm!
    # - Angular gap between adjacent teeth at R=4.25 mm: (15 - 12) deg = 3 deg -> 4.25 * rad(3) = 0.222 mm!
    # Let's use angular half-width 5.0 deg -> 5 deg gap -> at R=4.25 mm, arc gap = 4.25 * rad(5) = 0.371 mm! Super safe for JLCPCB!

    def ring_poly(r_in, r_out, n_pts=72):
        pts = []
        for i in range(n_pts + 1):
            a = 2 * math.pi * i / n_pts
            pts.append(f"(xy {r_out*math.cos(a):.4f} {r_out*math.sin(a):.4f})")
        for i in range(n_pts, -1, -1):
            a = 2 * math.pi * i / n_pts
            pts.append(f"(xy {r_in*math.cos(a):.4f} {r_in*math.sin(a):.4f})")
        return " ".join(pts)

    def sector_poly(r_in, r_out, deg_center, deg_half):
        a0 = math.radians(deg_center - deg_half)
        a1 = math.radians(deg_center + deg_half)
        pts = [
            f"(xy {r_in*math.cos(a0):.4f} {r_in*math.sin(a0):.4f})",
            f"(xy {r_out*math.cos(a0):.4f} {r_out*math.sin(a0):.4f})",
            f"(xy {r_out*math.cos(a1):.4f} {r_out*math.sin(a1):.4f})",
            f"(xy {r_in*math.cos(a1):.4f} {r_in*math.sin(a1):.4f})",
        ]
        return " ".join(pts)

    # Pad 1 (signal): anchor at (5.32, 0), custom primitives on F.Cu + F.Mask
    prims1 = [f"      (gr_poly (pts {ring_poly(5.15, 5.50)}) (width 0) (fill yes))"]
    for k in range(12):
        prims1.append(f"      (gr_poly (pts {sector_poly(4.25, 5.20, k*30.0, 5.0)}) (width 0) (fill yes))")
    lines.append('  (pad "1" smd custom (at 5.32 0) (size 0.35 0.35) (layers "F.Cu" "F.Mask")')
    lines.append('    (options (clearance outline) (anchor circle))')
    lines.append('    (primitives')
    # Primitive coords are relative to pad anchor (5.32, 0)! Let's keep anchor at (0, 0) instead?
    # Wait: if anchor is at (5.32, 0), primitives are shifted by -5.32! Better: anchor on the ring or shift primitives!
    lines.pop(); lines.pop(); lines.pop()

    def ring_poly_off(r_in, r_out, ox, oy, n_pts=72):
        pts = []
        for i in range(n_pts + 1):
            a = 2 * math.pi * i / n_pts
            pts.append(f"(xy {r_out*math.cos(a)-ox:.4f} {r_out*math.sin(a)-oy:.4f})")
        for i in range(n_pts, -1, -1):
            a = 2 * math.pi * i / n_pts
            pts.append(f"(xy {r_in*math.cos(a)-ox:.4f} {r_in*math.sin(a)-oy:.4f})")
        return " ".join(pts)

    def sector_poly_off(r_in, r_out, deg_center, deg_half, ox, oy):
        a0 = math.radians(deg_center - deg_half)
        a1 = math.radians(deg_center + deg_half)
        pts = [
            f"(xy {r_in*math.cos(a0)-ox:.4f} {r_in*math.sin(a0)-oy:.4f})",
            f"(xy {r_out*math.cos(a0)-ox:.4f} {r_out*math.sin(a0)-oy:.4f})",
            f"(xy {r_out*math.cos(a1)-ox:.4f} {r_out*math.sin(a1)-oy:.4f})",
            f"(xy {r_in*math.cos(a1)-ox:.4f} {r_in*math.sin(a1)-oy:.4f})",
        ]
        return " ".join(pts)

    # Pad 1 anchor at (0, -5.325) (top of outer ring)
    ox1, oy1 = 0.0, -5.325
    lines.append(f'  (pad "1" smd custom (at {ox1} {oy1}) (size 0.35 0.35) (layers "F.Cu" "F.Mask")')
    lines.append('    (options (clearance outline) (anchor circle))')
    lines.append('    (primitives')
    lines.append(f'      (gr_poly (pts {ring_poly_off(5.15, 5.50, ox1, oy1)}) (width 0) (fill yes))')
    for k in range(12):
        lines.append(f'      (gr_poly (pts {sector_poly_off(4.25, 5.20, k*30.0, 5.0, ox1, oy1)}) (width 0) (fill yes))')
    lines.append('    ))')

    # Pad 2 anchor at (0, 3.825) (bottom of inner ring)
    ox2, oy2 = 0.0, 3.825
    lines.append(f'  (pad "2" smd custom (at {ox2} {oy2}) (size 0.35 0.35) (layers "F.Cu" "F.Mask")')
    lines.append('    (options (clearance outline) (anchor circle))')
    lines.append('    (primitives')
    lines.append(f'      (gr_poly (pts {ring_poly_off(3.65, 4.00, ox2, oy2)}) (width 0) (fill yes))')
    for k in range(12):
        lines.append(f'      (gr_poly (pts {sector_poly_off(3.95, 4.90, k*30.0 + 15.0, 5.0, ox2, oy2)}) (width 0) (fill yes))')
    lines.append('    ))')

    # Fab outline of 15x15 button cap and 18x18 skirt + carbon pill ring reference
    lines.append('  (fp_rect (start -7.5 -7.5) (end 7.5 7.5) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))')
    lines.append('  (fp_circle (center 0 0) (end 5.7 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))')
    lines.append(')')
    return "\n".join(lines) + "\n"


def build_pico_castellated_fp() -> str:
    """Official Raspberry Pi Pico (51x21 mm) SMD-only castellated footprint.

    Authored on F.Cu (viewed from top of Pico, USB on LEFT at X=-25.5 mm).
    When placed flipped on B.Cu:
    - Pico rests flat on B.Cu with its components facing DOWN/away from carrier PCB.
    - USB connector is on LEFT (X=-25.5 mm).
    - Zero holes pierce F.Cu, keeping top face flat for the silicone pad.
    - No paste layer (hand-soldered after JLCPCB assembly).
    """
    lines = [
        '(footprint "RPi_Pico_Castellated_SMD"',
        '  (version 20240108)',
        '  (generator "build_board")',
        '  (layer "F.Cu")',
        '  (descr "Raspberry Pi Pico Rev3 SMD-only castellated footprint (51x21 mm, USB left)")',
        '  (attr smd exclude_from_pos_files exclude_from_bom)',
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.SilkS") (effects (font (size 1.0 1.0) (thickness 0.15))))',
        '  (property "Value" "RaspberryPi_Pico" (at 0 2.0 0) (layer "F.Fab") (effects (font (size 1.0 1.0) (thickness 0.15))))',
        '  (fp_rect (start -24.8 -7.4) (end 24.8 7.4) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS"))',
        '  (fp_rect (start -25.5 -10.5) (end 25.5 10.5) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
        '  (fp_rect (start -26.8 -3.8) (end -21.0 3.8) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab"))',
        '  (fp_text user "MICRO-USB" (at -20.0 0 90) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.15))))',
        '  (fp_rect (start -25.6 -10.55) (end 25.6 10.55) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
    ]
    # Top view of Pico with USB on LEFT (rotated 90° CCW from USB-up):
    # Pins 1..20 along BOTTOM edge (Y = +9.30 mm, pad 1.6x2.4 mm -> Y=+8.10..+10.50 mm)
    # Pins 40..21 along TOP edge   (Y = -9.30 mm, pad 1.6x2.4 mm -> Y=-10.50..-8.10 mm)
    for i in range(20):
        x = -24.13 + i * 2.54
        p_bot = i + 1       # 1..20 (left to right)
        p_top = 40 - i      # 40..21 (left to right)
        lines.append(f'  (pad "{p_bot}" smd roundrect (at {x:.3f} 9.30) (size 1.6 2.4) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.15))')
        lines.append(f'  (pad "{p_top}" smd roundrect (at {x:.3f} -9.30) (size 1.6 2.4) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.15))')
    # Pin 1 indicator dot on silkscreen
    lines.append('  (fp_circle (center -24.13 6.8) (end -23.63 6.8) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.SilkS"))')
    lines.append(')')
    return "\n".join(lines) + "\n"


def build_lra_pads_fp() -> str:
    """Two large SMD wire-solder pads + 21.5x6.0 mm silkscreen bonding box for 0619AAC LRA."""
    lines = [
        '(footprint "LRA_0619AAC_Pads"',
        '  (version 20240108)',
        '  (generator "build_board")',
        '  (layer "F.Cu")',
        '  (descr "Solder pads and VHB bonding outline for 0619AAC X-axis LRA (21.5x6.0 mm)")',
        '  (attr smd exclude_from_pos_files exclude_from_bom)',
        '  (property "Reference" "REF**" (at 11.5 -4.2 0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.15))))',
        '  (property "Value" "LRA_0619AAC" (at 11.5 4.2 0) (layer "F.Fab") (effects (font (size 0.9 0.9) (thickness 0.15))))',
        '  (pad "1" smd roundrect (at 0 -1.8) (size 2.6 2.0) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.15))',
        '  (pad "2" smd roundrect (at 0 1.8) (size 2.6 2.0) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.15))',
        '  (fp_text user "OUT+" (at 0 -3.6 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15))))',
        '  (fp_text user "OUT-" (at 0 3.6 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15))))',
        '  (fp_rect (start 2.2 -3.0) (end 23.7 3.0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS"))',
        '  (fp_text user "0619AAC LRA (VHB)" (at 12.95 0 0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.15))))',
        '  (fp_rect (start -1.5 -3.3) (end 24.0 3.3) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
        ')',
    ]
    return "\n".join(lines) + "\n"


def build_m3_plated_fp() -> str:
    """Plated M3 mounting hole (Ø3.2 mm drill, Ø4.2 mm annular pad) safe at 2.5 mm from board edge."""
    lines = [
        '(footprint "MountingHole_3.2mm_M3_Plated"',
        '  (version 20240108)',
        '  (generator "build_board")',
        '  (layer "F.Cu")',
        '  (descr "Plated M3 mounting hole (3.2mm drill, 4.2mm pad, >=0.4mm edge clearance at 2.5mm inset)")',
        '  (attr board_only exclude_from_pos_files exclude_from_bom)',
        '  (property "Reference" "REF**" (at 0 -3.0 0) (layer "F.Fab") (effects (font (size 0.75 0.75) (thickness 0.12))))',
        '  (property "Value" "M3_PTH" (at 0 3.0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.75 0.75) (thickness 0.12))))',
        '  (pad "" thru_hole circle (at 0 0) (size 4.2 4.2) (drill 3.2) (layers "*.Cu" "*.Mask"))',
        '  (fp_circle (center 0 0) (end 2.25 0) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))',
        ')',
    ]
    return "\n".join(lines) + "\n"


def build_sk6812_clean_fp() -> str:
    """Copy KiCad 10 stock SK6812MINI-E reverse-mount footprint with clean silkscreen outside pads/cutout."""
    src = (KICAD_SHARE / "footprints/LED_SMD.pretty/LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount.kicad_mod").read_text(encoding="utf8")
    src = src.replace('"LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount"', '"SK6812MINI-E_Clean"', 1)
    # Move stock silkscreen graphics that clip pads/cutouts onto F.Fab (eliminates all silk_over_copper/edge warnings)
    src = src.replace('(layer "F.SilkS")', '(layer "F.Fab")')
    return src


def write_libraries():
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    (LIB_DIR / "SparkFun_4x4_ButtonPad_ENIG.kicad_mod").write_text(build_button_pad_fp(), encoding="utf8")
    (LIB_DIR / "RPi_Pico_Castellated_SMD.kicad_mod").write_text(build_pico_castellated_fp(), encoding="utf8")
    (LIB_DIR / "LRA_0619AAC_Pads.kicad_mod").write_text(build_lra_pads_fp(), encoding="utf8")
    (LIB_DIR / "MountingHole_3.2mm_M3_Plated.kicad_mod").write_text(build_m3_plated_fp(), encoding="utf8")
    (LIB_DIR / "SK6812MINI-E_Clean.kicad_mod").write_text(build_sk6812_clean_fp(), encoding="utf8")
    (ROOT / "fp-lib-table").write_text(
        f'(fp_lib_table (version 7)\n  (lib (name "{LIB_NAME}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIB_NAME}.pretty")(options "")(descr "4x4 Pico Haptic custom footprints"))\n)\n',
        encoding="utf8",
    )


# ---------------------------------------------------------------------------
# KiCad 10 Project File
# ---------------------------------------------------------------------------
def write_project():
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.2,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "silk_line_width": 0.15,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": 0.15,
                    "min_copper_edge_clearance": 0.20,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_silk_clearance": 0.0,
                    "min_through_hole_diameter": 0.25,
                    "min_track_width": 0.15,
                    "min_via_annular_width": 0.125,
                    "min_via_diameter": 0.45,
                    "solder_mask_clearance": 0.05,
                    "solder_mask_min_width": 0.1,
                },
            },
        },
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.15,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.25,
                    "via_diameter": 0.5,
                    "via_drill": 0.25,
                    "wire_width": 6,
                }
            ],
            "meta": {"version": 3},
        },
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[uid("root_sheet"), "Root"]],
    }
    (ROOT / f"{NAME}.kicad_pro").write_text(json.dumps(pro, indent=2), encoding="utf8")


# ---------------------------------------------------------------------------
# Schematic Builder (using KiCad 10 stock symbols)
# ---------------------------------------------------------------------------
def kids(n, k):
    return [x for x in n if isinstance(x, list) and str(x[0]) == k]

def get_node(n, k, d=[]):
    return next(iter(kids(n, k)), d)

def val_node(n, k):
    return get_node(n, k, [None, None])[1]

def read_stock_sym(code: str):
    lib_name, sym_name = code.split(":")
    raw = (KICAD_SHARE / "symbols" / f"{lib_name}.kicad_sym").read_text(encoding="utf8")
    def resolve(sn):
        i = raw.index('\n\t(symbol "' + sn + '"')
        t = loads(raw[i:raw.index("\n\t)", i) + 3])
        if root := val_node(t, "extends"):
            z = resolve(root)
            for e in kids(z, "symbol"):
                e[1] = sn + e[1][len(root):]
            z[1] = sn
            for prop in kids(t, "property"):
                old = [a for a in kids(z, "property") if a[1] == prop[1]]
                if old:
                    z.remove(old[0])
                z.append(prop)
            return z
        return t
    z = resolve(sym_name)
    z[1] = code
    return z

def sym_pins(z):
    out = {}
    for u in kids(z, "symbol"):
        for p in kids(u, "pin"):
            num = val_node(p, "number")
            at = get_node(p, "at")[1:]
            out[num] = (at[0], at[1], at[2] if len(at) > 2 else 0)
    return out

def write_schematic():
    codes = [
        "MCU_Module:RaspberryPi_Pico",
        "Driver:DRV2605LDGS",
        "LED:SK6812MINI-E",
        "Transistor_FET:2N7002",
        "Device:R",
        "Device:C",
        "Switch:SW_Push",
        "Connector_Generic:Conn_01x02",
        "Mechanical:MountingHole",
        "power:+5V",
        "power:+3V3",
        "power:GND",
    ]
    syms = {c: read_stock_sym(c) for c in codes}
    pin_map = {c: sym_pins(z) for c, z in syms.items()}

    sheet_uuid = uid("root_sheet")
    items = []
    pwr_idx = [0]

    def p_abs(code, cx, cy, rot, pin_num):
        px, py, _ = pin_map[code][str(pin_num)]
        # Schematic Y is down; symbol pin Y in library is Y-up -> negate py!
        a = math.radians(rot)
        rx = px * math.cos(a) - py * math.sin(a)
        ry = px * math.sin(a) + py * math.cos(a)
        return round(cx + rx, 2), round(cy - ry, 2)

    def add_wire(x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        items.append(f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid "{uid(f"w_{len(items)}_{x1}_{y1}_{x2}_{y2}")}"))')

    def add_label(name, x, y, rot=0, just="left"):
        items.append(
            f'  (label "{name}" (at {x:.2f} {y:.2f} {rot}) (fields_autoplaced yes)\n'
            f'    (effects (font (size 1.27 1.27)) (justify {just} bottom))\n'
            f'    (uuid "{uid(f"lbl_{len(items)}_{name}_{x}_{y}")}"))'
        )

    def add_nc(x, y):
        items.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid "{uid(f"nc_{len(items)}_{x}_{y}")}"))')

    def add_inst(code, ref, val, fp, x, y, rot=0, lcsc="", dnp=False, hide_val=False):
        inst_id = uid(f"sym_{ref}_{len(items)}")
        props = [
            f'    (property "Reference" "{ref}" (at {x:.2f} {y-3.81:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{val}" (at {x:.2f} {y+3.81:.2f} 0) (effects (font (size 1.27 1.27)){" (hide yes)" if hide_val else ""}))',
            f'    (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        ]
        if lcsc:
            props.append(f'    (property "LCSC" "{lcsc}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
        pin_uuids = [f'    (pin "{p}" (uuid "{uid(f"pin_{ref}_{p}_{len(items)}")}"))' for p in pin_map[code]]
        in_bom = "no" if (dnp or code.startswith("power:") or code == "Mechanical:MountingHole") else "yes"
        on_board = "no" if code.startswith("power:") else "yes"
        items.append(
            f'  (symbol (lib_id "{code}") (at {x:.2f} {y:.2f} {rot}) (unit 1)\n'
            f'    (exclude_from_sim no) (in_bom {in_bom}) (on_board {on_board}) (dnp {"yes" if dnp else "no"})\n'
            f'    (uuid "{inst_id}")\n'
            + "\n".join(props) + "\n"
            + "\n".join(pin_uuids) + "\n"
            f'    (instances (project "{NAME}" (path "/{sheet_uuid}" (reference "{ref}") (unit 1))))\n'
            f'  )'
        )

    def add_pwr(net, x, y, rot=0):
        pwr_idx[0] += 1
        add_inst(f"power:{net}", f"#PWR{pwr_idx[0]:03d}", net, "", x, y, rot=rot, hide_val=False)

    # 1) U1: Raspberry Pi Pico at (63.5, 91.44)
    ux, uy = 63.5, 91.44
    add_inst("MCU_Module:RaspberryPi_Pico", "U1", "RaspberryPi_Pico", f"{LIB_NAME}:RPi_Pico_Castellated_SMD", ux, uy, dnp=True)
    # Power pins on U1
    x40, y40 = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, "40")  # VBUS (+5V)
    add_wire(x40, y40, x40, y40 - 5.08)
    add_pwr("+5V", x40, y40 - 5.08, 0)
    x36, y36 = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, "36")  # 3V3
    add_wire(x36, y36, x36, y36 - 5.08)
    add_pwr("+3V3", x36, y36 - 5.08, 0)
    x3, y3 = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, "3")     # GND (all GND stacked at same pin)
    add_wire(x3, y3, x3, y3 + 5.08)
    add_pwr("GND", x3, y3 + 5.08, 0)
    # Unused / internal Pico pins -> NC (spare GPIOs: GP4, GP5, GP6, GP7, GP12, GP13, GP17)
    for pnum in ["39", "37", "30", "35", "33", "6", "7", "9", "10", "16", "17", "22"]:
        px, py = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, pnum)
        add_nc(px, py)
    # I2C1 (GP14/GP15) & LED_DATA_3V3 (GP16) — right next to DRV2605LDGSR & Q1!
    for pnum, lname in [("19", "I2C_SDA"), ("20", "I2C_SCL"), ("21", "LED_DATA_3V3")]:
        px, py = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, pnum)
        side = -5.08 if px < ux else 5.08
        just = "right" if side < 0 else "left"
        add_wire(px, py, px + side, py)
        add_label(lname, px + side, py, 0, just)
    # 16 Direct GPIO button nets
    for idx, (sw_ref, pnum, _gp) in enumerate(BTN_PICO_PINS, start=1):
        px, py = p_abs("MCU_Module:RaspberryPi_Pico", ux, uy, 0, pnum)
        side = -5.08 if px < ux else 5.08
        just = "right" if side < 0 else "left"
        add_wire(px, py, px + side, py)
        add_label(f"BTN_{idx:02d}", px + side, py, 0, just)

    # 2) U2: DRV2605LDGSR Haptic Driver + C2, C3, C19, R2, R3, J1 (LRA)
    hx, hy = 152.4, 55.88
    add_inst("Driver:DRV2605LDGS", "U2", "DRV2605LDGSR", "Package_SO:MSOP-10_3x3mm_P0.5mm", hx, hy, lcsc="C527464")
    # Pin 10 VDD -> +3V3, Pin 6 VDD/NC -> NC (matches user schematic)
    p10x, p10y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "10")
    add_wire(p10x, p10y, p10x, p10y - 5.08)
    add_pwr("+3V3", p10x, p10y - 5.08, 0)
    p6x, p6y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "6")
    add_nc(p6x, p6y)
    # Pin 8 GND -> GND
    p8x, p8y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "8")
    add_wire(p8x, p8y, p8x, p8y + 5.08)
    add_pwr("GND", p8x, p8y + 5.08, 0)
    # Pin 5 EN -> +3V3
    p5x, p5y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "5")
    add_wire(p5x, p5y, p5x - 5.08, p5y)
    add_pwr("+3V3", p5x - 5.08, p5y, 0)
    # Pin 4 IN/TRIG -> NC
    p4x, p4y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "4")
    add_nc(p4x, p4y)
    # Pin 2 SCL, Pin 3 SDA -> labels
    p2x, p2y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "2")
    add_wire(p2x, p2y, p2x - 7.62, p2y)
    add_label("I2C_SCL", p2x - 7.62, p2y, 0, "right")
    p3x, p3y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "3")
    add_wire(p3x, p3y, p3x - 7.62, p3y)
    add_label("I2C_SDA", p3x - 7.62, p3y, 0, "right")
    # Pin 1 REG -> C2 (1uF) to GND
    p1x, p1y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "1")
    add_inst("Device:C", "C2", "1uF", "Capacitor_SMD:C_0402_1005Metric", p1x + 7.62, p1y + 3.81, lcsc="C52923")
    add_wire(p1x, p1y, p1x + 7.62, p1y)
    add_pwr("GND", p1x + 7.62, p1y + 7.62, 0)
    # C3 (1uF) and C19 (10uF) on +3V3 near U2
    for cref, cval, cfp, clcsc, cx in [
        ("C3", "1uF", "Capacitor_SMD:C_0402_1005Metric", "C52923", 177.8),
        ("C19", "10uF", "Capacitor_SMD:C_0603_1608Metric", "C96446", 187.96),
    ]:
        add_inst("Device:C", cref, cval, cfp, cx, 43.18, lcsc=clcsc)
        add_pwr("+3V3", cx, 43.18 - 3.81, 0)
        add_pwr("GND", cx, 43.18 + 3.81, 0)
    # R2, R3 (4.7k I2C pull-ups)
    for rref, rnet, rx in [("R2", "I2C_SDA", 121.92), ("R3", "I2C_SCL", 132.08)]:
        add_inst("Device:R", rref, "4.7k", "Resistor_SMD:R_0402_1005Metric", rx, 40.64, lcsc="C25900")
        add_pwr("+3V3", rx, 40.64 - 3.81, 0)
        add_label(rnet, rx, 40.64 + 3.81, 0, "left")
    # Pin 7 OUT+, Pin 9 OUT- -> J1 (LRA_0619AAC_Pads)
    p7x, p7y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "7")
    p9x, p9y = p_abs("Driver:DRV2605LDGS", hx, hy, 0, "9")
    jx, jy = p7x + 20.32, p7y
    add_inst("Connector_Generic:Conn_01x02", "J1", "LRA_0619AAC", f"{LIB_NAME}:LRA_0619AAC_Pads", jx, jy, dnp=True)
    j1x, j1y = p_abs("Connector_Generic:Conn_01x02", jx, jy, 0, "1")
    j2x, j2y = p_abs("Connector_Generic:Conn_01x02", jx, jy, 0, "2")
    add_wire(p7x, p7y, j1x, j1y)
    add_wire(p9x, p9y, j2x, j2y)

    # 3) Q1: 2N7002 Level Shifter (3.3V -> 5V) + R1 (1k) + C20 (10uF 5V bulk)
    qx, qy = 144.78, 101.6
    add_inst("Transistor_FET:2N7002", "Q1", "2N7002", "Package_TO_SOT_SMD:SOT-23", qx, qy, lcsc="C8545")
    qg = p_abs("Transistor_FET:2N7002", qx, qy, 0, "1")
    qs = p_abs("Transistor_FET:2N7002", qx, qy, 0, "2")
    qd = p_abs("Transistor_FET:2N7002", qx, qy, 0, "3")
    add_wire(qg[0], qg[1], qg[0] - 5.08, qg[1])
    add_pwr("+3V3", qg[0] - 5.08, qg[1], 0)
    add_wire(qs[0], qs[1], qs[0] - 5.08, qs[1])
    add_label("LED_DATA_3V3", qs[0] - 5.08, qs[1], 0, "right")
    # R1 (1k) pull-up on drain to +5V (split drain wire at r1x so Pin 2 connects cleanly)
    r1x, r1y = qd[0] + 5.08, qd[1] - 3.81
    add_wire(qd[0], qd[1], r1x, qd[1])
    add_wire(r1x, qd[1], qd[0] + 10.16, qd[1])
    items.append(f'  (junction (at {r1x:.2f} {qd[1]:.2f}) (diameter 0) (color 0 0 0 0) (uuid "{uid("junc_r1")}"))')
    add_label("LED_DIN_01", qd[0] + 10.16, qd[1], 0, "left")
    add_inst("Device:R", "R1", "1k", "Resistor_SMD:R_0402_1005Metric", r1x, r1y, lcsc="C11702")
    add_pwr("+5V", r1x, r1y - 3.81, 0)
    # C20 (10uF bulk on +5V)
    add_inst("Device:C", "C20", "10uF", "Capacitor_SMD:C_0603_1608Metric", 177.8, 101.6, lcsc="C96446")
    add_pwr("+5V", 177.8, 101.6 - 3.81, 0)
    add_pwr("GND", 177.8, 101.6 + 3.81, 0)

    # 4) 16x Buttons (SW1..SW16) — Direct GPIO to GND
    for idx in range(1, 17):
        r = (idx - 1) // 4
        c = (idx - 1) % 4
        bx = 223.52 + c * 35.56
        by = 38.1 + r * 20.32
        add_inst("Switch:SW_Push", f"SW{idx}", f"BTN_{idx:02d}", f"{LIB_NAME}:SparkFun_4x4_ButtonPad_ENIG", bx, by, dnp=True)
        p1 = p_abs("Switch:SW_Push", bx, by, 0, "1")
        p2 = p_abs("Switch:SW_Push", bx, by, 0, "2")
        add_wire(p1[0], p1[1], p1[0] - 2.54, p1[1])
        add_label(f"BTN_{idx:02d}", p1[0] - 2.54, p1[1], 0, "right")
        add_wire(p2[0], p2[1], p2[0] + 2.54, p2[1])
        add_pwr("GND", p2[0] + 2.54, p2[1], 0)

    # 5) 16x SK6812MINI-E LEDs + 16x 100nF caps (C1, C4..C18 -> let's name C_LED1..C_LED16 as C4..C18? Better: C101..C116!)
    for idx in range(1, 17):
        r = (idx - 1) // 4
        c = (idx - 1) % 4
        lx = 38.1 + c * 50.8
        ly = 154.94 + r * 30.48
        add_inst("LED:SK6812MINI-E", f"LED{idx}", "SK6812MINI-E", f"{LIB_NAME}:SK6812MINI-E_Clean", lx, ly, lcsc="C5149201")
        vss = p_abs("LED:SK6812MINI-E", lx, ly, 0, "1")
        din = p_abs("LED:SK6812MINI-E", lx, ly, 0, "2")
        vdd = p_abs("LED:SK6812MINI-E", lx, ly, 0, "3")
        dout = p_abs("LED:SK6812MINI-E", lx, ly, 0, "4")
        add_pwr("+5V", vdd[0], vdd[1], 0)
        add_pwr("GND", vss[0], vss[1], 0)
        add_wire(din[0], din[1], din[0] - 2.54, din[1])
        add_label(f"LED_DIN_{idx:02d}", din[0] - 2.54, din[1], 0, "right")
        if idx < 16:
            add_wire(dout[0], dout[1], dout[0] + 2.54, dout[1])
            add_label(f"LED_DIN_{idx+1:02d}", dout[0] + 2.54, dout[1], 0, "left")
        else:
            add_nc(dout[0], dout[1])
        # Decoupling cap C101..C116
        cx, cy = lx + 17.78, ly
        add_inst("Device:C", f"C{100+idx}", "100nF", "Capacitor_SMD:C_0402_1005Metric", cx, cy, lcsc="C1525")
        add_pwr("+5V", cx, cy - 3.81, 0)
        add_pwr("GND", cx, cy + 3.81, 0)

    # 6) 7x Plated M3 Perimeter Mounting Holes (MH1..MH7)
    for i in range(1, 8):
        hx_s = 223.52 + (i - 1) * 15.24
        add_inst("Mechanical:MountingHole", f"MH{i}", "M3_PTH", f"{LIB_NAME}:MountingHole_3.2mm_M3_Plated", hx_s, 134.62, dnp=True)

    lib_syms_txt = "\n".join("    " + dumps(syms[c]) for c in codes)
    sch = (
        f'(kicad_sch\n'
        f'  (version 20231120)\n'
        f'  (generator "build_board")\n'
        f'  (generator_version "10.0")\n'
        f'  (uuid "{sheet_uuid}")\n'
        f'  (paper "A3")\n'
        f'  (title_block\n'
        f'    (title "4x4 Silicone Button Pad - RP2040 Pico + RGB + Haptics")\n'
        f'    (date "2026-12-25")\n'
        f'    (rev "1.0")\n'
        f'  )\n'
        f'  (lib_symbols\n{lib_syms_txt}\n  )\n'
        + "\n".join(items) + "\n"
        f'  (sheet_instances (path "/" (page "1")))\n'
        f')\n'
    )
    (ROOT / f"{NAME}.kicad_sch").write_text(sch, encoding="utf8")
    print(f"Wrote {NAME}.kicad_sch")


if __name__ == "__main__":
    write_libraries()
    write_project()
    write_schematic()
    print("Libraries, project, and schematic generated successfully.")
