"""Create your own TV channel 1.0.1: schedules by date (DASH-851, issue 348). A channel switches to another week grid on set dates,
date ranges or days of the week; the usual week grid stays the default. Still a pure function of the time, the line-up and the seed."""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import grid  # noqa: E402
import model  # noqa: E402
import schedule  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from test_tv_station_grid import FID, FILM, NOW, SID, eps  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

MONDAY = grid.week_start(NOW)


def local(y, m, d, h=12, mi=0):
    return time.mktime((y, m, d, h, mi, 0, 0, 0, -1))


class When(unittest.TestCase):
    def test_each_kind_is_checked_and_said_in_words(self):
        self.assertEqual(grid.when_words(grid.check_when({"kind": "yearly", "from": "12-24", "to": "12-26"})), "Every year, 24 December to 26 December")
        self.assertEqual(grid.when_words(grid.check_when({"kind": "days", "days": [6, 5, "5"]})), "Saturday and Sunday")
        self.assertEqual(grid.when_words(grid.check_when({"kind": "once", "from": "2026-12-31", "to": "2027-01-01"})), "31 December 2026 to 1 January 2027")
        for bad in ({"kind": "yearly", "from": "02-30", "to": "03-01"}, {"kind": "yearly", "from": "13-01", "to": "12-01"}, {"kind": "once", "from": "2027-01-02", "to": "2027-01-01"},
                    {"kind": "once", "from": "2026-01-01", "to": "2027-06-01"}, {"kind": "days", "days": []}, {"kind": "days", "days": list(range(7))}, {"kind": "monthly"}, None):
            with self.assertRaises(grid.GridError):
                grid.check_when(bad)

    def test_a_day_matches_by_its_local_date(self):
        xmas = {"kind": "yearly", "from": "12-20", "to": "01-02"}  # over the new year
        self.assertTrue(grid.when_matches(xmas, local(2026, 12, 25)))
        self.assertTrue(grid.when_matches(xmas, local(2027, 1, 2, 23, 59)))
        self.assertFalse(grid.when_matches(xmas, local(2027, 1, 3, 0, 1)))
        self.assertFalse(grid.when_matches(xmas, local(2026, 12, 19, 23, 59)))
        self.assertTrue(grid.when_matches({"kind": "once", "from": "2026-11-20", "to": "2026-11-21"}, local(2026, 11, 21, 23)))
        self.assertFalse(grid.when_matches({"kind": "once", "from": "2026-11-20", "to": "2026-11-21"}, local(2027, 11, 21)))
        self.assertTrue(grid.when_matches({"kind": "days", "days": [5, 6]}, local(2026, 11, 21)))  # a Saturday
        self.assertFalse(grid.when_matches({"kind": "days", "days": [5, 6]}, local(2026, 11, 20)))


class Dated(unittest.TestCase):
    def setUp(self):
        lineup = [{"id": f"auto{i}", "dur": 3000, "title": f"Auto {i}", "group": f"g{i}", "kind": "Movie"} for i in range(5)]
        self.ch = {"id": "abcd1234", "order": "in_order", "run": 1, "start_on": 30, "break_seconds": 0, "seed": 7, "eras": []}
        self.ch["eras"] = schedule.new_era(self.ch, lineup, NOW - 14 * 86400)
        # Saturdays: a film at 23:30 that runs past midnight into Sunday, which plays the usual week
        self.sat, _, _ = grid.add(grid.empty(), 5, 23 * 60 + 30, "film", FILM, NOW)
        self.usual, _, _ = grid.add(grid.empty(), 0, 20 * 60, "series", {"id": SID, "name": "Show A"}, NOW, eps(SID, 10))

    def sched(self, dated=True):
        return grid.channel_of(self.ch, self.usual, dated=[({"kind": "days", "days": [5]}, self.sat)] if dated else None)

    def test_the_dated_day_plays_its_own_grid_and_the_others_the_usual_week(self):
        sat_2340 = grid.at(MONDAY, 5, 23 * 60 + 40)
        self.assertEqual(self.sched().airing(sat_2340)["entry"]["id"], FID)
        self.assertNotEqual(self.sched(False).airing(sat_2340)["entry"]["id"], FID)
        mon_2010 = grid.at(MONDAY, 0, 20 * 60 + 10)
        self.assertEqual(self.sched().airing(mon_2010)["entry"]["title"], "Show A")

    def test_at_midnight_the_programme_on_air_plays_to_its_end(self):
        sched = self.sched()
        film = sched.airing(grid.at(MONDAY, 5, 23 * 60 + 40))
        sun = grid.at(MONDAY, 6, 0)
        self.assertEqual(sched.airing(sun + 1800)["start"], film["start"])  # still the film at 00:30 on Sunday
        after = sched.airing(film["end"])
        self.assertGreaterEqual(after["start"], film["content_end"])
        self.assertGreaterEqual(film["end"], film["content_end"])
        self.assertEqual(after["start"], film["end"])
        # Friday to Saturday: what is on at midnight under the usual week also plays to its end
        fri = sched.airing(grid.at(MONDAY, 5, 0) - 1)
        nxt = sched.airing(grid.at(MONDAY, 5, 0) + 1)
        self.assertEqual(nxt["start"], fri["start"] if fri["end"] > grid.at(MONDAY, 5, 0) else fri["end"])

    def test_the_week_is_whole_and_the_same_every_time(self):
        start, stop = MONDAY - 86400, MONDAY + 8 * 86400
        one = [(a["start"], a["end"], a["entry"]["id"]) for a in self.sched().airings(start, stop)]
        two = [(a["start"], a["end"], a["entry"]["id"]) for a in self.sched().airings(start, stop)]
        self.assertEqual(one, two)
        for x, y in zip(one, one[1:]):
            self.assertEqual(x[1], y[0], "no gaps and no overlaps")
        for t in range(int(start), int(stop), 977):  # any moment asked on its own agrees with the list
            a = self.sched().airing(t)
            self.assertIn((a["start"], a["end"], a["entry"]["id"]), one)


