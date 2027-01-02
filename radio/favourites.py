"""Favourites and the last ten stations played (DASH-1044, DASH-1045), kept in the plug-in's data folder.

A favourite is a whole station record, so it plays later even when the directory copy no longer holds it. The recent list is
written only when a station is played, so a plug-in at rest writes nothing.
"""
import stations
from sbplugin import keep, remember

MOST_FAVOURITES = 200
MOST_RECENT = 10
KEEP_FIELDS = ("id", "name", "url", "group", "logo", "uuid", "country", "codec", "bitrate", "tags")


def _clean(rows):
    out = []
    for s in rows if isinstance(rows, list) else []:
        if isinstance(s, dict) and s.get("id") and s.get("url"):
            out.append({k: s.get(k, "" if k != "bitrate" else 0) for k in KEEP_FIELDS})
    return out


def favourites():
    return _clean(remember("favourites", []))


def recent():
    return _clean(remember("recent", []))[:MOST_RECENT]


def favourite_ids():
    return {s["id"] for s in favourites()}


def add(station):
    rows = favourites()
    if any(s["id"] == station["id"] for s in rows):
        raise stations.StationError("That station is a favourite already")
    if len(rows) >= MOST_FAVOURITES:
        raise stations.StationError(f"Your favourites hold {MOST_FAVOURITES} stations, the most there is room for")
    keep("favourites", rows + [{k: station.get(k, "" if k != "bitrate" else 0) for k in KEEP_FIELDS}])
    return len(rows) + 1


def remove(sid):
    rows = favourites()
    keep("favourites", [s for s in rows if s["id"] != sid])


def move(sid, direction):
    """Moves a favourite one place up or down. Returns its new place, counted from 1, and how many there are."""
    rows = favourites()
    i = next((n for n, s in enumerate(rows) if s["id"] == sid), None)
    if i is None:
        raise stations.StationError("That station is not in your favourites")
    j = i - 1 if direction == "up" else i + 1
    if direction not in ("up", "down"):
        raise stations.StationError("Move a station up or down")
    if 0 <= j < len(rows):
        rows[i], rows[j] = rows[j], rows[i]
        keep("favourites", rows)
        i = j
    return i + 1, len(rows)


def played(station):
    """Puts a station first in the last ten: a station played again moves to the top rather than appearing twice."""
    rows = [s for s in recent() if s["id"] != station["id"]]
    keep("recent", ([{k: station.get(k, "" if k != "bitrate" else 0) for k in KEEP_FIELDS}] + rows)[:MOST_RECENT])


def clear_recent():
    if recent():
        keep("recent", [])
