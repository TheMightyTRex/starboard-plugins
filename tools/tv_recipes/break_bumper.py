"""The 30 designs of the break bumper: the short clip at the start and the end of a break, "Back soon" on a flat colour for about five seconds.
The stream draws it live from the recipe (no file); it has no sound of its own. Words: Back soon (in the station's language) and the channel's name."""
from full import BACK, stack
from lib import box, motion, recipe, text, tw

A = "break_bumper"
SOON, NAME = "{backsoon}", "{name}"


def card(fill, mv):
    return [BACK] + stack((460, 340, 1000, 330), "center", 40, [(SOON, 100, 800), (NAME, 40, 500)], fill, mv, d=0.6, d_out=0.5, tag="c")


def ribbon(fill, mv):
    return [BACK, box("band", (0, 410, 1920, 240), fill, mv, 0.7, 0.0, 0.5), text("soon", SOON, (0, 410, 1920, 240), 110, fill, mv, 0.7, 0.2, 0.5, weight=800, align="center"),
            text("name", NAME, (0, 700, 1920, 80), 44, "back", "fade", 0.6, 0.9, 0.4, align="center", weight=500)]


def blocks(fill, mv):
    k = {"a": ["accent", "light", "light", "accent"], "b": ["accent", "panel2", "panel2", "accent"], "c": ["light", "accent", "light", "accent"]}[fill]
    cells = [(96, 96, "slideL"), (1584, 96, "slideR"), (96, 744, "slideL"), (1584, 744, "slideR")]
    out = [BACK] + [box(f"b{i}", (x, y, 240, 240), k[i], c, 0.6, 0.1 * i, 0.5) for i, (x, y, c) in enumerate(cells)]
    return out + [box("card", (460, 400, 1000, 280), "panel", mv, 0.6, 0.6, 0.5, radius=14, text=SOON, size=100, weight=800, align="center")]


def curtains_meet(fill, mv):
    l = box("curL", (0, 0, 960, 1080), fill, "none")
    r = box("curR", (960, 0, 960, 1080), fill, "none")
    if mv == "slide":
        l["anim"], r["anim"] = [tw("x", -960, 0, 0.0, 1.0, "inout")], [tw("x", 960, 0, 0.0, 1.0, "inout")]
    elif mv == "wipe":
        l["anim"], r["anim"] = [tw("clipR", 1, 0, 0.0, 1.0, "inout")], [tw("clipL", 1, 0, 0.0, 1.0, "inout")]
    else:
        l["origin"], r["origin"] = "0% 50%", "100% 50%"
        l["anim"], r["anim"] = [tw("scaleX", 0, 1, 0.0, 1.0, "inout")], [tw("scaleX", 0, 1, 0.0, 1.0, "inout")]
    return [BACK, l, r, box("soon", (460, 430, 1000, 220), "panel", "fade", 0.6, 1.1, 0.5, radius=14, text=SOON, size=100, weight=800, align="center")]


def bars_close(fill, mv):
    t = box("top", (0, 0, 1920, 540), fill, "none", origin="50% 0%")
    b = box("bot", (0, 540, 1920, 540), fill, "none", origin="50% 100%")
    t["anim"], b["anim"] = [tw("scaleY", 0, 1, 0.0, 0.9, "inout")], [tw("scaleY", 0, 1, 0.0, 0.9, "inout")]
    return [BACK, t, b] + stack((460, 400, 1000, 280), "center", 40, [(SOON, 100, 800), (NAME, 40, 500)], "panel", mv, d=0.6, delay=1.0, d_out=0.5, tag="c")


def side_tag(fill, mv):
    return [BACK, box("tag", (96, 420, 1000, 240), fill, mv, 0.7, 0.0, 0.5, text=SOON, size=100, weight=800, padX=48),
            box("line", (1120, 536, 704, 8), fill, "growX", 0.7, 0.5, 0.4), text("name", NAME, (1120, 560, 704, 90), 48, "back", "fade", 0.6, 1.0, 0.4, weight=500)]


