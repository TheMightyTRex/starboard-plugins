"""App plug-ins (DASH-411): Jellystat, Navidrome, Kavita, Calibre-Web, Wizarr, Maintainerr, Uptime Kuma, Seerr,
Tdarr, Themearr and Checkrr, each a whole app kept out of the main install. These check each one asks for the least it needs and passes
Starboard's own manifest check (plug-in API 1.13), and that its catalogue entry says what it costs at rest."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import as_published, pinned_or_next, ROOT, STARBOARD_SRC, manifest  # noqa: E402

APPS = ("jellystat", "navidrome", "kavita", "calibre-web", "wizarr", "maintainerr", "uptime-kuma", "seerr", "tdarr",
        "themearr", "checkrr")
# Each app's own folders: read only, except Tdarr, which converts films and series in place.
WRITES_MEDIA = {"tdarr": {"media/movies", "media/tv", "media/tdarr-cache"},  # tdarr-cache: its working copies (1.0.2)
                "themearr": {"media/movies"}}  # Themearr adds theme.mp3 to each film's folder (17 November 2026)
JELLYFIN_KEY = {"jellystat"}  # the only one Starboard hands Jellyfin's key to; the others are given it in their own page
REELIX_KEY = {"themearr"}  # Themearr reads the films from Reelix's Radarr API; Checkrr is given no Reelix (it only reports)


def checker():
    if not os.path.isdir(os.path.join(STARBOARD_SRC, "starboard")):
        return None
    sys.path.insert(0, STARBOARD_SRC)
    from starboard import plugins
    return plugins if plugins._range_ok(">=1.13") else None


class AppPlugins(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "catalogue.json"), encoding="utf-8") as f:
            self.catalogue = {e["id"]: e for e in json.load(f)["plugins"]}

    def test_each_passes_starboards_check(self):
        plugins = checker()
        if not plugins:
            self.skipTest("Starboard's source with plug-in API 1.13 is not here (STARBOARD_SRC)")
        for pid in APPS:
            # as published: every image pinned by digest, Jellystat's own helper included (14 November 2026)
            self.assertEqual(as_published(plugins.check(manifest(pid)), manifest(pid)), [], pid)

    def test_every_image_pinned_by_digest(self):
        for pid in APPS:
            for c in manifest(pid)["containers"]:
                self.assertTrue(pinned_or_next(c["image"]), f"{pid} {c['name']}: pinned, or our own image's next tag")

    def test_least_permissions(self):
        for pid in APPS:
            m = manifest(pid)
            perms = set(m["permissions"])
            # app:own (API 1.34, DASH-865): Starboard runs named tasks in the plug-in's own app with the key it keeps
            self.assertEqual(perms - {"network:lan", "network:port", "jellyfin:key", "reelix:key", "app:own"}, set(), pid)
            self.assertEqual("jellyfin:key" in perms, pid in JELLYFIN_KEY, pid)
            self.assertEqual("reelix:key" in perms, pid in REELIX_KEY, pid)
            vols = {v for c in m["containers"] for v in c.get("volumes") or []}
            self.assertNotIn("media:ro", vols, f"{pid} sees only its own media folders")
            writes = {v for v in vols if v.startswith("media/") and not v.endswith(":ro")}
            self.assertEqual(writes, WRITES_MEDIA.get(pid, set()), pid)
            for c in m["containers"]:
                self.assertNotEqual((c.get("user") or "10001:10001").split(":")[0], "0", pid)

    def test_one_web_page_each_and_the_database_stays_private(self):
        for pid in APPS:
            m = manifest(pid)
            pages = [c for c in m["containers"] if c.get("publish")]
            self.assertEqual(len(pages), 1, pid)
            self.assertEqual(pages[0]["network"], "lan", pid)
        db = next(c for c in manifest("jellystat")["containers"] if c["name"] == "db")
        self.assertEqual(db.get("network", "default"), "default")
        self.assertIn("{secret:db_password}", db["env"]["POSTGRES_PASSWORD"])

    def test_catalogue_entry_in_apps_you_can_add_with_rest_figures(self):
        for pid in APPS:
            e = self.catalogue.get(pid)
            self.assertIsNotNone(e, pid)
            self.assertEqual(e["kind"], "Apps you can add", pid)
            self.assertGreater(e["rest"]["memory_mb"], 0, pid)
            self.assertGreaterEqual(e["rest"]["cpu_percent"], 0, pid)
            self.assertEqual(sorted(e["permissions"]), sorted(manifest(pid)["permissions"]), pid)
            self.assertEqual(e["version"], manifest(pid)["version"], pid)

    def test_readme_says_who_it_is_for_and_what_removing_does(self):
        for pid in APPS:
            with open(os.path.join(ROOT, pid, "README.md"), encoding="utf-8") as f:
                text = f.read()
            for words in ("Who it is for", "At rest", "Removing it", "What it may do"):
                self.assertIn(words, text, pid)
            self.assertNotRegex(text, r"\b(can't|don't|won't|isn't|doesn't|it's)\b", pid)
            self.assertNotIn("—", text, pid)

    def test_seerr_says_reelix_has_requests(self):
        self.assertIn("Reelix already has requests", manifest("seerr")["description"])

    def test_tdarr_adopts_by_copying(self):
        a = manifest("tdarr")["adopt"]
        self.assertEqual((a["app"], a["into"], a["stop"]), ("tdarr", "server", True))
        self.assertEqual(set(a["copy"]), {"/app/server", "/app/configs", "/app/logs"})  # never the 51 GB cache


if __name__ == "__main__":
    unittest.main()
