#!/usr/bin/env python3
"""Processor seconds and peak memory of one piece of each of the four phase 7 parts, drawn by a design and plain, at 720p (the stream's own command,
written to a file as fast as it can).  python3 tools/tv_p7_measure.py"""
import os
import resource
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import dog  # noqa: E402
import overlays  # noqa: E402
import stream  # noqa: E402


def run(piece, opts_extra, d):
    opts = dog.resolve({}, None)
    opts.update({"looks": {}, **opts_extra})
    logo = os.path.join(d, "logo.png")
    still = os.path.join(d, "hold.png")
    for f, c, s in ((logo, "0xff6600", "300x120"), (still, "0x335577", "1280x720")):
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={c}:s={s},format=rgba", "-frames:v", "1", f], check=True)
    if piece["kind"] == "holding":
        piece["holding"]["file"] = still
    ctx = {"W": 1280, "H": 720, "kbps": 2000, "opts": opts, "names": {"channel": "Your channel", "station": "S"}, "texts": dog.Texts(d), "ts_offset": 0.0,
           "to_file": os.path.join(d, "o.mp4"), "colour": "0x1f5f99", "logo": logo, "lang": "en", "clip_path": lambda s: s}
    cmd = stream.piece_command(piece, piece["start"], ctx)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.time()
    subprocess.run(cmd, check=True, capture_output=True)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime), after.ru_maxrss / 1024, time.time() - t0


def main():
    now = time.time()
    air = {"entry": {"id": "x", "title": "The Long Harbour"}, "start": now + 100, "end": now + 3600, "content_end": now + 3600}
    cases = [("Trailer card, 14 s", {"kind": "card", "start": now, "end": now + 14, "card": "next", "airing": air}, "trailer_card", "tc-04"),
             ("Waiting screen, 14 s", {"kind": "holding", "start": now, "end": now + 14, "until": now + 95, "holding": {"file": "", "still": True, "words": "countdown"}, "airing": air}, "waiting", "wt-01"),
             ("Short title clip, 6 s", {"kind": "clip", "start": now, "end": now + 6, "role": "ident", "clip": {"id": "d", "src": "design:si-07", "dur": 6, "has_audio": False}}, "station_ident", "si-07"),
             ("Break bumper, 5 s", {"kind": "clip", "start": now, "end": now + 5, "role": "bumper", "clip": {"id": "d", "src": "design:bb-04", "dur": 5, "has_audio": False}}, "break_bumper", "bb-04")]
    print("| Piece | Design cpu s | Design peak MB | Plain cpu s | Plain peak MB |\n|---|---|---|---|---|")
    for name, piece, area, rid in cases:
        with tempfile.TemporaryDirectory() as d:
            a = run(dict(piece), {"designs": {area: rid}}, d)
        plain = dict(piece)
        if piece["kind"] == "clip":
            plain["clip"] = dict(piece["clip"], src="lavfi-plain")
        with tempfile.TemporaryDirectory() as d:
            if piece["kind"] == "clip":  # a plain clip is a file: a flat one of the same length
                f = os.path.join(d, "plain.mp4")
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0C101C:s=1280x720:r=25:d={piece['end'] - piece['start']}", "-pix_fmt", "yuv420p", f], check=True)
                plain["clip"]["src"] = f
            b = run(plain, {"designs": {}}, d)
        print(f"| {name} | {a[0]:.2f} | {a[1]:.0f} | {b[0]:.2f} | {b[1]:.0f} |")


if __name__ == "__main__":
    main()
