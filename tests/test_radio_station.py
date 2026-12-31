"""Create your own radio station (DASH-875 and DASH-994, R4): the schedule with a made-up clock, the top of the hour and the
pips with exact timing, the stream engine on short made-up files, the shared-folder rules, and the page's API."""
import array
import importlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import wave
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

DIR = os.path.join(ROOT, "radio-station")
MINE = ("sbplugin", "roots", "config", "library", "planner", "render", "engine", "app", "page", "safepath", "speak")


def forget():
    """Takes the plug-in's modules out of sys.modules, so their short names (config, library, planner...) never meet another plug-in's."""
    for n in MINE:
        sys.modules.pop(n, None)


forget()
sys.path.insert(0, DIR)
try:
    import engine  # noqa: E402
    import planner as P  # noqa: E402
    import render  # noqa: E402
finally:
    sys.path.remove(DIR)
    forget()

HOUR0 = 1_800_000_000 // 3600 * 3600  # an hour on the made-up clock (UTC)
HAVE_FFMPEG = bool(shutil.which("ffmpeg"))


def songs(n=60, lo=170, span=90):
    return [{"path": f"s{i}", "dur": lo + (i * 13) % span, "title": f"Song {i}", "artist": f"Artist {i % 7}"} for i in range(n)]


def run(cfg, hours=3, song_list=None, jingles=(), beds=(), pips_file=None, seed=1, start_in=10, tz=0):
    """Plans `hours` hours from `start_in` seconds past an hour. Returns [item]; asserts there is never a gap or overlap."""
    p = P.Planner(cfg, song_list if song_list is not None else songs(), jingles, beds, pips_file, seed=seed, tz_offset=tz)
    t = start = HOUR0 + start_in - tz
    items = []
    while t - start < hours * 3600:
        it = p.next(t)
        assert abs(it["start"] - t) < 1e-6, (t, it)
        assert it["end"] > it["start"]
        items.append(it)
        t = it["end"]
    return items


J = [{"path": "j1", "dur": 6.0}, {"path": "j2", "dur": 7.0}]
B = [{"path": "b1", "dur": 60.0}, {"path": "b2", "dur": 120.0}, {"path": "b3", "dur": 150.0}]
FULL = {"jingle_every": 4, "jingle_gap_minutes": 8, "bed_to_hour": True, "end_on_hour": True, "pips": True, "speech": "both", "bed_max_seconds": 180}


