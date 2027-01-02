"""AudioBookBay (cached) plug-in (DASH-840): the parser reads saved real pages; the cache finds by every word in relevance order; the
reader keeps to its rules (robots.txt, 20 to 40 seconds apart, stops on a refusal, a limit, a bot check or repeated errors, waits for
the next run); the answers Starboard asks for have the right shape; the manifest says plainly what it is. No network: every request
is made by a fake that serves the saved pages."""
import base64
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.robotparser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, load, pinned_or_next, starboard_cleaners  # noqa: E402

FOLDER = os.path.join(ROOT, "audiobookbay")
FIX = os.path.join(ROOT, "tests", "fixtures", "audiobookbay")


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


def manifest():
    with open(os.path.join(FOLDER, "starboard-plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def helper(values=None):
    sys.path.insert(0, FOLDER)
    for name in ("abbparse", "abbstore", "abbscraper", "sbplugin"):
        sys.modules.pop(name, None)
    mod = load("audiobookbay", values)
    sys.path.remove(FOLDER)
    return mod


SITE = "https://audiobookbay.lu"
PAGES = {
    f"{SITE}/robots.txt": fixture("robots.txt"),
    f"{SITE}/": fixture("listing-home-page2.html"),
    f"{SITE}/page/2/": fixture("listing-category-scifi.html"),
    f"{SITE}/page/3/": fixture("listing-search-star-trek.html"),
    f"{SITE}/abss/nights-child-detective-murdoch-5-maureen-jennings/": fixture("details-night-s-child.html"),
    f"{SITE}/abss/mr-nightmare-book-1-joe-scipione/": fixture("details-mr-nightmare.html"),
}


class FakeSite:
    """get(url) for the reader: serves PAGES (a listing that repeats once the pages run out), records every request."""

    def __init__(self, mod, pages=None, status=None, headers=None, body=None):
        self.abb, self.pages, self.status, self.headers, self.body, self.urls = mod, dict(PAGES if pages is None else pages), status, headers or {}, body, []

    def __call__(self, url):
        self.urls.append(url)
        if self.status and not url.endswith("robots.txt"):
            return self.abb.scraper.Reply(self.status, self.body if self.body is not None else "", self.headers)
        if url in self.pages:
            return self.abb.scraper.Reply(200, self.pages[url])
        return self.abb.scraper.Reply(404, "not found")


def reader(mod, site, **kw):
    sleeps = []
    sc = mod.scraper.Scraper(mod.store(), SITE, site, kw.pop("budget", 40), sleep=sleeps.append, uniform=lambda a, b: (a + b) / 2, **kw)
    sc.slept = sleeps
    return sc


class Parser(unittest.TestCase):
    def setUp(self):
        self.p = helper().parse

    def test_a_listing_page_gives_every_audiobook_with_its_facts(self):
        items, pages = self.p.listing(fixture("listing-home-page2.html"))
        self.assertEqual((len(items), pages), (9, 500))
        first = items[0]
        self.assertEqual(first["slug"], "veiled-come-the-wicked-patrick-c-harrison-iii-chris-miller")
        self.assertEqual((first["posted"], first["format"], first["language"]), ("2026-12-16", "M4B", "English"))
        self.assertTrue(first["cover"].startswith("https://m.media-amazon.com/"))
        self.assertEqual(first["categories"], ["Adults", "Horror", "Westerns"])
        self.assertGreater(first["size"], 300_000_000)

    def test_a_search_page_says_how_many_pages_it_has(self):
        items, pages = self.p.listing(fixture("listing-search-star-trek.html"))
        self.assertEqual((len(items), pages), (9, 12))
        self.assertIn("Star Trek", items[0]["title"])

    def test_a_details_page_gives_the_hash_the_trackers_the_author_and_the_narrator(self):
        d = self.p.details(fixture("details-mr-nightmare.html"))
        self.assertEqual(d["infohash"], "c0497cdd456da5c43b0a064e6b644e38e242b4e4")
        self.assertEqual((d["author"], d["narrator"], d["format"]), ("Joe Scipione", "Amber Dekkers", "M4B"))
        self.assertEqual(d["categories"], ["Horror", "Teen & Young Adult", "Thriller"])
        self.assertTrue(all(t.startswith(("udp://", "http://", "https://")) for t in d["trackers"]) and 0 < len(d["trackers"]) <= 12)
        self.assertEqual(self.p.details(fixture("details-night-s-child.html"))["abridged"], "Unabridged")

    def test_no_sign_in_is_needed_for_the_hash(self):
        self.assertNotIn("password", fixture("details-mr-nightmare.html").lower().split("commentzone")[0])
        self.assertTrue(self.p.details(fixture("details-night-s-child.html"))["infohash"])

    def test_a_page_with_nothing_in_it_gives_nothing(self):
        self.assertEqual(self.p.listing("<html></html>"), ([], 0))
        self.assertEqual(self.p.details("<html></html>")["infohash"], "")

    def test_titles_split_into_title_author_and_series(self):
        s = self.p.split_title
        self.assertEqual(s("Night’s Child (Detective Murdoch #5 - Maureen Jennings"), ("Night’s Child", "Maureen Jennings", "Detective Murdoch", 5))
        self.assertEqual(s("Nether Vortex: The Nether Series, Book 2 - Kevin J. Anderson"), ("Nether Vortex", "Kevin J. Anderson", "The Nether Series", 2))
        self.assertEqual(s("The Board - Katy Farber"), ("The Board", "Katy Farber", "", None))
        self.assertEqual(s("Star Trek: Khan - Nicholas Meyer, Kirsten Beyer")[1], "Nicholas Meyer, Kirsten Beyer")
        self.assertEqual(s("Dune - Part 1", "Frank Herbert")[1], "Frank Herbert")

    def test_dates_and_sizes(self):
        self.assertEqual(self.p.when("16 Dec 2026"), "2026-12-16")
        self.assertEqual(self.p.when("31 Feb 2026"), "")
        self.assertEqual(self.p.size_bytes("1.5", "GBs"), int(1.5 * 1024 ** 3))
        self.assertEqual(self.p.size_bytes("116.09", "MBs"), int(116.09 * 1024 ** 2))


class Cache(unittest.TestCase):
    def setUp(self):
        self.abb = helper()
        self.s = self.abb.store()
        for name in ("listing-home-page2.html", "listing-category-scifi.html", "listing-search-star-trek.html"):
            for it in self.abb.parse.listing(fixture(name))[0]:
                self.s.upsert(SITE, it, 1000)

    def titles(self, **kw):
        return [r["title"] for r in self.s.find(**kw)[0]]

    def test_every_word_must_match_and_the_stop_words_are_ignored(self):
        self.assertEqual(self.titles(q="the star trek khan"), ["Star Trek: Khan"])
        self.assertEqual(self.titles(q="star trek nonexistentword"), [])
        self.assertEqual(self.s.find(q="the of and")[1], 0)

    def test_a_title_match_comes_before_a_match_only_in_the_category(self):
        self.s.upsert(SITE, {"slug": "cat-only", "title": "Quiet Harbour - Someone Else", "categories": ["Star Trek"], "posted": "2026-12-20"}, 1000)
        order = self.titles(q="star trek", order="match")
        self.assertIn("Star Trek: Khan", order)
        self.assertEqual(order[-1], "Quiet Harbour")

    def test_the_last_word_may_be_the_start_of_a_word(self):
        self.assertIn("Star Trek: Khan", self.titles(q="star trek kha"))

    def test_newest_first_by_date(self):
        dates = [r["posted"] for r in self.s.find()[0]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_authors_series_and_categories_group_and_filter(self):
        names = dict(self.s.groups("authors", 100)[0])
        self.assertIn("David Mack", names)
        self.assertEqual({r["author"] for r in self.s.find(author="David Mack")[0]} <= {r["author"] for r in self.s.find(q="mack")[0]}, True)
        self.assertTrue(dict(self.s.groups("categories", 100)[0]).get("Sci-Fi"))
        self.assertTrue(all("Sci-Fi" in r["categories"] for r in self.s.find(category="Sci-Fi")[0]))

    def test_a_series_is_in_book_order(self):
        for n, t in ((3, "C"), (1, "A"), (2, "B")):
            self.s.upsert(SITE, {"slug": f"s{n}", "title": f"{t} (Odd Saga #{n} - Pat Writer", "posted": "2026-01-01"}, 1000)
        self.assertEqual(self.titles(series="Odd Saga"), ["A", "B", "C"])

    def test_the_cache_is_bounded_and_the_oldest_by_date_go_first(self):
        total = self.s.count()
        self.assertEqual(self.s.trim(total - 3), 3)
        self.assertEqual(self.s.count(), total - 3)
        self.assertEqual(self.s.db().execute("SELECT COUNT(*) FROM search").fetchone()[0], total - 3)

    def test_a_details_page_keeps_its_author_over_the_listing_guess(self):
        slug = "mr-nightmare-book-1-joe-scipione"
        self.s.upsert(SITE, {"slug": slug, "title": "Mr. Nightmare, Book 1 - Joe Scipione", "posted": "2026-12-01"}, 1000)
        self.s.upsert(SITE, {"slug": slug, **{k: v for k, v in self.abb.parse.details(fixture("details-mr-nightmare.html")).items() if k != "title"}}, 1100)
        self.s.upsert(SITE, {"slug": slug, "title": "Mr. Nightmare, Book 1 - Joe Scipione", "posted": "2026-12-01"}, 1200)
        r = self.s.db().execute("SELECT * FROM items WHERE slug=?", (slug,)).fetchone()
        self.assertEqual((r["narrator"], r["infohash"][:6]), ("Amber Dekkers", "c0497c"))

    def test_the_name_after_shared_by_is_kept_and_never_a_link(self):
        d = self.abb.parse.details(fixture("details-night-s-child.html"))
        self.assertEqual(d["sharer"], "GSaunders")
        self.assertEqual(self.abb.parse.sharer("no such thing"), "")
        items, _ = self.abb.parse.listing(fixture("listing-home-page2.html"))
        self.assertTrue(all(isinstance(i["sharer"], str) for i in items))
        self.assertTrue(any(i["sharer"] for i in items))

    def test_the_category_pair_finds_only_audiobooks_in_every_category(self):
        s = self.abb.store()
        for slug, cats in (("a-both", ["Sci-Fi", "Humor"]), ("b-one", ["Sci-Fi"]), ("c-other", ["Humor", "Adults"])):
            s.upsert(SITE, {"slug": slug, "title": slug, "categories": cats, "posted": "2026-12-01", "sharer": "someone"}, 1000)
        rows, total = s.comedy(["sci-fi", "HUMOR"])
        self.assertEqual([r["slug"] for r in rows if r["slug"].startswith(("a-", "b-", "c-"))], ["a-both"])
        self.assertEqual(s.comedy([])[1], 0)
        self.assertEqual(s.db().execute("SELECT sharer FROM items WHERE slug='a-both'").fetchone()[0], "someone")
        first = s.without_links(5, ["Sci-Fi", "Humor"])[0][0]
        self.assertEqual(first, "a-both")
        self.assertEqual([x[0] for x in s.without_links(5, ["Sci-Fi", "Humor"], only=True)], ["a-both"])

    def test_the_cache_stays_small(self):
        for n in range(3000):
            self.s.upsert(SITE, {"slug": f"book-{n}", "title": f"A Fairly Long Audiobook Title Number {n} - Some Author {n % 300}", "categories": ["Fantasy", "Adults"],
                                 "posted": "2026-01-01", "cover": "https://m.media-amazon.com/images/I/81lib71QDjL.jpg", "size": 1 << 29, "format": "M4B",
                                 "infohash": "ab" * 20, "trackers": ["udp://tracker.example.invalid:80/announce"] * 8}, 1000)
        self.assertLess(self.s.size_on_disk() / self.s.count(), 2500)  # bytes for each audiobook, with its index


class Rules(unittest.TestCase):
    def setUp(self):
        self.abb = helper()

    def run_reader(self, site, **kw):
        sc = reader(self.abb, site, **kw)
        return sc, sc.run()

    def test_it_reads_robots_first_and_keeps_to_it(self):
        site = FakeSite(self.abb)
        sc, out = self.run_reader(site)
        self.assertEqual(site.urls[0], f"{SITE}/robots.txt")
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(fixture("robots.txt").splitlines())
        self.assertFalse(rp.can_fetch(self.abb.scraper.USER_AGENT, f"{SITE}/download.php?f=x"))
        self.assertFalse(sc.allowed(f"{SITE}/member/users/index?mode=userinfo"))
        self.assertTrue(sc.allowed(f"{SITE}/abss/some-book/"))
        self.assertGreater(out["new"], 0)

    def test_a_disallowed_address_is_never_requested(self):
        site = FakeSite(self.abb)
        sc = reader(self.abb, site)
        sc.read_robots()
        self.assertIsNone(sc.fetch(f"{SITE}/member/users/index"))
        self.assertNotIn(f"{SITE}/member/users/index", site.urls)

    def test_one_request_at_a_time_twenty_to_forty_seconds_apart_with_a_clear_agent(self):
        site = FakeSite(self.abb)
        sc, out = self.run_reader(site)
        self.assertEqual(len(sc.slept), out["requests"] - 1)  # none before the first
        self.assertTrue(all(20 <= s <= 40 for s in sc.slept))
        self.assertIn("Starboard", self.abb.scraper.USER_AGENT)
        self.assertEqual(self.abb.scraper.GAP, (20.0, 40.0))

    def test_a_403_stops_the_run_and_waits_a_day(self):
        sc, out = self.run_reader(FakeSite(self.abb, status=403))
        self.assertIn("refused", out["stopped"])
        self.assertEqual(out["requests"], 2)
        self.assertAlmostEqual(out["wait_until"] - out["ended"], 86400, delta=5)

    def test_a_429_with_retry_after_waits_that_long(self):
        sc, out = self.run_reader(FakeSite(self.abb, status=429, headers={"Retry-After": "1200"}))
        self.assertIn("slow down", out["stopped"])
        self.assertAlmostEqual(out["wait_until"] - out["ended"], 1200, delta=5)
        self.assertEqual(out["requests"], 2)

    def test_a_429_without_retry_after_waits_six_hours(self):
        sc, out = self.run_reader(FakeSite(self.abb, status=429))
        self.assertAlmostEqual(out["wait_until"] - out["ended"], 6 * 3600, delta=5)

    def test_retry_after_may_be_a_date(self):
        self.assertEqual(self.abb.scraper.retry_after("Wed, 21 Oct 2026 07:28:00 GMT", 1792567680 - 60) > 0, True)
        self.assertEqual(self.abb.scraper.retry_after("soon", 0), 0)
        self.assertEqual(self.abb.scraper.retry_after("999999999", 0), 7 * 86400)

    def test_a_bot_check_stops_the_run_and_is_never_answered(self):
        site = FakeSite(self.abb, status=200, body="<html><title>Just a moment...</title><script src='/cdn-cgi/challenge-platform/x'></script></html>")
        sc, out = self.run_reader(site)
        self.assertIn("bot check", out["stopped"])
        self.assertEqual(out["requests"], 2)
        self.assertEqual(self.abb.store().count(), 0)

    def test_three_errors_in_a_row_stop_the_run(self):
        sc, out = self.run_reader(FakeSite(self.abb, status=500))
        self.assertLessEqual(out["requests"], 4)

    def test_a_network_failure_three_times_stops_the_run(self):
        def down(url):
            if url.endswith("robots.txt"):
                return self.abb.scraper.Reply(200, fixture("robots.txt"))
            raise OSError("timed out")
        sc, out = self.run_reader(down)
        self.assertIn("errors in a row", out["stopped"])
        self.assertEqual(out["requests"], 4)

    def test_a_success_clears_the_error_count(self):
        sc = reader(self.abb, FakeSite(self.abb))
        sc.errors = 2
        sc.read_robots()
        self.assertEqual(sc.errors, 0)

    def test_the_newest_pass_stops_when_a_page_is_all_known(self):
        site = FakeSite(self.abb)
        first, _ = self.run_reader(site, links="never")
        count = self.abb.store().count()
        again = FakeSite(self.abb)
        sc, out = self.run_reader(again, links="never", budget=6)
        self.assertEqual(out["new"], 0)
        self.assertEqual(self.abb.store().count(), count)
        self.assertNotIn(f"{SITE}/page/2/", again.urls)  # the first page was all known, so the newest pass went no further

    def test_the_run_never_goes_over_its_request_limit(self):
        site = FakeSite(self.abb)
        sc, out = self.run_reader(site, budget=5)
        self.assertLessEqual(len(site.urls), 5)
        self.assertEqual(out["requests"], len(site.urls))
        self.assertTrue(out["limit_reached"] or out["requests"] <= 5)

    def test_details_fill_in_the_hash_for_the_newest(self):
        site = FakeSite(self.abb)
        self.run_reader(site, budget=60)
        rows = self.abb.store().db().execute("SELECT slug, infohash FROM items WHERE infohash != ''").fetchall()
        self.assertIn("mr-nightmare-book-1-joe-scipione", [r["slug"] for r in rows])
        self.assertTrue(all(len(r["infohash"]) == 40 for r in rows))

    def test_the_humor_listing_is_read_for_the_pair_and_never_a_members_page(self):
        pages = dict(PAGES)
        pages[f"{SITE}/audio-books/type/humor/"] = fixture("listing-home-page2.html")
        site = FakeSite(self.abb, pages)
        sc, out = self.run_reader(site, links="never", budget=12, comedy=["Sci-Fi", "Humor"], comedy_pages=2)
        self.assertIn(f"{SITE}/audio-books/type/humor/", site.urls)
        self.assertFalse([u for u in site.urls if "/member/" in u])
        sc2, out2 = self.run_reader(FakeSite(self.abb), links="never", budget=12, comedy=["Sci-Fi", "Humor"], comedy_pages=0)
        self.assertFalse([u for u in sc2.get.urls if "humor" in u])

    def test_a_members_page_is_refused_by_the_robots_rules(self):
        sc = reader(self.abb, FakeSite(self.abb))
        sc.read_robots()
        self.assertFalse(sc.allowed(f"{SITE}/member/users/index?&mode=userinfo&username=someone"))

    def test_an_update_stops_the_run_between_requests(self):
        site = FakeSite(self.abb)
        sc, out = self.run_reader(site, stop=lambda: True)
        self.assertEqual(out["requests"], 0)
        self.assertIn("update", out["stopped"])

    def test_the_catch_up_goes_back_from_where_it_stopped(self):
        site = FakeSite(self.abb)
        self.run_reader(site, links="never", budget=30)
        plan = self.abb.store().get("catchup")
        self.assertGreaterEqual(plan["page"], 1)

    def test_a_site_that_is_not_in_the_list_is_never_used(self):
        mod = helper({"site": "https://evil.example"})
        self.assertEqual(mod.site(), "https://audiobookbay.lu")
        self.assertEqual(helper({"site": "http://audiobookbay.lu"}).site(), "https://audiobookbay.lu")
        self.assertEqual(helper({"site": "https://audiobookbay.is"}).site(), "https://audiobookbay.is")


class Answers(unittest.TestCase):
    def setUp(self):
        self.abb = helper()
        self.sc = reader(self.abb, FakeSite(self.abb), links="newest", budget=60)
        self.sc.run()

    def test_discover_newest_gives_cards_with_everything_starboard_draws(self):
        out = self.abb.discover({"view": "newest"})
        self.assertEqual(out["kind"], "items")
        self.assertTrue(out["items"] and all(i["id"] and i["title"] and "image" in i and i["link"].startswith("https://") for i in out["items"]))
        self.assertLessEqual(len(out["items"]), 24)

    def test_discover_search_uses_every_word(self):
        out = self.abb.discover({"view": "search", "q": "star trek khan"})
        self.assertEqual([i["title"] for i in out["items"]], ["Star Trek: Khan"])
        self.assertEqual(self.abb.discover({"view": "search", "q": ""})["items"], [])

    def test_discover_lists_then_opens_a_group(self):
        for view in ("categories", "authors"):
            out = self.abb.discover({"view": view})
            self.assertEqual(out["kind"], "entries", view)
        cats = self.abb.discover({"view": "categories"})["entries"]
        self.assertTrue(all({"key", "label", "count"} <= set(e) for e in cats))
        opened = self.abb.discover({"view": "categories", "key": cats[0]["key"]})
        self.assertEqual(opened["kind"], "items")
        self.assertEqual(opened["total"], cats[0]["count"])

    def test_the_series_tick_keeps_only_audiobooks_in_a_series(self):
        every = self.abb.discover({"view": "newest"})
        ticked = self.abb.discover({"view": "newest", "toggles": ["series"]})
        self.assertGreater(ticked["total"], 0)
        self.assertLess(ticked["total"], every["total"])
        for view in ("categories", "authors"):
            a = self.abb.discover({"view": view})
            b = self.abb.discover({"view": view, "toggles": ["series"]})
            self.assertLessEqual(sum(e["count"] for e in b["entries"]), sum(e["count"] for e in a["entries"]), view)
            opened = self.abb.discover({"view": view, "key": b["entries"][0]["key"], "toggles": ["series"]})
            self.assertEqual(opened["total"], b["entries"][0]["count"], view)
        self.assertEqual(self.abb.discover({"view": "newest", "toggles": "series"})["total"], every["total"])
        self.assertEqual(self.abb.discover({"view": "newest", "toggles": ["other"]})["total"], every["total"])

    def test_each_audiobook_links_to_its_authors(self):
        out = self.abb.discover({"view": "newest"})
        for i in out["items"]:
            self.assertLessEqual(len(i["links"]), 4)
            for l in i["links"]:
                self.assertEqual(l["view"], "authors")
                self.assertIn(l["key"], i["detail"])
        found = self.abb.discover({"view": "authors", "key": out["items"][0]["links"][0]["key"]})
        self.assertEqual(found["kind"], "items")
        self.assertGreater(found["total"], 0)

    def test_the_manifest_has_the_tick_and_no_series_view(self):
        d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "audiobookbay", "starboard-plugin.json")))["discover"]
        self.assertEqual([t["id"] for t in d["toggles"]], ["series"])
        self.assertNotIn("series", [v["id"] for v in d["views"]])

    def test_discover_sci_fi_comedy_lists_the_pair_and_the_setting_changes_it(self):
        self.abb.store().upsert(SITE, {"slug": "z-funny", "title": "Z Funny", "categories": ["Sci-Fi", "Humor"], "posted": "2026-12-02"}, 1000)
        out = self.abb.discover({"view": "comedy"})
        self.assertEqual(out["kind"], "items")
        self.assertIn("Z Funny", [i["title"] for i in out["items"]])
        view = next(v for v in manifest()["discover"]["views"] if v["id"] == "comedy")
        self.assertEqual(view["kind"], "items")
        by = {s["key"]: s for s in manifest()["settings"]}
        self.assertEqual(by["comedy_cats"]["default"], "Sci-Fi, Humor")
        self.assertEqual(self.abb.comedy_names(), ["Sci-Fi", "Humor"])

    def test_discover_ignores_a_rubbish_page_number(self):
        self.assertEqual(self.abb.discover({"view": "newest", "page": "x"})["page"], 1)

    def test_item_gives_a_magnet_for_reelix_as_an_audiobook(self):
        rid = self.abb.store().db().execute("SELECT id FROM items WHERE infohash != '' LIMIT 1").fetchone()["id"]
        out = self.abb.item({"id": rid})
        self.assertTrue(out["magnet"].startswith("magnet:?xt=urn:btih:") and len(out["infohash"]) == 40)
        self.assertEqual((out["content_kind"], out["categories"]), ("audiobook", [3030]))
        self.assertIn("&tr=", out["magnet"])

    def test_item_reads_the_page_once_when_it_has_no_link_yet(self):
        s = self.abb.store()
        s.upsert(SITE, {"slug": "nights-child-detective-murdoch-5-maureen-jennings", "title": "Night’s Child", "posted": "2026-12-16"}, 1)
        s.db().execute("UPDATE items SET infohash='', detail=0 WHERE slug LIKE 'nights-child%'")
        s.db().commit()
        rid = s.db().execute("SELECT id FROM items WHERE slug LIKE 'nights-child%'").fetchone()["id"]
        site = FakeSite(self.abb)
        self.abb.getter = lambda: site
        self.assertEqual(self.abb.item({"id": rid})["infohash"], "5a83fa0d3f646aa1cb4ff193a8a3dc35b6346a46")
        self.assertEqual(len(site.urls), 2)  # robots.txt and the page

    def test_item_says_so_when_there_is_no_link(self):
        with self.assertRaises(ValueError):
            self.abb.item({"id": 99999999})

    def test_search_rows_for_the_search_page(self):
        out = self.abb.search({"q": "star trek"})
        self.assertEqual(out["source"], "AudioBookBay (cached)")
        self.assertTrue(out["results"] and all(r["id"] and r["title"] for r in out["results"]))
        self.assertEqual(self.abb.search({"q": "x"})["results"], [])

    def test_search_answers_what_starboard_cache_first_search_reads(self):
        # Starboard's reelix_search (cache first under Audiobooks) sends {q, limit} and keeps rows with a text id,
        # an int size and an http(s) info_url; Get then sends that id to /item.
        out = self.abb.search({"q": "star trek", "limit": 1})
        self.assertEqual(set(out), {"source", "total", "results"})
        self.assertEqual(len(out["results"]), 1)
        self.assertGreaterEqual(out["total"], 1)
        r = out["results"][0]
        self.assertTrue(isinstance(r["id"], str) and r["id"].strip())
        self.assertTrue(r["size"] is None or (isinstance(r["size"], int) and not isinstance(r["size"], bool)))
        self.assertTrue(str(r["info_url"]).startswith(("https://", "http://")))
        self.assertEqual(r["categories"], [3030])
        self.assertEqual(self.abb.one(r["id"])["id"], int(r["id"]))
        self.assertLessEqual(len(self.abb.search({"q": "star trek", "limit": 1000})["results"]), 100)
        self.assertEqual(self.abb.search({"q": "zzzz nothing like this"})["results"], [])

    def test_the_cache_screen_counts_what_is_cached_in_each_category(self):
        cats = {e["label"]: e["count"] for e in self.abb.discover({"view": "categories"})["entries"]}
        self.assertTrue(cats)
        titles = {i["id"]: i["title"] for i in self.abb.cache_screen()["items"]}
        for name, count in list(cats.items())[:3]:
            self.assertIn(f"{name}: {self.abb.sb.plural(count, 'audiobook')} in the cache", titles.get(f"cat:{name}", ""))
        self.assertTrue(all(c <= self.abb.store().count() for c in cats.values()))

    def test_the_card_and_the_screen_are_accepted_by_starboard(self):
        card, screen = self.abb.status(), self.abb.cache_screen()
        cleaners = starboard_cleaners()
        if cleaners:
            cards, custom = cleaners
            self.assertEqual(cards.clean("status", card)["state"], card["state"])
            self.assertTrue(custom.clean(screen)["items"])
        self.assertIn(card["state"], ("ok", "warning", "problem"))
        self.assertEqual(screen["type"], "list")
        self.assertTrue(all(i["id"] for i in screen["items"]))

    def test_a_run_waiting_after_a_refusal_is_not_started_again(self):
        self.abb.store().put("wait_until", int(time.time() + 3600))
        self.assertIn("leave it alone", self.abb.start(force=True))
        self.assertEqual(self.abb.status()["status"], "waiting")

    def test_nothing_is_due_straight_after_a_run(self):
        self.abb.store().put("wait_until", 0)
        self.abb.store().put("last_run", {"began": int(time.time())})
        self.assertFalse(self.abb.due())
        self.abb.store().put("last_run", {"began": int(time.time()) - 4 * 86400})
        self.assertTrue(self.abb.due())

    def test_a_run_that_stopped_early_is_due_again_when_its_wait_is_over(self):
        began = int(time.time()) - 7 * 3600
        self.abb.store().put("last_run", {"began": began, "stopped": "3 errors in a row", "wait_until": began + 1800})
        self.abb.store().put("wait_until", began + 1800)
        self.assertTrue(self.abb.due())
        self.abb.store().put("wait_until", int(time.time()) + 600)
        self.assertFalse(self.abb.due())

    def test_emptying_the_cache(self):
        self.assertIn("empty", self.abb.empty()["said"])
        self.assertEqual(self.abb.store().count(), 0)

    def test_the_direct_route_asks_starboard_to_fetch(self):
        html = fixture("listing-home-page2.html")
        sent = {}

        class Conn:
            def __init__(self, *a):
                pass

            def request(self, method, path, body, headers):
                sent.update(method=method, path=path, body=json.loads(body), auth=headers["Authorization"])

            def getresponse(self):
                class R:
                    def read(self, n):
                        return json.dumps({"ok": True, "status": 200, "body_base64": base64.b64encode(html.encode()).decode()}).encode()
                return R()

            def close(self):
                pass
        sock = os.path.join(self.abb._tmp.name, "api.sock")
        open(sock, "w").close()
        self.abb.sb.API_SOCKET, self.abb._Socket = sock, Conn
        r = self.abb.get_direct(f"{SITE}/")
        self.assertEqual((sent["method"], sent["path"]), ("POST", "/api/v1/plugin/fetch"))
        self.assertEqual(sent["body"]["url"], f"{SITE}/")
        self.assertTrue(len(sent["body"]["what"]) < 60 and "key" not in sent["body"]["what"].lower())
        self.assertIn("postTitle", r.body)
        self.abb._set(route="direct")
        self.assertIs(self.abb.getter(), self.abb.get_direct)
        self.abb._set(route="vpn")
        self.assertIs(self.abb.getter(), self.abb.get_vpn)


