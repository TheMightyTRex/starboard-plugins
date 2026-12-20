"""Set up a channel or network (DASH-854, issue 377): the wizard that takes a person from nothing to a channel, or a network with
its channels. It grew out of Make a channel for me (DASH-843): the presets are still its first choice for what a channel shows.

The page keeps the whole draft until the last step and sends it in one go (op "setup"). This module reads that draft: each answer
is checked and turned into the ordinary settings a channel or network already has, so nothing here is new to the stream or the
schedule. app.py applies the result to the station with the existing changes (model.change, choose) and saves once; when any part
is wrong, SetupError names the step it belongs to and nothing is kept. Nothing here reads a file, Jellyfin or the clock.
"""
import breakgrid
import playback
import presets

MOST_CHANNELS_AT_ONCE = 12  # channels in one network draft
CORNERS = ("top_right", "top_left", "bottom_right", "bottom_left")

# Branding: a channel follows its network's pack or has none; a network chooses a pack the station already has.
CHANNEL_PACKS = (("", "Use the network's branding", "The pack, corner logo and colours its network has. Recommended."),
                 ("none", "No pack", "The channel's name in the corner, with no title clips or bumpers from a pack."))
NETWORK_PACKS = {"": ("No pack", "The channel's name in the corner. You can choose or upload a pack later in Broadcast packs."),
                 "example": ("The example pack", "Example TV: a full set of title clips, bumpers and overlays to start from."),
                 "station": ("The station's own pack", "The pack you made or uploaded for the station.")}

# Breaks: three choices, each a set of the channel's ordinary break settings and, where it needs one, a break grid.
_HOLDING = {"kind": "holding", "times": 1}
BREAKS = {
    "none": ("No breaks", "Programmes follow each other. Only the waiting screen fills a gap before the next one starts.",
             {"break_seconds": "0", "mid_break_seconds": "0", "trailers": "off"}, [_HOLDING], []),
    "short": ("Short breaks", "A short title clip and Coming up next between programmes, and no breaks inside them. Recommended.",
              {"break_seconds": "60", "mid_break_seconds": "0", "trailers": "off"}, [{"kind": "ident", "times": 1}, _HOLDING], []),
    "full": ("Full breaks", "Trailers, coming-up trailers, your own clips and Coming up next, between programmes and inside them.",
             {"break_seconds": "180", "mid_break_seconds": "120", "trailers": "on"}, None, None),
}

# Sound and subtitles: one rule (1.0.1), as Sound and subtitles keeps it.
SOUND = {
    "forced": ("The station's language, forced subtitles only", "Subtitles only where a programme has them for other languages. Recommended.",
               {"audio": "station", "subs": "forced", "sub_lang": "station"}),
    "none": ("The station's language, no subtitles", "The sound track in the station's language, and never subtitles.",
             {"audio": "station", "subs": "none", "sub_lang": "station"}),
    "any": ("The station's language, with subtitles", "Subtitles in the station's language whenever a programme has them.",
            {"audio": "station", "subs": "any", "sub_lang": "station"}),
}
STEPS = ("ready", "what", "network", "shows", "how", "branding", "breaks", "sound", "name", "check")


class SetupError(ValueError):
    """A part of the draft that cannot be made, in words, with the step it belongs to (and the channel, in a network)."""

    def __init__(self, words, step, index=None):
        super().__init__(words)
        self.step, self.index = step, index


def _rows(pairs):
    return [{"value": v, "label": label, "hint": hint} for v, label, hint in pairs]


def view(packs_here, networks, most_networks, colours, timing_choices, branding_fields):
    """What the wizard asks, for the page: the presets, the few choices of each step with the recommended one first, and the
    fuller settings that Show more settings adds (the studio's own fields and choices)."""
    nets = [{"id": n.id, "name": n.name} for n in networks]
    return {
        **presets.view(),
        "networks": nets, "networks_left": max(0, most_networks - len(nets)), "most_networks": most_networks,
        "channel_packs": _rows(CHANNEL_PACKS),
        "network_packs": [{"value": k, "label": v[0], "hint": v[1]} for k, v in NETWORK_PACKS.items() if not k or k in packs_here],
        "corners": [{"value": "", "label": "Where the network puts it"}, *[{"value": c, "label": c.replace("_", " ").capitalize()} for c in CORNERS],
                    {"value": "off", "label": "No corner logo"}],
        "colours": [{"value": k, "label": v} for k, v in colours.items()],
        "breaks": [{"value": k, "label": v[0], "hint": v[1], "set": v[2]} for k, v in sorted(BREAKS.items(), key=lambda kv: kv[0] != "short")],
        "sound": [{"value": k, "label": v[0], "hint": v[1], "rule": v[2]} for k, v in SOUND.items()],
        "playback": playback.choices(), "timing": timing_choices, "branding_fields": branding_fields,
        "most_channels": MOST_CHANNELS_AT_ONCE,
    }


