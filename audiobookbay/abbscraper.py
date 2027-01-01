"""The gentle reader: one request at a time, 20 to 40 seconds apart, a clear User-Agent, robots.txt kept to, and a stop at the
first sign the site does not want us (403, 429, 503 with Retry-After, a bot check, or three errors in a row). It never solves a
CAPTCHA, never signs in (the site's robots.txt keeps automated readers out of its members' pages, so it does not read them) and never works round a block: it stops and waits for the next run.

It takes its network, clock and sleep as arguments so the rules can be tested without any of them.
"""
import random
import re
import time
import urllib.robotparser

import abbparse as parse

USER_AGENT = "StarboardAudioBookBayCache/0.1 (a gentle personal cache; https://github.com/TheMightyTRex/starboard-plugins)"
GAP = (20.0, 40.0)  # seconds between two requests
MAX_ERRORS = 3
WAIT_AFTER_BLOCK = 24 * 3600  # 403 and a bot check
WAIT_AFTER_LIMIT = 6 * 3600  # 429 or 503 without a Retry-After
WAIT_AFTER_NETWORK = 30 * 60  # the site did not answer at all (a connection failure), which is often the VPN, not the site
MAX_WAIT = 7 * 24 * 3600
SITE_PAGES = 500  # the site shows no listing page beyond this
NEWEST_PAGES = 30  # the most pages the "newest" pass reads in one run
CHALLENGE = re.compile(r"cf-chl|challenge-platform|Just a moment|Attention Required|cf_chl_opt|g-recaptcha|h-captcha|hcaptcha", re.I)


class Stop(Exception):
    """The run ends here, for a reason in plain words; `wait` is how long to leave the site alone."""

    def __init__(self, reason, wait=0):
        super().__init__(reason)
        self.reason, self.wait = reason, wait


class Reply:
    def __init__(self, status=200, body="", headers=None):
        self.status, self.body, self.headers = status, body, {k.lower(): v for k, v in (headers or {}).items()}


def retry_after(value, now):
    """Seconds from a Retry-After header (a number of seconds or a date); 0 when it is missing or odd."""
    value = (value or "").strip()
    if value.isdigit():
        return min(int(value), MAX_WAIT)
    try:
        from email.utils import parsedate_to_datetime
        return max(0, min(int(parsedate_to_datetime(value).timestamp() - now), MAX_WAIT))
    except (TypeError, ValueError):
        return 0


