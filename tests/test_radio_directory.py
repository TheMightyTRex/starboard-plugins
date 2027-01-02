"""Radio 0.6.0: the saved station directory (DASH-1043), favourites (DASH-1044) and the last ten stations (DASH-1045)."""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_radio import Case  # noqa: E402


def row(n, code="GB", lang="english", tags="pop,rock", clicks=None):
    return {"stationuuid": f"u{n}", "name": f"Station {n}", "url_resolved": f"http://s{n}.example/live", "favicon": "", "country": {"GB": "United Kingdom", "US": "United States"}[code],
            "countrycode": code, "language": lang, "codec": "MP3", "bitrate": 128, "tags": tags, "clickcount": clicks or 100 - n, "lastcheckok": 1}


class Fake:
    """A stand-in for the directory: counts each request and can fail."""
    def __init__(self):
        self.calls, self.fail = [], False

    def __call__(self, url, headers=None, timeout=15, limit=None, **kw):
        self.calls.append(url)
        if self.fail:
            raise OSError("down")
        assert "Starboard-Radio" in (headers or {}).get("User-Agent", ""), "a User-Agent that names this plug-in"
        if "/languages" in url:
            return [{"name": "english", "stationcount": 9}, {"name": "french", "stationcount": 4}]
        if "/countries" in url:
            return [{"name": "United Kingdom", "iso_3166_1": "GB", "stationcount": 5}, {"name": "United States", "iso_3166_1": "US", "stationcount": 5}]
        if "/tags" in url:
            return [{"name": "pop", "stationcount": 5}, {"name": "jazz", "stationcount": 3}]
        if "countrycode=GB" in url:
            return [row(1), row(2, lang="welsh"), row(3, tags="jazz")]
        if "countrycode=US" in url:
            return [row(4, "US"), row(5, "US", "spanish")]
        return []


class Directory(Case):
    def setUp(self):
        super().setUp()
        self.c = self.app.cache
        for f in ("directory.sqlite", "directory-meta.json", "directory-choice.json", "directory-options.json", "favourites.json", "recent.json"):
            try:
                os.remove(os.path.join(self.app.sbplugin.DATA if hasattr(self.app, "sbplugin") else os.environ["PLUGIN_DATA"], f))
            except OSError:
                pass
        self.c.PAUSE = 0
        self.c._state["running"] = False

    def test_the_defaults_are_english_uk_and_us(self):
        self.assertEqual(self.c.choice(), {"languages": ["english"], "countries": ["GB", "US"], "genres": []})

    def test_the_cache_holds_only_what_the_choice_selects_one_request_for_each_country(self):
        f = Fake()
        self.assertIn("stations read", self.c.refresh(f))
        self.assertEqual(len([u for u in f.calls if "/stations/search" in u]), 2)  # GB and US
        names = [s["name"] for s in self.c.search()]
        self.assertEqual(names, ["Station 1", "Station 3", "Station 4"])  # welsh and spanish are left out
        self.assertEqual(self.c.status()["count"], 3)

    def test_several_genres_and_a_changed_choice(self):
        self.c.save_choice({"languages": [], "countries": ["GB"], "genres": ["jazz"]})
        f = Fake()
        self.c.refresh(f, now=time.time() + 100)
        self.assertEqual([s["name"] for s in self.c.search()], ["Station 3"])
        self.assertTrue(self.c.due() is False)
        self.c.save_choice({"languages": ["english"], "countries": ["GB", "US"], "genres": []})
        self.assertTrue(self.c.due(time.time() + 200))  # the choice changed: read again

    def test_a_failed_read_keeps_the_last_good_copy(self):
        f = Fake()
        self.c.refresh(f)
        f.fail = True
        self.assertIn("could not be read", self.c.refresh(f, now=time.time() + 100))
        self.assertEqual(len(self.c.search()), 3)
        st = self.c.status()
        self.assertEqual((st["state"], bool(st["error"]), st["count"]), ("problem", True, 3))
        self.assertFalse(self.c.due(time.time() + 100))   # waits an hour after a failure
        self.assertTrue(self.c.due(time.time() + 8 * 86400))

    def test_the_weekly_read_and_the_thirty_second_gap(self):
        f = Fake()
        self.assertTrue(self.c.due())                      # never read
        self.c.refresh(f)
        self.assertFalse(self.c.due(time.time() + 86400))
        self.assertTrue(self.c.due(time.time() + 8 * 86400))
        self.assertIn("a moment ago", self.c.start(f))    # the button within 30 seconds

    def test_search_reads_the_saved_copy_first_and_live_when_nothing_is_saved(self):
        code, body, _ = self.get("/api/search?name=Station")
        self.assertEqual(json.loads(body).get("error") is not None or json.loads(body).get("source"), "live" if code == 200 else True)
        self.c.refresh(Fake())
        d = json.loads(self.get("/api/search?name=station%204")[1])
        self.assertEqual((d["source"], [s["name"] for s in d["stations"]]), ("saved", ["Station 4"]))
        self.assertEqual(len(json.loads(self.get("/api/search?country=United&tag=jazz")[1])["stations"]), 1)

    def test_a_search_cannot_inject_sql_and_a_found_station_plays_by_id(self):
        self.c.refresh(Fake())
        self.assertEqual(json.loads(self.get("/api/search?name=%27%20OR%201%3D1%20--")[1])["stations"], [])
        self.assertEqual(json.loads(self.get("/api/search?name=%25")[1])["stations"], [])
        sid = self.c.search("Station 4")[0]["id"]
        self.assertEqual(self.app.find(sid)["name"], "Station 4")
        self.assertEqual(self.post("/api/stations/add", {"id": sid})[0], 200)

    def test_the_choice_is_cleaned(self):
        c = self.c.save_choice({"languages": ["English", " english ", "x" * 99], "countries": ["gbr", "us", ""], "genres": "pop"})
        self.assertEqual(c["languages"][0], "english")
        self.assertEqual(c["countries"], ["GB", "US"])
        self.assertEqual(c["genres"], [])

    def test_the_directory_answer_and_a_saved_choice(self):
        d = json.loads(self.get("/api/directory")[1])
        self.assertEqual(d["choice"]["countries"], ["GB", "US"])
        self.assertEqual(self.post("/api/directory/choice", {"languages": [], "countries": ["FR"], "genres": []})[0], 200)
        self.assertEqual(self.c.choice()["countries"], ["FR"])