def fill(films, genres, decades):
    """Fill it for me (question 4): up to 6 channels suggested from what the library has most of, each one of the presets, so each
    can be changed like any other. films: how many films; genres: [(name, how many films and series)]; decades: [1970, ...]."""
    out = []
    if films:
        out.append({"preset": "movie", "choice": presets.ALL_FILMS, "choice_name": "All films", "name": "Movies", "hint": f"Every film in your library, {films} in all, shuffled."})
    kids = next((g for g, n in genres if g.lower() in ("kids", "children", "family", "animation") and n), "")
    for g, n in sorted(genres, key=lambda gn: -gn[1]):
        if len(out) >= (4 if kids else 5):
            break
        if n and g != kids:
            out.append({"preset": "genre", "choice": g, "choice_name": g, "name": g[:40], "hint": f"{g}: {n} films and series, shuffled."})
    if kids:
        out.append({"preset": "genre", "choice": kids, "choice_name": kids, "name": "Kids", "hint": f"{kids}: films and series for children, shuffled."})
    old = [d for d in decades if d < 1990]
    if old and len(out) < 6:
        out.append({"preset": "classic", "choice": "1990", "choice_name": presets.BEFORE["1990"], "name": "Classic TV",
                    "hint": "Older series in turn, one episode of each, on the half hour."})
    return out[:6] if len(out) >= 2 else out


def _what(d, i):
    """What a channel shows: a preset with its choice, or the keys ticked in the library picker. {"preset" or "pick", ...}."""
    if d.get("pick"):
        keys = [str(k)[:100] for k in d["pick"] if isinstance(k, str)][:100] if isinstance(d["pick"], list) else []
        if not keys:
            raise SetupError("Tick at least one series, film or more from your library", "shows", i)
        return {"pick": keys, "made": {"name": "", "sources": [], "rules": [], "order": "shuffle", "run": 1, "start_on": 30, "parts": True}}
    try:
        made = presets.build(str(d.get("preset") or ""), d.get("choice"), d.get("choice_name"))
    except presets.PresetError as e:
        raise SetupError(str(e), "shows", i) from None
    return {"pick": [], "made": made}


def _one(value, allowed, words, step, i):
    v = "" if value is None else str(value)
    if v not in allowed:
        raise SetupError(words, step, i)
    return v


def _dog(more, fields, step, i):
    """The branding values from Show more settings: only the studio's own branding fields, each one of its choices or in its range."""
    out = {}
    for key, value in (more or {}).items() if isinstance(more, dict) else ():
        f = fields.get(key)
        if not f or value in ("", None):
            continue
        if f["kind"] == "choice":
            out[key] = _one(value, [c["value"] for c in f["choices"]], f"{f['label']}: choose one of the choices", step, i)
        elif f["kind"] == "switch":
            if not isinstance(value, bool):
                raise SetupError(f"{f['label']}: choose on or off", step, i)
            out[key] = value
        else:
            try:
                n = int(value)
            except (TypeError, ValueError):
                raise SetupError(f"{f['label']}: enter a whole number", step, i) from None
            if not f["min"] <= n <= f["max"]:
                raise SetupError(f"{f['label']}: enter a number from {f['min']} to {f['max']}", step, i)
            out[key] = n
    return out


def branding(b, fields, *, network=False, packs_here=(), colours=None, i=None):
    """A channel's or a network's branding answers: {"pack", "corner", "colour", "dog": {setting key: value}}."""
    b = b if isinstance(b, dict) else {}
    if network:
        pack = _one(b.get("pack") or "", [k for k in NETWORK_PACKS if not k or k in packs_here], "Choose a pack the station has, or no pack", "branding", i)
    else:
        pack = _one(b.get("pack") or "", [v for v, _, _ in CHANNEL_PACKS], "Choose the network's branding or no pack", "branding", i)
    corner = _one(b.get("corner") or "", ("", "off", *CORNERS), "Choose where the corner logo goes, or no corner logo", "branding", i)
    colour = ""
    if not network and b.get("colour"):
        colour = _one(b["colour"], list(colours or ()), "Choose one of the colours", "branding", i)
    dog = _dog(b.get("more"), fields, "branding", i)
    if corner == "off":
        dog["dog_kind"] = "none"
    elif corner:
        dog["dog_corner"] = corner
    return {"pack": pack, "colour": colour, "dog": dog}


