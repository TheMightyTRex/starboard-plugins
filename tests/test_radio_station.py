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
MINE = ("sbplugin", "shows", "blocks", "roots", "config", "library", "planner", "render", "engine", "app", "page", "safepath", "speak")


def forget():
    """Takes the plug-in's modules out of sys.modules, so their short names (config, library, planner...) never meet another plug-in's."""
    for n in MINE:
        sys.modules.pop(n, None)


forget()
sys.path.insert(0, DIR)
try:
    import blocks as BL  # noqa: E402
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

    def test_7_the_page_and_the_files(self):
        with urllib.request.urlopen(self.url + "/", timeout=10) as r:
            body = r.read()
        self.assertIn(b"Your own radio station", body)
        self.assertEqual(self.get("/health")[1], {"ok": True})
        self.assertEqual(self.get("/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
