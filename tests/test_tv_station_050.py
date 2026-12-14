"""Create your own TV channel 0.5.0 (owner, 19 November 2026): "Breaks should play bumper, promos (as per setting),
holding slide, bumper. Not an ident, idents are only at the start of a new program. New program would play bumper,
promos (as per setting), holding slide, ident", "up to 2, 3, 4 or 6 promos and clips per break; the holding slide fills
the rest", and extra videos, as many as wanted, one played at random after the promos.

The FFmpeg tests run only where ffmpeg is installed; they make short clips of their own."""
import io
import os
import shutil
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station import NOW, channel, episodes  # noqa: E402
from test_tv_station_020 import App, make  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import schedule  # noqa: E402

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
BUMPERS = [{"id": "b1", "dur": 2, "title": "bumper01"}, {"id": "b2", "dur": 2, "title": "bumper02"}]
IDENTS = [{"id": "i1", "dur": 8, "title": "ident01"}]
PROMOS = [{"id": f"p{k}", "dur": 15, "title": f"Promo {k}"} for k in range(3)]
EXTRAS = [{"id": "x1", "dur": 40, "title": "Extra 1"}, {"id": "x2", "dur": 50, "title": "Extra 2"}]
HOLDING = {"file": "/data/holding/station.mp4", "still": False, "words": "countdown"}


def roles(pieces):
    return [p.get("role") or p["kind"] for p in pieces]


class TheOrder(unittest.TestCase):
    def setUp(self):
        self.sched = schedule.Channel(channel(episodes("a", 3, 1500), start_on=30))  # 5 minute breaks
        self.clips = {"idents": IDENTS, "fillers": PROMOS, "extras": EXTRAS, "bumpers": BUMPERS, "holding": HOLDING}

    def test_between_programmes(self):
        for most in (2, 3, 4, 6):
            a, pieces = schedule.pieces_at(self.sched, NOW, self.clips, {"seed": 5, "fill_most": most})
            r = roles(pieces)
            want = min(most, len(PROMOS))
            self.assertEqual(r, ["programme", "bumper"] + ["filler"] * want + ["extra", "holding", "ident"], most)
            ids = [p["clip"]["id"] for p in pieces if p.get("role") == "filler"]
            self.assertEqual(len(ids), len(set(ids)), "each once")
            self.assertAlmostEqual(pieces[-1]["end"], a["end"])
            self.assertAlmostEqual(pieces[-2]["end"] - pieces[-2]["start"], 300 - 2 - 15 * want - pieces[-3]["clip"]["dur"] - 8,
                                   msg="the holding slide fills the rest")

    def test_the_extra_video_is_chosen_at_random(self):
        seen = set()
        t = NOW
        for _ in range(12):
            _, pieces = schedule.pieces_at(self.sched, t, self.clips, {"seed": 5, "fill_most": 3})
            seen |= {p["clip"]["id"] for p in pieces if p.get("role") == "extra"}
            t = self.sched.airing(t)["end"] + 1
        self.assertEqual(seen, {"x1", "x2"})

    def test_no_extras_and_no_holding_slide(self):
        clips = {**self.clips, "extras": [], "holding": None}
        _, pieces = schedule.pieces_at(self.sched, NOW, clips, {"seed": 5, "fill_most": 2})
        r = roles(pieces)
        self.assertEqual(r[:4], ["programme", "bumper", "filler", "filler"])
        self.assertEqual(r[-1], "ident")
        self.assertTrue(all(x == "card" for x in r[4:-1]))

    def test_inside_a_programme(self):
        opts = {"seed": 5, "fill_most": 2, "mid_seconds": 120, "breaks_in": lambda e: [700.0]}
        a, pieces = schedule.pieces_at(self.sched, NOW, self.clips, opts)
        mid = [p for p in pieces if p.get("mid")]
        self.assertEqual(roles(mid), ["bumper", "filler", "filler", "extra", "holding", "bumper"])
        self.assertEqual(mid[4]["holding"]["words"], "back_soon")
        self.assertIsNone(mid[4]["airing"])
        self.assertAlmostEqual(mid[-1]["end"] - mid[0]["start"], 120)
        self.assertNotEqual(mid[0]["clip"]["id"], mid[-1]["clip"]["id"])
        self.assertEqual(roles(pieces)[-2:], ["holding", "ident"])
        self.assertAlmostEqual(pieces[-1]["end"], a["end"])
        # No words on the slide stays no words.
        clips = {**self.clips, "holding": {**HOLDING, "words": "none"}}
        _, pieces = schedule.pieces_at(self.sched, NOW, clips, opts)
        self.assertEqual([p for p in pieces if p.get("mid") and p["kind"] == "holding"][0]["holding"]["words"], "none")

    def test_inside_with_nothing_to_play_carries_on(self):
        opts = {"seed": 5, "fill_most": 2, "mid_seconds": 120, "breaks_in": lambda e: [700.0]}
        _, pieces = schedule.pieces_at(self.sched, NOW, {**self.clips, "fillers": [], "extras": []}, opts)
        self.assertEqual(sum(p["kind"] == "programme" for p in pieces), 1)




if __name__ == "__main__":
    unittest.main()
