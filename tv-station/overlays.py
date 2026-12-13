"""Design recipes (0.27.0, phase 6 of DASH-699): how a design of the Start bar, During the show and Up next parts is drawn on air.

A recipe is a small JSON file in recipes/ (one per design, 90 in all): layers (box, text, mark, back, picture) with a place on a
1920 by 1080 canvas and tweens of seven properties (x, y, opacity, scaleX, scaleY, clipL, clipR). It holds no colour, no font and no
logo: colours are names the broadcast pack and the channel fill in, words are placeholders, and the mark is the channel's own logo.

`compile` turns one recipe into FFmpeg filter stages for the live filtergraph. Each layer is drawn once, as a small transparent
picture, held, and laid over the programme only for the time it moves or is shown: while it moves, an overlay position expression of
t, a transparency and wipe expression (geq, small layers only while they move) and a scale; while it rests, a plain overlay.
Nothing here runs unless a design with a recipe is chosen for that part.

`check` holds a recipe to the rules (at most 6 layers, only the seven properties, tweens that do not overlap or jump, no flashing)
and `contrast_problems` measures the ratio of every word to what it sits on, over the lightest and the darkest programme picture.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 25
PROPS = ("x", "y", "opacity", "scaleX", "scaleY", "clipL", "clipR")
KINDS = ("box", "text", "mark", "back", "picture")
EASES = ("out", "inout", "linear")
AREAS = ("start_bar", "during_show", "up_next", "trailer_card", "waiting", "station_ident", "break_bumper")
FULL = ("station_ident", "break_bumper")  # parts with no programme picture: a flat colour is drawn on, and the recipe starts with a full-frame back box
MAX_LAYERS = 6
MIN_SHOWN = 4.0  # the least a recipe may ask for; a recipe with longer tweens says so in min_shown and is not used on a shorter showing
WORDS = ("title", "episode", "clock", "label", "next", "nexttime", "later", "latertime", "heading", "when", "countdown", "backsoon", "name")
DEFAULTS = {"x": 0.0, "y": 0.0, "opacity": 1.0, "scaleX": 1.0, "scaleY": 1.0, "clipL": 0.0, "clipR": 0.0}
CONTRAST_MIN = 4.5
HOLD = f"trim=end_frame=1,loop=loop=-1:size=1:start=0,setpts=N/{FPS}/TB"

# The colour names a recipe may use, and what they are before the pack's accent is put in.
BASE_KIT = {"ink": ("#FFFFFF", 1.0), "panel": ("#0C101C", 0.9), "panel2": ("#0C101C", 0.78), "back": ("#0C101C", 1.0),
            "light": ("#F4F1E8", 0.96), "onLight": ("#11151F", 1.0), "scrim": ("#080A12", 0.92), "sheen": ("#FFFFFF", 0.2)}
SCRIM_STOPS = ((0.0, 0.92), (0.55, 0.8), (1.0, 0.0))  # alpha from the bottom of the scrim upwards

_cache = {}


# ----------------------------------------------------------------------------------------------------------------- loading
def load():
    """Every recipe, by design id (read once)."""
    if "all" not in _cache:
        out = {}
        folder = os.path.join(HERE, "recipes")
        if os.path.isdir(folder):
            for n in sorted(os.listdir(folder)):
                if n.endswith(".json"):
                    with open(os.path.join(folder, n), encoding="utf-8") as fh:
                        r = json.load(fh)
                    out[r["id"]] = r
        _cache["all"] = out
    return _cache["all"]


def real_ids():
    return frozenset(load())


# ------------------------------------------------------------------------------------------------------------------ colours
def _rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _lum(h):
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in _rgb(h)]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _hex(c):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in c)


def _mix(a, b, t):
    ca, cb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ca, cb)))


def kit(accent="#FFC83D"):
    """The colours a recipe uses, from the channel's accent: the accent is lightened until it reads on the dark panel (4.5 to 1), and
    the words on it are black or white, whichever reads best."""
    accent = accent.upper() if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(accent or "")) else "#FFC83D"
    on_panel = _mix(BASE_KIT["panel"][0], "#FFFFFF", 1 - BASE_KIT["panel"][1])  # the panel over the lightest picture
    a = accent
    for _ in range(20):
        if ratio(a, on_panel) >= CONTRAST_MIN:
            break
        a = _mix(a, "#FFFFFF", 0.1)
    ink = "#000000" if ratio("#000000", a) >= ratio("#FFFFFF", a) else "#FFFFFF"
    k = dict(BASE_KIT)
    k["accent"] = (a, 1.0)
    k["onAccent"] = (ink, 1.0)
    k["muted"] = ("#C9D2E4", 1.0)
    return k


def paint(k, name):
    """(#RRGGBB, alpha) for a colour name or a #RRGGBB."""
    if name in k:
        return k[name]
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(name or "")):
        return name.upper(), 1.0
    return None


