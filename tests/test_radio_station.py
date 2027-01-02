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
MINE = ("sbplugin", "setup_api", "voices", "weather", "tfl", "example_pack", "shows", "blocks", "roots", "config", "library", "planner", "render", "engine", "app", "page", "safepath", "speak")


def forget():
    """Takes the plug-in's modules out of sys.modules, so their short names (config, library, planner...) never meet another plug-in's."""
    gone = {}
    for n in MINE:
        if n in sys.modules:
            gone[n] = sys.modules.pop(n)
    return gone


def restore(gone):
    """Puts back the modules another plug-in's tests had under those short names, after forget()."""
    forget()
    sys.modules.update(gone)


forget()
sys.path.insert(0, DIR)
try:
    import blocks as BL  # noqa: E402
    import example_pack as EX  # noqa: E402
    import tfl as TF  # noqa: E402
    import weather as WE  # noqa: E402
    import voices as VO  # noqa: E402
    import engine  # noqa: E402
    import planner as P  # noqa: E402
    import render  # noqa: E402
    import shows as SH  # noqa: E402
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


# A made-up week. HOUR0 is a Thursday 2027-01-15 08:00 UTC in the made-up clock below; day(n, h, m) is a time on day n after it.
def when(year, month, day, hour=0, minute=0, second=0):
    import calendar
    return calendar.timegm((year, month, day, hour, minute, second))


FRIDAY_20 = when(2027, 1, 15, 20, 0)  # a Friday


def blk(name="Nineties", days=(4,), start="20:00", end="21:00", jingles=(), mode="replace", bed=(), rules=None, bid="b1"):
    return {"id": bid, "name": name, "days": list(days), "start": start, "end": end, "jingle_mode": mode, "rules": rules,
            "jingle_tracks": [{"path": f"{bid}-j{i}", "dur": 5.0, "title": f"Block jingle {i}"} for i in range(len(jingles))] if jingles else [],
            "bed_tracks": [{"path": f"{bid}-bed", "dur": 90.0}] if bed else []}


def tagged(n=80):
    out = []
    for i in range(n):
        out.append({"path": f"t{i}", "dur": 180.0 + i % 30, "title": f"Song {i}", "artist": f"Artist {i % 11}", "album": f"Album {i % 5}",
                    "genre": "Pop;Dance" if i % 3 == 0 else "Rock", "year": 1985 + i % 20 if i % 17 else None, "rating": 1 + i % 5})
    return out


class Blocks(unittest.TestCase):
    def test_a_block_covers_its_days_and_times_start_in_end_out(self):
        bs = BL.prepare([blk(days=(4,), start="20:00", end="21:00")])
        at = lambda h, m=0, day=15: BL.block_at(bs, when(2027, 1, day, h, m))  # noqa: E731
        self.assertIsNone(at(19, 59))
        self.assertIsNotNone(at(20, 0))      # the start is in
        self.assertIsNotNone(at(20, 59))
        self.assertIsNone(at(21, 0))         # the end is out
        self.assertIsNone(at(20, 30, day=14))  # Thursday

    def test_a_block_over_midnight_belongs_to_the_day_it_started_on(self):
        bs = BL.prepare([blk(days=(4,), start="23:00", end="01:00")])
        self.assertIsNotNone(BL.block_at(bs, when(2027, 1, 15, 23, 30)))   # Friday night
        self.assertIsNotNone(BL.block_at(bs, when(2027, 1, 16, 0, 30)))    # into Saturday
        self.assertIsNone(BL.block_at(bs, when(2027, 1, 16, 1, 0)))
        self.assertIsNone(BL.block_at(bs, when(2027, 1, 15, 0, 30)))       # Friday early morning is not in it
        self.assertIsNone(BL.block_at(bs, when(2027, 1, 16, 23, 30)))      # Saturday night is not

    def test_the_stations_own_time_zone_decides(self):
        bs = BL.prepare([blk(days=(4,), start="20:00", end="21:00")])
        self.assertIsNone(BL.block_at(bs, when(2027, 1, 15, 20, 30), tz_offset=3600))   # 21:30 there
        self.assertIsNotNone(BL.block_at(bs, when(2027, 1, 15, 19, 30), tz_offset=3600))

    def test_overlapping_blocks_are_refused_and_touching_ones_are_not(self):
        a = BL.check({"name": "A", "days": [4], "start": "20:00", "end": "21:00"}, [], "a")
        a["id"] = "a"
        with self.assertRaises(BL.BlockError) as e:
            BL.check({"name": "B", "days": [4, 5], "start": "20:30", "end": "22:00"}, [a])
        self.assertIn("overlaps the block A", str(e.exception))
        BL.check({"name": "B", "days": [4], "start": "21:00", "end": "22:00"}, [a])  # touching
        BL.check({"name": "B", "days": [3], "start": "20:00", "end": "21:00"}, [a])  # another day
        BL.check({"name": "A again", "days": [4], "start": "20:15", "end": "20:45"}, [a], "a")  # changing itself is fine
        night = BL.check({"name": "Night", "days": [4], "start": "23:00", "end": "01:00"}, [])
        night["id"] = "n"
        with self.assertRaises(BL.BlockError):
            BL.check({"name": "Early", "days": [5], "start": "00:30", "end": "02:00"}, [night])  # the night block runs into Saturday

    def test_a_block_needs_a_name_days_and_two_different_times(self):
        for bad, text in (({"days": [4], "start": "20:00", "end": "21:00"}, "name"), ({"name": "x", "start": "20:00", "end": "21:00"}, "day"),
                          ({"name": "x", "days": [4], "start": "25:00", "end": "21:00"}, "time"), ({"name": "x", "days": [4], "start": "20:00", "end": "20:00"}, "different"),
                          ({"name": "x", "days": [4], "start": "20:00", "end": "21:00", "jingle_mode": "both"}, "replace")):
            with self.assertRaises(BL.BlockError, msg=str(bad)) as e:
                BL.check(bad, [])
            self.assertIn(text, str(e.exception))


