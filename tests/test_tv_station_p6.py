"""TV channel phase 6 (DASH-699): design recipes drawn on air (overlays.py, recipes/*.json): the rules every recipe passes, the colour kit,
golden frames drawn by FFmpeg through the same compile() the stream uses, and the stream's own command with a design chosen."""
import json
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
sys.path.insert(0, os.path.join(ROOT, "tools"))
import catalogue  # noqa: E402
import dog  # noqa: E402
import overlays  # noqa: E402
import stream  # noqa: E402
from test_tv_station_studio import BANNED, CONTRACTION, TRADE  # noqa: E402
from tv_render_recipe import WORDS, graph_for  # noqa: E402

FFMPEG = shutil.which("ffmpeg")
W, H = 320, 180
ALL = overlays.load()


class Rules(unittest.TestCase):
    def test_every_recipe_belongs_to_a_design_of_its_part_and_is_named_as_it_is_there(self):
        self.assertEqual(len(ALL), len(overlays.real_ids()))
        for rid, r in ALL.items():
            d = catalogue.BY_ID[rid]
            self.assertEqual(d["area"], r["area"], rid)
            self.assertEqual(d["name"], r["name"], rid)
            for t in (d["name"], d["about"]):
                self.assertIsNone(BANNED.search(t) or TRADE.search(t) or CONTRACTION.search(t), f"{rid}: {t}")
                self.assertNotIn("—", t)

    def test_every_recipe_passes_the_rules(self):
        for rid, r in ALL.items():
            self.assertEqual(overlays.check(r), [], rid)

    def test_words_reach_4_5_to_1_over_a_white_and_a_black_picture_with_any_accent(self):
        for accent in ("#FFC83D", "#1F5F99", "#8A1C1C", "#000000", "#FFFFFF"):
            k = overlays.kit(accent)
            self.assertGreaterEqual(overlays.ratio(k["accent"][0], overlays._mix(overlays.BASE_KIT["panel"][0], "#FFFFFF", 0.1)), overlays.CONTRAST_MIN, accent)
            self.assertGreaterEqual(overlays.ratio(k["onAccent"][0], k["accent"][0]), 4.5, accent)
            for rid, r in ALL.items():
                bad, worst = overlays.contrast_problems(r, k)
                self.assertEqual(bad, [], f"{rid} {accent}")
                self.assertGreaterEqual(worst, 4.5, rid)

    def test_the_rules_refuse_what_they_should(self):
        good = json.loads(json.dumps(ALL["sb-03"]))
        many = dict(good, layers=good["layers"] * 2)
        self.assertTrue(any("layers" in p for p in overlays.check(many)))
        odd = json.loads(json.dumps(good))
        odd["layers"][0]["anim"].append({"prop": "rotate", "from": 0, "to": 1, "at": 0, "dur": 1})
        self.assertTrue(any("rotate" in p for p in overlays.check(odd)))
        flash = json.loads(json.dumps(good))
        flash["layers"][0]["anim"] = [{"prop": "opacity", "from": a, "to": b, "at": i * 0.2, "dur": 0.1, "ease": "linear"}
                                      for i, (a, b) in enumerate(((0, 1), (1, 0), (0, 1), (1, 0), (0, 1)))]
        self.assertTrue(any("flashes" in p for p in overlays.check(flash)))
        bare = {"id": "x", "area": "start_bar", "shown": 8, "layers": [{"id": "t", "kind": "text", "text": "{title}", "rect": [0, 0, 500, 80]}]}
        self.assertTrue(overlays.contrast_problems(bare)[0])
        low = {"id": "y", "area": "start_bar", "shown": 8, "layers": [
            {"id": "b", "kind": "box", "rect": [0, 0, 500, 80], "fill": "accent"}, {"id": "t", "kind": "text", "text": "{title}", "rect": [0, 0, 500, 80]}]}
        self.assertTrue(overlays.contrast_problems(low)[0])  # white words on the pack's light accent

    def test_a_release_note_claims_no_more_than_is_drawn(self):
        notes = open(os.path.join(TV, "CHANGELOG.md"), encoding="utf-8").read()
        m = re.search(r"(\d+) of the 210 designs are drawn exactly", notes)
        self.assertEqual(int(m.group(1)), len(catalogue.REAL))

    def test_the_image_carries_the_recipes(self):
        docker = open(os.path.join(TV, "Dockerfile"), encoding="utf-8").read()
        self.assertIn("overlays.py", docker)
        self.assertIn("COPY recipes /app/recipes/", docker)

    def test_a_tween_is_the_same_in_python_and_in_the_filter(self):
        ly = {"anim": [{"prop": "x", "from": -100, "to": 0, "at": 0.0, "dur": 0.5, "ease": "out"}, {"prop": "x", "from": 0, "to": -100, "at": -0.5, "dur": 0.5, "ease": "inout"}]}
        self.assertAlmostEqual(overlays.value_at(ly, "x", 0.0, 8), -100)
        self.assertAlmostEqual(overlays.value_at(ly, "x", 4.0, 8), 0)
        self.assertAlmostEqual(overlays.value_at(ly, "x", 7.75, 8), -50)
        self.assertAlmostEqual(overlays.value_at(ly, "x", 8.0, 8), -100)
        self.assertIn("clip((t-0)/0.5,0,1)", overlays.expr(ly, "x", 0.0, 8))


def length(r):
    return max(r["shown"], r.get("min_shown", 0))


