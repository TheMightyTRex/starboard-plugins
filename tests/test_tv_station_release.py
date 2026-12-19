"""Create your own TV channel 1.0.1: release-date order across a collection (DASH-847, issue 344). Every film and episode on a
channel in the order it first came out, the same every time round."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import schedule  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

NOW = 1_800_000_000.0


def film(fid, premiere="", year=None, dur=7200):
    return {"id": fid, "group": fid, "kind": "Movie", "title": fid, "premiere": premiere, "year": year, "dur": dur}


def ep(series, e, premiere=""):
    return {"id": f"{series}{e}", "group": series, "kind": "Episode", "title": series, "s": 1, "e": e, "premiere": premiere, "dur": 2700}


# A film universe from two collections and a series, as the sources give them (each collection by year, the series in order)
UNIVERSE = [film("iron", "2008-05-02"), film("thor", "2011-04-21"), film("avengers", "2012-04-25"), film("winter", "2014-03-26"),
            ep("agents", 1, "2013-09-24"), ep("agents", 2), ep("agents", 3, "2013-10-08"), ep("agents", 4, "2014-04-01"),
            film("hulk", "2008-06-13"), film("old", year=2010), film("nodate")]


class ReleaseOrder(unittest.TestCase):
    def test_films_and_episodes_in_one_line_by_first_showing(self):
        got = [UNIVERSE[i]["id"] for i in schedule.release_order(UNIVERSE)]
        self.assertEqual(got, ["iron", "hulk", "old", "thor", "avengers", "agents1", "agents2", "agents3", "winter", "agents4", "nodate"])

    def test_every_cycle_is_the_same_whatever_the_seed(self):
        first = schedule.cycle_order(UNIVERSE, "release", 1, 1, 0)
        for seed in range(5):
            for cycle in range(3):
                self.assertEqual(schedule.cycle_order(UNIVERSE, "release", 3, seed, cycle, {"agents": 2}, True), first)

    def test_the_channel_plays_it_and_stays_a_pure_function_of_time(self):
        spec = {"order": "release", "run": 1, "seed": 4, "start_on": 0, "eras": []}
        spec["eras"] = schedule.new_era(spec, UNIVERSE, NOW)
        got = [a["entry"]["id"] for a in schedule.Channel(spec).airings(NOW, NOW + 86400)]
        self.assertEqual(got[:4], ["iron", "hulk", "old", "thor"])
        again = [a["entry"]["id"] for a in schedule.Channel(json.loads(json.dumps(spec))).airings(NOW, NOW + 86400)]
        self.assertEqual(got, again)

    def test_a_change_to_release_order_carries_on_from_the_next_programme(self):
        spec = {"order": "in_order", "run": 1, "seed": 4, "start_on": 0, "eras": []}
        spec["eras"] = schedule.new_era(spec, UNIVERSE, NOW)
        on = schedule.Channel(spec).airing(NOW + 100)
        spec["order"] = "release"
        spec["eras"] = schedule.new_era(spec, UNIVERSE, NOW + 100)
        ch = schedule.Channel(spec)
        self.assertEqual(ch.airing(NOW + 100)["entry"]["id"], on["entry"]["id"])  # the programme on now plays to its end
        self.assertEqual(ch.eras[-1].start, on["end"])


class Studio(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Universe")

    def test_by_release_date_is_one_of_the_orders(self):
        self.assertIn({"value": "release", "label": "By release date"}, self.app.studio_get("fields")["timing"]["order"])
        self.app.studio_op({"op": "channel", "id": self.cid, "key": "order", "value": "release"})
        self.assertEqual(self.app.studio_get(f"channel/{self.cid}")["timing"]["order"], "release")


if __name__ == "__main__":
    unittest.main()