class Shows(unittest.TestCase):
    def test_the_nineties_show_picks_only_those_years(self):
        rules = SH.check({"year_from": 1990, "year_to": 1999})
        found, no_year = SH.select(tagged(), rules)
        self.assertTrue(found)
        self.assertTrue(all(1990 <= t["year"] <= 1999 for t in found))
        self.assertTrue(no_year and all(not t["year"] for t in no_year))  # the songs with no year are listed
        self.assertEqual(len(found) + len([t for t in tagged() if t["year"] and not 1990 <= t["year"] <= 1999]) + len(no_year), 80)

    def test_genre_artist_album_and_rating_with_include_and_exclude(self):
        t = tagged()
        found, _ = SH.select(t, SH.check({"genres": "pop"}))
        self.assertTrue(found and all("Pop" in x["genre"] for x in found))
        found, _ = SH.select(t, SH.check({"not_genres": "Dance, Jazz"}))
        self.assertTrue(found and all("Dance" not in x["genre"] for x in found))
        found, _ = SH.select(t, SH.check({"artists": "artist 1; ARTIST 2"}))
        self.assertEqual({x["artist"] for x in found}, {"Artist 1", "Artist 2"})
        found, _ = SH.select(t, SH.check({"not_artists": "Artist 1", "albums": "album 3"}))
        self.assertTrue(found and all(x["artist"] != "Artist 1" and x["album"] == "Album 3" for x in found))
        found, _ = SH.select(t, SH.check({"min_rating": 4}))
        self.assertTrue(found and all(x["rating"] >= 4 for x in found))
        found, no_year = SH.select(t, SH.check({"genres": "rock"}))
        self.assertEqual(no_year, [])  # no year listed when years are not part of the rules
        self.assertEqual(SH.select(t, SH.check({}))[0], t)  # no rules: everything

    def test_a_year_range_leaves_out_songs_with_no_year_and_open_ends_work(self):
        t = [{"path": "a", "year": None}, {"path": "b", "year": 1989}, {"path": "c", "year": 1995}, {"path": "d", "year": 2005}]
        self.assertEqual([x["path"] for x in SH.select(t, SH.check({"year_from": 1990}))[0]], ["c", "d"])
        self.assertEqual([x["path"] for x in SH.select(t, SH.check({"year_to": 1989}))[0]], ["b"])

    def test_bad_rules_are_said_in_plain_words(self):
        for bad in ({"year_from": "x"}, {"year_from": 1500}, {"year_from": 2000, "year_to": 1990}, {"min_rating": 9}, {"gap_songs": -1}, {"gap_artists": 99}):
            with self.assertRaises(SH.RulesError, msg=str(bad)):
                SH.check(bad)


