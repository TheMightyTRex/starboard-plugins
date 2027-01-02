"""A small on-disk copy of the station directory (DASH-1043), so a search is fast and works when the internet does not.

- One SQLite file in the data folder holds only the stations your choices select (language, country and genre, several of
  each). Nothing is held in memory at rest: a search reads a few rows from the file.
- It is read once a week, and on demand (at most every 30 seconds). It is written to a new file first and swapped in only
  when the whole read worked, so a failed read keeps the last good copy.
- Polite to the directory (radio-browser.info): one request for each list, a pause between requests, a User-Agent that names
  this plug-in, and a limit on every answer.
"""
import contextlib
import os
import sqlite3
import threading
import time
import urllib.parse

import directory
import stations
from sbplugin import DATA, keep, remember

WEEK = 7 * 86400
MIN_GAP = 30          # seconds between two reads (the button and a changed choice)
RETRY_AFTER = 3600    # after a failed read, the weekly check waits this long before trying again
PAUSE = 1.0           # seconds between two requests to the directory
PER_LIST = 1500       # stations asked for in one request
MOST = 5000           # stations kept in all
OPTIONS_MOST = 400    # names offered for each of language and genre
ANSWER = 6 * 1024 * 1024
DEFAULT = {"languages": ["english"], "countries": ["GB", "US"], "genres": []}
FALLBACK = {"languages": ["english"], "countries": [{"code": "GB", "name": "United Kingdom"}, {"code": "US", "name": "United States"}],
            "genres": []}

_lock = threading.Lock()
_state = {"running": False}


def db_path():
    return os.path.join(DATA, "directory.sqlite")


def clean_choice(raw):
    """A choice saved as given, cut to what is safe: a few words each, at most 40 of each kind."""
    out = {}
    for key, default in DEFAULT.items():
        vals = raw.get(key) if isinstance(raw, dict) else None
        if not isinstance(vals, list):
            vals = default if not isinstance(raw, dict) or key not in raw else []
        seen = []
        for v in vals:
            v = stations.clean_text(v, 40)
            if key == "countries":
                v = v.upper()[:2]
            else:
                v = v.lower()
            if v and v not in seen:
                seen.append(v)
        out[key] = seen[:40]
    return out


def choice():
    return clean_choice(remember("directory-choice", None))


def meta():
    m = remember("directory-meta", {})
    return m if isinstance(m, dict) else {}


def options():
    """Names the page offers: read with the directory and kept; a short built-in list until the first read."""
    o = remember("directory-options", None)
    return o if isinstance(o, dict) and o.get("countries") else FALLBACK


def _names(rows, key, most):
    out = []
    for r in rows if isinstance(rows, list) else []:
        n = stations.clean_text(r.get("name") if isinstance(r, dict) else "", 40).lower()
        if n and n not in out and isinstance(r, dict) and int(r.get(key) or 0) > 0:
            out.append(n)
        if len(out) >= most:
            break
    return out


def read_options(fetch):
    q = "?" + urllib.parse.urlencode({"hidebroken": "true", "order": "stationcount", "reverse": "true", "limit": str(OPTIONS_MOST)})
    langs = directory._get(fetch, "/json/languages" + q)
    time.sleep(PAUSE)
    countries = directory._get(fetch, "/json/countries?" + urllib.parse.urlencode({"hidebroken": "true", "order": "name"}))
    time.sleep(PAUSE)
    tags = directory._get(fetch, "/json/tags" + q)
    cs = []
    for r in countries if isinstance(countries, list) else []:
        code = str(r.get("iso_3166_1") or "").upper() if isinstance(r, dict) else ""
        name = stations.clean_text(r.get("name"), 40) if isinstance(r, dict) else ""
        if len(code) == 2 and name and int(r.get("stationcount") or 0) > 0:
            cs.append({"code": code, "name": name})
    out = {"languages": _names(langs, "stationcount", OPTIONS_MOST), "countries": cs, "genres": _names(tags, "stationcount", OPTIONS_MOST)}
    if out["languages"] and cs and out["genres"]:
        keep("directory-options", out)
    return out