def badge(fill, mv):
    return [BACK, box("disc", (660, 160, 600, 600), fill, "pop", 0.7, 0.0, 0.5, radius=300),
            box("soon", (700, 380, 520, 160), fill, mv, 0.6, 0.6, 0.5, text=SOON, size=84, weight=800, align="center"),
            text("name", NAME, (560, 800, 800, 90), 48, "back", "fade", 0.6, 1.0, 0.4, weight=500, align="center")]


def corner_tag(fill, mv):
    return [BACK, box("tag", (1056, 800, 768, 180), fill, mv, 0.7, 0.0, 0.5, radius=14, text=SOON, size=84, weight=800, align="center"),
            text("name", NAME, (96, 96, 900, 90), 52, "back", "fade", 0.6, 0.8, 0.4, weight=600)]


def hairline(fill, mv):
    return [BACK, box("line", (360, 560, 1200, 8), fill, "growC", 0.8, 0.0, 0.5),
            text("soon", SOON, (360, 380, 1200, 160), 110, "back", mv, 0.7, 0.5, 0.5, weight=800, align="center"),
            text("name", NAME, (360, 600, 1200, 80), 44, "back", "fade", 0.6, 1.0, 0.4, weight=500, align="center")]


def three_bars(fill, mv):
    codes = {"slideL": ["slideL", "slideR", "slideL"], "rise": ["rise", "drop", "rise"], "wipeR": ["wipeR", "wipeL", "wipeR"]}[mv]
    return [BACK, box("b1", (0, 340, 1920, 100), fill, codes[0], 0.7, 0.0, 0.5),
            box("b2", (0, 470, 1920, 140), "panel2", codes[1], 0.7, 0.15, 0.5, text=SOON, size=96, weight=800, align="center"),
            box("b3", (0, 640, 1920, 100), fill, codes[2], 0.7, 0.3, 0.5), text("name", NAME, (0, 790, 1920, 80), 44, "back", "fade", 0.6, 1.0, 0.4, weight=500, align="center")]


LAYOUTS = [
    ("Centre card", card, [("panel", "nudge", ""), ("light", "fade", "light"), ("accent", "rise", "accent")]),
    ("Ribbon sweep", ribbon, [("accent", "wipeR", ""), ("light", "slideL", "light"), ("panel2", "rise", "dark")]),
    ("Corner blocks", blocks, [("a", "fade", ""), ("b", "rise", "two colours"), ("c", "nudge", "split")]),
    ("Curtains meet", curtains_meet, [("accent", "slide", ""), ("light", "wipe", "wiped"), ("panel2", "shrink", "grown")]),
    ("Bars close", bars_close, [("accent", "fade", ""), ("light", "nudge", "light"), ("panel2", "rise", "dark")]),
    ("Side tag", side_tag, [("accent", "slideL", ""), ("light", "wipeR", "light"), ("panel", "rise", "dark")]),
    ("Round badge", badge, [("accent", "fade", ""), ("light", "rise", "light"), ("panel2", "nudge", "dark")]),
    ("Corner tag", corner_tag, [("accent", "slideR", ""), ("light", "rise", "light"), ("panel", "nudge", "dark")]),
    ("Hairline and words", hairline, [("accent", "rise", ""), ("light", "fade", "light"), ("accent", "nudge", "lifted")]),
    ("Three bars", three_bars, [("accent", "slideL", ""), ("light", "rise", "light"), ("accent", "wipeR", "wiped")]),
]


def make():
    R, n = [], 0
    for name, fn, looks in LAYOUTS:
        for fill, mv, word in looks:
            n += 1
            r = recipe(f"bb-{n:02d}", A, f"{name}{', ' + word if word else ''}", 5, fn(fill, mv))
            R.append(r)
    return R


ABOUT = {r["id"]: f"A short clip on a flat colour: {r['name'].split(',')[0].lower()} that says Back soon, with the channel's name." for r in make()}
