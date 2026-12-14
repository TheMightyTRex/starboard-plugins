"""Create your own TV channel 0.12.0: break styles (DASH-644) and a channel's own style in words (DASH-645)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import styles  # noqa: E402
from test_tv_station_020 import NOW, App, episodes  # noqa: E402

OLD = {"id": "a", "name": "Old", "break_seconds": 0, "idents": "both", "ident_order": "in_order", "trailers": False, "clips": "both"}


class ThePresets(unittest.TestCase):
    def test_three_presets_in_plain_words(self):
        self.assertEqual([p["name"] for p in styles.PRESETS.values()], ["Quiet", "Classic TV", "Busy"])
        for sid in styles.PRESETS:
            w = styles.words(sid)
            self.assertLessEqual(len(w), 200)
            self.assertNotIn("—", w)
            self.assertLessEqual(max(len(x.split()) for x in w.split(". ")), 25, w)

    def test_every_preset_value_is_one_the_rows_already_offer(self):
        import app  # the rows' own tables, read from the app
        for p in styles.PRESETS.values():
            v = p["values"]
            self.assertIn(str(v["break_seconds"]), app.BREAKS)
            self.assertIn(str(v["per_break"]), app.PER_BREAK)
            self.assertIn(v["ident_order"], ("in_order", "random"))
            for k in ("idents", "clips", "extras"):
                self.assertIn(v[k], ("none", "own", "shared", "both"))

    def test_a_preset_sets_only_the_break_keys(self):
        ch = dict(OLD, own={"idents": [{"id": "x"}]}, colour="0x1f5f99")
        styles.apply(ch, "busy")
        self.assertEqual((ch["break_seconds"], ch["per_break"], ch["trailers"]), (300, 6, True))
        self.assertEqual((ch["colour"], ch["own"]), ("0x1f5f99", {"idents": [{"id": "x"}]}))

    def test_matching_finds_a_preset_a_channel_already_has(self):
        ch = dict(OLD)
        self.assertEqual(styles.matching(ch), "")
        styles.apply(ch, "classic")
        self.assertEqual(styles.matching(ch), "classic")


class TheMigration(unittest.TestCase):
    """A channel saved before 0.12.0 has no style: nothing about it changes."""

    def test_a_channel_that_never_changed_a_break_setting_uses_the_station_style(self):
        self.assertEqual(styles.style_of(dict(OLD)), "")

    def test_a_channel_that_changed_one_has_its_own_settings(self):
        self.assertEqual(styles.style_of(dict(OLD, break_seconds=180)), styles.CUSTOM)
        self.assertEqual(styles.style_of(dict(OLD, per_break=4)), styles.CUSTOM)
        self.assertEqual(styles.style_of(dict(OLD, trailers=True)), styles.CUSTOM)

    def test_reading_a_style_never_writes_anything(self):
        ch = dict(OLD, break_seconds=60)
        before = dict(ch)
        styles.style_of(ch)
        self.assertEqual(ch, before)

    def test_a_bad_saved_style_falls_back_to_the_station(self):
        self.assertEqual(styles.style_of(dict(OLD, style="nonsense")), "")








if __name__ == "__main__":
    unittest.main()
