"""Every plug-in's sbplugin.py is the shared one (or is allowed not to be), and Remote access and Picture shrinker use
what the newer copy gives them: the update steps and the card band (plug-in API 1.14)."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, load  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_sbplugin_sync as check  # noqa: E402


class Drift(unittest.TestCase):
    def test_no_copy_has_drifted(self):
        self.assertEqual(check.drifted(), ([], []))

    def test_a_drifted_copy_is_found_unless_allowed(self):
        with tempfile.TemporaryDirectory() as t:
            for name, text in (("_shared", "a"), ("one", "a"), ("two", "b")):
                os.makedirs(os.path.join(t, name))
                open(os.path.join(t, name, "sbplugin.py"), "w").write(text)
            self.assertEqual(check.drifted(t, {}), (["two"], []))
            self.assertEqual(check.drifted(t, {"two": "why"}), ([], []))
            self.assertEqual(check.drifted(t, {"one": "why", "two": "why"}), ([], ["one"]))


class RemoteAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["ALLOW_LOOPBACK"] = "1"
        cls.app = load("remote-access")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        os.environ.pop("ALLOW_LOOPBACK", None)

    def post(self, path, body=b"{}"):
        req = urllib.request.Request(self.base + path, data=body, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def test_update_steps_answer(self):
        self.assertTrue(self.post("/update/before")["ok"])
        self.assertTrue(sys.modules["sbplugin"].holding())
        out = self.post("/update/after", b'{"outcome": "rolled_back"}')
        self.assertTrue(out["ok"])
        self.assertIn("roll back", out["said"])
        self.assertFalse(sys.modules["sbplugin"].holding())

    def test_card_uses_the_band(self):
        for phase, status in (("off", "needs_setup"), ("starting", "waiting"), ("sign-in", "needs_setup"),
                              ("failed", "problem")):
            with self.app.lock:
                self.app.state.update(phase=phase, text="x", method="tailscale", changed=1700000000)
            card = self.app.card()
            self.assertEqual(card["status"], status, phase)
            self.assertEqual(card["updated"], 1700000000, phase)
            self.assertLessEqual(len(card.get("status_label", "")), 24)

    def test_card_without_a_change_time_has_no_updated(self):
        with self.app.lock:
            self.app.state.update(phase="off", text="", method="none", changed=None)
        self.assertNotIn("updated", self.app.card())


class PictureShrinker(unittest.TestCase):
    def test_socket_and_update_steps_are_there(self):
        sb = load("picture-shrinker")
        shared = sys.modules["sbplugin"]
        self.assertTrue(hasattr(shared, "_SocketConnection"))
        self.assertIn("API_SOCKET", dir(shared))
        self.assertTrue(shared.before_update({})["ok"])
        self.assertTrue(shared.holding())
        self.assertTrue(shared.after_update({})["ok"])
        self.assertIsNotNone(sb)


if __name__ == "__main__":
    unittest.main()
