"""Reads AudioBookBay's pages: a listing (the home page, a category or a search) and a details page.

Standard library only. Nothing here touches the network. The pages are plain HTML with no login: the details page shows the
info hash and the trackers to anyone (checked 16 December 2026), so a magnet link can be made from them.
"""
import html
import re
from datetime import datetime

MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
UNITS = {"b": 1, "kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3, "tb": 1024 ** 4}
MAX_TRACKERS = 12

POST = re.compile(r'<div class="post">(.*?)(?=<div class="post">|<div class="navigation"|<div class="wp-pagenavi"|\Z)', re.S)
TAG = re.compile(r"<[^>]+>")


def text(fragment):
    """Visible text of a piece of HTML, one line, entities decoded."""
    return " ".join(html.unescape(TAG.sub(" ", fragment or "")).replace("\xa0", " ").split())


def when(value):
    """'16 Dec 2026' as '2026-12-16'; '' when it is not a date."""
    m = re.match(r"\s*(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})", value or "")
    if not m or m.group(2).lower() not in MONTHS:
        return ""
    try:
        return datetime(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def size_bytes(number, unit):
    try:
        return int(float(str(number).replace(",", "")) * UNITS.get(re.sub(r"s$", "", str(unit).lower()), 0))
    except ValueError:
        return 0


def slug_of(href):
    m = re.search(r"/abss/([a-z0-9][a-z0-9-]*)/?", href or "")
    return m.group(1) if m else ""


SHARER = re.compile(r"Shared by:\s*<a [^>]*?username=([^\"'&<>\s]+)", re.I)


def sharer(fragment):
    """The name after 'Shared by:' (a name only, never a link); '' when there is none."""
    m = SHARER.search(fragment or "")
    return html.unescape(m.group(1)).strip()[:60] if m else ""


def category_slug(name):
    """'Sci-Fi' as 'sci-fi', 'Science Fiction' as 'science-fiction'."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def listing(page):
    """The audiobooks on a listing page: a list of dicts, and how many pages the listing has (0 when unknown)."""
    items = []
    for block in POST.findall(page):
        link = re.search(r'<h2><a href="([^"]+)"[^>]*>(.*?)</a></h2>', block, re.S)
        slug = slug_of(link.group(1)) if link else ""
        if not slug:
            continue
        info = re.search(r'<div class="postInfo">(.*?)</div>', block, re.S)
        info = info.group(1) if info else ""
        cats = re.search(r"Category:(.*?)<br", info, re.S)
        lang = re.search(r"Language:\s*([^<]*)", info)
        keys = re.search(r"Keywords:(.*?)(?:</span>|<br)", info, re.S)
        cover = re.search(r'<img src="(https?://[^"]+)"', block)
        posted = re.search(r"Posted:\s*([^<]+)", block)
        fmt = re.search(r"Format:\s*<span[^>]*>([^<]*)</span>", block)
        rate = re.search(r"Bitrate:\s*<span[^>]*>([^<]*)</span>", block)
        size = re.search(r"File Size:\s*<span[^>]*>([\d.,]+)</span>\s*([A-Za-z]+)", block)
        items.append({
            "slug": slug, "title": text(link.group(2)), "sharer": sharer(block),
            "categories": [c for c in (text(x) for x in (cats.group(1) if cats else "").split("&nbsp;")) if c],
            "language": text(lang.group(1)) if lang else "", "keywords": text(keys.group(1)).split(",") if keys else [],
            "cover": html.unescape(cover.group(1)) if cover else "", "posted": when(posted.group(1)) if posted else "",
            "format": text(fmt.group(1)) if fmt else "", "bitrate": text(rate.group(1)) if rate else "",
            "size": size_bytes(size.group(1), size.group(2)) if size else 0})
    return items, pages(page)


def pages(page):
    """How many pages the listing has, from its page links: the largest number it links to."""
    nav = re.search(r'<div class="wp-pagenavi">(.*?)</div>', page, re.S)
    best = 0
    for n in re.findall(r"/page/(\d+)/", nav.group(1) if nav else ""):
        best = max(best, int(n))
    return best


def details(page):
    """What a details page adds: author, narrator, format, bitrate, whether it is abridged, categories, language,
    the info hash and the trackers. Missing parts are empty."""
    def span(cls):
        m = re.search(r'<span class="%s"[^>]*>(.*?)</span>' % cls, page, re.S)
        return text(m.group(1)) if m else ""
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    cats = [text(c) for c in re.findall(r'<a href="[^"]*/audio-books/type/[^"]*"[^>]*>(.*?)</a>', page, re.S)]
    lang = re.search(r"<span itemprop='inLanguage'>(.*?)</span>", page, re.S)
    infohash = re.search(r"Info Hash:</td>\s*<td>\s*([0-9A-Fa-f]{40})\s*</td>", page)
    trackers = []
    for t in re.findall(r"<td>Tracker:</td>\s*<td>\s*([^<\s]+)\s*</td>", page) + re.findall(r"Announce URL:</td>\s*<td[^>]*>\s*([^<\s]+)", page):
        t = html.unescape(t)
        if re.match(r"^(udp|https?)://[^\s]+$", t) and t not in trackers and len(t) < 200:
            trackers.append(t)
    return {"title": text(h1.group(1)) if h1 else "", "sharer": sharer(page), "author": span("author"), "narrator": span("narrator"), "format": span("format"),
            "bitrate": span("bitrate"), "abridged": "Abridged" if re.search(r'class="is_abridged">\s*Abridged', page)
            else ("Unabridged" if "Unabridged" in page else ""), "categories": [c for c in cats if c],
            "language": text(lang.group(1)) if lang else "", "infohash": infohash.group(1).lower() if infohash else "",
            "trackers": trackers[:MAX_TRACKERS]}


SERIES_BRACKET = re.compile(r"[\(\[]\s*([^()\[\]#]+?)\s*(?:#|,?\s*Book\s+|,?\s*Vol(?:ume)?\.?\s+)(\d+(?:\.\d+)?)\s*[\)\]]?\s*$", re.I)
SERIES_COLON = re.compile(r"[:\-–]\s*((?:The\s+)?[^:()\[\]]+?\s+(?:Series|Saga|Trilogy|Chronicles|Cycle))\s*,?\s*(?:Book|Vol(?:ume)?\.?|#)\s*(\d+(?:\.\d+)?)\b", re.I)


SERIES_TAIL = re.compile(r"^([^,:()\[\]]{3,60}?)\s*,\s*Book\s+(\d+(?:\.\d+)?)$")


def split_title(raw, known_author=""):
    """A site title such as 'Night's Child (Detective Murdoch #5 - Maureen Jennings' as (title, author, series, number).
    The site's titles end with ' - Author' and often hold the series; both are guesses, so a known author wins."""
    raw = " ".join((raw or "").split())
    head, author = raw, ""
    if " - " in raw:
        head, tail = raw.rsplit(" - ", 1)
        if known_author and tail.strip().lower() != known_author.lower():
            head, author = raw, ""  # the tail is not the author: keep the whole title
        elif len(tail) <= 120 and not re.search(r"\b(?:Book|Part|Vol|Volume|Series|Unabridged|Edition)\b", tail, re.I):
            author = tail.strip()
        else:
            head = raw
    head = head.strip()
    series, number = "", None
    m = SERIES_BRACKET.search(head) or SERIES_COLON.search(head) or SERIES_TAIL.search(head)
    if m:
        series, number = m.group(1).strip(" ,:-"), float(m.group(2))
        head = head[:m.start()].strip(" ,:-") or head
    if number is not None and number == int(number):
        number = int(number)
    return head, known_author or author, series, number