# -------------------------------------------------------------------------------------------------------------------- checks
def _tweens(layer):
    return layer.get("anim") or []


def _at(a, shown):
    return a["at"] if a["at"] >= 0 else shown + a["at"]


def check(r):
    """Problems with a recipe, in plain words; an empty list means it is allowed."""
    bad = []
    if r.get("area") not in AREAS:
        bad.append("its part is not one of the seven")
    layers = r.get("layers") or []
    if r.get("area") in FULL:
        first = layers[0] if layers else {}
        if not (first.get("kind") == "box" and first.get("fill") == "back" and first.get("rect") == [0, 0, 1920, 1080]):
            bad.append("it must start with a back box that covers the whole frame (the part has no programme picture)")
    if not 1 <= len(layers) <= MAX_LAYERS:
        bad.append(f"it has {len(layers)} layers; the most is {MAX_LAYERS}")
    ms = r.get("min_shown", MIN_SHOWN)
    if not isinstance(r.get("shown"), (int, float)) or r["shown"] < MIN_SHOWN or ms < MIN_SHOWN:
        bad.append("it is not shown long enough")
    if sum(1 for ly in layers if ly.get("kind") == "picture") > 1:
        bad.append("only one layer may be the programme picture")
    for ly in layers:
        n = ly.get("id", "?")
        if ly.get("kind") not in KINDS:
            bad.append(f"layer {n} is not a kind that can be drawn")
        rect = ly.get("rect")
        if not (isinstance(rect, list) and len(rect) == 4 and all(isinstance(v, (int, float)) for v in rect)):
            bad.append(f"layer {n} has no place")
        for a in _tweens(ly):
            if a.get("prop") not in PROPS:
                bad.append(f"layer {n} moves {a.get('prop')}, which a recipe may not")
            if a.get("ease", "out") not in EASES:
                bad.append(f"layer {n} has an easing that is not allowed")
            if not (isinstance(a.get("dur"), (int, float)) and a["dur"] > 0):
                bad.append(f"layer {n} has a tween with no length")
        # No overlap or jump between the tweens of one property, whatever the length of the showing (checked at the shortest).
        for prop in PROPS:
            tw = sorted((a for a in _tweens(ly) if a.get("prop") == prop), key=lambda a: _at(a, ms))
            for p, q in zip(tw, tw[1:]):
                if _at(p, ms) + p["dur"] > _at(q, ms) + 1e-9:
                    bad.append(f"layer {n}: two tweens of {prop} overlap when shown for {ms:g} seconds")
                elif abs(p["to"] - q["from"]) > 1e-9:
                    bad.append(f"layer {n}: {prop} jumps between two tweens")
            for a in tw:
                if _at(a, ms) < -1e-9 or _at(a, ms) + a["dur"] > ms + 1e-9:
                    bad.append(f"layer {n}: a tween of {prop} is outside the showing")
        bad += _flash(n, ly)
    return bad


def _flash(n, ly):
    """Opacity may not swing by half or more in the other direction more than three times in any second (the same bar as the
    flash guard for video)."""
    swings = []
    for a in _tweens(ly):
        if a.get("prop") == "opacity" and abs(a["to"] - a["from"]) >= 0.5:
            swings.append((a["at"] if a["at"] >= 0 else 1e3 + a["at"], 1 if a["to"] > a["from"] else -1))
    swings.sort()
    for i, (t, d) in enumerate(swings):
        within = [s for s in swings[i:] if s[0] - t < 1.0]
        flips = sum(1 for p, q in zip(within, within[1:]) if p[1] != q[1])
        if flips >= 3:
            return [f"layer {n} flashes more than three times in a second"]
    return []


