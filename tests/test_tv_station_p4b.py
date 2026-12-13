"""TV channel phase 4b (DASH-699): break marks made by hand on the programme grid (DASH-539), better clips for promos with the voice over
and the music (DASH-540), and adverts from a YouTube address fetched by Youtarr (DASH-544). The FFmpeg tests make short files of their own."""
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import marks  # noqa: E402
import promo  # noqa: E402
import promopick  # noqa: E402
import youtarr  # noqa: E402
from test_tv_station_020 import NOW, App  # noqa: E402

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
EP = {"id": "a1b2c3d4e5f6", "title": "Harbour lights", "dur": 2700.0, "kind": "Episode", "s": 1, "e": 2, "group": "g1"}


class Marks(unittest.TestCase):
    def test_typed_times_are_read_as_minutes_and_seconds_or_hours(self):
        self.assertEqual(marks.seconds_of("12:30"), 750)
        self.assertEqual(marks.seconds_of("1:05:00"), 3900)
        self.assertEqual(marks.seconds_of("750"), 750)
        self.assertIsNone(marks.seconds_of("12:75"))
        self.assertIsNone(marks.seconds_of("half past"))
        self.assertEqual(marks.words(3900), "1:05:00")
        self.assertEqual(marks.spoken(750), "12 minutes 30 seconds in")

    def test_marks_keep_clear_of_the_ends_and_of_each_other_and_say_why(self):
        self.assertEqual(marks.add([900], 1800, 2700), [900, 1800])
        with self.assertRaisesRegex(marks.MarkError, "first minute"):
            marks.add([], 30, 2700)
        with self.assertRaisesRegex(marks.MarkError, "last minute"):
            marks.add([], 2680, 2700)
        with self.assertRaisesRegex(marks.MarkError, "less than 2 minutes apart"):
            marks.add([900], 960, 2700)
        with self.assertRaisesRegex(marks.MarkError, "too short"):
            marks.add([], 60, 100)

    def test_a_mark_moves_and_goes_and_a_gone_one_says_so(self):
        self.assertEqual(marks.move([900, 1800], 900, 1200, 2700), [1200, 1800])
        self.assertEqual(marks.remove([900, 1800], 900), [1800])
        with self.assertRaisesRegex(marks.MarkError, "has gone"):
            marks.remove([900], 1500)

    def test_the_bar_is_cut_at_the_breaks(self):
        got = marks.parts(2700, [900])
        self.assertEqual([p["kind"] for p in got], ["part", "break", "part"])
        self.assertAlmostEqual(sum(p["share"] for p in got), 100, places=0)


class MarksInTheStudio(App):
    def setUp(self):
        super().setUp()
        self.cid = self.channel(lineup=[dict(EP)])

    def op(self, **body):
        return self.app.studio_op({"op": "marks", "cid": self.cid, "item": EP["id"], **body})

    def test_marks_from_a_typed_time_win_over_the_automatic_places_and_clearing_brings_them_back(self):
        found = self.app.found_breaks()
        found.put_survey(EP["id"], {"sil": [[950.0, 2.0, 1]]})
        got = self.app.studio_get(f"marks/{self.cid}/{EP['id']}")
        self.assertEqual(got["manual"], [])
        self.assertEqual(got["auto"], [950.0, 1800.0])
        got = self.op(what="add", at="10:00")
        self.assertEqual(got["manual"], [600.0])
        self.assertEqual(got["said"], "Break added at 10:00")
        self.assertEqual(got["auto"], [950.0, 1800.0], "what the automatic choice would give stays known")
        self.assertEqual(found.places(EP), [600.0], "the stream uses the mark")
        got = self.op(what="move", **{"from": 600, "at": "30:00"})
        self.assertEqual(got["manual"], [1800.0])
        got = self.op(what="remove", at=1800)
        self.assertEqual(got["manual"], [])
        self.assertIn("automatic places are used again", got["said"])
        self.assertEqual(found.places(EP), [950.0, 1800.0])

    def test_a_wrong_time_is_refused_in_words_and_nothing_is_kept(self):
        with self.assertRaisesRegex(ValueError, "such as 12:30"):
            self.op(what="add", at="soon")
        with self.assertRaisesRegex(ValueError, "first minute"):
            self.op(what="add", at="0:20")
        self.assertEqual(self.app.found_breaks().item(EP["id"]).get("manual"), None)

    def test_clear_takes_every_mark_off(self):
        self.op(what="add", at="10:00")
        self.op(what="add", at="20:00")
        self.assertEqual(self.op(what="clear")["manual"], [])

    def test_a_programme_not_on_the_channel_is_not_found(self):
        with self.assertRaises(LookupError):
            self.app.studio_get(f"marks/{self.cid}/nothere")
        with self.assertRaisesRegex(ValueError, "not on this channel"):
            self.app.studio_op({"op": "marks", "cid": self.cid, "item": "nothere", "what": "add", "at": 600})

    def test_the_guide_rows_carry_the_programme_so_its_breaks_can_be_opened(self):
        rows = self.app.studio_guide(self.app.find(self.app.state(), self.cid), now=NOW)["rows"]
        self.assertTrue(rows)
        self.assertEqual(rows[0]["item"], EP["id"])
        self.assertEqual(rows[0]["dur"], 2700.0)