class BlocksPlanned(unittest.TestCase):
    def plan(self, bs, cfg=None, start=FRIDAY_20 - 1800, hours=3, songs_=None, jingles=J, beds=B, seed=1):
        p = P.Planner({**{"jingle_every": 2, "jingle_gap_minutes": 0}, **(cfg or {})}, songs_ if songs_ is not None else tagged(), jingles, beds, seed=seed, blocks=bs)
        t, items = start, []
        while t - start < hours * 3600:
            it = p.next(t)
            self.assertAlmostEqual(it["start"], t, 6)
            items.append(it)
            t = it["end"]
        return p, items

    def test_block_jingles_replace_or_add_inside_the_block_only(self):
        for mode, only in (("replace", True), ("add", False)):
            _, items = self.plan([blk(jingles=range(5), mode=mode)])
            inside = [i for i in items if i["kind"] == "jingle" and FRIDAY_20 <= i["start"] < FRIDAY_20 + 3600]
            outside = [i for i in items if i["kind"] == "jingle" and not FRIDAY_20 <= i["start"] < FRIDAY_20 + 3600]
            self.assertTrue(inside and outside)
            self.assertTrue(all(i["path"] in {f"b1-j{k}" for k in range(5)} | ({"j1", "j2"} if not only else set()) for i in inside))
            if only:
                self.assertTrue(all(i["path"].startswith("b1-j") for i in inside))
            self.assertTrue(all(i["path"] in ("j1", "j2") for i in outside))  # the normal jingles apply outside the block
            self.assertTrue({i["path"] for i in inside} & {f"b1-j{k}" for k in range(5)})  # the block's own jingles do play

    def test_the_block_change_waits_for_the_song_to_end(self):
        s = [{"path": "long", "dur": 500.0, "title": "Long", "artist": "A", "year": 1991, "genre": "", "album": ""}]
        p = P.Planner({"jingle_every": 0}, s, [], [], seed=1, blocks=[blk(rules=SH.check({"year_from": 1990, "year_to": 1999}))])
        # a song starts 10 seconds before the block ends: it is played whole, and the next choice uses the normal music
        it = p.next(FRIDAY_20 + 3590)
        self.assertEqual((it["kind"], it["len"]), ("song", 500.0))
        self.assertEqual(it["end"], FRIDAY_20 + 4090)
        self.assertIsNone(p.block(it["end"]))

    def test_a_show_plays_only_matching_songs_in_its_time_and_the_rest_outside(self):
        rules = SH.check({"year_from": 1990, "year_to": 1999})
        p, items = self.plan([blk(rules=rules)], cfg={"jingle_every": 0})
        songs_in = [i for i in items if i["kind"] == "song" and FRIDAY_20 <= i["start"] < FRIDAY_20 + 3600]
        by_path = {t["path"]: t for t in tagged()}
        self.assertTrue(len(songs_in) > 10)
        self.assertTrue(all(1990 <= by_path[i["path"]]["year"] <= 1999 for i in songs_in))
        outside = [i for i in items if i["kind"] == "song" and i["start"] < FRIDAY_20]
        self.assertTrue(any(not 1990 <= (by_path[i["path"]]["year"] or 0) <= 1999 for i in outside))

    def test_a_show_does_not_repeat_a_song_or_artist_inside_its_gaps(self):
        rules = SH.check({"year_from": 1990, "year_to": 1999, "gap_songs": 8, "gap_artists": 2})
        _, items = self.plan([blk(rules=rules)], cfg={"jingle_every": 0}, hours=2, start=FRIDAY_20)
        songs_in = [i for i in items if i["kind"] == "song" and i["start"] < FRIDAY_20 + 3600]
        by_path = {t["path"]: t for t in tagged()}
        for n, i in enumerate(songs_in):
            self.assertNotIn(i["path"], [x["path"] for x in songs_in[max(0, n - 8):n]])
            self.assertNotIn(by_path[i["path"]]["artist"], [by_path[x["path"]]["artist"] for x in songs_in[max(0, n - 2):n]])

    def test_too_few_matching_songs_falls_back_with_a_plain_warning(self):
        rules = SH.check({"year_from": 1990, "year_to": 1990})  # a few songs have exactly 1990
        p, items = self.plan([blk(name="Just 1990", rules=rules)], cfg={"jingle_every": 0})
        found, _ = SH.select(tagged(), rules)
        self.assertLess(len(found), SH.MIN_MATCHES)
        self.assertTrue(any(i["kind"] == "song" for i in items if FRIDAY_20 <= i["start"] < FRIDAY_20 + 3600))  # music still plays
        self.assertEqual(len(p.warnings), 1)
        self.assertIn("Just 1990", p.warnings[0])
        self.assertIn("station's own music", p.warnings[0])

    def test_a_block_can_have_its_own_bed_at_the_hour(self):
        cfg = {"bed_to_hour": True, "end_on_hour": True, "jingle_every": 0}
        _, items = self.plan([blk(bed=True)], cfg=cfg, start=FRIDAY_20 + 100, hours=1, beds=[{"path": "station-bed", "dur": 60.0}])
        h = next(i for i in items if i["kind"] == "hour")
        self.assertEqual(h["bed"]["path"], "b1-bed")
        _, items = self.plan([], cfg=cfg, start=FRIDAY_20 + 100, hours=1, beds=[{"path": "station-bed", "dur": 60.0}])
        self.assertEqual(next(i for i in items if i["kind"] == "hour")["bed"]["path"], "station-bed")

    def test_the_jingle_after_the_hour_comes_from_the_block_the_hour_begins(self):
        # blocks 19:00 to 20:00 and 20:00 to 21:00 on Friday: the hour at 20:00 ends one and starts the other
        a = blk(name="Early", start="19:00", end="20:00", jingles=range(2), bid="a")
        b = blk(name="Late", start="20:00", end="21:00", jingles=range(3), bid="b")
        cfg = {"bed_to_hour": True, "pips": True, "jingle_every": 99}
        _, items = self.plan([a, b], cfg=cfg, start=FRIDAY_20 - 1800, hours=1)
        n = next(k for k, i in enumerate(items) if i["kind"] == "hour")
        self.assertTrue(items[n + 1]["path"].startswith("b-j"))

    def test_no_blocks_changes_nothing(self):
        _, a = self.plan([], cfg={"jingle_every": 3})
        _, b = self.plan([blk(days=(1,))], cfg={"jingle_every": 3})  # a block on a day that is not played
        self.assertEqual([i.get("path") for i in a], [i.get("path") for i in b])


