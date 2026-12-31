"""Every starboard-plugin.json in the collection follows the same contract, without needing Starboard's own source
(its own check is in test_api_114 and test_app_plugins, and is skipped where Starboard is not on this computer): the
fields Starboard needs, a version that matches the newest entry in changes, unique setting keys, sensible defaults,
and the house writing rules for what people read (no em dashes, no contractions)."""
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
IDS = sorted(d for d in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, d, "starboard-plugin.json")))
REQUIRED = ("manifest_version", "id", "name", "version", "description", "author", "licence", "homepage", "support_url",
            "starboard_api", "permissions", "containers", "logo", "changes")
PERMISSIONS = {"alerts:send", "resources:more", "appearance:styles", "apps:read", "downloads:read", "handoff:receive", "jellyfin:key",
               "jellyfin:metadata", "library:holding", "media:read", "network:lan", "network:port", "network:vpn",
               "power:hold", "reelix:key", "system:read", "fetch",
               # API 1.33 and 1.34 (DASH-859, DASH-865): operations Starboard runs with the key it keeps
               "jellyfin:refresh", "jellyfin:read", "jellyfin:people", "jellyfin:manage", "reelix:read", "reelix:search", "app:own"}
SETTING_TYPES = {"folder", "switch", "custom", "number", "choice", "text", "secret", "list", "address", "schedule", "time"}  # time: API 1.24, first used by Convert
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
CONTRACTION = re.compile(r"\b(?:can't|won't|don't|doesn't|isn't|aren't|wasn't|weren't|hasn't|haven't|didn't|couldn't|shouldn't|"
                         r"wouldn't|it's|that's|there's|you're|you've|you'll|we're|they're|let's|i'm|i've)\b", re.I)


def load(pid):
    with open(os.path.join(ROOT, pid, "starboard-plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def words(m):
    """The text people read: names, descriptions, setting labels and hints, choices, and what each version changed."""
    out = [m["name"], m["description"]]
    for s in m.get("settings") or []:
        out += [s.get("label", ""), s.get("hint", ""), s.get("group", "")]
        out += [c if isinstance(c, str) else str(c.get("label", "")) for c in s.get("choices") or []]
    for c in m.get("changes") or []:
        for kind in ("added", "changed", "fixed", "removed"):
            out += c.get(kind) or []
    return [t for t in out if isinstance(t, str)]


class Contract(unittest.TestCase):
    def each(self):
        self.assertEqual(len(IDS), 47)  # 47 with Create your own radio station (31 December 2026)
        for pid in IDS:
            yield pid, load(pid)

    def test_the_required_fields_and_the_folder_name(self):
        for pid, m in self.each():
            with self.subTest(pid):
                self.assertEqual([k for k in REQUIRED if k not in m], [])
                self.assertEqual(m["id"], pid)
                self.assertEqual(m["manifest_version"], 1)
                self.assertTrue(m["name"].strip() and m["description"].strip())
                self.assertRegex(m["version"], SEMVER)
                self.assertTrue(m["homepage"].startswith("https://") and m["support_url"].startswith("https://"))

    def test_the_version_is_the_newest_change_and_the_history_is_in_order(self):
        for pid, m in self.each():
            with self.subTest(pid):
                versions = [c["version"] for c in m["changes"]]
                self.assertEqual(versions[0], m["version"])
                self.assertLessEqual(len(versions), 20, "Starboard's check allows one to 20 versions in changes")
                self.assertEqual(len(set(versions)), len(versions), "a version is listed twice")
                key = lambda v: tuple(int(x) for x in v.split("."))  # noqa: E731
                self.assertEqual(versions, sorted(versions, key=key, reverse=True), "newest first")
                for c in m["changes"]:
                    self.assertRegex(c["version"], SEMVER)
                    self.assertRegex(c.get("date", ""), r"^\d{4}-\d{2}-\d{2}$", f"{c['version']} needs a date")
                    self.assertTrue(any(c.get(k) for k in ("added", "changed", "fixed", "removed")), f"{c['version']} says nothing changed")

    def test_permissions_are_known_and_not_repeated(self):
        for pid, m in self.each():
            with self.subTest(pid):
                self.assertEqual(sorted(set(m["permissions"]) - PERMISSIONS), [])
                self.assertEqual(len(set(m["permissions"])), len(m["permissions"]))

    def test_the_files_a_plugin_ships_are_there(self):
        for pid, m in self.each():
            with self.subTest(pid):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, pid, m["logo"]["file"])))
                self.assertTrue(m["logo"].get("alt"))
                self.assertTrue(os.path.isfile(os.path.join(ROOT, pid, "README.md")))
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "help", "plugins", pid, "settings.md")), "its help page")

    def test_every_container_has_a_tag_or_a_digest(self):
        for pid, m in self.each():
            with self.subTest(pid):
                for c in m["containers"]:
                    self.assertRegex(c["image"], r"^[a-z0-9./_-]+(:[\w.-]+)?(@sha256:[0-9a-f]{64})?$")
                    self.assertTrue("@sha256:" in c["image"] or ":" in c["image"].rsplit("/", 1)[-1], "a tag or a digest")

    def test_settings_have_unique_keys_and_defaults_that_fit(self):
        for pid, m in self.each():
            with self.subTest(pid):
                keys = [s["key"] for s in m.get("settings") or []]
                self.assertEqual(len(set(keys)), len(keys), "a setting key is used twice")
                for s in m.get("settings") or []:
                    where = f"{pid}.{s['key']}"
                    self.assertIn(s["type"], SETTING_TYPES, where)
                    self.assertTrue(s.get("label", "").strip(), where)
                    if s["type"] == "secret":
                        self.assertFalse(s.get("default"), f"{where}: a secret has no default")
                    if s["type"] == "number" and "default" in s and "min" in s:
                        self.assertGreaterEqual(s["default"], s["min"], where)
                    if s["type"] == "number" and "default" in s and "max" in s:
                        self.assertLessEqual(s["default"], s["max"], where)
                    if s["type"] == "switch" and "default" in s:
                        self.assertIsInstance(s["default"], bool, where)
                    if s["type"] == "choice":
                        values = [c if isinstance(c, str) else c.get("value", c.get("label")) for c in s["choices"]]
                        self.assertTrue(values, where)
                        if "default" in s:
                            self.assertIn(s["default"], values, where)

    def test_cards_have_an_id_and_a_path(self):
        for pid, m in self.each():
            with self.subTest(pid):
                ids = [c["id"] for c in m.get("cards") or []]
                self.assertEqual(len(set(ids)), len(ids))
                for c in m.get("cards") or []:
                    self.assertTrue(c.get("path", "").startswith("/"), f"{pid} {c['id']}")

    def test_the_words_follow_the_house_rules(self):
        for pid, m in self.each():
            with self.subTest(pid):
                for t in words(m):
                    self.assertNotIn("—", t, f"em dash: {t}")
                    self.assertIsNone(CONTRACTION.search(t.replace("’", "'")), f"contraction: {t}")


if __name__ == "__main__":
    unittest.main()
