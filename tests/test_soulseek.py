"""Soulseek plug-in (DASH-785): the manifest keeps to the plan (your own account typed in, nothing shared by default, inside
the VPN, slskd pinned, nothing pushed on a merge); the helper turns the settings into slskd's YAML, sends it only when it
changed, keeps the password out of everything it writes, and answers a card and a screen Starboard accepts. Only example
names and passwords are used here: no real Soulseek account, no network."""
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, load, pinned_or_next, starboard_cleaners  # noqa: E402

PASSWORD = "example-pass-123"
NAME = "example_user"
GOOD = {"acknowledged": True, "soulseek_username": NAME, "soulseek_password": PASSWORD}


def manifest():
    with open(os.path.join(ROOT, "soulseek", "starboard-plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def helper(values=None):
    tmp = tempfile.mkdtemp()
    os.environ["DOWNLOADS_DIR"] = os.path.join(tmp, "music", "slskd")
    os.environ["SLSKD_WEB_PASSWORD"] = "web-secret-for-tests-only-0123456789abcdef"
    os.environ["SLSKD_API_KEY_VALUE"] = "api-key-for-tests-only-0123456789abcdef-xyz"
    return load("soulseek", values)


class Plan(unittest.TestCase):
    def setUp(self):
        self.m = manifest()
        self.by = {c["name"]: c for c in self.m["containers"]}

    def test_slskd_is_pinned_and_the_helper_is_pinned_or_its_next_tag(self):
        self.assertRegex(self.by["app"]["image"], r"^docker\.io/slskd/slskd@sha256:[0-9a-f]{64}$")
        self.assertTrue(pinned_or_next(self.by["main"]["image"]))

    def test_both_run_inside_the_vpn_as_the_media_owner_and_only_slskd_is_published(self):
        for c in self.by.values():
            self.assertEqual(c["network"], "vpn")
            self.assertEqual(c["user"], "media")
        self.assertTrue(self.by["app"]["publish"])
        self.assertNotIn("publish", self.by["main"])
        self.assertEqual(self.by["app"]["port"], 5030)
        self.assertEqual(self.m["containers"][0]["name"], "main")  # Starboard calls the first one

    def test_data_is_on_starboards_disk_and_downloads_go_under_media_music(self):
        self.assertIn("data:/app", self.by["app"]["volumes"])
        self.assertIn("media/music", self.by["app"]["volumes"])
        self.assertEqual(self.by["main"]["env"]["DOWNLOADS_DIR"], "/media/music/slskd")
        self.assertEqual(self.by["app"]["tmpfs"], ["/run"])  # the one place the .NET bundle may unpack and run
        self.assertTrue(self.by["app"]["env"]["DOTNET_BUNDLE_EXTRACT_BASE_DIR"].startswith("/run/"))

    def test_the_account_is_typed_in_and_never_in_the_manifest(self):
        text = json.dumps(self.m)
        self.assertNotRegex(text, r"SLSKD_SLSK_(USERNAME|PASSWORD)")
        s = {x["key"]: x for x in self.m["settings"]}
        self.assertEqual(s["soulseek_password"]["type"], "secret")
        self.assertTrue(s["soulseek_username"]["required"] and s["soulseek_password"]["required"])
        self.assertNotIn("default", s["soulseek_password"])
        self.assertNotIn("default", s["soulseek_username"])
        for hole in re.findall(r"\{secret:([a-z_]+)\}", text):
            self.assertIn(hole, {"web_password", "api_key", "jwt_key"})

    def test_it_shares_nothing_and_signs_nothing_in_until_told(self):
        s = {x["key"]: x for x in self.m["settings"]}
        self.assertEqual(s["share_mode"]["default"], "none")
        self.assertIs(s["acknowledged"]["default"], False)
        self.assertIn("p2p", self.m["notices"])

    def test_the_api_key_is_read_only_and_for_the_home_network_only(self):
        key = self.by["app"]["env"]["SLSKD_API_KEY"]
        self.assertTrue(key.startswith("role=ReadOnly;cidr="))
        self.assertNotIn("0.0.0.0/0", key)

    def test_starboard_accepts_the_manifest_and_its_compose(self):
        src = os.environ.get("STARBOARD_SRC", os.path.expanduser("~/src/starboard"))
        if not os.path.isdir(os.path.join(src, "starboard")):
            self.skipTest("Starboard's source is not on this computer")
        sys.path.insert(0, src)
        from starboard import plugins
        if not plugins.API_VERSION.startswith("1.2"):
            self.skipTest("an old Starboard source")
        self.assertEqual(plugins.check(self.m, dev=True), [])
        text = plugins.compose(self.m, "/data/plugins/soulseek", "/media", extra={"secrets": {"web_password": "w" * 48, "api_key": "a" * 48, "jwt_key": "j" * 48}})
        self.assertEqual(text.count('network_mode: "container:gluetun"'), 2)
        self.assertIn("read_only: true", text)

    def test_the_image_is_not_built_or_pushed_by_a_merge(self):
        with open(os.path.join(ROOT, ".github", "workflows", "soulseek-image.yml"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("if: github.event_name == 'workflow_dispatch'", text)

    def test_no_password_is_kept_in_the_plug_in_folder(self):
        for dirpath, _d, files in os.walk(os.path.join(ROOT, "soulseek")):
            for name in files:
                if name.endswith((".py", ".json", ".md", ".svg", "Dockerfile")):
                    with open(os.path.join(dirpath, name), encoding="utf-8") as f:
                        self.assertNotIn(PASSWORD, f.read())


class Yaml(unittest.TestCase):
    def test_nothing_is_sent_until_the_account_and_the_tick_are_there(self):
        self.assertEqual(helper({}).wanted_yaml(), "")
        self.assertEqual(helper({**GOOD, "acknowledged": False}).wanted_yaml(), "")
        self.assertEqual(helper({"acknowledged": True, "soulseek_username": NAME}).wanted_yaml(), "")

    def test_the_settings_say_share_nothing_and_where_to_save(self):
        app = helper(GOOD)
        y = app.wanted_yaml()
        self.assertIn(f'username: "{NAME}"', y)
        self.assertIn("directories: []", y)
        self.assertIn(f'downloads: "{app.downloads()}"', y)
        self.assertIn("listen_port: 50300", y)

    def test_one_chosen_folder_is_shared_and_the_downloads_folder_never(self):
        app = helper({**GOOD, "share_mode": "folder", "share_folder": "media/music/Shared"})
        self.assertEqual(app.share_directories(), ["/media/music/Shared", "!" + app.downloads()])
        self.assertIn('- "/media/music/Shared"', app.wanted_yaml())

    def test_a_folder_outside_media_music_or_with_dots_is_not_shared(self):
        for bad in ("media/films", "media/music/../films", "/etc", "", "media/musicians"):
            app = helper({**GOOD, "share_mode": "folder", "share_folder": bad})
            self.assertEqual(app.share_directories(), [], bad)
        app = helper({**GOOD, "share_mode": "none", "share_folder": "media/music/Shared"})
        self.assertEqual(app.share_directories(), [])

    def test_up_to_three_folders_are_shared_once_each(self):
        app = helper({**GOOD, "share_mode": "folder", "share_folder": "media/music/A", "share_folder_2": "media/music/B",
                      "share_folder_3": "media/music/A"})
        self.assertEqual(app.share_directories(), ["/media/music/A", "/media/music/B", "!" + app.downloads()])
        app = helper({**GOOD, "share_mode": "folder", "share_folder_2": "/etc", "share_folder_3": "media/music/C"})
        self.assertEqual(app.share_directories(), ["/media/music/C", "!" + app.downloads()])

    def test_speed_limits_and_slots_go_under_transfers_and_no_limit_is_left_out(self):
        y = helper(GOOD).wanted_yaml()
        self.assertIn("transfers:\n  upload:\n    slots: 10\n", y)
        self.assertNotIn("speed_limit", y)
        y = helper({**GOOD, "upload_limit": 500, "download_limit": 2000, "upload_slots": 3}).wanted_yaml()
        self.assertIn("transfers:\n  upload:\n    slots: 3\n    speed_limit: 500\n  download:\n    speed_limit: 2000\n", y)
        y = helper({**GOOD, "upload_limit": "lots", "upload_slots": 5000}).wanted_yaml()
        self.assertIn("slots: 100", y)
        self.assertIn("slots: 1\n", helper({**GOOD, "upload_slots": "many"}).wanted_yaml())
        self.assertNotIn("speed_limit", y)

    def test_the_downloads_folder_may_be_chosen_inside_media_music_only(self):
        app = helper({**GOOD, "download_folder": "media/music/Soulseek"})
        self.assertEqual(app.downloads(), "/media/music/Soulseek")
        for other in ("media/music", "media/films", "media/music/../x", ""):
            app = helper({**GOOD, "download_folder": other})
            self.assertEqual(app.downloads(), app.DEFAULT_DOWNLOADS, other)

    def test_odd_passwords_stay_one_value(self):
        for pw in ('a"b\\c', "it's: {x} # y\n", "ünï-çödé"):
            app = helper({**GOOD, "soulseek_password": pw})
            line = [x for x in app.wanted_yaml().split("\n") if x.strip().startswith("password:")][0]
            self.assertEqual(json.loads(line.split(":", 1)[1].strip()), pw)


class Sending(unittest.TestCase):
    def setUp(self):
        self.app = helper(GOOD)
        self.calls = []

        def fetch(url, headers=None, data=None, method=None, **kw):
            self.calls.append((url, method, data, headers))
            if url.endswith("/api/v0/session"):
                return {"token": "tok"}
            return None
        self.fetch = fetch

    def test_sends_once_then_only_when_it_changed(self):
        with mock.patch.object(self.app.sb, "fetch", self.fetch):
            self.assertEqual(self.app.sync(), "Settings sent to slskd")
            self.assertEqual(self.app.sync(), "Already applied")
            self.app._set(share_mode="folder", share_folder="media/music/Shared")
            self.assertEqual(self.app.sync(), "Settings sent to slskd")
            self.assertEqual(self.app.sync(force=True), "Settings sent to slskd")
        puts = [c for c in self.calls if c[1] == "PUT"]
        self.assertEqual(len(puts), 3)
        self.assertTrue(puts[0][0].endswith("/api/v0/options/yaml"))
        self.assertIn(f'username: "{NAME}"', json.loads(puts[0][2]))
        self.assertEqual(puts[0][3]["Authorization"], "Bearer tok")
        self.assertTrue(os.path.isdir(self.app.downloads()))

    def test_the_password_is_not_kept_here(self):
        with mock.patch.object(self.app.sb, "fetch", self.fetch):
            self.app.sync()
        for dirpath, _d, files in os.walk(self.app._data):
            for name in files:
                with open(os.path.join(dirpath, name), encoding="utf-8") as f:
                    self.assertNotIn(PASSWORD, f.read())

    def test_a_token_that_ran_out_signs_in_once_more(self):
        state = {"n": 0}

        def fetch(url, headers=None, data=None, method=None, **kw):
            if url.endswith("/api/v0/session"):
                return {"token": "t%d" % state["n"]}
            state["n"] += 1
            if state["n"] == 1:
                raise urllib.error.HTTPError(url, 401, "no", {}, None)
            return {}
        with mock.patch.object(self.app.sb, "fetch", fetch):
            self.assertEqual(self.app.sync(), "Settings sent to slskd")

    def test_errors_never_carry_a_secret(self):
        e = RuntimeError(f"failed with {PASSWORD} and {os.environ['SLSKD_WEB_PASSWORD']} and {os.environ['SLSKD_API_KEY_VALUE']}")
        out = self.app.clean(e)
        for secret in (PASSWORD, os.environ["SLSKD_WEB_PASSWORD"], os.environ["SLSKD_API_KEY_VALUE"]):
            self.assertNotIn(secret, out)

    def test_scan_again_asks_slskd_only_when_something_is_shared(self):
        seen = []

        def fetch(url, headers=None, data=None, method=None, **kw):
            seen.append((method, url.rsplit("/api/v0", 1)[-1]))
            return {"token": "t"} if url.endswith("/session") else {}
        with mock.patch.object(self.app.sb, "fetch", fetch):
            self.assertIn("Nothing is shared", self.app.rescan()["said"])
            self.assertEqual(seen, [])
        shared = helper({**GOOD, "share_mode": "folder", "share_folder": "media/music/A"})
        with mock.patch.object(shared.sb, "fetch", fetch):
            self.assertIn("scanning", shared.rescan()["said"])
        self.assertIn(("PUT", "/shares"), seen)

    def test_apply_says_plainly_when_slskd_is_not_there(self):
        def fetch(url, **kw):
            raise urllib.error.URLError("refused")
        with mock.patch.object(self.app.sb, "fetch", fetch):
            with self.assertRaises(ValueError) as cm:
                self.app.apply({})
        self.assertIn("not answering", str(cm.exception))


class Card(unittest.TestCase):
    def answer(self, app, application=None, up=True):
        def fetch(url, headers=None, data=None, method=None, **kw):
            if url.endswith("/health"):
                if not up:
                    raise urllib.error.URLError("down")
                return b"Healthy"
            if url.endswith("/api/v0/session"):
                return {"token": "t"}
            if url.endswith("/api/v0/application"):
                return application
            if url.endswith("/transfers/downloads"):
                return [{"directories": [{"files": [{"state": "InProgress"}, {"state": "Completed, Succeeded"}]}]}]
            return []
        with mock.patch.object(app.sb, "fetch", fetch):
            return app.status()

    def test_needs_setup_until_the_account_and_tick_are_there(self):
        a = helper({})
        self.assertEqual(a.status()["status"], "needs_setup")

    def test_starting_signed_in_and_not_signed_in(self):
        a = helper(GOOD)
        self.assertEqual(self.answer(a, up=False)["status"], "waiting")
        signed = {"server": {"isLoggedIn": True, "state": "Connected, LoggedIn"}, "user": {"username": NAME}}
        out = self.answer(a, signed)
        self.assertEqual(out["status"], "working")
        self.assertIn(f"Signed in as {NAME}. 1 download, 0 uploads.", out["text"])
        out = self.answer(a, {"server": {"isLoggedIn": False, "state": "Disconnected"}})
        self.assertEqual(out["status"], "warning")
        self.assertNotIn(PASSWORD, json.dumps(out))

    def test_the_reelix_screen_has_the_key_and_folders_and_never_the_password(self):
        a = helper(GOOD)
        text = json.dumps(a.reelix_screen())
        self.assertIn(os.environ["SLSKD_API_KEY_VALUE"], text)
        self.assertIn("5030", text)
        self.assertNotIn(PASSWORD, text)
        self.assertNotIn(os.environ["SLSKD_WEB_PASSWORD"], text)

    def test_starboard_accepts_the_card_and_the_screen(self):
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not on this computer")
        cards, custom = cleaners
        a = helper(GOOD)
        card = manifest()["cards"][0]
        out = cards.clean(card["type"], self.answer(a, {"server": {"isLoggedIn": True}, "user": {"username": NAME}}))
        self.assertEqual(out["state"], "ok")
        screen = custom.clean(a.reelix_screen())
        self.assertEqual(len(screen["items"]), 5)


if __name__ == "__main__":
    unittest.main()
