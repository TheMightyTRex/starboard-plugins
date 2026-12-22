"""Audiobook server plug-in: an OPDS 1.2 catalogue of media/audiobooks (read only) for listening apps on the home
network. A folder with sound files is one book (Author/Title or Author/Series/Title); a file straight in an author's
folder is a book of its own; Audiobookshelf's metadata.json adds title, authors, narrators and description. No
passwords yet (David, 18 December 2026). Python's standard library only, run from the manifest's files."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape, quoteattr

ROOT = os.environ.get("BOOKS", "/media/audiobooks")
PORT = int(os.environ.get("PORT", "8080"))
HOME = os.environ.get("STARBOARD_HOME_ADDRESS", "").rstrip("/")
EVERY = int(os.environ.get("EVERY_SECONDS", "3600"))
SOUND = {".m4b": "audio/mp4", ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".opus": "audio/ogg",
         ".flac": "audio/flac", ".aac": "audio/aac", ".wav": "audio/wav"}
PICTURE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
PAGE = 50
ACQ = "http://opds-spec.org/acquisition/open-access"
NAV = "application/atom+xml;profile=opds-catalog;kind=navigation"
ACQ_FEED = "application/atom+xml;profile=opds-catalog;kind=acquisition"
STATE = {"books": [], "by_id": {}, "authors": {}, "at": 0, "said": "Starting", "state": "waiting", "scanning": False, "asked": 0}
_lock = threading.Lock()


def _natural(s):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s)]


def _clean(name):
    """A name as a title, without [B0CMXTZZN2] shop numbers or a leading year."""
    name = re.sub(r"\s*[\[{(][A-Z0-9]{10}[\]})]\s*", " ", name)
    name = re.sub(r"^\s*\d{4}\s*-\s*", "", name)
    return " ".join(name.replace("_", " ").split()) or "Untitled"


def _meta(folder):
    try:
        with open(os.path.join(folder, "metadata.json"), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _book(rel, folder, files, author, series, whole):
    m = _meta(folder) if whole else {}
    title = str(m.get("title") or _clean(os.path.basename(rel) if whole else os.path.splitext(files[0])[0]))
    pics = sorted((p for p in os.listdir(folder) if os.path.splitext(p)[1].lower() in PICTURE),
                  key=lambda p: (not p.lower().startswith(("cover", "folder")), p.lower())) if whole else []
    ser = m.get("series") or series
    paths = [os.path.join(folder, f) for f in files]
    stats = [os.stat(p) for p in paths]
    return {"id": _aid(rel), "title": title[:300], "authors": [str(a) for a in (m.get("authors") or []) if a][:6] or [author],
            "series": str(ser[0] if isinstance(ser, list) else ser)[:200], "narrators": [str(n) for n in (m.get("narrators") or [])][:6],
            "about": str(m.get("description") or "")[:2000], "files": paths, "sizes": [s.st_size for s in stats],
            "cover": os.path.join(folder, pics[0]) if pics else "", "updated": int(max(s.st_mtime for s in stats))}


def scan():
    if not os.path.isdir(ROOT):
        return _keep("warning", "There is no audiobooks folder in your media folder yet", [])
    books = []
    for here, dirs, names in os.walk(ROOT):
        dirs[:] = sorted((d for d in dirs if not d.startswith(".")), key=_natural)
        sound = sorted((n for n in names if os.path.splitext(n)[1].lower() in SOUND and not n.startswith(".")), key=_natural)
        if not sound:
            continue
        rel = os.path.relpath(here, ROOT)
        parts = [] if rel == "." else rel.split(os.sep)
        try:
            if len(parts) <= 1:  # straight in the folder or an author's folder: each file is a book of its own
                for n in sound:
                    books.append(_book(os.path.join(rel, n), here, [n], parts[0] if parts else "Unknown author", "", False))
            else:
                books.append(_book(rel, here, sound, parts[0], " ".join(_clean(p) for p in parts[1:-1]), True))
        except OSError:
            continue
    books.sort(key=lambda b: (_natural(b["authors"][0]), _natural(b["series"]), _natural(b["title"])))
    return _keep("ok", "", books)


def _keep(state, said, books):
    authors = {}
    for b in books:
        for a in b["authors"]:
            authors.setdefault(a, []).append(b)
    with _lock:
        STATE.update(books=books, by_id={b["id"]: b for b in books}, authors=authors, at=int(time.time()), state=state,
                     said=said or (f"{len(books):,} {'book' if len(books) == 1 else 'books'} by {len(authors):,} "
                                   f"{'author' if len(authors) == 1 else 'authors'}" if books else "The audiobooks folder is empty"))
    return STATE


def _aid(name):
    return hashlib.sha256(name.encode()).hexdigest()[:12]


# OPDS -----------------------------------------------------------------------------------------------------------

def _feed(fid, title, entries, kind, links=()):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opds="http://opds-spec.org/2010/catalog" '
           'xmlns:dc="http://purl.org/dc/terms/" xml:lang="en">',
           f"<id>urn:starboard:audiobooks:{escape(fid)}</id>", f"<title>{escape(title)}</title>",
           f"<updated>{_when(STATE['at'])}</updated>", "<author><name>Starboard</name></author>",
           f'<link rel="start" href="/opds" type="{NAV}"/>',
           f'<link rel="search" href="/opds/search.xml" type="application/opensearchdescription+xml"/>']
    out += [f'<link rel="{r}" href={quoteattr(h)} type="{kind if t is None else t}"/>' for r, h, t in links]
    return "\n".join(out + entries + ["</feed>"])


def _when(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t or 0))


def _nav(eid, title, href, about):
    return (f"<entry><id>urn:starboard:audiobooks:{escape(eid)}</id><title>{escape(title)}</title>"
            f"<updated>{_when(STATE['at'])}</updated><content type=\"text\">{escape(about)}</content>"
            f'<link rel="subsection" href={quoteattr(href)} type="{ACQ_FEED}"/></entry>')


def _entry(b):
    parts = [f"<entry><id>urn:starboard:audiobooks:book:{b['id']}</id><title>{escape(b['title'])}</title>",
             f"<updated>{_when(b['updated'])}</updated>"]
    parts += [f"<author><name>{escape(a)}</name></author>" for a in b["authors"]]
    parts += [f"<dc:contributor>{escape(n)}</dc:contributor>" for n in b["narrators"]]
    words = (f"Part of {b['series']}. " if b["series"] else "") + (f"Read by {', '.join(b['narrators'])}. " if b["narrators"] else "") + b["about"]
    if words.strip():
        parts.append(f'<summary type="text">{escape(words.strip()[:2000])}</summary>')
    if b["cover"]:
        kind = PICTURE[os.path.splitext(b["cover"])[1].lower()]
        parts += [f'<link rel="http://opds-spec.org/image" href="/cover/{b["id"]}" type="{kind}"/>',
                  f'<link rel="http://opds-spec.org/image/thumbnail" href="/cover/{b["id"]}" type="{kind}"/>']
    n = len(b["files"])
    for i, p in enumerate(b["files"]):
        name = f' title={quoteattr(f"Part {i + 1} of {n}")}' if n > 1 else ""
        parts.append(f'<link rel="{ACQ}" href="/file/{b["id"]}/{i}" type="{SOUND[os.path.splitext(p)[1].lower()]}" length="{b["sizes"][i]}"{name}/>')
    return "".join(parts) + "</entry>"


def _books_feed(fid, title, books, base, page):
    pages = max(1, -(-len(books) // PAGE))
    page = max(1, min(page, pages))
    links = [("self", f"{base}page={page}", None)]
    if page < pages:
        links.append(("next", f"{base}page={page + 1}", None))
    if page > 1:
        links.append(("previous", f"{base}page={page - 1}", None))
    return _feed(fid, title, [_entry(b) for b in books[(page - 1) * PAGE:page * PAGE]], ACQ_FEED, links)


def opds(path, q):
    page = int(q.get("page", ["1"])[0]) if q.get("page", ["1"])[0].isdigit() else 1
    books = STATE["books"]
    if path in ("/", "/opds"):
        return _feed("root", "Audiobooks", [
            _nav("all", "All audiobooks", "/opds/all", f"{len(books):,} books, by author"),
            _nav("authors", "By author", "/opds/authors", f"{len(STATE['authors']):,} authors"),
            _nav("new", "Newest", "/opds/new", "The 50 books added most recently")], NAV, [("self", "/opds", NAV)])
    if path == "/opds/all":
        return _books_feed("all", "All audiobooks", books, "/opds/all?", page)
    if path == "/opds/new":
        return _books_feed("new", "Newest", sorted(books, key=lambda b: -b["updated"])[:PAGE], "/opds/new?", 1)
    if path == "/opds/authors":
        return _feed("authors", "By author", [
            _nav("author:" + _aid(a), a, "/opds/author/" + _aid(a), f"{len(bs):,} {'book' if len(bs) == 1 else 'books'}")
            for a, bs in sorted(STATE["authors"].items(), key=lambda kv: _natural(kv[0]))], NAV, [("self", "/opds/authors", NAV)])
    if path.startswith("/opds/author/"):
        aid = path.rsplit("/", 1)[-1]
        for a, bs in STATE["authors"].items():
            if _aid(a) == aid:
                return _books_feed("author:" + aid, a, bs, f"/opds/author/{aid}?", page)
        return None
    if path == "/opds/search":
        words = [w for w in q.get("q", [""])[0].lower().split() if w][:8]
        found = [b for b in books if words and all(w in " ".join([b["title"], b["series"], *b["authors"], *b["narrators"]]).lower() for w in words)]
        return _books_feed("search", f"Search: {' '.join(words)}"[:120], found, "/opds/search?" + urllib.parse.urlencode({"q": " ".join(words)}) + "&", page)
    return None


SEARCH_XML = ('<?xml version="1.0" encoding="UTF-8"?>\n<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">'
              '<ShortName>Audiobooks</ShortName>'
              f'<Url type="{ACQ_FEED}" template="/opds/search?q={{searchTerms}}"/></OpenSearchDescription>')


# Starboard ------------------------------------------------------------------------------------------------------

def address():
    return (HOME or "http://<this server>:<its port>") + "/opds"


def card():
    n = len(STATE["books"])
    out = {"value": n, "label": "audiobooks" if n != 1 else "audiobook", "note": STATE["said"][:80],
           "status": STATE["state"], "updated": STATE["at"] or None}
    if STATE["state"] == "waiting":
        out["status_label"] = "Starting"
    elif STATE["state"] == "warning":
        out["status_label"] = "No folder"
    return {k: v for k, v in out.items() if v is not None}


def address_page():
    return {"type": "list", "title": "Address for your listening app",
            "intro": ("Add this address as an OPDS catalogue in your listening app, on a phone or computer on your home "
                      "network. No password is asked for, so anyone on your home network can listen."),
            "items": [{"id": "opds", "title": "OPDS catalogue", "address": address(), "state": "ok",
                       "state_label": "Home network only", "actions": []}]}


def _scan():
    STATE["scanning"] = True
    try:
        scan()
    except Exception as e:  # noqa: BLE001
        with _lock:
            STATE.update(state="warning", said=f"The last scan stopped: {e}"[:200])
    finally:
        STATE["scanning"] = False


def loop():
    while True:
        _scan()
        time.sleep(EVERY)


class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, *a):
        pass

    def _send(self, code, body, kind="application/json", extra=None):
        raw = body if isinstance(body, bytes) else (json.dumps(body) if kind == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def _file(self, path, kind):
        if not os.path.realpath(path).startswith(os.path.realpath(ROOT) + os.sep):
            return self._send(404, {"error": "Not found"})
        try:
            size = os.path.getsize(path)
            f = open(path, "rb")
        except OSError:
            return self._send(404, {"error": "That file is not there any more"})
        with f:
            start, end, code = 0, size - 1, 200
            m = re.match(r"^bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start, end = int(m.group(1)), min(int(m.group(2) or size - 1), size - 1)
                else:
                    start = max(0, size - int(m.group(2)))
                if start > end or start >= size:
                    return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
                code = 206
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return None
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(262144, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        return None

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        path, q = url.path.rstrip("/") or "/", urllib.parse.parse_qs(url.query)
        try:
            if path == "/health":
                return self._send(200, {"ok": True, "state": STATE["state"]})
            if path == "/card":
                return self._send(200, card())
            if path == "/address":
                return self._send(200, address_page())
            if path == "/opds/search.xml":
                return self._send(200, SEARCH_XML, "application/opensearchdescription+xml")
            m = re.match(r"^/(file|cover)/([0-9a-f]{12})(?:/(\d{1,5}))?$", path)
            if m:
                b = STATE["by_id"].get(m.group(2))
                if m.group(1) == "cover" and b and b["cover"]:
                    return self._file(b["cover"], PICTURE[os.path.splitext(b["cover"])[1].lower()])
                if m.group(1) == "file" and b and m.group(3) and int(m.group(3)) < len(b["files"]):
                    p = b["files"][int(m.group(3))]
                    return self._file(p, SOUND[os.path.splitext(p)[1].lower()])
                return self._send(404, {"error": "Not found"})
            feed = opds(path, q)
            if feed is None:
                return self._send(404, {"error": "Not found"})
            kind = NAV if path in ("/", "/opds", "/opds/authors") else ACQ_FEED
            return self._send(200, feed, kind + ";charset=utf-8")
        except (BrokenPipeError, ConnectionResetError):
            return None

    do_HEAD = do_GET

    def do_POST(self):
        raw = (self.headers.get("Content-Length") or "0").strip()
        if not (raw.isascii() and raw.isdigit()):
            return self._send(400, {"error": "The request's Content-Length is not a whole number"})
        self.rfile.read(min(int(raw), 65536))
        if self.path.split("?")[0] != "/scan":
            return self._send(404, {"error": "Not found"})
        with _lock:  # at most one scan a minute
            if STATE["scanning"] or time.time() - STATE["asked"] < 60:
                return self._send(200, {"said": "A scan ran less than a minute ago"})
            STATE["asked"] = time.time()
        threading.Thread(target=_scan, daemon=True).start()
        return self._send(200, {"said": "Scanning the audiobooks folder. The card shows the new count in a minute or two"})


def main():
    threading.Thread(target=loop, daemon=True).start()
    ThreadingHTTPServer(("", PORT), Handler).serve_forever(poll_interval=60)


if __name__ == "__main__":
    main()
