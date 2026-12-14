"""The studio's channel management (DASH-772) and adding a pack from a zip (DASH-773): add, rename, number, order, turn off and remove a
channel, choose what it shows, its own logo and colour, and the zip check, through the same API the studio uses."""
import io
import json
import os
import shutil
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import model  # noqa: E402
import pack  # noqa: E402
from test_tv_station_020 import App  # noqa: E402

SERIES = "0123456789abcdef0123456789abcdef"
FILM = "fedcba9876543210fedcba9876543210"


class Channels(App):
    def op(self, **body):
        return self.app.studio_op(body)

    def names(self):
        return [c["name"] for c in self.app.studio_get("model")["channels"]]

    def test_add_names_it_and_numbers_it_by_its_place(self):
        a = self.op(op="channel_add", name="  Drama  ")["id"]
        b = self.op(op="channel_add", name="Films")["id"]
        got = {c["id"]: c for c in self.app.studio_get("model")["channels"]}
        self.assertEqual((got[a]["name"], got[a]["number"], got[b]["number"]), ("Drama", 1, 2))
        self.assertTrue(got[a]["on"])
        self.assertEqual(got[a]["number_set"], 0)

    def test_add_needs_a_name_and_refuses_a_used_number(self):
        with self.assertRaisesRegex(model.ModelError, "Give the channel a name"):
            self.op(op="channel_add", name="  ")
        self.op(op="channel_add", name="One", number="7")
        with self.assertRaisesRegex(model.ModelError, "7 is already used by One"):
            self.op(op="channel_add", name="Two", number="7")
        for bad in ("0", "12345", "x", "1.5"):
            with self.assertRaisesRegex(model.ModelError, "whole number from 1 to 9999"):
                self.op(op="channel_add", name="Three", number=bad)
        self.assertEqual(self.names(), ["One"], "a refused add leaves nothing behind")

    def test_rename_number_on_and_colour_are_saved_and_read_back(self):
        cid = self.op(op="channel_add", name="Old")["id"]
        self.assertEqual(self.op(op="channel_set", id=cid, key="name", value=" New ")["name"], "New")
        r = self.op(op="channel_set", id=cid, key="number", value="42")
        self.assertEqual((r["number"], r["number_set"]), (42, 42))
        self.assertEqual(self.op(op="channel_set", id=cid, key="number", value="")["number_set"], 0)
        self.assertFalse(self.op(op="channel_set", id=cid, key="on", value=False)["on"])
        r = self.op(op="channel_set", id=cid, key="colour", value="0x2e7d32")
        self.assertEqual(r["colour_name"], "Green")
        for key, value in (("colour", "0x000000"), ("name", ""), ("nothing", 1)):
            with self.assertRaises(model.ModelError):
                self.op(op="channel_set", id=cid, key=key, value=value)
        got = self.app.studio_get(f"channel/{cid}")
        self.assertEqual((got["name"], got["basics"]["on"], got["basics"]["colour"]), ("New", False, "0x2e7d32"))
        self.assertEqual(len(got["basics"]["colours"]), 10)

    def test_a_number_cannot_be_given_to_two_channels(self):
        a = self.op(op="channel_add", name="A")["id"]
        self.op(op="channel_add", name="B")
        with self.assertRaisesRegex(model.ModelError, "2 is already used by B"):
            self.op(op="channel_set", id=a, key="number", value="2")
        self.assertEqual(self.op(op="channel_set", id=a, key="number", value="1")["number"], 1, "its own number is not a clash")

    def test_order_renumbers_by_place_and_a_set_number_stays(self):
        a = self.op(op="channel_add", name="A")["id"]
        b = self.op(op="channel_add", name="B", number="50")["id"]
        c = self.op(op="channel_add", name="C")["id"]
        r = self.op(op="channel_order", order=[c, b, a])
        self.assertEqual(r["numbers"], {c: 1, b: 50, a: 3})
        self.assertEqual(self.names(), ["C", "B", "A"])
        with self.assertRaisesRegex(model.ModelError, "changed"):
            self.op(op="channel_order", order=[a, b])

    def test_remove_keeps_a_record_and_forgets_the_channel(self):
        a = self.op(op="channel_add", name="A")["id"]
        b = self.op(op="channel_add", name="B")["id"]
        self.assertIn("removed", self.op(op="channel_remove", id=a)["said"])
        self.assertEqual(self.names(), ["B"])
        self.assertEqual(self.app.studio_get("model")["channels"][0]["number"], 1, "the channels after it move up")
        self.assertEqual(self.app.state()["removed"][-1]["name"], "A")
        with self.assertRaisesRegex(model.ModelError, "gone"):
            self.op(op="channel_remove", id=a)
        self.assertTrue(b)

    def test_sources_are_added_ordered_removed_and_restored(self):
        cid = self.op(op="channel_add", name="A")["id"]
        self.answers["/Items"] = lambda path, data: {"Items": [{"Id": SERIES, "Name": "Harbour", "Type": "Series"}, {"Id": FILM, "Name": "Iron", "Type": "Movie"}], "TotalRecordCount": 2}
        self.app.library.names = lambda jf, ids: {SERIES: "Harbour", FILM: "Iron Garden"}
        r = self.op(op="source_add", id=cid, ids=[f"series:{SERIES}", f"film:{FILM}", "genre:Drama", "decade:1990", "series:not-an-id", "decade:1995"])
        self.assertIn("Added 4", r["said"])
        got = self.app.studio_get(f"sources/{cid}")["sources"]
        self.assertEqual([s["name"] for s in got], ["Harbour", "Iron Garden", "Drama", "The 1990s"])
        self.assertEqual([s["kind_word"] for s in got][:2], ["Series", "Film"])
        with self.assertRaisesRegex(model.ModelError, "not on this channel already"):
            self.op(op="source_add", id=cid, ids=[f"series:{SERIES}"])
        self.op(op="source_order", id=cid, order=[3, 2, 1, 0])
        self.assertEqual([s["name"] for s in self.app.studio_get(f"sources/{cid}")["sources"]], ["The 1990s", "Drama", "Iron Garden", "Harbour"])
        with self.assertRaisesRegex(model.ModelError, "changed|again"):
            self.op(op="source_order", id=cid, order=[0, 1])
        self.op(op="source_remove", id=cid, index=1)
        self.assertEqual(len(self.app.studio_get(f"sources/{cid}")["sources"]), 3)
        self.op(op="source_add", id=cid, restore={"kind": "genre", "id": "Drama", "name": "Drama", "index": 1})
        self.assertEqual([s["name"] for s in self.app.studio_get(f"sources/{cid}")["sources"]][1], "Drama")
        with self.assertRaisesRegex(model.ModelError, "not on this channel any more"):
            self.op(op="source_remove", id=cid, index=9)
        self.assertEqual(self.app.studio_get("model")["channels"][0]["sources"], 4)

    def test_a_source_jellyfin_no_longer_has_is_marked_and_a_silent_jellyfin_marks_nothing(self):
        cid = self.op(op="channel_add", name="A")["id"]
        s = self.app.state()
        self.app.find(s, cid)["sources"] = [{"kind": "series", "id": SERIES, "name": "Gone"}, {"kind": "genre", "id": "Drama", "name": "Drama"}]
        self.app.save(s)
        self.app.library.names = lambda jf, ids: {}
        got = self.app.studio_get(f"sources/{cid}")["sources"]
        self.assertEqual([x["missing"] for x in got], [True, False])

        def down(jf, ids):
            raise OSError("down")
        self.app.library.names = down
        self.assertEqual([x["missing"] for x in self.app.studio_get(f"sources/{cid}")["sources"]], [False, False])

    def test_the_library_picker_reads_a_page_and_says_what_is_on_the_channel(self):
        cid = self.op(op="channel_add", name="A")["id"]
        s = self.app.state()
        self.app.find(s, cid)["sources"] = [{"kind": "series", "id": SERIES, "name": "Harbour"}]
        self.app.save(s)
        self.app.library.browse = lambda jf, kind, words, start: ([(SERIES, "Harbour", "Series"), (FILM, "Iron", "Series")], 2)
        got = self.app.studio_get(f"library/{cid}", None, {"kind": "series", "q": "", "start": "0"})
        self.assertEqual([(i["title"], i["on"]) for i in got["items"]], [("Harbour", True), ("Iron", False)])
        self.assertFalse(got["more"])

        def down(*a):
            raise OSError("no")
        self.app.library.browse = down
        with self.assertRaisesRegex(LookupError, "library did not answer"):
            self.app.studio_get(f"library/{cid}", None, {"kind": "series"})

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_a_logo_of_its_own_is_made_shown_and_removed(self):
        import subprocess
        cid = self.op(op="channel_add", name="A")["id"]
        png = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=64x32", "-frames:v", "1", "-f", "image2", "-c:v", "png", "-"],
                             capture_output=True, check=True).stdout
        self.assertFalse(self.app.studio_get(f"channel/{cid}")["basics"]["own_logo"])
        r = self.app.studio_logo_upload(cid, "mine.png", len(png), io.BytesIO(png))
        self.assertTrue(r["own_logo"])
        self.assertTrue(os.path.isfile(os.path.join(self.app.sbplugin.DATA, "logos", f"{cid}.png")))
        with self.assertRaisesRegex(ValueError, "ending"):
            self.app.studio_logo_upload(cid, "mine.jpg", 10, io.BytesIO(b"x" * 10))
        with self.assertRaisesRegex(ValueError, "up to 2 MB"):
            self.app.studio_logo_upload(cid, "big.png", 3 * 1024 * 1024, io.BytesIO(b""))
        with self.assertRaisesRegex(ValueError, "could not be read"):
            self.app.studio_logo_upload(cid, "bad.png", 5, io.BytesIO(b"nope!"))
        self.assertFalse(self.op(op="logo_remove", id=cid)["own_logo"])

    def test_the_model_carries_the_first_number_and_the_facts_the_list_shows(self):
        self.op(op="channel_add", name="A")
        got = self.app.studio_get("model")
        self.assertEqual(got["first_number"], 1)
        self.assertEqual(sorted(got["channels"][0]), sorted(set(got["channels"][0])))
        for key in ("number", "number_set", "on", "sources", "colour", "colour_name", "own_logo"):
            self.assertIn(key, got["channels"][0])


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class OneConnection(App):
    def test_a_refused_upload_does_not_spoil_the_next_request_on_the_same_connection(self):
        """The refusal (here: not a PNG) comes before the file is read. The unread body must not be taken for the next request."""
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        srv = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            token = self.app.state()["token"]
            cid = self.app.studio_op({"op": "channel_add", "name": "A"})["id"]
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            c.request("POST", f"/t/{token}/studio/api/upload/logo?channel={cid}&name=notes.txt", body=b"not a picture " * 1000)
            r = c.getresponse()
            self.assertEqual(r.status, 400)
            self.assertIn("ending .png", json.loads(r.read())["error"])
            c.request("POST", f"/t/{token}/studio/api/op", body=json.dumps({"op": "channel_remove", "id": cid}), headers={"Content-Type": "application/json"})
            r = c.getresponse()
            self.assertEqual((r.status, json.loads(r.read())["said"]), (200, "A was removed"))
            c.close()
        finally:
            srv.shutdown()
            srv.server_close()


