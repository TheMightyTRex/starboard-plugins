"""The catalogue of designs (0.26.0, phase 5 of DASH-699): 210 designs, 30 for each of 7 parts of the broadcast, as data.

`catalogue.json` holds each design's id, part, number, name, one line about it and its closest plain movement ("move",
one of animate.MOVES). The names were re-written in plain words, without product or broadcaster names.

No design is drawn by the stream yet (phases 6 and 7 make them real). Until one is, choosing it sets the plain
movements of its part (animate.py's comes in and goes out) to its closest movement, so the stream always shows
something real and the studio says "Preview only" with that movement's name. `REAL` lists the designs the stream
draws exactly; the tests fail if a release note claims more.

A part can also use the person's own video ("video") instead of a design. Each part also has its own logo and words
choices ("looks"); the preview uses them now, the stream from phase 6.

Choices are stored like every other choice: only what was set, on the channel (its "designs" and "looks") or on its
network (the same keys on the network), so a channel follows its network until it sets its own.
"""
import json
import os

import animate
import overlays

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = "video"
REAL = overlays.real_ids()  # designs the stream draws exactly: the ones with a recipe (phase 6 and 7)

# id, name, what it is, the plain movement items it drives (animate.ITEMS), what plays on air when it is your own video
AREAS = [
    {"id": "start_bar", "name": "Start bar", "about": "The title bar when a programme starts.", "items": ["straps"], "video_on_air": False},
    {"id": "during_show", "name": "During the show", "about": "The corner logo, the clock and the New, Repeat or Live label.",
     "items": ["logo", "clock", "label"], "video_on_air": False},
    {"id": "up_next", "name": "Up next bar", "about": "The bar near the end that names the next programme.", "items": ["cards"], "video_on_air": False},
    {"id": "trailer_card", "name": "Trailer card", "about": "The card in a break that says what is on later.", "items": [], "video_on_air": False},
    {"id": "waiting", "name": "Waiting screen", "about": "What shows between programmes when nothing is due.", "items": ["holding"], "video_on_air": False},
    {"id": "station_ident", "name": "Short title clip", "about": "A short clip with the channel name between programmes.", "items": [], "video_on_air": True},
    {"id": "break_bumper", "name": "Break bumper", "about": "The short clip at the start and end of a break.", "items": [], "video_on_air": True},
]
AREA_IDS = tuple(a["id"] for a in AREAS)
LOGO_AT = ("top_left", "top_centre", "top_right", "bottom_right")
# The logo and words choices of one part, at their defaults.
LOOK = {"logo": True, "logo_at": "top_right", "first": True, "title": True, "last": True, "over_video": True, "video": "", "sound": False}


def _load():
    with open(os.path.join(HERE, "catalogue.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    return data["designs"]


DESIGNS = _load()
BY_ID = {d["id"]: d for d in DESIGNS}


def area(aid):
    return next((a for a in AREAS if a["id"] == aid), None)


def fallback(design_id):
    """The plain movement the stream uses for a design (one of animate.MOVES), or None for your own video and for none."""
    d = BY_ID.get(design_id)
    return d["move"] if d else None


def is_real(design_id):
    return design_id in REAL


def check_design(aid, value):
    if aid not in AREA_IDS:
        raise ValueError("That is not a part of the broadcast")
    if value == VIDEO:
        return value
    d = BY_ID.get(str(value or ""))
    if not d or d["area"] != aid:
        raise ValueError("That design is not one of the choices for this part")
    return d["id"]


def check_look(raw):
    """A look as stored: only the known keys, each of the right kind."""
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for k, d in LOOK.items():
        if k not in raw:
            continue
        v = raw[k]
        if isinstance(d, bool):
            out[k] = v is True or str(v).lower() in ("1", "true", "yes", "on")
        elif k == "logo_at":
            if v not in LOGO_AT:
                raise ValueError("Choose where the logo goes")
            out[k] = v
        else:
            out[k] = os.path.basename(str(v or ""))[:200]
    return out


def resolve(network, channel=None):
    """Every part's design and look with where each came from: network and channel are dicts that may hold "designs"
    ({part: id}) and "looks" ({part: look}). The default is the pack's plain movement ("") and LOOK."""
    out = []
    for a in AREAS:
        aid = a["id"]
        v, origin = "", "pack"
        for src, name in ((network, "network"), (channel, "channel")):
            got = ((src or {}).get("designs") or {}).get(aid)
            if got == VIDEO or got in BY_ID:
                v, origin = got, name
        look, lorigin = dict(LOOK), "pack"
        for src, name in ((network, "network"), (channel, "channel")):
            got = ((src or {}).get("looks") or {}).get(aid)
            if isinstance(got, dict) and got:
                look, lorigin = {**LOOK, **check_look(got)}, name
        out.append({"id": aid, "design": {"value": v, "origin": origin}, "look": {"value": look, "origin": lorigin},
                    "move": fallback(v), "real": is_real(v)})
    return out


def plain_keys(aid):
    """The plain movement setting keys a part's design drives: each item's comes in and goes out."""
    a = area(aid) or {"items": []}
    return [f"dog_{animate.key(item, part)}" for item in a["items"] for part in ("in", "out")]


def public():
    """The catalogue for the studio: the parts and every design (about 40 KB, read once when the picker opens)."""
    return {"areas": AREAS, "designs": DESIGNS, "real": sorted(REAL), "look": LOOK, "logo_at": list(LOGO_AT)}
