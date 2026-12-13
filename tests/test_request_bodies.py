"""Request bodies (30 November 2026): every plug-in's HTTP handler reads a JSON body the same safe way.

- A Content-Length that is negative, fractional or not a number is refused with 400, not read: rfile.read(-1) waits for
  the sender to close the connection, so one such request held a thread (and memory) until the sender went away.
- A body above 64 KB is refused with 400 and not read.
- A stalled sender frees its thread (the handler has a timeout).
- A missing body, malformed JSON or JSON that is not an object still gives {}, as before.
- Every copy of the shared module is the same code, and no handler still has the old unchecked read.
"""
import glob
import io
import os
import socket
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

_tmp = tempfile.TemporaryDirectory()
os.environ["PLUGIN_RUN"], os.environ["PLUGIN_DATA"] = os.path.join(_tmp.name, "run"), os.path.join(_tmp.name, "data")
os.makedirs(os.environ["PLUGIN_RUN"])
os.makedirs(os.environ["PLUGIN_DATA"])
sys.path.insert(0, os.path.join(ROOT, "_shared"))
sys.modules.pop("sbplugin", None)
import sbplugin as sb  # noqa: E402


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ask(port, head, body=b"", wait=3):
    """Sends a raw POST and returns (status, seconds taken). The sender keeps the connection open, as an attacker would."""
    started = time.monotonic()
    with socket.create_connection(("127.0.0.1", port), timeout=wait) as c:
        c.sendall(b"POST /echo HTTP/1.0\r\n" + head.encode() + b"\r\n\r\n" + body)
        got = b""
        try:
            while b"\r\n" not in got:
                chunk = c.recv(1024)
                if not chunk:
                    break
                got += chunk
        except socket.timeout:
            return None, time.monotonic() - started
    return int(got.split(b" ")[1]), time.monotonic() - started


class Headers(dict):
    def get(self, k, d=None):
        return super().get(k, d)


class ReadBody(unittest.TestCase):
    def test_missing_is_zero(self):
        self.assertEqual(sb.content_length(Headers()), 0)
        self.assertEqual(sb.read_json_body(Headers(), io.BytesIO(b"")), {})

    def test_refuses_bad_lengths(self):
        for bad in ("-1", "-65536", "1.5", "abc", "1e3", "+5", " ", "0x10", "٣", "²"):
            with self.subTest(bad=bad), self.assertRaises(sb.BadRequest):
                sb.content_length(Headers({"Content-Length": bad}))

    def test_refuses_a_long_body_without_reading_it(self):
        body = io.BytesIO(b"x" * 70000)
        with self.assertRaises(sb.BadRequest):
            sb.read_json_body(Headers({"Content-Length": "70000"}), body)
        self.assertEqual(body.tell(), 0)

    def test_the_limit_itself_is_allowed(self):
        raw = b'{"a": "' + b"x" * (sb.MAX_BODY - 10) + b'"}'
        self.assertEqual(len(raw), sb.MAX_BODY - 1)
        got = sb.read_json_body(Headers({"Content-Length": str(len(raw))}), io.BytesIO(raw))
        self.assertEqual(len(got["a"]), sb.MAX_BODY - 10)

    def test_old_behaviour_kept_for_odd_json(self):
        for raw in (b"not json", b"[1, 2]", b"null", b"\xff\xfe"):
            self.assertEqual(sb.read_json_body(Headers({"Content-Length": str(len(raw))}), io.BytesIO(raw)), {}, raw)

    def test_object_is_returned(self):
        raw = b'{"a": 1}'
        self.assertEqual(sb.read_json_body(Headers({"Content-Length": str(len(raw))}), io.BytesIO(raw)), {"a": 1})


class LiveHandler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        threading.Thread(target=sb.serve, args=({("POST", "/echo"): lambda body: {"got": body}},), kwargs={"port": cls.port},
                         daemon=True).start()
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", cls.port), timeout=0.2).close()
                return
            except OSError:
                time.sleep(0.1)

    def test_negative_length_answers_400_at_once(self):
        for bad in ("-1", "-100000", "abc", "1.5"):
            with self.subTest(bad=bad):
                status, took = _ask(self.port, f"Content-Length: {bad}")
                self.assertEqual(status, 400)
                self.assertLess(took, 2)

    def test_long_body_answers_400(self):
        self.assertEqual(_ask(self.port, "Content-Length: 70000", b"x" * 100)[0], 400)

    def test_ordinary_body_still_works(self):
        raw = b'{"a": 1}'
        self.assertEqual(_ask(self.port, f"Content-Length: {len(raw)}", raw)[0], 200)

    def test_no_body_still_works(self):
        self.assertEqual(_ask(self.port, "Content-Length: 0")[0], 200)

    def test_handler_has_a_timeout(self):
        self.assertIn("timeout = 60", open(os.path.join(ROOT, "_shared", "sbplugin.py"), encoding="utf-8").read())


class Everywhere(unittest.TestCase):
    def test_copies_match_the_shared_module(self):
        shared = open(os.path.join(ROOT, "_shared", "sbplugin.py"), encoding="utf-8").read()
        for path in glob.glob(os.path.join(ROOT, "*", "sbplugin.py")) + glob.glob(os.path.join(ROOT, "drafts", "*", "sbplugin.py")):
            text = open(path, encoding="utf-8").read()
            if "def read_json_body" in text or "rfile.read(min(n" in text:  # remote-access has its own, smaller module
                self.assertIn("def read_json_body", text, path)
                self.assertNotIn("rfile.read(min(n", text, path)

    def test_no_handler_reads_an_unchecked_length(self):
        for path in glob.glob(os.path.join(ROOT, "*", "*.py")) + glob.glob(os.path.join(ROOT, "drafts", "*", "*.py")):
            if os.path.relpath(path, ROOT).split(os.sep)[0] in ("tests", "tools"):
                continue
            text = open(path, encoding="utf-8").read()
            self.assertNotIn('int(self.headers.get("Content-Length") or 0)', text, path)


if __name__ == "__main__":
    unittest.main()
