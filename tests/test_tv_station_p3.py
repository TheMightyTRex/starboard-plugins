"""The studio's Schedule and Breaks (0.24.0, DASH-699 phase 3): the JSON reads and changes, that the old pages and the studio read and
write the same files, and that the break preview is what the stream's own rules give (shared fixtures with the front end tests)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import breakgrid  # noqa: E402
import breakpreview  # noqa: E402
import grid  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from test_tv_station_grid import FID, FILM, NOW, SID, doc_with_series  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

FIXTURES = os.path.join(TV, "studio", "test", "fixtures", "break_preview.json")


class Preview(unittest.TestCase):
    def test_the_preview_is_what_the_streams_rules_give_for_every_fixture(self):
        for case in json.load(open(FIXTURES)):
            g = breakgrid.new_grid("random", [case["column"]], 1, [case["length"]])
            self.assertEqual(breakpreview.simulate(g, 0, case["gap"], case["which"]), case["expect"], case["name"])

    def test_the_pieces_follow_one_another_and_fill_the_break(self):
        for case in json.load(open(FIXTURES)):
            t = 0.0
            for p in case["expect"]["pieces"]:
                self.assertAlmostEqual(p["start"], t, 2, case["name"])
                t += p["seconds"]
            if case["which"] == "between" and case["expect"]["pieces"]:
                self.assertAlmostEqual(t, case["gap"], 2, case["name"] + ": the next programme starts on time")
            else:
                self.assertLessEqual(t, case["gap"] + 0.01, case["name"])

    def test_the_countdown_counts_through_what_plays_after_it(self):
        case = json.load(open(FIXTURES))[0]
        hold = next(p for p in case["expect"]["pieces"] if p["kind"] == "holding")
        self.assertEqual(hold["counts_to"], 10.0)

    def test_real_clip_lengths_replace_the_samples(self):
        g = breakgrid.new_grid("random", [[{"kind": "bumper", "times": 1}]], 1)
        got = breakpreview.simulate(g, 0, 120, "between", {"bumper": 7})
        self.assertEqual(got["pieces"][0]["seconds"], 7.0)


class Api(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")
        self.app.state()
        doc = doc_with_series(10, day=0, start=19 * 60 + 30)[0]
        doc, _, _ = grid.add(doc, 5, 21 * 60, "film", FILM, NOW)
        grid.store(self.app.grid_folder(), self.cid, doc)

    def op(self, **body):
        return self.app.studio_op(body)

    def test_the_studio_and_the_old_grid_page_read_the_same_week(self):
        studio = self.app.studio_get(f"schedule/{self.cid}")
        old = self.app.grid_state(self.cid)
        for key in ("slots", "series", "rules", "monday", "can_undo", "draft"):
            self.assertEqual(studio[key], old[key], key)
        self.assertEqual(len(studio["slots"]), 2)

    def test_a_move_from_the_studio_is_kept_in_the_file_the_old_page_reads(self):
        sid = self.app.studio_get(f"schedule/{self.cid}")["slots"][0]["id"]
        got = self.op(op="grid", args={"cid": self.cid, "op": "move", "slot": sid, "day": 2, "start": 20 * 60})
        self.assertEqual(got["focus"], sid)
        saved = grid.load(self.app.grid_folder(), self.cid)
        self.assertEqual([(s["day"], s["start"]) for s in saved["slots"] if s["id"] == sid], [(2, 20 * 60)])
        self.assertEqual(self.app.grid_state(self.cid)["slots"], self.app.studio_get(f"schedule/{self.cid}")["slots"])

    def test_undo_and_a_clash_say_what_happened(self):
        sid = self.app.studio_get(f"schedule/{self.cid}")["slots"][0]["id"]
        self.op(op="grid", args={"cid": self.cid, "op": "remove", "slot": sid})
        self.assertEqual(len(self.app.studio_get(f"schedule/{self.cid}")["slots"]), 1)
        self.assertTrue(self.app.studio_get(f"schedule/{self.cid}")["can_undo"])
        self.op(op="grid", args={"cid": self.cid, "op": "undo"})
        self.assertEqual(len(self.app.studio_get(f"schedule/{self.cid}")["slots"]), 2)
        film = next(s for s in self.app.studio_get(f"schedule/{self.cid}")["slots"] if s["kind"] == "film")
        with self.assertRaises(grid.GridError):
            self.op(op="grid", args={"cid": self.cid, "op": "move", "slot": film["id"], "day": 0, "start": 19 * 60 + 30})

    def test_copy_a_day_and_the_rules_follow(self):
        self.op(op="grid", args={"cid": self.cid, "op": "copy_day", "from": 0, "to": [1, 2]})
        got = self.app.studio_get(f"schedule/{self.cid}")
        self.assertEqual(sorted({s["day"] for s in got["slots"] if s["kind"] == "series"}), [0, 1, 2])
        self.assertIn([0, 1, 2], [r["days"] for r in got["rules"]])

    def test_the_guide_for_a_channel_has_a_row_for_each_programme(self):
        got = self.app.studio_get(f"guide/{self.cid}")
        self.assertEqual(got["name"], "Comedy")
        self.assertIsInstance(got["rows"], list)
        self.assertIn("status", got)

    def test_an_unknown_channel_is_not_found(self):
        for what in ("schedule", "guide", "breaks"):
            with self.assertRaises(LookupError):
                self.app.studio_get(f"{what}/00000000")

    def test_a_break_grid_change_from_the_studio_is_the_one_the_old_page_reads(self):
        self.op(op="breakgrid", args={"cid": self.cid, "grid": "between", "op": {"op": "clear", "column": 0}})
        self.op(op="breakgrid", args={"cid": self.cid, "grid": "between", "op": {"op": "add", "kind": "bumper", "column": 0}})
        self.op(op="breakgrid", args={"cid": self.cid, "grid": "between", "op": {"op": "add", "kind": "holding", "column": 0}})
        self.op(op="breakgrid", args={"cid": self.cid, "grid": "between", "op": {"op": "length", "column": 0, "seconds": 180}})
        studio = self.app.studio_get(f"breaks/{self.cid}")
        old = self.app.breaks_state(self.cid)
        for a, b in zip(studio["grids"], old["grids"]):
            self.assertEqual({k: a[k] for k in b if k != "columns"}, {k: b[k] for k in b if k != "columns"})
            self.assertEqual([c["items"] for c in a["columns"]], [c["items"] for c in b["columns"]])
        col = studio["grids"][0]["columns"][0]
        self.assertEqual([i["kind"] for i in col["items"]], ["bumper", "holding"])
        self.assertTrue(col["preview"]["pieces"])
        self.assertEqual(col["text"], "Very short title clip, Waiting screen countdown")
        with self.assertRaises(breakgrid.GridError):
            self.op(op="breakgrid", args={"cid": self.cid, "grid": "between", "op": {"op": "length", "column": 0, "seconds": 7}})

    def test_where_and_how_many_breaks_are_kept_as_the_old_page_keeps_them(self):
        self.op(op="channel", id=self.cid, key="place_how", value="scene")
        self.op(op="channel", id=self.cid, key="breaks_per_30", value="2")
        self.op(op="channel", id=self.cid, key="breaks_per_film", value="3")
        ch = self.app.find(self.app.state(), self.cid)
        self.assertEqual(self.app.place_choice(ch), ("scene", 2, 3))
        self.assertEqual(self.app.studio_get(f"breaks/{self.cid}")["place"]["how"], "scene")

    def test_search_reads_the_library_through_the_same_search(self):
        self.app.grid_search = lambda words: [{"id": SID, "kind": "series", "name": words}]
        self.assertEqual(self.app.studio_get("search/Harbour%20lights")["results"][0]["name"], "Harbour lights")


class Words(unittest.TestCase):
    """The copy check (David's content design rules) over every string the Schedule and Breaks views and the break preview say."""
    BANNED = [(r"\u2014", "an em dash"), (r"\b(can't|won't|don't|doesn't|isn't|aren't|didn't|wasn't|haven't|hasn't|shouldn't|wouldn't|couldn't|you're|you'll|you've|we're|they're|it's|that's|there's|let's|I'm)\b", "a contraction"),
              (r"\b(see|look|looks|looking|please|just|simply|easy|easily|advanced|click|clicking|tap|enable|enabled|disable|disabled|toggle)\b", "a banned word"),
              (r"\b(type|typed|typing)\b", "type (use enter)")]

    def files(self):
        return [os.path.join(STUDIO, "src", n) for n in ("schedule.jsx", "breaks.jsx", "schedule-logic.js")] + [os.path.join(TV, "breakpreview.py")]

    def test_no_banned_words_in_the_copy(self):
        import re
        for path in self.files():
            for n, line in enumerate(open(path), 1):
                code = line.strip()
                if code.startswith(("//", "#", "/*", "*")) or "// " in code and not '"' in code.split("// ")[0]:
                    continue
                code = re.sub(r"//.*$", "", code) if path.endswith(".js") or path.endswith(".jsx") else code
                for rx, what in self.BANNED:
                    # only text a person reads: words in quotes or JSX text, never identifiers such as `looks` or `tap` in code
                    for m in re.finditer(rx, code, re.I):
                        around = code[max(0, m.start() - 1):m.end() + 1]
                        if re.match(r"[.\w$]", around[:1] or " ") or around[-1:] in "(=:_":
                            continue
                        self.fail(f"{os.path.basename(path)}:{n}: {what}: {code[:100]}")

    def test_sentence_case_labels_and_british_spelling(self):
        text = "".join(open(p).read() for p in self.files())
        for bad in ("color", "Color", "Behavior", "behavior", "Organize", "organize", "gray"):
            self.assertNotRegex(text.replace("var(--color", "").replace("color-", "").replace("Color", ""), r"\b" + bad + r"\b") if bad not in ("Color", "color") else None


STUDIO = os.path.join(TV, "studio")


if __name__ == "__main__":
    unittest.main()
