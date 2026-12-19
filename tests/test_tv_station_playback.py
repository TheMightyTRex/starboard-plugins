"""Create your own TV channel: sound and subtitles on air (DASH-842, issue 339). Each channel's rules, in order: the first
one a programme matches picks its sound track and its subtitles, which are burned in only where the channel converts."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station import NOW, channel, episodes  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import dog  # noqa: E402
import library  # noqa: E402
import playback  # noqa: E402
import schedule  # noqa: E402
import stream  # noqa: E402

ANIME = [{"Index": 0, "Type": "Video"}, {"Index": 1, "Type": "Audio", "Language": "eng", "IsDefault": True},
         {"Index": 2, "Type": "Audio", "Language": "jpn"},
         {"Index": 3, "Type": "Subtitle", "Language": "eng", "IsForced": True, "IsTextSubtitleStream": True},
         {"Index": 4, "Type": "Subtitle", "Language": "eng", "IsTextSubtitleStream": True},
         {"Index": 5, "Type": "Subtitle", "Language": "fre", "Codec": "PGSSUB"},
         {"Index": 6, "Type": "Subtitle", "Language": "ger", "IsExternal": True, "Codec": "PGSSUB"},
         {"Index": 7, "Type": "Subtitle", "Language": "spa", "IsExternal": True, "IsTextSubtitleStream": True}]


def entry(streams=ANIME):
    return library.entry({"Id": "a" * 32, "Type": "Movie", "Name": "Film", "RunTimeTicks": 5400 * 10**7, "MediaStreams": streams})


class TheTracks(unittest.TestCase):
    def test_the_subtitle_tracks_are_kept_with_their_place_inside_the_file(self):
        subs = entry()["subs"]
        self.assertEqual([(s["i"], s["n"], s["lang"], s["text"]) for s in subs],
                         [(3, 0, "eng", True), (4, 1, "eng", True), (5, 2, "fre", False), (6, None, "ger", False), (7, None, "spa", True)])
        self.assertTrue(subs[0]["forced"])
        self.assertNotIn("subs", entry(ANIME[:3]))

    def test_a_refresh_brings_the_subtitles_and_drops_them_when_gone(self):
        spec = channel(episodes("a", 1, 1500))
        fresh = [{**spec["eras"][0]["lineup"][0], "subs": [{"i": 3, "n": 0, "lang": "eng", "forced": False, "default": False, "text": True}]}]
        schedule.refresh_details(spec["eras"], fresh)
        self.assertEqual(spec["eras"][0]["lineup"][0]["subs"][0]["i"], 3)
        fresh[0].pop("subs")
        self.assertEqual(schedule.refresh_details(spec["eras"], fresh), 1)
        self.assertNotIn("subs", spec["eras"][0]["lineup"][0])


class TheRules(unittest.TestCase):
    def test_the_first_rule_that_matches_wins(self):
        e = entry()
        rules = [{"audio": "de", "subs": "none", "sub_lang": "station"},  # no German sound: passed over
                 {"audio": "ja", "subs": "any", "sub_lang": "en"},
                 {"audio": "station", "subs": "none", "sub_lang": "station"}]
        audio, sub, k = playback.pick(e, rules, "en")
        self.assertEqual((audio, sub["i"], k), (1, 4, 1))  # Japanese sound, the full English track before the forced one

    def test_forced_default_and_any(self):
        e = entry()
        self.assertEqual(playback.pick(e, [{"audio": "any", "subs": "forced", "sub_lang": "en"}])[1]["i"], 3)
        self.assertEqual(playback.pick(e, [{"audio": "any", "subs": "default", "sub_lang": "any"}])[:2], (None, None))  # none is default
        self.assertEqual(playback.pick(e, [{"audio": "any", "subs": "any", "sub_lang": "fr"}])[1]["n"], 2)  # a picture track inside
        self.assertEqual(playback.pick(e, [{"audio": "any", "subs": "any", "sub_lang": "de"}])[:2], (None, None))  # a picture file beside it
        self.assertEqual(playback.pick(e, [{"audio": "any", "subs": "any", "sub_lang": "es"}])[1]["i"], 7)  # a text file beside it

    def test_the_station_language_and_no_match(self):
        e = entry()
        self.assertEqual(playback.pick(e, [{"audio": "station", "subs": "none", "sub_lang": "station"}], "en")[0], 0)
        self.assertEqual(playback.pick(e, [{"audio": "station", "subs": "none", "sub_lang": "station"}], "fr"), (None, None, None))
        self.assertEqual(playback.pick(e, []), (None, None, None))

    def test_one_sound_track_fits_any_sound_language(self):
        e = entry(ANIME[:2] + ANIME[3:5])
        self.assertNotIn("audio_langs", e)
        self.assertEqual(playback.pick(e, [{"audio": "ja", "subs": "forced", "sub_lang": "en"}])[1]["i"], 3)

    def test_rules_are_checked(self):
        self.assertEqual(playback.clean([{}]), [{"audio": "station", "subs": "none", "sub_lang": "station"}])
        for bad in ([{"audio": "xx"}], [{"subs": "all"}], [{"sub_lang": "ja"}], [{}] * 9, "rules"):
            with self.assertRaises(ValueError):
                playback.clean(bad)


class TheStream(unittest.TestCase):
    def cmd(self, rules, sub_file=None, **opts):
        e = {**entry(), "title": "Film"}
        a = {"start": NOW, "end": NOW + 5400, "content_end": NOW + 5400, "entry": e}
        piece = {"kind": "programme", "start": NOW, "end": NOW + 5400, "airing": a}
        with tempfile.TemporaryDirectory() as d:
            ctx = {"W": 1280, "H": 720, "kbps": 3000, "opts": dog.resolve(opts, None), "names": {"channel": "C", "station": "S"}, "logo": None,
                   "jf_url": "http://jf:8096", "jf_key": "k", "ts_offset": 0.0, "texts": dog.Texts(d), "copy_ok": True, "tracks": rules}
            if sub_file:
                ctx["sub_file"] = sub_file
            return " ".join(stream.piece_command(piece, NOW + 600, ctx))

    def test_the_sound_track_follows_the_rules_even_when_copied(self):
        got = self.cmd([{"audio": "ja", "subs": "any", "sub_lang": "en"}], dog_kind="none", dog_clock=False, dog_label="none",
                       dog_strap_start=False, dog_strap_end=False)
        self.assertIn("-c:v copy", got)
        self.assertIn("-map 0:a:1", got)
        self.assertNotIn("subtitles=", got)  # a copied programme stays copied: no subtitles

    def test_text_subtitles_are_burned_in_where_it_converts(self):
        got = self.cmd([{"audio": "ja", "subs": "any", "sub_lang": "en"}], sub_file="/tmp/tv-station/x/subs.srt")
        self.assertIn("subtitles=filename='/tmp/tv-station/x/subs.srt'", got)
        self.assertIn("setpts=PTS+600.000/TB", got)  # the subtitles keep the programme's own clock
        self.assertNotIn("-c:v copy", got)
        self.assertNotIn("subtitles=", self.cmd([{"audio": "ja", "subs": "any", "sub_lang": "en"}]))  # not read from Jellyfin: none

    def test_picture_subtitles_are_laid_over_from_the_file(self):
        got = self.cmd([{"audio": "any", "subs": "any", "sub_lang": "fr"}])
        self.assertIn("[0:s:2]scale=1280:720", got)
        self.assertIn("[pvb][pvs]overlay", got)

    def test_the_jellyfin_address_of_a_track(self):
        self.assertEqual(playback.subs_url("http://jf:8096/", "ab", 4), "http://jf:8096/Videos/ab/ab/Subtitles/4/0/Stream.srt")


class TheStudio(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Anime")
        self.app.state()

    def test_rules_are_read_saved_and_cleared(self):
        got = self.app.studio_get(f"playback/{self.cid}")
        self.assertEqual(got["rules"], [])
        self.assertEqual(got["choices"]["most"], playback.MOST_RULES)
        rules = [{"audio": "ja", "subs": "any", "sub_lang": "en"}]
        self.app.studio_op({"op": "tracks", "id": self.cid, "rules": rules})
        self.assertEqual(self.app.studio_get(f"playback/{self.cid}")["rules"], rules)
        with self.assertRaises(Exception):
            self.app.studio_op({"op": "tracks", "id": self.cid, "rules": [{"audio": "xx"}]})
        self.app.studio_op({"op": "tracks", "id": self.cid, "rules": []})
        self.assertNotIn("tracks", self.app.find(self.app.state(), self.cid))


if __name__ == "__main__":
    unittest.main()
