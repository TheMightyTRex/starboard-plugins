"""Lingarr and Posterizarr (22 December 2026, issues #150 and #151): two app plug-ins with a helper in the official
Python image. Each helper runs against a stand-in for its app on this computer, and its answers pass Starboard's own
card and page checks when Starboard's source is here (STARBOARD_SRC).

David's answers (18 and 21 December 2026): Lingarr uses a translation engine on the server only, and no subtitle
text may leave it; Posterizarr covers every library and stays off until it is turned on."""
import base64
import json
import os
import re
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, manifest, starboard_cleaners  # noqa: E402
from test_app_helpers import load, write  # noqa: E402


class Stand(ThreadingHTTPServer):
    """A stand-in app: `routes` maps (method, path) to an answer or a function of the body; every call is recorded."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []
        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"

    def made(self, method, path):
        return [c["body"] for c in self.calls if c["method"] == method and c["path"] == path]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _any(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"null") if n else None
        self.server.calls.append({"method": self.command, "path": self.path, "body": body,
                                  "headers": {k.lower(): v for k, v in self.headers.items()}})
        answer = self.server.routes.get((self.command, self.path))
        if answer is None:
            self.send_response(404)
            self.end_headers()
            return
        out = answer(body) if callable(answer) else answer
        raw = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = do_PUT = do_DELETE = _any


def stop(stand, app):
    stand.shutdown()
    stand.server_close()
    app._tmp.cleanup()


class LingarrManifest(unittest.TestCase):
    def test_no_page_of_its_own_and_only_reelix_and_the_lan(self):
        m = manifest("lingarr")
        self.assertEqual(sorted(m["permissions"]), ["network:lan", "reelix:key"])
        self.assertFalse(any(c.get("publish") for c in m["containers"]), "no web page, so no service can be chosen there")
        main, app, engine = m["containers"]
        self.assertEqual(main.get("network", "default"), "default")
        self.assertEqual(app["user"], "media")
        self.assertEqual(sorted(v for v in app["volumes"] if v.startswith("media")), ["media/movies", "media/tv"])
        self.assertEqual([v for v in engine["volumes"] if v.startswith("media")], [], "the engine sees no media")
        self.assertIn("libretranslate", engine["image"])
        self.assertEqual(main["env"]["LINGARR_PASSWORD"], "{secret:web_password}")

    def test_the_languages_agree(self):
        m = manifest("lingarr")
        choices = [c["value"] for c in next(s for s in m["settings"] if s["key"] == "language")["choices"]]
        with open(os.path.join(ROOT, "lingarr", "engine-start.sh"), encoding="utf-8") as f:
            script = f.read()
        self.assertEqual(re.findall(r'"([a-z]{2})"', script.split("in (")[1].split(")")[0]), choices)
        with open(os.path.join(ROOT, "lingarr", "helper.py"), encoding="utf-8") as f:
            helper = f.read()
        self.assertEqual(re.findall(r'"([a-z]{2})": "', helper.split("LANGUAGES = {")[1].split("}")[0]), choices)
        self.assertEqual(m["containers"][2]["entrypoint"], ["bash", f"/home/libretranslate/.local/start-{m['version']}.sh"])


class Lingarr(unittest.TestCase):
    def setUp(self):
        self.settings = {"auth_enabled": "", "telemetry_enabled": "true"}
        self.services = [{"id": 1, "provider": "libretranslate", "name": "LibreTranslate"},
                         {"id": 2, "provider": "openai", "name": "OpenAI"}]
        self.service_settings = {"libretranslate_url": ""}
        self.onboarded = {"requiresOnboarding": True}
        movies = [{"id": i, "subtitles": [{"language": "en"}] + ([{"language": "fr"}] if i % 3 == 0 else [])} for i in range(1, 13)]

        def set_many(body):
            self.settings.update(body)
            return {}

        self.stand = Stand({
            ("GET", "/api/auth/authenticated"): lambda b: self.onboarded,
            ("POST", "/api/auth/onboarding"): lambda b: self.onboarded.update(requiresOnboarding=False) or {},
            ("POST", "/api/auth/signup"): {}, ("POST", "/api/auth/login"): {},
            ("POST", "/api/auth/apikey/generate"): {"apiKey": "lk-1"},
            ("POST", "/api/setting"): lambda b: set_many({b["key"]: b["value"]}),
            ("POST", "/api/setting/encrypted"): lambda b: set_many({b["key"]: "(kept)"}),
            ("POST", "/api/setting/multiple/set"): set_many,
            ("GET", "/api/translationservice"): lambda b: self.services,
            ("DELETE", "/api/translationservice/2"): lambda b: self.services.pop(1) and {},
            ("GET", "/api/translationservice/1/settings"): lambda b: self.service_settings,
            ("PUT", "/api/translationservice/1/settings"): lambda b: self.service_settings.update({b["key"]: b["value"]}) or {},
            ("GET", "/api/schedule/job/movie"): {}, ("GET", "/api/schedule/job/show"): {},
            ("GET", "/api/statistics/daily/7"): [{"translationCount": 2}, {"translationCount": 3}],
            ("GET", "/api/translationrequest/active"): [],
            ("GET", "/api/media/movies?pageSize=100&pageNumber=1"): {"items": movies},
            ("POST", "/api/translate/bulk"): {},
        })
        self.app = load("lingarr", {"LINGARR_URL": self.stand.url, "ENGINE_URL": "http://plugin-lingarr-engine:5000",
                                    "LINGARR_PASSWORD": "p" * 24})

    def tearDown(self):
        stop(self.stand, self.app)

    def test_first_round_signs_in_and_keeps_every_translation_on_the_server(self):
        write(self.app, "settings.json", {"language": "fr"})
        self.app.connect()
        self.assertEqual(self.stand.made("POST", "/api/auth/onboarding"), [{"enableUserAuth": "false"}])
        self.assertEqual(self.stand.made("POST", "/api/auth/signup"), [{"username": "starboard", "password": "p" * 24}])
        self.assertEqual(self.settings["auth_enabled"], "true")
        self.assertEqual(self.app._given()["api_key"], "lk-1")
        self.assertEqual([s["provider"] for s in self.services], ["libretranslate"], "a hosted service is removed")
        self.assertEqual(self.service_settings["libretranslate_url"], "http://plugin-lingarr-engine:5000")
        self.assertEqual(self.settings["telemetry_enabled"], "false")
        self.assertEqual(json.loads(self.settings["target_languages"]), [{"name": "French", "code": "fr"}])
        self.assertEqual(self.settings["automation_enabled"], "false", "off until the switch is on")
        first = next(i for i, c in enumerate(self.stand.calls) if c["path"] == "/api/auth/apikey/generate")
        later = self.stand.calls[first + 1:]
        self.assertTrue(all(c["headers"].get("x-api-key") == "lk-1" for c in later))
        self.assertEqual(self.app.STATE["label"], "No Reelix")

    def test_gives_reelix_once_and_counts_the_films_still_without_the_language(self):
        write(self.app, "settings.json", {"language": "fr", "automatic": True})
        write(self.app, "reelix.json", {"url": "http://host.docker.internal:7878/", "api_key": "rx"})
        self.app.connect()
        self.assertEqual(self.settings["radarr_url"], "http://host.docker.internal:7878/radarr")
        self.assertEqual(self.settings["sonarr_url"], "http://host.docker.internal:7878/sonarr")
        self.assertEqual(self.stand.made("POST", "/api/setting/encrypted"),
                         [{"key": "radarr_api_key", "value": "rx"}, {"key": "sonarr_api_key", "value": "rx"}])
        self.assertEqual(self.settings["automation_enabled"], "true")
        self.assertEqual(self.app.STATE["state"], "ok")
        card = self.app.card()
        self.assertEqual((card["value"], card["note"]), (5, "8 films still without French"))
        before = len(self.stand.calls)
        self.app.connect()
        self.assertEqual([c for c in self.stand.calls[before:] if c["method"] == "POST"], [], "nothing sent again")

    def test_translate_now_asks_for_ten_films(self):
        write(self.app, "settings.json", {"language": "fr"})
        self.app.connect()
        said = self.app.translate_now()["said"]
        bulk = self.stand.made("POST", "/api/translate/bulk")[0]
        self.assertEqual((len(bulk["mediaIds"]), bulk["targetLanguage"], bulk["mediaType"]), (8, "fr", "Movie"))
        self.assertEqual(said, "Asked Lingarr to translate 8 films into French")
        write(self.app, "settings.json", {})
        with self.assertRaises(ValueError):
            self.app.translate_now()

    def test_no_language_yet(self):
        write(self.app, "reelix.json", {"url": "http://rx:7878", "api_key": "rx"})
        self.app.connect()
        self.assertEqual(self.app.STATE["state"], "needs_setup")
        self.assertEqual(json.loads(self.settings["target_languages"]), [])

    def test_not_answering_yet(self):
        self.stand.shutdown()
        self.app.connect()
        self.assertEqual(self.app.STATE["label"], "Starting")

    def test_answers_pass_starboards_checks(self):
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not here (STARBOARD_SRC)")
        plugin_cards, _ = cleaners
        plugin_cards.clean("stat", self.app.card(), strict=True)
        write(self.app, "settings.json", {"language": "de"})
        write(self.app, "reelix.json", {"url": "http://rx:7878", "api_key": "rx"})
        self.app.connect()
        plugin_cards.clean("stat", self.app.card(), strict=True)
        plugin_cards.clean("stat", manifest("lingarr")["cards"][0]["example"], strict=True)


class PosterizarrManifest(unittest.TestCase):
    def test_off_by_default_every_library_and_no_telemetry(self):
        m = manifest("posterizarr")
        self.assertEqual(m["switch"], "enabled")
        self.assertIs(next(s for s in m["settings"] if s["key"] == "enabled")["default"], False)
        self.assertEqual(sorted(m["permissions"]), ["jellyfin:key", "network:lan", "network:port"])
        app = m["containers"][1]
        self.assertEqual([v for v in app["volumes"] if v.startswith("media")], [], "it sends artwork to Jellyfin, not into media")
        config = json.loads(app["files"]["config.json"])
        self.assertEqual(config["JellyfinPart"]["LibstoExclude"], [], "every library")
        self.assertEqual(config["PrerequisitePart"]["telemetry"], "false")
        self.assertEqual(config["WebUI"], {"basicAuthEnabled": "true", "basicAuthUsername": "starboard",
                                           "basicAuthPassword": "{secret:web_password}"})


class Posterizarr(unittest.TestCase):
    def setUp(self):
        self.config = {"basicAuthEnabled": "true", "UseJellyfin": "false", "PosterAddText": "true", "telemetry": "true"}
        self.sched = {"enabled": True}
        self.status = {"any_running": False}

        def save(body):
            self.config = body["config"]
            return {"success": True}

        self.stand = Stand({
            ("GET", "/api/config"): lambda b: {"success": True, "config": dict(self.config)},
            ("POST", "/api/config"): save,
            ("GET", "/api/scheduler/config"): lambda b: {"success": True, "config": dict(self.sched)},
            ("POST", "/api/scheduler/disable"): lambda b: self.sched.update(enabled=False) or {"success": True},
            ("GET", "/api/status"): lambda b: self.status,
            ("POST", "/api/run/normal"): {"success": True},
            ("GET", "/api/assets/stats"): {"stats": {"posters": 100, "backgrounds": 20, "seasons": 30, "titlecards": 50}},
            ("GET", "/api/assets/overview"): {"categories": {"missing_assets": {"count": 7}}},
            ("GET", "/api/runtime-history?limit=1"): {"history": [{"start_time": "2026-12-22T03:00:05"}]},
        })
        self.app = load("posterizarr", {"POSTERIZARR_URL": self.stand.url, "WEB_PASSWORD": "w" * 24,
                                        "JELLYFIN_URL": "http://host.docker.internal:8096", "JELLYFIN_KEY": "jk"})

    def tearDown(self):
        stop(self.stand, self.app)

    def test_off_runs_nothing_and_keeps_its_own_timer_off(self):
        self.app.connect()
        self.assertFalse(self.sched["enabled"])
        self.assertEqual(self.app.STATE["state"], "inactive")
        with self.assertRaises(ValueError):
            self.app.run()
        self.app.nightly()
        self.assertEqual(self.stand.made("POST", "/api/run/normal"), [])
        auth = base64.b64encode(("starboard:" + "w" * 24).encode()).decode()
        self.assertTrue(all(c["headers"].get("authorization") == "Basic " + auth for c in self.stand.calls))

    def test_gives_jellyfin_the_keys_and_the_look(self):
        write(self.app, "settings.json", {"tmdb_token": "tm", "style": "clean"})
        self.app.connect()
        c = self.config
        self.assertEqual((c["UseJellyfin"], c["JellyfinUrl"], c["JellyfinAPIKey"], c["tmdbtoken"]), ("true", "http://host.docker.internal:8096", "jk", "tm"))
        self.assertEqual((c["PosterAddText"], c["TitleCardAddBorder"], c["telemetry"]), ("false", "false", "false"))
        self.assertNotIn("FanartTvAPIKey", c, "an empty key leaves Posterizarr's own as it is")
        before = len(self.stand.made("POST", "/api/config"))
        self.app.connect()
        self.assertEqual(len(self.stand.made("POST", "/api/config")), before, "sent once")

    def test_on_runs_now_and_once_a_night(self):
        write(self.app, "settings.json", {"enabled": True, "tmdb_token": "tm", "hour": time.localtime().tm_hour})
        self.app.connect()
        self.assertEqual(len(self.stand.made("POST", "/api/run/normal")), 1, "the night's run, at this hour")
        self.app.nightly()
        self.assertEqual(len(self.stand.made("POST", "/api/run/normal")), 1, "once a night")
        self.assertEqual(self.app.run()["said"], "Posterizarr is making posters for every Jellyfin library")
        self.status["any_running"] = True
        self.assertEqual(self.app.run()["said"], "Posterizarr is already making posters")
        self.assertEqual(len(self.stand.made("POST", "/api/run/normal")), 2)

    def test_card(self):
        write(self.app, "settings.json", {"enabled": True, "tmdb_token": "tm", "hour": (time.localtime().tm_hour + 1) % 24})
        self.app.connect()
        card = self.app.card()
        self.assertEqual((card["value"], card["note"], card["status"]), (200, "7 items still without artwork", "ok"))
        write(self.app, "settings.json", {"enabled": True})
        self.app.connect()
        self.assertEqual(self.app.card()["status_label"], "Needs a TMDB token")

    def test_answers_pass_starboards_checks(self):
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not here (STARBOARD_SRC)")
        plugin_cards, plugin_custom = cleaners
        plugin_cards.clean("stat", self.app.card(), strict=True)
        self.app.connect()
        plugin_cards.clean("stat", self.app.card(), strict=True)
        page = plugin_custom.clean(self.app.sign_in())
        self.assertEqual(page["items"][1]["address"], "w" * 24)
        plugin_cards.clean("stat", manifest("posterizarr")["cards"][0]["example"], strict=True)


if __name__ == "__main__":
    unittest.main()