def _alpha_at(stops, f):
    for (f0, a0), (f1, a1) in zip(stops, stops[1:]):
        if f0 <= f <= f1:
            return a0 + (a1 - a0) * (f - f0) / (f1 - f0)
    return stops[-1][1]


def contrast_problems(r, k=None):
    """Words must read on what they sit on, whatever the programme picture is: for every text (and box with words) find what is
    under it (the boxes before it in the recipe that cover its place, the scrim over its rows) and measure it over a white
    picture and a black one. A text on nothing at all fails. Returns problems, and the lowest ratio found."""
    k = k or kit()
    bad, worst = [], 99.0
    layers = r.get("layers") or []
    for i, ly in enumerate(layers):
        if not (ly.get("kind") == "text" or ly.get("text")):
            continue
        ink = paint(k, ly.get("ink") or ("onLight" if ly.get("fill") == "light" else "ink"))
        if ly.get("kind") == "text" and ly.get("ink") is None:
            # Words with no colour of their own are white, or dark on a light panel.
            under = [b for b in layers[:i] if b.get("kind") == "box" and _covers(b["rect"], ly["rect"])]
            ink = paint(k, "onLight") if under and under[-1].get("fill") == "light" else paint(k, "ink")
        if ly.get("kind") != "text" and ly.get("ink") is None:
            ink = paint(k, "onLight" if ly.get("fill") == "light" else "ink")
        stack = [b for b in layers[:i] if b.get("kind") == "box" and _covers(b["rect"], ly["rect"], loose=True)]  # bottom first
        if ly.get("kind") != "text":
            stack.append(ly)
        if not stack:
            bad.append(f"{r['id']}: the words of layer {ly.get('id')} sit on nothing")
            continue
        x, y, w, h = ly["rect"]
        for pic in ("#FFFFFF", "#000000"):
            bg = pic
            for b in stack:
                got = paint(k, b.get("fill"))
                if not got:
                    continue
                col, al = got
                if b.get("fill") == "scrim":
                    # The scrim is darkest at its bottom: take the lightest row the words cover.
                    bx, by, bw, bh = b["rect"]
                    lo = min(_alpha_at(SCRIM_STOPS, (by + bh - yy) / bh) for yy in (y + 4, y + h - 4))
                    al = lo
                bg = _mix(bg, col, al)
            r_ = ratio(ink[0], bg)
            worst = min(worst, r_)
            if r_ < CONTRAST_MIN:
                bad.append(f"{r['id']}: the words of layer {ly.get('id')} reach {r_:.1f} to 1 over a {'white' if pic == '#FFFFFF' else 'black'} picture; the least is {CONTRAST_MIN}")
    return bad, round(worst, 1)


def _covers(outer, inner, loose=False):
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    if loose:  # most of the words' place is inside it
        w = max(0, min(ox + ow, ix + iw) - max(ox, ix))
        h = max(0, min(oy + oh, iy + ih) - max(oy, iy))
        return w * h >= 0.6 * iw * ih
    return ox - 1 <= ix and oy - 1 <= iy and ix + iw <= ox + ow + 1 and iy + ih <= oy + oh + 1


