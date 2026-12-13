"""The 30 designs of the waiting screen: what shows between programmes when nothing is due, over the holding picture (or a plain colour).
Words: the countdown to the next programme ("Next programme in 4:32", or Back soon, or nothing) and the next programme's title. A waiting
screen shows for 8 seconds or more, then stays as it is until the programme starts."""
from full import deco_bar, stack
from lib import box, recipe, tw

A = "waiting"
LINES = [("{countdown}", 84, 800), ("{next}", 44, 500)]
# Ten places: name, rect, align, padX, deco bar; three looks each: fill, movement, word for the name
PLACES = [
    ("Middle card", (360, 360, 1200, 330), "center", 40, None, [("panel", "nudge", ""), ("light", "fade", "light"), ("accent", "rise", "accent")]),
    ("Low card", (360, 700, 1200, 270), "center", 40, None, [("panel", "rise", ""), ("accent", "drop", "accent"), ("light", "wipeR", "light")]),
    ("High card", (360, 90, 1200, 270), "center", 40, None, [("panel", "drop", ""), ("light", "nudge", "light"), ("accent", "wipeR", "accent")]),
    ("Left card", (96, 360, 840, 330), "left", 48, (96, 360, 14, 330), [("panel", "slideL", ""), ("light", "fade", "light"), ("accent", "wipeR", "accent")]),
    ("Right card", (984, 360, 840, 330), "left", 48, (984, 360, 14, 330), [("panel", "slideR", ""), ("accent", "wipeL", "accent"), ("light", "fade", "light")]),
    ("Wide band", (0, 420, 1920, 240), "center", 60, (0, 420, 1920, 10), [("panel", "wipeR", ""), ("accent", "slideL", "accent"), ("light", "fade", "light")]),
    ("Bottom bar", (0, 880, 1920, 200), "left", 96, (0, 880, 1920, 10), [("panel", "rise", ""), ("light", "wipeR", "light"), ("accent", "slideR", "accent")]),
    ("Tall panel", (660, 0, 600, 1080), "center", 40, (660, 0, 10, 1080), [("panel", "fade", ""), ("light", "rise", "light"), ("accent", "drop", "accent")]),
    ("Corner badge", (1200, 720, 624, 270), "left", 40, None, [("panel", "nudge", ""), ("accent", "slideR", "accent"), ("light", "rise", "light")]),
    ("Full dim", (0, 0, 1920, 1080), "center", 120, None, [("panel2", "fade", ""), ("panel2", "nudge", "lifted"), ("panel2", "wipeR", "wiped")]),
]
SENT = {"rise": "rises", "wipeR": "wipes in", "wipeL": "wipes in from the right", "drop": "drops in", "nudge": "lifts in", "fade": "fades in",
        "slideL": "slides in from the left", "slideR": "slides in from the right"}


def make():
    R, n = [], 0
    for name, rect, align, padX, bar, looks in PLACES:
        for fill, code, word in looks:
            n += 1
            lines = LINES if rect[3] >= 250 else [("{countdown}", 56, 800), ("{next}", 34, 500)]
            layers = stack(rect, align, padX, lines, fill, code, d=0.8)
            if bar and fill != "accent":
                layers.append(deco_bar(bar, code if code in ("fade", "rise", "drop") else "fade", 0.6, 0.4))
            r = recipe(f"wt-{n:02d}", A, f"{name}{', ' + word if word else ''}, {SENT[code]}", 16, layers)
            r["min_shown"] = 8
            R.append(r)
    return R


ABOUT = {r["id"]: f"The countdown and the next programme's name on a {r['name'].split(',')[0].lower()} over the holding picture." for r in make()}