class Picks(unittest.TestCase):
    def levels(self, n, speech=()):
        lv = [-30.0] * n
        for a, b in speech:
            for i in range(a, b):
                lv[i] = -12.0
        return lv

    def test_titles_credits_black_and_silence_are_never_candidates(self):
        n = 2700
        lv = self.levels(n, [(400, 420), (1200, 1220)])
        for i in range(800, 830):
            lv[i] = -90.0  # silence
        cuts = [399.7, 799.7, 1199.7, 1599.7, 2400.0]
        got = promopick.candidates(lv, cuts, [(1600.0, 1601.0)], n)
        ts = [c[0] for c in got]
        self.assertTrue(all(0.06 * n <= t <= 0.75 * n for t in ts), "inside the allowed part")
        self.assertFalse(any(795 <= t <= 830 for t in ts), "no silence")
        self.assertFalse(any(1594 <= t <= 1602 for t in ts), "no black picture")
        self.assertEqual(got[0][0], 400.0, "speech just after a scene change scores best")
        self.assertGreater(got[0][2], 0.5)

    def test_media_segments_move_the_allowed_part(self):
        lo, hi = promopick.allowed(2700, [(0, 400), (2300, 2700)])
        self.assertEqual((lo, hi), (405, 0.75 * 2700))
        lo, hi = promopick.allowed(2700, [(1700, 1900)])
        self.assertEqual(hi, 1695)

    def test_picks_spread_over_the_programme_and_follow_its_order(self):
        cands = [[t, 0.5 + (t % 7) / 100, 0.6] for t in range(200, 2000, 40)]
        got = promopick.pick(cands, 4, 2700, seed=3)
        self.assertEqual(len(got), 4)
        self.assertEqual(got, sorted(got))
        self.assertGreater(got[-1][0] - got[0][0], 1000, "spread, not bunched")
        self.assertEqual(promopick.pick(cands[:2], 4, 2700), [], "too few: the old even spread is used")

    def test_the_quietest_clips_go_under_the_voice(self):
        chosen = [[100, 1, 0.9], [500, 1, 0.1], [900, 1, 0.8]]
        order, speechy = promopick.voice_first(chosen, 5.0, 1.0, 4.0)
        self.assertEqual(order[0][0], 500)
        self.assertFalse(speechy)
        order, speechy = promopick.voice_first(chosen, 8.5, 1.0, 4.0)
        self.assertEqual([c[0] for c in order[:2]], [500, 900])
        self.assertTrue(speechy, "a clip with speech under the voice: its sound is held down")

    def test_clips_are_whole_bars_of_the_music_and_the_first_cut_is_on_a_beat(self):
        lead, each = promopick.fit(15, 3, 0.5)
        self.assertEqual((lead, each), (1.0, 4.0))
        self.assertEqual(promopick.fit(15, 3, None), (1.0, 13 / 3))
        lead, each = promopick.fit(20, 4, 0.65)
        self.assertAlmostEqual(each / 0.65, round(each / 0.65))

    def test_a_beat_is_heard_in_a_regular_envelope_and_none_in_a_flat_one(self):
        env = [(-10.0 if i % 10 == 0 else -40.0) for i in range(600)]  # a hit every 0.5 seconds
        self.assertAlmostEqual(promopick.beat_of(env), 0.5, places=2)
        self.assertIsNone(promopick.beat_of([-20.0] * 600))

    def test_the_store_keeps_the_newest(self):
        d = tempfile.mkdtemp()
        st = promopick.Store(os.path.join(d, "p.json"), most=2)
        for i in range(3):
            st.put(f"k{i}", {"c": [[i, 1, 0]]}, now=1000 + i)
        self.assertIsNone(st.get("k0"))
        self.assertEqual(st.get("k2")["c"], [[2, 1, 0]])


