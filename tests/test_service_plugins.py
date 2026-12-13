"""The small service plug-ins that had no tests: Disk forecast, Ad blocking (dns-blocking), Download summary, Home
Assistant, Library health, Line speed, Most watched, VPN check and Watching now. Each is loaded without serving or
starting its background job (the examples do both when loaded), with Starboard, Jellyfin and the network faked, and
its cards are checked for what they say and for the band (plug-in API 1.14)."""
import importlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.dont_write_bytecode = True
STATUSES = {"ok", "done", "ready", "protected", "working", "converting", "scanning", "updating", "running", "waiting", "idle",
            "scheduled", "paused", "inactive", "warning", "needs_setup", "problem", "failed", "stopped"}
PLUGINS = ("disk-forecast", "dns-blocking", "download-summary", "home-assistant", "library-health", "line-speed",
           "most-watched", "vpn-check", "watching-now")


class Loaded:
    """One plug-in's app.py loaded with its own settings and /data, its routes and background jobs recorded."""

    def __init__(self, pid, values=None, starboard=None, jellyfin=None, fetch=None):
        self.tmp = tempfile.TemporaryDirectory()
        run, data = os.path.join(self.tmp.name, "run"), os.path.join(self.tmp.name, "data")
        os.makedirs(run)
        os.makedirs(data)
        self.set(values or {}, run)
        os.environ["PLUGIN_RUN"], os.environ["PLUGIN_DATA"] = run, data
        sys.modules.pop("sbplugin", None)
        sys.path.insert(0, os.path.join(ROOT, "_shared"))
        try:
            self.sb = importlib.import_module("sbplugin")
        finally:
            sys.path.pop(0)
        self.routes, self.jobs = {}, []
        self.sb.serve = lambda routes, port=8080: self.routes.update(routes)
        self.sb.every = lambda seconds, job, first=5: self.jobs.append((seconds, job))
        for name, fn in (("starboard", starboard), ("jellyfin", jellyfin), ("fetch", fetch)):
            if fn:
                setattr(self.sb, name, fn)
        self.run = run
        spec = importlib.util.spec_from_file_location("app_" + pid.replace("-", "_"), os.path.join(ROOT, pid, "app.py"))
        self.app = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.app)

    def set(self, values, run=None):
        with open(os.path.join(run or self.run, "settings.json"), "w") as f:
            json.dump(values, f)

    def card(self, path="/card"):
        return self.routes[path]()

    def close(self):
        self.tmp.cleanup()


class Service(unittest.TestCase):
    def load(self, pid, *a, **kw):
        loaded = Loaded(pid, *a, **kw)
        self.addCleanup(loaded.close)
        return loaded

    def assertBand(self, answer, status=None):
        self.assertIn(answer.get("status"), STATUSES, answer)
        if status:
            self.assertEqual(answer["status"], status, answer)
        self.assertLessEqual(len(answer.get("status_label", "")), 24, answer)
        self.assertLessEqual(answer.get("updated", 0), time.time() + 1, answer)


class EveryOne(Service):
    def test_each_loads_and_answers_its_card_before_it_has_any_data(self):
        for pid in PLUGINS:
            with self.subTest(pid):
                p = self.load(pid, starboard=lambda path: {}, jellyfin=lambda path: [],
                              fetch=lambda *a, **k: {})
                self.assertIn("/card", p.routes)
                self.assertBand(p.card())
                self.assertEqual(json.loads(json.dumps(p.card())), p.card())  # plain JSON, as Starboard needs

    def test_the_background_jobs_are_the_ones_that_gather_data(self):
        jobs = {pid: [j.__name__ for _s, j in self.load(pid).jobs] for pid in PLUGINS}
        self.assertEqual(jobs["disk-forecast"], ["sample"])
        self.assertEqual(jobs["download-summary"], ["sample"])
        self.assertEqual(jobs["library-health"], ["check"])
        self.assertEqual(jobs["line-speed"], ["nightly"])
        self.assertEqual(jobs["most-watched"], ["count"])
        self.assertEqual(jobs["vpn-check"], ["check"])
        self.assertEqual(jobs["watching-now"], [])
        self.assertEqual(jobs["dns-blocking"], [])


class DiskForecast(Service):
    def test_a_forecast_needs_two_days_and_says_so(self):
        p = self.load("disk-forecast")
        self.assertBand(p.card(), "waiting")
        self.assertIn("two days", p.card()["text"])

    def test_it_says_when_each_disk_fills_and_warns_when_it_is_soon(self):
        p = self.load("disk-forecast")
        p.sb.keep("history", {"media": {"2026-11-01": [100.0, 1000.0], "2026-11-11": [200.0, 1000.0]},
                              "idle": {"2026-11-01": [100.0, 1000.0], "2026-11-11": [100.0, 1000.0]}})
        card = p.card()
        self.assertIn("media: full in about 80 days", card["text"])
        self.assertIn("idle: 10% full, not growing", card["text"])
        self.assertBand(card, "ok")
        p.sb.keep("history", {"media": {"2026-11-01": [100.0, 1000.0], "2026-11-11": [600.0, 1000.0]}})
        self.assertBand(p.card(), "problem")  # 8 days left

    def test_sampling_keeps_the_latest_use_of_each_disk(self):
        p = self.load("disk-forecast", starboard=lambda path: {"disks": [{"label": "media", "used": 5, "total": 10}, {"label": "empty"}]})
        p.app.sample()
        self.assertEqual(list(p.sb.remember("history")), ["media"])


