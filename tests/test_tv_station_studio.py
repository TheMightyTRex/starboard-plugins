"""The studio (0.23.0, DASH-699 phase 2): its page and files, the reads and changes it makes through the API, the settings that
stay in Starboard, and the plain words of everything a person reads in it."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import inherit  # noqa: E402
import model  # noqa: E402
import studiopage  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

STUDIO = os.path.join(TV, "studio")


class Api(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")
        self.app.state()

    def op(self, **body):
        return self.app.studio_op(body)["said"]

    def test_every_moved_setting_has_a_field_and_the_fields_are_the_moved_ones(self):
        got = self.app.studio_get("fields")
        keys = [f["key"] for f in got["fields"]]
        self.assertEqual(sorted(keys), sorted(inherit.MOVED))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len([k for k in keys if not k.startswith("dog_anim_")]), 26, "the 26 moved settings are in Station settings")
        for f in got["fields"]:
            self.assertIn(f["kind"], ("choice", "number", "switch"))
            self.assertIn(f["section"], got["sections"])
            if f["kind"] == "choice":
                self.assertTrue(f["choices"], f["key"])

    def test_a_choice_field_offers_what_the_model_accepts(self):
        for f in self.app.studio_get("fields")["fields"]:
            if f["kind"] == "choice" and f["key"].startswith("dog_") and not f["key"].startswith("dog_anim_"):
                for c in f["choices"]:
                    self.assertTrue(inherit._valid(f["key"][4:], c["value"]), (f["key"], c))

    def test_the_kept_settings_are_the_eight_and_say_what_they_hold(self):
        got = self.app.studio_get("settings")
        self.assertEqual([k["key"] for k in got["kept"]], list(inherit.KEPT))
        self.assertEqual(next(k for k in got["kept"] if k["key"] == "station_name")["value"], "Home TV")
        self.assertEqual(got["values"]["promo_keep"], {"value": 3, "origin": "pack"})
        self.op(op="set", scope="network", id="main", key="promo_keep", value=5)
        self.assertEqual(self.app.studio_get("settings")["values"]["promo_keep"], {"value": 5, "origin": "network"})

    def test_a_network_is_read_with_the_origin_of_each_value(self):
        self.op(op="set", scope="network", id="main", key="dog_size", value="large")
        got = self.app.studio_get("network/main")
        self.assertEqual(got["values"]["dog_size"], {"value": "large", "origin": "network"})
        self.assertEqual(got["values"]["dog_corner"]["origin"], "pack")
        self.assertEqual([c["id"] for c in got["channels"]], [self.cid])
        with self.assertRaises(LookupError):
            self.app.studio_get("network/nothere")

    def test_a_second_network_shows_the_tier_and_its_channels_follow_it(self):
        self.assertFalse(self.app.studio_get("model")["network_tier_shown"])
        self.op(op="add_network", name="Kids")
        m = self.app.studio_get("model")
        self.assertTrue(m["network_tier_shown"])
        kid = m["networks"][1]["id"]
        self.op(op="set", scope="network", id=kid, key="dog_corner", value="bottom_left")
        self.op(op="set_network", id=self.cid, network=kid)
        self.assertEqual(self.app.studio_get(f"channel/{self.cid}")["values"]["dog_corner"], {"value": "bottom_left", "origin": "network"})
        self.assertEqual([c["id"] for c in self.app.studio_get(f"network/{kid}")["channels"]], [self.cid])

    def test_the_channel_read_has_its_name_and_timing(self):
        got = self.app.studio_get(f"channel/{self.cid}")
        self.assertEqual(got["name"], "Comedy")
        self.assertEqual(set(got["timing"]), {"order", "run", "parts", "cooldown", "start_on", "break_seconds", "mid_break_seconds"})

    def test_timing_is_changed_with_the_choices_the_old_page_offers(self):
        self.op(op="channel", id=self.cid, key="start_on", value="60")
        self.op(op="channel", id=self.cid, key="break_seconds", value="120")
        self.op(op="channel", id=self.cid, key="order", value="shuffle")
        t = self.app.studio_get(f"channel/{self.cid}")["timing"]
        self.assertEqual((t["start_on"], t["break_seconds"], t["order"]), ("60", "120", "shuffle"))
        for body in ({"key": "start_on", "value": "7"}, {"key": "order", "value": "random"}, {"key": "colour", "value": "red"}):
            with self.assertRaises(model.ModelError):
                self.app.studio_op({"op": "channel", "id": self.cid, **body})
        with self.assertRaises(model.ModelError):
            self.app.studio_op({"op": "channel", "id": "00000000", "key": "order", "value": "shuffle"})

    def test_programmes_list_each_series_once_with_its_flag(self):
        s = self.app.state()
        ch = s["channels"][0]
        ch["eras"] = [{"lineup": [{"id": "e1", "group": "g1", "title": "Harbour lights", "kind": "Episode"}, {"id": "e2", "group": "g1", "title": "Harbour lights", "kind": "Episode"},
                                  {"id": "f1", "group": "f1", "title": "A quiet harbour", "kind": "Movie"}]}]
        self.app.save(s)
        self.op(op="flag", id=self.cid, programme="g1", flag="new")
        got = self.app.studio_get(f"programmes/{self.cid}")["programmes"]
        self.assertEqual([(p["title"], p["kind"], p["flag"]) for p in got], [("A quiet harbour", "Film", "auto"), ("Harbour lights", "Series", "new")])
        self.op(op="flag", id=self.cid, programme="g1", flag="auto")
        self.assertEqual(self.app.studio_get(f"programmes/{self.cid}")["programmes"][1]["flag"], "auto")

    def test_the_page_and_its_files(self):
        token = self.app.state()["token"]
        page = studiopage.page(token)
        self.assertIn(f"/t/{token}/studio/assets/tokens.css", page)
        self.assertIn('lang="en"', page)
        for name in ("tokens.css", "components.css", "font.woff2"):
            data, kind = studiopage.asset(name)
            self.assertTrue(data)
        for bad in ("../app.py", "app.py", "studio.js/../x", "", "STUDIO.JS", "a" * 60):
            self.assertIsNone(studiopage.asset(bad), bad)

    def test_the_page_says_so_when_the_front_end_is_not_built(self):
        old = studiopage.DIST
        studiopage.DIST = os.path.join(old, "none")
        try:
            self.assertIn("not built in this copy", studiopage.page("tok"))
            self.assertIsNone(studiopage.asset("studio.js"))
        finally:
            studiopage.DIST = old

    def test_a_change_the_model_refuses_comes_back_as_words(self):
        with self.assertRaises(model.ModelError):
            self.op(op="set", scope="channel", id=self.cid, key="dog_corner", value="middle")
        with self.assertRaises(model.ModelError):
            self.op(op="set", scope="network", id="main", key="promo_keep", value=99)


BANNED = re.compile(r"(?<![\w-])(see|sees|seen|seeing|look|looks|looked|looking|click\w*|tap|taps|tapped|tapping|enabl(e|es|ed|ing)|disabl(e|es|ed|ing)|"
                    r"toggl(e|es|ed|ing)|(de)?activat(e|es|ed|ing|ion|ions)|above|below|please|just|simply|simple|simplest|easy|easier|easily|advanced|"
                    r"drive|drives)(?![\w-])", re.I)
CONTRACTION = re.compile(r"\b\w+n't\b|\b(it|that|there|let|you|we|they|here|what)'(s|ll|re|ve|d)\b", re.I)
TRADE = re.compile(r"\b(idents?|promos?|straps?|PSAs?|holding slides?|backing plate)\b", re.I)


def strings_of_studiopage():
    for f in studiopage.FIELDS:
        yield from (f["label"], f.get("hint", ""), f.get("group", ""), *[c["label"] for c in f.get("choices", [])])
    yield from studiopage.SECTIONS.values()
    yield from studiopage.KEPT_LABELS.values()


def strings_of_source():
    """What a person reads in the front end's source: text between tags and quoted strings with a space in them."""
    for name in sorted(os.listdir(os.path.join(STUDIO, "src"))):
        if not name.endswith((".js", ".jsx")):
            continue
        with open(os.path.join(STUDIO, "src", name), encoding="utf-8") as fh:
            text = fh.read()
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        text = "\n".join(re.sub(r"(^|\s)//.*$", "", ln) for ln in text.splitlines())
        for m in re.finditer(r">([^<>{}\n][^<>{}]*)<", text):
            yield name, m.group(1)
        for m in re.finditer(r'"([^"\n]* [^"\n]*)"|`([^`\n]* [^`\n]*)`', text):
            s = m.group(1) or m.group(2)
            if not re.search(r"[=;]|^\s|\bclass\b|\bpref-|\.\w+\(", s):
                yield name, s


