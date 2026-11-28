"""tools/add_pack_music.py (DASH-668): suggestions for the twenty packs from the built volumes. Up to 10 a pack, only tracks that were built,
the research file first, the credit text repeated in kit.json and LICENCE.txt, pack.json untouched, and the pack still passes the upload check."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tv-station"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "tv_a11y"))
import add_pack_music as apm  # noqa: E402
import kit  # noqa: E402
import pack  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
if HAS_FFMPEG:
    import fixtures  # noqa: E402


def catalogue(n=14):
    tracks = [{"id": f"m{i:02d}", "title": f"Title {i}", "artist": "A", "packs": [1 + i % 2, 2] if i % 3 else [2, 1], "licence": "CC-BY-4.0"} for i in range(1, n + 1)]
    tracks.append({"id": "k-99-lost", "title": "Lost", "artist": "A", "packs": [1], "licence": "CC-BY-SA-4.0"})  # not built: never suggested
    return {"packs": {"1": "Neon night", "2": "Test card"}, "tracks": tracks}


def built(cat):
    out = {}
    for t in cat["tracks"]:
        if t["id"] != "k-99-lost":
            out[t["id"]] = {"id": t["id"], "title": t["title"], "sha256": hashlib.sha256(t["id"].encode()).hexdigest(), "licence": "CC-BY-4.0",
                            "credit": f"{t['title']} A\nLicensed under Creative Commons: By Attribution 4.0\nhttps://creativecommons.org/licenses/by/4.0/"}
    return out


class Suggestions(unittest.TestCase):
    def test_up_to_ten_only_built_tracks_best_fit_first(self):
        cat = catalogue()
        got = apm.suggestions_for(2, cat, built(cat), {})
        self.assertEqual(len(got), 10)
        self.assertNotIn("k-99-lost", [t["id"] for t in got])
        self.assertEqual(apm.suggestions_for(1, cat, built(cat), {})[0]["id"] in built(cat), True)
        self.assertEqual([t["id"] for t in apm.suggestions_for(2, cat, built(cat), {})], [t["id"] for t in apm.suggestions_for(2, cat, built(cat), {})])  # the same every time

    def test_a_track_the_research_file_names_comes_first(self):
        cat = catalogue()
        md = "## Pack 2: Test card (x)\n\n| # | Track |\n|---|---|\n| 2a | **Title 9**, A | CC-BY-4.0 |\n"
        research = apm.research_rows(md, {t["title"].lower(): t["id"] for t in cat["tracks"]})
        self.assertEqual(research, {2: ["m09"]})
        self.assertEqual(apm.suggestions_for(2, cat, built(cat), research)[0]["id"], "m09")

    def test_a_pack_that_fits_few_tracks_gets_few(self):
        cat = catalogue(3)
        self.assertEqual(len(apm.suggestions_for(1, cat, built(cat), {})), 2)  # only the tracks that name pack 1

    def test_pack_names_are_folder_names(self):
        self.assertEqual([apm.pack_slug(n) for n in ("Test card", "Seventies sunburst", "Riso print")], ["test-card", "seventies-sunburst", "riso-print"])


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class RewritingAPack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.packs = os.path.join(self.tmp, "packs")
        self.vols = os.path.join(self.tmp, "vols")
        os.makedirs(self.vols)
        self.cat = catalogue(6)
        self.built = built(self.cat)
        fixtures.tiny_pack(os.path.join(self.packs, "neon-night"), name="Neon night")
        with zipfile.ZipFile(os.path.join(self.vols, "v.zip"), "w") as z:
            z.writestr("pool.json", json.dumps({"tracks": list(self.built.values())}))
        with open(os.path.join(self.tmp, "pool.json"), "w") as f:
            json.dump(self.cat, f)

    def test_kit_json_licence_and_zip_are_rewritten_and_the_pack_still_passes(self):
        folder = os.path.join(self.packs, "neon-night")
        before = open(os.path.join(folder, "pack.json"), "rb").read()
        self.assertEqual(apm.main(["--packs", self.packs, "--pool", os.path.join(self.tmp, "pool.json"), "--volumes", self.vols]), 0)
        self.assertEqual(open(os.path.join(folder, "pack.json"), "rb").read(), before)  # pack.json is not touched
        doc = json.load(open(os.path.join(folder, "kit.json"), encoding="utf-8"))
        self.assertEqual(doc["kit"], 2)
        self.assertEqual(doc["music"]["own"], "promo/music/music01.m4a")
        self.assertEqual(doc["music"]["own_credit"], "Neon night music, made by TheMightyTRexUK. Licence: MIT.")
        sug = doc["music"]["suggested"]
        self.assertTrue(0 < len(sug) <= 10)
        for s in sug:
            self.assertEqual(s["credit"], self.built[s["pool"]]["credit"])  # the credit text is repeated, word for word
            self.assertEqual(s["sha256"], self.built[s["pool"]]["sha256"])
        text = open(os.path.join(folder, "LICENCE.txt"), encoding="utf-8").read()
        self.assertIn("Suggested music (not included)", text)
        self.assertIn("Neon night: where each file came from", text)
        self.assertEqual(text.count("Suggested music (not included)"), 1)
        # run again: still one block
        apm.main(["--packs", self.packs, "--pool", os.path.join(self.tmp, "pool.json"), "--volumes", self.vols])
        self.assertEqual(open(os.path.join(folder, "LICENCE.txt"), encoding="utf-8").read().count("Suggested music (not included)"), 1)
        # the zip is the upload the plug-in takes
        dest = os.path.join(self.tmp, "unpacked")
        pack.unpack(os.path.join(self.packs, "neon-night.zip"), dest)
        got = pack.check(dest)
        self.assertTrue(got["ok"], got["problems"])
        read = kit.read_kit_json(open(os.path.join(dest, "kit.json"), encoding="utf-8").read())
        self.assertEqual(len(read["music"]["suggested"]), len(sug))
        report = json.load(open(os.path.join(self.packs, "music-suggestions.json")))
        self.assertEqual(report[0]["pack"], "neon-night")


if __name__ == "__main__":
    unittest.main()
