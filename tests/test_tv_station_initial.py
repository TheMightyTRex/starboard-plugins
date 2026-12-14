"""Create your own TV channel 0.3.2 (owner, 19 November 2026): "There is no way to create a schedule from the channel
list once you add items - can you put a Plan the week for me to put something together to edit in the schedule
grid." """
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station_020 import NOW, App, episodes  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import grid  # noqa: E402
import schedule  # noqa: E402
import suggest  # noqa: E402

A, B, F = "a" * 32, "b" * 32, "f" * 32


def film(fid, mins=100):
    return {"id": fid, "dur": mins * 60, "title": f"Film {fid[:2]}", "group": fid, "kind": "Movie"}


class FromTheLineUp(unittest.TestCase):
    def info(self, sid):
        return {"id": sid, "name": f"Show {sid[:2]}", "episodes": episodes(sid[:2], 20, 1500), "unwatched": 0}

    def test_every_series_and_film_watched_or_not(self):
        pool = [("series", A, "Show aa"), ("series", B, "Show bb"), ("film", F, "Film ff")]
        hours = suggest.parse_hours({"weekdays": ["18:00", "20:00"], "weekends": ["19:00", "23:00"]})
        doc, notes = suggest.propose(None, [], NOW, self.info, lambda fid: film(fid), source="channel", pool=pool, hours=hours)
        refs = {s["ref"] for s in doc["slots"]}
        self.assertEqual(refs, {f"s:{A}", f"s:{B}", f"f:{F}"}, "no watch history needed")
        weekdays = [s for s in doc["slots"] if s["day"] < 5]
        self.assertEqual(sorted({s["day"] for s in weekdays}), [0, 1, 2, 3, 4], "series every weekday")
        monday = sorted((s["start"], s["ref"]) for s in doc["slots"] if s["day"] == 0)
        self.assertEqual(monday[0], (18 * 60, f"s:{A}"), "in the channel's order, from the start of the hours")
        self.assertTrue(all(s["ref"].startswith("f:") for s in doc["slots"] if s["day"] >= 5), "films at the weekend")
        self.assertTrue(all(18 * 60 <= s["start"] < 20 * 60 for s in weekdays))
        self.assertTrue(notes)

    def test_nothing_on_the_channel(self):
        doc, notes = suggest.propose(None, [], NOW, self.info, lambda fid: None, source="channel", pool=[],
                                     hours=suggest.parse_hours({"weekdays": ["18:00", "23:00"]}))
        self.assertEqual(doc["slots"], [])
        self.assertIn("What it shows", notes[-1])


class TheButton(App):
    def make(self, lineup):
        cid = self.channel("Comedy", lineup)
        calls = []

        def fake(s, ch, now, source="history", hours=None):
            calls.append((source, hours))
            pool = []
            for e in ch["eras"][-1]["lineup"]:
                kind = "film" if e.get("kind") == "Movie" else "series"
                key = (kind, e["id"] if kind == "film" else e.get("group") or e["id"])
                if key not in [(k, i) for k, i, _ in pool]:
                    pool.append((key[0], key[1], e.get("title") or ""))
            info = lambda sid: {"id": sid, "name": "Show", "episodes": [e for e in ch["eras"][-1]["lineup"] if e.get("group") == sid],  # noqa: E731
                                "unwatched": 0}
            return suggest.propose(None, [], now, info, lambda fid: film(fid), source=source, pool=pool, hours=hours)
        self.app.suggest_for = fake
        return cid, calls





    def test_the_real_line_up_is_read_in_order_once_each(self):
        lineup = episodes("aa", 4, 1500) + [film(F), {**film("e" * 32), "title": "Film ff"}] + episodes("bb", 4, 1500)
        cid = self.channel("Films", lineup)
        got = {}
        import suggest as sg
        real = sg.propose
        sg.propose = lambda *a, **k: (got.setdefault("pool", k.get("pool")), (grid.empty(), ["none"]))[1]
        try:
            self.app.jf = lambda path, *a, **k: {}
            self.app.suggest_for(self.app.state(), self.app.find(self.app.state(), cid), NOW, "channel", None)
        finally:
            sg.propose = real
        self.assertEqual([(k, n) for k, _, n in got["pool"]], [("series", "Show aa"), ("film", "Film ff"), ("series", "Show bb")],
                         "in the channel's order; a second copy of a film is left out")
        s = self.app.state()
        self.app.find(s, cid)["order"] = "shuffle"
        self.app.save(s)
        orders = set()
        for day in range(6):
            sg.propose = lambda *a, **k: (got.__setitem__("pool", k.get("pool")), (grid.empty(), ["none"]))[1]
            try:
                self.app.suggest_for(self.app.state(), self.app.find(self.app.state(), cid), NOW + day * 86400, "channel", None)
            finally:
                sg.propose = real
            orders.add(tuple(n for _, _, n in got["pool"]))
        self.assertGreater(len(orders), 1, "a shuffled channel gets a shuffled week")



if __name__ == "__main__":
    unittest.main()