class PlainWords(unittest.TestCase):
    def check(self, where, t):
        self.assertIsNone(BANNED.search(t), f"{where}: {t}")
        self.assertNotIn("—", t, f"{where}: {t}")
        self.assertIsNone(CONTRACTION.search(t), f"{where}: {t}")
        self.assertIsNone(TRADE.search(t), f"{where}: {t}")

    def test_the_fields_the_server_names(self):
        for t in strings_of_studiopage():
            self.check("studiopage", t)

    def test_the_words_in_the_front_end_source(self):
        found = list(strings_of_source())
        self.assertGreater(len(found), 60, "the scan finds the studio's words")
        for name, t in found:
            self.check(name, t)

    def test_the_words_the_front_end_tests_rendered(self):
        """The tests in studio/test write every part they render here (tools/tv_studio_build.sh test); checked when there."""
        path = os.path.join(STUDIO, ".test-build", "rendered.html")
        if not os.path.isfile(path):
            self.skipTest("run tools/tv_studio_build.sh test first")
        text = re.sub(r"<[^>]*>", " ", open(path, encoding="utf-8").read())
        for t in re.split(r"\s{2,}", text):
            self.check("rendered", t)

    def test_sentence_case_in_headings_and_buttons(self):
        for f in studiopage.FIELDS:
            self.assertFalse(re.search(r"\b[a-z]+ [A-Z][a-z]+ [A-Z][a-z]+", f["label"].replace("Coming up next", "x")), f["label"])

    def test_no_work_name_in_the_studio(self):
        for root, _, files in os.walk(STUDIO):
            if "node_modules" in root or ".test-build" in root:
                continue
            for n in files:
                if n.endswith((".js", ".jsx", ".css", ".json", ".mjs")) and n != "package-lock.json":
                    with open(os.path.join(root, n), encoding="utf-8") as fh:
                        text = fh.read()
                    self.assertIsNone(re.search(r"lavanda|davidtrex", text, re.I), n)