def promo_pack(folder):
    return {"folder": folder, "promo": {"seconds": 15, "clip": [600, 140, 1280, 520], "fields": {}, "background": None, "colour": "0x1f5f99"}}


class PromoSound(unittest.TestCase):
    def graph(self, **kw):
        argv, _ = promo.command(promo_pack(tempfile.mkdtemp()), {"entry": dict(EP), "start": NOW + 86400}, "Comedy", {"file": "/m.mp3", "gain": 0},
                                640, 360, "http://jf", "k", None, "/tmp/out.mp4", **kw)
        return argv[argv.index("-filter_complex") + 1], argv

    def test_the_music_dips_under_speech_and_stays_up_under_a_quiet_clip(self):
        cands = [[300, 1, 0.9], [900, 1, 0.05], [1500, 1, 0.9]]
        fc, argv = self.graph(candidates=cands, clips=3, level=20)
        self.assertIn("0.800*clip(", fc, "down to 20% under a clip with speech")
        self.assertIn("0.450*clip(", fc, "only to 55% under a quiet clip")
        self.assertIn("-ss", argv)
        self.assertEqual([argv[i + 1] for i, a in enumerate(argv) if a == "-ss"], ["300.00", "900.00", "1500.00"])

    def test_the_voice_never_talks_over_speech(self):
        voice = {"file": "/v.wav", "dur": 4.0}
        fc, _ = self.graph(candidates=[[300, 1, 0.9], [900, 1, 0.9], [1500, 1, 0.9]], clips=3, voice=voice)
        self.assertIn("apad,volume=eval=frame:volume='1-1.000*clip(", fc, "the programme's sound held right down under the voice")
        fc, _ = self.graph(candidates=[[300, 1, 0.9], [900, 1, 0.1], [1500, 1, 0.9]], clips=3, voice=voice)
        self.assertIn("apad,volume=eval=frame:volume='1-0.700*clip(", fc, "a quiet clip under the voice is only lowered")

    def test_the_whole_promo_is_levelled_and_the_music_fades_out(self):
        fc, _ = self.graph()
        self.assertIn("normalize=0,loudnorm=I=-23:TP=-2", fc)
        self.assertIn("afade=t=out:st=13.5:d=1.5[a]", fc)

    def test_cuts_land_on_the_beat(self):
        fc, _ = self.graph(clips=3, beat=0.5)
        self.assertIn("trim=duration=4.00", fc)
        self.assertIn("setpts=PTS-STARTPTS+1.000/TB[clips]", fc)

    @unittest.skipUnless(FFMPEG, "ffmpeg is not installed here")
    def test_the_two_passes_read_a_real_file(self):
        d = tempfile.mkdtemp()
        f = os.path.join(d, "p.mp4")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=40", "-f", "lavfi", "-i",
                        "sine=f=440:d=40", "-shortest", "-g", "25", "-y", f], check=True)
        lv = promopick.levels(subprocess.run(promopick.sound_args(f), capture_output=True, text=True).stderr)
        self.assertGreaterEqual(len(lv), 38)
        self.assertTrue(all(v > -60 for v in lv[:30]))
        text = subprocess.run(promopick.picture_args(f), capture_output=True, text=True).stderr
        self.assertIsInstance(promopick.blacks(text), list)


