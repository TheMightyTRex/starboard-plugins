#!/usr/bin/env python3
"""Draws one recipe over a plain picture with FFmpeg, for golden frames and mock-up comparison:
  tv_render_recipe.py <id> <seconds into the showing> <out.png> [light|dark] [width]
Uses the same compile() the stream uses; words are the made-up ones of the mock-ups."""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import overlays  # noqa: E402

WORDS = {"title": "The Long Harbour", "episode": "Series 2, episode 4: The tide turns", "clock": "21:04", "label": "NEW", "next": "Midnight Ferry",
         "nexttime": "21:30", "later": "Harbour Lights", "latertime": "22:30", "name": "Your channel", "heading": "Coming up next", "when": "Tonight at 9:30",
         "countdown": "Next programme in 4:32", "backsoon": "Back soon"}


class Texts:
    def __init__(self, folder):
        self.folder, self.n = folder, 0

    def file(self, words):
        self.n += 1
        p = os.path.join(self.folder, f"t{self.n}.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(words)
        return p


def graph_for(r, W, H, s0, s1, folder, words=None, logo=None, accent="#FFC83D", looks=None, logo_at="top_right"):
    font = os.path.join(ROOT, "tv-station", "atkinson-hyperlegible-next.woff2")
    c = overlays.compile(r, W=W, H=H, s0=s0, s1=s1, words=words or WORDS, k=overlays.kit(accent), texts=Texts(folder), font=font,
                         logo_index=1 if logo else None, looks=looks, logo_at=logo_at)
    return "[0:v]format=yuv420p" + c.pre + "".join(c.stages) + "[v0]", c


def main(argv):
    rid, t, out = argv[1], float(argv[2]), argv[3]
    pic = argv[4] if len(argv) > 4 else "dark"
    W = int(argv[5]) if len(argv) > 5 else 1280
    H = W * 9 // 16
    r = overlays.load()[rid]
    with tempfile.TemporaryDirectory() as d:
        g, c = graph_for(r, W, H, 0.0, r["shown"], d)
        col = "0x0C101C" if r["area"] in overlays.FULL else "0x1a2a4a" if pic == "dark" else "0xe6f2ff"
        res = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={col}:s={W}x{H}:r=25,format=yuv420p",
                        "-filter_complex", g, "-map", "[v0]", "-ss", f"{t:.2f}", "-frames:v", "1", out], capture_output=True, text=True)
        if res.returncode:
            sys.exit("FFmpeg: " + (res.stderr.strip().splitlines() or ["failed"])[-1][:300])


if __name__ == "__main__":
    main(sys.argv)
