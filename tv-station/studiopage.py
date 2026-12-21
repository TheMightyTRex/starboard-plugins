"""The studio's own page and what it reads (0.23.0, DASH-699 phase 2): the fields every editor shows, the programmes of a
channel with their New, Repeat or Auto flag, and the settings that stay in Starboard.

The page itself is a small Preact front end built in CI (tv-station/studio/) to static files in studio-dist/; this module
only names them and holds the words and choices of each field, so the front end has no second copy of them.
"""
import os
import re

import animate
import dog
import inherit
import safepath

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio-dist")
ASSETS = {"studio.js": "text/javascript; charset=utf-8", "studio.css": "text/css; charset=utf-8",
          "font.woff2": "font/woff2"}
# The design system's copies are served beside them under their own names.
SHARED = {"tokens.css": ("ds-tokens.css", "text/css; charset=utf-8"), "components.css": ("ds-components.css", "text/css; charset=utf-8"),
          "theme.js": ("theme.js", "text/javascript; charset=utf-8")}
ASSET_NAME = re.compile(r"^[a-z0-9.-]{1,40}$")


def _c(*pairs):
    return [{"value": v, "label": label} for v, label in pairs]


def _labels(d):
    return _c(*d.items())


MOVES = {"none": "None", "fade": "Fade", "left": "Slide from the left", "right": "Slide from the right", "bottom": "Slide up", "wipe": "Wipe", "grow": "Grow"}
SPEEDS = {"quick": "Quick", "normal": "Normal", "slow": "Slow"}
ON = {"True": "On", "False": "Off"}

# Each field: key (a setting key), label, kind (choice, number, switch), choices or min and max, unit, hint, section.
# "Corner logo and overlays" and "Animations" are what a channel may set itself; the rest are the network's alone.
FIELDS = [
    {"key": "dog_kind", "label": "Corner logo", "kind": "choice", "choices": _labels(dog.KINDS), "section": "branding", "hint": "What shows in the corner."},
    {"key": "dog_corner", "label": "Corner", "kind": "choice", "choices": _labels(dog.CORNERS), "section": "branding", "hint": "Where it sits."},
    {"key": "dog_size", "label": "Size", "kind": "choice", "choices": _c(("small", "Small"), ("medium", "Medium"), ("large", "Large")), "section": "branding",
     "hint": "Small is 6% of the picture's height, medium 8.5% and large 12%."},
    {"key": "dog_margin", "label": "Distance from the edge", "kind": "choice", "choices": _c(("small", "Close"), ("medium", "Inside the safe area"), ("large", "Further in")),
     "section": "branding", "hint": "Inside the safe area keeps it on screen on every television."},
    {"key": "dog_opacity", "label": "Opacity", "kind": "number", "min": 30, "max": 100, "unit": "%", "section": "branding", "hint": "100% is solid."},
    {"key": "dog_when", "label": "When it shows", "kind": "choice", "choices": _labels(dog.WHEN), "section": "branding"},
    {"key": "dog_fade_in", "label": "Fades in after the opening", "kind": "choice",
     "choices": _c(("0", "No, at once"), ("30", "After 30 seconds"), ("60", "After 1 minute"), ("120", "After 2 minutes")), "section": "branding", "hint": "Keeps the opening titles clear."},
    {"key": "dog_clock", "label": "Clock", "kind": "switch", "section": "branding", "hint": "The time beside the corner logo."},
    {"key": "dog_label", "label": "Label", "kind": "choice", "choices": _labels(dog.LABELS), "section": "branding", "hint": "In words, for the first 2 minutes of each programme."},
    {"key": "dog_plate", "label": "Dark box behind the logo", "kind": "switch", "section": "branding", "hint": "Keeps the logo, the clock and the label clear on any picture."},
    {"key": "dog_strap_start", "label": "Programme name at the start", "kind": "switch", "section": "branding", "hint": "For 8 seconds as each programme starts."},
    {"key": "dog_strap_end", "label": "Up next during the end credits", "kind": "switch", "section": "branding", "hint": "The next programme and its time, at the end of each programme."},
    {"key": "dog_strap_seconds", "label": "Up next shows for", "kind": "number", "min": 5, "max": 120, "unit": "seconds", "section": "branding"},
    {"key": "dog_cards", "label": "Coming up next and Later cards", "kind": "switch", "section": "branding", "hint": "In the breaks: the picture, title, day and time and a short synopsis."},
]
for _item, _name in animate.ITEMS.items():
    _name = {"straps": "Title bars"}.get(_item, _name)  # the plain word for a strap
    for _part, _word in (("in", "comes in"), ("out", "goes out"), ("speed", "speed")):
        _speed = _part == "speed"
        FIELDS.append({"key": f"dog_{animate.key(_item, _part)}", "label": f"{_name}: {_word}" if not _speed else f"{_name}: speed", "kind": "choice",
                       "choices": _labels(SPEEDS if _speed else MOVES), "section": "animations", "group": _name})
