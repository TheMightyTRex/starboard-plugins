"""Three tiers: a broadcast pack, a network and a channel (0.22.0, DASH-699).

Each value a channel is drawn with comes from the nearest tier that sets it: the channel's own choice, else its
network's, else the pack's (built-in defaults where the pack says nothing). Only what was chosen is stored, so a
channel keeps following whatever is above it. `effective` gives every value with the tier it came from (the
"origin"), which the studio shows as a badge with Reset; `options` gives the same answer in the shape dog.resolve
always gave, and a golden test (tests/test_tv_station_inherit.py) proves the two agree on real-shaped stations.

Setting keys are the ones Starboard kept until 0.21.0 (dog_kind, promo_keep and so on); a channel's own choices are
stored without the dog_ (its "dog" dict), as before.
"""
import animate
import dog

# Station settings that stay in Starboard's manifest: Starboard shows them, and the plug-in reads them from there.
KEPT = ("station_name", "language", "picture", "address", "most_at_once", "stop_after", "first_number", "guide_days")
# Moved into the plug-in's own station file in 0.22.0 (a network's defaults). Not a channel's to override.
STATION_ONLY = {"copy_plain": True, "leave_out_3d": True, "promos": True, "promo_keep": 3, "promo_replace_days": "2",
                "promo_seconds": "", "promo_clips": "", "promo_sound": True, "promo_music_level": "20",
                "promo_station_logo": True, "promo_audio_description": False, "promo_other": True}
DOG_KEYS = tuple(f"dog_{k}" for k in dog.DEFAULTS)
MOVED = DOG_KEYS + tuple(STATION_ONLY)
ORIGINS = ("pack", "network", "channel")  # "pack" also means the built-in default where the pack says nothing


def is_set(v):
    return v not in ("", None)


def _valid(k, v):
    """Whether dog.finish keeps this raw value as it is (a bad one falls back to the default or the pack's choice)."""
    d = dog.DEFAULTS[k]
    if k.startswith("anim_"):
        return v in (animate.SPEEDS if k.endswith("_speed") else animate.MOVES)
    allowed = {"kind": dog.KINDS, "corner": dog.CORNERS, "size": dog.SIZES, "margin": dog.MARGINS, "when": dog.WHEN,
               "label": dog.LABELS}.get(k)
    if allowed is not None:
        return v in allowed
    if isinstance(d, bool) or not isinstance(d, int):
        return True
    try:
        int(v)
        return True
    except (TypeError, ValueError):
        return False


def chain(network, own):
    """The raw value and tier of every drawing option. `network`: setting key to value (the network's choices);
    `own`: the channel's choices (its "dog"). A channel's or network's empty value means "not set"."""
    raw, tier = {}, {}
    for k, d in dog.DEFAULTS.items():
        v, t = (own or {}).get(k, ""), "channel"
        if not is_set(v):
            v, t = (network or {}).get(f"dog_{k}", ""), "network"
        if not is_set(v):
            v, t = d, "pack"
        raw[k], tier[k] = v, t
    return raw, tier


def options(network, own, pack=None):
    """The options for one channel, as dog.resolve gave them: `network` is its network's settings (as setting keys)."""
    return dog.finish(chain(network, own)[0], pack)


def _plain(key, v):
    d = STATION_ONLY[key]
    if isinstance(d, bool):
        return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")
    if isinstance(d, int):
        try:
            return int(v)
        except (TypeError, ValueError):
            return d
    return str(v)


def effective(network, own, pack=None):
    """Every value with where it came from: {setting key: {"value", "origin"}}, origin being channel, network or pack.
    A value that was chosen but is not allowed falls back to the default, and then reads as the pack's."""
    raw, tier = chain(network, own)
    got = dog.finish(raw, pack)
    out = {}
    for k in dog.DEFAULTS:
        t = tier[k] if _valid(k, raw[k]) else "pack"
        out[f"dog_{k}"] = {"value": got[k], "origin": t}
    for key, d in STATION_ONLY.items():
        v = (network or {}).get(key, "")
        out[key] = {"value": _plain(key, v) if is_set(v) else d, "origin": "network" if is_set(v) else "pack"}
    return out


def values(network, own, pack=None):
    """Just the values of `effective`, by setting key."""
    return {k: v["value"] for k, v in effective(network, own, pack).items()}


def network_tier(cfg, anim=None, overrides=None):
    """A network's choices as one dict: the station's settings (cfg, as Starboard gave them until 0.21.0), the animation
    choices ("pack" and "" mean the pack's), then anything the network sets itself."""
    out = {k: v for k, v in (cfg or {}).items() if k in MOVED}
    out.update({f"dog_{k}": v for k, v in (anim or {}).items()})
    out.update({k: v for k, v in (overrides or {}).items() if is_set(v)})
    return out
