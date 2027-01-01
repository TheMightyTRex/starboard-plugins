"""Which songs a show plays: rules on the tags in the music files. Pure logic, with made-up tags in the tests.

A show names a range of years (1990 to 1999 for a 90s show) and, if it likes, genres, artists, albums and a lowest rating,
each with a list to include and a list to leave out. A song with no year never matches a range of years; the list of
those is how you find the files to tag."""
import re

MIN_MATCHES = 10  # fewer songs than this and the show falls back to the station's own music
LISTS = ("genres", "not_genres", "artists", "not_artists", "albums", "not_albums")


class RulesError(ValueError):
    pass


def words(text):
    """A comma or semicolon separated list as lower case names, at most 20, each up to 80 letters."""
    if isinstance(text, list):
        text = ";".join(str(t) for t in text)
    return [t.strip().lower()[:80] for t in re.split(r"[;,\n]", str(text or "")) if t.strip()][:20]


def check(raw):
    """The show's rules from a request, or RulesError in plain words."""
    raw = raw or {}
    out = {}
    for k in ("year_from", "year_to"):
        v = raw.get(k)
        if v in (None, ""):
            out[k] = None
            continue
        try:
            out[k] = int(v)
        except (TypeError, ValueError):
            raise RulesError("A year is a number such as 1990") from None
        if not 1900 <= out[k] <= 2100:
            raise RulesError("A year is from 1900 to 2100")
    if out["year_from"] and out["year_to"] and out["year_from"] > out["year_to"]:
        raise RulesError("The first year must not be after the last")
    for k in LISTS:
        out[k] = words(raw.get(k))
    v = raw.get("min_rating")
    try:
        out["min_rating"] = None if v in (None, "", 0, "0") else int(v)
    except (TypeError, ValueError):
        raise RulesError("The lowest rating is a number from 1 to 5") from None
    if out["min_rating"] is not None and not 1 <= out["min_rating"] <= 5:
        raise RulesError("The lowest rating is a number from 1 to 5")
    for k, lo, hi, what in (("gap_songs", 0, 200, "Songs before a repeat"), ("gap_artists", 0, 20, "Songs before the same artist")):
        try:
            out[k] = int(raw.get(k, 30 if k == "gap_songs" else 3))
        except (TypeError, ValueError):
            raise RulesError(f"{what} is a whole number from {lo} to {hi}") from None
        if not lo <= out[k] <= hi:
            raise RulesError(f"{what} is a whole number from {lo} to {hi}")
    return out


def has_rules(rules):
    return bool(rules) and any(rules.get(k) for k in ("year_from", "year_to", "min_rating") + LISTS)


def _tags(text):
    return {t.strip().lower() for t in re.split(r"[;,/]", str(text or "")) if t.strip()}


def matches(track, rules):
    y = track.get("year")
    if rules.get("year_from") or rules.get("year_to"):
        if not y or (rules.get("year_from") and y < rules["year_from"]) or (rules.get("year_to") and y > rules["year_to"]):
            return False
    genres = _tags(track.get("genre"))
    if rules.get("genres") and not genres & set(rules["genres"]):
        return False
    if genres & set(rules.get("not_genres") or ()):
        return False
    artist, album = str(track.get("artist") or "").strip().lower(), str(track.get("album") or "").strip().lower()
    if rules.get("artists") and artist not in rules["artists"]:
        return False
    if artist in (rules.get("not_artists") or ()):
        return False
    if rules.get("albums") and album not in rules["albums"]:
        return False
    if album in (rules.get("not_albums") or ()):
        return False
    if rules.get("min_rating"):
        r = track.get("rating")
        if r is None or r < rules["min_rating"]:
            return False
    return True


def select(tracks, rules):
    """(matching songs, songs with no year when the rules use years)."""
    if not has_rules(rules):
        return list(tracks), []
    use_year = bool(rules.get("year_from") or rules.get("year_to"))
    return [t for t in tracks if matches(t, rules)], ([t for t in tracks if not t.get("year")] if use_year else [])
