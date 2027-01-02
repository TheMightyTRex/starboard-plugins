"""Convert (22 December 2026, issue #286). David's answers (18 December 2026): VMAF decides a keep; a new file is kept
only when it saves at least 20% and passes VMAF, else the original stays; it runs in its own container, off by
default; originals are never deleted, they move to the holding folder.

FFmpeg, ffprobe and the VMAF tool are stand-ins here (small Python scripts), so the tests run anywhere and fast; the
real tools are checked in the image build (vmaf --version) and by the trial run in the pull request."""
import importlib.util
import json
import os
import re
import stat
import sys
import tempfile
import textwrap
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, manifest, starboard_cleaners  # noqa: E402

FAKE_FFPROBE = '''
import json, os, sys
p = sys.argv[-1]
name = os.path.basename(p)
if "broken" in name:
    sys.exit(1)
codec = "hevc" if "hevc" in name else "h264"
w, h = (3840, 2160) if "4k" in name else (1920, 1080)
print(json.dumps({"streams": [{"codec_name": codec, "width": w, "height": h}], "format": {"duration": "100.0"}}))
'''
FAKE_FFMPEG = '''
import os, sys
a = sys.argv[1:]
if "yuv4mpegpipe" in a:
    open(a[-1], "wb").close()
    sys.exit(0)
src, dst = a[a.index("-i") + 1], a[-1]
if os.environ.get("FAKE_FFMPEG_FAIL"):
    sys.stderr.write("Invalid data found")
    sys.exit(1)
with open(dst, "wb") as f:
    f.truncate(int(os.path.getsize(src) * float(os.environ.get("FAKE_RATIO", "0.5"))))
print("out_time_us=50000000", flush=True)
'''
FAKE_VMAF = '''
import json, os, sys
a = sys.argv[1:]
json.dump({"pooled_metrics": {"vmaf": {"mean": float(os.environ.get("FAKE_VMAF", "95.2"))}}}, open(a[a.index("-o") + 1], "w"))
'''
MB = 1024 * 1024


def tool(folder, name, body):
    path = os.path.join(folder, name)
    with open(path, "w") as f:
        f.write(f"#!{sys.executable}\n" + textwrap.dedent(body))
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path


def film(media, rel, size=300 * MB, age=7200):
    path = os.path.join(media, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)  # sparse: no real space used
    t = time.time() - age
    os.utime(path, (t, t))
    return path


