"""The 30 designs of During the show: the corner logo, the clock and the New, Repeat or Live label, in the top right (the part's logo
choice turns them about for another corner). They are shown from when the programme starts to when it ends."""
from lib import box, mark, pair, recipe, tw

A = "during_show"
MARK = (1736, 48, 136, 100)
CLOCK = (1736, 152, 136, 52)
LABEL = (1736, 212, 136, 48)


def clock(code="fade", delay=1.0, d=0.4, early=0.0, rect=CLOCK):
    return box("clock", rect, "panel", code, d, delay, 0.4, early, radius=10, text="{clock}", size=30, weight=700, align="center", needs=["clock"])


def label(code="fade", delay=1.4, d=0.4, early=0.0, rect=LABEL):
    return box("label", rect, "accent", code, d, delay, 0.4, early, radius=10, text="{label}", size=26, weight=800, align="center", needs=["label"])


def std(mark_code="fade", d=0.5, delay=0.0, early=0.0, extra=None, clock_code="fade", label_code="fade", **kw):
    """The logo with its clock and label under it, and any extra layers drawn first."""
    return (list(extra or []) + [mark("mark", MARK, mark_code, d, delay, out_early=early, **kw), clock(clock_code, delay + 0.8, early=early),
                                 label(label_code, delay + 1.2, early=early)])