class StartingFromAnOldSettingsFile(unittest.TestCase):
    """DASH-699: Starboard keeps the old values of the 26 moved settings through an update, so the first start reads them (see tools/tv_update_check.py)."""

    def test_the_manifest_never_asks_starboard_to_remove_a_moved_setting(self):
        with open(os.path.join(TV, "starboard-plugin.json"), encoding="utf-8") as f:
            m = json.load(f)
        steps = (m.get("update") or {}).get("migrations") or []
        for step in steps:
            gone = set(step.get("remove") or []) | set((step.get("rename") or {}).keys())
            self.assertEqual(gone & set(inherit.MOVED), set(), "a migration that removes a moved setting would lose its value before the first start")

    def test_the_settings_the_plug_in_reads_first_are_in_the_manifest_or_kept(self):
        with open(os.path.join(TV, "starboard-plugin.json"), encoding="utf-8") as f:
            m = json.load(f)
        keys = {s["key"] for s in m["settings"]}
        self.assertTrue(set(inherit.KEPT) <= keys)

    def test_starboards_own_update_keeps_the_moved_values(self):
        """Runs tools/tv_update_check.py when a Starboard checkout is named (STARBOARD_SRC)."""
        src = os.environ.get("STARBOARD_SRC")
        if not src or not os.path.isdir(src):
            self.skipTest("set STARBOARD_SRC to a Starboard checkout")
        import subprocess
        # origin/main now holds the studio, so compare with the last main before it (573cec1, tv-station 0.21.1).
        before = "573cec1"
        if subprocess.run(["git", "-C", ROOT, "cat-file", "-e", before + ":tv-station/starboard-plugin.json"], capture_output=True).returncode:
            self.skipTest("the commit before the studio is not in this clone")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "tv_update_check.py"), "--starboard", src, "--from", before], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