def load(values=None):
    tmp = tempfile.TemporaryDirectory()
    media, run, data, bin_ = (os.path.join(tmp.name, n) for n in ("media", "run", "data", "bin"))
    for d in (media, run, data, bin_):
        os.makedirs(d)
    with open(os.path.join(run, "settings.json"), "w") as f:
        json.dump({"enabled": True, "start": "00:00", "stop": "23:59", **(values or {})}, f)
    os.environ.update({"MEDIA": media, "PLUGIN_RUN": run, "PLUGIN_DATA": data,
                       "FFMPEG": tool(bin_, "ffmpeg", FAKE_FFMPEG), "FFPROBE": tool(bin_, "ffprobe", FAKE_FFPROBE),
                       "VMAF": tool(bin_, "vmaf", FAKE_VMAF)})
    sys.path.insert(0, os.path.join(ROOT, "convert"))
    try:  # its own sbplugin, then out of the way, so other tests' "import app" and "import sbplugin" find their own
        for name in ("sbplugin", "convert_app"):
            sys.modules.pop(name, None)
        spec = importlib.util.spec_from_file_location("convert_app", os.path.join(ROOT, "convert", "app.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(os.path.join(ROOT, "convert"))
        sys.modules.pop("sbplugin", None)
    mod._tmp, mod._media, mod._run_dir = tmp, media, run
    return mod


def every_file(top):
    return sorted(os.path.relpath(os.path.join(h, n), top) for h, _, ns in os.walk(top) for n in ns)


class InTheManifest(unittest.TestCase):
    def test_its_own_container_off_by_default_with_the_holding_folder(self):
        m = manifest("convert")
        self.assertEqual(m["permissions"], ["library:holding", "resources:more"])
        self.assertEqual(m["starboard_api"], ">=1.35 <2.0", "resources:more came in plug-in API 1.35")
        self.assertEqual(m["switch"], "enabled")
        self.assertIs(next(s for s in m["settings"] if s["key"] == "enabled")["default"], False)
        (main,) = m["containers"]
        self.assertRegex(main["image"], r"^ghcr\.io/themightytrex/starboard-plugin-convert(:\d+\.\d+\.\d+|@sha256:[0-9a-f]{64})$",
                         "its own image, built by hand at release, then pinned by digest")
        self.assertEqual((main["user"], main["volumes"]), ("media", ["data", "media:holding"]))
        self.assertEqual(main.get("network", "default"), "default", "it reaches nothing but Starboard")
        self.assertLessEqual(m["resources"]["main"]["memory"], 2048, "the app ceiling, with resources:more")
        self.assertLessEqual(m["resources"]["main"]["cpus"], 4.0)
        cores = next(s for s in m["settings"] if s["key"] == "cores")
        self.assertEqual(([c["value"] for c in cores["choices"]], cores["default"]), (["2", "3", "4"], "2"), "David chose 2 to 4 cores")
        self.assertIs(next(s for s in m["settings"] if s["key"] == "four_k")["default"], False)

    def test_the_twenty_percent_floor_cannot_be_lowered(self):
        saving = next(s for s in manifest("convert")["settings"] if s["key"] == "saving")
        self.assertEqual((saving["default"], saving["min"]), (20, 20))

    def test_the_only_removal_is_of_its_own_work_files(self):
        src = open(os.path.join(ROOT, "convert", "app.py"), encoding="utf-8").read()
        self.assertEqual(len(re.findall(r"os\.remove\(|os\.unlink\(|rmtree|\.unlink\(", src)), 1)
        self.assertIn("def _remove_own", src)

    def test_the_image_builds_vmaf_from_checked_source(self):
        docker = open(os.path.join(ROOT, "convert", "Dockerfile"), encoding="utf-8").read()
        self.assertRegex(docker, r"sha256sum -c")
        self.assertIn("USER 10001:10001", docker)


class Converting(unittest.TestCase):
    def setUp(self):
        self.app = load()
        self.media = self.app._media
        os.environ.pop("FAKE_RATIO", None)
        os.environ.pop("FAKE_VMAF", None)
        os.environ.pop("FAKE_FFMPEG_FAIL", None)

    def tearDown(self):
        self.app._tmp.cleanup()

    def test_kept_moves_the_original_to_holding_and_the_new_file_takes_its_name(self):
        film(self.media, "movies/A Film (2001)/A Film (2001).mkv")
        rec = self.app.convert("movies/A Film (2001)/A Film (2001).mkv")
        self.assertEqual(rec["result"], "kept", rec)
        self.assertEqual((rec["saved"], rec["vmaf"]), (50.0, 95.2))
        self.assertEqual(every_file(self.media), [".holding/convert/movies/A Film (2001)/A Film (2001).mkv",
                                                  "movies/A Film (2001)/A Film (2001).mkv"])
        self.assertEqual(os.path.getsize(os.path.join(self.media, "movies/A Film (2001)/A Film (2001).mkv")), 150 * MB)

    def test_less_than_twenty_percent_keeps_the_original(self):
        os.environ["FAKE_RATIO"] = "0.81"
        film(self.media, "movies/B/B.mkv")
        rec = self.app.convert("movies/B/B.mkv")
        self.assertEqual((rec["result"], rec["why"]), ("not kept", "Saved only 19%, less than 20%"))
        self.assertEqual(every_file(self.media), ["movies/B/B.mkv"], "the original untouched, the work file gone")
        self.assertEqual(os.path.getsize(os.path.join(self.media, "movies/B/B.mkv")), 300 * MB)

    def test_a_low_vmaf_keeps_the_original(self):
        os.environ["FAKE_VMAF"] = "88.4"
        film(self.media, "tv/Show/Season 01/S01E01.mp4")
        rec = self.app.convert("tv/Show/Season 01/S01E01.mp4")
        self.assertEqual((rec["result"], rec["why"]), ("not kept", "VMAF 88.4, under 93"))
        self.assertEqual(every_file(self.media), ["tv/Show/Season 01/S01E01.mp4"])

    def test_a_failed_encode_keeps_the_original(self):
        os.environ["FAKE_FFMPEG_FAIL"] = "1"
        film(self.media, "movies/C/C.mkv")
        rec = self.app.convert("movies/C/C.mkv")
        self.assertEqual(rec["result"], "failed")
        self.assertIn("Invalid data", rec["why"])
        self.assertEqual(every_file(self.media), ["movies/C/C.mkv"])

    def test_what_it_skips(self):
        film(self.media, "movies/Big/Big.mkv", 900 * MB)
        film(self.media, "movies/Small/Small.mkv", 50 * MB)
        film(self.media, "movies/New/New.mkv", age=60)
        film(self.media, "movies/Old/Old.avi")
        film(self.media, "movies/.hidden/H.mkv")
        film(self.media, "tv/Show/S01E01.mkv", 400 * MB)
        self.assertEqual(self.app.candidates(), ["movies/Big/Big.mkv", "tv/Show/S01E01.mkv"])
        self.app.keep("records", [{"rel": "movies/Big/Big.mkv", "size": 900 * MB, "at": 1, "result": "not kept", "why": "x"}])
        self.assertEqual(self.app.candidates(), ["tv/Show/S01E01.mkv"], "each file is tried once")
        film(self.media, "movies/D/D.hevc.mkv")
        film(self.media, "movies/E/E.4k.mkv")
        self.assertEqual(self.app.convert("movies/D/D.hevc.mkv")["why"], "Already HEVC")
        self.assertIn("1080p", self.app.convert("movies/E/E.4k.mkv")["why"])

    def test_cores_set_the_threads(self):
        self.assertEqual(self.app.cores(), 2)
        for value, n in (("4", 4), ("3", 3), ("16", 2), ("x", 2)):
            self.app = load({"cores": value})
            self.assertEqual(self.app.cores(), n, value)
        self.assertIn("pools=4:frame-threads=2", " ".join(self.app.encoder("hevc", 4)))
        self.assertIn("lp=3", " ".join(self.app.encoder("av1", 3)))

    def test_four_k_files_only_when_turned_on(self):
        self.app = load({"four_k": True})
        self.assertEqual(self.app.largest(), (3840, 2160))
        self.assertEqual(load().largest(), (1920, 1080))

    def test_series_can_be_left_out(self):
        self.app = load({"series": False})
        film(self.app._media, "tv/Show/S01E01.mkv")
        film(self.app._media, "movies/F/F.mkv")
        self.assertEqual(self.app.candidates(), ["movies/F/F.mkv"])

    def test_put_back_returns_the_original_and_sets_the_copy_aside(self):
        film(self.media, "movies/G/G.mkv")
        self.app._record(self.app.convert("movies/G/G.mkv"))
        page = self.app.held_post({"action": "restore", "id": "movies/G/G.mkv"})
        self.assertIn("Put back G.mkv", page["said"])
        self.assertEqual(every_file(self.media), [".holding/convert/.replaced/movies/G/G.mkv", "movies/G/G.mkv"])
        self.assertEqual(os.path.getsize(os.path.join(self.media, "movies/G/G.mkv")), 300 * MB)
        self.assertEqual(self.app.held(), [])

    def test_only_its_own_work_files_are_removed(self):
        path = film(self.media, "movies/H/H.mkv")
        self.app._remove_own(path)
        self.assertTrue(os.path.exists(path))

    def test_hours_may_run_past_midnight(self):
        import datetime as dt
        self.app = load({"start": "22:00", "stop": "06:00"})
        at = lambda h: dt.datetime(2026, 12, 22, h, 30)  # noqa: E731
        self.assertEqual([self.app.in_hours(at(h)) for h in (21, 22, 2, 6)], [False, True, True, False])

    def test_off_by_default_starts_nothing(self):
        self.app = load({"enabled": False})
        film(self.app._media, "movies/I/I.mkv")
        self.app.tick()
        self.assertFalse(self.app.running())
        self.assertEqual(self.app.card()["status"], "inactive")

    def test_card_and_pages_pass_starboards_checks(self):
        film(self.media, "movies/J/J.mkv")
        self.app._record(self.app.convert("movies/J/J.mkv"))
        card = self.app.card()
        self.assertEqual((card["value"], card["note"]), (150 * MB, "1 file converted, 0 files kept as they were"))
        cleaners = starboard_cleaners()
        if not cleaners:
            self.skipTest("Starboard's source is not here (STARBOARD_SRC)")
        plugin_cards, plugin_custom = cleaners
        plugin_cards.clean("stat", card, strict=True)
        plugin_cards.clean("stat", manifest("convert")["cards"][0]["example"], strict=True)
        plugin_custom.clean(self.app.held_screen())
        plugin_custom.clean(self.app.results_screen())


if __name__ == "__main__":
    unittest.main()