def _plan(c):
    """The requests to make: one for each value of the first kind chosen; the other kinds are applied to what comes back."""
    if c["countries"]:
        return [("countrycode", v) for v in c["countries"]]
    if c["languages"]:
        return [("language", v) for v in c["languages"]]
    if c["genres"]:
        return [("tag", v) for v in c["genres"]]
    return [("", "")]


def _wanted(row, c):
    words = lambda v: {w.strip().lower() for w in str(v or "").split(",") if w.strip()}  # noqa: E731
    if c["countries"] and str(row.get("countrycode") or "").upper() not in c["countries"]:
        return False
    if c["languages"] and not (words(row.get("language")) & set(c["languages"])):
        return False
    return not (c["genres"] and not (words(row.get("tags")) & set(c["genres"])))


def _request(fetch, kind, value):
    q = {"hidebroken": "true", "lastcheckok": "1", "order": "clickcount", "reverse": "true", "limit": str(PER_LIST)}
    if kind == "language":
        q.update(language=value, languageExact="true")
    elif kind == "tag":
        q.update(tag=value, tagExact="true")
    elif kind:
        q[kind] = value
    return directory._get(fetch, "/json/stations/search?" + urllib.parse.urlencode(q), None, ANSWER)


def _rows(rows, c, seen):
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not r.get("lastcheckok") or not _wanted(r, c):
            continue
        try:
            s = stations.make(r.get("url_resolved") or r.get("url"), r.get("name"), "", r.get("favicon"), r.get("stationuuid"))
        except stations.StationError:
            continue
        if s["id"] in seen:
            continue
        seen.add(s["id"])
        yield (s["id"], s["uuid"], s["name"], s["url"], s["logo"], stations.clean_text(r.get("country"), 40),
               stations.clean_text(r.get("codec"), 12), int(r.get("bitrate") or 0) if str(r.get("bitrate") or 0).isdigit() else 0,
               stations.clean_text(r.get("tags"), 80), stations.clean_text(r.get("language"), 60), int(r.get("clickcount") or 0))


def _build(fetch, c, path):
    """Writes the directory for choice c to a new file; returns how many stations it holds."""
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE s (id TEXT PRIMARY KEY, uuid TEXT, name TEXT, url TEXT, logo TEXT, country TEXT, codec TEXT, "
                   "bitrate INT, tags TEXT, language TEXT, clicks INT)")
        seen, n = set(), 0
        for i, (kind, value) in enumerate(_plan(c)):
            if i:
                time.sleep(PAUSE)
            batch = list(_rows(_request(fetch, kind, value), c, seen))[:max(0, MOST - n)]
            db.executemany("INSERT OR IGNORE INTO s VALUES (?,?,?,?,?,?,?,?,?,?,?)", batch)
            n += len(batch)
            if n >= MOST:
                break
        db.execute("CREATE INDEX clicks ON s (clicks DESC)")
        db.commit()
        return n
    finally:
        db.close()


def refresh(fetch, now=None, force=False):
    """Reads the directory for the current choice. Returns words for the page. Keeps the last good copy on any failure."""
    now = time.time() if now is None else now
    with _lock:
        if _state["running"]:
            return "The directory is being read now"
        m = meta()
        if not force and now - m.get("tried_at", 0) < MIN_GAP:
            return f"The directory was read a moment ago. Try again in {int(MIN_GAP - (now - m.get('tried_at', 0))) + 1} seconds"
        _state["running"] = True
    c = choice()
    tmp = db_path() + ".new"
    try:
        os.makedirs(DATA, exist_ok=True)
        keep("directory-meta", {**m, "tried_at": now, "working": True})
        try:
            read_options(fetch)
        except Exception:  # noqa: BLE001 - the names are only for the page; the stations matter more
            pass
        n = _build(fetch, c, tmp)
        os.replace(tmp, db_path())
        keep("directory-meta", {"read_at": time.time(), "tried_at": now, "count": n, "choice": c, "error": ""})
        return f"{n} stations read"
    except Exception as e:  # noqa: BLE001 - the last good copy stays
        keep("directory-meta", {**m, "tried_at": now, "working": False, "error": f"{type(e).__name__}: {e}"[:160]})
        return "The directory could not be read. The last copy is still used"
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
        with _lock:
            _state["running"] = False


