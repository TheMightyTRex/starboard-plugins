"""Create your own TV channel 0.14.0: plain words and one-time explainers (DASH-641, owner 28 November 2026)."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)

# The trade words the glossary replaces. They may stay in an explainer ("TV people call it an ident") and in ids and file names.
TRADE = re.compile(r"\b(idents?|promos?|straps?|bumpers?|PSAs?|broadcast packs?|holding slides?|break grids?|backing plate|conversions?)\b", re.I)


def words_in(node, key=""):
    """Every text a person reads in the manifest: labels, hints, choices, actions and cards."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("changes", "image", "path", "key", "id", "version", "homepage", "support_url", "example", "update", "group"):
                continue
            yield from words_in(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from words_in(v, key)
    elif isinstance(node, str) and key in ("label", "hint", "description", "confirm", "title", "small", "medium", "half", "wide", "full"):
        yield node


class TheManifestWords(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(TV, "starboard-plugin.json"), encoding="utf-8") as f:
            self.m = json.load(f)

    def test_no_trade_word_in_a_label_or_hint(self):
        for t in words_in(self.m):
            self.assertIsNone(TRADE.search(t), t)

    def test_the_house_rules_hold(self):
        for t in words_in(self.m):
            self.assertNotIn("—", t, t)
            self.assertIsNone(re.search(r"\b\w+n't\b|\b(it|that|there|let|you|we|they)'(s|ll|re|ve)\b", t), t)
            self.assertIsNone(re.search(r"\b(see|look|click|tap)\b", t, re.I), t)

    def test_groups_keep_their_keys(self):
        keys = [s["key"] for s in self.m["settings"]]
        for k in ("station_name", "picture", "guide_days", "address", "channels"):
            self.assertIn(k, keys)








class TheStationTab(unittest.TestCase):
    """Station and streaming (DASH-647): the choices most people make come first, and every key and default stays."""

    def setUp(self):
        with open(os.path.join(TV, "starboard-plugin.json"), encoding="utf-8") as f:
            self.rows = [x for x in json.load(f)["settings"] if x.get("group") == "Station"]

    def test_the_first_five_are_the_ones_most_people_make(self):
        self.assertEqual([x["key"] for x in self.rows][:5], ["station_name", "language", "picture", "most_at_once", "stop_after"])
        self.assertEqual([x["label"] for x in self.rows][2:5], ["Picture quality", "Channels playing at once", "Stop a channel when nobody is watching"])

    def test_the_rest_say_they_can_stay_as_they_are(self):
        for x in self.rows[5:]:
            if x["key"] != "address":
                self.assertIn("You can leave this as it is.", x["hint"], x["key"])

    def test_defaults_and_choice_values_are_as_before(self):
        by = {x["key"]: x for x in self.rows}
        self.assertEqual((by["picture"]["default"], [c["value"] for c in by["picture"]["choices"]]), ("720", ["720", "1080"]))
        self.assertEqual((by["most_at_once"]["default"], by["stop_after"]["default"], by["first_number"]["default"]), (2, 30, 1))

    def test_no_hint_has_a_sentence_over_25_words(self):
        for x in self.rows:
            for sentence in re.split(r"(?<=[.])\s", x.get("hint", "")):
                self.assertLessEqual(len(sentence.split()), 25, x["key"])




if __name__ == "__main__":
    unittest.main()