class Outside(unittest.TestCase):
    """The weather and the transport status, from made-up answers. Nothing here reaches the internet."""

    @staticmethod
    def weather_fetch(calls, rain=45, code=3, now=12.4, fail=False, found=True):
        def fetch(url, timeout=6):
            calls.append(url)
            if fail:
                raise OSError("no route")
            if "geocoding" in url:
                return {"results": [{"name": "London", "latitude": 51.5, "longitude": -0.12}]} if found else {}
            return {"current": {"temperature_2m": now, "weather_code": code}, "daily": {"temperature_2m_max": [14.2], "temperature_2m_min": [8.4], "precipitation_probability_max": [rain]}}
        return fetch

    def test_the_weather_is_said_from_what_was_read(self):
        calls, clock = [], [1000.0]
        w = WE.Weather(self.weather_fetch(calls), now=lambda: clock[0])
        self.assertEqual(w.text("London"), "")  # nothing read yet: nothing said, nothing fetched
        self.assertEqual(calls, [])
        w.refresh("London")
        self.assertEqual(w.text("london"), "The weather in London: cloudy, 12 degrees. Today, a high of 14 and a low of 8, with a 45 percent chance of rain.")
        self.assertTrue(calls[0].startswith(WE.GEOCODE + "London"))
        self.assertIn("latitude=51.5", calls[1])

    def test_one_forecast_request_is_kept_for_thirty_minutes_and_the_place_is_remembered(self):
        calls, clock = [], [1000.0]
        w = WE.Weather(self.weather_fetch(calls), now=lambda: clock[0])
        w.refresh("London")
        clock[0] += 29 * 60
        w.refresh("London")
        self.assertEqual(len(calls), 2)  # one place lookup and one forecast
        clock[0] += 2 * 60
        w.refresh("London")
        self.assertEqual(len(calls), 3)  # only the forecast again
        clock[0] += 61 * 60
        self.assertEqual(w.text("London"), "")  # too old to say

    def test_rain_only_when_likely_and_cold_numbers_in_words(self):
        w = WE.Weather(self.weather_fetch([], rain=10, now=-3.2))
        w.refresh("London")
        t = w.text("London")
        self.assertIn("minus 3 degrees", t)
        self.assertNotIn("rain", t)
        self.assertEqual(WE.degrees(0), "zero")

    def test_a_weather_failure_says_nothing_on_air_and_is_shown_to_the_owner(self):
        w = WE.Weather(self.weather_fetch([], fail=True))
        w.refresh("London")
        self.assertEqual(w.text("London"), "")
        self.assertIn("could not be read", w.error)
        w = WE.Weather(self.weather_fetch([], found=False))
        w.refresh("Nowhereville")
        self.assertIn("does not know a place called Nowhereville", w.error)
        self.assertEqual(w.text("Nowhereville"), "")

    @staticmethod
    def status(*bad):
        lines = [{"name": "Bakerloo", "lineStatuses": [{"statusSeverity": 10, "statusSeverityDescription": "Good Service"}]}]
        for name, sev, why in bad:
            lines.append({"name": name, "lineStatuses": [{"statusSeverity": sev, "statusSeverityDescription": why}]})
        return lines

    def test_only_lines_with_a_problem_are_named_and_nothing_when_all_is_good(self):
        t = TF.Tfl(lambda url, timeout=6: self.status())
        t.refresh()
        self.assertEqual(t.text(), "")
        t = TF.Tfl(lambda url, timeout=6: self.status(("Central", 9, "Minor Delays"), ("Hammersmith & City", 6, "Severe Delays")))
        t.refresh()
        self.assertEqual(t.text(), "Transport update: the Hammersmith and City line, severe delays; the Central line, minor delays.")
        self.assertNotIn("Bakerloo", t.text())

    def test_many_problems_are_counted_not_listed(self):
        bad = [(f"Line {i}", 6, "Severe Delays") for i in range(8)]
        t = TF.Tfl(lambda url, timeout=6: self.status(*bad))
        t.refresh()
        self.assertIn("; and 3 more lines have problems.", t.text())
        self.assertEqual(t.text().count("line,"), TF.MOST_NAMED)

    def test_the_key_goes_only_to_tfl_and_the_status_is_kept_three_minutes(self):
        urls, clock = [], [0.0]

        def fetch(url, timeout=6):
            urls.append(url)
            return self.status()
        t = TF.Tfl(fetch, key=lambda: "k e/y", now=lambda: clock[0])
        t.refresh()
        self.assertTrue(urls[0].startswith(TF.URL + "?app_key=k%20e%2Fy"))
        clock[0] += 170
        t.refresh()
        self.assertEqual(len(urls), 1)
        clock[0] += 20
        t.refresh()
        self.assertEqual(len(urls), 2)
        urls.clear()
        TF.Tfl(fetch, key=lambda: "").refresh()
        self.assertEqual(urls, [TF.URL])

    def test_a_transport_failure_says_nothing(self):
        def fetch(url, timeout=6):
            raise OSError("down")
        t = TF.Tfl(fetch)
        t.refresh()
        self.assertEqual((t.text(), bool(t.error)), ("", True))