class AdBlocking(Service):
    def test_it_asks_for_an_address_first(self):
        self.assertBand(self.load("dns-blocking").card(), "needs_setup")

    def test_adguard_home(self):
        seen = []
        def fetch(url, headers=None, **kw):
            seen.append((url, headers))
            return {"num_blocked_filtering": 25, "num_dns_queries": 100}
        p = self.load("dns-blocking", {"address": "http://dns.lan/", "kind": "AdGuard Home", "username": "u", "password": "p"}, fetch=fetch)
        card = p.card()
        self.assertEqual((card["value"], card["note"]), (25, "25% of 100 lookups"))
        self.assertBand(card, "protected")
        self.assertEqual(seen[0][0], "http://dns.lan/control/stats")
        self.assertTrue(seen[0][1]["Authorization"].startswith("Basic "))

    def test_pi_hole_signs_out_even_when_the_question_fails(self):
        calls = []
        def fetch(url, headers=None, data=None, method=None, **kw):
            calls.append((method or ("POST" if data else "GET"), url.rsplit("/api", 1)[1]))
            if url.endswith("/api/auth") and data is not None:
                return {"session": {"sid": "abc"}}
            if url.endswith("/summary"):
                raise OSError("down")
            return {}
        p = self.load("dns-blocking", {"address": "http://pi.hole", "password": "p"}, fetch=fetch)
        with self.assertRaises(OSError):
            p.card()
        self.assertEqual(calls[-1], ("DELETE", "/auth"))


class DownloadSummary(Service):
    def test_it_counts_only_what_arrived_since_the_last_look(self):
        queue = {"items": [{"client": "q", "id": "1", "size": 1000, "progress": 0.5}]}
        p = self.load("download-summary", starboard=lambda path: queue)
        p.app.sample()
        queue["items"][0]["progress"] = 0.75
        p.app.sample()
        self.assertEqual(p.card()["value"], 250)
        self.assertBand(p.card(), "ok")

    def test_a_percentage_over_one_is_a_percentage(self):
        p = self.load("download-summary", starboard=lambda path: {"items": [{"id": "1", "size": 1000, "progress": 50}]})
        p.app.sample()
        p.app.sample()
        self.assertEqual(p.card()["value"], 0)  # the first look sets the baseline


class HomeAssistant(Service):
    def test_it_asks_for_the_address_token_and_what_to_show(self):
        self.assertBand(self.load("home-assistant", {"address": "http://ha"}).card(), "needs_setup")

    def test_it_warns_when_a_chosen_thing_is_on(self):
        states = {"light.hall": {"state": "on", "attributes": {"friendly_name": "Hall"}},
                  "sensor.temp": {"state": "21", "attributes": {"unit_of_measurement": "°C"}}}
        p = self.load("home-assistant", {"address": "http://ha/", "token": "t", "entities": ["sensor.temp", "light.hall"]},
                      fetch=lambda url, headers=None, **kw: states[url.split("/api/states/")[1]])
        card = p.card()
        self.assertEqual(card["text"], "sensor.temp: 21 °C. Hall: on")
        self.assertBand(card, "warning")
        p.set({"address": "http://ha", "token": "t", "entities": ["sensor.temp"]})
        self.assertBand(p.card(), "ok")


class LibraryHealth(Service):
    def items(self, n):
        bad = {"Name": "Bare", "ImageTags": {}, "Overview": "", "ProductionYear": None}
        good = {"Name": "Fine", "ImageTags": {"Primary": "x"}, "Overview": "A film", "ProductionYear": 2020}
        return [dict(bad if i == 0 else good, Name=f"T{i}") for i in range(n)]

    def test_it_lists_what_is_missing_and_pages_through_a_large_library(self):
        items = self.items(1200)
        asked = []
        def jellyfin(path):
            start = int(path.split("StartIndex=")[1].split("&")[0])
            asked.append(start)
            return {"Items": items[start:start + 500], "TotalRecordCount": len(items)}
        p = self.load("library-health", jellyfin=jellyfin)
        self.assertEqual(p.app.check()["said"], "1 title to fix of 1,200")
        self.assertEqual(asked, [0, 500, 1000])
        card = p.card()
        self.assertEqual(card["items"], [{"title": "T0", "detail": "No poster, no description, no year"}])
        self.assertBand(card, "warning")
        self.assertEqual(p.card("/count")["value"], 1)

    def test_a_clean_library_says_so(self):
        p = self.load("library-health", jellyfin=lambda path: {"Items": self.items(3)[1:], "TotalRecordCount": 2})
        p.app.check()
        self.assertBand(p.card(), "ok")
        self.assertEqual(p.card()["items"][0]["title"], "Nothing to fix")


