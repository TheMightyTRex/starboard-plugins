"""Create your own TV channel 1.0.1: Make a channel for me (DASH-843, issue 340). Presets that fill a new channel's line-up in one
step from Jellyfin. A preset only fills in ordinary settings, which can all be changed afterwards."""
import importlib
import json
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import library  # noqa: E402
import model  # noqa: E402
import presets  # noqa: E402
import schedule  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

SID, PID, NID = "a" * 32, "b" * 32, "c" * 32
NOW = 1_800_000_000.0


class Build(unittest.TestCase):
    def test_every_preset_fills_a_line_up_with_ordinary_settings(self):
        cases = {"shuffle": (SID, "Harbour lights"), "movie": ("all", ""), "binge": (SID, "Harbour lights"), "genre": ("Comedy", ""),
                 "person": (PID, "Tom Hanks"), "decade": ("1980", ""), "network": (NID, "BBC One"), "classic": ("1990", "")}
        self.assertEqual(set(cases), {p["id"] for p in presets.PRESETS})
        got = {pid: presets.build(pid, *args) for pid, args in cases.items()}
        self.assertEqual({k: v["name"] for k, v in got.items()},
                         {"shuffle": "Harbour lights 24/7", "movie": "Movies", "binge": "Harbour lights binge", "genre": "Comedy", "person": "Tom Hanks",
                          "decade": "The 1980s", "network": "BBC One", "classic": "Classic TV"})
        self.assertEqual((got["shuffle"]["order"], got["shuffle"]["start_on"]), ("shuffle", 0))
        self.assertEqual((got["binge"]["order"], got["binge"]["run"]), ("in_order", 4))
        self.assertEqual((got["person"]["sources"][0]["kind"], got["person"]["order"]), ("person", "release"))
        self.assertEqual(got["network"]["sources"][0]["kind"], "studio")
        self.assertEqual((got["movie"]["sources"], got["movie"]["rules"]), ([], [{"field": "kind", "op": "is", "value": "film"}]))
        self.assertEqual([s["id"] for s in got["classic"]["sources"]], ["1950", "1960", "1970", "1980"])
        for made in got.values():
            self.assertIn(made["order"], ("in_order", "shuffle", "release"))
            self.assertTrue(made["sources"] or made["rules"])
        self.assertEqual(presets.build("movie", "Horror", "")["sources"], [{"kind": "genre", "id": "Horror", "name": "Horror"}])
        self.assertEqual(presets.words(got["binge"]), ["Shows: Harbour lights", "Order: In order, 4 episodes of a series in a row", "Programmes start: Back to back"])

    def test_a_wrong_answer_is_said_in_words(self):
        for pid, cid, name in (("nope", SID, "x"), ("shuffle", "not-an-id", "x"), ("shuffle", SID, ""), ("decade", "1985", ""), ("classic", "1975", ""),
                               ("genre", "", "")):
            with self.assertRaises(presets.PresetError):
                presets.build(pid, cid, name)


class Studio(App):
    def setUp(self):
        importlib.reload(library)  # another test may have put a made-up library in its place
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))

    def test_the_wizard_reads_the_presets_and_their_choices(self):
        got = self.app.studio_get("make")
        self.assertEqual(len(got["presets"]), 8)
        self.assertEqual(got["presets"][4]["question"], "Which actor or director?")
        self.answers["/Persons?"] = {"Items": [{"Id": PID, "Name": "Tom Hanks"}]}
        self.answers["/Studios?"] = {"Items": [{"Id": NID, "Name": "BBC One"}]}
        self.answers["/Genres?"] = {"Items": [{"Name": "Comedy"}], "TotalRecordCount": 1}
        self.assertEqual(self.app.studio_get("make/person", query={"q": "hanks"})["items"], [{"id": PID, "label": "Tom Hanks", "detail": "Actor or director"}])
        self.assertEqual(self.app.studio_get("make/person", query={"q": ""})["items"], [])  # a person needs words: no search engine
        self.assertEqual(self.app.studio_get("make/studio")["items"][0]["label"], "BBC One")
        films = self.app.studio_get("make/film_genre")["items"]
        self.assertEqual([x["id"] for x in films], ["all", "Comedy"])
        asked = [urllib.parse.urlparse(p).path for _, p, _ in self.asked]
        self.assertEqual(asked, ["/Persons", "/Studios", "/Genres"])
        self.assertEqual(self.app.studio_get("make/preview", query={"preset": "decade", "choice": "1980"})["name"], "The 1980s")
        with self.assertRaises(LookupError):
            self.app.studio_get("make/preview", query={"preset": "decade", "choice": "1985"})

    def test_make_the_channel_writes_a_normal_channel_that_can_be_changed(self):
        r = self.app.studio_op({"op": "preset_make", "preset": "binge", "choice": SID, "choice_name": "Harbour lights", "name": "", "number": "7"})
        self.assertEqual(r["said"], "Made Harbour lights binge. Change anything on it as on any other channel")
        ch = self.app.find(self.app.state(), r["id"])
        self.assertEqual((ch["name"], ch["number_set"], ch["order"], ch["run"], ch["start_on"], ch["sources"]),
                         ("Harbour lights binge", 7, "in_order", 4, 0, [{"kind": "series", "id": SID, "name": "Harbour lights"}]))
        self.app.studio_op({"op": "channel", "id": r["id"], "key": "order", "value": "shuffle"})  # changed afterwards, as any other
        self.assertEqual(self.app.find(self.app.state(), r["id"])["order"], "shuffle")
        r = self.app.studio_op({"op": "preset_make", "preset": "movie", "choice": "all", "choice_name": "All films", "name": "Film night"})
        ch = self.app.find(self.app.state(), r["id"])
        self.assertEqual((ch["name"], ch["rules"], ch["sources"]), ("Film night", [{"field": "kind", "op": "is", "value": "film"}], []))
        with self.assertRaises(model.ModelError):
            self.app.studio_op({"op": "preset_make", "preset": "binge", "choice": "x", "choice_name": "y"})
        with self.assertRaises(model.ModelError):
            self.app.studio_op({"op": "preset_make", "preset": "decade", "choice": "1980", "number": "7"})  # 7 is taken

    def test_a_made_channel_line_up_follows_its_preset(self):
        eps = [{"Id": f"{SID[:30]}{k:02d}", "Type": "Episode", "Name": f"Ep {k}", "RunTimeTicks": 1500 * 10**7, "SeriesId": SID, "SeriesName": "Harbour lights",
                "ParentIndexNumber": 1, "IndexNumber": k} for k in range(1, 9)]
        self.answers["/Items?"] = lambda path, data: {"Items": eps, "TotalRecordCount": len(eps)} if "ParentId=" + SID in path else {"Items": [], "TotalRecordCount": 0}
        cid = self.app.studio_op({"op": "preset_make", "preset": "binge", "choice": SID, "choice_name": "Harbour lights"})["id"]
        self.app.refresh_channel(cid, NOW)
        ch = self.app.find(self.app.state(), cid)
        got = [a["entry"]["e"] for a in schedule.Channel(ch).airings(NOW, NOW + 8 * 1500)]
        self.assertEqual(got, [1, 2, 3, 4, 5, 6, 7, 8])


if __name__ == "__main__":
    unittest.main()
