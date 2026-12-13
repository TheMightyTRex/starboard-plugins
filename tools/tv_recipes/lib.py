"""Helpers for tools/tv_make_recipes.py: small builders of layers and tweens, so each design is a few lines.
Everything is on a 1920 x 1080 canvas; a negative "at" counts back from the end of the showing."""


def tw(prop, frm, to, at, dur, ease="out"):
    return {"prop": prop, "from": frm, "to": to, "at": at, "dur": dur, "ease": ease}


def pair(prop, hidden, shown, d_in=0.5, delay=0.0, d_out=0.45, hold_out=0.0, ease_in="out", ease_out="inout"):
    """Comes in from `hidden` to `shown`, and goes back at the end: `hold_out` is how much earlier than the end this one leaves."""
    return [tw(prop, hidden, shown, delay, d_in, ease_in), tw(prop, shown, hidden, -(d_out + hold_out), d_out, ease_out)]


def motion(code, rect, d=0.5, delay=0.0, d_out=0.45, out_early=0.0):
    """The tweens of a layer for a named movement, in and out."""
    x, y, w, h = rect
    k = dict(d_in=d, delay=delay, d_out=d_out, hold_out=out_early)
    if code == "none":
        return []
    if code == "wipeR":   # on from the left, off to the right
        return [tw("clipR", 1, 0, delay, d), tw("clipL", 0, 1, -(d_out + out_early), d_out, "inout")]
    if code == "wipeL":   # on from the right, off to the left
        return [tw("clipL", 1, 0, delay, d), tw("clipR", 0, 1, -(d_out + out_early), d_out, "inout")]
    if code == "wipeBack":  # on from the left, back off to the left
        return pair("clipR", 1, 0, **k)
    if code == "slideL":
        return pair("x", -(x + w + 24), 0, **k)
    if code == "slideR":
        return pair("x", 1920 - x + 24, 0, **k)
    if code == "rise":
        return pair("y", 1080 - y + 8, 0, **k)
    if code == "drop":
        return pair("y", -(y + h + 8), 0, **k)
    if code == "nudge":   # a short lift with a fade
        return pair("y", 28, 0, **k) + pair("opacity", 0, 1, d_in=d, delay=delay, d_out=d_out, hold_out=out_early, ease_in="linear", ease_out="linear")
    if code == "fade":
        return pair("opacity", 0, 1, ease_in="linear", ease_out="linear", **k)
    if code == "growX":   # from its left edge (set origin "0% 50%")
        return pair("scaleX", 0, 1, **k)
    if code == "growC":   # from its middle
        return pair("scaleX", 0, 1, **k)
    if code == "growY":
        return pair("scaleY", 0, 1, **k)
    if code == "pop":
        return pair("scaleX", 0.8, 1, **k) + pair("scaleY", 0.8, 1, **k) + pair("opacity", 0, 1, d_in=d, delay=delay, d_out=d_out, hold_out=out_early, ease_in="linear", ease_out="linear")
    if code == "over":    # grows a little too far, then settles
        return ([tw("scaleX", 0, 1.06, delay, d * 0.8), tw("scaleX", 1.06, 1, delay + d * 0.8, d * 0.35)]
                + [tw("scaleX", 1, 0, -(d_out + out_early), d_out, "inout")])
    raise ValueError(code)


ORIGIN = {"growX": "0% 50%", "growC": "50% 50%", "growY": "50% 100%", "over": "0% 50%", "pop": "50% 50%"}


def box(id, rect, fill, code="none", d=0.5, delay=0.0, d_out=0.45, out_early=0.0, radius=0, text=None, ink=None, size=40, weight=700,
        align="left", padX=0, needs=None, origin=None):
    ly = {"id": id, "kind": "box", "rect": list(rect), "fill": fill}
    if radius:
        ly["radius"] = radius
    if text is not None:
        ly.update(text=text, size=size, weight=weight, align=align, padX=padX)
        ly["ink"] = ink or ("onAccent" if fill == "accent" else "onLight" if fill == "light" else "ink")
    o = origin or ORIGIN.get(code)
    if o:
        ly["origin"] = o
    if needs:
        ly["needs"] = needs
    ly["anim"] = motion(code, rect, d, delay, d_out, out_early)
    return ly


def text(id, words, rect, size, fill="panel", code="none", d=0.5, delay=0.0, d_out=0.45, out_early=0.0, weight=700, padX=0, align="left",
         mask=False, needs=None, ink=None):
    ly = {"id": id, "kind": "text", "text": words, "rect": list(rect), "size": size, "weight": weight, "padX": padX, "align": align}
    ly["ink"] = ink or ("onAccent" if fill == "accent" else "onLight" if fill == "light" else "ink")
    if mask:
        ly["mask"] = True
        ly["anim"] = pair("y", 96 if code == "riseMask" else -96, 0, d_in=d, delay=delay, d_out=d_out, hold_out=out_early, ease_out="inout")
    else:
        ly["anim"] = motion(code, rect, d, delay, d_out, out_early)
        o = ORIGIN.get(code)
        if o:
            ly["origin"] = o
    if needs:
        ly["needs"] = needs
    return ly


def recipe(id, area, name, shown, layers):
    return {"recipe": 1, "id": id, "area": area, "name": name, "shown": shown, "layers": layers}


def mark(id, rect, code="fade", d=0.5, delay=0.0, d_out=0.4, out_early=0.0, fill="panel", radius=14, extra=None, origin=None):
    """The channel's logo in a box (a mark layer): the stream puts the logo in the middle of it."""
    ly = {"id": id, "kind": "mark", "rect": list(rect), "fill": fill, "radius": radius}
    o = origin or ORIGIN.get(code)
    if o:
        ly["origin"] = o
    ly["anim"] = motion(code, rect, d, delay, d_out, out_early) + list(extra or [])
    return ly