class Lists(Case):
    def setUp(self):
        super().setUp()
        for f in ("favourites.json", "recent.json"):
            self.app.keep(f[:-5], [])
        self.ids = [self.add(f"/plain?{n}", f"S{n}") for n in range(12)]

    def lists(self):
        return json.loads(self.get("/api/lists")[1])

    def test_favourites_add_twice_move_and_remove(self):
        a, b, c = self.ids[:3]
        for s in (a, b, c):
            self.assertEqual(self.post("/api/favourites/add", {"id": s})[0], 200)
        self.assertEqual(self.post("/api/favourites/add", {"id": a})[0], 400)
        self.assertEqual(self.post("/api/favourites/move", {"id": c, "direction": "up"})[1]["place"], 2)
        self.assertEqual([s["id"] for s in self.lists()["favourites"]], [a, c, b])
        self.assertEqual(self.post("/api/favourites/move", {"id": a, "direction": "up"})[1]["place"], 1)  # at the top already
        self.assertEqual(self.post("/api/favourites/move", {"id": a, "direction": "sideways"})[0], 400)
        self.post("/api/favourites/remove", {"id": c})
        self.assertEqual([s["id"] for s in self.lists()["favourites"]], [a, b])

    def test_a_favourite_persists_and_plays_after_it_leaves_your_list(self):
        a = self.add("/icy", "Icy")
        self.post("/api/favourites/add", {"id": a})
        self.post("/api/stations/remove", {"id": a})
        self.app.stations._recent.clear()
        code, _, _ = self.get("/stream/" + a)
        self.assertEqual(code, 200)

    def test_the_last_ten_are_distinct_newest_first_and_clear(self):
        for s in self.ids:
            self.post("/api/recent", {"id": s})
        self.post("/api/recent", {"id": self.ids[5]})          # played again: moves to the top, not twice
        r = [s["id"] for s in self.lists()["recent"]]
        self.assertEqual((len(r), r[0], len(set(r))), (10, self.ids[5], 10))
        self.assertNotIn(self.ids[0], r)
        self.assertEqual(self.post("/api/recent", {"id": "0" * 12})[0], 400)
        self.post("/api/recent/clear", {})
        self.assertEqual(self.lists()["recent"], [])

    def test_the_page_uses_the_design_system(self):
        page = self.get("/")[1].decode()
        for part in ("skip-link", "page-head", 'class="btn btn--primary"', "sortable", "chip", "empty", 'role="status"', "ds-components.css"):
            self.assertIn(part, page)
        for bad in (" See ", "Look ", "—"):
            self.assertNotIn(bad, page)


if __name__ == "__main__":
    unittest.main()
