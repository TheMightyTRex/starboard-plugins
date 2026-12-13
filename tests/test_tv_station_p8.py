"""TV channel phase 8 (DASH-699): a short sound for a drawn short title clip or break bumper (sting.py), made by FFmpeg, off by default."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import catalogue  # noqa: E402
import dog  # noqa: E402
import sting  # noqa: E402
import stream  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def loudness(args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *args, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])


class Sting(unittest.TestCase):
    def test_every_design_has_its_own_notes_in_one_soft_scale(self):
        seen = {tuple(round(f) for f in sting.notes(f"si-{n:02d}")) for n in range(1, 31)}
        self.assertGreaterEqual(len(seen), 12)
        for n in range(1, 31):
            self.assertTrue(all(300 < f < 1300 for f in sting.notes(f"bb-{n:02d}")))

    def test_the_sound_is_off_until_it_is_asked_for(self):
        self.assertIs(catalogue.LOOK["sound"], False)
        self.assertEqual(catalogue.check_look({"sound": "on"}), {"sound": True})

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_a_sting_lands_near_23_lufs_and_never_peaks_high(self):
        for rid, sec in (("si-07", 6), ("bb-04", 5), ("si-29", 6), ("bb-30", 5)):
            lufs, peak = loudness(["-f", "lavfi", "-i", sting.source(rid, sec)])
            self.assertAlmostEqual(lufs, -23.0, delta=1.5, msg=rid)
            self.assertLess(peak, -9.0, rid)

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_the_stream_gives_a_drawn_clip_its_sound_only_when_asked(self):
        now = time.time()
        piece = {"kind": "clip", "start": now, "end": now + 6, "role": "ident", "clip": {"id": "d", "src": "design:si-07", "dur": 6, "has_audio": False}}
        for want, looks in ((True, {"station_ident": {"sound": True}}), (False, {})):
            opts = dog.resolve({}, None)
            opts.update({"looks": looks})
            with tempfile.TemporaryDirectory() as d:
                ctx = {"W": 320, "H": 180, "kbps": 600, "opts": opts, "names": {"channel": "C", "station": "S"}, "texts": dog.Texts(d), "ts_offset": 0.0,
                       "to_file": os.path.join(d, "o.mp4"), "colour": "0x1f5f99", "logo": None, "lang": "en", "clip_path": lambda s: s}
                cmd = stream.piece_command(piece, now, ctx)
                self.assertEqual("aevalsrc" in " ".join(cmd), want)
                self.assertEqual(subprocess.run(cmd, capture_output=True, timeout=120).returncode, 0)


if __name__ == "__main__":
    unittest.main()
