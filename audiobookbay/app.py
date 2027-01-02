"""AudioBookBay (cached): a small searchable copy of AudioBookBay's listings, kept by a gentle reader every few days.

What it keeps, per audiobook: title, author, narrator, series, language, categories, format, size, date, the torrent's info hash
and trackers (when its page was read), the cover's web address and the page's address. No account, no password, no
descriptions, no pictures and no files. At most `max_items` audiobooks, the newest by date.

It runs inside the VPN network, so the reader goes out the way Reelix's downloads do. An optional direct route goes out through
Starboard instead (the site then sees your home address). Starboard asks this program for cards, buttons, the Discover page
(POST /discover), one audiobook's link for Add (POST /item) and a search (POST /search). No sign-in is needed anywhere on the
site for what is kept (checked 16 December 2026). It does not read the members' pages (robots.txt disallows /member/users/): it keeps only the
name after 'Shared by' on listing and details pages.
"""
import base64
import http.client
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import abbparse as parse
import sbplugin as sb
import abbscraper as scraper
from sbplugin import band, serve, setting
from abbstore import Store, people

DEFAULT_SITE = "https://audiobookbay.lu"
HOSTS = ("audiobookbay.lu", "audiobookbay.is", "audiobookbay.se", "audiobookbay.fi", "audiobookbay.ws")  # the manifest's `fetch` list too
PER_PAGE = 24
GROUP_PAGE = 60
MAGNET = "magnet:?xt=urn:btih:"
STORE = {}
RUN = {"running": False, "since": 0}
LOCK = threading.Lock()
LOG_LINES = 300
LOG_LOCK = threading.Lock()


def log_path():
    return os.path.join(sb.DATA, "activity.log")