def make():
    R = []

    def add(id, name, layers, min_shown=None):
        r = recipe(id, A, name, 12, layers)
        if min_shown:
            r["min_shown"] = min_shown
        R.append(r)

    # The three approved pilots (each with the clock or label it did not have, so a channel that uses them keeps them).
    add("ds-05", "Backing box unfurl", [
        {"id": "box", "kind": "box", "rect": [1648, 48, 224, 112], "fill": "panel", "radius": 14, "origin": "50% 0",
         "anim": [tw("scaleY", 0, 1, 0, 0.5), tw("scaleY", 1, 0, -0.45, 0.4, "inout")]},
        {"id": "mark", "kind": "mark", "rect": [1712, 64, 96, 80], "fill": "transparent", "radius": 0,
         "anim": [tw("opacity", 0, 1, 0.5, 0.4, "linear"), tw("opacity", 1, 0, -0.8, 0.3, "linear")]},
        clock("fade", 1.0, rect=(1736, 172, 136, 52)), label("fade", 1.3, rect=(1736, 232, 136, 48))])
    add("ds-06", "Clock flip down", [
        mark("mark", (1736, 48, 136, 100), "fade", 0.5),
        {"id": "clock", "kind": "box", "rect": [1736, 152, 136, 52], "fill": "panel", "radius": 10, "text": "{clock}", "size": 30, "weight": 700,
         "align": "center", "origin": "50% 0", "ink": "ink", "needs": ["clock"],
         "anim": [tw("scaleY", 0, 1, 0.7, 0.4), tw("scaleY", 1, 0, -0.7, 0.35, "inout")]},
        label("fade", 1.4)])
    add("ds-07", "Label slides out", [
        {"id": "label", "kind": "box", "rect": [1700, 72, 210, 56], "fill": "accent", "radius": 10, "text": "{label}", "ink": "onAccent", "size": 30,
         "weight": 800, "align": "left", "padX": 26, "needs": ["label"], "anim": [tw("x", 0, -150, 0.8, 0.45), tw("x", -150, 0, -1.2, 0.4, "inout")]},
        mark("mark", (1776, 48, 96, 100), "fade", 0.5), clock("fade", 1.0, rect=(1736, 152, 136, 52))])
    add("ds-01", "Gentle opacity bloom", std("fade", d=1.0, delay=0.5))
    add("ds-02", "Subtle scale settle", std("pop", d=0.8, delay=0.3))
    add("ds-03", "Corner tuck slide", std("slideR", d=0.8, delay=0.3, clock_code="slideR", label_code="slideR"))
    add("ds-04", "Glass sheen", [
        mark("mark", MARK, "fade", 0.6, 0.3),
        {"id": "sheen", "kind": "box", "rect": list(MARK), "fill": "sheen", "radius": 14, "anim": [
            tw("opacity", 0, 1, 1.5, 0.01, "linear"), tw("clipL", 0, 0.8, 1.5, 1.4, "inout"), tw("clipR", 0.8, 0, 1.5, 1.4, "inout"), tw("opacity", 1, 0, 2.9, 0.01, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)])
    add("ds-08", "Live dot", [
        mark("mark", MARK, "fade", 0.5),
        {"id": "dot", "kind": "box", "rect": [1856, 56, 14, 14], "fill": "accent", "radius": 7, "anim": [
            tw("opacity", 0, 1, 0.6, 0.4, "linear"), tw("opacity", 1, 0.4, 1.0, 1.2, "inout"), tw("opacity", 0.4, 1, 2.2, 1.2, "inout"), tw("opacity", 1, 0.4, 3.4, 1.2, "inout"),
            tw("opacity", 0.4, 1, 4.6, 1.2, "inout"), tw("opacity", 1, 0, -0.45, 0.4, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)], min_shown=8)
    add("ds-09", "Grow from a point", std("growC", d=0.7, delay=0.2, radius=50, origin="50% 50%"))
    add("ds-10", "Wiping corner logo", std("wipeBack", d=0.8, delay=0.2, clock_code="wipeBack", label_code="wipeBack"))
    add("ds-11", "Gentle breath", [
        {"id": "mark", "kind": "mark", "rect": list(MARK), "fill": "panel", "radius": 14, "anim": [
            tw("opacity", 0, 1, 0, 0.8, "linear"), tw("opacity", 1, 0.7, 2.0, 2.5, "inout"), tw("opacity", 0.7, 1, 4.5, 2.5, "inout"), tw("opacity", 1, 0.7, 7.0, 2.5, "inout"),
            tw("opacity", 0.7, 1, 9.5, 2.5, "inout"), tw("opacity", 1, 0, -0.5, 0.4, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)], min_shown=14)
    add("ds-12", "Slow drift", [
        {"id": "mark", "kind": "mark", "rect": list(MARK), "fill": "panel", "radius": 14, "anim": [
            tw("opacity", 0, 1, 0, 0.6, "linear"), tw("x", 0, -4, 2, 10, "inout"), tw("x", -4, 0, 12, 10, "inout"), tw("opacity", 1, 0, -0.5, 0.4, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)], min_shown=24)
    add("ds-13", "Outline draw on", [
        box("outline", (1730, 42, 148, 112), "accent", "wipeBack", 0.7, 0.0, radius=18),
        mark("mark", (1736, 48, 136, 100), "fade", 0.4, 0.7),
        clock("fade", 1.4), label("fade", 1.8)])
    add("ds-14", "Drop in crest", std("drop", d=0.8, delay=0.2, clock_code="drop", label_code="drop"))
    add("ds-15", "Slow fade up", std("pop", d=1.1, delay=0.2, clock_code="fade", label_code="fade"))
    add("ds-16", "Border trace", [
        {"id": "trace", "kind": "box", "rect": [1730, 42, 148, 112], "fill": "accent", "radius": 18, "anim": [
            tw("clipR", 1, 0, 0.2, 0.7, "inout"), tw("clipL", 0, 1, 1.4, 0.7, "inout")]},
        mark("mark", MARK, "fade", 0.4, 0.1),
        clock("fade", 1.0), label("fade", 1.4)])
    add("ds-17", "Full colour, then quiet", [
        {"id": "mark", "kind": "mark", "rect": list(MARK), "fill": "panel", "radius": 14, "anim": [
            tw("opacity", 0, 1, 0, 0.6, "linear"), tw("opacity", 1, 0.6, 4.0, 1.5, "inout"), tw("opacity", 0.6, 0, -0.5, 0.4, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)], min_shown=8)
    add("ds-18", "Clock slides in", [
        mark("mark", MARK, "fade", 0.5),
        clock("slideR", 1.0, 0.5), label("fade", 1.6)])
    add("ds-19", "Fold out info tab", [
        {"id": "label", "kind": "box", "rect": [1700, 72, 210, 56], "fill": "accent", "radius": 10, "text": "{label}", "ink": "onAccent", "size": 30,
         "weight": 800, "align": "left", "padX": 26, "needs": ["label"], "anim": [tw("x", 0, -150, 1.0, 0.45), tw("x", -150, 0, 6.0, 0.4, "inout")]},
        mark("mark", (1776, 48, 96, 100), "fade", 0.5), clock("fade", 1.0, rect=(1736, 152, 136, 52))], min_shown=8)
    add("ds-20", "Rules close in", [
        {"id": "top", "kind": "box", "rect": [1716, 40, 176, 4], "fill": "accent", "origin": "50% 50%", "anim": [
            tw("scaleX", 1.6, 1, 0.3, 0.5), tw("opacity", 0, 1, 0.3, 0.4, "linear"), tw("opacity", 1, 0, 3.0, 0.8, "linear")]},
        {"id": "low", "kind": "box", "rect": [1716, 152, 176, 4], "fill": "accent", "origin": "50% 50%", "anim": [
            tw("scaleX", 1.6, 1, 0.3, 0.5), tw("opacity", 0, 1, 0.3, 0.4, "linear"), tw("opacity", 1, 0, 3.0, 0.8, "linear")]},
        mark("mark", MARK, "fade", 0.4), clock("fade", 1.0, rect=(1736, 164, 136, 52)), label("fade", 1.4, rect=(1736, 224, 136, 48))], min_shown=8)
    add("ds-21", "One turn", [
        {"id": "mark", "kind": "mark", "rect": list(MARK), "fill": "panel", "radius": 14, "origin": "50% 50%", "anim": [
            tw("opacity", 0, 1, 0, 0.3, "linear"), tw("scaleX", 1, 0, 0.8, 0.5, "inout"), tw("scaleX", 0, 1, 1.3, 0.5, "inout"), tw("opacity", 1, 0, -0.5, 0.4, "linear")]},
        clock("fade", 1.0), label("fade", 1.4)], min_shown=8)
    add("ds-22", "Wipe from the right", std("wipeL", d=0.8, delay=0.2, clock_code="wipeL", label_code="wipeL"))
    add("ds-23", "Bookmark tab", [
        mark("mark", MARK, "drop", 0.7, 0.0),
        box("tab", (1736, 148, 136, 6), "accent", "growX", 0.5, 0.7, origin="0% 50%"),
        clock("fade", 1.2, rect=(1736, 164, 136, 52)), label("fade", 1.6, rect=(1736, 224, 136, 48))])
    add("ds-24", "Soft shadow", [
        box("shadow", (1712, 30, 184, 140), "panel2", "fade", 0.6, 0.0, radius=34),
        mark("mark", MARK, "fade", 0.5, 0.4), clock("fade", 1.3, rect=(1736, 176, 136, 52)), label("fade", 1.7, rect=(1736, 236, 136, 48))])
    add("ds-25", "One, two, three", [
        mark("mark", MARK, "fade", 0.5), clock("drop", 1.5, 0.5), label("slideR", 3.0, 0.5)], min_shown=8)
    add("ds-26", "Lift into place", std("nudge", d=0.7, delay=0.1, clock_code="nudge", label_code="nudge"))
    add("ds-27", "Plain cut", [mark("mark", MARK, "none"), clock("none"), label("none")])
    add("ds-28", "Ease up from the margin", [
        mark("mark", MARK, "nudge", 1.2, 0.2), clock("nudge", 1.4, 1.0), label("nudge", 1.8, 1.0)])
    add("ds-29", "Clock swell", [
        mark("mark", MARK, "fade", 0.5),
        {"id": "clock", "kind": "box", "rect": list(CLOCK), "fill": "panel", "radius": 10, "text": "{clock}", "size": 30, "weight": 700, "align": "center",
         "origin": "50% 50%", "ink": "ink", "needs": ["clock"], "anim": [
             tw("opacity", 0, 1, 1.0, 0.4, "linear"), tw("scaleX", 1, 1.1, 3.0, 0.4), tw("scaleX", 1.1, 1, 3.4, 0.4), tw("scaleY", 1, 1.1, 3.0, 0.4), tw("scaleY", 1.1, 1, 3.4, 0.4),
             tw("opacity", 1, 0, -0.45, 0.4, "linear")]},
        label("fade", 1.4)], min_shown=8)
    add("ds-30", "Gone before the credits", [
        mark("mark", MARK, "fade", 0.5, out_early=28.0), clock("fade", 1.0, early=28.0), label("fade", 1.4, early=28.0)], min_shown=32)
    return R


ABOUT = {
    "ds-01": "Your logo fades in slowly after a short wait, with the clock and label fading in after it.",
    "ds-02": "Your logo grows in from a slightly smaller size as it fades in, with no bounce.",
    "ds-03": "Your logo, the clock and the label glide in from the edge of the picture.",
    "ds-04": "Your logo fades in, then a soft sheen crosses it once.",
    "ds-05": "A dark box unfolds from the top edge, then your logo fades onto it.",
    "ds-06": "Your logo fades in, then the clock hinges down beneath it.",
    "ds-07": "Your logo fades in, then the label slides out from behind it and tucks back before the end.",
    "ds-08": "Your logo fades in and a small colour dot beats slowly beside it, well inside the flash limit.",
    "ds-09": "Your logo grows from a point at its middle, with rounded corners.",
    "ds-10": "Your logo, the clock and the label wipe on from the left.",
    "ds-11": "Your logo fades in, then its brightness rises and falls gently for the first seconds.",
    "ds-12": "Your logo fades in, then drifts a few pixels along and back, to protect the screen from burn-in.",
    "ds-13": "A colour outline draws itself round the logo first, then the logo fades in inside it.",
    "ds-14": "Your logo, the clock and the label drop softly from the top edge into place.",
    "ds-15": "Your logo grows in a little from a smaller size over a full second.",
    "ds-16": "A colour border traces round the logo once, then clears.",
    "ds-17": "Your logo appears at full strength, then settles to a quieter brightness.",
    "ds-18": "Your logo fades in, then the clock slides in from the right.",
    "ds-19": "The label slides out beside your logo for a few seconds, then folds back.",
    "ds-20": "Two thin colour rules close in over and under your logo, then fade away.",
    "ds-21": "Your logo turns once on its upright edge, then settles.",
    "ds-22": "Your logo, the clock and the label wipe on from the right.",
    "ds-23": "Your logo drops in as a tab with a colour line that draws under it.",
    "ds-24": "A soft shadow fades in behind your logo, then the logo fades in over it.",
    "ds-25": "The logo fades in first, the clock drops down second and the label slides in third.",
    "ds-26": "Your logo, the clock and the label lift a little as they fade in.",
    "ds-27": "No movement: all three are there, then they are gone.",
    "ds-28": "Your logo eases up into place slowly, a second later than the clock and label.",
    "ds-29": "The clock swells once by a tenth after a few seconds, then settles.",
    "ds-30": "Your logo, the clock and the label leave about 30 seconds before the end, so the Up next bar has the screen.",
}