class Headers(App):
    def test_every_answer_has_nosniff_and_no_server_version(self):
        """The 14 December security scan: a browser must not guess a type, and the Server header does not name the Python version."""
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        srv = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            token = self.app.state()["token"]
            for path in ("/", f"/t/{token}/studio", "/nothing-here"):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                c.request("GET", path)
                r = c.getresponse()
                r.read()
                self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff", path)
                self.assertNotIn("Python", r.getheader("Server") or "", path)
                if path == "/":
                    self.assertIn("frame-ancestors 'none'", r.getheader("Content-Security-Policy"))
                    self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
                c.close()
        finally:
            srv.shutdown()
            srv.server_close()


class PackZip(App):
    def test_a_zip_that_fails_the_check_is_answered_in_full_and_changes_nothing(self):
        data = make_zip({"readme.txt": "no pack.json here"})
        r = self.app.studio_pack_zip("station", "bad.zip", len(data), io.BytesIO(data))
        self.assertFalse(r["ok"])
        self.assertTrue(any("pack.json" in p for p in r["problems"]), r["problems"])
        self.assertIn("was not added", r["said"])
        self.assertIsNone(self.app.load_pack("station"))
        self.assertFalse(self.app.state().get("station_pack"))

    def test_the_limits_are_the_real_ones(self):
        with self.assertRaisesRegex(ValueError, "up to 60 MB"):
            self.app.studio_pack_zip("station", "big.zip", pack.MAX_ZIP + 1, io.BytesIO(b""))
        with self.assertRaisesRegex(ValueError, "ending"):
            self.app.studio_pack_zip("station", "notes.txt", 5, io.BytesIO(b"hello"))
        with self.assertRaisesRegex(ValueError, "gone"):
            self.app.studio_pack_zip("00000000", "a.zip", 5, io.BytesIO(b"hello"))
        with self.assertRaisesRegex(ValueError, "gone"):
            self.app.studio_pack_zip("../x", "a.zip", 5, io.BytesIO(b"hello"))

    def test_a_good_pack_is_installed_for_the_station_or_for_one_channel(self):
        folder = os.path.join(self.tmp.name, "made")
        import example_pack
        if not shutil.which("ffmpeg"):
            self.skipTest("needs FFmpeg")
        example_pack.make(folder)
        data = pack.zip_folder(folder, "Example-TV")
        r = self.app.studio_pack_zip("station", "ex.zip", len(data), io.BytesIO(data))
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["target"], r["replaced"]), ("the station", ""))
        self.assertEqual(self.app.state()["station_pack"], "station")
        cid = self.app.studio_op({"op": "channel_add", "name": "News"})["id"]
        r = self.app.studio_pack_zip(cid, "ex.zip", len(data), io.BytesIO(data))
        self.assertEqual((r["ok"], r["target"]), (True, "News"))
        self.assertEqual(self.app.find(self.app.state(), cid)["pack"], "own")
        r = self.app.studio_pack_zip("station", "ex.zip", len(data), io.BytesIO(data))
        self.assertEqual(r["replaced"], r["name"], "adding again says what it replaced")


class Downloads(App):
    def test_the_template_and_the_placement_guides_are_served(self):
        for name, kind in (("template.zip", "application/zip"), ("placement-coming-next.png", "image/png"), ("placement-promo.png", "image/png"), ("placement-logo.png", "image/png")):
            if name.endswith(".png") and not shutil.which("ffmpeg"):
                continue
            data, got, filename = self.app.download(name, {})
            self.assertEqual(got, kind)
            self.assertTrue(data)
            self.assertEqual(self.app.download_file_name(filename), filename)
        with self.assertRaises(LookupError):
            self.app.download("example-pack.zip", {})


if __name__ == "__main__":
    unittest.main()