def start(fetch, defer=False):
    """Reads in the background, at most every 30 seconds. With defer, a read too soon waits its turn. Returns words."""
    if _state["running"]:
        return "The directory is being read now"
    wait = MIN_GAP - (time.time() - meta().get("tried_at", 0))
    if wait > 0:
        if defer:
            threading.Timer(wait + 1, start, args=(fetch,)).start()
            return f"Your choice is saved. The directory is read again in {int(wait) + 1} seconds"
        return f"The directory was read a moment ago. Try again in {int(wait) + 1} seconds"
    threading.Thread(target=refresh, args=(fetch,), kwargs={"force": True}, daemon=True).start()
    return "Reading the directory"


def due(now=None):
    """Whether the weekly read is due: never read, a week old, or the choice changed. A failed read waits an hour."""
    now = time.time() if now is None else now
    m = meta()
    if _state["running"] or now - m.get("tried_at", 0) < (RETRY_AFTER if m.get("error") else MIN_GAP):
        return False
    return not os.path.exists(db_path()) or now - m.get("read_at", 0) >= WEEK or m.get("choice") != choice()


def save_choice(raw):
    c = clean_choice(raw)
    keep("directory-choice", c)
    return c


def status(now=None):
    now = time.time() if now is None else now
    m, c = meta(), choice()
    have = os.path.exists(db_path())
    state = "reading" if _state["running"] else ("problem" if m.get("error") else ("ok" if have and m.get("choice") == c else "waiting"))
    return {"state": state, "read_at": int(m.get("read_at", 0)) or None, "count": m.get("count", 0) if have else 0,
            "error": m.get("error", ""), "choice": c, "read_choice": m.get("choice"), "options": options(),
            "next_at": int(m.get("read_at", 0) + WEEK) if m.get("read_at") else None, "now": int(now)}


def _like(s):
    return "%" + s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _open():
    if not os.path.exists(db_path()):
        return None
    db = sqlite3.connect(f"file:{db_path()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def _station(r):
    return {"id": r["id"], "name": r["name"], "url": r["url"], "group": "", "logo": r["logo"], "uuid": r["uuid"],
            "country": r["country"], "codec": r["codec"], "bitrate": r["bitrate"], "tags": r["tags"]}


def has_rows():
    try:
        db = _open()
        if not db:
            return False
        with contextlib.closing(db) as d:
            return d.execute("SELECT 1 FROM s LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return False



def search(name="", country="", tag="", limit=directory.LIMIT):
    """Stations from the saved copy, most listened to first. An empty search lists the most listened to."""
    where, args = [], []
    for col, val in (("name", name), ("country", country), ("tags", tag)):
        val = stations.clean_text(val, 60)
        if val:
            where.append(f"{col} LIKE ? ESCAPE '\\'")
            args.append(_like(val))
    db = _open()
    if not db:
        return []
    try:
        with contextlib.closing(db) as d:
            rows = d.execute("SELECT * FROM s" + (" WHERE " + " AND ".join(where) if where else "") +
                             " ORDER BY clicks DESC LIMIT ?", (*args, limit)).fetchall()
    except sqlite3.Error:
        return []
    out = [_station(r) for r in rows]
    for s in out:
        stations.found(s)
    return out


def lookup(sid):
    """One station of the saved copy by its id, else None."""
    db = _open()
    if not db:
        return None
    try:
        with contextlib.closing(db) as d:
            r = d.execute("SELECT * FROM s WHERE id = ?", (sid,)).fetchone()
    except sqlite3.Error:
        return None
    return _station(r) if r else None

