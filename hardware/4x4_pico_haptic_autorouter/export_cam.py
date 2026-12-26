"""Export JLCPCB manufacturing package (Gerbers, Excellon drills, BOM, CPL, schematic PDF, renders).

Run with system Python (with PyMuPDF):
    python export_cam.py
"""
from pathlib import Path
import csv
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import pymupdf

ROOT = Path(__file__).resolve().parent
BIN = Path(os.getenv("KICAD10_BIN", r"C:\Program Files\KiCad\10.0\bin"))
CLI = BIN / "kicad-cli.exe"
NAME = "4x4_pico_haptic"
SCH = ROOT / f"{NAME}.kicad_sch"
PCB = ROOT / f"{NAME}.kicad_pcb"
CAM = ROOT / "cam"
GERBERS = CAM / "gerbers"

LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,B.Paste,Edge.Cuts"


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def export_bom_and_cpl():
    """Generate JLCPCB-ready BOM and Bottom CPL CSVs from the schematic netlist & KiCad pos export."""
    xml_path = ROOT / f"{NAME}_netlist.xml"
    run(CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", xml_path, SCH)
    tree = ET.parse(xml_path)
    root = tree.getroot()

    # Collect JLCPCB-assembled parts (anything with an LCSC part number and not DNP)
    bom_groups = {}
    assembled_refs = set()
    for c in root.findall("./components/comp"):
        ref = c.attrib["ref"]
        val = c.findtext("value", "")
        fp = c.findtext("footprint", "").split(":")[-1]
        lcsc = ""
        for f in c.findall("./fields/field"):
            if f.attrib.get("name") == "LCSC":
                lcsc = (f.text or "").strip()
        dnp = any(p.attrib.get("name") == "dnp" for p in c.findall("property"))
        if not lcsc or dnp:
            continue
        assembled_refs.add(ref)
        key = (val, fp, lcsc)
        bom_groups.setdefault(key, []).append(ref)

    bom_path = CAM / f"{NAME}_JLCPCB_BOM.csv"
    with bom_path.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (val, fp, lcsc), refs in sorted(bom_groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([val, ",".join(sorted(refs)), fp, lcsc])

    # Export KiCad bottom placement CSV and convert to JLCPCB CPL format
    raw_pos = CAM / "_raw_pos.csv"
    run(CLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "back", "--bottom-negate-x", "-o", raw_pos, PCB)
    cpl_path = CAM / f"{NAME}_JLCPCB_CPL.csv"
    with raw_pos.open("r", encoding="utf8") as fin, cpl_path.open("w", newline="", encoding="utf8") as fout:
        r = csv.DictReader(fin)
        w = csv.writer(fout)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in r:
            ref = row["Ref"]
            if ref not in assembled_refs:
                continue
            x = float(row["PosX"])
            y = float(row["PosY"])
            rot = float(row["Rot"]) % 360.0
            w.writerow([ref, f"{x:.4f}mm", f"{y:.4f}mm", "Bottom", f"{rot:.1f}"])
    raw_pos.unlink(missing_ok=True)
    print(f"Wrote {bom_path.name} ({len(bom_groups)} lines) and {cpl_path.name} ({len(assembled_refs)} placements)")


def render_svg_png(view: str, layer_list: str, mirror: bool = False):
    svg = CAM / f"render_{view}.svg"
    cmd = [CLI, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet"]
    if mirror:
        cmd.append("--mirror")
    cmd += ["--layers", f"{layer_list},Edge.Cuts", "-o", svg, PCB]
    run(*cmd)
    # Render SVG to high-res PNG via PyMuPDF
    with pymupdf.open(svg) as doc:
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(3.0, 3.0))
        pix.save(str(svg.with_suffix(".png")))


def main():
    CAM.mkdir(exist_ok=True)
    GERBERS.mkdir(exist_ok=True)

    # 1) ERC & DRC reports
    run(CLI, "sch", "erc", "--severity-all", "--format", "json", "-o", CAM / "erc_report.json", SCH)
    run(CLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", CAM / "drc_report.json", PCB)

    # 2) Schematic PDF
    run(CLI, "sch", "export", "pdf", "-o", CAM / f"{NAME}_schematic.pdf", SCH)

    # 3) Gerbers + Excellon drills + ZIP
    with tempfile.TemporaryDirectory(dir=ROOT) as work:
        folder = Path(work)
        run(CLI, "pcb", "export", "gerbers", "--layers", LAYERS, "-o", work + os.sep, PCB)
        run(
            CLI, "pcb", "export", "drill",
            "--format", "excellon", "--excellon-separate-th", "--excellon-units", "mm",
            "--excellon-oval-format", "route", "-o", work + os.sep, PCB,
        )
        archive = CAM / f"{NAME}_gerbers.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for item in sorted(folder.iterdir()):
                shutil.copyfile(item, GERBERS / item.name)
                z.write(item, item.name)
        print(f"Wrote {archive.name} ({len(list(GERBERS.iterdir()))} files)")

    # 4) JLCPCB BOM & CPL
    export_bom_and_cpl()

    # 5) Top & Bottom visual renders
    render_svg_png("top", "F.Cu,F.Mask,F.Silkscreen", mirror=False)
    render_svg_png("bottom", "B.Cu,B.Mask,B.Silkscreen", mirror=True)
    print("Export complete.")


if __name__ == "__main__":
    main()
