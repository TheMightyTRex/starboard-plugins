"""TV channel phase 6 follow-up (DASH-699): the studio preview draws each design's own recipe, read from the same JSON the stream compiles."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import catalogue  # noqa: E402
import overlays  # noqa: E402
from test_tv_station_020 import App  # noqa: E402

SRC = open(os.path.join(TV, "studio", "src", "recipe.js"), encoding="utf-8").read()


def kit_js():
    block = re.search(r"export const KIT = \{(.*?)\};", SRC, re.S).group(1)
    return dict(re.findall(r'(\w+): "([^"]+)"', block))


class Reads(App):
    def test_each_part_reads_the_recipes_the_stream_draws_for_it(self):
        for area in overlays.AREAS:
            got = self.app.studio_get(f"recipes/{area}")
            self.assertEqual(len(got), 30, area)
            self.assertEqual(set(got), {d["id"] for d in catalogue.DESIGNS if d["area"] == area and d["id"] in catalogue.REAL})
            for did, r in got.items():
                self.assertEqual(r, overlays.load()[did])

    def test_a_part_the_stream_does_not_draw_is_not_a_read(self):
        with self.assertRaises(Exception):
            self.app.studio_get("recipes/waiting")


class Same(unittest.TestCase):
    def test_the_preview_uses_the_colours_of_the_stream(self):
        k = kit_js()
        base = overlays.kit()
        for name, (hexv, alpha) in base.items():
            self.assertIn(name, k, name)
            got = k[name]
            if got.startswith("#"):
                self.assertEqual((got.upper(), 1.0), (hexv.upper(), alpha), name)
            else:
                r, g, b, a = (float(v) for v in re.findall(r"[\d.]+", got)[:4])
                r, g, b = int(r), int(g), int(b)
                self.assertEqual(("#%02X%02X%02X" % (r, g, b), a), (hexv.upper(), alpha), name)

    def test_the_least_showing_is_the_stream_s(self):
        self.assertIn(f"MIN_SHOWN = {int(overlays.MIN_SHOWN)};", SRC)
        for did, r in overlays.load().items():
            self.assertGreaterEqual(max(r["shown"], r.get("min_shown", overlays.MIN_SHOWN)), overlays.MIN_SHOWN, did)

    def test_the_sample_words_are_the_placeholders_of_the_stream(self):
        words = set(re.findall(r"(\w+): \"", re.search(r"export const SAMPLE = \{(.*?)\};", SRC, re.S).group(1)))
        self.assertEqual(words, set(overlays.WORDS) | {"name"})


if __name__ == "__main__":
    unittest.main()
