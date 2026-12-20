"""Jellystat plug-in 2.0.0 (DASH-870): Jellystat 2 is given Jellyfin and a first account once, and the old watch history
comes from the backup 1.1.7 made, once; nothing is deleted; a page and card Starboard accepts."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import load, starboard_cleaners  # noqa: E402


class Connect(unittest.TestCase):
    def setUp(self):
        self.app = load("jellystat")
        self.calls = []
        os.environ["JELLYSTAT_ADMIN_PASSWORD"] = "pw-for-tests"

    def fake(self, state):
        def fetch(url, headers=None, data=None, method=None, **kw):
            self.calls.append((url.split("8080")[-1], data, method))
            if url.endswith("/System/Info"):
                return {"state": state}
            if url.endswith("/auth/CreateUser") or url.endswith("/auth/Login"):
                return {"token": "t"}
            return {}
        return fetch

    def test_an_empty_jellystat_gets_jellyfin_and_its_first_account(self):
        with mock.patch.object(self.app.sb, "fetch", self.fake("Unconfigured")):
            self.app.connect()
        paths = [c[0] for c in self.calls]
        self.assertEqual(paths[1:3], ["/api/UpdateConfig", "/auth/CreateUser"])
        self.assertEqual(self.calls[1][1], {"URL": "http://jellyfin.invalid:8096", "APIKey": "jf-key"})
        self.assertEqual(self.calls[2][1], {"username": "admin", "password": "pw-for-tests"})
        self.assertTrue(self.app.sb.remember("connect")["ok"])

    def test_a_set_up_jellystat_is_left_alone(self):
        with mock.patch.object(self.app.sb, "fetch", self.fake("Configured")):
            self.app.connect()
        self.assertFalse([c for c in self.calls if c[2] == "POST"])
        self.assertTrue(self.app.sb.remember("connect")["ok"])

    def test_no_key_is_said_plainly(self):
        app = load("jellystat", jellyfin={"url": "", "api_key": ""})
        with mock.patch.object(app.sb, "fetch", lambda url, **kw: {"state": "Unconfigured"}):
            app.connect()
        self.assertIn("Settings, Apps", app.sb.remember("connect")["said"])
        self.assertEqual(app.status_card()["state"], "warning")


class OldHistory(unittest.TestCase):
    def setUp(self):
        self.app = load("jellystat")
        os.environ["JELLYSTAT_ADMIN_PASSWORD"] = "pw-for-tests"
        os.makedirs(self.app.BACKUP_DIR)
        self.path = os.path.join(self.app.BACKUP_DIR, "jellystat-1-20261220_081556.jsonl")
        with open(self.path, "wb") as f:
            f.write(b'{"type":"table","table":"jf_libraries"}\n')
        self.calls = []

    def fetch(self, url, headers=None, data=None, method=None, **kw):
        self.calls.append((url.split("8080")[-1], method, data if isinstance(data, bytes) else None))
        return {"token": "t"} if url.endswith("/auth/Login") else b""

    def test_the_backup_is_uploaded_and_restored_once_and_kept(self):
        with mock.patch.object(self.app.sb, "fetch", self.fetch):
            self.app.bring_in_history()
            self.app.bring_in_history()
        paths = [c[0] for c in self.calls]
        self.assertEqual(paths, ["/auth/Login", "/Tasks/UploadBackup", "/Tasks/RestoreTask?FileName=jellystat-1-20261220_081556.jsonl"])
        self.assertIn(b'filename="jellystat-1-20261220_081556.jsonl"', self.calls[1][2])
        self.assertIn(b"jf_libraries", self.calls[1][2])
        self.assertTrue(os.path.exists(self.path))  # nothing is deleted
        self.assertIn("Started bringing in", self.app.sb.remember("history")["said"])

    def test_no_backup_says_so_and_changes_nothing(self):
        os.remove(self.path)
        with mock.patch.object(self.app.sb, "fetch", self.fetch):
            self.app.bring_in_history()
        self.assertEqual(self.calls, [])
        self.assertIn("No backup of the old Jellystat", self.app.screen()["items"][1]["detail"])

    def test_the_page_names_the_sign_in_and_the_card_and_page_pass_starboards_checks(self):
        os.environ["JELLYSTAT_ADMIN_PASSWORD"] = "pw-for-tests"
        self.assertIn("pw-for-tests", self.app.screen()["items"][0]["detail"])
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not here")
        cards, custom = cleaners
        screen = custom.clean(self.app.screen())
        self.assertEqual(screen["items"][0]["title"], "Sign in to Jellystat")
        self.assertEqual(cards.clean("status", self.app.status_card())["state"], "warning")


if __name__ == "__main__":
    unittest.main()
