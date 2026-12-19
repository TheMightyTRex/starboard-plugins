"""Create your own TV channel: Set up a channel or network (DASH-854, issue 377). The wizard sends the whole draft in one go; the
plug-in checks every answer, makes it with the changes the studio already has, and saves once. When any part is wrong, the step it
belongs to comes back in words and nothing is kept."""
import importlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import library  # noqa: E402
import schedule  # noqa: E402
import wizard  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

SID = "a" * 32
NOW = 1_800_000_000.0


def binge(**more):
    return {"preset": "binge", "choice": SID, "choice_name": "Harbour lights", **more}


class Draft(unittest.TestCase):
    def test_breaks_and_sound_map_to_the_ordinary_settings(self):
        timing = {"break_seconds": [{"value": "0"}, {"value": "60"}, {"value": "180"}], "mid_break_seconds": [{"value": "0"}, {"value": "120"}]}
        short = wizard.breaks({}, timing)
        self.assertEqual(short["set"], {"break_seconds": "60", "mid_break_seconds": "0", "trailers": "off"})
        self.assertEqual([x["kind"] for x in short["grids"]["between"]["columns"][0]], ["ident", "holding"])
        self.assertEqual(wizard.breaks({"choice": "full"}, timing)["grids"], {})  # the classic order, as a new channel has
        self.assertEqual(wizard.breaks({"choice": "none", "more": {"break_seconds": "180"}}, timing)["set"]["break_seconds"], "180")
        with self.assertRaises(wizard.SetupError) as e:
            wizard.breaks({"choice": "short", "more": {"break_seconds": "7"}}, timing)
        self.assertEqual(e.exception.step, "breaks")
        self.assertEqual(wizard.sound({}), [{"audio": "station", "subs": "forced", "sub_lang": "station"}])
        self.assertEqual(wizard.sound({"choice": "none", "more": {"audio": "any"}}), [{"audio": "any", "subs": "none", "sub_lang": "station"}])
        with self.assertRaises(wizard.SetupError):
            wizard.sound({"more": {"subs": "loud"}})


class Fill(unittest.TestCase):
    def test_fill_it_for_me_suggests_presets_from_what_the_library_has_most_of(self):
        got = wizard.fill(120, [("Drama", 40), ("Comedy", 55), ("Family", 12), ("Horror", 2), ("Western", 0)], [2010, 1980, 1970])
        self.assertEqual([(x["preset"], x["name"]) for x in got],
                         [("movie", "Movies"), ("genre", "Comedy"), ("genre", "Drama"), ("genre", "Horror"), ("genre", "Kids"), ("classic", "Classic TV")])
        for x in got:  # each is an ordinary preset with a choice it accepts
            self.assertTrue(wizard.presets.build(x["preset"], x["choice"], x["choice_name"]))
        self.assertEqual(wizard.fill(0, [], []), [])
        self.assertEqual(len(wizard.fill(0, [("Drama", 3)], [])), 1)  # too little for a network: said so, not padded


