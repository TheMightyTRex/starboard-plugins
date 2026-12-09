"""The station file, schema 2 (0.22.0, DASH-699): networks, channels and packs as plain models.

The station file (/data/station.json) keeps every key it always had, so 0.21.0 can still read it, and adds:
  schema: 2, networks: [{id, name, pack, logo, overrides}], and for each channel its network (id).
A channel's overrides are its "dog" dict (only what it sets), as before; the first network's pack is the station's
pack (station_pack) and its animation choices are the station's (anim). Each is written in both shapes, and
`sync` keeps the two the same. Choices that Starboard kept as settings until 0.21.0 (see inherit.MOVED) are the
network's overrides: only a value that differs from the default is stored.
"""
import copy
import os
import re
import secrets
from dataclasses import dataclass, field

import animate
import inherit

SCHEMA = 2
MAIN = "main"  # the network made from the station
MOST_NETWORKS = 12
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")


class ModelError(ValueError):
    """A change that cannot be made, in words for the person."""


@dataclass
class Pack:
    id: str
    name: str = ""
    animation: dict = field(default_factory=dict)  # the pack's choice of move for each thing (pack.json "animation")

    @classmethod
    def of(cls, loaded, pid=""):
        loaded = loaded or {}
        return cls(str(pid or loaded.get("id") or ""), str(loaded.get("name") or ""), dict(loaded.get("animation") or {}))


@dataclass
class Network:
    id: str
    name: str
    pack: str = ""  # the default pack: "" (none), "station", "example" or "ch-<id>"
    logo: str = ""
    overrides: dict = field(default_factory=dict)  # setting key (dog_kind, promo_keep ...) to a value

    @classmethod
    def of(cls, raw):
        raw = raw if isinstance(raw, dict) else {}
        nid = str(raw.get("id") or "")
        return cls(nid if _ID.match(nid) else MAIN, str(raw.get("name") or "Home TV")[:40], str(raw.get("pack") or ""),
                   str(raw.get("logo") or ""), {k: v for k, v in (raw.get("overrides") or {}).items()
                                                 if k in inherit.MOVED and inherit.is_set(v)})

    def to_dict(self):
        return {"id": self.id, "name": self.name, "pack": self.pack, "logo": self.logo, "overrides": dict(self.overrides)}


@dataclass
class Channel:
    id: str
    name: str
    network: str = MAIN
    overrides: dict = field(default_factory=dict)  # the channel's own choices (short keys, as its "dog")

    @classmethod
    def of(cls, ch, default_network=MAIN):
        own = {k: v for k, v in (ch.get("dog") or {}).items() if inherit.is_set(v)}
        return cls(str(ch.get("id") or ""), str(ch.get("name") or ""), str(ch.get("network") or default_network), own)


# Reading ------------------------------------------------------------------------------------------------------------
def is_v2(s):
    return isinstance(s, dict) and s.get("schema") == SCHEMA and bool(s.get("networks"))


def networks(s):
    """The station's networks. A station not yet on schema 2 has one, made on the fly from the station."""
    if isinstance(s, dict) and isinstance(s.get("networks"), list) and s["networks"]:
        return [Network.of(n) for n in s["networks"]]
    return [Network(MAIN, "Home TV", str((s or {}).get("station_pack") or ""))]


def network(s, nid=None):
    nets = networks(s)
    return next((n for n in nets if n.id == nid), nets[0]) if nid else nets[0]


def legacy_anim(s):
    """The station's animation choices as network overrides (setting keys): only real choices, not "pack"."""
    return {f"dog_{k}": v for k, v in (s.get("anim") or {}).items() if inherit.is_set(v) and v != "pack"}


def network_values(s, net):
    """Everything a network sets: its overrides, and for the first network the station's animation choices."""
    out = dict(net.overrides)
    if net.id == networks(s)[0].id:
        out.update(legacy_anim(s))
    return out


