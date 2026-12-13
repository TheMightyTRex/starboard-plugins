"""The on-screen logo (the DOG, or bug), the straps and the cards, as FFmpeg filters.

Everything drawn has enough contrast on any picture: text always has a dark outline, and the backing plate (on by
default) puts a dark, partly transparent box behind the logo, the clock and the labels. Cards darken their picture
to a third of its brightness, so white text on them is at least 7 to 1 whatever the picture.
"""
import os
import struct
import textwrap
import time

import animate
import overlays
import tv_words as said_in

FONT = os.environ.get("TV_FONT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "atkinson-hyperlegible-next.woff2"))

# The station's defaults: each channel may set its own, or keep these ("" on the channel).
DEFAULTS = {"kind": "channel_logo", "corner": "top_right", "size": "medium", "margin": "medium", "opacity": 80,
            "when": "always", "fade_in": 0, "clock": False, "label": "none", "plate": True,
            "strap_start": True, "strap_end": True, "strap_seconds": 30, "cards": True}
# Animation on and off (0.3.0), for each thing drawn: "" on a channel is the station's choice, and "pack" on the
# station is the broadcast pack's choice, else None (and Normal speed).
for _item in animate.ITEMS:
    for _part in animate.PARTS:
        DEFAULTS[animate.key(_item, _part)] = ""
ANIM_FALLBACK = {"in": "none", "out": "none", "speed": "normal"}
KINDS = {"channel_logo": "The channel's logo", "channel_name": "The channel's name", "station_name": "The station's name",
         "none": "No corner logo"}
CORNERS = {"top_right": "Top right", "top_left": "Top left", "bottom_right": "Bottom right", "bottom_left": "Bottom left"}
SIZES = {"small": 0.06, "medium": 0.085, "large": 0.12}  # of the picture's height
MARGINS = {"small": 0.025, "medium": 0.05, "large": 0.075}  # medium: inside a television's safe area
WHEN = {"always": "Always", "programmes": "Only during programmes", "programmes_cards": "Programmes and cards, not clips"}
LABELS = {"none": "No label", "new_repeat": "New or Repeat", "live": "Live"}
PLATE = "black@0.55"
OUTLINE = "black@0.8"


def resolve(settings, ch=None, pack=None):
    """The options for one channel: the channel's own where it has one, else the station's setting, else the default.
    Animations: the channel's, else the station's, else the broadcast pack's (pack.json "animation"), else None."""
    own = (ch or {}).get("dog") or {}
    raw = {}
    for k, d in DEFAULTS.items():
        v = own.get(k, "")
        if v in ("", None):
            v = settings.get(f"dog_{k}", "")
        if v in ("", None):
            v = d
        raw[k] = v
    return finish(raw, pack)


def finish(raw, pack=None):
    """Turns the chosen raw values (one for each key of DEFAULTS) into the options: the right type, kept in range, and
    anything not allowed replaced by the default or, for animations, the broadcast pack's choice (0.22.0: shared with
    the three-tier resolver in inherit.py, so both give the same answer)."""
    out = {}
    for k, d in DEFAULTS.items():
        v = raw[k]
        if isinstance(d, bool):
            v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")
        elif isinstance(d, int):
            try:
                v = int(v)
            except (TypeError, ValueError):
                v = d
        out[k] = v
    out["opacity"] = max(30, min(100, out["opacity"]))
    out["strap_seconds"] = max(5, min(120, out["strap_seconds"]))
    for k, allowed in (("kind", KINDS), ("corner", CORNERS), ("size", SIZES), ("margin", MARGINS), ("when", WHEN), ("label", LABELS)):
        if out[k] not in allowed:
            out[k] = DEFAULTS[k]
    from_pack = (pack or {}).get("animation") or {}
    for item in animate.ITEMS:
        for part in animate.PARTS:
            k = animate.key(item, part)
            allowed = animate.SPEEDS if part == "speed" else animate.MOVES
            if out[k] not in allowed:
                v = (from_pack.get(item) or {}).get(part) if isinstance(from_pack.get(item), dict) else None
                out[k] = v if v in allowed else ANIM_FALLBACK[part]
    return out


def still(opts):
    """The options for one still frame (Preview a frame): nothing animates, so each thing is drawn where it rests."""
    return {**opts, "still": True, **{animate.key(i, p): ANIM_FALLBACK[p] for i in animate.ITEMS for p in animate.PARTS}}


def png_size(path):
    """A PNG's width and height from its header, or None."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
    except OSError:
        pass
    return None


def needs_encoding(opts):
    """A programme can be copied as it is, with no converting, only when nothing is drawn on it."""
    return not (opts["kind"] != "none" or opts["clock"] or opts["label"] != "none" or opts["strap_start"] or opts["strap_end"])


def shows_on(opts, kind):
    """Whether the DOG shows on a piece of this kind: programme, clip (idents and trailers), card or slate."""
    if opts["kind"] == "none":
        return False
    if opts["when"] == "always":
        return True
    if opts["when"] == "programmes_cards":
        return kind in ("programme", "card", "slate", "holding")
    return kind == "programme"


def when_words(t, now=None, lang="en"):
    """The date and time a programme is shown, in words: "Today at 18:30", "Tomorrow at 06:00",
    "Saturday 22 November at 21:00"; in the station's language when `lang` is given (0.6.0)."""
    return said_in.when(t, now, lang)


class Texts:
    """Text for drawtext goes in small files, so no title can break the filter (a colon or a quote in a title)."""

    def __init__(self, folder):
        self.folder = folder
        self.n = 0
        os.makedirs(folder, exist_ok=True)

    def file(self, words):
        self.n += 1
        path = os.path.join(self.folder, f"t{self.n}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(words).replace("\r", " ").replace("\n", " "))  # expansion=none: drawn as it is
        return path


def _text(path, size, x, y, colour="white", plate=False, enable=None, alpha=1.0, border=True):
    parts = [f"fontfile={FONT}", f"textfile={path}", "expansion=none", f"fontsize={int(size)}",
             f"fontcolor={colour}@{alpha:.2f}", f"x={x}", f"y={y}"]
    if border:
        parts += [f"borderw={max(1, int(size / 16))}", f"bordercolor={OUTLINE}"]
    if plate:
        parts += ["box=1", f"boxcolor={PLATE}", f"boxborderw={max(4, int(size / 3))}"]
    if enable:
        parts.append(f"enable='{enable}'")
    return "drawtext=" + ":".join(parts)


def _clock(size, x, y, plate, alpha):
    parts = [f"fontfile={FONT}", r"text='%{localtime\:%H\\\:%M}'", f"fontsize={int(size)}", f"fontcolor=white@{alpha:.2f}",
             f"x={x}", f"y={y}", f"borderw={max(1, int(size / 16))}", f"bordercolor={OUTLINE}"]
    if plate:
        parts += ["box=1", f"boxcolor={PLATE}", f"boxborderw={max(4, int(size / 3))}"]
    return "drawtext=" + ":".join(parts)


def _xy(corner, margin, w="w", h="h", tw="tw", th="th", mx=None):
    """Where a thing sits in a corner: `margin` from the top or bottom, and `mx` (the same unless given) from the side."""
    mx = margin if mx is None else mx
    x = f"{w}-{tw}-{mx}" if corner.endswith("right") else f"{mx}"
    y = f"{margin}" if corner.startswith("top") else f"{h}-{th}-{margin}"
    return x, y


def _pad_for(size, plate):
    """Room around words on a layer: the plate's border, the outline and a little more."""
    return (max(4, int(size / 3)) if plate else 0) + max(1, int(size / 16)) + 4


def text_layer(f, size, x, y, W, H, length, plate, draw, static=True, rest=None):
    """A layer for words with an animation `f` (animate.fit): its size from the words' length, and the words drawn on
    it where they sit against the same edge, so at rest it is exactly where the words were.

    x: a number from the left, "w-tw-<n>" from the right, or "(w-tw)/2" centred; y: a number from the top or
    "h-th-<n>" from the bottom, as for _text. draw(x, y): the drawtext filter at a place on the layer."""
    p = _pad_for(size, plate)
    lw = min(int(W), int(max(1, length) * size * 0.7) + 2 * p) // 2 * 2
    lh = (int(size * 1.5) + 2 * p) // 2 * 2
    xs, ys = str(x), str(y)
    if xs.startswith("w-tw-"):
        ix, ox = f"w-tw-{p}", f"W-w-{int(xs[5:]) - p}"
    elif xs == "(w-tw)/2":
        ix, ox = "(w-tw)/2", "(W-w)/2"
    else:
        ix, ox = str(p), str(int(float(xs)) - p)
    if ys.startswith("h-th-"):
        iy, oy = f"h-th-{p}", f"H-h-{int(ys[5:]) - p}"
    else:
        iy, oy = str(p), str(int(float(ys)) - p)
    return {"src": animate.canvas(lw, lh), "draw": [draw(ix, iy)], "static": static, "f": f, "x": ox, "y": oy, "w": lw, "h": lh,
            "rest": [draw(x, y)] if rest is None else rest}


def design_recipe(opts, area):
    """The recipe of the design chosen for a part, when the stream draws it (overlays.py), else None."""
    got = (opts.get("designs") or {}).get(area)
    return overlays.load().get(got) if got else None


def recipe_layer(opts, area, rec, s0, s1, words, programme=None):
    """A recipe to draw over the picture, as a layer for stream.py (which compiles it with the pack's colours and the channel's logo).
    A still frame shows it at rest."""
    if opts.get("still") and s1 > s0:
        s0, s1 = -(s1 - s0) / 2, (s1 - s0) / 2
    return {"recipe": rec, "area": area, "s0": s0, "s1": s1, "words": words, "looks": (opts.get("looks") or {}).get(area) or {}}


def overlay_chain(opts, W, H, kind, texts, names, logo=None, rel=0.0, programme=None, layers=None):
    """The filters drawn over one piece, after the picture is scaled to W x H.

    kind:      programme, clip, card or slate
    names:     {"channel": ..., "station": ...}
    logo:      the channel's logo as a PNG file, for the channel_logo kind (the channel's name is drawn without one)
    rel:       for a programme, how far into it this piece starts, in seconds (a mid-programme join)
    programme: for a programme, {"duration", "start_words", "next_words", "label"}
    layers:    a list that animated things are added to (0.3.0), each a layer for stream.py to lay over the picture;
               without it, or with no animations chosen, everything is drawn as before
    Returns (filters on the picture as a list of strings, the logo input's filter or None).
    """
    chain, logo_filter = [], None
    margin = int(H * MARGINS[opts["margin"]])
    mx = int(W * MARGINS[opts["margin"]])  # the same share of the width from the side, so medium is inside the safe area
    size_h = int(H * SIZES[opts["size"]])
    alpha = opts["opacity"] / 100.0
    plate = opts["plate"]
    show = shows_on(opts, kind)
    fade_at = None
    if kind == "programme" and opts["fade_in"]:
        fade_at = max(0.0, opts["fade_in"] - rel)
    enable_dog = f"gte(t,{fade_at:.2f})" if fade_at else None

    def fitted(item, t0, t1):
        return animate.fit(animate.spec(opts, item), t0, t1) if layers is not None else None
    # The on-screen logo and the clock animate as a programme starts (or as the logo appears after the opening) and as
    # it ends, when they come and go then: not when they show always, as they never leave the picture.
    dog_f = clock_f = None
    if kind == "programme" and programme:
        end = programme["duration"] - rel
        start = fade_at if fade_at else -rel
        comes_goes = opts["when"] != "always"
        if comes_goes or fade_at:
            dog_f = fitted("logo", start, end)
            clock_f = fitted("clock", start, end)
            if dog_f and not comes_goes:  # after the opening, it stays: on only
                dog_f = {**dog_f, "out": "none", "dout": 0.0} if dog_f["din"] else None
            if clock_f and not comes_goes:
                clock_f = {**clock_f, "out": "none", "dout": 0.0} if clock_f["din"] else None
    dog_kind = opts["kind"]
    if dog_kind == "channel_logo" and not logo:
        dog_kind = "channel_name"
    # A design of During the show that the stream draws takes the place of the corner logo, the clock and the label.
    drawn_show = None
    rec = design_recipe(opts, "during_show") if (kind == "programme" and programme and layers is not None and opts["kind"] != "none") else None
    if rec:
        end = programme["duration"] - rel
        start = fade_at if fade_at else -rel
        if opts["when"] == "always" and not fade_at:
            start = -rel
        if end - start >= rec.get("min_shown", overlays.MIN_SHOWN):
            words = recipe_words(programme, names, clock=True)
            if not opts["clock"]:
                words["clock"] = ""
            lay = recipe_layer(opts, "during_show", rec, start, end, words)
            la = (opts.get("looks") or {}).get("during_show", {}).get("logo_at")
            lay["logo_at"] = la or "top_right"
            layers.append(lay)
            drawn_show = True
    if drawn_show:
        return _after_show(opts, W, H, kind, texts, programme, rel, layers, margin, mx, size_h, fitted)
    if show and dog_kind == "channel_logo":
        pad = max(4, size_h // 6) if plate else 0
        got = png_size(logo) if dog_f else None
        if dog_f and got:
            pw, ph = got
            inner_h = max(2, size_h - 2 * pad)
            inner_w = max(2, round(pw * inner_h / max(1, ph)))
            f = f"scale={inner_w}:{inner_h},format=rgba"
        else:
            dog_f = None if dog_f and not got else dog_f
            f = f"scale=-1:{size_h - 2 * pad},format=rgba"
        if plate:
            f += f",pad=iw+{2 * pad}:ih+{2 * pad}:{pad}:{pad}:color={PLATE}"
        f += f",colorchannelmixer=aa={alpha:.2f}"
        if dog_f:
            lw, lh = inner_w + 2 * pad, inner_h + 2 * pad
            f += "".join("," + x for x in animate.layer_filters(dog_f, lw, lh))
            layers.append({"logo": True, "f": dog_f})
        elif fade_at:
            f += f",fade=t=in:st={fade_at:.2f}:d=1:alpha=1"
        logo_filter = f
    elif show and dog_kind in ("channel_name", "station_name"):
        words = names["channel"] if dog_kind == "channel_name" else names["station"]
        x, y = _xy(opts["corner"], margin, mx=mx)
        if dog_f:
            path, size = texts.file(words), size_h * 0.62
            layers.append(text_layer(dog_f, size, x, y, W, H, len(words), plate,
                                     lambda ix, iy: _text(path, size, ix, iy, plate=plate, alpha=alpha)))
        else:
            chain.append(_text(texts.file(words), size_h * 0.62, x, y, plate=plate, enable=enable_dog, alpha=alpha))
    # The clock and the label sit beside the DOG, away from the edge it is on.
    below = opts["corner"].startswith("top")
    step = size_h + int(H * 0.012)
    small = H * 0.034
    row = 1
    if opts["clock"] and (show or opts["kind"] == "none"):
        x, _ = _xy(opts["corner"], margin, mx=mx)
        y = f"{margin + step}" if below else f"h-th-{margin + step}"
        if clock_f:
            layers.append(text_layer(clock_f, small, x, y, W, H, 5, plate, lambda ix, iy: _clock(small, ix, iy, plate, alpha), static=False))
        else:
            chain.append(_clock(small, x, y, plate, alpha))
        row += 1
    if kind == "programme" and opts["label"] != "none" and programme and programme.get("label"):
        until = 120 - rel
        if until > 0:
            x, _ = _xy(opts["corner"], margin, mx=mx)
            off = margin + step + (int(small * 1.8) if row > 1 else 0)
            y = f"{off}" if below else f"h-th-{off}"
            lf = fitted("label", -rel, min(120.0, programme["duration"]) - rel)
            if lf:
                path = texts.file(programme["label"])
                layers.append(text_layer(lf, small, x, y, W, H, len(programme["label"]), True,
                                         lambda ix, iy: _text(path, small, ix, iy, plate=True)))
            else:
                chain.append(_text(texts.file(programme["label"]), small, x, y, plate=True, enable=f"lt(t,{until:.2f})"))
    _straps(opts, W, H, kind, texts, programme, rel, layers, chain, margin, mx, fitted)
    return chain, logo_filter


def _straps(opts, W, H, kind, texts, programme, rel, layers, chain, margin, mx, fitted):
    """The strap with the programme's name at its start and the Up next strap at its end: a design the stream draws takes the place of
    each; otherwise the plain strap, with its plain movement."""
    # Straps: the programme's name for its first seconds, and Up next during the end credits.
    if kind == "programme" and programme:
        strap_corner = "bottom_right" if opts["corner"] == "bottom_left" else "bottom_left"
        x, y = _xy(strap_corner, margin, mx=mx)
        size = H * 0.042

        def strap(words, t0, t1, enable):
            sf = fitted("straps", t0, t1)
            if sf:
                path = texts.file(words)
                layers.append(text_layer(sf, size, x, y, W, H, len(words), True, lambda ix, iy: _text(path, size, ix, iy, plate=True)))
            else:
                chain.append(_text(texts.file(words), size, x, y, plate=True, enable=enable))
        names = {"channel": programme.get("channel") or ""}
        rec_s, rec_n = design_recipe(opts, "start_bar"), design_recipe(opts, "up_next")
        if opts["strap_start"] and programme.get("start_words") and rel < 8 and rec_s and layers is not None:
            end = min(8.0, programme["duration"]) - rel
            if end - (-rel) >= rec_s.get("min_shown", overlays.MIN_SHOWN):
                layers.append(recipe_layer(opts, "start_bar", rec_s, -rel, end, recipe_words(programme, names)))
        elif opts["strap_start"] and programme.get("start_words") and rel < 8:
            strap(programme["start_words"], -rel, min(8.0, programme["duration"]) - rel, f"lt(t,{8 - rel:.2f})")
        if opts["strap_end"] and programme.get("next_words") and rec_n and layers is not None:
            s = programme["duration"] - opts["strap_seconds"] - rel
            e = programme["duration"] - 1 - rel
            if e - s >= rec_n.get("min_shown", overlays.MIN_SHOWN):
                layers.append(recipe_layer(opts, "up_next", rec_n, s, e, recipe_words(programme, names)))
        elif opts["strap_end"] and programme.get("next_words"):
            s = programme["duration"] - opts["strap_seconds"] - rel
            e = programme["duration"] - 1 - rel
            if e > 0:
                strap(programme["next_words"], s, e, f"between(t,{max(0.0, s):.2f},{e:.2f})")


def recipe_words(programme, names, clock=False):
    """The placeholders of a recipe: the programme's title and episode, the clock, the label and what comes next."""
    nxt = programme.get("next") or {}
    later = programme.get("later") or {}
    lang = programme.get("lang") or "en"
    return {"title": programme.get("title") or "", "episode": programme.get("episode") or "", "clock": "clock" if clock else "",
            "label": programme.get("label") or "", "next": nxt.get("title") or "", "nexttime": time.strftime("%H:%M", time.localtime(nxt["start"])) if nxt.get("start") else "",
            "later": later.get("title") or "", "latertime": time.strftime("%H:%M", time.localtime(later["start"])) if later.get("start") else "",
            "name": names.get("channel") or "TV"}


def _after_show(opts, W, H, kind, texts, programme, rel, layers, margin, mx, size_h, fitted):
    """With a drawn design for During the show the straps still apply: this is the rest of overlay_chain for them."""
    chain = []
    _straps(opts, W, H, kind, texts, programme, rel, layers, chain, margin, mx, fitted)
    return chain, None


def logo_position(opts, W, H):
    margin = int(H * MARGINS[opts["margin"]])
    mx = int(W * MARGINS[opts["margin"]])
    x = f"W-w-{mx}" if opts["corner"].endswith("right") else f"{mx}"
    y = f"{margin}" if opts["corner"].startswith("top") else f"H-h-{margin}"
    return x, y


# A third of the brightness, as colorchannelmixer rr=gg=bb=0.33 gives, for YUV (limited range): the same sum.
DARKEN_YUV = "lutyuv=y='16+(val-16)*0.33':u='128+(val-128)*0.33':v='128+(val-128)*0.33'"


def card_chain(W, H, texts, card, colour="0x1f5f99", layers=None, f=None):
    """A Coming up next or Later card: the programme's picture darkened, its title, when it is shown and a short
    synopsis. card: {"kicker", "title", "episode", "when", "plot", "footer"}.
    With an animation `f` (animate.fit) and a list of layers, the words and the bar go on a layer of their own that
    animates over the darkened picture, and only the darkening is returned."""
    left = int(W * 0.08)
    out = [f"colorchannelmixer=rr=0.33:gg=0.33:bb=0.33",
           f"drawbox=x={left}:y={int(H * 0.2)}:w={int(H * 0.012)}:h={int(H * 0.06)}:color={colour}:t=fill"]
    y = int(H * 0.2)
    pad = int(H * 0.03)

    def line(words, size, colour="white"):
        nonlocal y
        out.append(_text(texts.file(words), size, left + pad, y, colour=colour))
        y += int(size * 1.35)

    line(card["kicker"], H * 0.05)
    y += int(H * 0.02)
    line(card["title"], H * 0.08)
    if card.get("episode"):
        line(card["episode"], H * 0.045)
    line(card["when"], H * 0.045)
    y += int(H * 0.02)
    for wrapped in textwrap.wrap(card.get("plot") or "", 64)[:3]:
        line(wrapped, H * 0.036)
    if card.get("footer"):
        out.append(_text(texts.file(card["footer"]), H * 0.032, left + pad, f"h-th-{int(H * 0.08)}"))
    if f and layers is not None:
        # replace=1: on a transparent layer the bar is solid, not mixed with the nothing under it
        layers.append({"src": animate.canvas(W, H), "draw": [out[1] + ":replace=1"] + out[2:], "rest": out[1:], "static": True, "f": f,
                       "x": 0, "y": 0, "w": W, "h": H})
        # The same darkening worked out in YUV: in RGB the picture is converted for every frame, and so is the layer,
        # which measured a quarter more processor; in YUV the whole card costs less than a card did before.
        return [DARKEN_YUV]
    return out


def slate_chain(W, H, texts, words):
    return [_text(texts.file(words), H * 0.06, "(w-tw)/2", "(h-th)/2")]


HOLDING_WORDS = {"countdown": "A countdown to the next programme", "back_soon": "Back soon", "none": "No words"}


def countdown_text(seconds, lang="en"):
    """The words of a countdown for drawtext with expansion: "Next programme in 4:32", counting down from `seconds`
    as the piece plays (t is the time into this FFmpeg run), rounded up, so it reads 0:01 in its last second."""
    left = f"max(0,{float(seconds):.3f}-t)"
    return said_in.word("next_in", lang) + f"%{{eif:trunc(({left}+0.999)/60):d}}:%{{eif:mod(trunc({left}+0.999),60):d:2}}"


def holding_chain(W, H, texts, words, next_title="", seconds=0.0, layers=None, f=None, lang="en"):
    """The words on a holding slide, low in the middle on a plate so they read on any picture: Back soon, or a
    countdown to the next programme with its name under it. words: countdown, back_soon or none.
    With an animation `f` (animate.fit) and a list of layers, the words go on a layer of their own that animates."""
    if words not in ("countdown", "back_soon"):
        return []
    size = H * 0.06
    y = int(H * 0.72)
    if f and layers is not None:
        drawn = holding_chain(W, H, texts, words, next_title, seconds, lang=lang)
        p = _pad_for(size, True)
        lh = (int(size * 1.9 + H * 0.042 * 1.5) + 2 * p) // 2 * 2 if words == "countdown" and next_title else (int(size * 1.5) + 2 * p) // 2 * 2
        back, ahead = said_in.word("back_soon", lang), said_in.word("next_in", lang) + "00:00"
        longest = max(len(ahead) if words == "countdown" else len(back), int(len(next_title[:60]) * 0.042 / 0.06))
        lw = min(int(W), int(longest * size * 0.7) + 2 * p) // 2 * 2
        moved = [d.replace(f":y={y}:", f":y={p}:").replace(f":y={int(y + size * 1.9)}:", f":y={p + int(size * 1.9)}:") for d in drawn]
        layers.append({"src": animate.canvas(lw, lh), "draw": moved, "rest": drawn, "static": words == "back_soon", "f": f,
                       "x": "(W-w)/2", "y": str(y - p), "w": lw, "h": lh})
        return []
    if words == "back_soon":
        return [_text(texts.file(said_in.word("back_soon", lang)), size, "(w-tw)/2", y, plate=True)]
    parts = [f"fontfile={FONT}", f"textfile={texts.file(countdown_text(seconds, lang))}", "expansion=normal", f"fontsize={int(size)}",
             "fontcolor=white@1.00", "x=(w-tw)/2", f"y={y}", f"borderw={max(1, int(size / 16))}", f"bordercolor={OUTLINE}",
             "box=1", f"boxcolor={PLATE}", f"boxborderw={max(4, int(size / 3))}"]
    out = ["drawtext=" + ":".join(parts)]
    if next_title:
        out.append(_text(texts.file(next_title[:60]), H * 0.042, "(w-tw)/2", int(y + size * 1.9), plate=True))
    return out


# Broadcast packs: words drawn into the boxes pack.json gives ---------------------------------------------------------
CHAR_WIDTH = 0.56  # Atkinson Hyperlegible Next's average letter, as a share of its size (measured on mixed-case titles)
LINE_GAP = 1.22


def fit_lines(words, box_w, box_h, lines):
    """The largest size the words fit a box at, on up to `lines` lines: (size, [line, ...]). A short title fills the
    box on one line; a long one takes more lines, smaller. Words that cannot fit at the smallest size are cut, with
    an ellipsis."""
    words = " ".join(str(words or "").split())

    def size_for(n):
        return max(12.0, 0.85 * box_h / (n * LINE_GAP - (LINE_GAP - 1)))  # a little room for the tails of g, p and y

    one = min(size_for(1), box_w / max(1, len(words) * CHAR_WIDTH))  # on one line, as large as its width allows
    if words and (one >= size_for(2) or (lines == 1 and one >= size_for(1) * 0.45)):
        return one, [words]
    for n in range(1, max(1, lines) + 1):
        size = size_for(n)
        got = textwrap.wrap(words, max(4, int(box_w / (size * CHAR_WIDTH)))) or [""]
        if len(got) <= n:
            return size, got
    size = size_for(lines)
    floor = max(12.0, size * 0.45)
    while True:
        per = max(4, int(box_w / (size * CHAR_WIDTH)))
        got = textwrap.wrap(words, per) or [""]
        if len(got) <= lines or size <= floor:
            break
        size *= 0.92
    if len(got) > lines:
        got = got[:lines]
        got[-1] = got[-1][: max(1, per - 1)].rstrip() + "\u2026"
    return size, got


def box_text(texts, words, style, sx=1.0, sy=1.0):
    """Drawtext filters for one field: style {"box": [x0, y0, x1, y1] in 1920 by 1080, "colour", "align", "lines"};
    sx and sy scale the box to the picture's size."""
    x0, y0, x1, y1 = style["box"]
    x0, x1, y0, y1 = x0 * sx, x1 * sx, y0 * sy, y1 * sy
    size, got = fit_lines(words, x1 - x0, y1 - y0, int(style.get("lines") or 1))
    colour = "0x" + str(style.get("colour") or "#FFFFFF").lstrip("#")
    out = []
    for i, line in enumerate(got):
        if not line:
            continue
        x = {"centre": f"{int(x0)}+({int(x1 - x0)}-tw)/2", "right": f"{int(x1)}-tw"}.get(style.get("align"), f"{int(x0)}")
        out.append(_text(texts.file(line), size, x, int(y0 + i * size * LINE_GAP), colour=colour))
    return out


def day_time_words(t, lang="en"):
    """The day and time in words that stay true all week: "Sunday at 21:00". For promos, made days before they play."""
    return said_in.day_time(t, lang)
