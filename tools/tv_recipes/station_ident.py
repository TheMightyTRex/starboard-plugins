"""The 30 designs of the short title clip: the channel's logo and name on a flat colour for about six seconds, between programmes.
The stream draws the clip live from the recipe (no file); it has no sound of its own. Words: the channel's name (the logo comes from the mark)."""
from full import BACK
from lib import box, mark, motion, recipe, text, tw

A = "station_ident"
NAME = "{name}"
W = {"fade": "fades in", "rise": "rises", "drop": "drops in", "wipeR": "wipes in", "pop": "pops in", "nudge": "lifts in", "slideL": "slides in", "slideR": "slides in from the right"}


def logo_card(fill, mv):
    return [BACK, mark("mark", (700, 290, 520, 300), mv, 0.7, 0.2, 0.5, fill=fill), box("name", (700, 610, 520, 76), "panel2", mv, 0.6, 0.6, 0.5, radius=10, text=NAME, size=40, align="center")]


def side_bars(fill, mv):
    l = box("barL", (0, 508, 960, 40), fill, "none")
    l["anim"] = [tw("clipL", 1, 0, 0.2, 1.0, "inout"), tw("opacity", 1, 0, -0.4, 0.4, "linear")]
    r = box("barR", (960, 508, 960, 40), fill, "none")
    r["anim"] = [tw("clipR", 1, 0, 0.2, 1.0, "inout"), tw("opacity", 1, 0, -0.4, 0.4, "linear")]
    return [BACK, l, r, mark("mark", (700, 200, 520, 280), mv, 0.7, 0.9, 0.5, fill="panel"), text("name", NAME, (560, 580, 800, 100), 56, "back", mv, 0.6, 1.2, 0.5, weight=800, align="center")]


def four_blocks(fill, mv):
    fills = {"a": ["accent", "light", "accent", "light"], "b": ["accent", "panel2", "panel2", "accent"], "c": ["light", "light", "accent", "accent"]}[fill]
    cells = [(660, 240), (960, 240), (660, 540), (960, 540)]
    codes = {"fade": ["slideL", "slideR", "slideL", "slideR"], "rise": ["rise", "drop", "drop", "rise"], "wipeR": ["wipeR", "wipeL", "wipeR", "wipeL"]}[mv]
    out = [BACK] + [box(f"b{i}", (x, y, 300, 300), fills[i], codes[i], 0.7, 0.15 * i, 0.5) for i, (x, y) in enumerate(cells)]
    return out + [mark("mark", (770, 390, 380, 300), "fade", 0.6, 1.2, 0.5, fill="panel")]


def curtains(fill, mv):
    l = box("curL", (0, 0, 960, 1080), fill, "none")
    r = box("curR", (960, 0, 960, 1080), fill, "none")
    if mv == "slide":
        l["anim"], r["anim"] = [tw("x", 0, -960, 1.0, 1.0, "inout")], [tw("x", 0, 960, 1.0, 1.0, "inout")]
    elif mv == "wipe":
        l["anim"], r["anim"] = [tw("clipR", 0, 1, 1.0, 1.0, "inout")], [tw("clipL", 0, 1, 1.0, 1.0, "inout")]
    else:
        l["origin"], r["origin"] = "0% 50%", "100% 50%"
        l["anim"], r["anim"] = [tw("scaleX", 1, 0, 1.0, 1.0, "inout")], [tw("scaleX", 1, 0, 1.0, 1.0, "inout")]
    return [BACK, mark("mark", (700, 290, 520, 300), "none", fill="panel"), box("name", (700, 610, 520, 76), "panel2", "none", radius=10, text=NAME, size=40, align="center"), l, r]


def line_draw(fill, mv):
    return [BACK, box("line", (480, 520, 960, 8), fill, "growC", 0.8, 0.2, 0.5), mark("mark", (700, 190, 520, 290), mv, 0.7, 0.9, 0.5, fill="panel"),
            text("name", NAME, (480, 570, 960, 100), 60, "back", mv, 0.7, 1.3, 0.5, weight=800, align="center")]


def shutters(fill, mv):
    t = box("top", (0, 0, 1920, 540), fill, "none", origin="50% 0%")
    b = box("bot", (0, 540, 1920, 540), fill, "none", origin="50% 100%")
    t["anim"], b["anim"] = [tw("scaleY", 1, 0, 0.8, 1.0, "inout")], [tw("scaleY", 1, 0, 0.8, 1.0, "inout")]
    return [BACK, mark("mark", (700, 290, 520, 300), "none", fill="panel"), box("name", (700, 610, 520, 76), "panel2", "none", radius=10, text=NAME, size=40, align="center"), t, b]


