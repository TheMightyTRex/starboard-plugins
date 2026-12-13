"""The 30 designs of the trailer card: the card in a break that says what is on later (or next), drawn over the programme's own picture.
Words: the heading ("Coming up next" or "Later"), the title, the episode and the day and time. A card shows for 8 seconds or more."""
from full import FILLS, PANELS, deco_bar, MOVES, stack
from lib import box, recipe

A = "trailer_card"
HEAD, TITLE, EP = "{heading}  {when}", "{title}", "{episode}"
LINES = [(HEAD, 40, 800), (TITLE, 80, 800), (EP, 44, 500)]
# Three looks for each of the ten panel places: (fill, movement, a short word for the name)
VARIANTS = {
    "Lower band": [("panel", "rise", ""), ("light", "wipeR", "light"), ("accent", "drop", "accent")],
    "Centre card": [("panel", "nudge", ""), ("light", "fade", "light"), ("accent", "rise", "accent")],
    "Left side panel": [("panel", "slideL", ""), ("accent", "wipeR", "accent"), ("light", "fade", "light")],
    "Right side panel": [("panel", "slideR", ""), ("accent", "wipeL", "accent"), ("light", "fade", "light")],
    "Top band": [("panel", "drop", ""), ("accent", "wipeR", "accent"), ("light", "fade", "light")],
    "Corner card": [("panel", "nudge", ""), ("light", "slideL", "light"), ("accent", "rise", "accent")],
    "Dimmed picture": [("panel2", "fade", ""), ("panel2", "nudge", "lifted"), ("panel2", "wipeR", "wiped")],
    "Framed card": [("panel", "nudge", ""), ("light", "fade", "light"), ("accent", "wipeR", "accent")],
    "Lower right card": [("panel", "slideR", ""), ("accent", "rise", "accent"), ("light", "fade", "light")],
    "Slim ribbon": [("panel", "wipeR", ""), ("accent", "slideL", "accent"), ("light", "rise", "light")],
}
SENT = {"rise": "rises", "wipeR": "wipes in", "wipeL": "wipes in from the right", "drop": "drops in", "nudge": "lifts in", "fade": "fades in",
        "slideL": "slides in from the left", "slideR": "slides in from the right"}


def make():
    R = []
    n = 0
    for name, rect, align, padX, _ in PANELS:
        for fill, code, word in VARIANTS[name]:
            n += 1
            lines = LINES[:] if rect[3] > 300 else [(HEAD, 34, 800), (TITLE, 60, 800), (EP, 34, 500)]
            if name == "Slim ribbon":
                lines = [(HEAD, 30, 800), ("{title}", 50, 800)]
            layers = stack(rect, align, padX, lines, fill, code)
            bars = {"Lower band": (96, 744, 14, 240), "Left side panel": (626, 0, 14, 1080), "Right side panel": (1280, 0, 14, 1080), "Top band": (96, 300, 1728, 12),
                    "Corner card": (96, 600, 14, 384), "Lower right card": (1000, 600, 14, 384), "Framed card": (240, 150, 1440, 12), "Centre card": (360, 270, 1200, 12)}
            if name in bars and fill != "accent":
                layers.append(deco_bar(bars[name], "fade" if code == "fade" else code, 0.5, 0.3))
            nm = f"{name}{', ' + word if word else ''}, {SENT[code]}"
            r = recipe(f"tc-{n:02d}", A, nm, 16, layers)
            r["min_shown"] = 8
            R.append(r)
    return R


ABOUT = {r["id"]: f"A {r['name'].split(',')[0].lower()} over the programme's picture with the heading, day and time, title and episode." for r in make()}
