"""Create your own TV channel 0.20.0 (DASH-666): the music pool. pool.check refuses a missing credit or a licence off the allowed list,
volumes install by hash (a track once), a volume in use cannot be removed, and the builder tool makes volumes that pass the check."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pool  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
CREDIT = "Example Title Example Maker (example.org)\nLicensed under Creative Commons: By Attribution 4.0\nhttps://creativecommons.org/licenses/by/4.0/"


def make_sound(path, seconds=32, freq=440, volume=0.1):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                    "-af", f"volume={volume}", "-c:a", "aac", "-b:a", "128k", path], check=True)


def record(folder, tid="example-title", freq=440, seconds=32, volume=0.1, **over):
    os.makedirs(os.path.join(folder, "tracks"), exist_ok=True)
    tmp = os.path.join(folder, "tmp.m4a")
    make_sound(tmp, seconds, freq, volume)
    sha = pool.sha256_of(tmp)
    rel = f"tracks/{sha[:16]}.m4a"
    os.replace(tmp, os.path.join(folder, rel))
    t = {"id": tid, "file": rel, "sha256": sha, "title": "Example Title", "maker": "Example Maker", "dur": seconds, "bitrate": 128,
         "tags": {"mood": ["calm"], "tempo": "slow", "loop": False}, "licence": "CC-BY-4.0",
         "licence_url": "https://creativecommons.org/licenses/by/4.0/", "credit": CREDIT, "source": "https://example.org/example-title",
         "changes": "re-encoded", "from_pack": "neon-night"}
    t.update(over)
    return t


def write_volume(folder, tracks, vid="calm-and-warm", licence_text=None):
    doc = {"pool": 1, "id": vid, "name": "Calm and warm", "made": "28 November 2026", "tracks": tracks}
    with open(os.path.join(folder, "pool.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f)
    text = licence_text if licence_text is not None else "Credits\n\n" + "\n\n".join(t["credit"] for t in tracks) + "\n"
    with open(os.path.join(folder, "LICENCE.txt"), "w", encoding="utf-8") as f:
        f.write(text)


def zip_of(folder, path):
    with zipfile.ZipFile(path, "w") as z:
        for base, _d, files in os.walk(folder):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.relpath(full, folder).replace(os.sep, "/"))
    return path


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.vol = os.path.join(self.tmp, "v")
        os.makedirs(self.vol)

    def fails(self, why):
        got = pool.check(self.vol)
        self.assertFalse(got["ok"], got)
        self.assertTrue(any(why in p for p in got["problems"]), got["problems"])

    def test_a_good_volume_passes(self):
        write_volume(self.vol, [record(self.vol)])
        got = pool.check(self.vol)
        self.assertTrue(got["ok"], got)
        self.assertEqual((got["tracks"], got["volume"]), (1, "calm-and-warm"))

    def test_a_missing_credit_is_refused(self):
        write_volume(self.vol, [record(self.vol, credit="")])
        self.fails("no credit line")

    def test_a_credit_missing_from_licence_txt_is_refused(self):
        write_volume(self.vol, [record(self.vol)], licence_text="Nothing here\n")
        self.fails("not in LICENCE.txt, word for word")

    def test_the_credit_may_be_wrapped_differently_in_licence_txt(self):
        write_volume(self.vol, [record(self.vol)], licence_text="  ".join(CREDIT.split()) + "\n")
        self.assertTrue(pool.check(self.vol)["ok"])

    def test_licences_off_the_list_are_refused(self):
        for lic in ("CC-BY-SA-4.0", "CC-BY-NC-4.0", "GPL-3.0", "Unknown", "", None):
            with self.subTest(lic):
                shutil.rmtree(self.vol)
                os.makedirs(self.vol)
                write_volume(self.vol, [record(self.vol, licence=lic)])
                self.fails("not on the allowed list")

    def test_every_allowed_licence_passes(self):
        for lic in pool.ALLOWED:
            with self.subTest(lic):
                shutil.rmtree(self.vol)
                os.makedirs(self.vol)
                write_volume(self.vol, [record(self.vol, licence=lic, licence_url=pool.LICENCE_URLS[lic])])
                self.assertTrue(pool.check(self.vol)["ok"])

    def test_no_source_link_is_refused(self):
        write_volume(self.vol, [record(self.vol, source="http://example.org/x")])
        self.fails("https source link")

    def test_a_wrong_hash_is_refused(self):
        t = record(self.vol)
        t["sha256"] = "0" * 64
        write_volume(self.vol, [t])
        self.fails("the file is named tracks/")

    def test_a_changed_file_is_refused(self):
        t = record(self.vol)
        with open(os.path.join(self.vol, t["file"]), "ab") as f:
            f.write(b"x")
        write_volume(self.vol, [t])
        self.fails("does not match its sha256")

    def test_length_must_be_30_to_60_seconds(self):
        write_volume(self.vol, [record(self.vol, seconds=12)])
        self.fails("A track is 30 to 60 seconds")
        shutil.rmtree(self.vol)
        os.makedirs(self.vol)
        write_volume(self.vol, [record(self.vol, seconds=75)])
        self.fails("A track is 30 to 60 seconds")

    def test_tags_come_from_the_fixed_list(self):
        write_volume(self.vol, [record(self.vol, tags={"mood": ["calm", "warm", "retro"], "tempo": "slow", "loop": False})])
        self.fails("mood is one or two of")
        shutil.rmtree(self.vol)
        os.makedirs(self.vol)
        write_volume(self.vol, [record(self.vol, tags={"mood": ["spooky"], "tempo": "brisk", "loop": "yes"})])
        got = pool.check(self.vol)
        self.assertEqual(sum("tempo is slow" in p or "loop is true" in p or "mood is one" in p for p in got["problems"]), 3)

    def test_a_volume_over_40_tracks_is_refused(self):
        t = record(self.vol)
        write_volume(self.vol, [dict(t, id=f"t{i}") for i in range(41)])
        self.fails("more than the 40")

    def test_a_loud_track_is_a_note(self):
        t = record(self.vol, volume=5)
        write_volume(self.vol, [t])
        got = pool.check(self.vol)
        self.assertTrue(got["ok"], got)
        self.assertTrue(any("LUFS" in n for n in got["notes"]), got["notes"])

    def test_the_pool_json_must_exist_and_be_json(self):
        self.assertIn("pool.json is missing", pool.check(self.vol)["problems"][0])
        with open(os.path.join(self.vol, "pool.json"), "w") as f:
            f.write("{nope")
        self.assertIn("not JSON", pool.check(self.vol)["problems"][0])


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class Installing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "music-pool")

    def volume(self, vid, tracks):
        folder = os.path.join(self.tmp, "src-" + vid)
        os.makedirs(folder)
        write_volume(folder, tracks(folder), vid=vid)
        return zip_of(folder, os.path.join(self.tmp, vid + ".zip"))

    def test_install_lists_the_tracks_and_a_track_is_kept_once(self):
        a = self.volume("one", lambda f: [record(f, "alpha", 300), record(f, "beta", 500)])
        got = pool.install(a, self.root)
        self.assertEqual((got["volume"], got["added"], got["had"]), ("one", 2, 0))
        self.assertEqual(sorted(t["id"] for t in pool.index(self.root)), ["alpha", "beta"])
        # a second volume holding the same file adds nothing and keeps one copy
        b = self.volume("two", lambda f: [record(f, "alpha", 300), record(f, "gamma", 700)])
        got = pool.install(b, self.root)
        self.assertEqual((got["added"], got["had"]), (1, 1))
        files = os.listdir(os.path.join(self.root, "tracks"))
        self.assertEqual(len(files), 3)
        self.assertEqual(sorted(t["id"] for t in pool.index(self.root)), ["alpha", "beta", "gamma"])
        t = pool.find(self.root, "gamma")
        self.assertTrue(pool.track_path(self.root, t))
        self.assertTrue(t["name"].endswith(".m4a") and len(t["name"]) == 20)

    def test_a_volume_that_fails_the_check_installs_nothing(self):
        bad = self.volume("bad", lambda f: [record(f, "alpha", 300, credit="")])
        with self.assertRaises(pool.PoolError) as e:
            pool.install(bad, self.root)
        self.assertIn("no credit line", str(e.exception))
        self.assertEqual(pool.index(self.root), [])
        self.assertFalse(os.path.isdir(os.path.join(self.root, "tracks")))
        self.assertEqual([n for n in os.listdir(self.root) if n.startswith("volume-")], [])

    def test_the_same_id_with_a_different_file_is_refused(self):
        pool.install(self.volume("one", lambda f: [record(f, "alpha", 300)]), self.root)
        with self.assertRaises(pool.PoolError) as e:
            pool.install(self.volume("two", lambda f: [record(f, "alpha", 900)]), self.root)
        self.assertIn("as a different file", str(e.exception))

    def test_removing_a_volume_keeps_tracks_another_volume_holds_and_blocks_a_track_in_use(self):
        pool.install(self.volume("one", lambda f: [record(f, "alpha", 300), record(f, "beta", 500)]), self.root)
        pool.install(self.volume("two", lambda f: [record(f, "alpha", 300), record(f, "gamma", 700)]), self.root)
        with self.assertRaises(pool.PoolError) as e:
            pool.remove(self.root, "one", in_use=lambda tid: ["Comedy"] if tid == "beta" else [])
        self.assertIn("Comedy uses Example Title", str(e.exception))
        self.assertEqual(len(pool.volumes(self.root)), 2)
        gone = pool.remove(self.root, "one", in_use=lambda tid: [])
        self.assertEqual(gone, 1)  # beta only: alpha is also in volume two
        self.assertEqual(sorted(t["id"] for t in pool.index(self.root)), ["alpha", "gamma"])
        self.assertEqual(len(os.listdir(os.path.join(self.root, "tracks"))), 2)

    def test_a_use_of_a_track_another_volume_holds_does_not_block(self):
        pool.install(self.volume("one", lambda f: [record(f, "alpha", 300)]), self.root)
        pool.install(self.volume("two", lambda f: [record(f, "alpha", 300)]), self.root)
        self.assertEqual(pool.remove(self.root, "one", in_use=lambda tid: ["Comedy"]), 0)

    def test_the_pool_may_not_pass_200_tracks(self):
        old = pool.POOL_TRACKS
        pool.POOL_TRACKS = 2
        self.addCleanup(setattr, pool, "POOL_TRACKS", old)
        pool.install(self.volume("one", lambda f: [record(f, "alpha", 300), record(f, "beta", 500)]), self.root)
        with self.assertRaises(pool.PoolError) as e:
            pool.install(self.volume("two", lambda f: [record(f, "gamma", 700)]), self.root)
        self.assertIn("more than the 2 it may", str(e.exception))


class Unpacking(unittest.TestCase):
    def test_names_and_links_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../x.m4a", "tracks/evil.exe", "notes.txt", "/etc/passwd"):
                path = os.path.join(tmp, "z.zip")
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("pool.json", "{}")
                    z.writestr(name, "x")
                with self.assertRaises(pool.PoolError, msg=name):
                    pool.unpack(path, os.path.join(tmp, "out-" + str(abs(hash(name)))))

    def test_a_zip_without_pool_json_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "z.zip")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("LICENCE.txt", "x")
            with self.assertRaises(pool.PoolError) as e:
                pool.unpack(path, os.path.join(tmp, "out"))
            self.assertIn("pool.json is missing", str(e.exception))

    def test_not_a_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "z.zip")
            with open(path, "w") as f:
                f.write("hello")
            with self.assertRaises(pool.PoolError):
                pool.unpack(path, os.path.join(tmp, "out"))


@unittest.skipUnless(HAS_FFMPEG, "needs FFmpeg")
class TheBuilder(unittest.TestCase):
    """tools/build_music_pool.py on made-up tracks: licence filter, loudness, volumes that pass the check."""

    def setUp(self):
        import build_music_pool as b
        self.b = b
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def catalogue(self):
        root = os.path.join(self.tmp, "cat")
        os.makedirs(root)
        specs = [("a", "CC-BY-4.0", "Kevin MacLeod", 5, 70, 440), ("b", "CC0-1.0", "Someone", 0.02, 40, 330),
                 ("c", "CC-BY-SA-4.0", "Other", 0.1, 40, 220), ("d", "CC-BY-4.0", "kjartan_abel", 0.1, 40, 550),
                 ("e", "Unknown", "Nobody", 0.1, 40, 660), ("f", "CC-BY-4.0", "Short", 0.1, 10, 770)]
        tracks = []
        for tid, lic, who, vol, secs, freq in specs:
            path = os.path.join(root, tid + ".mp3")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={secs}",
                            "-af", f"volume={vol}", path], check=True)
            tracks.append({"id": tid, "title": f"Track {tid}", "artist": who, "source_url": f"https://example.org/{tid}", "licence": lic,
                           "licence_url": "https://example.org/licence", "credit": f"Track {tid} {who}\nLicensed under a licence", "file": tid + ".mp3",
                           "moods": ["calm"], "tempo_class": "slow", "loop": "", "packs": [1]})
        with open(os.path.join(root, "pool.json"), "w") as f:
            json.dump({"packs": {"1": "Test card"}, "tracks": tracks}, f)
        return os.path.join(root, "pool.json")

    def test_it_builds_checked_volumes_and_leaves_out_what_may_not_be_hosted(self):
        out = os.path.join(self.tmp, "out")
        self.assertEqual(self.b.main(["--pool", self.catalogue(), "--out", out]), 0)
        with open(os.path.join(out, "build-report.json")) as f:
            report = json.load(f)
        left = {x["id"]: x["why"] for x in report["left_out"]}
        self.assertIn("not on the allowed list", left["c"])
        self.assertIn("link only", left["d"])
        self.assertIn("unknown", left["e"].lower())
        self.assertIn("only 10 seconds", left["f"])
        self.assertEqual(sorted(t["id"] for t in report["tracks"]), ["a", "b"])
        for t in report["tracks"]:
            self.assertLessEqual(t["peak"], -1.0, t)
            self.assertLess(abs(t["lufs"] + 23.0), 1.0, t)  # the loud one and the quiet one both land at -23
            self.assertTrue(30.0 <= t["dur"] <= 60.0)
        self.assertTrue(all(v["bytes"] <= 25 * 1024 * 1024 and v["tracks"] <= 40 for v in report["volumes"]))
        # the zips are what the plug-in installs
        root = os.path.join(self.tmp, "pool")
        for v in report["volumes"]:
            pool.install(os.path.join(out, v["file"]), root)
        self.assertEqual(sorted(t["id"] for t in pool.index(root)), ["a", "b"])
        a = pool.find(root, "a")
        self.assertEqual(a["from_pack"], "test-card")
        self.assertIn("part from", a["changes"])  # a 70 second track is cut to 45 seconds

    def test_volumes_split_at_the_track_limit_and_the_size_limit(self):
        mk = lambda i, size: {"id": f"t{i}", "title": f"T{i}", "size": size, "tags": {"mood": ["calm"]}, "from_pack": ""}  # noqa: E731
        groups = self.b.plan_volumes([mk(i, 100) for i in range(80)])
        self.assertTrue(all(len(g[2]) <= 40 for g in groups))
        self.assertEqual(sum(len(g[2]) for g in groups), 80)
        groups = self.b.plan_volumes([mk(i, 9 * 1024 * 1024) for i in range(5)])
        self.assertTrue(all(sum(t["size"] for t in g[2]) <= 25 * 1024 * 1024 for g in groups))
        self.assertGreaterEqual(len(groups), 3)

    def test_tags_use_the_fixed_words(self):
        rec = {"moods": ["acoustic", "ambient", "tense"], "tempo_class": "fast", "title": "Funk Game Loop", "loop": "Maker says it loops.", "tempo_bpm": 120}
        tags = self.b.tags_for(rec, True)
        self.assertEqual(tags["mood"], ["warm", "calm"])
        self.assertEqual((tags["tempo"], tags["loop"], tags["bpm"]), ("fast", True, 120))
        self.assertFalse(self.b.tags_for(rec, False)["loop"])  # a cut part is not a loop
        self.assertFalse(self.b.tags_for(dict(rec, loop="Not stated as a loop by the maker."), True)["loop"])


if __name__ == "__main__":
    unittest.main()