class Addresses(unittest.TestCase):
    def test_youtube_addresses_give_their_id_and_others_say_why(self):
        for u in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ", "https://m.youtube.com/watch?feature=x&v=dQw4w9WgXcQ",
                  "https://www.youtube.com/shorts/dQw4w9WgXcQ?si=1"):
            self.assertEqual(youtarr.video_id(u), "dQw4w9WgXcQ")
        with self.assertRaisesRegex(youtarr.AddressError, "Vimeo address cannot be added"):
            youtarr.video_id("https://vimeo.com/76979871")
        with self.assertRaisesRegex(youtarr.AddressError, "playlist or a channel"):
            youtarr.video_id("https://www.youtube.com/playlist?list=PL1")
        with self.assertRaisesRegex(youtarr.AddressError, "not a YouTube video address"):
            youtarr.video_id("https://example.com/a.mp4")

    def test_youtarrs_address_must_be_plain(self):
        self.assertEqual(youtarr.clean_base("http://192.168.1.20:3087/"), "http://192.168.1.20:3087")
        for bad in ("192.168.1.20", "ftp://x", "http://u:p@x:1", "http://x/api"):
            with self.assertRaises(youtarr.AddressError):
                youtarr.clean_base(bad)

    def test_youtarrs_answers_become_plain_words(self):
        def answer(code, body):
            def opener(req, timeout=0):
                self.sent = (req.full_url, req.get_header("X-api-key"), json.loads(req.data))
                if code == 200:
                    return io.BytesIO(json.dumps(body).encode())
                raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(json.dumps(body).encode()))
            return opener
        ok, said = youtarr.ask("http://y:3087", "key1", "https://youtu.be/dQw4w9WgXcQ", opener=answer(200, {"success": True, "queued": 1}))
        self.assertTrue(ok)
        self.assertEqual(self.sent, ("http://y:3087/api/videos/download", "key1", {"url": "https://youtu.be/dQw4w9WgXcQ", "subfolder": "tv-channel-adverts"}))
        self.assertIn("read-only", youtarr.ask("http://y", "k", "u", opener=answer(403, {}))[1])
        self.assertIn("paused", youtarr.ask("http://y", "k", "u", opener=answer(409, {}))[1])
        self.assertIn("Invalid YouTube URL", youtarr.ask("http://y", "k", "u", opener=answer(400, {"error": "Invalid YouTube URL format"}))[1])

    def test_the_finished_file_is_found_by_its_id_and_a_part_file_is_not(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "__tv-channel-adverts", "Maker"))
        open(os.path.join(d, "__tv-channel-adverts", "Maker", "Maker - Ad [dQw4w9WgXcQ].mp4.part"), "w").close()
        self.assertIsNone(youtarr.find_file(d, "dQw4w9WgXcQ"))
        open(os.path.join(d, "__tv-channel-adverts", "Maker", "Maker - Ad [dQw4w9WgXcQ].mp4"), "w").close()
        got = youtarr.find_file(d, "dQw4w9WgXcQ")
        self.assertTrue(got.endswith(".mp4"))
        self.assertEqual(youtarr.title_from(got, "dQw4w9WgXcQ"), "Maker - Ad")