def circle(fill, mv):
    return [BACK, box("disc", (720, 190, 480, 480), fill, "pop", 0.6, 0.1, 0.5, radius=240), mark("mark", (780, 340, 360, 180), mv, 0.6, 0.7, 0.5, fill="panel2"),
            text("name", NAME, (560, 730, 800, 100), 56, "back", mv, 0.6, 1.0, 0.5, weight=800, align="center")]


def banner(fill, mv):
    return [BACK, box("band", (0, 400, 1920, 280), fill, mv, 0.8, 0.1, 0.5),
            mark("mark", (160, 430, 420, 220), "fade", 0.6, 0.9, 0.5, fill="panel"),
            box("name", (640, 430, 1120, 220), fill, "fade", 0.6, 1.1, 0.5, text=NAME, size=96, weight=800)]


def stacked(fill, mv):
    codes = {"slideL": ["slideL", "slideR", "slideL"], "rise": ["rise", "drop", "rise"], "wipeR": ["wipeR", "wipeL", "wipeR"]}[mv]
    return [BACK, mark("mark", (700, 90, 520, 220), "fade", 0.6, 1.2, 0.5, fill="panel"),
            box("b1", (0, 380, 1920, 100), fill, codes[0], 0.7, 0.0, 0.5),
            box("b2", (0, 520, 1920, 120), "panel2", codes[1], 0.7, 0.2, 0.5, text=NAME, size=64, weight=800, align="center"),
            box("b3", (0, 680, 1920, 100), fill, codes[2], 0.7, 0.4, 0.5)]


def corner(fill, mv):
    m = mark("mark", (1560, 820, 300, 170), "none", fill="panel")
    m["anim"] = [tw("opacity", 0, 1, 0.2, 0.5, "linear"), tw("x", -750, 0, 1.8, 1.0, "inout"), tw("y", -325, 0, 1.8, 1.0, "inout"), tw("opacity", 1, 0, -0.4, 0.4, "linear")]
    n = text("name", NAME, (360, 400, 1200, 240), 120, "back", "none", weight=800, align="center")
    n["anim"] = [tw("opacity", 0, 1, 0.3, 0.6, "linear"), tw("opacity", 1, 0, 1.4, 0.4, "linear")]
    return [BACK, box("line", (360, 650, 1200, 8), fill, "growC", 0.8, 0.5, 0.4), n, m]


LAYOUTS = [
    ("Logo card", logo_card, [("panel", "pop", ""), ("light", "rise", "light"), ("panel2", "wipeR", "dark")]),
    ("Opening bars", side_bars, [("accent", "fade", ""), ("light", "rise", "light"), ("panel2", "pop", "dark")]),
    ("Four blocks lock", four_blocks, [("a", "fade", ""), ("b", "rise", "two colours"), ("c", "wipeR", "split")]),
    ("Curtains open", curtains, [("accent", "slide", ""), ("light", "wipe", "wiped"), ("panel2", "shrink", "shrunk")]),
    ("Line draw", line_draw, [("accent", "rise", ""), ("light", "fade", "light"), ("accent", "pop", "pop")]),
    ("Shutters open", shutters, [("accent", "", ""), ("light", "", "light"), ("panel2", "", "dark")]),
    ("Circle badge", circle, [("accent", "fade", ""), ("light", "rise", "light"), ("panel2", "pop", "dark")]),
    ("Banner sweep", banner, [("accent", "wipeR", ""), ("light", "slideL", "light"), ("panel", "rise", "dark")]),
    ("Stacked bars", stacked, [("accent", "slideL", ""), ("light", "rise", "light"), ("accent", "wipeR", "wiped")]),
    ("Logo to the corner", corner, [("accent", "", ""), ("light", "", "light"), ("panel2", "", "dark")]),
]


def make():
    R, n = [], 0
    for name, fn, looks in LAYOUTS:
        for fill, mv, word in looks:
            n += 1
            layers = fn(fill, mv or "fade")
            if fn is not corner:  # a name under the logo goes when there is no logo: the mark is the name then
                for ly in layers:
                    if ly["kind"] != "mark" and ly.get("text") == NAME:
                        ly["withLogo"] = True
            r = recipe(f"si-{n:02d}", A, f"{name}{', ' + word if word else ''}", 6, layers)
            R.append(r)
    return R


ABOUT = {r["id"]: f"A short clip on a flat colour: {r['name'].split(',')[0].lower()}, with the channel's logo and name." for r in make()}
