"""The station's settings: one small file in the plug-in's data folder, checked on the way in and on the way out."""
import re

import roots

DEFAULTS = {"name": "", "slogan": "", "folder": "", "music": [], "jingles": [], "beds": [], "pips_file": "",
            "jingle_every": 4, "jingle_gap_minutes": 8, "bed_to_hour": False, "end_on_hour": False, "pips": False,
            "speech": "none", "bed_max_seconds": 180, "language": "en", "blocks": [],
            "voice": "espeak", "piper_model": "", "public": False, "id_every_minutes": 0, "coming_up_every": 0,
            "weather": False, "weather_place": "", "transport": False}
SPEECH = ("none", "song", "time", "both")
LISTS = ("music", "jingles", "beds")
MOST_PLACES = 30


class ConfigError(ValueError):
    pass


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:40]
    if not s:
        raise ConfigError("Give the station a name with letters or numbers")
    return s


def clean_name(text, limit):
    return re.sub(r"[\x00-\x1f<>]", "", str(text or "")).strip()[:limit]


def number(v, low, high, what):
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ConfigError(f"{what} is a whole number from {low} to {high}") from None
    if not low <= n <= high:
        raise ConfigError(f"{what} is a whole number from {low} to {high}")
    return n


def flag(v):
    return v is True or str(v).lower() in ("true", "1", "yes", "on")


def places(values, what):
    if not isinstance(values, list) or len(values) > MOST_PLACES:
        raise ConfigError(f"{what} holds up to {MOST_PLACES} places")
    out = []
    for v in values:
        try:
            roots.resolve(v)
        except roots.PlaceError as e:
            raise ConfigError(str(e)) from None
        if v not in out:
            out.append(v)
    return out


def check(body, old=None):
    """The station's settings from a request, on top of the old ones; raises ConfigError in plain words."""
    c = {**DEFAULTS, **(old or {})}
    if "name" in body:
        c["name"] = clean_name(body["name"], 60)
    if "slogan" in body:
        c["slogan"] = clean_name(body["slogan"], 120)
    for k in LISTS:
        if k in body:
            c[k] = places(body[k], {"music": "Music", "jingles": "Jingles", "beds": "Beds"}[k])
    if "pips_file" in body:
        c["pips_file"] = places([body["pips_file"]], "The pips file")[0] if body["pips_file"] else ""
    if "jingle_every" in body:
        c["jingle_every"] = number(body["jingle_every"], 0, 50, "Jingle every N songs")
    if "jingle_gap_minutes" in body:
        c["jingle_gap_minutes"] = number(body["jingle_gap_minutes"], 0, 120, "The gap between jingles")
    if "bed_max_seconds" in body:
        c["bed_max_seconds"] = number(body["bed_max_seconds"], 30, 600, "The longest bed")
    for k in ("bed_to_hour", "end_on_hour", "pips"):
        if k in body:
            c[k] = flag(body[k])
    if "speech" in body:
        if body["speech"] not in SPEECH:
            raise ConfigError("Spoken at the hour is none, song, time or both")
        c["speech"] = body["speech"]
    if "voice" in body:
        if body["voice"] not in ("espeak", "piper"):
            raise ConfigError("The voice is eSpeak NG or Piper")
        c["voice"] = body["voice"]
    if "piper_model" in body:
        c["piper_model"] = places([body["piper_model"]], "The Piper voice file")[0] if body["piper_model"] else ""
    for k in ("public", "weather", "transport"):
        if k in body:
            c[k] = flag(body[k])
    if "weather_place" in body:
        c["weather_place"] = clean_name(body["weather_place"], 80)
    if "id_every_minutes" in body:
        c["id_every_minutes"] = number(body["id_every_minutes"], 0, 240, "Station name every N minutes")
    if "coming_up_every" in body:
        c["coming_up_every"] = number(body["coming_up_every"], 0, 20, "Coming up every N songs")
    if "language" in body:
        c["language"] = str(body["language"])[:2] if re.match(r"^[a-z]{2}$", str(body["language"])[:2]) else "en"
    return c