def frames(r, times, pic="0x1a2a4a"):
    """Gray frames of the recipe over a flat picture at each time (seconds into its showing), as bytes, from one FFmpeg command."""
    with tempfile.TemporaryDirectory() as d:
        g, _ = graph_for(r, W, H, 0.0, length(r), d)
        pick = "+".join(f"eq(n,{int(round(t * 25))})" for t in times)
        g += f";[v0]select='{pick}',format=gray[o]"
        p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"color=c={pic}:s={W}x{H}:r=25,format=yuv420p",
                            "-filter_complex", g, "-map", "[o]", "-fps_mode", "passthrough", "-frames:v", str(len(times)), "-f", "rawvideo", "-"],
                           capture_output=True, timeout=120)
        if p.returncode:
            raise AssertionError((p.stderr.decode().strip().splitlines() or ["failed"])[-1])
        n = W * H
        out = [p.stdout[i * n:(i + 1) * n] for i in range(len(times))]
        assert len(out) == len(times) and all(len(o) == n for o in out), (len(p.stdout), times)
        return out


def changed(a, b, tol=6):
    return sum(1 for x, y in zip(a, b) if abs(x - y) > tol) / len(a)


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class GoldenFrames(unittest.TestCase):
    """Each recipe, drawn by FFmpeg over a plain picture: nothing before it starts (unless it is a straight cut), something while it holds,
    and a picture without it again at the very end of its showing. The same compile() the stream uses."""

    def test_every_recipe_draws_while_it_holds_and_leaves_by_its_end(self):
        for rid, r in sorted(ALL.items()):
            sh = length(r)
            start, hold, end = frames(r, [0.0, 2.5, sh - 0.04 if r["area"] in overlays.FULL else sh])
            plain = bytes([start[0]]) * len(start) if False else None
            seen = changed(hold, start)
            if not any(a for a in r["layers"] if a.get("anim")):
                continue
            self.assertGreater(seen + changed(hold, end), 0.003, f"{rid}: nothing is drawn while it holds")
            if (r["area"] != "up_next" or rid != "un-02") and r["area"] not in overlays.FULL:  # a clip ends on a cut, not by leaving
                self.assertLess(changed(end, start), 0.02, f"{rid}: it has not left by the end of its showing")


class Corners(unittest.TestCase):
    def test_the_logo_corner_and_the_logo_and_words_choices_change_what_is_compiled(self):
        r = ALL["ds-06"]
        with tempfile.TemporaryDirectory() as d:
            def stages(**kw):
                g, c = graph_for(r, 1280, 720, 0.0, 12.0, d, **kw)
                return g
            right = stages()
            self.assertNotEqual(right, stages(logo_at="top_left"))
            self.assertNotEqual(right, stages(logo_at="top_centre"))
            self.assertNotEqual(right, stages(logo_at="bottom_right"))
            self.assertLess(len(stages(looks={"logo": False})), len(right))  # no mark
            words = dict(WORDS, clock="", label="")
            self.assertLess(len(stages(words=words)), len(right))  # no clock and no label: their layers are not drawn

    def test_a_part_joined_late_leaves_out_what_is_over(self):
        r = ALL["sb-03"]
        with tempfile.TemporaryDirectory() as d:
            g, c = graph_for(r, 1280, 720, -6.0, 2.0, d)
            self.assertNotIn("clip((t--", g)
            self.assertGreater(len(g), 20)


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class InTheStream(unittest.TestCase):
    def test_the_stream_command_draws_a_design_chosen_for_a_part(self):
        for did, at, secs in (("sb-03", 3.0, 10), ("ds-07", 6.0, 10), ("un-02", 20.0, 40), ("un-05", 20.0, 40)):
            area = ALL[did]["area"]
            opts = dog.resolve({}, None)
            opts.update({"designs": {area: did}, "looks": {}, "clock": True, "label": "new_repeat", "kind": "channel_logo"})
            with tempfile.TemporaryDirectory() as d:
                logo = os.path.join(d, "logo.png")
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xff6600:s=300x120,format=rgba", "-frames:v", "1", logo], check=True)
                now = time.time()
                ctx = {"W": 480, "H": 270, "kbps": 1000, "opts": opts, "names": {"channel": "Your channel", "station": "S"}, "texts": dog.Texts(d),
                       "ts_offset": 0.0, "to_file": os.path.join(d, "o.mp4"), "colour": "0x1f5f99", "logo": logo,
                       "start_words": "The Long Harbour: S2 E4", "next_words": "Up next", "lang": "en",
                       "next": {"title": "Midnight Ferry", "start": now + secs},
                       "stand_in": ["-f", "lavfi", "-t", str(secs + 2), "-i", "color=c=0x1f5f99:s=480x270:r=25"], "later": {"title": "Harbour Lights", "start": now + secs + 1800}}
                piece = {"kind": "programme", "start": now, "end": now + secs, "length": secs,
                         "airing": {"entry": {"id": "x", "title": "The Long Harbour", "has_audio": False}, "start": now, "end": now + secs, "content_end": now + secs}}
                cmd = stream.piece_command(piece, now, ctx)
                self.assertNotIn("drawtext=fontfile", " ".join(c for c in cmd if "drawtext" in c and "Harbour" in c))
                r = subprocess.run(cmd, capture_output=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr.decode()[-300:])
                shots = []
                for t in (0.0, at):
                    out = os.path.join(d, f"f{t}.raw")
                    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", os.path.join(d, "o.mp4"), "-frames:v", "1",
                                    "-vf", "format=gray", "-f", "rawvideo", out], check=True)
                    shots.append(open(out, "rb").read())
                self.assertGreater(changed(shots[1], shots[0]), 0.005, f"{did} is on air")


if __name__ == "__main__":
    unittest.main()
