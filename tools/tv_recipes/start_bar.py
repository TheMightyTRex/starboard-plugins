"""The 30 designs of the Start bar: the title and the episode when a programme starts, for 8 seconds."""
from lib import box, recipe, text, tw, pair

A = "start_bar"
TITLE, EP = "{title}", "{episode}"


def parts(x, y, w, h=160, fill="panel", pm="wipeR", tm=None, d=0.5, td=None, delay=0.15, early=0.0, pad=40, extra=None, radius=0):
    """The panel, the title and the episode: the panel moves by `pm`, the words by `tm` (the same by default), a little later."""
    tm = tm or pm
    out = [box("panel", (x, y, w, h), fill, pm, d, delay=0.0, out_early=early, radius=radius)]
    out.append(text("title", TITLE, (x, y + 10, w, 84), 60, fill, tm, td or d, delay + 0.15, out_early=early, padX=pad))
    out.append(text("episode", EP, (x, y + 88, w, 56), 32, fill, tm, td or d, delay + 0.25, out_early=early, weight=500, padX=pad))
    return out + (extra or [])


def make():
    R = []

    def add(id, name, layers, shown=8):
        R.append((recipe(id, A, name, shown, layers)))

    # The three approved pilots.
    add("sb-01", "Accent pillar slide", [
        box("panel", (112, 800, 960, 160), "panel", "wipeR", 0.55, delay=0.15),
        text("title", TITLE, (112, 812, 940, 80), 60, "panel", "wipeR", 0.5, 0.3, padX=36),
        text("episode", EP, (112, 886, 940, 56), 32, "panel", "wipeR", 0.5, 0.4, weight=500, padX=36),
        {"id": "pillar", "kind": "box", "rect": [96, 800, 20, 160], "fill": "accent", "anim": pair("x", -140, 0, 0.45, 0, 0.35, 0.0, "out", "inout")}])
    add("sb-03", "Classic news wipe", [
        {"id": "panel", "kind": "box", "rect": [96, 810, 1060, 150], "fill": "panel", "anim": [tw("clipR", 1, 0, 0.3, 0.5), tw("clipL", 0, 1, -0.5, 0.45, "inout")]},
        text("title", TITLE, (96, 822, 1060, 76), 60, "panel", "wipeR", 0.5, 0.4, padX=40),
        text("episode", EP, (96, 894, 1060, 52), 32, "panel", "wipeR", 0.5, 0.5, weight=500, padX=40),
        {"id": "band", "kind": "box", "rect": [96, 810, 1060, 150], "fill": "accent", "anim": [
            tw("clipR", 1, 0, 0, 0.4, "inout"), tw("clipL", 0, 1, 0.35, 0.45, "inout"), tw("opacity", 1, 0, 0.8, 0.01, "linear")]}])
    add("sb-04", "Reveal track", [
        box("scrim", (0, 700, 1920, 380), "scrim", "fade", 0.5, d_out=0.5),
        text("title", TITLE, (96, 840, 1500, 84), 68, "scrim", "riseMask", 0.55, 0.35, mask=True),
        text("episode", EP, (96, 940, 1500, 52), 34, "scrim", "riseMask", 0.55, 0.5, weight=500, mask=True, out_early=0.1),
        box("rule", (96, 930, 760, 6), "accent", "wipeBack", 0.6, 0.0)])
    # The other 27.
    add("sb-02", "Double box split", [
        box("top", (96, 790, 900, 104), "panel", "drop", 0.5),
        text("title", TITLE, (96, 796, 900, 92), 56, "panel", "fade", 0.4, 0.45, padX=36),
        box("low", (96, 898, 700, 70), "accent", "rise", 0.5, 0.05, text=EP, size=32, weight=600, padX=36),
    ])
    add("sb-05", "Ribbon unfold", parts(96, 800, 1000, pm="growY", tm="fade", d=0.5, delay=0.2))
    add("sb-06", "Underline draw", [
        box("rule", (96, 800, 960, 6), "accent", "wipeBack", 0.5),
        box("panel", (96, 806, 960, 154), "panel", "rise", 0.5, 0.35, radius=0),
        text("title", TITLE, (96, 816, 960, 84), 60, "panel", "fade", 0.4, 0.7, padX=40),
        text("episode", EP, (96, 894, 960, 56), 32, "panel", "fade", 0.4, 0.8, weight=500, padX=40)])
    add("sb-07", "Open rules", [
        box("rule1", (480, 800, 960, 5), "accent", "growC", 0.5),
        box("panel", (480, 805, 960, 150), "panel", "fade", 0.4, 0.2),
        text("title", TITLE, (480, 815, 960, 80), 60, "panel", "fade", 0.4, 0.4, align="center", padX=24),
        text("episode", EP, (480, 890, 960, 52), 32, "panel", "fade", 0.4, 0.5, weight=500, align="center", padX=24),
        box("rule2", (480, 955, 960, 5), "accent", "growC", 0.5, 0.1)])
    add("sb-08", "Slow fade", parts(96, 800, 1000, pm="fade", d=0.9, delay=0.0, td=0.9, early=0.3))
    add("sb-09", "Badge to bar", [
        box("panel", (96, 800, 1060, 160), "panel", "growX", 0.55, 0.45),
        box("badge", (96, 800, 160, 160), "accent", "pop", 0.4, 0.0, radius=0, text="", size=40),
        text("title", TITLE, (270, 810, 880, 84), 60, "panel", "fade", 0.4, 0.95, padX=20),
        text("episode", EP, (270, 888, 880, 56), 32, "panel", "fade", 0.4, 1.05, weight=500, padX=20)])
    add("sb-10", "Frosted panel", parts(360, 800, 1200, fill="panel2", pm="rise", tm="fade", d=0.6, delay=0.2, pad=48))
    add("sb-11", "Line by line", [
        box("p1", (96, 790, 1000, 100), "panel", "wipeR", 0.4, 0.0),
        text("title", TITLE, (96, 796, 1000, 88), 60, "panel", "wipeR", 0.4, 0.2, padX=40),
        box("p2", (96, 894, 780, 70), "panel", "wipeR", 0.4, 0.5),
        text("episode", EP, (96, 898, 780, 62), 32, "panel", "wipeR", 0.4, 0.65, weight=500, padX=40)])
    add("sb-12", "Leading edge", [
        box("panel", (96, 800, 1000, 160), "panel", "wipeR", 0.6, 0.0),
        {"id": "edge", "kind": "box", "rect": [96, 800, 26, 160], "fill": "accent", "anim": [
            tw("x", 0, 974, 0, 0.6, "out"), tw("opacity", 1, 0, 0.6, 0.15, "linear")]},
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "wipeR", 0.5, 0.15, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "wipeR", 0.5, 0.25, weight=500, padX=40)])
    add("sb-13", "Typewriter", [
        box("panel", (96, 800, 1000, 160), "panel", "fade", 0.3),
        {"id": "title", "kind": "text", "text": TITLE, "rect": [96, 810, 1000, 84], "size": 60, "weight": 700, "padX": 40, "ink": "ink",
         "anim": [tw("clipR", 1, 0, 0.3, 1.2, "linear"), tw("opacity", 1, 0, -0.4, 0.4, "linear")]},
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.4, 1.4, weight=500, padX=40)])
    add("sb-14", "Flip up", [
        box("panel", (96, 800, 1000, 160), "panel", "growY", 0.4),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "growY", 0.4, 0.35, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "growY", 0.4, 0.5, weight=500, padX=40)])
    add("sb-15", "Curtain", parts(260, 800, 1400, pm="growC", tm="fade", d=0.6, delay=0.1, pad=48))
    add("sb-16", "Drift and settle", [
        box("panel", (96, 800, 1000, 160), "panel", "slideL", 1.1, d_out=0.5),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "slideL", 1.1, 0.04, d_out=0.5, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "slideL", 1.1, 0.08, d_out=0.5, weight=500, padX=40),
        box("edge", (96, 800, 14, 160), "accent", "slideL", 1.1, d_out=0.5)])
    add("sb-17", "Gentle grow", parts(96, 800, 1000, pm="pop", tm="pop", d=0.7, delay=0.1))
    add("sb-18", "Dot and line", [
        box("dot", (96, 876, 24, 24), "accent", "pop", 0.3, 0.0, radius=12),
        box("line", (120, 886, 700, 4), "accent", "wipeBack", 0.6, 0.25),
        box("panel", (96, 800, 1000, 160), "panel", "wipeBack", 0.5, 0.85),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "fade", 0.4, 1.1, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.4, 1.2, weight=500, padX=40)])
    add("sb-19", "Shutter blades", [
        box("b1", (96, 800, 960, 78), "panel", "slideL", 0.5, 0.0, text=TITLE, size=50, padX=36, d_out=0.45),
        box("b2", (96, 882, 760, 56), "panel", "slideL", 0.6, 0.1, text=EP, size=30, weight=500, padX=36, d_out=0.45),
        box("b3", (96, 942, 1100, 8), "accent", "slideL", 0.8, 0.2)])
    add("sb-20", "Hairline box", [
        box("panel", (96, 800, 1000, 160), "panel", "fade", 0.5, 0.2),
        box("top", (96, 800, 1000, 3), "accent", "wipeR", 0.6, 0.0),
        box("low", (96, 957, 1000, 3), "accent", "wipeL", 0.6, 0.0),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "fade", 0.5, 0.4, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.5, 0.5, weight=500, padX=40)])
    add("sb-21", "Stretch and settle", [
        box("panel", (96, 800, 1000, 160), "panel", "over", 0.7, 0.0),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "fade", 0.4, 0.6, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.4, 0.7, weight=500, padX=40)])
    add("sb-22", "Two-tone swipe", [
        {"id": "panel", "kind": "box", "rect": [96, 810, 1060, 150], "fill": "panel", "anim": [tw("clipL", 1, 0, 0.3, 0.5), tw("clipR", 0, 1, -0.5, 0.45, "inout")]},
        text("title", TITLE, (96, 822, 1060, 76), 60, "panel", "wipeL", 0.5, 0.4, padX=40),
        text("episode", EP, (96, 894, 1060, 52), 32, "panel", "wipeL", 0.5, 0.5, weight=500, padX=40),
        {"id": "band", "kind": "box", "rect": [96, 810, 1060, 150], "fill": "accent", "anim": [
            tw("clipL", 1, 0, 0, 0.4, "inout"), tw("clipR", 0, 1, 0.35, 0.45, "inout"), tw("opacity", 1, 0, 0.8, 0.01, "linear")]}])
    add("sb-23", "Lift with shade", [
        box("scrim", (0, 700, 1920, 380), "scrim", "fade", 0.9, d_out=0.6),
        text("title", TITLE, (96, 850, 1500, 84), 66, "scrim", "nudge", 0.7, 0.3),
        text("episode", EP, (96, 936, 1500, 52), 34, "scrim", "nudge", 0.7, 0.45, weight=500)])
    add("sb-24", "Rising pillar", [
        box("pillar", (96, 800, 24, 160), "accent", "growY", 0.45),
        box("panel", (120, 800, 960, 160), "panel", "wipeR", 0.5, 0.45),
        text("title", TITLE, (120, 810, 960, 84), 60, "panel", "wipeR", 0.5, 0.6, padX=36),
        text("episode", EP, (120, 888, 960, 56), 32, "panel", "wipeR", 0.5, 0.7, weight=500, padX=36)])
    add("sb-25", "Words drop in", [
        box("panel", (96, 800, 1000, 160), "panel", "fade", 0.4),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "dropMask", 0.5, 0.35, padX=40, mask=True),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "dropMask", 0.5, 0.5, weight=500, padX=40, mask=True)])
    add("sb-26", "Corner tab", parts(96, 96, 960, h=150, pm="slideL", tm="slideL", d=0.6, delay=0.05,
                                      extra=[box("tab", (96, 96, 16, 150), "accent", "slideL", 0.6)]))
    add("sb-27", "Light sweep", [
        box("panel", (96, 800, 1000, 160), "panel", "fade", 0.5),
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "fade", 0.5, 0.2, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.5, 0.3, weight=500, padX=40),
        {"id": "sheen", "kind": "box", "rect": [96, 800, 1000, 160], "fill": "sheen", "anim": [
            tw("opacity", 0, 1, 1.0, 0.01, "linear"), tw("clipL", 0, 0.85, 1.0, 1.6, "inout"), tw("clipR", 0.85, 0, 1.0, 1.6, "inout"),
            tw("opacity", 1, 0, 2.6, 0.01, "linear")]}])
    add("sb-28", "Straight cut", parts(96, 800, 1000, pm="none", tm="none"))
    add("sb-29", "Colour tab", [
        box("tab", (96, 800, 440, 160), "accent", "drop", 0.45, text=EP, size=30, weight=600, padX=24),
        box("panel", (536, 800, 800, 160), "panel", "growX", 0.5, 0.4),
        text("title", TITLE, (536, 838, 800, 84), 60, "panel", "fade", 0.4, 0.8, padX=36)])
    add("sb-30", "Closing rules", [
        box("panel", (96, 800, 1000, 160), "panel", "fade", 0.5),
        {"id": "top", "kind": "box", "rect": [96, 800, 1000, 4], "fill": "accent", "origin": "50% 50%", "anim": [
            tw("scaleX", 1.5, 1, 0, 0.6), tw("opacity", 0, 1, 0, 0.5, "linear"), tw("opacity", 1, 0, -0.45, 0.45, "linear")]},
        {"id": "low", "kind": "box", "rect": [96, 956, 1000, 4], "fill": "accent", "origin": "50% 50%", "anim": [
            tw("scaleX", 1.5, 1, 0, 0.6), tw("opacity", 0, 1, 0, 0.5, "linear"), tw("opacity", 1, 0, -0.45, 0.45, "linear")]},
        text("title", TITLE, (96, 810, 1000, 84), 60, "panel", "fade", 0.5, 0.3, padX=40),
        text("episode", EP, (96, 888, 1000, 56), 32, "panel", "fade", 0.5, 0.4, weight=500, padX=40)])
    return R