def log(text):
    """One line of what the plug-in is doing: printed (docker logs) and kept in ${PLUGIN_DATA}/activity.log, the last 300 lines."""
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {' '.join(str(text).split())}"
    print(line, flush=True)
    try:
        with LOG_LOCK:
            os.makedirs(sb.DATA, exist_ok=True)
            try:
                with open(log_path(), encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except OSError:
                lines = []
            lines = (lines + [line])[-LOG_LINES:]
            with open(log_path(), "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
    except OSError:
        pass  # the log is a help, never a reason to stop


def log_lines(n=60):
    try:
        with open(log_path(), encoding="utf-8") as f:
            return f.read().splitlines()[-n:]
    except OSError:
        return []


def latest():
    lines = log_lines(1)
    return lines[-1] if lines else ""


def store():
    if "s" not in STORE:
        STORE["s"] = Store(os.path.join(sb.DATA, "audiobookbay.sqlite3"))
    return STORE["s"]


def site():
    """The chosen site address, only if it is https and one of the known names; otherwise the default."""
    raw = str(setting("site", DEFAULT_SITE) or DEFAULT_SITE).strip().rstrip("/")
    u = urllib.parse.urlsplit(raw)
    return f"https://{u.hostname}" if u.scheme == "https" and u.hostname in HOSTS and not u.path.strip("/") else DEFAULT_SITE


def number(key, default, low, high):
    try:
        return max(low, min(high, int(float(setting(key, default)))))
    except (TypeError, ValueError):
        return default


def comedy_names():
    """The category pair for Sci-fi comedy: names as the site shows them, 2 or 3 of them (every one must match)."""
    raw = str(setting("comedy_cats", "Sci-Fi, Humor") or "")
    return [n for n in (" ".join(p.split())[:40] for p in raw.replace(";", ",").split(",")) if n][:3]


def every_days():
    return number("every_days", 3, 1, 30)


# The two routes ----------------------------------------------------------------------------------------------------
class _SameSite(urllib.request.HTTPRedirectHandler):
    """A redirect only to another known AudioBookBay name, never anywhere else."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).hostname not in HOSTS or not newurl.startswith("https://"):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_SameSite)
LIMIT = 1_500_000


def get_vpn(url):
    """A plain request from this container, which runs in the VPN's network."""
    req = urllib.request.Request(url, headers={"User-Agent": scraper.USER_AGENT, "Accept": "text/html,*/*;q=0.5", "Accept-Encoding": "identity"})
    try:
        with _opener.open(req, timeout=30) as r:  # a known site over https  # nosec B310
            return scraper.Reply(r.status, r.read(LIMIT).decode("utf-8", "replace"), dict(r.headers))
    except urllib.error.HTTPError as e:
        return scraper.Reply(e.code, e.read(20000).decode("utf-8", "replace"), dict(e.headers or {}))
    except urllib.error.URLError as e:
        raise OSError(str(e.reason)) from None


class _Socket(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self.socket_path)
        self.sock = s


def get_direct(url):
    """Through Starboard's fetch (the plug-in needs the `fetch` permission): the site sees the home address."""
    if not (sb.API_SOCKET and os.path.exists(sb.API_SOCKET)):
        raise OSError("Starboard's socket is not there")
    c = _Socket(sb.API_SOCKET, 45)
    try:
        body = json.dumps({"url": url, "what": "AudioBookBay listing", "headers": {"Accept": "text/html"}}).encode()
        c.request("POST", "/api/v1/plugin/fetch", body, {"Authorization": f"Bearer {sb._key()}", "Content-Type": "application/json", "User-Agent": sb.AGENT})
        r = c.getresponse()
        out = json.loads(r.read(4_000_000) or b"{}")
    finally:
        c.close()
    if not out.get("ok"):
        raise OSError(str(out.get("error") or "Starboard refused the fetch")[:100])
    text = base64.b64decode(out.get("body_base64") or "").decode("utf-8", "replace")
    return scraper.Reply(int(out.get("status") or 200), text, {})


def getter():
    return get_direct if setting("route", "vpn") == "direct" else get_vpn


# Runs --------------------------------------------------------------------------------------------------------------
def due(now=None):
    now = now or time.time()
    last = store().get("last_run") or {}
    wait = store().get("wait_until") or 0
    if now < wait:
        return False
    if wait and last.get("stopped"):
        return True  # a run that stopped early tries again once its wait is over, not a full schedule later
    return now - (last.get("began") or 0) >= every_days() * 86400 - 3600


def run_now():
    """One run, in this thread. Keeps the outcome."""
    s = store()
    links = {"all": "all", "added": "never"}.get(setting("links", "newest"), "newest")
    sc = scraper.Scraper(s, site(), getter(), number("max_requests", 150, 20, 500), links=links, stop=sb.holding, log=log,
                         comedy=comedy_names(), comedy_pages=number("comedy_pages", 5, 0, 20))
    log(f"run started: {site()}, route {'direct from home' if setting('route', 'vpn') == 'direct' else 'through the VPN'}")
    out = sc.run()
    dropped = s.trim(number("max_items", 25000, 1000, 100000))
    out["dropped"] = dropped
    nxt = out["wait_until"] or (out["began"] + every_days() * 86400)
    log(f"run finished: {out['requests']} requests, {out['new']} new, {out['pages']} pages, {out['skipped']} skipped, "
        f"{'stopped early' if out['stopped'] else 'no stop'}; next due {time.strftime('%d %B %H:%M', time.localtime(nxt))}")
    s.put("last_run", out)
    s.put("wait_until", out["wait_until"])
    return out


def start(force=False):
    """Starts a run in the background unless one is going or the site asked us to wait. Returns a sentence."""
    with LOCK:
        if RUN["running"]:
            log("not started: a run is already going")
            return "A run is already going"
        until = store().get("wait_until") or 0
        if time.time() < until:
            log(f"not started: the site asked us to leave it alone until {time.strftime('%d %B, %H:%M', time.localtime(until))}")
            return f"Not started: the site asked us to leave it alone until {time.strftime('%d %B, %H:%M', time.localtime(until))}"
        if not force and not due():
            return "Not due yet"
        RUN.update(running=True, since=time.time())

    def work():
        try:
            with sb.working("a read of AudioBookBay"):
                run_now()
        except Exception as e:  # noqa: BLE001 - kept for the card
            log(f"run failed: {type(e).__name__}: {e}")
            store().put("last_run", {"began": int(RUN["since"]), "ended": int(time.time()), "requests": 0, "new": 0, "pages": 0,
                                     "stopped": f"an error: {type(e).__name__}", "wait_until": 0})
        finally:
            RUN["running"] = False
    threading.Thread(target=work, daemon=True).start()
    return "Started reading AudioBookBay in the background"


def job():
    return {"said": start()}


def scrape(body=None):
    return {"said": start(force=True)}


def empty(body=None):
    if RUN["running"]:
        raise ValueError("A run is going. Try again when it has finished")
    store().clear()
    return {"said": "The cache is empty"}


# What people read --------------------------------------------------------------------------------------------------
def when(ts):
    return time.strftime("%d %B", time.localtime(ts)).lstrip("0") if ts else ""


def megabytes(n):
    return f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.0f} MB"


def health():
    return {"ok": True}


def log_route():
    return {"lines": log_lines(60)}


def status():
    out = card_status()
    last = latest()
    if isinstance(out, dict) and out.get("text") and last:
        out["text"] = f"{out['text']} Latest: {last[:140]}"
    return out


def card_status():
    s, n = store(), store().count()
    last = s.get("last_run") or {}
    until = s.get("wait_until") or 0
    if RUN["running"]:
        return band({"state": "ok", "text": f"Reading AudioBookBay now. {sb.plural(n, 'audiobook')} in the cache."}, "working", label="Reading")
    if time.time() < until:
        return band({"state": "warning", "text": f"The site asked us to wait: {last.get('stopped', '')}. Waiting until {when(until)}. {sb.plural(n, 'audiobook')} in the cache."},
                    "waiting", label="Waiting")
    if not last:
        return band({"state": "ok", "text": "Nothing read yet. The first read starts within 6 hours, or press Read now."}, "scheduled", label="Not read yet")
    nxt = (last.get("began") or 0) + every_days() * 86400
    text = f"{sb.plural(n, 'audiobook')} in the cache. Last read {when(last.get('began'))}, next about {when(nxt)}."
    if last.get("stopped"):
        return band({"state": "warning", "text": f"{text} It stopped early: {last['stopped']}."}, "warning", updated=last.get("ended"), label="Stopped early")
    return band({"state": "ok", "text": text}, "ok", updated=last.get("ended"), label="Ready")


def cache_screen():
    s = store()
    last = s.get("last_run") or {}
    until = s.get("wait_until") or 0
    rows = [("count", f"Audiobooks kept: {s.count():,}"), ("size", f"Space used: {megabytes(s.size_on_disk())}"),
            ("links", f"With a download link: {s.db().execute('SELECT COUNT(*) FROM items WHERE infohash != ?', ('',)).fetchone()[0]:,}"),
            ("last", f"Last read: {when(last.get('began')) or 'never'}" + (f", {last.get('requests', 0)} requests, {last.get('new', 0)} new" if last else "")),
            ("next", f"Next read about: {when((last.get('began') or time.time()) + every_days() * 86400)}"),
            ("stop", f"Last stop: {last.get('stopped') or 'none'}" + (f", waiting until {when(until)}" if time.time() < until else ""))]
    cats, total = s.groups("categories", 40)  # how many audiobooks the cache holds in each category, not the site's own totals
    rows += [(f"cat:{n}", f"{n}: {sb.plural(c, 'audiobook')} in the cache") for n, c in cats]
    if total > len(cats):
        rows.append(("cat-more", f"And {total - len(cats):,} more categories"))
    intro = "Read only. Use Read now and Empty the cache on the plug-in's page."
    if cats:
        intro += " An audiobook can be in more than one category, so the category counts add up to more than the total."
    return {"type": "list", "title": "What is in the cache", "intro": intro,
            "items": [{"id": k, "title": t, "on": True, "actions": []} for k, t in rows]}


def cover(url):
    return url if str(url).startswith("https://") and len(str(url)) < 400 else ""


def row(r):
    """One audiobook as Discover shows it."""
    bits = [r["author"]] if r["author"] else []
    if r["series"]:
        bits.append(f"{r['series']} {r['series_no']:g}" if r["series_no"] else r["series"])
    if r["narrator"]:
        bits.append(f"read by {r['narrator']}")
    more = [x for x in (r["format"], megabytes(r["size"]) if r["size"] else "", r["posted"]) if x]
    return {"id": str(r["id"]), "title": r["title"], "detail": " · ".join(bits), "extra": " · ".join(more), "image": cover(r["cover"]),
            "link": r["url"], "categories": [c for c in r["categories"].split("|") if c][:4], "has_link": bool(r["infohash"]),
            "language": r["language"],
            # API 1.40: each author opens the Authors view for that person
            "links": [{"label": p, "view": "authors", "key": p} for p in people(r["author"])[:4]]}


def discover(body):
    """Starboard's Discover page: view `newest`, `search`, `categories` or `authors`; `key` picks one group.
    The tick `series` (API 1.40) keeps only audiobooks that belong to a series, in every view and in the counts."""
    body = body or {}
    view, q, key = str(body.get("view") or "newest"), " ".join(str(body.get("q") or "").split())[:100], str(body.get("key") or "")[:120]
    page = max(1, min(int(body.get("page") or 1), 10_000)) if str(body.get("page") or "1").isdigit() else 1
    s = store()
    ticks = body.get("toggles") if isinstance(body.get("toggles"), list) else []
    only = "series" in ticks
    if view == "comedy":
        rows, total = s.comedy(comedy_names(), PER_PAGE, (page - 1) * PER_PAGE)
        return {"kind": "items", "items": [row(r) for r in rows], "page": page, "pages": max(1, -(-total // PER_PAGE)), "total": total,
                "note": "" if total or len(comedy_names()) >= 2 else "Choose at least two categories in the plug-in's settings."}
    if view in ("categories", "authors") and not key:
        entries, total = s.groups(view, GROUP_PAGE, (page - 1) * GROUP_PAGE, q, series_only=only)
        return {"kind": "entries", "entries": [{"key": n, "label": n, "count": c} for n, c in entries], "page": page,
                "pages": max(1, -(-total // GROUP_PAGE)), "total": total}
    args = {"q": q if view in ("search", "newest") else "", "limit": PER_PAGE, "offset": (page - 1) * PER_PAGE,
            "order": "match" if q and view == "search" else "newest", "series_only": only}
    if view == "categories":
        args["category"] = key
    elif view == "authors":
        args["author"] = key
    if view == "search" and not q:
        return {"kind": "items", "items": [], "page": 1, "pages": 1, "total": 0, "note": "Type words to search for."}
    rows, total = s.find(**args)
    return {"kind": "items", "items": [row(r) for r in rows], "page": page, "pages": max(1, -(-total // PER_PAGE)), "total": total,
            "note": "" if s.count() else "The cache is empty. The first read starts within 6 hours of turning the plug-in on."}


def magnet(r):
    h = (r["infohash"] or "").lower()
    if len(h) != 40 or any(c not in "0123456789abcdef" for c in h):
        return ""
    try:
        trackers = json.loads(r["trackers"] or "[]")
    except ValueError:
        trackers = []
    return f"{MAGNET}{h}&dn={urllib.parse.quote(r['title'])}" + "".join(f"&tr={urllib.parse.quote(t, safe='')}" for t in trackers[:parse.MAX_TRACKERS])


def one(item_id):
    try:
        return store().by_id(int(item_id))
    except (TypeError, ValueError):
        return None


def item(body):
    """What Add needs: the magnet link, fetching the audiobook's page once now when it has not been read yet."""
    r = one((body or {}).get("id"))
    if not r:
        raise ValueError("That audiobook is not in the cache any more. Search again")
    if not r["infohash"] and not RUN["running"] and time.time() >= (store().get("wait_until") or 0):
        sc = scraper.Scraper(store(), site(), getter(), 2, links="newest", stop=sb.holding)
        try:
            sc.read_robots()
            got = sc.fetch(r["url"])
            if got is not None and got.status == 200:
                d = parse.details(got.body)
                if d["infohash"]:
                    store().upsert(site(), {"slug": r["slug"], **d}, time.time())
                    r = one(r["id"])
        except scraper.Stop as s:
            if s.wait:
                store().put("wait_until", int(time.time() + s.wait))
    link = magnet(r)
    if not link:
        raise ValueError("The cache has no download link for this one yet and the site did not give it. Try again later, or use its page")
    return {"id": str(r["id"]), "title": r["title"], "magnet": link, "infohash": r["infohash"], "categories": [3030], "content_kind": "audiobook",
            "link": r["url"]}


def search(body):
    """For Search the sites: the best matches for the words, as rows."""
    body = body or {}
    q = " ".join(str(body.get("q") or "").split())[:200]
    rows, total = store().find(q=q, order="match", limit=min(int(body.get("limit") or 50), 100)) if len(q) >= 2 else ([], 0)
    return {"source": "AudioBookBay (cached)", "total": total, "results": [
        {"id": str(r["id"]), "title": f"{r['title']} - {r['author']}" if r["author"] else r["title"], "size": r["size"], "published": r["posted"],
         "info_url": r["url"], "can_get": True, "categories": [3030]} for r in rows]}


ROUTES = {"/health": health, "/log": log_route, "/status": status, "/screen/cache": cache_screen, ("POST", "/jobs/scrape"): job, ("POST", "/scrape"): scrape,
          ("POST", "/empty"): empty, ("POST", "/discover"): discover, ("POST", "/item"): item, ("POST", "/search"): search}

if __name__ == "__main__":
    serve(ROUTES, port=int(os.environ.get("PORT", 5050)))