def merged_settings(base, s):
    """Starboard's settings with the moved ones read from the first network (schema 2), each at its default where it
    sets nothing. Before schema 2, or after going back to the old version, Starboard's own values are used."""
    if not is_v2(s):
        return base
    out = dict(base)
    ov = network(s).overrides
    for k in inherit.DOG_KEYS:
        if not k.startswith("dog_anim_"):  # the animation choices are the station's "anim", as before
            out[k] = ov[k] if k in ov else inherit.dog.DEFAULTS[k[4:]]
    for k, d in inherit.STATION_ONLY.items():
        out[k] = ov[k] if k in ov else d
    return out


def channel_options(s, ch, pack=None, cfg=None):
    """The options a channel is drawn with: its own, then its network's, then its pack's. `cfg` is the station's settings
    as the caller has them; they are the first network's values (a later network sets its own)."""
    net = network(s, (ch or {}).get("network"))
    base = {k: v for k, v in (cfg or {}).items() if k in inherit.MOVED and not k.startswith("dog_anim_")} if net.id == networks(s)[0].id else {}
    return inherit.options(inherit.network_tier(base, None, network_values(s, net)), (ch or {}).get("dog"), pack)


def effective_channel(s, ch, pack=None):
    net = network(s, ch.get("network"))
    return inherit.effective(inherit.network_tier({}, None, network_values(s, net)), ch.get("dog"), pack)


def view(s, loaded_pack=lambda pid: None):
    """The whole model as plain data for the studio's API."""
    nets = networks(s)
    out = {"schema": SCHEMA, "network_tier_shown": len(nets) > 1, "networks": [], "channels": []}
    for n in nets:
        d = n.to_dict()
        d["overrides"] = network_values(s, n)
        d["pack_name"] = Pack.of(loaded_pack(n.pack), n.pack).name
        out["networks"].append(d)
    for ch in s.get("channels", []):
        c = Channel.of(ch, nets[0].id)
        out["channels"].append({"id": c.id, "name": c.name, "network": c.network, "overrides": c.overrides})
    return out


# Writing ------------------------------------------------------------------------------------------------------------
def upgrade(s, moved=None, station_name="Home TV"):
    """A schema 1 station as schema 2, in place: one network named for the station, holding the values that differ
    from the default (`moved`: setting key to the value Starboard kept), and every channel under it."""
    moved = moved or {}
    ov = {}
    for k in inherit.DOG_KEYS:
        v = moved.get(k)
        if inherit.is_set(v) and not k.startswith("dog_anim_") and inherit._valid(k[4:], v) and not _same(v, inherit.dog.DEFAULTS[k[4:]]):
            ov[k] = v
    for k, d in inherit.STATION_ONLY.items():
        v = moved.get(k)
        if inherit.is_set(v) and not _same(v, d):
            ov[k] = v
    s["schema"] = SCHEMA
    s["networks"] = [Network(MAIN, str(station_name or "Home TV")[:40], str(s.get("station_pack") or ""), "", ov).to_dict()]
    for ch in s.get("channels", []):
        ch.setdefault("network", MAIN)
    return s


def _same(a, b):
    if isinstance(b, bool):
        return (a if isinstance(a, bool) else str(a).lower() in ("1", "true", "yes", "on")) == b
    return str(a) == str(b)


def sync(s):
    """Keeps the two shapes the same before a save: the first network's pack is the station's pack, and every channel
    has a network that exists."""
    if not is_v2(s):
        return s
    nets = s["networks"]
    ids = {n.get("id") for n in nets}
    nets[0]["pack"] = str(s.get("station_pack") or "")
    for ch in s.get("channels", []):
        if ch.get("network") not in ids:
            ch["network"] = nets[0]["id"]
    return s


def new_network_id(s, name):
    base = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:16] or "network"
    taken = {n.id for n in networks(s)}
    nid = base if base not in taken and _ID.match(base) else f"{base[:12]}-{secrets.token_hex(2)}"
    return nid


