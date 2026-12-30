"""Your station list and the stations just found, kept in the plug-in's data folder.

A station is {"id", "name", "url", "group", "logo", "uuid"}. Its id is a hash of its address, so the same address is
one station. The player and the lists refer to a station by id only: the stream proxy never takes an address from a
request, so it cannot be used to reach anything that is not a station you added or found here.
"""
import hashlib
import threading
import urllib.parse
from collections import OrderedDict

MOST = 500        # stations in your list
RECENT = 200      # found stations kept to play or add, newest last
LONGEST = 500     # letters in an address

_lock = threading.Lock()
_recent = OrderedDict()


class StationError(ValueError):
    pass


def station_id(url):
    return hashlib.sha256(url.encode()).hexdigest()[:12]


def clean_url(raw):
    """The address as given, or a reason it is not a station address (http or https, a host, no password)."""
    url = " ".join(str(raw or "").split())
    if not url or len(url) > LONGEST:
        raise StationError("Enter the station's stream address")
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise StationError("A station address starts with http:// or https://")
    if p.username or p.password:
        raise StationError("A station address cannot hold a user name or password")
    try:
        p.port  # noqa: B018 - raises for a bad port
    except ValueError:
        raise StationError("That port is not a number") from None
    return url


def clean_text(raw, most=80):
    return "".join(c if c.isprintable() else " " for c in str(raw or "")).strip()[:most]


def make(url, name="", group="", logo="", uuid=""):
    url = clean_url(url)
    host = urllib.parse.urlsplit(url).hostname
    logo = str(logo or "")
    if not logo.startswith(("http://", "https://")) or len(logo) > LONGEST:
        logo = ""
    return {"id": station_id(url), "name": clean_text(name) or host, "url": url, "group": clean_text(group, 40),
            "logo": logo, "uuid": clean_text(uuid, 64)}


def found(station):
    """Remembers a station that a search returned, so it can be played or added by its id."""
    with _lock:
        _recent.pop(station["id"], None)
        _recent[station["id"]] = station
        while len(_recent) > RECENT:
            _recent.popitem(last=False)


def lookup(sid, mine):
    """A station of yours, else one just found, else None."""
    for s in mine:
        if s["id"] == sid:
            return s
    with _lock:
        return _recent.get(sid)


def add(mine, station):
    if any(s["id"] == station["id"] for s in mine):
        raise StationError("That station is in your list already")
    if len(mine) >= MOST:
        raise StationError(f"Your list holds {MOST} stations, the most there is room for")
    return mine + [station]


def remove(mine, sid):
    return [s for s in mine if s["id"] != sid]


def regroup(mine, sid, group):
    group = clean_text(group, 40)
    return [{**s, "group": group} if s["id"] == sid else s for s in mine]


def groups_of(mine):
    return sorted({s["group"] for s in mine if s["group"]}, key=str.lower)
