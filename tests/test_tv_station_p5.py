"""TV channel phase 5 (DASH-699): the catalogue of 210 designs, choosing one for each part, the logo and words of each part, and
the closest plain movement the stream uses for every design it does not draw yet."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import animate  # noqa: E402
import catalogue  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from test_tv_station_studio import BANNED, CONTRACTION, TRADE  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

# Product, broadcaster and maker names the prototype's catalogue used; none may reach the studio.
NAMES = re.compile(r"ITV|Channel 4|\bSky\b|BBC|HBO|TCM|Film4|Nat Geo|Netflix|Camtasia|Ceefax|MOGRT|After Effects|Premiere|VideoHive|Motion Array|"
                   r"Mister Horse|Polaroid|SMPTE|Ken Burns|Adult Swim|Inspired|inspired")


class Catalogue(unittest.TestCase):
    def test_210_designs_30_for_each_of_7_parts_with_unique_ids_and_names(self):
        self.assertEqual(len(catalogue.DESIGNS), 210)
        self.assertEqual(len(catalogue.AREAS), 7)
        for a in catalogue.AREA_IDS:
            got = [d for d in catalogue.DESIGNS if d["area"] == a]
            self.assertEqual(len(got), 30, a)
            self.assertEqual(sorted(d["n"] for d in got), list(range(1, 31)), a)
        self.assertEqual(len({d["id"] for d in catalogue.DESIGNS}), 210)
        self.assertEqual(len({d["name"].lower() for d in catalogue.DESIGNS}), 210)
        for d in catalogue.DESIGNS:
            self.assertRegex(d["id"], r"^[a-z]{2}-\d{2}$")

    def test_every_design_has_a_plain_movement_the_stream_can_draw(self):
        for d in catalogue.DESIGNS:
            self.assertIn(d["move"], animate.MOVES, d["id"])
        self.assertIsNone(catalogue.fallback(catalogue.VIDEO))
        self.assertIsNone(catalogue.fallback("nothing"))

    def test_the_words_are_plain_and_free_of_product_and_broadcaster_names(self):
        for d in catalogue.DESIGNS:
            for t in (d["name"], d["about"]):
                self.assertIsNone(NAMES.search(t), f"{d['id']}: {t}")
                self.assertIsNone(BANNED.search(t), f"{d['id']}: {t}")
                self.assertIsNone(TRADE.search(t), f"{d['id']}: {t}")
                self.assertIsNone(CONTRACTION.search(t), f"{d['id']}: {t}")
                self.assertNotIn("—", t)
            self.assertFalse(re.search(r"\b(color|center)\b", d["about"]), d["id"])
            self.assertRegex(d["name"], r"^[A-Z0-9]", d["id"])
            self.assertFalse(re.search(r" [A-Z][a-z]+ [A-Z][a-z]+", d["name"]), f"sentence case: {d['name']}")
        for a in catalogue.AREAS:
            for t in (a["name"], a["about"]):
                self.assertIsNone(BANNED.search(t) or TRADE.search(t), t)

    def test_no_design_is_claimed_real_until_the_stream_draws_it(self):
        """Phases 6 and 7 add to REAL with a renderer and golden frames; a release note may not claim more."""
        self.assertEqual(catalogue.REAL, frozenset())
        self.assertFalse(any(catalogue.is_real(d["id"]) for d in catalogue.DESIGNS))
        notes = open(os.path.join(TV, "CHANGELOG.md"), encoding="utf-8").read()
        m = re.search(r"(\d+) of the 210 designs are drawn exactly", notes)
        self.assertEqual(int(m.group(1)) if m else 0, len(catalogue.REAL))

    def test_a_design_must_belong_to_its_part(self):
        self.assertEqual(catalogue.check_design("start_bar", "sb-03"), "sb-03")
        self.assertEqual(catalogue.check_design("waiting", "video"), "video")
        for aid, v in (("start_bar", "bb-01"), ("start_bar", "zz-01"), ("nowhere", "sb-01")):
            with self.assertRaises(ValueError):
                catalogue.check_design(aid, v)

    def test_a_look_keeps_only_known_keys_of_the_right_kind(self):
        got = catalogue.check_look({"logo": "false", "logo_at": "top_centre", "first": False, "video": "../../etc/passwd", "evil": 1})
        self.assertEqual(got, {"logo": False, "logo_at": "top_centre", "first": False, "video": "passwd"})
        with self.assertRaises(ValueError):
            catalogue.check_look({"logo_at": "middle"})

    def test_a_channel_follows_its_network_then_the_pack(self):
        net = {"designs": {"start_bar": "sb-03"}, "looks": {"waiting": {"logo": False}}}
        ch = {"designs": {"break_bumper": "video"}}
        got = {p["id"]: p for p in catalogue.resolve(net, ch)}
        self.assertEqual(got["start_bar"]["design"], {"value": "sb-03", "origin": "network"})
        self.assertEqual(got["start_bar"]["move"], "wipe")
        self.assertEqual(got["break_bumper"]["design"], {"value": "video", "origin": "channel"})
        self.assertEqual(got["up_next"]["design"], {"value": "", "origin": "pack"})
        self.assertFalse(got["waiting"]["look"]["value"]["logo"])
        self.assertEqual(got["waiting"]["look"]["origin"], "network")
        self.assertTrue(got["start_bar"]["look"]["value"]["logo"])

    def test_the_catalogue_for_the_studio_is_small(self):
        self.assertLess(len(json.dumps(catalogue.public())), 60_000)


class Choosing(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")
        self.app.state()

    def op(self, **body):
        return self.app.studio_op(body)["said"]

    def parts(self, scope="channel", tid=None):
        return {p["id"]: p for p in self.app.studio_get(f"designs/{scope}/{tid or self.cid}")["parts"]}

    def opts(self):
        s = self.app.state()
        return self.app.opts_for(s, self.app.find(s, self.cid))

    def test_choosing_a_design_sets_its_closest_plain_movement_for_the_stream(self):
        said = self.op(op="design", scope="channel", id=self.cid, area="start_bar", design="sb-12")
        self.assertIn("Diagonal slash chosen", said)
        self.assertIn("wipe on from the left", said)
        self.assertEqual(self.parts()["start_bar"]["design"], {"value": "sb-12", "origin": "channel"})
        o = self.opts()
        self.assertEqual((o["anim_straps_in"], o["anim_straps_out"]), ("wipe", "wipe"))
        self.op(op="design", scope="channel", id=self.cid, area="during_show", design="ds-01")
        o = self.opts()
        for item in ("logo", "clock", "label"):
            self.assertEqual(o[f"anim_{item}_in"], catalogue.fallback("ds-01"), item)

    def test_reset_puts_the_design_and_its_plain_movements_back(self):
        before = self.opts()
        self.op(op="design", scope="channel", id=self.cid, area="start_bar", design="sb-02")
        self.op(op="design_reset", scope="channel", id=self.cid, area="start_bar")
        self.assertEqual(self.parts()["start_bar"]["design"]["origin"], "pack")
        self.assertEqual(self.opts()["anim_straps_in"], before["anim_straps_in"])

    def test_your_own_video_changes_no_plain_movement(self):
        before = self.opts()
        self.op(op="design", scope="channel", id=self.cid, area="break_bumper", design="video")
        self.op(op="design", scope="channel", id=self.cid, area="start_bar", design="video")
        self.assertEqual(self.opts(), before)
        self.assertEqual(self.parts()["break_bumper"]["design"]["value"], "video")

    def test_a_network_choice_reaches_its_channels_until_a_channel_sets_its_own(self):
        self.op(op="design", scope="network", id="main", area="waiting", design="wt-03")
        self.assertEqual(self.parts()["waiting"]["design"], {"value": "wt-03", "origin": "network"})
        self.assertEqual(self.parts("network", "main")["waiting"]["design"]["origin"], "network")
        self.assertEqual(self.opts()["anim_holding_in"], catalogue.fallback("wt-03"))
        self.op(op="design", scope="channel", id=self.cid, area="waiting", design="wt-29")
        self.assertEqual(self.parts()["waiting"]["design"], {"value": "wt-29", "origin": "channel"})

    def test_logo_and_words_for_one_part_and_for_all(self):
        self.op(op="look", scope="channel", id=self.cid, area="start_bar", look={"logo": False, "logo_at": "top_left", "last": False})
        got = self.parts()["start_bar"]["look"]
        self.assertEqual(got["origin"], "channel")
        self.assertEqual((got["value"]["logo"], got["value"]["logo_at"], got["value"]["last"], got["value"]["title"]), (False, "top_left", False, True))
        self.assertIn("all 7 parts", self.op(op="look_all", scope="channel", id=self.cid, look={"logo_at": "bottom_right", "video": "x.mp4"}))
        parts = self.parts()
        self.assertTrue(all(p["look"]["value"]["logo_at"] == "bottom_right" for p in parts.values()))
        self.assertEqual(parts["waiting"]["look"]["value"]["video"], "")
        self.op(op="look_reset", scope="channel", id=self.cid, area="start_bar")
        self.assertEqual(self.parts()["start_bar"]["look"]["origin"], "pack")

    def test_bad_choices_are_refused_in_plain_words(self):
        import model
        for body in ({"area": "start_bar", "design": "bb-01"}, {"area": "nowhere", "design": "sb-01"}, {"area": "start_bar", "design": "<x>"}):
            with self.assertRaises(model.ModelError):
                self.op(op="design", scope="channel", id=self.cid, **body)
        with self.assertRaisesRegex(model.ModelError, "gone"):
            self.op(op="design", scope="channel", id="00000000", area="start_bar", design="sb-01")
        with self.assertRaises(model.ModelError):
            self.op(op="look", scope="channel", id=self.cid, area="start_bar", look={"logo_at": "middle"})

    def test_the_choices_survive_a_restart(self):
        self.op(op="design", scope="channel", id=self.cid, area="trailer_card", design="tc-05")
        self.app._state = None if hasattr(self.app, "_state") else None
        s = json.load(open(os.path.join(os.environ["PLUGIN_DATA"], "station.json")))
        ch = next(c for c in s["channels"] if c["id"] == self.cid)
        self.assertEqual(ch["designs"], {"trailer_card": "tc-05"})

    def test_the_catalogue_read(self):
        got = self.app.studio_get("catalogue")
        self.assertEqual(len(got["designs"]), 210)
        self.assertEqual([a["id"] for a in got["areas"]], list(catalogue.AREA_IDS))


if __name__ == "__main__":
    unittest.main()