class Plan(unittest.TestCase):
    def setUp(self):
        self.m = manifest()

    def test_it_runs_in_the_vpn_with_no_other_network_and_nothing_to_sign_in_to(self):
        c = self.m["containers"][0]
        self.assertEqual(c["network"], "vpn")
        self.assertNotIn("publish", c)
        self.assertTrue(pinned_or_next(c["image"]))
        keys = {s["key"] for s in self.m["settings"]}
        self.assertFalse({"username", "password", "login", "account"} & keys)
        self.assertEqual(c["user"] if "user" in c else "10001:10001", "10001:10001")
        self.assertNotIn("reelix:key", self.m["permissions"])

    def test_the_direct_route_is_off_by_default_and_says_what_it_shows(self):
        route = next(s for s in self.m["settings"] if s["key"] == "route")
        self.assertEqual(route["default"], "vpn")
        self.assertIn("home address", route["hint"])
        self.assertIn("fetch", self.m["permissions"])
        self.assertEqual(set(self.m["fetch"]), set(helper().HOSTS))

    def test_the_site_setting_names_the_default_site(self):
        site = next(s for s in self.m["settings"] if s["key"] == "site")
        self.assertEqual(site["default"], "https://audiobookbay.lu")

    def test_the_default_is_every_three_days_and_the_reader_is_bounded(self):
        by = {s["key"]: s for s in self.m["settings"]}
        self.assertEqual(by["every_days"]["default"], "3")
        for key in ("max_requests", "max_items"):
            self.assertTrue(by[key]["min"] <= by[key]["default"] <= by[key]["max"])
        job = self.m["jobs"][0]
        self.assertEqual(job["path"], "/jobs/scrape")
        self.assertLessEqual(job["time_limit_minutes"], 120)

    def test_it_says_it_is_optional_and_what_it_keeps(self):
        text = (self.m["description"] + " " + json.dumps(self.m.get("notices", []))).lower()
        self.assertIn("optional", text)
        readme = open(os.path.join(FOLDER, "README.md"), encoding="utf-8").read().lower()
        for phrase in ("optional", "what it keeps", "no account", "never sign"):
            self.assertIn(phrase, readme)

    def test_the_cover_hosts_and_the_discover_page_are_named(self):
        d = self.m["discover"]
        self.assertIn("m.media-amazon.com", d["image_hosts"])
        self.assertLessEqual(len(d["image_hosts"]), 8)
        self.assertEqual(d["media_type"], "audiobooks")


