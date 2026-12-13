"""The 30 designs of Up next: the bar near the end of a programme that names the next one (and, in some, the one after). It is shown from
the strap's start (30 seconds before the end unless set otherwise) to one second before the end, so each is built for 29 seconds or more."""
from lib import box, pair, recipe, text, tw

A = "up_next"
NEXT, TIME, LATER, LTIME = "{next}", "{nexttime}", "{later}", "{latertime}"
LATER_NEEDS = ["later"]


def std(pm="rise", tm=None, d=0.55, x=96, y=900, w=1728, h=108, fill="panel", radius=10, tag_fill="accent", extra=None, delay=0.0, tagtext="NEXT"):
    tm = tm or pm
    return [box("bar", (x, y, w, h), fill, pm, d, delay, radius=radius),
            box("tag", (x, y, 190, h), tag_fill, tm, d, delay, radius=radius, text=tagtext, size=38, weight=800, align="center"),
            text("title", NEXT, (x + 222, y, 1100, h), 52, fill, tm, d, delay),
            text("time", TIME, (x + 1404, y, 290, h), 52, fill, tm, d, delay, align="right")] + list(extra or [])


def make():
    R = []

    def add(id, name, layers, min_shown=None):
        r = recipe(id, A, name, 14, layers)
        r["min_shown"] = min_shown or 14
        R.append(r)

    add("un-01", "Bottom banner rise", [
        box("bar", (96, 900, 1728, 108), "panel", "rise", 0.55, radius=10),
        box("tag", (96, 900, 190, 108), "accent", "rise", 0.55, radius=10, text="NEXT", size=38, weight=800, align="center"),
        text("title", NEXT, (318, 900, 1100, 108), 52, "panel", "rise", 0.55),
        text("time", TIME, (1500, 900, 290, 108), 52, "panel", "rise", 0.55, align="right")])
    add("un-02", "Credits squeeze to the left", [
        {"id": "back", "kind": "back", "rect": [0, 0, 1920, 1080], "fill": "back", "anim": [tw("opacity", 0, 1, 0, 0.3, "linear"), tw("opacity", 1, 0, -0.4, 0.4, "linear")]},
        {"id": "picture", "kind": "picture", "rect": [0, 0, 1920, 1080], "anim": [
            tw("scaleX", 1, 0.62, 0, 0.7, "inout"), tw("scaleY", 1, 0.62, 0, 0.7, "inout"), tw("x", 0, 64, 0, 0.7, "inout"), tw("y", 0, 206, 0, 0.7, "inout"),
            tw("scaleX", 0.62, 1, -0.7, 0.7, "inout"), tw("scaleY", 0.62, 1, -0.7, 0.7, "inout"), tw("x", 64, 0, -0.7, 0.7, "inout"), tw("y", 206, 0, -0.7, 0.7, "inout")]},
        {"id": "tag", "kind": "box", "rect": [1316, 206, 220, 64], "fill": "accent", "radius": 8, "text": "UP NEXT", "ink": "onAccent", "size": 32, "weight": 800,
         "align": "center", "anim": [tw("x", 620, 0, 0.45, 0.5), tw("x", 0, 620, -0.9, 0.5, "inout")]},
        {"id": "title", "kind": "box", "rect": [1316, 290, 560, 160], "fill": "panel", "radius": 8, "text": NEXT, "size": 52, "weight": 700, "padX": 24, "ink": "ink",
         "anim": [tw("x", 620, 0, 0.55, 0.5), tw("x", 0, 620, -0.85, 0.5, "inout")]},
        {"id": "time", "kind": "box", "rect": [1316, 460, 560, 70], "fill": "panel", "radius": 8, "text": TIME, "size": 44, "weight": 600, "padX": 24, "ink": "ink",
         "anim": [tw("x", 620, 0, 0.65, 0.5), tw("x", 0, 620, -0.8, 0.5, "inout")]}])
    add("un-05", "Dual card ribbon", [
        {"id": "a", "kind": "box", "rect": [96, 880, 780, 120], "fill": "panel", "radius": 10, "anim": [tw("clipR", 1, 0, 0, 0.5, "inout"), tw("clipR", 0, 1, -0.55, 0.45, "inout")]},
        {"id": "aedge", "kind": "box", "rect": [96, 880, 14, 120], "fill": "accent", "radius": 4, "anim": [tw("clipR", 1, 0, 0, 0.2, "inout"), tw("clipR", 0, 1, -0.55, 0.45, "inout")]},
        text("alabel", "NEXT  {nexttime}", (136, 886, 740, 44), 28, "panel", "wipeBack", 0.4, 0.25, d_out=0.45, out_early=0.1, weight=800),
        text("atitle", NEXT, (136, 930, 740, 62), 44, "panel", "wipeBack", 0.4, 0.3, out_early=0.1),
        {"id": "b", "kind": "box", "rect": [900, 880, 780, 120], "fill": "panel2", "radius": 10, "needs": LATER_NEEDS, "anim": [tw("clipR", 1, 0, 0.4, 0.5, "inout"), tw("clipR", 0, 1, -0.7, 0.45, "inout")]},
        {"id": "btext", "kind": "text", "text": "LATER  {latertime}  {later}", "rect": [940, 886, 740, 100], "size": 34, "weight": 700, "ink": "ink", "needs": LATER_NEEDS,
         "anim": [tw("clipR", 1, 0, 0.7, 0.4), tw("clipR", 0, 1, -0.7, 0.45, "inout")]}])
    add("un-03", "Top right flag", [
        box("bar", (1448, 290, 424, 150), "panel", "drop", 0.55, radius=10),
        box("tag", (1448, 290, 424, 46), "accent", "drop", 0.55, radius=10, text="UP NEXT", size=28, weight=800, align="center"),
        text("title", NEXT, (1448, 340, 424, 58), 38, "panel", "drop", 0.55, padX=20),
        text("time", TIME, (1448, 396, 424, 40), 30, "panel", "drop", 0.55, padX=20, weight=500)])
    add("un-04", "Progress countdown strip", std("fade", d=0.6, h=100, y=904, extra=[
        {"id": "progress", "kind": "box", "rect": [96, 1004, 1728, 6], "fill": "accent", "origin": "0% 50%", "anim": [
            tw("opacity", 0, 1, 0.5, 0.4, "linear"), tw("scaleX", 1, 0, -27, 26, "linear"), tw("opacity", 1, 0, -0.45, 0.4, "linear")]}]), min_shown=29)
    add("un-06", "Accent sweep bar", [
        {"id": "bar", "kind": "box", "rect": [96, 900, 1728, 108], "fill": "panel", "radius": 10, "anim": [tw("clipR", 1, 0, 0.35, 0.5), tw("clipL", 0, 1, -0.5, 0.45, "inout")]},
        text("title", "NEXT  {nexttime}  {next}", (96, 900, 1728, 108), 52, "panel", "wipeR", 0.5, 0.5, padX=40),
        {"id": "band", "kind": "box", "rect": [96, 900, 1728, 108], "fill": "accent", "radius": 10, "anim": [
            tw("clipR", 1, 0, 0, 0.45, "inout"), tw("clipL", 0, 1, 0.4, 0.5, "inout"), tw("opacity", 1, 0, 0.9, 0.01, "linear")]}])
    add("un-07", "Slide in from the right", std("slideR", d=0.7, extra=[box("chev", (1796, 900, 28, 108), "accent", "slideR", 0.7, radius=6)]))
    add("un-08", "Square tag peek", [
        box("bar", (96, 900, 1728, 108), "panel", "growX", 0.5, 0.35, radius=10),
        box("sq", (96, 900, 108, 108), "accent", "pop", 0.4, 0.0, radius=10, text="NEXT", size=22, weight=800, align="center"),
        text("title", NEXT, (236, 900, 1200, 108), 52, "panel", "slideL", 0.5, 0.8),
        text("time", TIME, (1500, 900, 290, 108), 52, "panel", "fade", 0.4, 0.9, align="right")])
    add("un-09", "Side panel", [
        box("bar", (1380, 120, 480, 640), "panel2", "slideR", 0.7, radius=14),
        box("tag", (1404, 150, 220, 56), "accent", "slideR", 0.7, 0.05, radius=8, text="UP NEXT", size=28, weight=800, align="center"),
        text("t1", "{nexttime}  {next}", (1404, 230, 440, 120), 40, "panel2", "slideR", 0.7, 0.1),
        text("t2", "{latertime}  {later}", (1404, 380, 440, 120), 34, "panel2", "slideR", 0.7, 0.15, weight=500, needs=LATER_NEEDS)])
    add("un-10", "Flip over bar", [
        box("bar", (96, 900, 1728, 108), "panel", "rise", 0.5, radius=10),
        {"id": "now", "kind": "box", "rect": [96, 900, 190, 108], "fill": "light", "radius": 10, "text": "NOW", "size": 38, "weight": 800, "align": "center", "ink": "onLight",
         "origin": "50% 50%", "anim": [tw("scaleY", 0, 1, 0, 0.5), tw("scaleY", 1, 0, 1.2, 0.35, "inout"), tw("scaleY", 0, 0, 1.55, 0.1)]},
        {"id": "tag", "kind": "box", "rect": [96, 900, 190, 108], "fill": "accent", "radius": 10, "text": "NEXT", "ink": "onAccent", "size": 38, "weight": 800, "align": "center",
         "origin": "50% 50%", "anim": [tw("scaleY", 0, 0, 0, 0.1), tw("scaleY", 0, 1, 1.55, 0.35), tw("scaleY", 1, 0, -0.45, 0.4, "inout")]},
        text("title", NEXT, (318, 900, 1100, 108), 52, "panel", "fade", 0.5, 1.6),
        text("time", TIME, (1500, 900, 290, 108), 52, "panel", "fade", 0.5, 1.6, align="right")])
    add("un-11", "Reveal and pulse", [
        box("bar", (96, 900, 1728, 108), "panel", "fade", 0.4, radius=10),
        {"id": "tag", "kind": "box", "rect": [96, 900, 190, 108], "fill": "accent", "radius": 10, "text": "NEXT", "ink": "onAccent", "size": 38, "weight": 800, "align": "center",
         "origin": "50% 50%", "anim": [tw("opacity", 0, 1, 0, 0.4, "linear"), tw("scaleX", 1, 1.12, 0.8, 0.4), tw("scaleX", 1.12, 1, 1.2, 0.4), tw("scaleY", 1, 1.12, 0.8, 0.4),
                                       tw("scaleY", 1.12, 1, 1.2, 0.4), tw("opacity", 1, 0, -0.45, 0.4, "linear")]},
        text("title", NEXT, (318, 900, 1100, 108), 52, "panel", "riseMask", 0.55, 0.4, mask=True),
        text("time", TIME, (1500, 900, 290, 108), 52, "panel", "fade", 0.4, 0.6, align="right")])
    add("un-12", "Corner dock", [
        box("bar", (96, 820, 640, 150), "panel", "slideL", 0.55, radius=12),
        text("label", "NEXT  {nexttime}", (96, 830, 640, 56), 32, "panel", "slideL", 0.55, 0.05, padX=32, weight=800, ink="accent"),
        text("title", NEXT, (96, 886, 640, 72), 46, "panel", "slideL", 0.55, 0.08, padX=32)])
    add("un-13", "Stacked two tier bar", [
        box("top", (96, 842, 560, 56), "accent", "slideL", 0.5, radius=8, text="COMING UP NEXT", size=28, weight=800, align="center"),
        box("low", (96, 902, 1300, 96), "panel", "drop", 0.5, 0.3, radius=8),
        text("title", NEXT, (96, 902, 1000, 96), 50, "panel", "drop", 0.5, 0.35, padX=36),
        text("time", TIME, (1100, 902, 270, 96), 50, "panel", "drop", 0.5, 0.35, align="right")])
    add("un-14", "Thin line banner", [
        box("scrim", (0, 760, 1920, 320), "scrim", "fade", 0.6),
        box("line", (96, 928, 1728, 3), "accent", "growC", 0.7, 0.2),
        text("title", "NEXT  {nexttime}  {next}", (96, 940, 1728, 90), 50, "scrim", "fade", 0.6, 0.6, align="center")])
    add("un-15", "Three markers", [
        box("m1", (96, 900, 14, 108), "accent", "slideL", 0.5, 0.0), box("m2", (120, 900, 14, 108), "accent", "slideL", 0.5, 0.1),
        box("m3", (144, 900, 14, 108), "accent", "slideL", 0.5, 0.2),
        box("bar", (168, 900, 1656, 108), "panel", "wipeR", 0.55, 0.35, radius=0),
        text("title", "NEXT  {nexttime}  {next}", (168, 900, 1656, 108), 52, "panel", "wipeR", 0.55, 0.5, padX=40)])
    add("un-16", "Floating glass bar", std("rise", d=0.7, x=160, y=880, w=1600, h=110, fill="panel2", radius=26, tag_fill="accent"))
    add("un-17", "Slow ribbon", [
        box("scrim", (0, 780, 1920, 300), "scrim", "wipeR", 1.0),
        text("title", "NEXT  {nexttime}  {next}", (96, 920, 1728, 90), 46, "scrim", "fade", 0.8, 0.8, align="center")])
    add("un-18", "Two ends", [
        box("bar", (96, 900, 1328, 108), "panel", "slideL", 0.6, radius=10),
        text("title", "NEXT  {next}", (96, 900, 1328, 108), 52, "panel", "slideL", 0.6, padX=40),
        box("time", (1448, 900, 376, 108), "accent", "slideR", 0.6, radius=10, text=TIME, size=60, weight=800, align="center")])
    add("un-19", "Fold up drawer", std("growY", d=0.6, y=900, extra=None))
    add("un-20", "Word swap", [
        box("bar", (96, 900, 1728, 108), "panel", "rise", 0.5, radius=10),
        box("tag", (96, 900, 190, 108), "accent", "rise", 0.5, radius=10, text="NEXT", size=38, weight=800, align="center"),
        {"id": "first", "kind": "text", "text": "COMING UP NEXT", "rect": [318, 900, 1100, 108], "size": 52, "weight": 700, "ink": "ink", "mask": True,
         "anim": [tw("y", 96, 0, 0.5, 0.5), tw("y", 0, -108, 3.5, 0.5, "inout")]},
        {"id": "title", "kind": "text", "text": NEXT, "rect": [318, 900, 1100, 108], "size": 52, "weight": 700, "ink": "ink", "mask": True,
         "anim": [tw("y", 108, 108, 0, 0.1), tw("y", 108, 0, 3.5, 0.5), tw("y", 0, 96, -0.45, 0.4, "inout")]},
        text("time", TIME, (1500, 900, 290, 108), 52, "panel", "fade", 0.4, 0.8, align="right")], min_shown=14)
    add("un-21", "Poster dock", [
        box("bar", (1560, 480, 264, 520), "panel", "rise", 0.6, radius=14),
        box("tag", (1560, 480, 264, 64), "accent", "rise", 0.6, radius=14, text="NEXT", size=34, weight=800, align="center"),
        text("title", NEXT, (1560, 580, 264, 100), 36, "panel", "rise", 0.6, padX=16, align="center"),
        text("time", TIME, (1560, 900, 264, 80), 44, "panel", "rise", 0.6, align="center")])
    add("un-22", "Highlight sweep", [
        box("bar", (96, 900, 1728, 108), "panel", "fade", 0.6, radius=10),
        text("title", "NEXT  {nexttime}  {next}", (96, 900, 1728, 108), 52, "panel", "fade", 0.6, 0.2, padX=40),
        {"id": "sheen", "kind": "box", "rect": [96, 900, 1728, 108], "fill": "sheen", "radius": 10, "anim": [
            tw("opacity", 0, 1, 1.2, 0.01, "linear"), tw("clipL", 0, 0.88, 1.2, 1.4, "inout"), tw("clipR", 0.88, 0, 1.2, 1.4, "inout"), tw("opacity", 1, 0, 2.6, 0.01, "linear")]}])
    add("un-23", "News ticker", [
        box("bar", (0, 940, 1920, 80), "panel", "rise", 0.5),
        {"id": "tag", "kind": "box", "rect": [0, 940, 220, 80], "fill": "accent", "text": "NEXT", "ink": "onAccent", "size": 36, "weight": 800, "align": "center",
         "anim": [tw("y", 140, 0, 0, 0.5), tw("y", 0, 140, -0.5, 0.45, "inout")]},
        {"id": "run", "kind": "box", "rect": [220, 940, 1700, 80], "fill": "panel", "text": "{nexttime}  {next}", "size": 44, "weight": 700, "padX": 40, "ink": "ink",
         "anim": [tw("y", 140, 0, 0, 0.5), tw("y", 0, 140, -0.5, 0.45, "inout")]}])
    add("un-24", "Callout box", [
        box("line", (112, 840, 6, 80), "accent", "growY", 0.5),
        box("bar", (96, 920, 1100, 100), "panel", "fade", 0.5, 0.4, radius=8),
        text("title", "NEXT  {nexttime}  {next}", (96, 920, 1100, 100), 46, "panel", "fade", 0.5, 0.6, padX=36)])
    add("un-25", "Pop up tab", [
        {"id": "bar", "kind": "box", "rect": [96, 900, 1728, 108], "fill": "panel", "radius": 10, "origin": "50% 100%", "anim": [
            tw("scaleY", 0, 1.1, 0, 0.45), tw("scaleY", 1.1, 1, 0.45, 0.25), tw("scaleY", 1, 0, -0.45, 0.4, "inout")]},
        text("title", "NEXT  {nexttime}  {next}", (96, 900, 1728, 108), 52, "panel", "fade", 0.4, 0.5, padX=40)])
    add("un-26", "Curtain from the middle", [
        box("pillar", (948, 900, 24, 108), "accent", "growC", 0.4, 0.0, radius=4),
        box("bar", (96, 900, 1728, 108), "panel", "growC", 0.6, 0.35, radius=10),
        text("title", "NEXT  {nexttime}  {next}", (96, 900, 1728, 108), 52, "panel", "fade", 0.5, 0.85, align="center")])
    add("un-27", "Stepped strip", [
        box("bar", (96, 900, 1728, 108), "panel", "wipeR", 0.9, radius=0),
        text("time", TIME, (96, 900, 220, 108), 56, "panel", "wipeR", 0.9, 0.1, align="center", ink="accent"),
        text("title", NEXT, (336, 900, 1400, 108), 52, "panel", "wipeR", 0.9, 0.2)])
    add("un-28", "Soft start", std("fade", d=2.0))
    add("un-29", "Time square then bar", [
        box("sq", (96, 900, 190, 108), "accent", "slideL", 0.5, radius=10, text=TIME, size=48, weight=800, align="center"),
        box("bar", (286, 900, 1538, 108), "panel", "growX", 0.55, 0.45, radius=10),
        text("title", NEXT, (326, 900, 1400, 108), 52, "panel", "fade", 0.5, 0.9)])
    add("un-30", "Slow dissolve", std("fade", d=1.5))
    return R


