"""Create your own TV channel 1.0.1: do not repeat break items too soon (DASH-845, issue 342). A break item not shown for a while
is chosen first, from the showings the plug-in already keeps (plays.py). Only showings before a programme started count, so a
programme's breaks never change while it plays."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import model  # noqa: E402
import plays  # noqa: E402
import schedule  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

T0 = 1_800_000_000
BUMPERS = [{"id": f"b{i}", "dur": 5.0, "title": f"Bumper {i}", "src": f"b{i}.mp4"} for i in range(6)]
FILLERS = [{"id": f"c{i}", "dur": 20.0, "title": f"Clip {i}", "src": f"c{i}.mp4"} for i in range(8)]
CLIPS = {"bumpers": BUMPERS, "fillers": FILLERS, "idents": [], "extras": []}


def airing(k):
    start = T0 + k * 1800
    return {"start": start, "content_end": start + 1680, "end": start + 1800, "slot_no": k, "entry": {"id": f"e{k}"}}


def shown(pieces):
    return [p["clip"]["id"] for p in pieces if p["kind"] == "clip"]


class Rested(unittest.TestCase):
    def test_no_cooldown_or_nothing_kept_leaves_every_pool_as_it_was(self):
        pool = BUMPERS[:3]
        self.assertEqual(schedule.rested({}, T0)(pool), pool)
        self.assertEqual(schedule.rested({"cooldown": 3600}, T0)(pool), pool)
        self.assertEqual(schedule.rested({"cooldown": 0, "last_shown": lambda c, b: b - 1}, T0)(pool), pool)

    def test_items_shown_too_soon_wait_and_else_the_oldest_comes_first(self):
        last = {"b0": T0 - 60, "b1": T0 - 7200, "b2": None}
        narrow = schedule.rested({"cooldown": 3600, "last_shown": lambda c, before: last.get(c)}, T0)
        self.assertEqual([c["id"] for c in narrow(BUMPERS[:3])], ["b1", "b2"])
        last = {"b0": T0 - 60, "b1": T0 - 600, "b2": T0 - 300}
        self.assertEqual([c["id"] for c in narrow(BUMPERS[:3])], ["b1"])

    def test_with_no_cooldown_the_breaks_are_as_before(self):
        for k in range(10):
            a = airing(k)
            self.assertEqual(schedule.plan_break(a, [], CLIPS, {"seed": 3, "cards": False}),
                             schedule.plan_break(a, [], CLIPS, {"seed": 3, "cards": False, "cooldown": 0, "last_shown": lambda c, b: b - 1}))


class Kept(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_last_few_showings_are_kept_and_read_before_a_moment(self):
        for k in range(6):
            plays.note(self.data, "bumpers:b1", 5, now=T0 + k * 100)
        row = plays.read(self.data)["bumpers:b1"]
        self.assertEqual((row["n"], row["last"], row["t"]), (6, T0 + 500, [T0 + 200, T0 + 300, T0 + 400, T0 + 500]))
        when = plays.last_shown(self.data)
        self.assertEqual((when("b1", T0 + 450), when("b1", T0 + 1000), when("b1", T0 + 100), when("b9", T0)), (T0 + 400, T0 + 500, None, None))

    def test_a_file_from_before_with_only_its_last_showing_is_read(self):
        json.dump({"idents:i1": {"n": 3, "last": T0}}, open(os.path.join(self.data, "plays.json"), "w"))
        self.assertEqual(plays.last_shown(self.data)("i1", T0 + 1), T0)
        plays.note(self.data, "idents:i1", 5, now=T0 + 10)
        self.assertEqual(plays.read(self.data)["idents:i1"]["t"], [T0, T0 + 10])

    def test_a_programme_breaks_stay_the_same_while_it_plays_and_items_rest(self):
        opts = lambda: {"seed": 9, "cards": False, "cooldown": 3600, "last_shown": plays.last_shown(self.data)}  # noqa: E731
        seen = []
        for k in range(8):
            a = airing(k)
            first = schedule.plan_break(a, [], CLIPS, opts())
            for p in first:  # each clip is counted as it plays, during the programme's own break
                if p["kind"] == "clip":
                    plays.note(self.data, f"clips:{p['clip']['id']}", 5, now=p["start"] + 1)
            self.assertEqual(schedule.plan_break(a, [], CLIPS, opts()), first, k)  # worked out again: the same break
            seen.append(shown(first))
        for k in range(1, len(seen)):  # with 6 bumpers and 8 clips, nothing in a break showed in the break before (30 minutes)
            self.assertFalse(set(seen[k]) & set(seen[k - 1]), (k, seen[k - 1], seen[k]))

    def test_break_grids_rest_their_items_too(self):
        column = [{"kind": "bumper", "times": 1}, {"kind": "promo", "times": 2}]
        opts = lambda: {"seed": 2, "cards": False, "cooldown": 3600, "last_shown": plays.last_shown(self.data)}  # noqa: E731
        seen = []
        for k in range(6):
            got = schedule.plan_break_grid(airing(k), [], CLIPS, opts(), column)
            for p in got:
                if p["kind"] == "clip":
                    plays.note(self.data, f"clips:{p['clip']['id']}", 5, now=p["start"] + 1)
            self.assertEqual(schedule.plan_break_grid(airing(k), [], CLIPS, opts(), column), got)
            seen.append(shown(got))
        for k in range(1, len(seen)):
            self.assertFalse(set(seen[k]) & set(seen[k - 1]), (k, seen))

    def test_fit_adverts_take_the_rested_ones_first(self):
        pool = [{"id": f"a{i}", "dur": 30.0} for i in range(4)]
        self.assertEqual([c["id"] for c in schedule.fit_adverts(pool, 60, 0, {"a2", "a3"})], ["a2", "a3"])
        self.assertEqual([c["id"] for c in schedule.fit_adverts(pool, 60, 0, {"a0", "a1", "a2", "a3"})], ["a0", "a1"])


class Studio(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")

    def test_the_cooldown_is_three_hours_unless_chosen(self):
        ch = self.app.find(self.app.state(), self.cid)
        got = self.app.break_options(ch, {"cards": True})
        self.assertEqual(got["cooldown"], 3 * 3600)
        self.assertTrue(callable(got["last_shown"]))
        self.assertEqual(self.app.studio_get(f"channel/{self.cid}")["timing"]["cooldown"], "180")
        self.app.studio_op({"op": "channel", "id": self.cid, "key": "cooldown", "value": "0"})
        ch = self.app.find(self.app.state(), self.cid)
        self.assertNotIn("cooldown", self.app.break_options(ch, {"cards": True}))
        self.app.studio_op({"op": "channel", "id": self.cid, "key": "cooldown", "value": "1440"})
        self.assertEqual(self.app.studio_get(f"channel/{self.cid}")["timing"]["cooldown"], "1440")
        with self.assertRaises(model.ModelError):
            self.app.studio_op({"op": "channel", "id": self.cid, "key": "cooldown", "value": "5"})
        self.assertEqual([c["value"] for c in self.app.studio_get("fields")["timing"]["cooldown"]], ["0", "60", "180", "360", "720", "1440"])


if __name__ == "__main__":
    unittest.main()
