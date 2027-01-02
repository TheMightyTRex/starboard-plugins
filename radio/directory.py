"""Radio Browser (radio-browser.info), the community directory of stations. Its data is public domain and needs no key.

Good manners it asks for, kept here: a User-Agent that names this plug-in, a click reported when a station is played,
one vote for a station every 10 minutes, and stations that failed their last check left out.
"""
import time
import urllib.parse

import stations

AGENT = "Starboard-Radio/0.6 (+https://github.com/TheMightyTRex/starboard-plugins)"
SERVERS = ["https://de1.api.radio-browser.info", "https://de2.api.radio-browser.info", "https://fi1.api.radio-browser.info",
           "https://at1.api.radio-browser.info"]
VOTE_EVERY = 600  # seconds
LIMIT = 30
_voted = {}


class DirectoryError(Exception):
    pass


def _get(fetch, path, servers=None, limit=None):
    last = None
    for base in (servers or SERVERS):
        try:
            if limit:  # a long list: more time and room
                return fetch(base + path, headers={"User-Agent": AGENT}, timeout=40, limit=limit)
            return fetch(base + path, headers={"User-Agent": AGENT}, timeout=10)
        except Exception as e:  # noqa: BLE001 - the next server is tried
            last = e
    raise DirectoryError(f"The station directory could not be reached ({type(last).__name__ if last else 'no servers'})")


def search(fetch, name="", country="", tag="", servers=None):
    """Found stations, most listened to first: each a station dict (stations.make) with codec, bitrate and country."""
    q = {"hidebroken": "true", "lastcheckok": "1", "order": "clickcount", "reverse": "true", "limit": str(LIMIT)}
    for key, val in (("name", name), ("country", country), ("tag", tag)):
        val = stations.clean_text(val, 60)
        if val:
            q[key] = val
    if len(q) == 5:
        raise DirectoryError("Enter a name, a country or a tag to search for")
    rows = _get(fetch, "/json/stations/search?" + urllib.parse.urlencode(q), servers)
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not r.get("lastcheckok"):
            continue
        try:
            s = stations.make(r.get("url_resolved") or r.get("url"), r.get("name"), "", r.get("favicon"), r.get("stationuuid"))
        except stations.StationError:
            continue
        s.update(country=stations.clean_text(r.get("country"), 40), codec=stations.clean_text(r.get("codec"), 12),
                 bitrate=int(r.get("bitrate") or 0) if str(r.get("bitrate") or 0).isdigit() else 0,
                 tags=stations.clean_text(r.get("tags"), 80))
        stations.found(s)
        out.append(s)
    return out


def click(fetch, uuid, servers=None):
    """Tells the directory a station was played (it counts these to rank stations). Never raises."""
    if uuid:
        try:
            _get(fetch, "/json/url/" + urllib.parse.quote(uuid, safe=""), servers)
        except DirectoryError:
            pass


def vote(fetch, uuid, now=None, servers=None):
    """One vote for a station, at most every 10 minutes. Returns words for the player."""
    now = time.time() if now is None else now
    if not uuid:
        raise DirectoryError("Only a station from the directory can be voted for")
    if now - _voted.get(uuid, -VOTE_EVERY) < VOTE_EVERY:
        return "You voted for this station a few minutes ago. Try again later"
    _get(fetch, "/json/vote/" + urllib.parse.quote(uuid, safe=""), servers)
    _voted[uuid] = now
    return "Thank you. Your vote was sent to the directory"
