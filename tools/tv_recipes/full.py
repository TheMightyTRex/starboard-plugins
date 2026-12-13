"""Builders shared by the four whole-picture parts (trailer card, waiting screen, short title clip, break bumper): a panel with lines of words
stacked in it, and a few decorations. Every layer comes in and goes out with a named movement from lib.py (seven tween properties only)."""
from lib import box, mark, motion, recipe, text

BACK = box("back", (0, 0, 1920, 1080), "back", "none")

# The movements a panel may use, by name, and the words for them in a design's name.
MOVES = {"rise": "rises", "drop": "drops in", "slideL": "slides in from the left", "slideR": "slides in from the right", "fade": "fades in",
         "wipeR": "wipes in", "nudge": "lifts in", "pop": "pops in", "wipeL": "wipes in from the right", "growX": "grows from the left"}

# Panel places: (name, rect, align, padX, default move)
PANELS = [
    ("Lower band", (96, 744, 1728, 240), "left", 56, "rise"),
    ("Centre card", (360, 270, 1200, 450), "center", 40, "nudge"),
    ("Left side panel", (0, 0, 640, 1080), "left", 56, "slideL"),
    ("Right side panel", (1280, 0, 640, 1080), "left", 56, "slideR"),
    ("Top band", (96, 72, 1728, 240), "left", 56, "drop"),
    ("Corner card", (96, 600, 880, 384), "left", 48, "nudge"),
    ("Dimmed picture", (0, 0, 1920, 1080), "center", 120, "fade"),
    ("Framed card", (240, 150, 1440, 780), "center", 60, "nudge"),
    ("Lower right card", (1000, 600, 824, 384), "left", 48, "slideR"),
    ("Slim ribbon", (0, 860, 1920, 160), "left", 96, "wipeR"),
]
FILLS = ["panel", "light", "accent"]


def stack(rect, align, padX, lines, fill, code, d=0.6, delay=0.0, d_out=0.5, early=0.0, stagger=0.12, tag="p"):
    """A panel and its lines of words (each a text layer): lines are (placeholder, size, weight); sizes shrink to fit the panel."""
    x, y, w, h = rect
    pad = 40 if h > 300 else 20
    total = sum(1.5 * s for _, s, _ in lines)
    k = min(1.0, (h - 2 * pad) / total)
    out = [box(f"{tag}box", rect, fill, code, d, delay, d_out, early, radius=0 if w >= 1900 else 14)]
    yy = y + max(pad, (h - total * k) / 2)
    for i, (words, size, weight) in enumerate(lines):
        s = int(size * k)
        lh = int(1.5 * s)
        ly = text(f"{tag}{i}", words, (x, int(yy), w, lh), s, fill, "none", d, delay, d_out, early, weight=weight, padX=padX, align=align)
        ly["anim"] = motion(code, rect, d, delay + stagger * (i + 1), d_out, early)  # every line moves as far as the panel does
        out.append(ly)
        yy += lh
    return out


def deco_bar(rect, code="growX", d=0.5, delay=0.2, fill="accent", early=0.0, d_out=0.4):
    return box("bar", rect, fill, code, d, delay, d_out, early)