def change(s, op):
    """One change to the model, in place: a dict {"op": ..., ...}. Returns what was done in words. The ops:
    set (scope network|channel, id, key, value), reset (scope, id, key), add_network (name), rename_network (id, name),
    remove_network (id), set_network (channel id, network id), set_pack (network id, pack)."""
    if not is_v2(s):
        raise ModelError("This station is not on the new version of the settings yet")
    kind = op.get("op")
    nets = s["networks"]
    if kind in ("set", "reset"):
        scope, key = op.get("scope"), str(op.get("key") or "")
        if scope == "channel":
            ch = next((c for c in s["channels"] if c.get("id") == op.get("id")), None)
            if not ch:
                raise ModelError("That channel has gone")
            short = key[4:] if key.startswith("dog_") else key
            if short not in inherit.dog.DEFAULTS:
                raise ModelError("A channel cannot change that one: it follows its network")
            own = ch.setdefault("dog", {})
            if kind == "reset":
                own.pop(short, None)
                return "Back to what the network sets"
            own[short] = _check(key, op.get("value"))
            return "Set for this channel"
        if scope == "network":
            net = next((n for n in nets if n.get("id") == op.get("id")), None)
            if not net:
                raise ModelError("That network has gone")
            if key not in inherit.MOVED:
                raise ModelError("That is not a setting a network can have")
            first = net is nets[0]
            if key.startswith("dog_anim_") and first:  # the station's animation choices are kept in "anim"
                if kind == "reset":
                    s.setdefault("anim", {}).pop(key[4:], None)
                else:
                    s.setdefault("anim", {})[key[4:]] = _check(key, op.get("value"))
                return "Set"
            ov = net.setdefault("overrides", {})
            if kind == "reset":
                ov.pop(key, None)
                return "Back to what the pack sets"
            ov[key] = _check(key, op.get("value"))
            return "Set for this network"
        raise ModelError("Choose a network or a channel")
    if kind == "flag":  # a programme or series on a channel's automatic line-up: Auto, New or Repeat
        ch = next((c for c in s["channels"] if c.get("id") == op.get("id")), None)
        key, flag = str(op.get("programme") or "")[:64], op.get("flag")
        if not ch or not key:
            raise ModelError("That channel or programme has gone")
        if flag not in ("auto", "new", "repeat"):
            raise ModelError("Choose Auto, New or Repeat")
        flags = ch.setdefault("flags", {})
        if flag == "auto":
            flags.pop(key, None)
        else:
            flags[key] = flag
        return "Marked " + ("by its premiere date" if flag == "auto" else flag.capitalize())
    if kind == "add_network":
        if len(nets) >= MOST_NETWORKS:
            raise ModelError(f"A station holds up to {MOST_NETWORKS} networks")
        name = str(op.get("name") or "").strip()[:40]
        if not name:
            raise ModelError("Give the network a name")
        nets.append(Network(new_network_id(s, name), name).to_dict())
        return f"Added {name}"
    if kind in ("rename_network", "remove_network", "set_pack"):
        net = next((n for n in nets if n.get("id") == op.get("id")), None)
        if not net:
            raise ModelError("That network has gone")
        if kind == "rename_network":
            net["name"] = str(op.get("name") or "").strip()[:40] or net["name"]
            return "Renamed"
        if kind == "set_pack":
            net["pack"] = str(op.get("pack") or "")[:40]
            if net is nets[0]:
                s["station_pack"] = net["pack"]
            return "Pack chosen"
        if net is nets[0]:
            raise ModelError("The first network cannot be removed")
        if any(c.get("network") == net["id"] for c in s["channels"]):
            raise ModelError("Move its channels to another network first")
        nets.remove(net)
        return "Removed"
    if kind == "set_network":
        ch = next((c for c in s["channels"] if c.get("id") == op.get("id")), None)
        if not ch or not any(n.get("id") == op.get("network") for n in nets):
            raise ModelError("That channel or network has gone")
        ch["network"] = op["network"]
        return "Moved"
    raise ModelError("Not a change the model knows")


def _check(key, value):
    """A value as it is kept: what the setting allows, else a ModelError."""
    if key in inherit.STATION_ONLY:
        d = inherit.STATION_ONLY[key]
        if isinstance(d, bool):
            if not isinstance(value, bool):
                raise ModelError("Choose on or off")
            return value
        if isinstance(d, int):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 6:
                raise ModelError("Choose a whole number from 1 to 6")
            return value
        return str(value)
    k = key[4:] if key.startswith("dog_") else key
    if not inherit._valid(k, value) or not inherit.is_set(value):
        raise ModelError("That is not one of the choices")
    return value
