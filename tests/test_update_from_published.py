"""Updates from the versions already published (9 December 2026, DASH-703), tried with Starboard's own update code: the
settings of an install on the published version go through the plug-in's migrations, as an update does, and the new
version must keep what the person had. The published manifests are cut down to their settings in tests/published/.
Notifications and Picture shrinker used to key their migration to the published version, so an install updating from it
never ran it; these tests fail again if a migration is not above the published version. Skipped without Starboard's source
(STARBOARD_SRC), like the other checks that use it."""
import copy
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, STARBOARD_SRC, load, manifest  # noqa: E402

HAVE_STARBOARD = os.path.isdir(os.path.join(STARBOARD_SRC, "starboard"))
PUBLISHED = {"notifications": "1.4.2", "picture-shrinker": "1.2.4", "library-cleanup": "1.0.5"}


def published(pid):
    with open(os.path.join(ROOT, "tests", "published", f"{pid}-{PUBLISHED[pid]}.json"), encoding="utf-8") as f:
        return json.load(f)


def updated_settings(pid, values, old=None):
    """The settings after Starboard's real update from `old` (default: the published manifest) to this tree's manifest."""
    sys.path.insert(0, STARBOARD_SRC)
    from starboard import plugin_life, plugins_admin as pa
    new = copy.deepcopy(manifest(pid))
    for c in new.get("containers") or []:  # Starboard installs only an image pinned by digest; this tree names the next tag until it is built
        c["image"] = re.sub(r"(@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)$", "@sha256:" + "a" * 64, c["image"])
    with tempfile.TemporaryDirectory() as data:
        where = pa.folder(data, pid)
        os.makedirs(where, mode=0o700, exist_ok=True)
        pa._write(os.path.join(where, "manifest.json"), old or published(pid))
        pa._write(os.path.join(where, "settings.json"), values)
        pa._write(os.path.join(where, "state.json"), {"state": "disabled"})
        meta = os.path.join(data, "jellyfin-metadata")  # a stand-in, so the test does not need Jellyfin installed here
        os.makedirs(meta, exist_ok=True)
        with mock.patch.object(pa, "jellyfin_metadata_dir", lambda _d: meta):
            plugin_life.update(data, pid, new, data)
        return pa._read(os.path.join(where, "settings.json"))


@unittest.skipUnless(HAVE_STARBOARD, "Starboard's source is not here (STARBOARD_SRC)")
class UpdateFromPublished(unittest.TestCase):
    def test_the_new_version_is_above_the_published_one(self):
        def key(v):
            return tuple(int(x) for x in v.split("."))
        for pid, was in PUBLISHED.items():
            self.assertGreater(key(manifest(pid)["version"]), key(was), pid)
            self.assertEqual(published(pid)["version"], was)

    def test_every_migration_runs_for_an_install_on_the_published_version(self):
        sys.path.insert(0, STARBOARD_SRC)
        from starboard import plugin_update
        for pid in ("notifications", "picture-shrinker"):
            new = manifest(pid)
            for step in new["update"]["migrations"]:
                if step["version"] == PUBLISHED[pid]:  # the published version is not "above" itself: this step would never run
                    self.fail(f"{pid}: a migration keyed to the published {PUBLISHED[pid]} never runs on an update from it")
            _, said = plugin_update.migrate(published(pid), new, {})
            self.assertTrue(said, f"{pid}: the update from {PUBLISHED[pid]} moves no setting")

    def test_notifications_keeps_the_switches_by_choosing_custom(self):
        after = updated_settings("notifications", {"send_requests": False, "send_weekly": True, "send_disk": False})
        self.assertEqual(after["what_to_send"], "custom")
        self.assertEqual((after["send_requests"], after["send_weekly"], after["send_disk"]), (False, True, False))

    def test_notifications_from_an_older_version_still_gets_custom(self):
        old = published("notifications")
        old["version"] = "1.2.5"
        self.assertEqual(updated_settings("notifications", {"send_failed": False}, old)["what_to_send"], "custom")

    def test_a_person_who_chose_a_preset_keeps_it_on_the_next_update(self):
        new = copy.deepcopy(manifest("notifications"))
        old = copy.deepcopy(new)
        old["version"] = "1.5.0"
        new["version"] = "1.5.1"
        sys.path.insert(0, STARBOARD_SRC)
        from starboard import plugin_update
        values, said = plugin_update.migrate(old, new, {"what_to_send": "important"})
        self.assertEqual(values["what_to_send"], "important")
        self.assertEqual(said, [])

    def test_picture_shrinker_keeps_the_numbers_by_choosing_custom(self):
        after = updated_settings("picture-shrinker", {"poster_height": 1000, "quality": 60})
        self.assertEqual(after["size_preset"], "custom")
        self.assertEqual((after["poster_height"], after["quality"]), (1000, 60))

    def test_picture_shrinker_from_an_older_version_still_gets_custom(self):
        old = published("picture-shrinker")
        old["version"] = "1.2.0"
        self.assertEqual(updated_settings("picture-shrinker", {"poster_height": 1000}, old)["size_preset"], "custom")

    def test_the_updated_installs_behave_as_before(self):
        n = load("notifications", updated_settings("notifications", {"send_requests": False}))
        self.assertFalse(n.wants("send_requests"))
        self.assertTrue(n.wants("send_failed"))
        p = load("picture-shrinker", updated_settings("picture-shrinker", {"poster_height": 1000, "quality": 60}))
        self.assertEqual((p.sizes()[0], p.quality()), (1000, 60))


@unittest.skipUnless(HAVE_STARBOARD, "Starboard's source is not here (STARBOARD_SRC)")
class LibraryCleanupUpdate(unittest.TestCase):
    """Library clean-up 1.1.0: the daily move waits until Preview has been opened for the rules as they are. An install
    that has already moved items is exempt; one that has not is asked to open Preview first."""

    def test_the_update_keeps_the_switch_and_the_rules(self):
        after = updated_settings("library-cleanup", {"active": True, "unwatched": False, "watched": True})
        self.assertTrue(after["active"])
        self.assertFalse(after["unwatched"])

    def test_an_install_that_already_moved_items_carries_on(self):
        app = load("library-cleanup", updated_settings("library-cleanup", {"active": True}))
        app.keep("state", {"runs": [{"start": 1, "end": 2, "moved": 3, "size": 9, "failed": 0, "kept": 0, "stopped": "", "failures": []}]})
        self.assertTrue(app.reviewed())
        self.assertTrue(app.reviewed())  # asked twice: the rules it has now are recorded, and it stays so

    def test_an_install_that_never_moved_anything_is_asked_to_open_preview_first(self):
        app = load("library-cleanup", updated_settings("library-cleanup", {"active": True}))
        self.assertFalse(app.reviewed())
        self.assertIn("open Preview", app.job_move()["said"])

    def test_it_is_asked_again_after_a_rule_changes(self):
        app = load("library-cleanup", updated_settings("library-cleanup", {"active": True}))
        app.keep("state", {"runs": [{"start": 1, "end": 2, "moved": 1, "size": 1, "failed": 0, "kept": 0, "stopped": "", "failures": []}]})
        self.assertTrue(app.reviewed())  # exempt: the rules it has now are recorded as seen
        app._set(unwatched=False)
        self.assertFalse(app.reviewed())
        self.assertIn("open Preview", app.job_move()["said"])


if __name__ == "__main__":
    unittest.main()