class Studio(App):
    def setUp(self):
        importlib.reload(library)  # another test may have put a made-up library in its place
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))

    def station(self):
        s = self.app.state()
        return len(s["channels"]), len(s["networks"])

    def test_the_wizard_reads_every_step_with_the_recommended_choice_first(self):
        got = self.app.studio_get("setup")
        self.assertEqual(len(got["presets"]), 8)
        self.assertEqual((got["breaks"][0]["value"], got["sound"][0]["value"], got["channel_packs"][0]["value"]), ("short", "forced", ""))
        self.assertEqual(got["networks_left"], got["most_networks"] - len(got["networks"]))
        self.assertTrue({"dog_kind", "dog_corner"} <= {f["key"] for f in got["branding_fields"] if f["section"] == "branding"})
        self.assertEqual([p["value"] for p in got["network_packs"]], [""])  # no pack is made by the wizard
        self.assertEqual(got["kinds"][0], {"value": "series", "label": "Series"})
        self.answers["/Items?"] = {"Items": [{"Id": SID, "Name": "Harbour lights", "Type": "Series"}], "TotalRecordCount": 1}
        page = self.app.studio_get("library/new", query={"kind": "series"})  # Choose it myself: the picker before there is a channel
        self.assertEqual([(x["id"], x["on"]) for x in page["items"]], [(f"series:{SID}", False)])
        self.assertEqual(self.app.studio_get("make/preview", query={"preset": "binge", "choice": SID, "choice_name": "H"})["run"], 4)

    def test_choose_it_myself_adds_the_ticked_ones_from_the_library(self):
        self.answers["/Items?"] = {"Items": [{"Id": SID, "Name": "Harbour lights", "ProductionYear": 2001}], "TotalRecordCount": 1}
        r = self.app.studio_op({"op": "setup", "kind": "channel", "channels": [{"pick": [f"series:{SID}", "decade:1990"], "name": "Mine"}]})
        ch = self.app.find(self.app.state(), r["ids"][0])
        self.assertEqual([(x["kind"], x["id"]) for x in ch["sources"]], [("series", SID), ("decade", "1990")])
        self.assertEqual((ch["order"], ch["start_on"]), ("shuffle", 30))
        with self.assertRaises(wizard.SetupError) as e:
            self.app.studio_op({"op": "setup", "kind": "channel", "channels": [{"pick": [], "name": "Mine"}]})
        self.assertEqual(e.exception.step, "shows")

    def test_a_channel_is_made_in_one_go_with_every_step(self):
        before = self.app.state()
        r = self.app.studio_op({"op": "setup", "kind": "channel", "channels": [binge(
            how={"start_on": "30"}, branding={"corner": "off", "colour": "0x2e7d32"}, breaks={"choice": "full"}, sound={"choice": "none"},
            name="Harbour nights", number="42")]})
        self.assertEqual(r["said"], "Made Harbour nights. Change anything on it as on any other channel")
        self.assertEqual(r["network"], before["networks"][0]["id"])
        ch = self.app.find(self.app.state(), r["ids"][0])
        self.assertEqual((ch["name"], ch["number_set"], ch["order"], ch["run"], ch["start_on"], ch["colour"]), ("Harbour nights", 42, "in_order", 4, 30, "0x2e7d32"))
        self.assertEqual((ch["dog"], ch["break_seconds"], ch["mid_break_seconds"], ch["trailers"]), ({"kind": "none"}, 180, 120, True))
        self.assertEqual(ch["tracks"], [{"audio": "station", "subs": "none", "sub_lang": "station"}])
        self.assertNotIn("break_grids", ch)
        r = self.app.studio_op({"op": "setup", "kind": "channel", "channels": [binge()]})  # every step at its recommended answer
        ch = self.app.find(self.app.state(), r["ids"][0])
        self.assertEqual((ch["name"], ch["dog"], ch["break_seconds"], ch["tracks"][0]["subs"]), ("Harbour lights binge", {}, 60, "forced"))
        self.assertEqual(ch["break_grids"]["between"]["columns"][0], [{"kind": "ident", "times": 1}, {"kind": "holding", "times": 1}])

    def test_a_network_and_its_channels_are_made_together(self):
        r = self.app.studio_op({"op": "setup", "kind": "network", "network": {"name": "Kestrel", "branding": {"corner": "bottom_left"}},
                                "channels": [binge(), {"preset": "decade", "choice": "1980", "name": "Eighties", "branding": {"pack": "none"}}]})
        self.assertEqual(r["said"], "Made Kestrel with 2 channels: Harbour lights binge and Eighties")
        s = self.app.state()
        net = next(n for n in s["networks"] if n["id"] == r["network"])
        self.assertEqual((net["name"], net["overrides"]), ("Kestrel", {"dog_corner": "bottom_left"}))
        chans = [self.app.find(s, i) for i in r["ids"]]
        self.assertEqual([(c["network"], c.get("pack", "")) for c in chans], [(net["id"], ""), (net["id"], "none")])

    def test_any_wrong_part_names_its_step_and_nothing_is_kept(self):
        before = self.station()
        cases = [
            ({"kind": "network", "network": {"name": "Kestrel"}, "channels": [binge(), {"preset": "decade", "choice": "1985"}]}, ("shows", 1)),
            ({"kind": "network", "network": {"name": "Kestrel"}, "channels": [binge(number="5"), binge(number="5")]}, ("name", 1)),
            ({"kind": "network", "network": {"name": ""}, "channels": [binge()]}, ("network", None)),
            ({"kind": "network", "network": {"name": "Kestrel", "branding": {"pack": "example"}}, "channels": [binge()]}, ("branding", None)),
            ({"kind": "channel", "channels": [binge(sound={"choice": "loud"})]}, ("sound", None)),
            ({"kind": "channel", "channels": [binge(breaks={"choice": "lots"})]}, ("breaks", None)),
            ({"kind": "channel", "channels": [binge(how={"run": "99"})]}, ("how", None)),
            ({"kind": "channel", "channels": [binge(branding={"more": {"dog_size": "huge"}})]}, ("branding", None)),
            ({"kind": "channel", "network": "gone", "channels": [binge()]}, ("network", None)),
            ({"kind": "channel", "channels": [binge(), binge()]}, ("what", None)),
        ]
        for body, (step, index) in cases:
            with self.subTest(step=step), self.assertRaises(wizard.SetupError) as e:
                self.app.studio_op({"op": "setup", **body})
            self.assertEqual((e.exception.step, e.exception.index), (step, index))
            self.assertEqual(self.station(), before)

    def test_fill_it_for_me_reads_the_library_once_when_asked(self):
        self.answers["/Genres?"] = {"Items": [{"Name": "Comedy", "MovieCount": 3, "SeriesCount": 4}, {"Name": "Drama", "MovieCount": 1, "SeriesCount": 0}]}
        self.answers["/Years?"] = {"Items": [{"Name": "1975"}, {"Name": "2004"}]}
        self.answers["/Items?"] = {"Items": [], "TotalRecordCount": 9}
        got = self.app.studio_get("setup/fill")["items"]
        self.assertEqual([x["name"] for x in got], ["Movies", "Comedy", "Drama", "Classic TV"])
        r = self.app.studio_op({"op": "setup", "kind": "network", "network": {"name": "Filled"},
                                "channels": [{"preset": x["preset"], "choice": x["choice"], "choice_name": x["choice_name"], "name": x["name"]} for x in got]})
        self.assertEqual(len(r["ids"]), 4)

    def test_the_ready_check_says_what_is_missing_with_its_fix(self):
        self.answers["/System/Info/Public"] = {"Version": "10.11"}
        got = {x["id"]: x["ok"] for x in self.app.studio_get("setup/ready")["items"]}
        self.assertEqual((got["jellyfin"], got["answers"]), (True, True))
        os.remove(os.path.join(os.environ["PLUGIN_RUN"], "jellyfin.json"))
        got = {x["id"]: x for x in self.app.studio_get("setup/ready")["items"]}
        self.assertEqual((got["jellyfin"]["ok"], got["answers"]["ok"]), (False, False))
        self.assertIn("Settings, Apps", got["jellyfin"]["text"])

    def test_the_plug_in_page_offers_set_up_your_first_channel_until_there_is_one(self):
        os.environ["STARBOARD_HOME_ADDRESS"] = "http://192.0.2.5:8790"
        try:
            s = self.app.state()
            s["channels"] = []
            self.app.save(s)
            first = self.app.studio_entry()["items"][0]
            self.assertEqual((first["id"], first["link"]["label"]), ("setup", "Set up your first channel"))
            self.assertTrue(first["link"]["url"].endswith("/studio#/setup"))
            self.app.studio_op({"op": "setup", "kind": "channel", "channels": [binge()]})
            self.assertEqual([x["id"] for x in self.app.studio_entry()["items"]], ["studio"])
        finally:
            del os.environ["STARBOARD_HOME_ADDRESS"]

    def test_the_station_holds_up_to_its_most_networks(self):
        for k in range(self.app.model.MOST_NETWORKS - self.station()[1]):
            self.app.studio_op({"op": "setup", "kind": "network", "network": {"name": f"Net {k}"}, "channels": [binge()]})
        self.assertEqual(self.app.studio_get("setup")["networks_left"], 0)
        with self.assertRaises(wizard.SetupError) as e:
            self.app.studio_op({"op": "setup", "kind": "network", "network": {"name": "One more"}, "channels": [binge()]})
        self.assertEqual(e.exception.step, "network")
        with self.assertRaises(wizard.SetupError):  # a name already used
            wizard.draft(
                {"kind": "network", "network": {"name": "net 0"}, "channels": [binge()]}, networks=self.app.model.networks(self.app.state()),
                most_networks=99, timing=self.app.setup_timing(), fields=[], colours={}, packs_here=())

    def test_the_schedule_of_a_made_channel_is_a_function_of_the_time_line_up_and_seed(self):
        eps = [{"Id": f"{SID[:30]}{k:02d}", "Type": "Episode", "Name": f"Ep {k}", "RunTimeTicks": 1500 * 10**7, "SeriesId": SID, "SeriesName": "Harbour lights",
                "ParentIndexNumber": 1, "IndexNumber": k} for k in range(1, 9)]
        self.answers["/Items?"] = lambda path, data: {"Items": eps, "TotalRecordCount": len(eps)} if "ParentId=" + SID in path else {"Items": [], "TotalRecordCount": 0}
        cid = self.app.studio_op({"op": "setup", "kind": "channel", "channels": [binge(how={"start_on": "0"})]})["ids"][0]
        self.app.refresh_channel(cid, NOW)
        ch = self.app.find(self.app.state(), cid)
        first = [(a["start"], a["entry"]["e"]) for a in schedule.Channel(ch).airings(NOW, NOW + 8 * 1500)]
        again = [(a["start"], a["entry"]["e"]) for a in schedule.Channel(json.loads(json.dumps(ch))).airings(NOW, NOW + 8 * 1500)]
        self.assertEqual([e for _, e in first], [1, 2, 3, 4, 5, 6, 7, 8])
        self.assertEqual(first, again)


if __name__ == "__main__":
    unittest.main()
