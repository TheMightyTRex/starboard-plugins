"""Create your own TV channel 1.0.1: rules for what a channel shows (DASH-844, issue 341). Rules over the fields Jellyfin keeps,
read once with the line-up, beside the ticked series, films, collections, playlists, genres and decades. No search engine."""
import importlib
import json
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import library  # noqa: E402
import model  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

DAY = 86400
NOW = 1_800_000_000.0  # 15 January 2027
TODAY = NOW / DAY


def item(iid, kind="Movie", mins=100, rating="PG", added="2027-01-10", studios=("Pixar",), people=(), tags=(), langs=("eng",), size=(1920, 1080), series=None, name=None):
    out = {"Id": iid, "Type": kind, "Name": name or iid, "RunTimeTicks": int(mins * 6e8), "OfficialRating": rating, "DateCreated": f"{added}T10:00:00Z",
           "Studios": [{"Name": s} for s in studios], "People": [{"Name": n, "Type": t} for n, t in people], "Tags": list(tags),
           "MediaStreams": [{"Type": "Video", "Width": size[0], "Height": size[1]}] + [{"Type": "Audio", "Language": lang, "Index": k + 1} for k, lang in enumerate(langs)]}
    if kind == "Episode":
        out.update({"SeriesId": series, "SeriesName": series, "ParentIndexNumber": 1, "IndexNumber": int(iid[-1])})
    return out


TOY = item("toy", people=(("Tom Hanks", "Actor"), ("John Lasseter", "Director")), tags=("Family",))
CAST = item("cast", rating="12A", studios=("ImageMovers",), people=(("Tom Hanks", "Actor"), ("Robert Zemeckis", "Director")), added="2026-06-01", mins=143)
OLD = item("old", rating="U", studios=("MGM",), size=(720, 576), langs=("fre",), added="2020-01-01", mins=95)
EPS = [item(f"ep{k}", "Episode", mins=29, rating="", studios=(), series="s1", tags=(), langs=("eng", "jpn")) for k in (1, 2)]
SERIES = {"Id": "s1", "Type": "Series", "OfficialRating": "TV-PG", "Studios": [{"Name": "BBC One"}], "People": [{"Name": "Joanna Lumley", "Type": "Actor"}], "Tags": ["Comedy classics"]}
ALL = [TOY, CAST, OLD] + EPS


def facts(i):
    return library.facts(i, SERIES if i.get("SeriesId") else None)


def rule(field, op, value):
    return library.check_rule({"field": field, "op": op, "value": value})


def names(rules, match="all"):
    return [i["Id"] for i in ALL if library.keep(rules, match, facts(i), TODAY)]


class Rules(unittest.TestCase):
    def test_a_rule_is_checked_and_said_in_words(self):
        self.assertEqual(library.rule_words(rule("rating", "is", " PG ,12A,")), "Content rating is PG or 12A")
        self.assertEqual(library.rule_words(rule("runtime", "under", "030")), "Running time under 30 minutes")
        self.assertEqual(library.rule_words(rule("added", "before", "365")), "Added to the library more than 365 days ago")
        self.assertEqual(library.rule_words(rule("resolution", "at_least", "1080")), "Picture size at least 1080p")
        for bad in ({"field": "colour", "op": "is", "value": "x"}, {"field": "rating", "op": "over", "value": "PG"}, {"field": "rating", "op": "is", "value": " , "},
                    {"field": "runtime", "op": "under", "value": "0"}, {"field": "runtime", "op": "under", "value": "ten"}, {"field": "kind", "op": "is", "value": "show"}):
            with self.assertRaises(ValueError):
                library.check_rule(bad)

    def test_each_field_matches_what_jellyfin_keeps(self):
        self.assertEqual(names([rule("kind", "is", "film")]), ["toy", "cast", "old"])
        self.assertEqual(names([rule("rating", "is", "pg, tv-pg")]), ["toy", "ep1", "ep2"])  # an episode takes its series' rating
        self.assertEqual(names([rule("rating", "is_not", "12A")]), ["toy", "old", "ep1", "ep2"])
        self.assertEqual(names([rule("added", "within", "30")]), ["toy", "ep1", "ep2"])
        self.assertEqual(names([rule("added", "before", "365")]), ["old"])
        self.assertEqual(names([rule("runtime", "under", "30")]), ["ep1", "ep2"])
        self.assertEqual(names([rule("runtime", "over", "120")]), ["cast"])
        self.assertEqual(names([rule("studio", "is", "pixar")]), ["toy"])
        self.assertEqual(names([rule("network", "is", "BBC One")]), ["ep1", "ep2"])  # a film has no network
        self.assertEqual(names([rule("actor", "is", "Tom Hanks")]), ["toy", "cast"])
        self.assertEqual(names([rule("actor", "is", "joanna lumley")]), ["ep1", "ep2"])  # the series' cast
        self.assertEqual(names([rule("director", "is", "Robert Zemeckis, John Lasseter")]), ["toy", "cast"])
        self.assertEqual(names([rule("tag", "is", "family, comedy classics")]), ["toy", "ep1", "ep2"])
        self.assertEqual(names([rule("language", "is", "fr")]), ["old"])  # fr is fre or fra
        self.assertEqual(names([rule("language", "is", "jpn")]), ["ep1", "ep2"])
        self.assertEqual(names([rule("resolution", "under", "720")]), ["old"])
        self.assertEqual(names([rule("resolution", "at_least", "1080")]), ["toy", "cast", "ep1", "ep2"])

    def test_every_rule_or_any_rule(self):
        both = [rule("actor", "is", "Tom Hanks"), rule("rating", "is", "12A")]
        self.assertEqual(names(both), ["cast"])
        self.assertEqual(names(both, "any"), ["toy", "cast"])


