"""Audiobook server (22 December 2026, issue #288): an OPDS catalogue of the audiobooks folder, read only, with no
passwords yet (David, 18 December 2026: OPDS only first). The helper runs against a folder made here, and its card
and page pass Starboard's own checks when Starboard's source is here (STARBOARD_SRC)."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import manifest, starboard_cleaners  # noqa: E402
from test_app_helpers import load  # noqa: E402

ATOM = "{http://www.w3.org/2005/Atom}"


def make(root, rel, data=b"x" * 1000):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


class InTheManifest(unittest.TestCase):
    def test_reads_only_the_audiobooks_folder(self):
        m = manifest("audiobook-server")
        self.assertEqual(sorted(m["permissions"]), ["network:lan", "network:port"])
        (main,) = m["containers"]
        self.assertEqual([v for v in main["volumes"] if v.startswith("media")], ["media/audiobooks:ro"])
        self.assertNotIn("user", main, "runs as Starboard's plain user, not as the media folder's owner")
        self.assertTrue(main["image"].startswith("docker.io/library/python@sha256:"))
        self.assertEqual(main["command"], ["python3", f"/helper/app-{m['version']}.py"])
        self.assertLessEqual(len(main["files"][f"app-{m['version']}.py"]), 16384)
        self.assertEqual(m["resources"]["main"], {"memory": 64, "cpus": 0.25})

    def test_no_password_is_said_plainly(self):
        m = manifest("audiobook-server")
        self.assertIn("password", " ".join(m["changes"][0]["added"]))


class Catalogue(unittest.TestCase):
    def setUp(self):
        self.books = tempfile.TemporaryDirectory()
        b = self.books.name
        make(b, "Ann Leckie/Ancillary Justice [B00ABCDEFG]/Part 10.mp3")
        make(b, "Ann Leckie/Ancillary Justice [B00ABCDEFG]/Part 2.mp3")
        make(b, "Ann Leckie/Ancillary Justice [B00ABCDEFG]/cover.jpg", b"\xff\xd8pic")
        make(b, "Ann Leckie/Translation State.m4b", b"m" * 5000)
        make(b, "Iain Banks/Culture/2019 - Excession/Excession.m4b")
        make(b, "Iain Banks/Culture/2019 - Excession/metadata.json",
             json.dumps({"title": "Excession", "authors": ["Iain M. Banks"], "narrators": ["Peter Kenny"],
                         "series": ["Culture 5"], "description": "A <ship> & its mind"}).encode())
        make(b, ".holding/Hidden/Book/a.mp3")
        make(b, "Notes/readme.txt")
        self.app = load("audiobook-server", {"BOOKS": b})
        self.app.scan()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app._tmp.cleanup()
        self.books.cleanup()

    def get(self, path, headers=None):
        return urllib.request.urlopen(urllib.request.Request(self.url + path, headers=headers or {}), timeout=5)

    def test_folders_become_books(self):
        titles = {b["title"]: b for b in self.app.STATE["books"]}
        self.assertEqual(sorted(titles), ["Ancillary Justice", "Excession", "Translation State"])
        aj = titles["Ancillary Justice"]
        self.assertEqual([os.path.basename(p) for p in aj["files"]], ["Part 2.mp3", "Part 10.mp3"], "parts in natural order")
        self.assertTrue(aj["cover"].endswith("cover.jpg"))
        ex = titles["Excession"]
        self.assertEqual((ex["authors"], ex["narrators"], ex["series"]), (["Iain M. Banks"], ["Peter Kenny"], "Culture 5"))
        self.assertEqual(titles["Translation State"]["authors"], ["Ann Leckie"])

    def test_every_feed_is_atom_and_links_each_part(self):
        for path in ("/opds", "/opds/all", "/opds/new", "/opds/authors", "/opds/search?q=leckie+justice"):
            ET.fromstring(self.get(path).read())
        feed = ET.fromstring(self.get("/opds/search?q=leckie+justice").read())
        (entry,) = feed.findall(ATOM + "entry")
        acq = [link for link in entry.findall(ATOM + "link") if link.get("rel") == "http://opds-spec.org/acquisition/open-access"]
        self.assertEqual([link.get("title") for link in acq], ["Part 1 of 2", "Part 2 of 2"])
        self.assertEqual(acq[0].get("type"), "audio/mpeg")
        ex = ET.fromstring(self.get("/opds/search?q=excession").read()).find(ATOM + "entry")
        self.assertIn("A <ship> & its mind", ex.find(ATOM + "summary").text, "escaped in the XML, whole when read")
        authors = ET.fromstring(self.get("/opds/authors").read())
        hrefs = [e.find(ATOM + "link").get("href") for e in authors.findall(ATOM + "entry")]
        self.assertEqual(len(hrefs), 2)
        self.assertEqual(len(ET.fromstring(self.get(hrefs[0]).read()).findall(ATOM + "entry")), 2)

    def test_parts_and_covers_with_range(self):
        b = next(b for b in self.app.STATE["books"] if b["title"] == "Translation State")
        r = self.get(f"/file/{b['id']}/0", {"Range": "bytes=10-19"})
        self.assertEqual((r.status, r.headers["Content-Range"], len(r.read())), (206, "bytes 10-19/5000", 10))
        r = self.get(f"/file/{b['id']}/0", {"Range": "bytes=-100"})
        self.assertEqual(len(r.read()), 100)
        self.assertEqual(len(self.get(f"/file/{b['id']}/0").read()), 5000)
        aj = next(b for b in self.app.STATE["books"] if b["title"] == "Ancillary Justice")
        self.assertEqual(self.get(f"/cover/{aj['id']}").headers["Content-Type"], "image/jpeg")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get(f"/file/{b['id']}/0", {"Range": "bytes=6000-"})
        self.assertEqual(e.exception.code, 416)

    def test_nothing_outside_the_index_is_served(self):
        b = self.app.STATE["books"][0]
        for path in ("/file/../../etc/passwd", f"/file/{b['id']}/9", "/file/000000000000/0", "/cover/zzz",
                     "/opds/author/nobody", "/helper/app-0.1.0.py"):
            with self.assertRaises(urllib.error.HTTPError, msg=path) as e:
                self.get(path)
            self.assertEqual(e.exception.code, 404, path)

    def test_a_file_swapped_for_a_link_out_of_the_folder_is_refused(self):
        b = next(b for b in self.app.STATE["books"] if b["title"] == "Translation State")
        os.remove(b["files"][0])
        os.symlink("/etc/hostname", b["files"][0])
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get(f"/file/{b['id']}/0")
        self.assertEqual(e.exception.code, 404)

    def test_scan_now_is_at_most_once_a_minute_and_changes_nothing(self):
        before = sorted(os.walk(self.books.name))
        req = urllib.request.Request(self.url + "/scan", data=b"", method="POST")
        self.assertIn("Scanning", json.loads(urllib.request.urlopen(req).read())["said"])
        self.assertIn("less than a minute", json.loads(urllib.request.urlopen(req).read())["said"])
        self.assertEqual(sorted(os.walk(self.books.name)), before)

    def test_card_and_page_pass_starboards_checks(self):
        card = self.app.card()
        self.assertEqual((card["value"], card["status"]), (3, "ok"))
        self.assertEqual(card["note"], "3 books by 2 authors")
        page = self.app.address_page()
        self.assertTrue(page["items"][0]["address"].endswith("/opds"))
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not here (STARBOARD_SRC)")
        plugin_cards, plugin_custom = cleaners
        plugin_cards.clean("stat", card, strict=True)
        plugin_cards.clean("stat", manifest("audiobook-server")["cards"][0]["example"], strict=True)
        plugin_custom.clean(page)

    def test_no_folder_says_so(self):
        self.app.ROOT = os.path.join(self.books.name, "missing")
        self.app.scan()
        self.assertEqual((self.app.card()["status"], self.app.card()["status_label"]), ("warning", "No folder"))


if __name__ == "__main__":
    unittest.main()
