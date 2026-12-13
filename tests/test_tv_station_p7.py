"""TV channel phase 7 (DASH-699): the other 120 designs (trailer card, waiting screen, short title clip, break bumper) drawn on air from recipes."""
import os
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
import overlays  # noqa: E402
import stream  # noqa: E402

import shutil  # noqa: E402
FFMPEG = shutil.which("ffmpeg")
NEW = ("trailer_card", "waiting", "station_ident", "break_bumper")
ALL = overlays.load()


class Rules(unittest.TestCase):
    def test_all_210_designs_are_drawn_30_for_each_part(self):
        self.assertEqual(len(ALL), 210)
        for a in catalogue.AREA_IDS:
            self.assertEqual(sum(1 for r in ALL.values() if r["area"] == a), 30, a)
        self.assertEqual(catalogue.REAL, frozenset(d["id"] for d in catalogue.DESIGNS))

    def test_the_whole_picture_parts_start_with_a_back_box_and_the_others_do_not_need_one(self):
        for r in ALL.values():
            if r["area"] in overlays.FULL:
                self.assertEqual(r["layers"][0]["fill"], "back", r["id"])
        bad = dict(ALL["si-01"], layers=ALL["si-01"]["layers"][1:])
        self.assertTrue(any("back box" in p for p in overlays.check(bad)))

    def test_long_tween_designs_say_how_long_they_need(self):
        for r in ALL.values():
            if r["area"] in NEW:
                self.assertGreaterEqual(r.get("min_shown", r["shown"]), overlays.MIN_SHOWN, r["id"])
                self.assertLessEqual(len(r["layers"]), overlays.MAX_LAYERS, r["id"])


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class InTheStream(unittest.TestCase):
    def run_piece(self, piece, opts_extra, secs, at, w=480, h=270):
        opts = dog.resolve({}, None)
        opts.update({"looks": {}, **opts_extra})
        with tempfile.TemporaryDirectory() as d:
            logo = os.path.join(d, "logo.png")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xff6600:s=300x120,format=rgba", "-frames:v", "1", logo], check=True)
            still = os.path.join(d, "hold.png")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x335577:s=480x270,format=rgba", "-frames:v", "1", still], check=True)
            if piece["kind"] == "holding":
                piece["holding"]["file"] = still
            ctx = {"W": w, "H": h, "kbps": 800, "opts": opts, "names": {"channel": "Your channel", "station": "S"}, "texts": dog.Texts(d), "ts_offset": 0.0,
                   "to_file": os.path.join(d, "o.mp4"), "colour": "0x1f5f99", "logo": logo, "lang": "en", "clip_path": lambda s: s}
            cmd = stream.piece_command(piece, piece["start"], ctx)
            r = subprocess.run(cmd, capture_output=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stderr.decode()[-400:])
            frames = []
            for t in (0.0, at):
                out = os.path.join(d, f"f{t}.raw")
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", os.path.join(d, "o.mp4"), "-frames:v", "1", "-vf", "format=gray",
                                "-f", "rawvideo", out], check=True)
                with open(out, "rb") as fh:
                    frames.append(fh.read())
            return cmd, frames

    @staticmethod
    def changed(a, b):
        return sum(1 for x, y in zip(a, b) if abs(x - y) > 6) / len(a)

    def test_a_trailer_card_design_is_drawn_over_the_card(self):
        now = time.time()
        piece = {"kind": "card", "start": now, "end": now + 12, "card": "next",
                 "airing": {"entry": {"id": "x", "title": "The Long Harbour"}, "start": now + 600, "end": now + 3600, "content_end": now + 3600}}
        cmd, fr = self.run_piece(piece, {"designs": {"trailer_card": "tc-04"}}, 12, 6.0)
        self.assertGreater(self.changed(fr[1], fr[0]), 0.01)

    def test_a_card_shorter_than_its_design_needs_keeps_the_plain_card(self):
        now = time.time()
        piece = {"kind": "card", "start": now, "end": now + 5, "card": "next",
                 "airing": {"entry": {"id": "x", "title": "The Long Harbour"}, "start": now + 600, "end": now + 3600, "content_end": now + 3600}}
        self.assertIsNone(stream.full_design(piece, {"designs": {"trailer_card": "tc-04"}}, "card", 0.0, 5.0))
        self.assertIsNotNone(stream.full_design(piece, {"designs": {"trailer_card": "tc-04"}}, "card", 0.0, 9.0))

    def test_a_waiting_screen_design_counts_down_to_the_programme(self):
        now = time.time()
        piece = {"kind": "holding", "start": now, "end": now + 14, "until": now + 95, "holding": {"file": "", "still": True, "words": "countdown"},
                 "airing": {"entry": {"id": "x", "title": "The Long Harbour"}, "start": now + 95, "end": now + 3600, "content_end": now + 3600}}
        cmd, fr = self.run_piece(piece, {"designs": {"waiting": "wt-01"}}, 14, 7.0)
        self.assertGreater(self.changed(fr[1], fr[0]), 0.01)
        self.assertIn("expansion=normal", " ".join(cmd))

    def test_a_short_title_clip_and_a_bumper_are_drawn_live_on_a_flat_colour(self):
        now = time.time()
        for rid, role in (("si-03", "ident"), ("bb-04", "bumper")):
            r = ALL[rid]
            piece = {"kind": "clip", "start": now, "end": now + r["shown"], "role": role,
                     "clip": {"id": "dz-" + rid, "src": "design:" + rid, "dur": r["shown"], "title": r["name"], "has_audio": False}}
            cmd, fr = self.run_piece(piece, {}, r["shown"], r["shown"] / 2)
            self.assertGreater(self.changed(fr[1], fr[0]), 0.005, rid)
            self.assertNotIn("design:", " ".join(cmd))  # no file is opened for it


class Clips(unittest.TestCase):
    def test_a_design_chosen_for_the_ident_or_the_bumper_takes_the_place_of_the_clips(self):
        import app
        s = {"networks": [{"id": "n", "designs": {"station_ident": "si-02", "break_bumper": "bb-05"}}], "shared": {}}
        out = app.drawn_clips(s, {"network": "n"}, {"idents": [{"id": "own"}], "bumpers": [{"id": "pk"}], "random_idents": True})
        self.assertEqual([c["src"] for c in out["idents"]], ["design:si-02"])
        self.assertEqual([c["src"] for c in out["bumpers"]], ["design:bb-05"])
        self.assertEqual(out["idents"][0]["dur"], float(ALL["si-02"]["shown"]))
        self.assertFalse(out["random_idents"])
        same = app.drawn_clips({"networks": [{"id": "n"}], "shared": {}}, {"network": "n"}, {"idents": [{"id": "own"}], "bumpers": []})
        self.assertEqual(same["idents"], [{"id": "own"}])


if __name__ == "__main__":
    unittest.main()
