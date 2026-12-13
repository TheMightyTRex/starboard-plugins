#!/usr/bin/env python3
"""Pictures of the 120 designs of phase 7, drawn by the stream's own compile(): one sheet for each part and each picture (light and dark, 1024
wide, two designs across) with the pilot of three for each part first.  python3 tools/tv_p7_pictures.py <out folder>"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import overlays  # noqa: E402
from tv_render_recipe import graph_for  # noqa: E402

PARTS = [("trailer_card", "Trailer card", "tc"), ("waiting", "Waiting screen", "wt"), ("station_ident", "Short title clip", "si"), ("break_bumper", "Break bumper", "bb")]
PILOT = {"tc": ("tc-04", "tc-13", "tc-22"), "wt": ("wt-02", "wt-11", "wt-25"), "si": ("si-03", "si-12", "si-22"), "bb": ("bb-01", "bb-13", "bb-26")}
HALF = 512


def frame(rid, pic, width, out):
    r = overlays.load()[rid]
    H = width * 9 // 16
    with tempfile.TemporaryDirectory() as d:
        g, _ = graph_for(r, width, H, 0.0, r["shown"], d)
        col = "0x0C101C" if r["area"] in overlays.FULL else "0x1a2a4a" if pic == "dark" else "0xe6f2ff"
        t = r["shown"] * 0.65
        res = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={col}:s={width}x{H}:r=25,format=yuv420p", "-filter_complex", g,
                              "-map", "[v0]", "-ss", f"{t:.2f}", "-frames:v", "1", out], capture_output=True, text=True)
        if res.returncode:
            raise SystemExit(f"{rid}: " + res.stderr[-300:])


def main(folder):
    os.makedirs(folder, exist_ok=True)
    for area, label, pre in PARTS:
        ids = sorted(i for i, r in overlays.load().items() if r["area"] == area)
        for pic in ("light", "dark"):
            flat = area in overlays.FULL
            if flat and pic == "light":
                continue  # drawn on its own flat colour: one set of pictures
            with tempfile.TemporaryDirectory() as d:
                with ThreadPoolExecutor(2) as ex:
                    list(ex.map(lambda i: frame(i, pic, HALF, os.path.join(d, i + ".png")), ids))
                    pilots = PILOT[pre]
                    list(ex.map(lambda i: frame(i, pic, 1024, os.path.join(folder, f"pilot-{i}-{pic}.png")), pilots if not flat or pic == "dark" else ()))
                rows = (len(ids) + 1) // 2
                sheet = Image.new("RGB", (HALF * 2, rows * (HALF * 9 // 16 + 22)), "#202020")
                dr = ImageDraw.Draw(sheet)
                for n, i in enumerate(ids):
                    x, y = (n % 2) * HALF, (n // 2) * (HALF * 9 // 16 + 22)
                    sheet.paste(Image.open(os.path.join(d, i + ".png")).convert("RGB"), (x, y + 22))
                    dr.text((x + 6, y + 5), f"{i}  {overlays.load()[i]['name']}", fill="#ffffff")
                sheet.save(os.path.join(folder, f"{area}-{'flat' if flat else pic}.png"))
    print("pictures in", folder)


if __name__ == "__main__":
    main(sys.argv[1])
