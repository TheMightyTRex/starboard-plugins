"""Make a channel for me (DASH-843, issue 340): presets that fill a new channel's line-up in one step from Jellyfin. A preset only
chooses what the channel shows and how it plays it (its sources, rules, order, episodes in a row and when programmes start), all
ordinary settings that can be changed afterwards. Nothing here runs on its own: the studio's wizard asks, and app.py makes the channel.
"""
import re

PRESETS = (
    {"id": "shuffle", "label": "24/7 shuffle", "hint": "One series, shuffled, around the clock, back to back.", "choose": "series"},
    {"id": "movie", "label": "Movie channel", "hint": "Films only, shuffled, each starting on the half hour. All films, or one genre.", "choose": "film_genre"},
    {"id": "binge", "label": "Binge", "hint": "One series in order, 4 episodes at a time, back to back.", "choose": "series"},
    {"id": "genre", "label": "Genre", "hint": "Films and series of one genre, shuffled, 2 episodes of a series at a time.", "choose": "genre"},
    {"id": "person", "label": "Actor or director", "hint": "Everything with one actor or director, in the order it came out.", "choose": "person"},
    {"id": "decade", "label": "Decade", "hint": "Films and series from one decade, shuffled.", "choose": "decade"},
    {"id": "network", "label": "Network", "hint": "Series from one television network, shuffled, 2 episodes at a time.", "choose": "studio"},
    {"id": "classic", "label": "Classic TV day", "hint": "Older series in turn, one episode of each, on the half hour, like a day of old television.", "choose": "before"},
)
BY_ID = {p["id"]: p for p in PRESETS}
QUESTIONS = {"series": "Which series?", "film_genre": "Which films?", "genre": "Which genre?", "person": "Which actor or director?",
             "decade": "Which decade?", "studio": "Which network?", "before": "How old is classic?"}
TITLES = {"series": "Series", "film_genre": "Films", "genre": "Genre", "person": "Actor or director", "decade": "Decade", "studio": "Network",
          "before": "Classic means"}
BEFORE = {"1980": "Made before 1980", "1990": "Made before 1990", "2000": "Made before 2000", "2010": "Made before 2010"}
ALL_FILMS = "all"
_ID = re.compile(r"^[0-9a-fA-F-]{32,36}$")


class PresetError(ValueError):
    """A preset that cannot be made, in words for the person."""


def view():
    """What the wizard asks: the presets, each with its question, and the fixed choices."""
    return {"presets": [{**p, "question": QUESTIONS[p["choose"]], "title": TITLES[p["choose"]]} for p in PRESETS],
            "before": [{"id": k, "label": v} for k, v in BEFORE.items()], "all_films": {"id": ALL_FILMS, "label": "All films"}}


def check_choice(kind, cid, name):
    """The chosen series, genre, person, decade, network or year, as it is kept, or PresetError."""
    cid, name = str(cid or "").strip(), str(name or "").strip()[:120]
    if kind in ("series", "person", "studio"):
        if not _ID.match(cid) or not name:
            raise PresetError("Choose one from the list")
    elif kind == "genre" or (kind == "film_genre" and cid != ALL_FILMS):
        if not cid or len(cid) > 80:
            raise PresetError("Choose a genre from the list")
        name = cid
    elif kind == "decade":
        if not re.fullmatch(r"(1[89]|20)[0-9]0", cid):
            raise PresetError("Choose a decade from the list")
        name = f"The {cid}s"
    elif kind == "before":
        if cid not in BEFORE:
            raise PresetError("Choose how old classic is")
        name = BEFORE[cid]
    elif kind == "film_genre":
        name = "All films"
    return cid, name


def build(pid, cid, name):
    """What a preset fills in: {"name", "sources", "rules", "order", "run", "start_on", "parts"}. Raises PresetError."""
    p = BY_ID.get(pid)
    if not p:
        raise PresetError("Choose a kind of channel")
    cid, name = check_choice(p["choose"], cid, name)
    film = {"field": "kind", "op": "is", "value": "film"}
    episode = {"field": "kind", "op": "is", "value": "episode"}
    out = {"sources": [], "rules": [], "order": "shuffle", "run": 1, "start_on": 30, "parts": True}
    if pid == "shuffle":
        out.update(name=f"{name} 24/7", sources=[{"kind": "series", "id": cid, "name": name}], start_on=0)
    elif pid == "movie":
        out.update(name="Movies" if cid == ALL_FILMS else f"{name} films", rules=[film],
                   sources=[] if cid == ALL_FILMS else [{"kind": "genre", "id": cid, "name": cid}])
    elif pid == "binge":
        out.update(name=f"{name} binge", sources=[{"kind": "series", "id": cid, "name": name}], order="in_order", run=4, start_on=0)
    elif pid == "genre":
        out.update(name=name, sources=[{"kind": "genre", "id": cid, "name": cid}], run=2)
    elif pid == "person":
        out.update(name=name, sources=[{"kind": "person", "id": cid, "name": name}], order="release")
    elif pid == "decade":
        out.update(name=name, sources=[{"kind": "decade", "id": cid, "name": name}])
    elif pid == "network":
        out.update(name=name, sources=[{"kind": "studio", "id": cid, "name": name}], run=2, rules=[episode])
    elif pid == "classic":
        out.update(name="Classic TV", order="in_order", rules=[episode],
                   sources=[{"kind": "decade", "id": str(d), "name": f"The {d}s"} for d in range(1950, int(cid), 10)])
    out["name"] = out["name"][:40]
    return out


def words(made):
    """What a preset will make, in words, for Check your answers."""
    shows = ", ".join(s["name"] for s in made["sources"]) or "Your whole library"
    if made["rules"]:
        shows += ", " + ("films only" if made["rules"][0]["value"] == "film" else "episodes only")
    order = {"shuffle": "Shuffled", "in_order": "In order", "release": "By release date"}[made["order"]]
    start = {0: "Back to back", 15: "On the quarter hour", 60: "On the hour"}.get(made["start_on"], "On the half hour")
    return [f"Shows: {shows}", f"Order: {order}" + (f", {made['run']} episodes of a series in a row" if made["run"] > 1 else ""), f"Programmes start: {start}"]