class Scraper:
    def __init__(self, store, site, get, budget, links="newest", now=time.time, sleep=time.sleep, stop=lambda: False, uniform=random.uniform, log=lambda text: None,
                 comedy=(), comedy_pages=5):
        """get(url) -> Reply, raising OSError for a network failure. budget: the most requests this run may make."""
        self.store, self.site, self.get, self.budget, self.links = store, site.rstrip("/"), get, int(budget), links
        self.now, self.sleep, self.should_stop, self.uniform = now, sleep, stop, uniform
        self.requests = self.errors = self.new = self.updated = self.pages = self.skipped = 0
        self.robots = None
        self.last = None
        self.log = log
        self.last_error = ""
        self.comedy_names, self.comedy_pages = [n for n in (comedy or ()) if n], max(0, int(comedy_pages))

    # one request, with every rule -----------------------------------------------------------------------------
    def allowed(self, url):
        return self.robots is None or self.robots.can_fetch(USER_AGENT, url)

    def fetch(self, url, robots=False):
        if self.requests >= self.budget:
            raise Stop("reached this run's limit of requests")
        if self.should_stop():
            raise Stop("an update is about to start")
        if not robots and not self.allowed(url):
            self.skipped += 1
            return None
        if self.last is not None:
            self.sleep(self.uniform(*GAP))
        self.requests += 1
        self.last = self.now()
        self.last_error = ""
        try:
            r = self.get(url)
        except OSError as e:
            self.last_error = f"{type(e).__name__}: {e}"
            return self.failed(f"the site did not answer ({type(e).__name__})")
        wait = retry_after(r.headers.get("retry-after"), self.now())
        if r.status in (403, 451):
            raise Stop(f"the site refused the request ({r.status})", wait or WAIT_AFTER_BLOCK)
        if r.status in (429, 503):
            raise Stop("the site asked us to slow down" if r.status == 429 else "the site is busy", wait or WAIT_AFTER_LIMIT)
        if CHALLENGE.search(r.body[:20000] or "") or "cf-mitigated" in r.headers:
            raise Stop("the site asked for a bot check, which this plug-in never answers", WAIT_AFTER_BLOCK)
        if r.status == 404:
            self.errors = 0
            return r
        if r.status >= 400:
            return self.failed(f"the site answered {r.status}")
        self.errors = 0
        return r

    def failed(self, why):
        self.errors += 1
        self.last_error = self.last_error or why
        if self.errors >= MAX_ERRORS:
            raise Stop(f"{MAX_ERRORS} errors in a row ({why})", WAIT_AFTER_LIMIT)
        return None

    # robots.txt -----------------------------------------------------------------------------------------------
    def read_robots(self):
        r = self.fetch(f"{self.site}/robots.txt", robots=True)
        parser = urllib.robotparser.RobotFileParser()
        if r is None:  # no answer at all: wait a short while, the VPN or the network may be the cause
            self.log(f"robots.txt could not be read: no answer ({self.last_error or 'an error status'})")
            raise Stop("robots.txt could not be read", WAIT_AFTER_NETWORK)
        if r.status >= 500:
            self.log(f"robots.txt could not be read: the site answered {r.status}")
            raise Stop("robots.txt could not be read", WAIT_AFTER_LIMIT)
        parser.parse(r.body.splitlines() if r.status == 200 else [])  # none at all means everything is allowed
        self.robots = parser

    # reading ---------------------------------------------------------------------------------------------------
    def page(self, url, sink):
        """Reads one listing page into the cache. Returns (items, how many pages the listing has) or None."""
        r = self.fetch(url)
        if r is None or r.status != 200:
            return None
        items, pages = parse.listing(r.body)
        if not items and "wp-pagenavi" not in r.body and "postTitle" not in r.body:
            self.failed("the page was not a listing")
            return None
        known = self.store.known([i["slug"] for i in items])
        for it in items:
            state = self.store.upsert(self.site, it, self.now())
            self.new += state == "new"
            self.updated += state == "same"
        self.pages += 1
        return items, pages, known

    def listing_url(self, source, n):
        base = self.site + (f"/audio-books/type/{source}" if source else "")
        return f"{base}/page/{n}/" if n > 1 else f"{base}/"

    def newest(self):
        """The newest first, page by page, until a whole page is already known."""
        for n in range(1, NEWEST_PAGES + 1):
            got = self.page(self.listing_url("", n), None)
            if not got:
                return
            items, pages, known = got
            if items and all(i["slug"] in known for i in items):
                return
            if n >= min(pages or SITE_PAGES, SITE_PAGES):
                return

    def catchup(self, share=0.5):
        """A slower walk back through the older listing pages, from where the last run stopped, using up to `share` of what is
        left of the budget. The main listing first, then each category in turn."""
        plan = self.store.get("catchup") or {"source": "", "page": 1, "done": []}
        spend = int((self.budget - self.requests) * share)
        end = self.requests + spend
        while self.requests < end:
            n = plan["page"] + 1 if plan["page"] else 1
            got = self.page(self.listing_url(plan["source"], n), None)
            if not got:
                break
            items, pages, _ = got
            plan["page"] = n
            if n >= min(pages or SITE_PAGES, SITE_PAGES) or not items:
                plan["done"] = sorted(set(plan["done"] + [plan["source"]]))
                rest = [c for c in (self.store.get("category_slugs") or []) if c not in plan["done"]]
                if not rest:
                    plan = {"source": "", "page": 1, "done": []}  # a full round is finished: start again from the top
                    self.store.put("catchup", plan)
                    break
                plan = {"source": rest[0], "page": 0, "done": plan["done"]}
            self.store.put("catchup", plan)

    def comedy_read(self):
        """The listing pages of the last category in the pair (Humor, by default), newest first, so the audiobooks that are also in the
        other (Sci-Fi) are in the cache early. Listing pages show every category, so this needs no extra requests per audiobook.
        Stops at a page it already knows, or at the page limit."""
        if len(self.comedy_names) < 2 or not self.comedy_pages:
            return
        source = parse.category_slug(self.comedy_names[-1])
        if not source:
            return
        for n in range(1, self.comedy_pages + 1):
            got = self.page(self.listing_url(source, n), None)
            if not got:
                return
            items, pages, known = got
            if not items or all(i["slug"] in known for i in items) or n >= (pages or n):
                return

    def find_categories(self):
        """The category names on the home page's menu, once, so the catch-up can go through them."""
        r = self.fetch(self.site + "/")
        if r is None or r.status != 200:
            return
        slugs = sorted(set(re.findall(r'href="(?:https?://[^"/]+)?/audio-books/type/([a-z0-9-]+)/"', r.body)))
        if slugs:
            self.store.put("category_slugs", slugs[:80])

    def details(self):
        """The info hash and the trackers, for the newest audiobooks that have none yet."""
        only = self.links == "never"  # then only the audiobooks in every category of the pair get a link
        if only and len(self.comedy_names) < 2:
            return
        end = self.requests + int((self.budget - self.requests) * (0.8 if self.links == "all" else 0.6 if not only else 0.3))
        for slug, url in self.store.without_links(self.budget, self.comedy_names, only):
            if self.requests >= end:
                break
            r = self.fetch(url)
            if r is None:
                continue
            if r.status == 404:
                self.store.mark_detail(slug, self.now())  # gone from the site: do not ask again
                continue
            d = parse.details(r.body)
            if not d["infohash"]:
                self.store.mark_detail(slug, self.now())
                continue
            self.store.upsert(self.site, {"slug": slug, **{k: v for k, v in d.items() if k not in ("title", "categories") or v}}, self.now())

    def run(self):
        """One run. Returns a dict for the status: what happened and, if it stopped early, why and until when."""
        began, stopped, wait = self.now(), "", 0
        try:
            self.read_robots()
            self.newest()
            self.comedy_read()
            if not self.store.get("category_slugs"):
                self.find_categories()
            self.details()
            self.catchup(1.0)
        except Stop as s:
            stopped, wait = s.reason, s.wait
            self.log(f"stopped: {s.reason}" + (f", leaving the site alone for {int(s.wait // 60)} minutes" if s.wait else ""))
        return {"began": int(began), "ended": int(self.now()), "requests": self.requests, "new": self.new, "pages": self.pages,
                "skipped": self.skipped, "stopped": stopped if stopped != "reached this run's limit of requests" else "",
                "limit_reached": stopped == "reached this run's limit of requests", "wait_until": int(self.now() + wait) if wait else 0}