# Network-only: what plays and the coming-up trailers (Station settings).
FIELDS += [
    {"key": "copy_plain", "label": "Play programmes as they are when nothing is drawn on them", "kind": "switch", "section": "playing",
     "hint": "A channel with no corner logo and no title bars plays its programmes as they are, which saves your server work."},
    {"key": "leave_out_3d", "label": "Leave out 3D films", "kind": "switch", "section": "playing", "hint": "A 3D film plays as two pictures, so films marked 3D are left out."},
    {"key": "promos", "label": "Make coming-up trailers in quiet hours", "kind": "switch", "section": "trailers"},
    {"key": "promo_keep", "label": "Coming-up trailers kept for each channel", "kind": "number", "min": 1, "max": 6, "section": "trailers", "hint": "Old ones are replaced, so they never pile up."},
    {"key": "promo_replace_days", "label": "Replace each coming-up trailer after", "kind": "choice", "choices": _c(("1", "1 day"), ("2", "2 days"), ("3", "3 days"), ("7", "7 days")), "section": "trailers"},
    {"key": "promo_seconds", "label": "Coming-up trailer length", "kind": "choice",
     "choices": _c(("", "As the pack says"), ("10", "10 seconds"), ("15", "15 seconds"), ("20", "20 seconds"), ("30", "30 seconds")), "section": "trailers"},
    {"key": "promo_clips", "label": "Clips in each coming-up trailer", "kind": "choice",
     "choices": _c(("", "By its length"), ("2", "2 clips"), ("3", "3 clips"), ("4", "4 clips"), ("5", "5 clips")), "section": "trailers"},
    {"key": "promo_sound", "label": "Use the programme's sound in coming-up trailers", "kind": "switch", "section": "trailers"},
    {"key": "promo_music_level", "label": "Music under the programme's sound", "kind": "choice", "choices": _c(("10", "10%"), ("20", "20%"), ("30", "30%"), ("50", "50%")), "section": "trailers"},
    {"key": "promo_station_logo", "label": "Show the station's logo on coming-up trailers", "kind": "switch", "section": "trailers"},
    {"key": "promo_audio_description", "label": "Audio description on coming-up trailers", "kind": "switch", "section": "trailers"},
    {"key": "promo_other", "label": "Show coming-up trailers for your other channels", "kind": "switch", "section": "trailers"},
]
SECTIONS = {"branding": "Corner logo and overlays", "animations": "Animations", "playing": "Playing programmes", "trailers": "Coming-up trailers"}
# What Starboard keeps (it shows them in Settings, Plug-ins): label, and a choice's words.
KEPT_LABELS = {"station_name": "Station name", "language": "Language", "picture": "Picture quality", "address": "Address Jellyfin uses to reach this plug-in",
               "most_at_once": "Channels playing at once", "stop_after": "Stop a channel when nobody is watching (seconds)", "first_number": "First channel number",
               "guide_days": "Days in Jellyfin's guide"}
# Channel timing: the choices the old Channels page offers (app.START_ON, BREAKS, MID_BREAKS), passed in by the caller.


def fields():
    keys = {f["key"] for f in FIELDS}
    assert keys <= set(inherit.MOVED) and set(inherit.MOVED) - keys == set(), "every moved setting has a field"
    return {"fields": FIELDS, "sections": SECTIONS}


def timing(start_on, breaks, mid_breaks, in_a_row=None, parts=None, cooldown=None):
    out = {"order": _c(("in_order", "In order"), ("shuffle", "Shuffled"), ("release", "By release date")), "start_on": _labels(start_on),
           "break_seconds": _labels(breaks), "mid_break_seconds": _labels(mid_breaks)}
    if in_a_row:
        out["run"] = _labels(in_a_row)
    if parts:
        out["parts"] = _labels(parts)
    if cooldown:
        out["cooldown"] = _labels(cooldown)
    return out


def kept(cfg):
    """The settings that stay in Starboard, with what they hold now."""
    return [{"key": k, "label": label, "value": "" if cfg.get(k) in (None,) else str(cfg.get(k, ""))} for k, label in KEPT_LABELS.items()]


def programmes(ch, flags):
    """The series and films on a channel's automatic line-up (from what it last read), each with its flag."""
    seen, out = set(), []
    for era in ch.get("eras") or []:
        for e in era.get("lineup") or []:
            g = e.get("group") or e.get("id")
            if g and g not in seen:
                seen.add(g)
                out.append({"id": g, "title": str(e.get("title") or "Programme")[:80], "kind": "Series" if e.get("kind") == "Episode" else "Film",
                            "flag": flags.get(g, "auto"), "run": str((ch.get("runs") or {}).get(g) or "") if e.get("kind") == "Episode" else None})
    return sorted(out, key=lambda p: p["title"].lower())[:200]


def _read(name):
    """A file next to this one; the design system's copy (ds-*.css) is there in the image and in _shared/ in the repository."""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, name)
    if not os.path.isfile(path):
        path = os.path.join(here, "..", "_shared", name)
    with open(path, "rb") as f:
        return f.read()


def asset(name):
    """(bytes, content type) of one static file of the studio, or None. Only the names above are served."""
    if not ASSET_NAME.match(name):
        return None
    try:
        if name in SHARED:
            return _read(SHARED[name][0]), SHARED[name][1]
        if name == "font.woff2":
            return _read("atkinson-hyperlegible-next.woff2"), ASSETS[name]
        if name in ASSETS:
            with open(safepath.inside(DIST, name), "rb") as f:
                return f.read(), ASSETS[name]
    except (OSError, ValueError):
        return None
    return None


def built():
    return os.path.isfile(os.path.join(DIST, "studio.js"))


def page(token):
    """The page: a shell the front end fills. Without the built files it says so, in plain words, and links the old pages."""
    base = f"/t/{token}"
    body = ('<div id="studio" data-base="%s/studio"></div><script src="%s/studio/assets/studio.js" defer></script>' % (base, base)
            if built() else
            '<main class="studio-missing"><h1>The studio is not built in this copy</h1><p>The studio is built when the image is made. '
            'Use the plug-in\'s published image, or build the studio with tools/tv_studio_build.sh.</p></main>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Studio for your TV channels</title><link rel="stylesheet" href="%s/studio/assets/tokens.css">'
            '<link rel="stylesheet" href="%s/studio/assets/components.css"><link rel="stylesheet" href="%s/studio/assets/studio.css">'
            '</head><body>%s</body></html>' % (base, base, base, body))