ABOUT = {
    "sb-01": "A colour pillar slides in from the left and the title panel comes out from behind it.",
    "sb-02": "The title box comes down from the top as the episode box rises from the bottom, and they meet.",
    "sb-03": "A band of colour wipes across and leaves the title panel behind it.",
    "sb-04": "The title and episode rise from an unseen line while a thin rule draws under them.",
    "sb-05": "The panel opens out from its middle like a folded strip, then the words fade in.",
    "sb-06": "A bright line draws across first, then the title panel lifts from it.",
    "sb-07": "Two thin rules open out from the middle, with the title panel between them.",
    "sb-08": "The whole bar fades in slowly and fades out the same way.",
    "sb-09": "A square colour badge pops in, then the title bar stretches out from it.",
    "sb-10": "A see-through panel drifts up from the bottom edge, then the words fade in.",
    "sb-11": "The title comes in on its own strip, then the episode on a second strip under it.",
    "sb-12": "A colour edge leads the panel across the picture as it wipes open.",
    "sb-13": "The title is typed out from left to right, then the episode fades in.",
    "sb-14": "The panel and its lines turn up into place from a flat line.",
    "sb-15": "The panel opens from a seam in its middle, left and right.",
    "sb-16": "The whole bar glides in from the left and slows to a stop.",
    "sb-17": "The bar grows in from a slightly smaller size as it fades in.",
    "sb-18": "A dot draws a line out, and the title panel opens at its end.",
    "sb-19": "Three strips slide in at different speeds and lock together.",
    "sb-20": "Thin rules draw over and under the title panel as it fades in.",
    "sb-21": "The panel grows a little too far, then settles back.",
    "sb-22": "A colour block crosses the panel from the right and leaves the title on the dark bar.",
    "sb-23": "The title lifts gently as a soft shade grows behind it.",
    "sb-24": "A colour pillar grows upwards, then the title panel wipes out beside it.",
    "sb-25": "The title and episode drop into place from the top of their panel.",
    "sb-26": "The bar slides out from the left edge at the top of the picture, like a tab.",
    "sb-27": "The bar fades in and one slow sheen crosses the words.",
    "sb-28": "No movement: the bar is there, then it is gone.",
    "sb-29": "An episode tab drops down, then the title bar opens to its right.",
    "sb-30": "Two thin rules close in over and under the title as it fades in.",
}