ABOUT = {
    "un-01": "A full-width strip rises from the bottom edge with the next title and time.",
    "un-02": "The programme squeezes to the left and an Up next panel slides in on the right.",
    "un-03": "A compact Up next block drops down at the top right, under the corner logo, with the title and the start time.",
    "un-04": "A strip fades in with a thin colour line that drains over its last half minute.",
    "un-05": "Two cards wipe open one after the other: Next, then Later.",
    "un-06": "A bright colour wipe crosses the strip and leaves the next title and time on the dark bar.",
    "un-07": "A strip glides in from the right edge, led by a colour edge.",
    "un-08": "A small square tag pops in on the left, then the bar stretches out from it with the title.",
    "un-09": "A see-through side panel slides in over the credits, listing the next two programmes.",
    "un-10": "A Now tag turns over to become Next, and the incoming title appears.",
    "un-11": "The Next tag beats once while the title rises into place.",
    "un-12": "A compact two-line card slides in at the bottom left, leaving the middle clear for the credits.",
    "un-13": "A narrow tab slides in with Coming up next, and a wider bar drops down with the title.",
    "un-14": "A dark shade fades in with a thin colour line drawing out from the middle, and the words centred on it.",
    "un-15": "Three thin colour markers slide in one after another, then the bar wipes open after them.",
    "un-16": "A see-through rounded bar lifts off the bottom with the next title and time.",
    "un-17": "A dark ribbon wipes across the bottom, then the words fade in at its middle.",
    "un-18": "The title bar slides in from the left as a colour box with the start time slides in from the right.",
    "un-19": "The bar opens upwards from the bottom edge like a cue card.",
    "un-20": "It says Coming up next for a few seconds, then the words slide up into the next title.",
    "un-21": "A tall card slides up on the bottom right with the title and start time.",
    "un-22": "The bar fades in, then a bright highlight sweeps once across the title.",
    "un-23": "A bar rises with a Next tag and the next programme's time and title beside it.",
    "un-24": "A colour line grows upwards from the bottom, then the Next card fades in beside it.",
    "un-25": "The bar pops up a little too far, then settles, which suits light and daytime channels.",
    "un-26": "A thin pillar at the bottom middle opens out left and right into the bar.",
    "un-27": "The bar wipes on in a slow sweep, with the start time in colour and the title beside it.",
    "un-28": "The bar fades in slowly over two seconds, so the credits stay readable behind it.",
    "un-29": "A colour square with the start time slides in first, then the dark title bar stretches out from it.",
    "un-30": "The bar dissolves in and out very slowly, holding steady over the credits.",
}