class FakeYoutarr(http.server.BaseHTTPRequestHandler):
    asked = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        FakeYoutarr.asked.append((self.path, self.headers.get("x-api-key"), json.loads(self.rfile.read(n))))
        body = json.dumps({"success": True, "queued": 1, "acceptedIds": ["dQw4w9WgXcQ"]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class AddressesInTheStudio(App):
    def setUp(self):
        super().setUp()
        self.media = os.path.join(self.tmp.name, "media")
        self.folder = os.path.join(self.media, "youtube")
        os.makedirs(self.folder)
        os.environ["TV_MEDIA_ROOT"] = self.media
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeYoutarr)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.app.someone_watching = lambda: False
        FakeYoutarr.asked = []

    def tearDown(self):
        self.server.shutdown()
        os.environ.pop("TV_MEDIA_ROOT", None)
        super().tearDown()

    def connect(self):
        return self.app.studio_op({"op": "youtarr_set", "url": self.base, "key": "abcdef123456", "folder": self.folder})

    def test_an_address_needs_youtarr_first_and_the_key_is_never_sent_back(self):
        with self.assertRaisesRegex(ValueError, "Connect Youtarr first"):
            self.app.studio_op({"op": "web_advert_add", "url": "https://youtu.be/dQw4w9WgXcQ"})
        got = self.connect()
        self.assertTrue(got["connected"])
        self.assertNotIn("abcdef123456", json.dumps(got))
        self.assertNotIn("abcdef123456", json.dumps(self.app.state()))
        self.assertEqual(oct(os.stat(os.path.join(self.app.sbplugin.DATA, "youtarr-key")).st_mode & 0o777), "0o600")
        got = self.app.studio_op({"op": "youtarr_set", "url": self.base, "key": "", "folder": self.folder})
        self.assertTrue(got["has_key"], "an empty key keeps the one kept")

    def test_a_folder_outside_the_shared_folder_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not one this plug-in may read"):
            self.app.studio_op({"op": "youtarr_set", "url": self.base, "key": "abcdef123456", "folder": self.tmp.name})

    def test_vimeo_and_doubles_are_refused_in_words(self):
        self.connect()
        with self.assertRaisesRegex(ValueError, "Vimeo"):
            self.app.studio_op({"op": "web_advert_add", "url": "https://vimeo.com/1"})
        self.app.studio_op({"op": "web_advert_add", "url": "https://youtu.be/dQw4w9WgXcQ", "keep": 15})
        with self.assertRaisesRegex(ValueError, "in the list already"):
            self.app.studio_op({"op": "web_advert_add", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "keep": 15})

    @unittest.skipUnless(FFMPEG, "ffmpeg is not installed here")
    def test_the_quiet_hours_ask_youtarr_then_trim_level_and_add_the_advert(self):
        self.connect()
        got = self.app.studio_op({"op": "web_advert_add", "url": "https://youtu.be/dQw4w9WgXcQ", "keep": 10, "to": "station"})
        self.assertEqual(got["rows"][0]["status"], "waiting")
        said = self.app.webads_job()["said"]
        self.assertIn("Asked Youtarr for 1 video", said)
        self.assertEqual(FakeYoutarr.asked[0][:2], ("/api/videos/download", "abcdef123456"))
        self.assertEqual(self.app.webads_view(self.app.state())["rows"][0]["status"], "asked")
        sub = os.path.join(self.folder, "__tv-channel-adverts")
        os.makedirs(sub)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=20", "-f", "lavfi", "-i", "sine=f=330:d=20",
                        "-shortest", "-y", os.path.join(sub, "Maker - Summer sale [dQw4w9WgXcQ].mp4")], check=True)
        said = self.app.webads_job()["said"]
        self.assertIn("added 1 advert", said)
        row = self.app.webads_view(self.app.state())["rows"][0]
        self.assertEqual((row["status"], row["title"]), ("ready", "Maker - Summer sale"))
        self.assertAlmostEqual(row["dur"], 10, delta=0.6)
        extras = self.app.state()["shared"]["extras"]
        self.assertEqual(len(extras), 1)
        self.assertIn("dQw4w9WgXcQ", extras[0]["title"])
        got = self.app.studio_op({"op": "web_advert_remove", "id": row["id"]})
        self.assertIn("stays in the Adverts list", got["said"])
        self.assertEqual(len(self.app.state()["shared"]["extras"]), 1)


class TheImage(unittest.TestCase):
    def test_every_module_the_plug_in_imports_is_copied_into_the_image(self):
        """breakpreview.py (phase 3) was left out of the image's COPY line; this keeps every local module in it."""
        import re
        local = {f[:-3] for f in os.listdir(TV) if f.endswith(".py")}
        wanted, todo = set(), ["app"]
        while todo:
            m = todo.pop()
            if m in wanted:
                continue
            wanted.add(m)
            text = open(os.path.join(TV, m + ".py"), encoding="utf-8").read()
            todo += [x for x in re.findall(r"^\s*import (\w+)", text, re.M) + re.findall(r"^\s*from (\w+) import", text, re.M) if x in local]
        copied = set(re.findall(r"(\w+)\.py", open(os.path.join(TV, "Dockerfile"), encoding="utf-8").read()))
        self.assertEqual(sorted(wanted - copied), [])


if __name__ == "__main__":
    unittest.main()
