"""Create your own TV channel: even loudness between programmes and breaks (DASH-849, issue 346). A programme is levelled to
-23 LUFS, as the trailers, clips and music are, only where the channel converts anyway; a copied programme stays copied."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station import NOW  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import dog  # noqa: E402
import stream  # noqa: E402

PLAIN = {"dog_kind": "none", "dog_clock": False, "dog_label": "none", "dog_strap_start": False, "dog_strap_end": False}


def command(kind="programme", **opts):
    e = {"id": "x", "title": "Film", "has_audio": True, "audio_n": 0}
    a = {"start": NOW, "end": NOW + 5400, "content_end": NOW + 5400, "entry": e}
    piece = {"kind": kind, "start": NOW, "end": NOW + 5400, "airing": a}
    if kind == "clip":
        piece["clip"] = {"src": "jf:abc", "dur": 30, "has_audio": True, "gain": -4.0}
    with tempfile.TemporaryDirectory() as d:
        ctx = {"W": 1280, "H": 720, "kbps": 3000, "opts": dog.resolve(opts, None), "names": {"channel": "C", "station": "S"}, "logo": None,
               "jf_url": "http://jf:8096", "jf_key": "k", "ts_offset": 0.0, "texts": dog.Texts(d), "copy_ok": True, "clip_path": lambda s: s}
        return stream.piece_command(piece, NOW + 60, ctx)


class Loudness(unittest.TestCase):
    def test_a_converted_programme_is_levelled_made_stereo_first(self):
        got = command()
        self.assertEqual(got[got.index("-af") + 1], stream.LEVEL)
        self.assertTrue(stream.LEVEL.startswith("aresample=48000:ochl=stereo,loudnorm=I=-23"))

    def test_never_on_a_copied_programme_and_clips_keep_their_own_gain(self):
        got = command(**PLAIN)
        self.assertIn("copy", got)
        self.assertNotIn("-af", got)
        clip = command("clip")
        self.assertEqual(clip[clip.index("-af") + 1], "volume=-4.0dB")

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_quiet_surround_sound_reaches_minus_23(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "quiet.wav")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.02:d=20,aformat=channel_layouts=5.1",
                            "-ar", "48000", src], check=True)
            r = subprocess.run(f'ffmpeg -nostdin -v error -i {src} -af "{stream.LEVEL}" -f wav - | ffmpeg -nostdin -i - -af ebur128 -f null -',
                               shell=True, capture_output=True, check=False)  # nosec B602 - fixed command in a test
            lufs = float(r.stderr.decode().rsplit("I:", 1)[1].split("LUFS")[0])
        self.assertAlmostEqual(lufs, -23, delta=1.5)


if __name__ == "__main__":
    unittest.main()
