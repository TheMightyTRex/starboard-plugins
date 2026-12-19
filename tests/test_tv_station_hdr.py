"""Create your own TV channel: HDR to normal colour (DASH-846, issue 343). An HDR programme is tone mapped to BT.709, but
only when its picture is HDR (PQ or HLG) and only where the channel converts anyway; a copied programme stays copied."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station import NOW, channel, episodes  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import dog  # noqa: E402
import library  # noqa: E402
import schedule  # noqa: E402
import stream  # noqa: E402

PLAIN = {"dog_kind": "none", "dog_clock": False, "dog_label": "none", "dog_strap_start": False, "dog_strap_end": False}


def entry(transfer):
    return library.entry({"Id": "a" * 32, "Type": "Movie", "Name": "Film", "RunTimeTicks": 5400 * 10**7,
                          "MediaStreams": [{"Index": 0, "Type": "Video", "ColorTransfer": transfer}, {"Index": 1, "Type": "Audio"}]})


def command(e, still=False, **opts):
    a = {"start": NOW, "end": NOW + 5400, "content_end": NOW + 5400, "entry": e}
    piece = {"kind": "programme", "start": NOW, "end": NOW + 5400, "airing": a}
    with tempfile.TemporaryDirectory() as d:
        ctx = {"W": 1280, "H": 720, "kbps": 3000, "opts": dog.resolve(opts, None), "names": {"channel": "C", "station": "S"}, "logo": None,
               "jf_url": "http://jf:8096", "jf_key": "k", "ts_offset": 0.0, "texts": dog.Texts(d), "copy_ok": True, "still": still}
        return " ".join(stream.piece_command(piece, NOW + 60, ctx))


class Hdr(unittest.TestCase):
    def test_only_pq_and_hlg_count_as_hdr(self):
        self.assertEqual(entry("smpte2084")["hdr"], "smpte2084")
        self.assertEqual(entry("arib-std-b67")["hdr"], "arib-std-b67")
        for t in ("bt709", "", None, "smpte170m"):
            self.assertNotIn("hdr", entry(t))

    def test_tone_mapped_where_it_converts_after_it_is_made_smaller(self):
        got = command(entry("smpte2084"))
        self.assertIn("zscale=tin=smpte2084", got)
        self.assertIn("tonemap=tonemap=hable", got)
        self.assertLess(got.index("scale=1280:720"), got.index("zscale=tin"))
        self.assertIn("zscale=tin=arib-std-b67", command(entry("arib-std-b67")))
        self.assertIn("tonemap=", command(entry("smpte2084"), still=True))  # the studio's preview frame too

    def test_never_for_a_normal_picture_or_a_copied_programme(self):
        self.assertNotIn("tonemap", command(entry("bt709")))
        got = command(entry("smpte2084"), **PLAIN)
        self.assertIn("-c:v copy", got)
        self.assertNotIn("tonemap", got)

    def test_a_refresh_brings_hdr_and_drops_it_when_gone(self):
        spec = channel(episodes("a", 1, 1500))
        fresh = [{**spec["eras"][0]["lineup"][0], "hdr": "smpte2084"}]
        schedule.refresh_details(spec["eras"], fresh)
        self.assertEqual(spec["eras"][0]["lineup"][0]["hdr"], "smpte2084")
        fresh[0].pop("hdr")
        self.assertEqual(schedule.refresh_details(spec["eras"], fresh), 1)
        self.assertNotIn("hdr", spec["eras"][0]["lineup"][0])


if __name__ == "__main__":
    unittest.main()
