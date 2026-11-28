"""Create your own TV channel 0.20.0 (DASH-667): the part of a track for a short title clip (the messages, the limits, the real cut), credits,
kit.json with suggestions, the chooser's server side, the stream, and Export with the music I use (a round trip through the pack check)."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station_pack import load_app  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
sys.path.insert(0, os.path.join(ROOT, "tools", "tv_a11y"))
import credits  # noqa: E402
import kit  # noqa: E402
import pack  # noqa: E402
import pool  # noqa: E402
import stream  # noqa: E402
import trim  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
if HAS_FFMPEG:
    import fixtures  # noqa: E402


def messages(start, end, track=32, clip=5):
    try:
        trim.validate(start, end, track, clip)
    except trim.TrimError as e:
        return {x["field"]: x["message"] for x in e.errors}
    return {}


class TheMessages(unittest.TestCase):
    """Section 3.3 of the design: each message says what to do, with this track's and this clip's numbers."""

    def test_a_good_part(self):
        self.assertEqual(trim.validate("0:12", "0:17", 32, 5), (12, 17))
        self.assertEqual(trim.validate(" 0:00 ", "0:05", 32, 5), (0, 5))

    def test_both_given(self):
        self.assertEqual(messages("", "0:17"), {"from": "Enter a From time"})
        self.assertEqual(messages("0:12", None), {"to": "Enter a To time"})
        self.assertEqual(messages("", ""), {"from": "Enter a From time", "to": "Enter a To time"})

    def test_the_form(self):
        self.assertEqual(messages("12", "0:17")["from"], "Enter From as minutes and seconds, for example 0:12")
        self.assertEqual(messages("0:12", "0:7")["to"], "Enter To as minutes and seconds, for example 0:12")
        self.assertEqual(messages("0:75", "0:17")["from"], "Enter From as minutes and seconds, for example 0:12")
        self.assertEqual(messages("0:12.5", "0:17")["from"], "Enter From as minutes and seconds, for example 0:12")

    def test_inside_the_track(self):
        self.assertEqual(messages("0:32", "0:35")["from"], "From must be before the end of the track, 0:32")
        self.assertEqual(messages("0:31", "0:35")["to"], "To must be 0:32 or earlier, the end of the track")
        self.assertEqual(messages("0:27", "0:32"), {})  # the end itself is allowed for To
        self.assertEqual(messages("0:31", "0:32", 32, 5).get("to"), "The part must be at least 2 seconds long. Make To 0:33 or later")  # 1 s part

    def test_from_before_to(self):
        self.assertEqual(messages("0:10", "0:10")["to"], "To must be after From, which is 0:10")
        self.assertEqual(messages("0:10", "0:08")["to"], "To must be after From, which is 0:10")

    def test_the_shortest_part_is_two_seconds(self):
        self.assertEqual(messages("0:10", "0:11")["to"], "The part must be at least 2 seconds long. Make To 0:12 or later")
        self.assertEqual(messages("0:10", "0:12"), {})

    def test_the_longest_part_is_the_clip(self):
        self.assertEqual(messages("0:10", "0:16")["to"], "The part must be no longer than the 5 second clip. Make To 0:15 or earlier")
        self.assertEqual(messages("0:10", "0:15"), {})
        self.assertEqual(messages("0:00", "0:05", 32, 60 // 12), {})

    def test_one_message_for_each_field_at_most(self):
        got = messages("", "9:99")
        self.assertEqual(sorted(got), ["from", "to"])

    def test_words_and_the_default_part(self):
        self.assertEqual((trim.words(12), trim.words(75), trim.words(600)), ("0:12", "1:15", "10:00"))
        self.assertEqual(trim.whole_clip(32, 5), (0, 5))
        self.assertEqual(trim.whole_clip(3.9, 5), (0, 3))  # a short upload: the part runs to its end

    def test_repeat_is_for_a_clip_up_to_five_times_the_part(self):
        self.assertTrue(trim.can_repeat(2, 10))
        self.assertFalse(trim.can_repeat(2, 11))
        self.assertEqual(trim.fit_for(5, 5, "repeat"), "fade")  # nothing to fit
        self.assertEqual(trim.fit_for(3, 5, "fade"), "fade")
        self.assertEqual(trim.fit_for(3, 5, "repeat"), "repeat")
        with self.assertRaises(trim.TrimError):
            trim.fit_for(2, 12, "repeat")

    def test_the_change_line(self):
        self.assertEqual(trim.change_line(12, 17, "fade"), "Changes: part from 0:12 to 0:17, fades added.")
        self.assertEqual(trim.change_line(12, 15, "repeat"), "Changes: part from 0:12 to 0:15, repeated to fill the clip, fades added.")


class TheCommand(unittest.TestCase):
    def test_one_thread_fades_gain_and_the_length_of_the_clip(self):
        argv = trim.cut_args("/pool/t.m4a", 12, 17, 5.0, "fade", "/cuts/x.m4a", -1.5)
        self.assertEqual(argv[0], "ffmpeg")
        for opt in ("-threads", "-filter_threads", "-filter_complex_threads"):
            self.assertEqual(argv[argv.index(opt) + 1], "1")
        self.assertEqual(argv[argv.index("-ss") + 1], "12")
        self.assertEqual(argv[argv.index("-t") + 1], "5.000")  # the part
        af = argv[argv.index("-af") + 1]
        self.assertIn("afade=t=in:d=0.250", af)
        self.assertIn("afade=t=out:st=4.500:d=0.500", af)
        self.assertIn("volume=-1.5dB", af)
        self.assertIn("apad=whole_dur=5.000", af)
        self.assertEqual(argv[-2:], ["-y", "/cuts/x.m4a"])
        self.assertEqual(argv[argv.index("-b:a") + 1], "128k")

    def test_a_short_part_has_shorter_fades(self):
        af = trim.cut_args("t", 0, 2, 5.0, "fade", "o")[trim.cut_args("t", 0, 2, 5.0, "fade", "o").index("-af") + 1]
        self.assertIn("afade=t=in:d=0.250", af)
        self.assertIn("afade=t=out:st=1.500:d=0.500", af)
        tiny = trim.cut_args("t", 0, 1, 1.0, "fade", "o")
        self.assertIn("afade=t=in:d=0.250", tiny[tiny.index("-af") + 1])

    def test_repeat_joins_copies_with_a_blend(self):
        argv = trim.cut_args("t", 10, 13, 5.0, "repeat", "o")
        self.assertEqual(argv.count("-i"), 2)
        self.assertIn("acrossfade=d=0.1", argv[argv.index("-filter_complex") + 1])
        self.assertEqual(argv[argv.index("-t", len(argv) - 14) + 1], "5.000")
        long = trim.cut_args("t", 10, 12, 10.0, "repeat", "o")
        self.assertEqual(long.count("-i"), 6)
        self.assertEqual(long[long.index("-filter_complex") + 1].count("acrossfade"), 5)

    def test_the_name_changes_with_everything_that_went_into_it(self):
        base = trim.key_of("a" * 64, 12, 17, 5.0, "fade")
        self.assertEqual(base, trim.key_of("a" * 64, 12, 17, 5.0, "fade"))
        for other in (trim.key_of("b" * 64, 12, 17, 5.0, "fade"), trim.key_of("a" * 64, 13, 17, 5.0, "fade"), trim.key_of("a" * 64, 12, 18, 5.0, "fade"),
                      trim.key_of("a" * 64, 12, 17, 6.0, "fade"), trim.key_of("a" * 64, 12, 17, 5.0, "repeat")):
            self.assertNotEqual(base, other)


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class TheRealCut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = os.path.join(self.tmp, "t.m4a")
        fixtures.ff("-f", "lavfi", "-i", "sine=frequency=330:duration=40", "-af", "volume=2.0", "-c:a", "aac", "-b:a", "128k", self.src)

    def length(self, path):
        return pack.probe(path)["duration"]

    def test_a_part_is_cut_as_long_as_the_clip_at_minus_23(self):
        out = trim.render(self.tmp, self.src, "a" * 64, 12, 17, 5.0, "fade")
        self.assertTrue(out.endswith(".m4a") and os.path.isfile(out))
        self.assertAlmostEqual(self.length(out), 5.0, delta=0.15)
        self.assertLess(abs(pack.loudness(out) + 23.0), 1.5)
        # a second time reuses the file: it is not cut again
        before = os.path.getmtime(out)
        self.assertEqual(trim.render(self.tmp, self.src, "a" * 64, 12, 17, 5.0, "fade"), out)
        self.assertEqual(os.path.getmtime(out), before)

    def test_a_shorter_part_is_followed_by_silence_to_the_end_of_the_clip(self):
        out = trim.render(self.tmp, self.src, "a" * 64, 10, 13, 5.0, "fade")
        self.assertAlmostEqual(self.length(out), 5.0, delta=0.15)

    def test_a_repeated_part_fills_the_clip(self):
        out = trim.render(self.tmp, self.src, "a" * 64, 10, 13, 5.0, "repeat")
        self.assertAlmostEqual(self.length(out), 5.0, delta=0.15)
        self.assertNotEqual(out, trim.render(self.tmp, self.src, "a" * 64, 10, 13, 5.0, "fade"))

    def test_a_failed_cut_says_so_in_a_sentence(self):
        with self.assertRaises(trim.TrimError) as e:
            trim.render(self.tmp, os.path.join(self.tmp, "missing.m4a"), "c" * 64, 1, 4, 5.0, "fade")
        self.assertIn("could not be cut", str(e.exception))
        self.assertEqual(os.listdir(os.path.join(self.tmp, "cuts")), [])


class TheCredits(unittest.TestCase):
    REC = {"id": "morning", "title": "Morning", "maker": "Kevin MacLeod", "licence": "CC-BY-4.0", "source": "https://incompetech.com/m",
           "credit": "Morning Kevin MacLeod (incompetech.com)\nLicensed under Creative Commons: By Attribution 4.0\nhttps://creativecommons.org/licenses/by/4.0/"}

    def test_the_block_carries_the_credit_word_for_word_and_the_change_line(self):
        block = credits.music_block([{"file": "idents/ident01.mp4", "note": "short title clip, with a part of a track", "rec": self.REC,
                                      "changes": "Changes: part from 0:12 to 0:17, fades added."}])
        self.assertIn("Music\n-----", block)
        self.assertIn(self.REC["credit"].replace("\n", "\n  "), block)
        self.assertIn("  Changes: part from 0:12 to 0:17, fades added.", block)
        self.assertIn("idents/ident01.mp4 (short title clip, with a part of a track)", block)

    def test_suggestions_are_listed_as_not_included(self):
        block = credits.music_block([], [self.REC])
        self.assertIn("Suggested music (not included)", block)
        self.assertIn("Morning", block)
        self.assertNotIn("\nMusic\n-----", block)

    def test_an_export_again_replaces_the_old_block(self):
        once = credits.with_music("Pack: where each file came from\n", credits.music_block([{"file": "a.m4a", "rec": self.REC}]))
        twice = credits.with_music(once, credits.music_block([{"file": "b.m4a", "rec": self.REC}]))
        self.assertEqual(twice.count("Music\n-----"), 1)
        self.assertIn("b.m4a", twice)
        self.assertNotIn("a.m4a", twice)
        self.assertTrue(twice.startswith("Pack: where each file came from"))

    def test_what_may_not_travel(self):
        self.assertEqual(credits.exportable(self.REC), "")
        self.assertIn("is not on the allowed list", credits.exportable({**self.REC, "licence": "CC-BY-SA-4.0"}))
        self.assertIn("no credit line", credits.exportable({**self.REC, "credit": ""}))
        self.assertIn("own upload", credits.exportable({**self.REC, "own_use": True}))
        self.assertIn("Licence not known. For your own use only.", credits.exportable({**self.REC, "own_use": True}))
        self.assertTrue(credits.exportable(None))

    def test_the_page_lists_a_track_once_with_where_it_is_used(self):
        rows = credits.page_rows([{"rec": self.REC, "where": ["Comedy, short title clips"], "changes": "Changes: a."},
                                  {"rec": self.REC, "where": ["Drama, coming-up trailers"], "changes": ""},
                                  {"rec": {"id": "mine-1", "title": "My tune", "own_use": True}, "where": ["Comedy, trailers"]}])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["where"], ["Comedy, short title clips", "Drama, coming-up trailers"])
        self.assertEqual(rows[1]["credit"], credits.UNKNOWN)
        text = credits.plain_text(rows)
        self.assertIn(self.REC["credit"], text)
        self.assertIn("Changes: a.", text)
        self.assertNotIn("My tune", text)  # nothing to credit for an upload with no licence

    def test_kit_json_keeps_ten_suggestions_and_older_readers_still_read_it(self):
        sug = [dict(self.REC, id=f"t{i}", sha256="a" * 64) for i in range(14)]
        doc = json.loads(kit.kit_json("My pack", ["#000000", "#ffffff"], [], credits.kit_music("promo/music/music01.m4a", sug, [
            {"pack_file": "*", "track": "pool:t1", "from": 3, "to": 8, "fit": "fade"}])))
        self.assertEqual(doc["kit"], 2)
        self.assertEqual(len(doc["music"]["suggested"]), 10)
        got = kit.read_kit_json(json.dumps(doc))
        self.assertEqual(got["name"], "My pack")
        self.assertEqual(len(got["music"]["suggested"]), 10)
        self.assertEqual(got["music"]["suggested"][0]["credit"], self.REC["credit"])
        self.assertEqual(got["music"]["uses"], [{"pack_file": "*", "track": "pool:t1", "from": 3, "to": 8, "fit": "fade"}])
        # an older reader looked only at name, colours and files: a kit 2 file keeps them, so it is read as before
        self.assertEqual(got["files"], {})
        self.assertEqual(kit.read_kit_json(json.dumps({"kit": 1, "name": "Old"}))["name"], "Old")
        # a bad music key never stops a pack
        self.assertNotIn("music", kit.read_kit_json(json.dumps({"name": "x", "music": "nonsense"})))
        self.assertEqual(kit.read_kit_json(json.dumps({"name": "x", "music": {"suggested": [{"pool": "BAD ID"}, 5]}})).get("music"), None)


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class TheChooser(unittest.TestCase):
    """The server side of the page with a real tiny pack and volume in a made-up /data."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.app = load_app(self.tmp)
        import musicpage
        self.mp = musicpage
        work = os.path.join(self.tmp, "w")
        os.makedirs(work)
        self.tracks = fixtures.volume(os.path.join(work, "vol"))
        self.vzip = fixtures.zip_folder(os.path.join(work, "vol"), os.path.join(work, "vol.zip"))
        fixtures.tiny_pack(os.path.join(work, "pack"), suggested=self.tracks[:2] + [dict(self.tracks[0], id="gone", title="Not here", sha256="f" * 64)])
        self.pzip = fixtures.zip_folder(os.path.join(work, "pack"), os.path.join(work, "pack.zip"))
        s = self.app.state()
        self.ch = self.app.new_channel(s, "Comedy")
        s["channels"].append(self.ch)
        s["station_pack"] = "station"
        self.app.save(s)
        os.makedirs(os.path.dirname(self.app.pack_dir("station")), exist_ok=True)
        pack.install_zip(self.pzip, self.app.pack_dir("station"), os.path.join(self.tmp, "stage"))
        self.app._packs.clear()
        self.cid = self.ch["id"]

    def test_the_packs_kit_json_and_licence_are_kept_when_it_is_installed(self):
        folder = self.app.pack_dir("station")
        self.assertTrue(os.path.isfile(os.path.join(folder, "kit.json")))
        self.assertTrue(os.path.isfile(os.path.join(folder, "LICENCE.txt")))
        self.assertTrue(pack.check(folder)["ok"])  # and the pack is as valid with them as without

    def test_the_branding_page_has_a_music_group_after_the_logo(self):
        self.mp.install_volume(self.vzip)
        os.environ["STARBOARD_HOME_ADDRESS"] = "http://tv.local:8790"
        try:
            page = self.app.pack_page()
        finally:
            del os.environ["STARBOARD_HOME_ADDRESS"]
        groups = []
        for it in page["items"]:
            if "menu" not in it and it["group"] not in groups:
                groups.append(it["group"])
        self.assertLess(groups.index("The logo in the corner"), groups.index("Music"))
        music = next(i for i in page["items"] if i["id"] == "music")
        credit = next(i for i in page["items"] if i["id"] == "music-credits")
        self.assertEqual(music["state_label"], "3 in the pool")
        self.assertTrue(music["link"]["url"].endswith("/music?channel=" + self.cid))
        self.assertTrue(credit["link"]["url"].endswith("/music/credits"))
        self.assertEqual(credit["state_label"], "1 track in use")  # the pack's own music is the one in use

    def test_the_pack_zip_still_passes_the_upload_check_with_suggestions(self):
        got = pack.check(self.app.pack_dir("station"))
        self.assertTrue(got["ok"], got["problems"])

    def test_the_pack_s_tracks_come_first_and_a_missing_suggestion_says_not_installed(self):
        self.mp.install_volume(self.vzip)
        o = self.mp.overview(self.cid)
        self.assertEqual([t["state"] for t in o["pack_tracks"]], ["Pack's own", "Suggested", "Suggested", "Not installed"])
        self.assertEqual(o["pack_tracks"][0]["ref"], "own:promo/music/music01.m4a")
        self.assertEqual(o["pack_tracks"][3]["title"], "Not here")
        self.assertEqual(o["pack_tracks"][3]["kind"], "missing")
        self.assertEqual([t["ref"] for t in o["all_tracks"]], ["pool:three"])  # the ones not in the pack's own list
        self.assertEqual(o["idents"], [{"file": "idents/ident01.mp4", "dur": 5.0}])
        self.assertIn("credit", o["pack_tracks"][1])
        self.assertTrue(o["pack_tracks"][1]["credit"].startswith("Morning Kevin MacLeod"))

    def test_without_the_pool_only_the_pack_s_own_and_not_installed_show(self):
        o = self.mp.overview(self.cid)
        self.assertEqual([t["state"] for t in o["pack_tracks"]], ["Pack's own", "Not installed", "Not installed", "Not installed"])
        self.assertEqual(o["all_tracks"], [])

    def op(self, **body):
        return self.mp.op({"cid": self.cid, **body})

    def test_saving_a_part_cuts_it_and_the_stream_gets_the_sound(self):
        self.mp.install_volume(self.vzip)
        got = self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:15"}, fit="fade")
        self.assertIn("plays the part from 0:10 to 0:15", got["said"])
        self.assertEqual(got["uses"][0]["from_words"], "0:10")
        s = self.app.state()
        ch = self.app.find(s, self.cid)
        p = self.app.channel_pack(s, ch)
        sound = self.mp.sound_for(s, ch, p, p["idents"][0])
        self.assertTrue(sound and os.path.isfile(sound))
        clips = self.app.clips_made(s, ch, p)
        self.assertEqual(clips["idents"][0]["sound"], sound)
        # the stream plays it as a second input and takes the clip's picture only
        ctx = {"W": 1280, "H": 720, "kbps": 3000, "opts": self.app.dog.resolve({}, None), "names": {"channel": "C", "station": "S"}, "logo": None,
               "jf_url": "http://jf", "jf_key": "k", "ts_offset": 1.0, "texts": self.app.dog.Texts(self.tmp), "clip_path": lambda src: "/clip.mp4"}
        piece = {"kind": "clip", "start": 100.0, "end": 105.0, "clip": clips["idents"][0], "role": "ident"}
        argv = stream.piece_command(piece, 100.0, ctx)
        self.assertEqual(argv.count("-i"), 2)
        self.assertEqual(argv[argv.index("-i", argv.index("/clip.mp4")) + 1], sound)
        mapped = [argv[i + 1] for i, a in enumerate(argv) if a == "-map"]
        self.assertEqual(mapped[1], "1:a:0")
        # joined part way in, the cut is read from the same point
        argv = stream.piece_command(piece, 102.0, ctx)
        self.assertIn("2.000", argv[argv.index(sound) - 3: argv.index(sound)])

    def test_a_mistake_comes_back_as_messages_for_the_fields(self):
        self.mp.install_volume(self.vzip)
        with self.assertRaises(trim.TrimError) as e:
            self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "", "to": "0:99"}, fit="fade")
        self.assertEqual([x["field"] for x in e.exception.errors], ["from", "to"])
        with self.assertRaises(trim.TrimError) as e:
            self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:16"}, fit="fade")
        self.assertEqual(e.exception.errors[0]["message"], "The part must be no longer than the 5 second clip. Make To 0:15 or earlier")
        self.assertEqual(self.app.find(self.app.state(), self.cid).get("music_uses") or [], [])  # nothing kept

    def test_a_track_that_is_not_installed_cannot_be_chosen(self):
        with self.assertRaises(ValueError) as e:
            self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:15"})
        self.assertIn("not installed", str(e.exception))

    def test_a_clip_alone_overrides_every_clip_and_clearing_goes_back_to_the_clip_s_own_sound(self):
        self.mp.install_volume(self.vzip)
        self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:00", "to": "0:05"})
        self.op(action="save_ident", pack_file="idents/ident01.mp4", track="pool:two", **{"from": "0:03", "to": "0:08"})
        ch = self.app.find(self.app.state(), self.cid)
        self.assertEqual(self.mp.use_for(ch, "idents/ident01.mp4")["track"], "pool:two")
        got = self.op(action="clear_ident", pack_file="idents/ident01.mp4")
        self.assertEqual(self.mp.use_for(self.app.find(self.app.state(), self.cid), "idents/ident01.mp4")["track"], "pool:one")
        self.op(action="clear_ident", pack_file="*")
        s = self.app.state()
        ch = self.app.find(s, self.cid)
        p = self.app.channel_pack(s, ch)
        self.assertNotIn("sound", self.app.clips_made(s, ch, p)["idents"][0])
        self.assertEqual(got["uses"][0]["track"], "pool:one")

    def test_a_shorter_part_may_be_repeated_only_when_the_clip_is_up_to_five_times_as_long(self):
        self.mp.install_volume(self.vzip)
        got = self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:13"}, fit="repeat")
        self.assertEqual(got["uses"][0]["fit"], "repeat")
        self.assertIn("repeated to fill", trim.change_line(10, 13, "repeat"))

    def test_trailer_tracks_join_the_music_a_promo_chooses_from(self):
        self.mp.install_volume(self.vzip)
        got = self.op(action="add_trailer", track="pool:two")
        self.assertEqual(got["trailers"][0]["title"], "Evening")
        s = self.app.state()
        ch = self.app.find(s, self.cid)
        pool_files = self.app.music_for(s, ch, self.app.channel_pack(s, ch))
        self.assertTrue(pool_files[0]["file"].endswith(".m4a") and "music-pool" in pool_files[0]["file"])
        self.assertTrue(len(pool_files) >= 2)  # and the pack's own bed
        with self.assertRaises(ValueError):
            self.op(action="add_trailer", track="own:promo/music/music01.m4a")
        self.op(action="remove_trailer", track="pool:two")
        self.assertEqual(self.app.find(self.app.state(), self.cid).get("pool_music"), [])

    def test_a_volume_in_use_cannot_be_removed(self):
        self.mp.install_volume(self.vzip)
        self.op(action="add_trailer", track="pool:two")
        with self.assertRaises(pool.PoolError) as e:
            self.op(action="remove_volume", volume="calm-and-warm")
        self.assertIn("Comedy uses Evening", str(e.exception))
        self.op(action="remove_trailer", track="pool:two")
        got = self.op(action="remove_volume", volume="calm-and-warm")
        self.assertIn("Removed the volume and 3 track files", got["said"])
        self.assertEqual(got["pool"]["tracks"], 0)

    def test_the_credits_page_lists_each_track_in_use_once(self):
        self.mp.install_volume(self.vzip)
        self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:15"})
        self.op(action="add_trailer", track="pool:one")
        rows = self.mp.credit_rows()
        titles = [r["title"] for r in rows]
        self.assertEqual(titles.count("Morning"), 1)
        row = next(r for r in rows if r["title"] == "Morning")
        self.assertEqual(len(row["where"]), 2)
        self.assertEqual(row["changes"], ["Changes: part from 0:10 to 0:15, fades added."])
        self.assertTrue(any("the pack's own music" in w for r in rows for w in r["where"]))

    def export(self, **more):
        s = self.app.state()
        return self.mp.export(s, self.app.find(s, self.cid), self.app.channel_pack(s, self.app.find(s, self.cid)), os.path.join(self.tmp, "exports"))

    def test_export_round_trip_bakes_the_part_embeds_the_trailer_track_and_writes_the_credits(self):
        self.mp.install_volume(self.vzip)
        self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:15"})
        self.op(action="add_trailer", track="pool:two")
        got = self.export()
        self.assertEqual((got["embedded"], got["baked"], got["left_out"]), (1, 1, []))
        # the exported zip is a pack the plug-in takes: unpack and check
        dest = os.path.join(self.tmp, "round")
        pack.unpack(got["file"], dest)
        checked = pack.check(dest)
        self.assertTrue(checked["ok"], checked["problems"])
        self.assertEqual(len(checked["pack"]["music"]), 2)  # its own bed and the pool track
        names = sorted(os.path.basename(m["path"]) for m in checked["pack"]["music"])
        self.assertEqual(names, ["evening.m4a", "music01.m4a"])
        # the ident carries the chosen part as its own sound (the picture was copied)
        info = pack.probe(os.path.join(dest, "idents", "ident01.mp4"))
        self.assertTrue(info["audio"] and info["video"]["codec_name"] == "h264")
        self.assertAlmostEqual(info["duration"], 5.0, delta=0.3)
        # credits: word for word, with the change line, in LICENCE.txt and kit.json
        text = open(os.path.join(dest, "LICENCE.txt"), encoding="utf-8").read()
        for title in ("Morning", "Evening"):
            self.assertIn(pool.squash(fixtures.CREDIT.format(title=title)), pool.squash(text))
        self.assertIn("Changes: part from 0:10 to 0:15, fades added.", text)
        self.assertIn("Tiny pack: where each file came from", text)  # the pack's own text is kept
        doc = json.load(open(os.path.join(dest, "kit.json"), encoding="utf-8"))
        self.assertEqual(doc["kit"], 2)
        self.assertEqual(doc["music"]["uses"], [{"pack_file": "idents/ident01.mp4", "track": "pool:one", "from": 10, "to": 15, "fit": "fade"}])
        self.assertEqual({x["title"] for x in doc["music"]["included"]}, {"Morning", "Evening"})
        self.assertNotIn("Evening", [x["title"] for x in doc["music"]["suggested"]])  # used, so no longer only suggested
        # the pack in its own folder is not touched
        self.assertFalse(os.path.exists(os.path.join(self.app.pack_dir("station"), "promo", "music", "evening.m4a")))
        self.assertEqual(len(pack.check(self.app.pack_dir("station"))["pack"]["music"]), 1)
        # exporting again replaces the block rather than repeating it
        again = self.export()
        pack.unpack(again["file"], os.path.join(self.tmp, "round2"))
        self.assertEqual(open(os.path.join(self.tmp, "round2", "LICENCE.txt"), encoding="utf-8").read().count("Music\n-----"), 1)

    def test_export_leaves_out_a_track_with_no_known_licence_and_says_so(self):
        self.mp.install_volume(self.vzip)
        # the owner's own upload, used for the trailers, with no licence stated
        mine = os.path.join(self.app.sbplugin.DATA, "music", "station")
        os.makedirs(mine)
        shutil_src = os.path.join(self.app.pack_dir("station"), "promo", "music", "music01.m4a")
        shutil.copyfile(shutil_src, os.path.join(mine, "my tune.m4a"))
        s = self.app.state()
        s["music"] = [{"id": "m1", "file": "station/my tune.m4a", "title": "my tune.m4a", "dur": 32.0, "gain": 0.0}]
        self.app.find(s, self.cid)["pool_music"] = ["mine:station/my tune.m4a", "pool:two"]
        self.app.save(s)
        got = self.export()
        self.assertEqual(got["embedded"], 1)
        self.assertEqual(len(got["left_out"]), 1)
        self.assertIn("my tune.m4a", got["left_out"][0])
        self.assertIn("Licence not known. For your own use only.", got["left_out"][0])
        dest = os.path.join(self.tmp, "r")
        pack.unpack(got["file"], dest)
        self.assertNotIn("my tune", open(os.path.join(dest, "LICENCE.txt"), encoding="utf-8").read())
        self.assertFalse(any("my-tune" in f for f in os.listdir(os.path.join(dest, "promo", "music"))))

    def test_export_refuses_a_pool_track_whose_record_lost_its_credit_or_licence(self):
        self.mp.install_volume(self.vzip)
        self.op(action="add_trailer", track="pool:two")
        self.op(action="save_ident", pack_file="*", track="pool:one", **{"from": "0:10", "to": "0:15"})
        index = os.path.join(self.app.sbplugin.DATA, "music-pool", "index.json")
        doc = json.load(open(index))
        for t in doc["tracks"]:
            if t["id"] == "two":
                t["credit"] = ""
            if t["id"] == "one":
                t["licence"] = "CC-BY-NC-4.0"
        json.dump(doc, open(index, "w"))
        self.mp._forget()
        got = self.export()
        self.assertEqual((got["embedded"], got["baked"]), (0, 0))
        joined = " ".join(got["left_out"])
        self.assertIn("Evening: it has no credit line", joined)
        self.assertIn("Morning: its licence (CC-BY-NC-4.0) is not on the allowed list", joined)
        self.assertIn("left with its own sound", joined)

    def test_export_with_nothing_chosen_still_gives_the_pack_with_its_suggestions(self):
        got = self.export()
        self.assertEqual((got["embedded"], got["baked"]), (0, 0))
        dest = os.path.join(self.tmp, "plain")
        pack.unpack(got["file"], dest)
        self.assertTrue(pack.check(dest)["ok"])
        self.assertIn("Suggested music (not included)", open(os.path.join(dest, "LICENCE.txt"), encoding="utf-8").read())


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class ThePage(unittest.TestCase):
    """The real server: the pages, the answers they read, a track served in ranges, an upload and a change."""

    def setUp(self):
        import threading
        from http.server import ThreadingHTTPServer
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.app = load_app(self.tmp)
        work = os.path.join(self.tmp, "w")
        os.makedirs(work)
        tracks = fixtures.volume(os.path.join(work, "vol"))
        self.vzip = fixtures.zip_folder(os.path.join(work, "vol"), os.path.join(work, "vol.zip"))
        fixtures.tiny_pack(os.path.join(work, "pack"), suggested=tracks[:2])
        s = self.app.state()
        self.ch = self.app.new_channel(s, "Comedy")
        s["channels"].append(self.ch)
        s["station_pack"] = "station"
        self.app.save(s)
        os.makedirs(os.path.dirname(self.app.pack_dir("station")), exist_ok=True)
        pack.install_zip(fixtures.zip_folder(os.path.join(work, "pack"), os.path.join(work, "pack.zip")), self.app.pack_dir("station"), os.path.join(self.tmp, "stage"))
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}/t/{s['token']}"

    def get(self, path, headers=None):
        req = urllib.request.Request(f"{self.base}/{path}", headers=headers or {})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def post(self, path, data, kind="application/json"):
        req = urllib.request.Request(f"{self.base}/{path}", data=data, headers={"Content-Type": kind}, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_the_pages_and_their_files_are_served_with_a_tight_policy(self):
        for path, kind in (("music", "text/html"), ("music/credits", "text/html"), ("music/music.js", "text/javascript"), ("music/music.css", "text/css"),
                           ("music/tokens.css", "text/css"), ("music/components.css", "text/css"), ("music/font.woff2", "font/woff2")):
            status, headers, body = self.get(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(headers["Content-Type"].startswith(kind), path)
            self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
            self.assertIn("media-src 'self'", headers["Content-Security-Policy"])
        self.assertNotIn(b"<script>", self.get("music")[2])  # no inline script
        self.assertEqual(self.get("music/nope")[0], 404)
        self.assertEqual(self.get("music/api/state")[0], 200)
        wrong = self.base.replace("/t/", "/t/x") + "/music"
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(wrong)

    def test_upload_state_audio_in_ranges_and_credits_text(self):
        status, got = self.post("music/api/upload", open(self.vzip, "rb").read(), "application/octet-stream")
        self.assertEqual(status, 200, got)
        self.assertIn("Added Calm and warm: 3 new tracks", got["said"])
        status, _, body = self.get("music/api/state")
        state = json.loads(body)
        card = state["pack_tracks"][1]
        self.assertEqual(card["state"], "Suggested")
        status, headers, whole = self.get(card["audio"] + f"&channel={state['cid']}")
        self.assertEqual((status, headers["Accept-Ranges"]), (200, "bytes"))
        status, headers, part = self.get(card["audio"] + f"&channel={state['cid']}", {"Range": "bytes=100-199"})
        self.assertEqual((status, len(part), headers["Content-Range"]), (206, 100, f"bytes 100-199/{len(whole)}"))
        self.assertEqual(part, whole[100:200])
        self.assertEqual(self.get(card["audio"] + "&channel=x", {"Range": f"bytes={len(whole) + 5}-"})[0], 416)
        self.assertEqual(self.get("music/api/audio?ref=pool:nope")[0], 404)
        self.assertEqual(self.get("music/api/audio?ref=pool:../../x")[0], 404)
        # a change, with the field messages in the answer
        body = json.dumps({"action": "save_ident", "cid": state["cid"], "pack_file": "*", "track": "pool:one", "from": "0:10", "to": "0:99"}).encode()
        status, err = self.post("music/api/op", body)
        self.assertEqual(status, 400)
        self.assertEqual(err["fields"][0]["field"], "to")
        body = json.dumps({"action": "save_ident", "cid": state["cid"], "pack_file": "*", "track": "pool:one", "from": "0:10", "to": "0:15"}).encode()
        self.assertEqual(self.post("music/api/op", body)[0], 200)
        text = self.get("music/credits.txt")[2].decode()
        self.assertIn("Morning Kevin MacLeod (incompetech.com)", text)
        self.assertIn("Changes: part from 0:10 to 0:15, fades added.", text)
        self.assertEqual(self.post("music/api/op", body, "text/plain")[0], 415)
        # export then download
        status, got = self.post("music/api/op", json.dumps({"action": "export", "cid": state["cid"]}).encode())
        self.assertEqual(status, 200, got)
        status, headers, data = self.get(got["export"]["link"])
        self.assertEqual(status, 200)
        self.assertTrue(zipfile.is_zipfile(io.BytesIO(data)))
        self.assertIn("attachment", headers["Content-Disposition"])

    def test_a_bad_volume_is_refused_with_a_sentence_and_installs_nothing(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("pool.json", "{}")
        status, got = self.post("music/api/upload", buf.getvalue(), "application/octet-stream")
        self.assertEqual(status, 400)
        self.assertTrue(got["error"])
        self.assertEqual(json.loads(self.get("music/api/state")[2])["pool"]["tracks"], 0)


class TheUnpackKeepsTwoFiles(unittest.TestCase):
    def test_only_kit_json_and_licence_are_kept_of_the_ignored_files(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "p.zip")
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("pack.json", json.dumps({"pack": 1, "name": "X"}))
                f.writestr("kit.json", "{}")
                f.writestr("LICENCE.txt", "Licence")
                f.writestr("README.txt", "Read me")
                f.writestr("examples/a.png", "x")
            dest = os.path.join(d, "out")
            pack.unpack(z, dest)
            self.assertEqual(sorted(os.listdir(dest)), ["LICENCE.txt", "kit.json", "pack.json"])


if __name__ == "__main__":
    unittest.main()
