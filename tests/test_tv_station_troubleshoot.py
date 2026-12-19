"""Create your own TV channel: Troubleshoot a channel (DASH-850, issue 347). On demand only, the channel's FFmpeg runs once
for a few seconds as the stream would run it, and the studio shows the log, the settings and the media details, with the
Jellyfin key hidden."""
import os
import shutil
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402
from test_tv_station import episodes  # noqa: E402
from test_tv_station_020 import App  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import troubleshoot  # noqa: E402


class TheRun(unittest.TestCase):
    def test_the_key_is_hidden_in_the_command_and_the_log(self):
        got = troubleshoot.hide('ffmpeg -headers Authorization: MediaBrowser Token="secret12345"\r\n -i http://jf/x?api_key=secret12345', "secret12345")
        self.assertNotIn("secret12345", got)
        self.assertIn('Token="(hidden)"', got)

    def test_log_lines_keep_their_level(self):
        got = troubleshoot.lines("[info] Input #0\n[h264 @ 0x55d0] [warning] past duration\n[error] Connection refused\nplain", "")
        self.assertEqual([x["level"] for x in got], ["info", "warning", "error", "info"])
        self.assertEqual(got[1]["text"], "past duration")

    def test_it_stops_after_its_time_and_one_runs_at_a_time(self):
        got = troubleshoot.run(["sh", "-c", "echo '[info] started' >&2; sleep 5"], "", seconds=0.5)
        self.assertTrue(got["stopped"])
        self.assertLess(got["ran_for"], 3)
        self.assertIn({"level": "info", "text": "started"}, got["log"])
        self.assertEqual(troubleshoot.summary(got)[0], "success")
        done = threading.Event()
        t = threading.Thread(target=lambda: (troubleshoot.run(["sh", "-c", "sleep 2"], "", seconds=1), done.set()))
        t.start()
        threading.Event().wait(0.2)
        with self.assertRaises(troubleshoot.Busy):
            troubleshoot.run(["true"], "")
        t.join()

    def test_a_failure_is_said_with_its_last_error(self):
        got = troubleshoot.run(["sh", "-c", "echo '[error] No such file' >&2; exit 1"], "")
        tone, said = troubleshoot.summary(got)
        self.assertEqual(tone, "danger")
        self.assertIn("No such file", said)

    @unittest.skipUnless(shutil.which("ffprobe"), "needs ffprobe")
    def test_a_file_that_cannot_be_read_says_why(self):
        got = troubleshoot.probe("http://jellyfin.invalid:8096/Videos/x/stream?static=true", "k")
        self.assertEqual(len(got), 1)
        self.assertIn("could not read", got[0]["details"])
        self.assertIn("not a programme", troubleshoot.probe("", "k")[0]["details"])


class TheStudio(App):
    def test_one_run_gives_the_report_and_never_the_key(self):
        cid = self.channel("Comedy", episodes("a", 4, 1500))
        seen = {}

        def run(argv, key, seconds=troubleshoot.SECONDS):
            seen["argv"], seen["key"] = argv, key
            return {"ran_for": 6.0, "stopped": True, "exit": None, "log": [{"level": "info", "text": "Input #0"}]}
        self.app.troubleshoot.run = run
        self.app.troubleshoot.probe = lambda url, key: [{"what": "File", "details": url}]
        try:
            got = self.app.studio_op({"op": "troubleshoot", "id": cid})
        finally:
            import importlib
            importlib.reload(self.app.troubleshoot)
        r = got["report"]
        self.assertEqual(r["tone"], "success")
        self.assertIn("played for 6 seconds", r["summary"])
        self.assertEqual(seen["key"], "k")
        self.assertIn("ffmpeg", seen["argv"][0])
        self.assertNotIn('Token="k"', r["command"])
        self.assertIn("Playing now", [x["what"] for x in r["settings"]])
        self.assertEqual(next(x["value"] for x in r["settings"] if x["what"] == "Converting"), "Yes")  # the station's name in the corner, by default

    def test_a_channel_with_nothing_or_gone(self):
        cid = self.channel("Empty")
        with self.assertRaises(Exception) as e:
            self.app.studio_op({"op": "troubleshoot", "id": cid})
        self.assertIn("nothing to play", str(e.exception))
        with self.assertRaises(Exception):
            self.app.studio_op({"op": "troubleshoot", "id": "00000000"})


if __name__ == "__main__":
    unittest.main()