class Jellyfin:
    """Answers the line-up's questions from ALL, and counts them."""

    def __init__(self):
        self.asked = []

    def __call__(self, path, method=None, data=None):
        self.asked.append(path)
        q = dict(urllib.parse.parse_qsl(path.partition("?")[2]))
        if q.get("Ids") == "s1":
            return {"Items": [SERIES], "TotalRecordCount": 1}
        if q.get("ParentId") == "s1":
            return {"Items": EPS, "TotalRecordCount": 2}
        if q.get("IncludeItemTypes") == "Movie,Episode":  # the whole library
            return {"Items": ALL, "TotalRecordCount": len(ALL)}
        if q.get("Genres") == "Family":
            return {"Items": [TOY, CAST, {"Id": "s1", "Type": "Series"}], "TotalRecordCount": 3}
        return {"Items": [], "TotalRecordCount": 0}


class Lineup(unittest.TestCase):
    def setUp(self):
        importlib.reload(library)  # another test may have put a made-up line-up in its place
    def test_rules_narrow_the_ticked_ones_and_read_the_fields_they_need_once(self):
        jf = Jellyfin()
        got = library.lineup(jf, [{"kind": "genre", "id": "Family"}], [rule("network", "is", "BBC One")], "all", NOW)
        self.assertEqual([e["id"] for e in got], ["ep1", "ep2"])
        self.assertIn("Studios", jf.asked[0])
        self.assertNotIn("People", jf.asked[0])  # only the fields a rule needs
        self.assertEqual(sum(1 for p in jf.asked if "Ids=s1" in p), 1)  # each series once
        self.assertEqual(set(got[0]), set(library.entry(EPS[0])))  # the line-up keeps only what it always had

    def test_without_rules_nothing_changes(self):
        jf = Jellyfin()
        got = library.lineup(jf, [{"kind": "genre", "id": "Family"}])
        self.assertEqual([e["id"] for e in got], ["toy", "cast", "ep1", "ep2"])
        self.assertNotIn("Studios", jf.asked[0])
        self.assertFalse(any("Ids=s1" in p for p in jf.asked))

    def test_rules_with_nothing_ticked_choose_from_the_whole_library(self):
        got = library.lineup(Jellyfin(), [], [rule("kind", "is", "film"), rule("runtime", "under", "120")], "all", NOW)
        self.assertEqual([e["id"] for e in got], ["toy", "old"])
        self.assertEqual(library.lineup(Jellyfin(), []), [])


class Studio(App):
    def setUp(self):
        importlib.reload(library)
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")

    def op(self, **body):
        return self.app.studio_op({"id": self.cid, **body})

    def test_the_studio_reads_adds_matches_and_removes_rules(self):
        got = self.app.studio_get(f"sources/{self.cid}")
        self.assertEqual((got["rules"], got["match"], got["most_rules"]), ([], "all", 12))
        self.assertEqual([f["value"] for f in got["rule_fields"]], list(library.RULE_FIELDS))
        runtime = next(f for f in got["rule_fields"] if f["value"] == "runtime")
        self.assertEqual((runtime["kind"], runtime["unit"], [o["label"] for o in runtime["ops"]]), ("number", "minutes", ["under", "at least"]))
        r = self.op(op="rule_add", field="actor", compare="is", value="Tom Hanks")
        self.assertEqual(r["said"], "Added the rule: Actor is Tom Hanks")
        self.op(op="rule_add", field="runtime", compare="under", value="30")
        with self.assertRaises(model.ModelError):
            self.op(op="rule_add", field="actor", compare="is", value="Tom Hanks")  # the same rule twice
        with self.assertRaises(model.ModelError):
            self.op(op="rule_add", field="actor", compare="over", value="Tom Hanks")
        self.assertEqual(self.op(op="rules_match", value="any")["said"], "Shows what matches any rule, saved")
        ch = self.app.find(self.app.state(), self.cid)
        self.assertEqual((len(ch["rules"]), ch["rules_match"]), (2, "any"))
        self.assertEqual(self.op(op="rule_remove", index=0)["said"], "Removed the rule: Actor is Tom Hanks")
        self.op(op="rule_remove", index=0)
        self.assertNotIn("rules", self.app.find(self.app.state(), self.cid))
        with self.assertRaises(model.ModelError):
            self.op(op="rule_remove", index=0)

    def test_a_refresh_reads_the_line_up_with_the_rules(self):
        self.app.jf = Jellyfin()
        self.op(op="rule_add", field="kind", compare="is", value="film")
        self.op(op="rule_add", field="actor", compare="is", value="Tom Hanks")
        self.app.refresh_channel(self.cid, NOW)
        ch = self.app.find(self.app.state(), self.cid)
        self.assertEqual([e["id"] for e in ch["eras"][-1]["lineup"]], ["toy", "cast"])
        self.assertEqual(self.app.studio_get(f"sources/{self.cid}")["rules"][1]["words"], "Actor is Tom Hanks")

    def test_at_most_twelve_rules(self):
        for n in range(12):
            self.op(op="rule_add", field="runtime", compare="under", value=str(n + 1))
        with self.assertRaises(model.ModelError):
            self.op(op="rule_add", field="runtime", compare="under", value="99")


if __name__ == "__main__":
    unittest.main()