# ------------------------------------------------------------------------------------------------------------ the tweens
def _n(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _ease(name, p):
    if name == "linear":
        return p
    if name == "inout":
        return f"if(lt({p},0.5),4*pow({p},3),1-pow(-2*({p})+2,3)/2)"
    return f"(1-pow(1-({p}),3))"


def _ease_py(name, p):
    if name == "linear":
        return p
    if name == "inout":
        return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2
    return 1 - (1 - p) ** 3


def value_at(layer, prop, tau, shown):
    """The value of a property at recipe time tau (seconds from the start), as the browser mock-ups and the stream both work it out."""
    tw = sorted((a for a in _tweens(layer) if a["prop"] == prop), key=lambda a: _at(a, shown))
    v = tw[0]["from"] if tw else DEFAULTS[prop]
    for a in tw:
        at = _at(a, shown)
        if tau >= at + a["dur"]:
            v = a["to"]
        elif tau > at:
            v = a["from"] + (a["to"] - a["from"]) * _ease_py(a.get("ease", "out"), (tau - at) / a["dur"])
    return v


def expr(layer, prop, s0, shown, mul=1.0, var="t"):
    """The property as an FFmpeg expression of t (piece time), where the part starts at s0: a number when it never changes."""
    tw = sorted((a for a in _tweens(layer) if a["prop"] == prop), key=lambda a: _at(a, shown))
    if not tw:
        return _n(DEFAULTS[prop] * mul)
    parts = [_n(tw[0]["from"] * mul)]
    for a in tw:
        p = f"clip(({var}-{_n(s0 + _at(a, shown))})/{_n(a['dur'])},0,1)"
        parts.append(f"+({_n((a['to'] - a['from']) * mul)})*{_ease(a.get('ease', 'out'), p)}")
    return "(" + "".join(parts) + ")"


def _windows(layer, shown, props=PROPS):
    """The times (recipe seconds) during which a property is changing."""
    return sorted((_at(a, shown), _at(a, shown) + a["dur"]) for a in _tweens(layer) if a["prop"] in props)


def _merge(ws):
    out = []
    for a, b in ws:
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def segments(layer, shown):
    """[(start, end, moving)] covering 0 to shown for one layer: the stretches where it moves and where it stands still."""
    mv = _merge(_windows(layer, shown))
    out, cur = [], 0.0
    for a, b in mv:
        if a > cur + 1e-6:
            out.append((cur, a, False))
        out.append((a, b, True))
        cur = b
    if cur < shown - 1e-6:
        out.append((cur, shown, False))
    return out


# -------------------------------------------------------------------------------------------------------------- compiling
def _even(v):
    return max(2, int(round(v)) // 2 * 2)


def _origin(layer):
    o = str(layer.get("origin") or "50% 50%").replace("%", "").split()
    try:
        return float(o[0]) / 100, float(o[1]) / 100
    except (IndexError, ValueError):
        return 0.5, 0.5


def _tt(a, b):
    return f"trim=start={_n(max(0.0, a))}:end={_n(b)}"


def _scrim_alpha(h):
    """geq alpha expression for the scrim: darkest at the bottom, from SCRIM_STOPS."""
    f = f"((H-Y)/{h})"
    (f0, a0), (f1, a1), (f2, a2) = SCRIM_STOPS
    return (f"255*if(lt({f},{f1}),{a0}+({a1}-{a0})*{f}/{f1},{a1}+({a2}-{a1})*({f}-{f1})/({f2}-{f1}))")


def _rounded(w, h, r):
    """geq alpha for rounded corners of radius r on a w by h layer."""
    return (f"255*if(lt(abs(X-{w / 2}),{w / 2 - r}),1,if(lt(abs(Y-{h / 2}),{h / 2 - r}),1,"
            f"lte(hypot(abs(X-{w / 2})-({w / 2 - r}),abs(Y-{h / 2})-({h / 2 - r})),{r})))")


def _text_filter(ly, words, texts, font, W, H, size_fit, dy=None, clock=False):
    """The drawtext filter for a layer's words, or None."""
    sc = H / 1080
    raw = ly.get("text")
    if raw is None and ly.get("kind") == "text":
        return None
    if raw is None:
        return None
    x, y, w, h = ly["rect"]
    size = max(8, int(round(ly.get("size", 40) * sc)))
    pad = int(round(ly.get("padX", 0) * sc))
    parts = [f"fontfile={font}"]
    if "{countdown}" in raw:
        if not words.get("countdown"):
            return None
        parts.append(f"textfile={texts.file(words['countdown'])}")
        parts.append("expansion=normal")
        n = 24
    elif "{clock}" in raw:
        parts.append(r"text='%{localtime\:%H\\\:%M}'")
        n = 5
    else:
        said = re.sub(r"\{(\w+)\}", lambda m: str(words.get(m.group(1)) or ""), raw)
        said = re.sub(r"\s+", " ", said).strip()
        if not said:
            return None
        parts.append(f"textfile={texts.file(said)}")
        parts.append("expansion=none")
        n = len(said)
    avail = max(8, int(round(w * sc)) - 2 * pad)
    est = 0.55 * size * n
    if est > avail:  # shrink to fit, to 55 percent; the words are cut to 40 characters before they get here
        size = max(8, int(size * max(0.55, avail / est)))
    k = size_fit
    ink = paint(k, ly.get("ink") or ("onLight" if ly.get("fill") == "light" else "ink")) or ("#FFFFFF", 1.0)
    align = ly.get("align", "left")
    xx = {"left": str(pad), "center": "(w-tw)/2", "right": f"w-tw-{pad}"}.get(align, str(pad))
    yy = "(h-th)/2" + (f"+({dy})" if dy else "")
    parts += [f"fontsize={size}", f"fontcolor=0x{ink[0][1:]}", f"x={xx}", f"y='{yy}'"]
    if ly.get("weight", 600) >= 700 and ly.get("size", 40) >= 44:  # a heavier look from the one face: a thin outline of the same colour
        parts += [f"borderw={max(1, size // 40)}", f"bordercolor=0x{ink[0][1:]}"]
    return "drawtext=" + ":".join(parts)


class Compiled:
    def __init__(self):
        self.pre = ""        # the squeeze of the programme, if the recipe has one: stages to add straight after the picture
        self.stages = []     # each begins with a label that closes the stage before and ends with an unlabelled overlay
        self.needs_logo = False


def mirror(layer, flip_x, flip_y, W=1920, H=1080):
    """A copy of a layer for another corner: its place and its slides turned about the middle of the canvas."""
    ly = json.loads(json.dumps(layer))
    x, y, w, h = ly["rect"]
    if flip_x:
        ly["rect"][0] = W - x - w
        for a in ly.get("anim") or []:
            if a["prop"] == "x":
                a["from"], a["to"] = -a["from"], -a["to"]
            if a["prop"] == "clipL":
                a["prop"] = "clipR"
            elif a["prop"] == "clipR":
                a["prop"] = "clipL"
        if ly.get("origin"):
            ox, oy = _origin(ly)
            ly["origin"] = f"{(1 - ox) * 100:g}% {oy * 100:g}%"
    if flip_y:
        ly["rect"][1] = H - y - h
        for a in ly.get("anim") or []:
            if a["prop"] == "y":
                a["from"], a["to"] = -a["from"], -a["to"]
        if ly.get("origin"):
            ox, oy = _origin(ly)
            ly["origin"] = f"{ox * 100:g}% {(1 - oy) * 100:g}%"
    return ly


def compile(r, *, W, H, s0, s1, words, k, texts, font, logo_index=None, tag="r", looks=None, logo_at="top_right"):
    """The filter stages that draw recipe `r` over a piece of W by H: it is shown from s0 to s1, in seconds of the piece (s0 may be
    before 0 when the piece joins part way, and then what has already happened is left out). `words` holds the placeholders;
    `k` is kit(); `texts` has .file(words); logo_index is the input number of the channel's logo (a looped picture) or None."""
    out = Compiled()
    shown = max(0.5, s1 - s0)
    sx, sy = W / 1920, H / 1080
    looks = looks or {}
    layers = r["layers"]
    if r["area"] == "during_show":  # the logo corner chosen for the part
        fx, fy = logo_at.endswith("left"), logo_at.startswith("bottom")
        if fx or fy:
            layers = [mirror(ly, fx, fy) for ly in layers]
        if logo_at == "top_centre":  # the whole group moves to the middle of the top edge
            layers = [dict(ly, rect=[ly["rect"][0] - 844] + list(ly["rect"][1:])) for ly in layers]
    n = 0
    picture = next((ly for ly in layers if ly["kind"] == "picture"), None)
    back = next((ly for ly in layers if ly["kind"] == "back"), None) if picture else None
    if picture:
        out.pre = _squeeze(picture, back, W, H, s0, shown, k, f"{tag}p")
    for ly in layers:
        if ly["kind"] in ("picture",) or (ly["kind"] == "back" and picture):
            continue
        needs = ly.get("needs") or []
        if any(not words.get(w) for w in needs):
            continue
        if ly.get("withLogo") and logo_index is None:  # the name under the logo is not drawn when there is no logo (the mark is the name then)
            continue
        if ly["kind"] == "mark" and (looks.get("logo") is False):
            continue
        if ly["kind"] == "text" and ly.get("text") in ("{title}",) and looks.get("title") is False:
            continue
        if ly["kind"] == "text" and ly.get("text") in ("{episode}",) and looks.get("last") is False:
            continue
        n += 1
        out.stages += _layer(ly, W, H, sx, sy, s0, shown, words, k, texts, font, logo_index, f"{tag}{n}", out)
    return out


def _squeeze(picture, back, W, H, s0, shown, k, tag):
    """The programme squeezed to a corner while the panel shows: from the first move of the picture's layer to the end of the part."""
    ws = _windows(picture, shown)
    if not ws:
        return ""
    a, b = s0 + ws[0][0], s0 + shown
    col = paint(k, back["fill"]) if back else ("#0C101C", 1.0)
    sxe, sye = expr(picture, "scaleX", s0, shown), expr(picture, "scaleY", s0, shown)
    xe, ye = expr(picture, "x", s0, shown, W / 1920), expr(picture, "y", s0, shown, H / 1080)
    return (f"[{tag}a];[{tag}a]split[{tag}m][{tag}n];color=c=0x{col[0][1:]}:s={W}x{H}:r={FPS},format=yuv420p[{tag}bg];"
            f"[{tag}n]scale=w='max(2,trunc({W}*{sxe}/2)*2)':h='max(2,trunc({H}*{sye}/2)*2)':eval=frame[{tag}s];"
            f"[{tag}bg][{tag}s]overlay=x='{xe}':y='{ye}':eof_action=pass:shortest=0[{tag}t];"
            f"[{tag}m][{tag}t]overlay=eof_action=pass:enable='between(t,{_n(max(0.0, a))},{_n(b)})'")


def _canvas(ly, w, h, k):
    """The first filters of a layer: its fill at its size."""
    fill = paint(k, ly.get("fill")) if ly["kind"] in ("box", "mark") else None
    if ly["kind"] == "box" and ly.get("fill") == "scrim":
        return [f"color=c=0x{BASE_KIT['scrim'][0][1:]}@1:s={w}x{h}:r={FPS},format=yuva420p",
                f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='{_scrim_alpha(h)}'"], True
    if fill:
        col, al = fill
        steps = [f"color=c=0x{col[0 + 1:]}@{al:.2f}:s={w}x{h}:r={FPS},format=yuva420p"]
        if ly.get("fill") in ("panel", "panel2", "light"):
            steps.append("drawbox=x=0:y=0:w=iw:h=ih:color=white@0.16:t=2")
        if ly.get("radius"):
            steps.append(f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)/255*({_rounded(w, h, ly['radius'])})'")
        return steps, True
    return [f"color=c=black@0:s={w}x{h}:r={FPS},format=yuva420p"], False


def _alpha_expr(ly, s0, shown, moving, opa, cl, cr, lw):
    """The geq expression for a layer's transparency and wipe, or None when it is plain."""
    parts = []
    tw = {a["prop"] for a in _tweens(ly)}
    if moving and "opacity" in tw:
        parts.append(expr(ly, "opacity", s0, shown, var="T"))
    elif opa < 0.999:
        parts.append(_n(opa))
    lo = expr(ly, "clipL", s0, shown, var="T") if moving else _n(cl)
    hi = expr(ly, "clipR", s0, shown, var="T") if moving else _n(cr)
    if lo != "0" or hi != "0":
        parts.append(f"between(X,({lo})*{lw},(1-({hi}))*{lw})")
    return "*".join(parts) if parts else None


def _geq(e):
    return f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)*({e})'"


def _scale_filter(ly, s0, shown, moving, scx, scy, lw, lh):
    tw = {a["prop"] for a in _tweens(ly)}
    if not (moving and tw & {"scaleX", "scaleY"}) and abs(scx - 1) < 1e-6 and abs(scy - 1) < 1e-6:
        return None
    sxe = expr(ly, "scaleX", s0, shown) if moving else _n(scx)
    sye = expr(ly, "scaleY", s0, shown) if moving else _n(scy)
    return f"scale=w='max(2,trunc({lw}*{sxe}/2)*2)':h='max(2,trunc({lh}*{sye}/2)*2)':eval=frame:flags=neighbor"


def _layer(ly, W, H, sx, sy, s0, shown, words, k, texts, font, logo_index, tag, out):
    x, y, w, h = ly["rect"]
    lw, lh = max(4, _even(w * sx)), max(4, _even(h * sy))  # thinner than 4 pixels, the colour planes of a layer go wrong
    rx, ry = int(round(x * sx)), int(round(y * sy))
    ox, oy = _origin(ly)
    stages = []
    is_mark = ly["kind"] == "mark"
    if is_mark and logo_index is None:  # no logo file: the channel's name on the box instead
        ly = dict(ly, kind="box", text="{name}", size=max(20, int(h * 0.36)), align="center", padX=8, fill=ly.get("fill") if ly.get("fill") not in (None, "transparent") else "panel")
        is_mark = False
    elif is_mark:
        out.needs_logo = True
    dyn_text = bool(ly.get("mask")) or "{clock}" in (ly.get("text") or "") or "{countdown}" in (ly.get("text") or "")
    segs = [(0.0, shown, True)] if is_mark else segments(ly, shown)  # a logo is one stage for the whole time, on its own looped input
    for j, (a, b, moving) in enumerate(segs):
        ta, tb = s0 + a, s0 + b
        if tb <= 0:  # already over when the piece begins
            continue
        mid = (a + b) / 2
        opa = value_at(ly, "opacity", mid, shown)
        cl, cr = value_at(ly, "clipL", mid, shown), value_at(ly, "clipR", mid, shown)
        scx, scy = value_at(ly, "scaleX", mid, shown), value_at(ly, "scaleY", mid, shown)
        if not moving and (opa <= 0.001 or cl + cr >= 0.999 or min(scx, scy) <= 0.001):
            continue  # not on the picture at that time
        t = f"{tag}_{j}"
        steps, _ = _canvas(ly, lw, lh, k)
        dy = None
        if ly.get("mask"):
            dy = expr(ly, "y", s0, shown, sy) if moving else _n(value_at(ly, "y", mid, shown) * sy)
        if not is_mark and (ly.get("text") or ly["kind"] == "text"):
            draw = _text_filter(ly, dict(words), texts, font, W, H, k, dy=dy)
            if draw is None:
                continue  # no words to put there
            steps = steps + [draw]
        hold = is_mark or not dyn_text
        alpha_e = _alpha_expr(ly, s0, shown, moving, opa, cl, cr, lw) if (moving or cl or cr or opa < 0.999) else None
        # A layer that is drawn for each frame is trimmed before its words, so only the frames of this stretch are drawn.
        chain = (steps + [HOLD, _tt(ta, tb)]) if hold else ([steps[0], _tt(ta, tb)] + steps[1:])
        if alpha_e:
            chain.append(_geq(alpha_e))
        sc = _scale_filter(ly, s0, shown, moving, scx, scy, lw, lh)
        if sc:
            chain.append(sc)
        if ly.get("mask"):
            xe, ye = str(rx), str(ry)  # the words move inside their box; the box stays
        else:
            xe = f"{rx}+({expr(ly, 'x', s0, shown, sx) if moving else _n(value_at(ly, 'x', mid, shown) * sx)})"
            ye = f"{ry}+({expr(ly, 'y', s0, shown, sy) if moving else _n(value_at(ly, 'y', mid, shown) * sy)})"
        if sc:
            xe += f"+({lw}-w)*{_n(ox)}"
            ye += f"+({lh}-h)*{_n(oy)}"
        en = f"between(t,{_n(max(0.0, ta))},{_n(tb)})"
        lay = ",".join(chain)
        if is_mark:  # the logo goes in the middle of its box, as large as fits with a little room
            iw, ih = _even(lw * 0.76), _even(lh * 0.76)
            box = ",".join(steps + [HOLD, _tt(ta, tb)])
            fillc = paint(k, ly.get("fill"))
            lay = (f"[{logo_index}:v]scale={iw}:{ih}:force_original_aspect_ratio=decrease,format=yuva420p[{t}l];{box}[{t}b];"
                   f"[{t}b][{t}l]overlay=x=(W-w)/2:y=(H-h)/2:eof_action=pass:format=auto"
                   + ("," + _geq(alpha_e) if alpha_e else "") + ("," + sc if sc else ""))
        stages.append(f"[{t}x];{lay}[{t}y];[{t}x][{t}y]overlay=x='{xe}':y='{ye}':format=auto:eof_action=pass:enable='{en}'")
    return stages