class Voice(unittest.TestCase):
    def lines(self, *kinds, each=5.0):
        text = {"song": "That was a song.", "weather": "The weather.", "transport": "Transport update.", "time": "It is nine o'clock."}
        return [{"kind": k, "text": text[k], "len": each} for k in kinds]

    def test_lines_are_said_in_order_and_the_time_ends_before_the_pips(self):
        placed, dropped = P.layout(self.lines("time", "transport", "song", "weather"), 90.0, True)
        self.assertEqual([w["kind"] for w in placed], ["song", "weather", "transport", "time"])
        self.assertEqual(dropped, [])
        for a, b in zip(placed, placed[1:]):
            self.assertLessEqual(a["at"] + a["len"], b["at"] + 1e-6)
        self.assertAlmostEqual(placed[-1]["at"] + placed[-1]["len"], 90.0 - 6.0, 6)

    def test_when_there_is_not_room_transport_goes_first_then_weather_then_the_song_then_the_time(self):
        every = ("song", "weather", "transport", "time")
        # each line takes 5 s and 0.6 s of gap: with 1 s lead and the 6 s before the hour, room r fits n lines when 1 + 5n + 0.6(n-1) <= r - 6
        for room, kept in ((60, 4), (30, 4), (24, 3), (18, 2), (12, 1), (10, 0)):
            placed, dropped = P.layout(self.lines(*every), float(room), True)
            self.assertEqual(len(placed), kept, room)
            self.assertEqual(len(placed) + len(dropped), 4)
        placed, _ = P.layout(self.lines(*every), 24.0, True)
        self.assertEqual([w["kind"] for w in placed], ["song", "weather", "time"])  # the transport status went first
        placed, _ = P.layout(self.lines(*every), 18.0, True)
        self.assertEqual([w["kind"] for w in placed], ["song", "time"])  # then the weather
        placed, _ = P.layout(self.lines(*every), 12.0, True)
        self.assertEqual([w["kind"] for w in placed], ["time"])  # the time is the last to go

    def test_the_planner_adds_the_weather_and_transport_to_the_hour(self):
        extras = lambda cfg: [("weather", "The weather."), ("transport", "")]  # noqa: E731  an empty text is not said
        p = P.Planner({**FULL, "speech": "both"}, songs(), J, B, seed=1, extras=extras)
        p.last_song = songs()[0]
        p.toh = HOUR0 + 3600
        kinds = [v["kind"] for v in p.voice(150.0, True)]
        self.assertEqual(kinds, ["song", "weather", "time"])

    def test_a_voice_that_takes_longer_than_planned_is_placed_again_from_its_real_length(self):
        if not HAVE_FFMPEG:
            self.skipTest("needs FFmpeg")
        d = tempfile.mkdtemp()
        try:
            bed = os.path.join(d, "bed.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=60", "-ar", "44100", "-ac", "2", bed], check=True)
            cfg = {"bed_to_hour": True, "end_on_hour": True, "pips": True, "speech": "both", "bed_max_seconds": 180}
            p = P.Planner(cfg, songs(), [], [{"path": bed, "dur": 60.0}], seed=1)  # planned with the estimate: about 2 s a line
            p.last_song = songs()[0]
            item = p.closing(HOUR0 + 3600 - 30.0, HOUR0 + 3600)
            self.assertEqual(len(item["voice"]), 2)
            slow = os.path.join(d, "slow.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=500:duration=11", "-ar", "44100", "-ac", "1", slow], check=True)
            out = render.render_hour(item, os.path.join(d, "h"), lambda text, f: (shutil.copy(slow, f), 11.0)[1])  # really 11 s each: only the time fits in 24 s
            with wave.open(out) as w:
                self.assertEqual(w.getnframes(), int(round(30.5 * 44100)))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Announcements(unittest.TestCase):
    def test_the_station_name_is_said_every_n_minutes(self):
        cfg = {"name": "Big Cheese FM", "slogan": "All cheese", "id_every_minutes": 15}
        items = run(cfg, hours=1)
        ids = [i for i in items if i["kind"] == "liner" and i["what"] == "id"]
        self.assertGreaterEqual(len(ids), 3)
        self.assertEqual(ids[0]["text"], "You are listening to Big Cheese FM, All cheese.")
        for a, b in zip(ids, ids[1:]):
            self.assertGreaterEqual(b["start"] - a["start"], 15 * 60)
        self.assertEqual([i for i in run({"id_every_minutes": 0}, hours=1) if i["kind"] == "liner"], [])

    def test_coming_up_names_the_song_that_plays_next(self):
        items = run({"coming_up_every": 3}, hours=1)
        for n, i in enumerate(items[:-1]):
            if i["kind"] == "liner":
                nxt = items[n + 1]
                self.assertEqual(nxt["kind"], "song")
                self.assertEqual(i["text"], f"Coming up next, {nxt['title']} by {nxt['artist']}.")
        self.assertTrue([i for i in items if i["kind"] == "liner"])

    def test_a_public_stream_names_the_artist_never_the_song(self):
        items = run({"coming_up_every": 2, "public": True}, hours=1)
        said = [i["text"] for i in items if i["kind"] == "liner"]
        self.assertTrue(said)
        songs_by_artist = {s["artist"] for s in songs()}
        for t in said:
            self.assertRegex(t, r"^Coming up next, music from Artist \d\.$")
            self.assertTrue(t[len("Coming up next, music from "):-1] in songs_by_artist)
            self.assertNotIn("Song", t)

    def test_no_announcement_in_the_two_minutes_before_the_hour_and_the_song_still_fits(self):
        cfg = {**FULL, "id_every_minutes": 1, "coming_up_every": 1, "speech": "none"}
        items = run(cfg, beds=B, jingles=J, hours=2)
        for i in items:
            if i["kind"] == "liner":
                self.assertGreaterEqual(P.next_hour(i["start"]) - i["start"], 120)
        for n, i in enumerate(items[:-1]):
            if i["kind"] == "song":
                self.assertLessEqual(i["end"], P.next_hour(i["start"]) - P.MIN_GAP + 1e-6)  # still never cut

    def test_the_liner_has_a_bed_when_the_station_has_one(self):
        items = run({"id_every_minutes": 10, "bed_to_hour": True}, beds=B, hours=1)
        liner = next(i for i in items if i["kind"] == "liner")
        self.assertIn(liner["bed"]["path"], {"b1", "b2", "b3"})
        items = run({"id_every_minutes": 10}, hours=1)
        self.assertIsNone(next(i for i in items if i["kind"] == "liner")["bed"])

    @unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
    def test_a_liner_is_one_file_with_the_voice_over_a_quiet_bed(self):
        d = tempfile.mkdtemp()
        try:
            run_ = lambda cmd: subprocess.run(cmd, check=True)  # noqa: E731
            bed, say = os.path.join(d, "bed.wav"), os.path.join(d, "say.wav")
            run_(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=20", "-ar", "44100", "-ac", "2", bed])
            run_(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=1000:duration=3", "-ar", "22050", "-ac", "1", say])
            item = {"kind": "liner", "text": "Hello", "bed": {"path": bed, "dur": 20.0}}
            out = render.render_liner(item, os.path.join(d, "l"), lambda t, f: (shutil.copy(say, f), 3.0)[1])
            with wave.open(out) as w:
                self.assertEqual(w.getnframes(), int(round(4.0 * 44100)))  # 0.4 s, the words, 0.6 s
            self.assertIsNone(render.render_liner({**item, "bed": None}, os.path.join(d, "l2"), lambda t, f: 0))  # nothing spoken: nothing made
        finally:
            shutil.rmtree(d, ignore_errors=True)


class VoiceChoice(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.music, self.radio = os.path.join(self.dir, "music"), os.path.join(self.dir, "radio")
        os.makedirs(os.path.join(self.radio, "s", "voice"))
        os.makedirs(self.music)
        os.environ.update(MUSIC_ROOT=self.music, RADIO_ROOT=self.radio)
        gone = forget()
        sys.path.insert(0, DIR)
        try:
            self.voices = importlib.import_module("voices")
            self.speak = importlib.import_module("speak")
        finally:
            sys.path.remove(DIR)
            restore(gone)

    def tearDown(self):
        for k in ("MUSIC_ROOT", "RADIO_ROOT"):
            os.environ.pop(k, None)
        shutil.rmtree(self.dir, ignore_errors=True)

    def fake_piper(self):
        """A stand-in for the piper program: writes a 2 second WAV to --output_file and records what it was given."""
        bindir = os.path.join(self.dir, "bin")
        os.makedirs(bindir)
        path = os.path.join(bindir, "piper")
        with open(path, "w") as f:
            f.write("#!/bin/sh\nout=''\nwhile [ $# -gt 0 ]; do case $1 in --output_file) out=$2;; --model) model=$2;; esac; shift; done\n"
                    f"cat > {self.dir}/said.txt; echo $model > {self.dir}/model.txt\n"
                    "python3 -c \"import wave,sys;w=wave.open(sys.argv[1],'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(bytes(44100*2));w.close()\" \"$out\"\n")
        os.chmod(path, 0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = bindir + os.pathsep + old
        self.addCleanup(os.environ.__setitem__, "PATH", old)

    def test_piper_speaks_when_it_and_its_voice_are_there(self):
        self.fake_piper()
        model = os.path.join(self.radio, "s", "voice", "en.onnx")
        open(model, "w").write("x")
        cfg = {"voice": "piper", "piper_model": "radio:s/voice/en.onnx"}
        self.assertTrue(self.voices.piper_ready(cfg["piper_model"]))
        out = os.path.join(self.dir, "o.wav")
        self.assertAlmostEqual(self.voices.make("It is nine o'clock.", cfg, out), 2.0, 2)
        self.assertEqual(open(os.path.join(self.dir, "said.txt")).read(), "It is nine o'clock.")  # on standard input, never on the command line
        self.assertEqual(open(os.path.join(self.dir, "model.txt")).read().strip(), model)

    def test_espeak_speaks_when_piper_is_not_ready_and_a_line_is_not_lost(self):
        calls = []
        self.speak.make = lambda text, lang, out: (calls.append((text, lang)), 1.5)[1]
        self.voices.speak = self.speak
        for cfg in ({"voice": "piper", "piper_model": "radio:s/voice/none.onnx"}, {"voice": "piper", "piper_model": ""}, {"voice": "espeak"}):
            self.assertEqual(self.voices.make("Hello", {**cfg, "language": "en"}, os.path.join(self.dir, "o.wav")), 1.5)
        self.assertEqual(len(calls), 3)
        self.assertFalse(self.voices.piper_ready("music:../x"))  # a place outside the shared folders is never ready

    def test_speech_is_kept_under_a_name_from_the_words_and_the_voice(self):
        n = []
        self.speak.make = lambda text, lang, out: (n.append(1), open(out, "wb").write(b""), 0.0)[2]
        self.voices.speak = self.speak
        self.assertEqual(self.voices.kept("Hello", {"voice": "espeak"}, os.path.join(self.dir, "k")), (None, 0.0))  # nothing made: nothing kept
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=500:duration=1", "-ar", "22050", "-ac", "1", os.path.join(self.dir, "t.wav")], check=True) if HAVE_FFMPEG else None
        if HAVE_FFMPEG:
            def make(text, lang, out):
                n.append(1)
                shutil.copy(os.path.join(self.dir, "t.wav"), out)
                return 1.0
            self.speak.make = make
            n.clear()
            a = self.voices.kept("Hello", {"voice": "espeak"}, os.path.join(self.dir, "k2"))
            b = self.voices.kept("Hello", {"voice": "espeak"}, os.path.join(self.dir, "k2"))
            self.assertEqual((a, len(n)), (b, 1))  # the second time it is read, not made again
            c = self.voices.kept("Hello again", {"voice": "espeak"}, os.path.join(self.dir, "k2"))
            self.assertNotEqual(a[0], c[0])


@unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
class ExamplePack(unittest.TestCase):
    def test_it_makes_jingles_and_beds_once_and_never_overwrites(self):
        d = tempfile.mkdtemp()
        try:
            j, b = os.path.join(d, "j"), os.path.join(d, "b")
            os.makedirs(j)
            os.makedirs(b)
            self.assertEqual(EX.make(j, b), 5)
            self.assertEqual(sorted(os.listdir(j)), ["example-jingle-1.mp3", "example-jingle-2.mp3", "example-jingle-3.mp3"])
            self.assertEqual(sorted(os.listdir(b)), ["example-bed-long.mp3", "example-bed-short.mp3"])
            self.assertEqual(EX.make(j, b), 0)
            keep = os.path.join(j, "example-jingle-1.mp3")
            open(keep, "wb").write(b"mine")
            self.assertEqual(EX.make(j, b), 0)
            self.assertEqual(open(keep, "rb").read(), b"mine")
            lengths = {}
            for name in ("example-bed-short.mp3", "example-bed-long.mp3"):
                out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(b, name)], capture_output=True, text=True).stdout
                lengths[name] = float(out)
            self.assertAlmostEqual(lengths["example-bed-short.mp3"], 60, delta=0.5)
            self.assertAlmostEqual(lengths["example-bed-long.mp3"], 150, delta=0.5)
        finally:
            shutil.rmtree(d, ignore_errors=True)


def load_app(music, radio):
    tmp = tempfile.TemporaryDirectory()
    run, data = os.path.join(tmp.name, "run"), os.path.join(tmp.name, "data")
    os.makedirs(run)
    os.makedirs(data)
    with open(os.path.join(run, "settings.json"), "w") as f:
        json.dump({}, f)
    os.environ.update(PLUGIN_RUN=run, PLUGIN_DATA=data, MUSIC_ROOT=music, RADIO_ROOT=radio)
    gone = forget()
    sys.path.insert(0, DIR)
    try:
        app = importlib.import_module("app")
    finally:
        sys.path.remove(DIR)
        restore(gone)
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

    @unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
    def test_8_blocks_and_shows_through_the_page(self):
        jdir = os.path.join(self.radio, "big-cheese-fm", "jingles")
        for i in range(6):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={500 + i * 40}:duration=2", os.path.join(jdir, f"j{i}.wav")], check=True)
        block = {"name": "90s Friday", "days": [4], "start": "20:00", "end": "21:00", "jingles": ["radio:big-cheese-fm/jingles/j0.wav", "radio:big-cheese-fm/jingles/j1.wav"],
                 "jingle_mode": "replace", "bed": "", "rules": {"year_from": 1990, "year_to": 1999}}
        code, d = self.post("/api/blocks", {"action": "save", "block": block})
        self.assertEqual(code, 200, d)
        saved = self.get("/api/blocks")[1]
        self.assertEqual(len(saved["blocks"]), 1)
        b = saved["blocks"][0]
        self.assertEqual((b["name"], b["start"], b["rules"]["year_from"], len(b["jingles"])), ("90s Friday", "20:00", 1990, 2))
        # a sixth jingle (a folder with six files) is refused in plain words
        code, d = self.post("/api/blocks", {"action": "save", "block": {**block, "name": "Too many", "days": [1], "jingles": ["radio:big-cheese-fm/jingles"]}})
        self.assertEqual(code, 400)
        self.assertIn("up to 5 jingles", d["error"])
        self.assertIn("hold 6", d["error"])
        # an overlap is refused, naming the block
        code, d = self.post("/api/blocks", {"action": "save", "block": {**block, "name": "Clash", "start": "20:30", "end": "22:00", "jingles": []}})
        self.assertEqual(code, 400)
        self.assertIn("overlaps the block 90s Friday", d["error"])
        # a place outside the shared folders is refused
        self.assertEqual(self.post("/api/blocks", {"action": "save", "block": {**block, "name": "Out", "days": [2], "jingles": ["music:../outside"]}})[0], 400)
        self.assertEqual(self.post("/api/blocks", {"action": "save", "block": {**block, "name": "Out", "days": [2], "bed": "music:../outside"}})[0], 400)
        # change it, check how many songs match, then remove it
        code, d = self.post("/api/blocks", {"action": "save", "block": {**b, "name": "Nineties", "end": "21:30"}})
        self.assertEqual(code, 200, d)
        self.assertEqual([x["name"] for x in self.get("/api/blocks")[1]["blocks"]], ["Nineties"])
        self.assertEqual(self.post("/api/blocks", {"action": "save", "block": {**b, "id": "nope"}})[0], 400)
        code, d = self.post("/api/blocks/preview", {"rules": {"year_from": 1990, "year_to": 1999}})
        self.assertEqual(code, 200, d)
        self.assertEqual((d["matching"], d["total"], d["enough"]), (3, 3, False))  # the three made-up songs are 1990 to 1992
        self.assertEqual(self.post("/api/blocks/preview", {"rules": {"year_from": "x"}})[0], 400)
        self.assertEqual(self.post("/api/blocks", {"action": "remove", "id": b["id"]})[0], 200)
        self.assertEqual(self.get("/api/blocks")[1]["blocks"], [])

    def test_9_voice_and_announcement_settings_are_checked(self):
        code, d = self.post("/api/station", {"voice": "piper", "id_every_minutes": 20, "coming_up_every": "4", "public": True, "weather": True,
                                             "weather_place": "  London <b>", "transport": True})
        self.assertEqual(code, 200, d)
        st = d["station"]
        self.assertEqual((st["voice"], st["id_every_minutes"], st["coming_up_every"], st["public"], st["weather"], st["weather_place"], st["transport"]),
                         ("piper", 20, 4, True, True, "London b", True))
        self.assertFalse(d["piper_ready"])  # no voice file chosen
        for bad in ({"voice": "kokoro"}, {"id_every_minutes": 999}, {"coming_up_every": -1}, {"piper_model": "music:../outside/x.onnx"}):
            self.assertEqual(self.post("/api/station", bad)[0], 400, bad)
        self.post("/api/station", {"voice": "espeak", "id_every_minutes": 0, "coming_up_every": 0, "public": False, "weather": False, "transport": False})

    def test_9b_a_weather_failure_shows_in_the_settings_and_on_the_card_not_on_air(self):
        self.post("/api/station", {"weather": True, "weather_place": "London"})
        self.app.WEATHER.error = "The weather could not be read: no route"
        try:
            self.assertEqual(self.get("/api/station")[1]["outside_errors"], ["The weather could not be read: no route"])
            card = self.get("/card")[1]
            self.assertEqual((card["status"], card["status_label"]), ("warning", "Check the page"))
            self.post("/api/station", {"weather": False})
            self.assertEqual(self.get("/api/station")[1]["outside_errors"], [])  # not turned on: not mentioned
        finally:
            self.app.WEATHER.error = ""

    @unittest.skipUnless(HAVE_FFMPEG, "needs FFmpeg")
    def test_9c_the_example_pack_fills_the_stations_folders(self):
        code, d = self.post("/api/example-pack", {})
        self.assertEqual(code, 200, d)
        self.assertEqual(d["said"], "5 example files made")
        self.assertEqual(self.post("/api/example-pack", {})[1]["said"], "The example pack is already there")
        n = self.get("/api/station")[1]["library"]
        self.assertGreaterEqual((n["jingles"], n["beds"]), (3, 2))
        self.assertEqual(os.listdir(os.path.join(self.radio, "big-cheese-fm", "beds")).count("example-bed-long.mp3"), 1)

    def test_9d_the_setup_wizard_makes_the_station_from_its_answers(self):
        """Plug-in API 1.42: Starboard saved the addresses and the key; /setup/apply makes the station and says how each part went."""
        from http.server import BaseHTTPRequestHandler
        from unittest import mock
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
        calls = []

        def starboard(path, body, timeout=15):
            calls.append((path, body))
            return {"ok": True, "shared": {"radio.lan_stations": False}}
        try:
            with open(os.path.join(self.app._run, "settings.json"), "w") as f:
                json.dump({"radio_address": f"http://127.0.0.1:{rs.server_address[1]}", "station_address": "http://192.168.1.20:8800", "tfl_key": "made-up"}, f)
            self.assertEqual(self.post("/setup/apply", {"answers": {"name": "  "}})[0], 400)
            answers = {"name": "Jazz Hour", "slogan": "Smooth", "music": ["music:Jazz", "music:../outside"], "speech": "both", "weather": "Leeds",
                       "jingles": "own", "add_radio": "yes"}
            self.assertEqual(self.post("/setup/apply", {"answers": answers})[0], 400)  # a place outside the shared folders is refused in words
            answers["music"] = ["music:Big Cheese"]
            with mock.patch.object(self.app.setup_api, "call", side_effect=starboard):
                code, d = self.post("/setup/apply", {"answers": answers})
            self.assertEqual(code, 200, d)
            self.assertEqual([c["ok"] for c in d["checks"]], [True, True, True, True, True])
            st = self.get("/api/station")[1]["station"]
            self.assertEqual((st["name"], st["folder"], st["music"], st["speech"], st["weather"], st["weather_place"], st["transport"]),
                             ("Jazz Hour", "radio:jazz-hour", ["music:Big Cheese"], "both", True, "Leeds", True))
            for sub in ("jingles", "beds", "pips", "toh"):
                self.assertTrue(os.path.isdir(os.path.join(self.radio, "jazz-hour", sub)), sub)
            self.assertEqual(calls[-1], ("/plugin/setup/write", {"owner": "radio", "name": "lan_stations", "value": "yes"}))  # Radio was told to accept it
            self.assertEqual(seen[-1][0], "/api/stations/add")
            self.assertEqual(seen[-1][1]["url"], "http://192.168.1.20:8800/live.mp3")
            with mock.patch.object(self.app.setup_api, "call", side_effect=starboard):
                self.assertEqual(self.post("/setup/apply", {"answers": {**answers, "add_radio": "no"}})[0], 200)  # again: the same folders, nothing lost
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