class ActivityLog(unittest.TestCase):
    """What David reads when something goes wrong: a short, trimmed log, and a short wait when the connection itself failed."""

    def setUp(self):
        self.abb = helper()

    def test_the_log_keeps_the_last_300_lines_and_answers_with_the_last_60(self):
        for i in range(320):
            self.abb.log(f"line {i}")
        with open(self.abb.log_path(), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 300)
        self.assertTrue(lines[0].endswith("line 20") and lines[-1].endswith("line 319"))
        got = self.abb.log_route()["lines"]
        self.assertEqual(len(got), 60)
        self.assertTrue(got[-1].endswith("line 319"))

    def test_the_card_ends_with_the_latest_line(self):
        self.abb.log("run finished: 3 requests")
        self.assertIn("Latest: ", self.abb.status()["text"])
        self.assertTrue(self.abb.status()["text"].endswith("run finished: 3 requests"))

    def test_a_connection_failure_on_robots_waits_half_an_hour_and_says_why(self):
        said = []

        def down(url):
            raise ConnectionResetError("reset by peer")
        sc = reader(self.abb, down, log=said.append)
        out = sc.run()
        self.assertEqual(out["stopped"], "robots.txt could not be read")
        self.assertEqual(out["wait_until"] - out["ended"], 30 * 60)
        self.assertTrue(any("ConnectionResetError" in line for line in said))

    def test_a_busy_site_on_robots_still_waits_hours(self):
        sc = reader(self.abb, lambda url: self.abb.scraper.Reply(503, "busy"), log=lambda text: None)
        out = sc.run()
        self.assertEqual(out["stopped"], "the site is busy")
        self.assertEqual(out["wait_until"] - out["ended"], self.abb.scraper.WAIT_AFTER_LIMIT)

    def test_a_refused_start_is_logged_but_not_due_yet_is_quiet(self):
        self.abb.store().put("wait_until", int(time.time() + 3600))
        self.abb.start(force=True)
        self.assertIn("not started", self.abb.latest())
        self.abb.store().put("wait_until", 0)
        self.abb.store().put("last_run", {"began": int(time.time())})
        before = self.abb.log_lines()
        self.assertEqual(self.abb.start(), "Not due yet")
        self.assertEqual(self.abb.log_lines(), before)


if __name__ == "__main__":
    unittest.main()