def breaks(b, timing, i=None):
    """The breaks answer: {"set": {choose key: value}, "grids": {which: grid}}. Values from Show more settings replace the choice's own."""
    b = b if isinstance(b, dict) else {}
    key = _one(b.get("choice") or "short", BREAKS, "Choose how the channel has breaks", "breaks", i)
    _, _, values, between, inside = BREAKS[key]
    out = dict(values)
    more = b.get("more") if isinstance(b.get("more"), dict) else {}
    for k in ("break_seconds", "mid_break_seconds"):
        if more.get(k) not in (None, ""):
            out[k] = _one(more[k], [c["value"] for c in timing[k]], "Choose one of the break lengths", "breaks", i)
    grids = {}
    if between is not None:
        grids["between"] = breakgrid.new_grid("random", [between], 1)
    if inside is not None:
        grids["inside"] = breakgrid.new_grid("random", [inside], 1)
    return {"set": out, "grids": grids, "choice": key}


def sound(b, i=None):
    """The sound and subtitles answer: one rule, from the choice or the fields under Show more settings."""
    b = b if isinstance(b, dict) else {}
    key = _one(b.get("choice") or "forced", SOUND, "Choose the sound and subtitles", "sound", i)
    rule = dict(SOUND[key][2])
    more = b.get("more") if isinstance(b.get("more"), dict) else {}
    rule.update({k: str(v) for k, v in more.items() if k in rule and v not in ("", None)})
    try:
        return playback.clean([rule])
    except ValueError:
        raise SetupError("Choose one of the sound and subtitle choices", "sound", i) from None


def channel(d, timing, fields, colours, i=None):
    """One channel of the draft, checked: what it shows, how it plays, its branding, breaks, sound, name and number."""
    d = d if isinstance(d, dict) else {}
    what = _what(d, i)
    made = what["made"]
    how = d.get("how") if isinstance(d.get("how"), dict) else {}
    play = {"order": made["order"], "run": str(made["run"]), "start_on": str(made["start_on"]), "parts": "on" if made["parts"] else "off"}
    for k in ("order", "run", "start_on"):
        if how.get(k) not in (None, ""):
            play[k] = _one(how[k], [c["value"] for c in timing[k]], "Choose one of the choices for how it plays", "how", i)
    name = str(d.get("name") or "").strip()[:40] or made["name"]
    if not name:
        raise SetupError("Give the channel a name", "name", i)
    return {"what": what, "play": play, "branding": branding(d.get("branding"), fields, colours=colours, i=i),
            "breaks": breaks(d.get("breaks"), timing, i), "tracks": sound(d.get("sound"), i), "name": name,
            "number": str(d.get("number") or "").strip()}


def draft(body, *, networks, most_networks, timing, fields, colours, packs_here):
    """The whole draft, checked before anything changes: {"kind", "network" (an id, or a new one's {name, branding}), "channels"}."""
    kind = body.get("kind")
    if kind not in ("channel", "network"):
        raise SetupError("Choose a channel or a network", "what")
    chans = body.get("channels") if isinstance(body.get("channels"), list) else []
    if kind == "channel" and len(chans) != 1:
        raise SetupError("Set up one channel at a time", "what")
    if kind == "network" and not 1 <= len(chans) <= MOST_CHANNELS_AT_ONCE:
        raise SetupError(f"Add from 1 to {MOST_CHANNELS_AT_ONCE} channels to the network", "channels")
    fields = {f["key"]: f for f in fields if f.get("section") == "branding"}
    out = {"kind": kind, "channels": [channel(c, timing, fields, colours, i if kind == "network" else None) for i, c in enumerate(chans)]}
    if kind == "network":
        net = body.get("network") if isinstance(body.get("network"), dict) else {}
        if len(networks) >= most_networks:
            raise SetupError(f"A station holds up to {most_networks} networks. Remove one in Networks and channels first", "network")
        name = str(net.get("name") or "").strip()[:40]
        if not name:
            raise SetupError("Give the network a name", "network")
        if name.lower() in {n.name.lower() for n in networks}:
            raise SetupError(f"There is a network called {name} already. Choose another name", "network")
        out["network"] = {"name": name, "branding": branding(net.get("branding"), fields, network=True, packs_here=packs_here)}
    else:
        nid = str(body.get("network") or "") or networks[0].id
        if nid not in {n.id for n in networks}:
            raise SetupError("That network has gone. Choose another", "network")
        out["network"] = nid
    return out