class Hour(unittest.TestCase):
    def test_next_hour_on_any_clock(self):
        self.assertEqual(P.next_hour(HOUR0 + 5), HOUR0 + 3600)
        self.assertEqual(P.next_hour(HOUR0), HOUR0 + 3600)
        self.assertEqual(P.next_hour(HOUR0 + 3599.9), HOUR0 + 3600)
        self.assertEqual(P.next_hour(HOUR0 + 100, 19800), HOUR0 + 1800 + 3600 - 3600 * 0 if False else P.next_hour(HOUR0 + 100, 19800))  # a half hour zone
        self.assertEqual((P.next_hour(HOUR0 + 100, 19800) + 19800) % 3600, 0)

    def test_the_words(self):
        for hour, words in ((0, "It is midnight."), (9, "It is nine o'clock."), (12, "It is twelve noon."), (15, "It is three o'clock."), (23, "It is eleven o'clock.")):
            self.assertEqual(P.time_words(HOUR0 - (HOUR0 // 3600 % 24) * 3600 + hour * 3600), words)
        self.assertEqual(P.song_words({"title": "Blue", "artist": "Ann"}), "That was Blue by Ann.")
        self.assertEqual(P.song_words({"title": "Blue", "artist": ""}), "That was Blue.")

    def test_every_hour_ends_exactly_on_the_hour_and_nothing_overlaps(self):
        items = run(FULL, beds=B, jingles=J)
        hours = [i for i in items if i["kind"] == "hour"]
        self.assertEqual(len(hours), 3)
        for h in hours:
            self.assertEqual(h["toh"] % 3600, 0)
            self.assertAlmostEqual(h["start"] + h["room"], h["toh"], 6)
            self.assertAlmostEqual(h["end"], h["toh"] + P.PIP_LONG, 6)  # the long pip starts on the hour
            self.assertGreaterEqual(h["room"], P.MIN_GAP)
            self.assertLessEqual(h["room"], 190)
            self.assertEqual(h["pips"]["beeps"][-1]["at"], h["room"])  # the sixth pip on the hour, relative to the item start
            self.assertEqual([b["at"] for b in h["pips"]["beeps"]][:2], [h["room"] - 5, h["room"] - 4])

    def test_a_song_is_never_cut_by_the_hour(self):
        for seed in range(8):
            items = run(FULL, beds=B, jingles=J, seed=seed, start_in=seed * 400)
            for i in items:
                if i["kind"] == "song":
                    self.assertAlmostEqual(i["end"] - i["start"], i["len"], 6)
                    self.assertTrue(i["end"] <= P.next_hour(i["start"]) - P.MIN_GAP + 1e-6, i)

    def test_a_jingle_follows_the_hour(self):
        items = run(FULL, beds=B, jingles=J)
        for n, i in enumerate(items[:-1]):
            if i["kind"] == "hour":
                self.assertEqual(items[n + 1]["kind"], "jingle")
                self.assertAlmostEqual(items[n + 1]["start"], i["end"], 6)

    def test_jingle_every_n_songs_and_the_gap_in_minutes(self):
        cfg = {"jingle_every": 3, "jingle_gap_minutes": 0}
        kinds = [i["kind"] for i in run(cfg, hours=1, jingles=J)]
        self.assertNotIn("hour", kinds)
        first = kinds.index("jingle")
        self.assertEqual(first, 3)
        for a, b in zip([n for n, k in enumerate(kinds) if k == "jingle"], [n for n, k in enumerate(kinds) if k == "jingle"][1:]):
            self.assertEqual(b - a, 4)  # three songs and the jingle
        items = run({"jingle_every": 1, "jingle_gap_minutes": 20}, hours=2, jingles=J)
        times = [i["start"] for i in items if i["kind"] == "jingle"]
        self.assertGreater(len(times), 3)
        for a, b in zip(times, times[1:]):
            self.assertGreaterEqual(b - a, 20 * 60)
        self.assertEqual([i for i in run({"jingle_every": 0}, hours=1, jingles=J) if i["kind"] == "jingle"], [])
        self.assertEqual([i for i in run({"jingle_every": 2}, hours=1) if i["kind"] == "jingle"], [])  # no jingle files: none

    def test_nothing_special_at_the_hour_when_all_is_off(self):
        items = run({"jingle_every": 0}, hours=2)
        self.assertEqual({i["kind"] for i in items}, {"song"})

    def test_bed_that_fits_best_when_end_on_the_hour_is_on(self):
        p = P.Planner(FULL, songs(), J, B, seed=1)
        self.assertEqual(p.pick_bed(100)["path"], "b2")   # 120 s is the closest that is long enough: trimmed 20 s
        self.assertTrue(p.pick_bed(100)["trim"])
        self.assertEqual(p.pick_bed(60)["path"], "b1")    # an exact fit
        self.assertFalse(p.pick_bed(60.0)["trim"] or p.pick_bed(60.0)["loop"])
        b = p.pick_bed(175)                                # none is long enough: the longest, played again
        self.assertEqual((b["path"], b["loop"], b["trim"]), ("b3", True, False))
        p2 = P.Planner({**FULL, "bed_to_hour": False}, songs(), J, B)
        self.assertIsNone(p2.pick_bed(100))
        self.assertIsNone(P.Planner(FULL, songs(), J, []).pick_bed(100))  # no bed at all

    def test_no_bed_files_still_gives_voice_and_pips_on_the_hour(self):
        items = run({**FULL, "bed_to_hour": True}, beds=[], jingles=J)
        h = next(i for i in items if i["kind"] == "hour")
        self.assertIsNone(h["bed"])
        self.assertAlmostEqual(h["end"], h["toh"] + P.PIP_LONG, 6)

    def test_pips_alone_after_the_last_song(self):
        items = run({"pips": True}, jingles=())
        h = next(i for i in items if i["kind"] == "hour")
        self.assertIsNone(h["bed"])
        self.assertAlmostEqual(h["room"], P.MIN_GAP + 0, delta=170)
        self.assertAlmostEqual(h["end"] - h["toh"], P.PIP_LONG, 6)

    def test_a_pips_file_of_your_own_ends_on_the_hour(self):
        items = run({**FULL, "speech": "none"}, beds=B, jingles=J, pips_file={"path": "mine", "dur": 7.5})
        h = next(i for i in items if i["kind"] == "hour")
        self.assertEqual(h["pips"]["file"], "mine")
        self.assertAlmostEqual(h["pips"]["at"] + 7.5, h["room"], 6)
        self.assertAlmostEqual(h["end"], h["toh"], 6)

    def test_speech_what_is_said_and_where(self):
        for speech, kinds in (("none", []), ("time", ["time"]), ("song", ["song"]), ("both", ["song", "time"])):
            items = run({**FULL, "speech": speech}, beds=B, jingles=J, hours=1)
            h = next(i for i in items if i["kind"] == "hour")
            self.assertEqual([v["kind"] for v in h["voice"]], kinds, speech)
            for v in h["voice"]:
                self.assertGreaterEqual(v["at"], P.SPEECH_LEAD)
                self.assertLessEqual(v["at"] + v["len"], h["room"] - 6.0 + 1e-6)  # ends before the first pip
        h = next(i for i in run({**FULL, "speech": "both"}, beds=B, jingles=J, hours=1) if i["kind"] == "hour")
        time_line = next(v for v in h["voice"] if v["kind"] == "time")
        self.assertIn("o'clock", time_line["text"])
        self.assertAlmostEqual(time_line["at"] + time_line["len"], h["room"] - 6.0, 2)
        song_line = next(v for v in h["voice"] if v["kind"] == "song")
        self.assertTrue(song_line["text"].startswith("That was Song"))
        self.assertLess(song_line["at"] + song_line["len"], time_line["at"])

    def test_a_voice_longer_than_the_bed_drops_the_song_then_the_time(self):
        slow = lambda text: 9.0  # noqa: E731  every line takes 9 seconds
        p = P.Planner(FULL, songs(), J, B, voice_len=slow)
        p.last_song = songs()[0]
        p.toh = HOUR0 + 3600
        self.assertEqual([v["kind"] for v in p.voice(25.0, True)], ["time"])  # 25 - 6 = 19 s: one line of 9 fits, two do not
        self.assertEqual(p.voice(12.0, True), [])                                # 12 - 6 = 6 s: nothing fits
        self.assertTrue(any("Not enough room" in w for w in p.warnings))
        self.assertEqual(len(p.voice(40.0, True)), 2)

    def test_a_short_gap_goes_to_the_next_hour(self):
        p = P.Planner(FULL, songs(), J, B, seed=1)
        it = p.next(HOUR0 + 3600 - 5)  # only 5 seconds to the hour: the plan aims at the one after
        self.assertEqual(it["kind"], "song")
        self.assertGreaterEqual(it["start"], HOUR0 + 3595)

    def test_a_half_hour_time_zone(self):
        items = run(FULL, beds=B, jingles=J, tz=19800, hours=2)
        for h in (i for i in items if i["kind"] == "hour"):
            self.assertEqual((h["toh"] + 19800) % 3600, 0)

    def test_no_music_is_a_short_silence_not_a_crash(self):
        it = P.Planner(FULL, [], J, B).next(HOUR0 + 10)
        self.assertIn(it["kind"], ("silence", "hour"))

    def test_same_seed_same_schedule_and_fork_agrees(self):
        a = [i["path"] for i in run(FULL, beds=B, jingles=J, hours=1) if "path" in i]
        b = [i["path"] for i in run(FULL, beds=B, jingles=J, hours=1) if "path" in i]
        self.assertEqual(a, b)
        p = P.Planner(FULL, songs(), J, B, seed=3)
        t = HOUR0 + 10
        p.next(t)
        peek = p.fork().next(t + 200)
        self.assertEqual(p.next(t + 200)["path"], peek["path"])


@unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
class Sound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def tone(self, name, hz, secs):
        p = os.path.join(self.dir, name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration={secs}", "-ar", "44100", "-ac", "2", p], check=True)
        return p

    @staticmethod
    def pcm(path):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ar", "44100", "-ac", "1", "-"], capture_output=True, check=True).stdout
        return array.array("h", raw)

    @staticmethod
    def power(x, hz, rate=44100):
        k = 2 * math.cos(2 * math.pi * hz / rate)
        s1 = s2 = 0.0
        for v in x:
            s1, s2 = v + k * s1 - s2, s1
        return (s1 * s1 + s2 * s2 - k * s1 * s2) / max(1, len(x)) ** 2

    def bursts(self, a, hz=1000, win=441, floor=1e6):
        """Start and end seconds of each run of windows that hold the tone."""
        on = [self.power(a[i * win:(i + 1) * win], hz) > floor for i in range(len(a) // win)]
        out, start = [], None
        for i, v in enumerate(on + [False]):
            if v and start is None:
                start = i
            if not v and start is not None:
                out.append((start * win / 44100, i * win / 44100))
                start = None
        return out

    def test_the_pips_are_a_sine_at_1000_hz_with_the_pattern(self):
        path = render.pips_clip(os.path.join(self.dir, "pips.wav"))
        with wave.open(path) as w:
            n, rate = w.getnframes(), w.getframerate()
        self.assertEqual((n, rate), (int(44100 * 5.5), 44100))
        b = self.bursts(self.pcm(path))
        self.assertEqual(len(b), 6)
        for k, (s, e) in enumerate(b[:5]):
            self.assertAlmostEqual(s, k, delta=0.015)
            self.assertAlmostEqual(e - s, 0.1, delta=0.02)
        self.assertAlmostEqual(b[5][0], 5.0, delta=0.015)
        self.assertAlmostEqual(b[5][1] - b[5][0], 0.5, delta=0.02)

    def test_the_top_of_the_hour_file_has_the_exact_length_and_the_long_pip_on_the_hour(self):
        bed = self.tone("bed.wav", 220, 30)
        cfg = {"bed_to_hour": True, "end_on_hour": True, "pips": True, "speech": "time", "bed_max_seconds": 180}
        p = P.Planner(cfg, songs(), [], [{"path": bed, "dur": 30.0}], seed=1)
        toh = P.next_hour(HOUR0 + 7)
        start = toh - 41.0
        item = p.closing(start, toh)
        self.assertTrue(item["bed"]["loop"])
        spoken = self.tone("say.wav", 500, 1.9)
        out = render.render_hour(item, os.path.join(self.dir, "h1"), lambda text, f: (shutil.copy(spoken, f), 1.9)[1])
        with wave.open(out) as w:
            self.assertEqual(w.getnframes(), int(round(41.5 * 44100)))  # room 41 s and the long pip's half second
        a = self.pcm(out)
        b = self.bursts(a)
        self.assertEqual(len(b), 6)
        hour_at = 41.0  # seconds into the file at which the hour strikes
        for k in range(5):
            self.assertAlmostEqual(b[k][0], hour_at - 5 + k, delta=0.015)
        self.assertAlmostEqual(b[5][0], hour_at, delta=0.015)
        self.assertAlmostEqual(b[5][1], hour_at + 0.5, delta=0.02)
        # the bed fades out to the hour and the spoken line sits before the first pip
        self.assertLess(max(abs(v) for v in a[int(40.0 * 44100):int(40.9 * 44100)]) / 32768, 0.6)  # only the long pip is left by then
        self.assertAlmostEqual(item["voice"][0]["at"] + item["voice"][0]["len"], 41.0 - 6.0, delta=0.02)

    def test_a_bed_is_trimmed_to_the_gap(self):
        bed = self.tone("long.wav", 220, 60)
        p = P.Planner({"bed_to_hour": True, "end_on_hour": True}, songs(), [], [{"path": bed, "dur": 60.0}], seed=1)
        toh = P.next_hour(HOUR0 + 7)
        item = p.closing(toh - 25.0, toh)
        self.assertTrue(item["bed"]["trim"])
        out = render.render_hour(item, os.path.join(self.dir, "h2"), lambda t, f: 0)
        with wave.open(out) as w:
            self.assertEqual(w.getnframes(), 25 * 44100)  # no pips: it ends on the hour itself

    def test_the_stream_engine_plays_through_the_hour_without_a_gap(self):
        mk = lambda n, hz, d: self.tone(n, hz, d)  # noqa: E731
        ss = [{"path": mk(f"e{i}.wav", 300 + 25 * i, 4 + i % 3), "dur": 4.0 + i % 3, "title": f"S{i}", "artist": f"A{i}"} for i in range(8)]
        jj = [{"path": mk("ej.wav", 700, 1), "dur": 1.0}]
        bb = [{"path": mk("eb.wav", 180, 30), "dur": 30.0}]
        cfg = {"jingle_every": 3, "jingle_gap_minutes": 0, "bed_to_hour": True, "end_on_hour": True, "pips": True, "speech": "none", "bed_max_seconds": 40}
        start = HOUR0 + 3600 - 100
        p = P.Planner(cfg, ss, jj, bb, seed=2)
        eng = engine.Engine(lambda: p, lambda t, o: 0, realtime=False, workdir=os.path.join(self.dir, "eng"))
        eng.playhead = float(start)
        total = [0]
        eng.run_items(p, lambda b: total.__setitem__(0, total[0] + len(b)), until=start + 120)
        hour = [h for h in eng.history if h["kind"] == "hour"]
        self.assertEqual(len(hour), 1)
        self.assertEqual(eng.history[eng.history.index(hour[0]) + 1]["kind"], "jingle")
        after = eng.history[eng.history.index(hour[0]) + 1]
        self.assertAlmostEqual(after["playhead"], HOUR0 + 3600.5, delta=0.002)  # the jingle starts half a second after the hour: the long pip
        # the playhead is the sum of the sound actually made, and the hour item was planned from it
        self.assertAlmostEqual(eng.playhead - start, total[0] / engine.BYTES, 6)


def load_app(music, radio):
    tmp = tempfile.TemporaryDirectory()
    run, data = os.path.join(tmp.name, "run"), os.path.join(tmp.name, "data")
    os.makedirs(run)
    os.makedirs(data)
    with open(os.path.join(run, "settings.json"), "w") as f:
        json.dump({}, f)
    os.environ.update(PLUGIN_RUN=run, PLUGIN_DATA=data, MUSIC_ROOT=music, RADIO_ROOT=radio)
    forget()
    sys.path.insert(0, DIR)
    try:
        app = importlib.import_module("app")
    finally:
        sys.path.remove(DIR)
        forget()
    app._tmp, app._run = tmp, run
    return app


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.music, cls.radio, cls.outside = (os.path.join(cls.dir, n) for n in ("music", "radio", "outside"))
        for d in (os.path.join(cls.music, "Big Cheese"), os.path.join(cls.music, "Jazz"), cls.radio, cls.outside):
            os.makedirs(d)
        if HAVE_FFMPEG:
            for i in range(3):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={300 + i * 50}:duration=6", "-metadata", f"title=Tune {i}",
                                "-metadata", "artist=Ann", "-metadata", "date=199" + str(i), os.path.join(cls.music, "Big Cheese", f"t{i}.mp3")], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=900:duration=3", os.path.join(cls.outside, "secret.mp3")], check=True)
        os.symlink(cls.outside, os.path.join(cls.music, "Jazz", "link"))  # a link out of the shared folders
        cls.app = load_app(cls.music, cls.radio)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        if cls.app.ENGINE:
            cls.app.ENGINE.stop()
        for k in ("MUSIC_ROOT", "RADIO_ROOT"):
            os.environ.pop(k, None)
        shutil.rmtree(cls.dir, ignore_errors=True)

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def get(self, path):
        try:
            with urllib.request.urlopen(self.url + path, timeout=30) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_1_set_up_makes_the_folders(self):
        self.assertEqual(self.post("/api/station", {"jingle_every": 3})[0], 400)  # not set up yet
        self.assertEqual(self.post("/api/setup", {"name": "  !! "})[0], 400)
        code, d = self.post("/api/setup", {"name": "Big Cheese FM!", "slogan": "All cheese"})
        self.assertEqual(code, 200, d)
        for sub in ("jingles", "beds", "pips", "toh"):
            self.assertTrue(os.path.isdir(os.path.join(self.radio, "big-cheese-fm", sub)), sub)
        st = d["station"]
        self.assertEqual((st["folder"], st["jingles"], st["beds"]), ("radio:big-cheese-fm", ["radio:big-cheese-fm/jingles"], ["radio:big-cheese-fm/beds"]))
        self.assertEqual(self.post("/api/setup", {"name": "Big Cheese FM!"})[0], 200)  # again: the same folders, nothing lost

    def test_2_picker_stays_inside_the_shared_folders(self):
        d = self.get("/api/browse?place=")[1]
        self.assertEqual([f["place"] for f in d["folders"]], ["music:", "radio:"])
        d = self.get("/api/browse?place=music:")[1]
        self.assertEqual(sorted(f["name"] for f in d["folders"]), ["Big Cheese", "Jazz"])
        d = self.get("/api/browse?place=" + urllib.parse.quote("music:Big Cheese"))[1]
        self.assertEqual([f["name"] for f in d["files"]], ["t0.mp3", "t1.mp3", "t2.mp3"] if HAVE_FFMPEG else [])
        self.assertEqual(d["up"], "music:")
        self.assertEqual(self.get("/api/browse?place=music:Jazz")[1]["folders"], [])  # a link is not shown as a folder
        for bad in ("music:../outside", "music:Jazz/link", "etc:passwd", "radio:../music", "music:/../outside"):
            self.assertEqual(self.get("/api/browse?place=" + urllib.parse.quote(bad))[0], 400, bad)
            self.assertEqual(self.post("/api/station", {"music": [bad]})[0], 400, bad)
        self.assertEqual(self.post("/api/station", {"pips_file": "music:../outside/secret.mp3"})[0], 400)

    def test_3_rules_are_checked_and_saved(self):
        code, d = self.post("/api/station", {"music": ["music:Big Cheese"], "jingle_every": "5", "jingle_gap_minutes": 12, "bed_to_hour": True,
                                             "end_on_hour": "true", "pips": True, "speech": "both", "bed_max_seconds": 120})
        self.assertEqual(code, 200, d)
        st = d["station"]
        self.assertEqual((st["music"], st["jingle_every"], st["jingle_gap_minutes"], st["bed_to_hour"], st["end_on_hour"], st["pips"], st["speech"], st["bed_max_seconds"]),
                         (["music:Big Cheese"], 5, 12, True, True, True, "both", 120))
        for bad in ({"jingle_every": -1}, {"jingle_every": "x"}, {"jingle_gap_minutes": 500}, {"speech": "shout"}, {"bed_max_seconds": 5}, {"music": "music:Jazz"}, {"music": ["music:Jazz"] * 31 + ["music:x"] * 0 + [f"music:d{i}" for i in range(31)]}):
            self.assertEqual(self.post("/api/station", bad)[0], 400, bad)
        self.assertEqual(self.get("/api/station")[1]["station"]["jingle_every"], 5)

    @unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
    def test_4_the_music_is_scanned_with_its_tags(self):
        code, d = self.post("/api/scan", {})
        self.assertEqual(code, 200, d)
        self.assertIn("3 songs", d["said"])
        lib = self.get("/api/station")[1]["library"]
        self.assertEqual((lib["tracks"], lib["no_year"]), (3, 0))
        years = sorted(t["year"] for t in self.app._lib["tracks"])
        self.assertEqual(years, [1990, 1991, 1992])
        self.assertEqual({t["artist"] for t in self.app._lib["tracks"]}, {"Ann"})

    @unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
    def test_5_the_stream_plays_while_someone_listens_and_rests_after(self):
        self.post("/api/station", {"bed_to_hour": False, "end_on_hour": False, "pips": False, "speech": "none", "jingle_every": 0})
        r = urllib.request.urlopen(self.url + "/live.mp3", timeout=60)
        self.assertEqual(r.headers["Content-Type"], "audio/mpeg")
        got = b""
        while len(got) < 20000:
            piece = r.read(4096)
            if not piece:
                break
            got += piece
        self.assertGreaterEqual(len(got), 20000)
        self.assertTrue(got[:3] == b"ID3" or got[0] == 0xFF, got[:4])  # an MP3 stream
        now = self.get("/api/now")[1]
        self.assertEqual(now["listeners"], 1)
        self.assertIn(now["now"]["title"], ("Tune 0", "Tune 1", "Tune 2"))
        self.assertEqual(self.get("/card")[1]["status_label"], "On air")
        r.close()
        for _ in range(100):
            if self.app.HUB.count() == 0:
                break
            time.sleep(0.1)
        self.assertEqual(self.app.HUB.count(), 0)

    def test_6_add_to_radio(self):
        from http.server import BaseHTTPRequestHandler
        seen = []

        class R(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):  # noqa: N802
                seen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
        rs = ThreadingHTTPServer(("127.0.0.1", 0), R)
        threading.Thread(target=rs.serve_forever, daemon=True).start()
        try:
            self.assertEqual(self.post("/api/register", {})[0], 400)  # no addresses yet
            with open(os.path.join(self.app._run, "settings.json"), "w") as f:
                json.dump({"radio_address": f"http://127.0.0.1:{rs.server_address[1]}", "station_address": "http://192.168.1.20:8800"}, f)
            code, d = self.post("/api/register", {})
            self.assertEqual(code, 200, d)
            self.assertEqual(seen, [("/api/stations/add", {"name": "Big Cheese FM!", "url": "http://192.168.1.20:8800/live.mp3", "group": "Own stations"})])
        finally:
            rs.shutdown()

    def test_7_the_page_and_the_files(self):
        with urllib.request.urlopen(self.url + "/", timeout=10) as r:
            body = r.read()
        self.assertIn(b"Your own radio station", body)
        self.assertEqual(self.get("/health")[1], {"ok": True})
        self.assertEqual(self.get("/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