class LineSpeed(Service):
    def test_a_test_keeps_the_last_fourteen_results(self):
        p = self.load("line-speed", {"megabytes": 1}, fetch=lambda *a, **k: b"x" * 1_000_000)
        for _ in range(16):
            p.app.test()
        self.assertEqual(len(p.sb.remember("runs")), 14)
        card = p.card()
        self.assertEqual(card["label"], "Mbps")
        self.assertBand(card, "ok")
        self.assertLessEqual(len(p.card("/week")["items"]), 7)

    def test_before_the_first_test_it_says_when_the_next_one_is(self):
        p = self.load("line-speed", {"hour": 3})
        self.assertIn("03:00", p.card()["note"])
        self.assertBand(p.card(), "scheduled")
        self.assertBand(p.card("/week"), "scheduled")

    def test_it_tests_once_a_night_in_its_hour(self):
        p = self.load("line-speed", {"hour": time.localtime().tm_hour, "megabytes": 1}, fetch=lambda *a, **k: b"x" * 1_000_000)
        p.app.nightly()
        p.app.nightly()
        self.assertEqual(len(p.sb.remember("runs")), 1)
        p.set({"hour": (time.localtime().tm_hour + 5) % 24})
        p.sb.keep("runs", [])
        p.app.nightly()
        self.assertEqual(p.sb.remember("runs", []), [])


class MostWatched(Service):
    def test_it_ranks_by_people_then_plays_and_leaves_out_old_plays(self):
        now = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
        old = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 30 * 86400))
        plays = {"a": [{"Name": "Film", "UserData": {"LastPlayedDate": now}}, {"Name": "Film", "UserData": {"LastPlayedDate": now}},
                       {"Name": "E1", "SeriesName": "Show", "UserData": {"LastPlayedDate": now}},
                       {"Name": "Ancient", "UserData": {"LastPlayedDate": old}}],
                 "b": [{"Name": "E2", "SeriesName": "Show", "UserData": {"LastPlayedDate": now}}]}
        def jellyfin(path):
            if path == "/Users":
                return [{"Id": "a"}, {"Id": "b"}]
            return {"Items": plays[path.split("/")[2]]}
        p = self.load("most-watched", jellyfin=jellyfin)
        p.app.count()
        card = p.card()
        self.assertEqual([i["title"] for i in card["items"]], ["Show", "Film"])
        self.assertEqual(card["items"][0]["detail"], "2 people, 2 plays")
        self.assertEqual(card["items"][1]["detail"], "1 person, 2 plays")
        self.assertBand(card, "ok")

    def test_nothing_watched_is_idle(self):
        self.assertBand(self.load("most-watched").card(), "idle")


class VpnCheck(Service):
    def test_before_a_check_it_says_so(self):
        self.assertBand(self.load("vpn-check").card(), "waiting")

    def test_protected_unless_the_home_address_shows(self):
        p = self.load("vpn-check", {"home_address": "1.2.3.4"}, fetch=lambda *a, **k: {"ip": "9.9.9.9", "country": "NL", "city": "Amsterdam"})
        self.assertIn("9.9.9.9 in Amsterdam", p.app.check()["said"])
        self.assertBand(p.card(), "protected")
        p.set({"home_address": "9.9.9.9"})
        card = p.card()
        self.assertBand(card, "problem")
        self.assertIn("Downloads are not hidden", card["text"])

    def test_a_stale_check_warns(self):
        p = self.load("vpn-check", {"minutes": 1})
        p.sb.keep("last", {"ip": "9.9.9.9", "country": "NL", "city": "", "ms": 5, "at": time.time() - 600})
        self.assertBand(p.card(), "warning")


class WatchingNow(Service):
    def test_nobody_watching_is_idle(self):
        p = self.load("watching-now", jellyfin=lambda path: [{"UserName": "a"}])
        self.assertBand(p.card(), "idle")
        self.assertEqual(p.card()["items"][0]["title"], "Nobody is watching")

    def test_it_says_who_watches_what_and_how_far_through(self):
        sessions = [{"UserName": "Sam", "DeviceName": "TV", "PlayState": {"PositionTicks": 50, "IsPaused": True},
                     "NowPlayingItem": {"Name": "Pilot", "SeriesName": "Show", "ParentIndexNumber": 1, "IndexNumber": 2, "RunTimeTicks": 100}}]
        p = self.load("watching-now", jellyfin=lambda path: sessions)
        card = p.card()
        self.assertEqual(card["items"], [{"title": "Show: S01E02 Pilot", "detail": "Sam, TV, 50%, paused"}])
        self.assertBand(card, "running")


if __name__ == "__main__":
    unittest.main()