class Studio(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Films")
        self.answers["/Items?Ids=" + FID] = {"Items": [{"Id": FID, "Type": "Movie", "Name": "A Film", "RunTimeTicks": 6000 * 10**7, "ProductionYear": 1999}]}

    def op(self, **body):
        return self.app.studio_op({"id": self.cid, **body})

    def test_a_schedule_by_date_has_its_own_grid_that_starts_as_a_copy(self):
        self.app.grid_op({"cid": self.cid, "op": "add", "kind": "film", "id": FID, "day": 0, "start": 20 * 60}, NOW)
        r = self.op(op="dated_add", name="Christmas", when={"kind": "yearly", "from": "12-24", "to": "12-26"})
        self.assertEqual(r["said"], "Added Christmas: Every year, 24 December to 26 December")
        v = r["dated"][0]["variant"]
        got = self.app.grid_state(self.cid, variant=v)
        self.assertEqual((got["variant"], len(got["slots"])), (v, 1))  # a copy of the usual week
        self.app.grid_op({"cid": self.cid, "variant": v, "op": "add", "kind": "film", "id": FID, "day": 2, "start": 21 * 60}, NOW)
        self.assertEqual(len(self.app.grid_state(self.cid, variant=v)["slots"]), 2)
        self.assertEqual(len(self.app.grid_state(self.cid)["slots"]), 1)  # the usual week is as it was
        self.assertTrue(self.app.grid_state(self.cid, variant=v)["can_undo"])
        self.app.grid_op({"cid": self.cid, "variant": v, "op": "undo"}, NOW)
        self.assertEqual(len(self.app.grid_state(self.cid, variant=v)["slots"]), 1)
        self.assertEqual(self.app.grid_state(self.cid, variant="d-zzzzzz")["variant"], "")  # not one of the channel's: the usual week
        self.assertIsInstance(self.app.sched_of(self.app.find(self.app.state(), self.cid)), grid.DatedChannel)

    def test_schedules_by_date_are_checked_put_in_order_and_removed(self):
        with self.assertRaises(model.ModelError):
            self.op(op="dated_add", name="", when={"kind": "days", "days": [5, 6]})
        with self.assertRaises(model.ModelError):
            self.op(op="dated_add", name="Weekends", when={"kind": "days", "days": []})
        a = self.op(op="dated_add", name="Weekends", when={"kind": "days", "days": [5, 6]})["dated"][0]["id"]
        with self.assertRaises(model.ModelError):
            self.op(op="dated_add", name="weekends", when={"kind": "days", "days": [5]})
        b = self.op(op="dated_add", name="Christmas", when={"kind": "yearly", "from": "12-24", "to": "12-26"})["dated"][1]["id"]
        self.assertEqual(self.op(op="dated_order", order=[b, a])["said"], "Order saved. When two match a day, the first plays")
        self.assertEqual([d["name"] for d in self.app.studio_get(f"schedule/{self.cid}")["dated"]], ["Christmas", "Weekends"])
        self.assertEqual(self.op(op="dated_remove", dated=b)["said"], "Removed Christmas. On its days the usual week plays")
        self.op(op="dated_remove", dated=a)
        self.assertNotIn("dated", self.app.find(self.app.state(), self.cid))
        self.assertNotIsInstance(self.app.sched_of(self.app.find(self.app.state(), self.cid)), grid.DatedChannel)


if __name__ == "__main__":
    unittest.main()
