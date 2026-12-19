"""Create your own TV channel 1.0.1: two-part episodes kept together (DASH-848, issue 345) and episodes in a row for each
series (DASH-853, issue 350). The schedule stays a pure function of the time, the line-up and the seed."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import model  # noqa: E402
import schedule  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

NOW = 1_800_000_000.0


def ep(series, s, e, name, dur=1500):
    return {"id": f"{series}-{s}-{e}", "group": series, "kind": "Episode", "title": series, "s": s, "e": e, "ep": name, "dur": dur}


def film(fid, dur=5400):
    return {"id": fid, "group": fid, "kind": "Movie", "title": fid, "dur": dur}


TREK = [ep("trek", 3, 25, "The Way Home"), ep("trek", 3, 26, "The Best of Both Worlds (1)"), ep("trek", 4, 1, "The Best of Both Worlds (2)"),
        ep("trek", 4, 2, "Family"), ep("trek", 4, 3, "Brothers")]
DOC = [ep("doc", 1, 1, "Rose"), ep("doc", 1, 2, "The End of the World"), ep("doc", 1, 4, "Aliens of London, Part 1"),
       ep("doc", 1, 5, "World War Three, Part 2"), ep("doc", 1, 6, "Dalek")]
LINEUP = TREK + DOC + [film("f1"), film("f2")]


def ids(lineup, order):
    return [lineup[i]["id"] for i in order]


class Parts(unittest.TestCase):
    def test_the_part_and_the_name_without_it(self):
        self.assertEqual(schedule.part_of(ep("a", 1, 1, "The Best of Both Worlds (1)")), (1, "the best of both worlds"))
        self.assertEqual(schedule.part_of(ep("a", 1, 1, "Aliens of London, Part 1"))[0], 1)
        self.assertEqual(schedule.part_of(ep("a", 1, 1, "Part Two"))[0], 2)
        self.assertEqual(schedule.part_of(ep("a", 1, 1, "Pt. 2: The Return"))[0], 2)
        for name in ("Party Time", "Part of the Family", "The Year 2006 (2006)", "Brothers", ""):
            self.assertEqual(schedule.part_of(ep("a", 1, 1, name)), (None, ""), name)
        self.assertEqual(schedule.part_of(film("Rocky (2)")), (None, ""))

    def test_parts_follow_by_name_or_by_the_next_episode(self):
        self.assertTrue(schedule.follows(TREK[1], TREK[2]))  # same name, across a series end
        self.assertTrue(schedule.follows(DOC[2], DOC[3]))  # other names, the next episode
        self.assertFalse(schedule.follows(TREK[2], TREK[1]))
        self.assertFalse(schedule.follows(ep("a", 1, 1, "Rose (1)"), ep("b", 1, 2, "Rose (2)")))  # two series
        self.assertFalse(schedule.follows(ep("a", 1, 1, "Rose (1)"), ep("a", 1, 9, "Other (2)")))

    def test_without_parts_or_runs_the_runs_are_as_before(self):
        before = [[[0], [1], [2], [3], [4]], [[5], [6], [7], [8], [9]], [[10]], [[11]]]
        self.assertEqual(schedule.group_runs(LINEUP, 1), before)
        self.assertEqual(schedule.group_runs(LINEUP, 2)[0], [[0, 1], [2, 3], [4]])

    def test_a_run_never_ends_between_two_parts(self):
        got = schedule.group_runs(LINEUP, 1, parts=True)
        self.assertEqual(got[0], [[0], [1, 2], [3], [4]])
        self.assertEqual(got[1], [[5], [6], [7, 8], [9]])
        self.assertEqual(schedule.group_runs(LINEUP, 2, parts=True)[0], [[0, 1, 2], [3, 4]])

    def test_shuffled_parts_stay_back_to_back_in_every_cycle(self):
        for seed in range(40):
            for cycle in range(3):
                got = ids(LINEUP, schedule.cycle_order(LINEUP, "shuffle", 1, seed, cycle, parts=True))
                self.assertEqual(sorted(got), sorted(e["id"] for e in LINEUP))
                for a, b in (("trek-3-26", "trek-4-1"), ("doc-1-4", "doc-1-5")):
                    self.assertEqual(got.index(b), got.index(a) + 1, (seed, cycle, got))


class Runs(unittest.TestCase):
    def test_each_series_has_its_own_number_in_a_row(self):
        got = schedule.group_runs(LINEUP, 1, runs={"trek": 3})
        self.assertEqual(got[0], [[0, 1, 2], [3, 4]])
        self.assertEqual(got[1], [[5], [6], [7], [8], [9]])
        self.assertEqual(schedule.group_runs(LINEUP, 1, runs={"trek": 99})[0], [[0, 1, 2, 3, 4]])  # up to MOST_IN_A_ROW

    def test_in_order_takes_each_series_run_in_turn(self):
        got = ids(LINEUP, schedule.cycle_order(LINEUP, "in_order", 1, 7, 0, runs={"doc": 2}))
        self.assertEqual(got[:5], ["trek-3-25", "doc-1-1", "doc-1-2", "f1", "f2"])


class Eras(unittest.TestCase):
    def test_an_era_from_before_keeps_its_order(self):
        old = {"from": NOW, "lineup": LINEUP, "seed": 5, "order": "shuffle", "run": 1}
        new = dict(old, parts=True, runs={"trek": 2})
        a, b = schedule.Era(old), schedule.Era(new)
        self.assertEqual(a._cycle(0)[0], schedule.cycle_order(LINEUP, "shuffle", 1, 5, 0))
        self.assertNotEqual(a._cycle(0)[0], b._cycle(0)[0])

    def test_a_new_era_keeps_the_channel_choices_only_when_set(self):
        ch = {"order": "shuffle", "run": 1, "seed": 3, "eras": [], "runs": {"trek": 2, "gone": 4}}
        era = schedule.new_era(ch, LINEUP, NOW)[-1]
        self.assertEqual((era["parts"], era["runs"]), (True, {"trek": 2}))
        era = schedule.new_era({**ch, "parts": False, "runs": {}}, LINEUP, NOW)[-1]
        self.assertNotIn("parts", era)
        self.assertNotIn("runs", era)

    def test_the_options_key_changes_with_the_choices(self):
        a = schedule.options_key({})
        self.assertEqual(a, ":p")
        self.assertNotEqual(schedule.options_key({"runs": {"trek": 2}}), a)
        self.assertEqual(schedule.options_key({"parts": False}), "")

    def test_the_schedule_is_a_pure_function_of_time_line_up_and_seed(self):
        spec = {"order": "shuffle", "run": 2, "seed": 11, "start_on": 30, "runs": {"doc": 3}, "eras": []}
        spec["eras"] = schedule.new_era(spec, LINEUP, NOW)
        first = [(a["start"], a["end"], a["entry"]["id"]) for a in schedule.Channel(json.loads(json.dumps(spec))).airings(NOW, NOW + 7 * 86400)]
        again = [(a["start"], a["end"], a["entry"]["id"]) for a in schedule.Channel(json.loads(json.dumps(spec))).airings(NOW, NOW + 7 * 86400)]
        self.assertEqual(first, again)
        one = schedule.Channel(spec).airing(NOW + 3 * 86400 + 77)
        self.assertEqual((one["start"], one["entry"]["id"]), next((s, i) for s, e, i in first if s <= NOW + 3 * 86400 + 77 < e))
        for k in range(1, len(first)):
            self.assertEqual(first[k][0], first[k - 1][1])  # back to back, nothing lost or doubled


class Studio(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy", LINEUP)

    def test_the_channel_choices_are_read_and_changed(self):
        t = self.app.studio_get(f"channel/{self.cid}")["timing"]
        self.assertEqual((t["run"], t["parts"]), ("1", "on"))
        self.app.studio_op({"op": "channel", "id": self.cid, "key": "run", "value": "8"})
        self.app.studio_op({"op": "channel", "id": self.cid, "key": "parts", "value": "off"})
        t = self.app.studio_get(f"channel/{self.cid}")["timing"]
        self.assertEqual((t["run"], t["parts"]), ("8", "off"))
        for body in ({"key": "run", "value": "7"}, {"key": "run", "value": "13"}, {"key": "parts", "value": "maybe"}):
            with self.assertRaises(model.ModelError):
                self.app.studio_op({"op": "channel", "id": self.cid, **body})
        spec = self.app.studio_get("fields")["timing"]
        self.assertEqual([c["value"] for c in spec["run"]], ["1", "2", "3", "4", "5", "6", "8", "10", "12"])

    def test_a_series_has_its_own_number_in_a_row_or_follows_the_channel(self):
        said = self.app.studio_op({"op": "series_run", "id": self.cid, "series": "trek", "value": "3"})["said"]
        self.assertEqual(said, "In a row: 3, saved")
        rows = {p["id"]: p for p in self.app.studio_get(f"programmes/{self.cid}")["programmes"]}
        self.assertEqual((rows["trek"]["run"], rows["doc"]["run"], rows["f1"]["run"]), ("3", "", None))
        ch = self.app.find(self.app.state(), self.cid)
        self.assertEqual(ch["runs"], {"trek": 3})
        self.assertNotEqual(schedule.options_key(ch), schedule.options_key({}))
        said = self.app.studio_op({"op": "series_run", "id": self.cid, "series": "trek", "value": ""})["said"]
        self.assertEqual(said, "In a row: the channel's setting (1), saved")
        self.assertNotIn("runs", self.app.find(self.app.state(), self.cid))
        with self.assertRaises(model.ModelError):
            self.app.studio_op({"op": "series_run", "id": self.cid, "series": "trek", "value": "7"})


if __name__ == "__main__":
    unittest.main()
