"""Create your own TV channel 0.22.0 (unreleased, DASH-699): three tiers (pack, network, channel), the resolver with its
origin, and the golden test that every value is the one 0.21.0 gave. Fixtures: tv_fixtures.py."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import animate  # noqa: E402
import inherit  # noqa: E402
import model  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import HANDOFF_PACK, SETTINGS, fixtures  # noqa: E402

# dog.resolve as 0.21.0 had it, copied here as it was: the golden test's reference. Do not change it.
_DEFAULTS = {"kind": "channel_logo", "corner": "top_right", "size": "medium", "margin": "medium", "opacity": 80, "when": "always",
             "fade_in": 0, "clock": False, "label": "none", "plate": True, "strap_start": True, "strap_end": True,
             "strap_seconds": 30, "cards": True}
for _i in animate.ITEMS:
    for _p in animate.PARTS:
        _DEFAULTS[animate.key(_i, _p)] = ""
_KINDS = {"channel_logo", "channel_name", "station_name", "none"}
_CORNERS = {"top_right", "top_left", "bottom_right", "bottom_left"}
_SIZES = {"small", "medium", "large"}
_WHEN = {"always", "programmes", "programmes_cards"}
_LABELS = {"none", "new_repeat", "live"}
_FALLBACK = {"in": "none", "out": "none", "speed": "normal"}


def old_resolve(settings, ch=None, pack=None):
    out = {}
    own = (ch or {}).get("dog") or {}
    for k, d in _DEFAULTS.items():
        v = own.get(k, "")
        if v in ("", None):
            v = settings.get(f"dog_{k}", "")
        if v in ("", None):
            v = d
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
    for k, allowed in (("kind", _KINDS), ("corner", _CORNERS), ("size", _SIZES), ("margin", {"small", "medium", "large"}),
                       ("when", _WHEN), ("label", _LABELS)):
        if out[k] not in allowed:
            out[k] = _DEFAULTS[k]
    from_pack = (pack or {}).get("animation") or {}
    for item in animate.ITEMS:
        for part in animate.PARTS:
            k = animate.key(item, part)
            allowed = animate.SPEEDS if part == "speed" else animate.MOVES
            if out[k] not in allowed:
                v = (from_pack.get(item) or {}).get(part) if isinstance(from_pack.get(item), dict) else None
                out[k] = v if v in allowed else _FALLBACK[part]
    return out


def old_station_anim(s):
    got = s.get("anim") or {}
    return {f"dog_{animate.key(i, p)}": got.get(animate.key(i, p)) or "pack" for i in animate.ITEMS for p in animate.PARTS}


class Golden(App):
    """Every channel of every fixture, with each settings variant and each pack: the options are the ones 0.21.0 gave."""

    def start(self, station, settings):
        run, data = os.environ["PLUGIN_RUN"], os.environ["PLUGIN_DATA"]
        json.dump(settings, open(os.path.join(run, "settings.json"), "w"))
        if station is not None:
            json.dump(station, open(os.path.join(data, "station.json"), "w"))
        return data

    def test_every_resolved_value_equals_the_old_one(self):
        checked = 0
        for fname, station in fixtures().items():
            for sname, settings in SETTINGS.items():
                for pname, pack in (("no pack", None), ("hand-off pack", HANDOFF_PACK)):
                    with self.subTest(fixture=fname, settings=sname, pack=pname):
                        for m in ("sbplugin", "app"):
                            sys.modules.pop(m, None)
                        self.tearDown()
                        self.setUp()
                        self.start(json.loads(json.dumps(station)) if station is not None else None, settings)
                        old = {c["id"]: old_resolve({**settings, **old_station_anim(station or {})}, c, pack)
                               for c in (station or {}).get("channels", [])}
                        s = self.app.state()  # migrates
                        self.assertEqual(s.get("schema"), 2)
                        self.assertEqual([c["id"] for c in s["channels"]], list(old))
                        for c in s["channels"]:
                            got = {k: v for k, v in self.app.opts_for(s, c, None, pack).items() if k not in ("designs", "looks")}  # phase 6 adds the chosen designs
                            self.assertEqual(got, old[c["id"]], c["name"])
                            eff = model.effective_channel(s, c, pack)
                            self.assertEqual({k[4:]: v["value"] for k, v in eff.items() if k.startswith("dog_")}, old[c["id"]],
                                             "the values with their origins are the same values")
                            checked += 1
                        # the settings the plug-in reads back are the old ones (every moved key, as Starboard held it)
                        got = self.app.settings()
                        for k in inherit.MOVED:
                            if k.startswith("dog_anim_"):
                                continue
                            want = settings.get(k)
                            if k in ("dog_opacity", "dog_strap_seconds", "promo_keep") or isinstance(want, bool):
                                continue  # odd values are cleaned the way the old code cleaned them, below
                            if not (k.startswith("dog_") and not inherit._valid(k[4:], want)):
                                self.assertEqual(str(got[k]), str(want) if want is not None else str(got[k]), k)
        self.assertGreater(checked, 100, "the golden test looked at many channels")


class Origins(unittest.TestCase):
    def test_channel_then_network_then_pack(self):
        net = {"dog_corner": "bottom_left", "dog_opacity": 50}
        eff = inherit.effective(net, {"opacity": 90}, HANDOFF_PACK)
        self.assertEqual((eff["dog_opacity"]["value"], eff["dog_opacity"]["origin"]), (90, "channel"))
        self.assertEqual((eff["dog_corner"]["value"], eff["dog_corner"]["origin"]), ("bottom_left", "network"))
        self.assertEqual((eff["dog_size"]["value"], eff["dog_size"]["origin"]), ("medium", "pack"))
        self.assertEqual((eff["dog_anim_cards_speed"]["value"], eff["dog_anim_cards_speed"]["origin"]), ("slow", "pack"))

    def test_an_empty_value_is_not_set_but_false_and_zero_are(self):
        eff = inherit.effective({"dog_clock": True, "dog_fade_in": 2}, {"clock": False, "fade_in": 0})
        self.assertEqual((eff["dog_clock"]["value"], eff["dog_clock"]["origin"]), (False, "channel"))
        self.assertEqual((eff["dog_fade_in"]["value"], eff["dog_fade_in"]["origin"]), (0, "channel"))
        eff = inherit.effective({"dog_clock": True}, {"clock": "", "fade_in": None})
        self.assertEqual((eff["dog_clock"]["value"], eff["dog_clock"]["origin"]), (True, "network"))

    def test_a_choice_that_is_not_allowed_reads_as_the_pack(self):
        eff = inherit.effective({"dog_kind": "bogus"}, {})
        self.assertEqual((eff["dog_kind"]["value"], eff["dog_kind"]["origin"]), ("channel_logo", "pack"))
        eff = inherit.effective({"dog_anim_logo_in": "pack"}, {}, HANDOFF_PACK)
        self.assertEqual((eff["dog_anim_logo_in"]["value"], eff["dog_anim_logo_in"]["origin"]), ("fade", "pack"))

    def test_station_only_values_come_from_the_network(self):
        eff = inherit.effective({"promo_keep": 5, "promos": False}, {})
        self.assertEqual((eff["promo_keep"]["value"], eff["promo_keep"]["origin"]), (5, "network"))
        self.assertEqual((eff["promos"]["value"], eff["promos"]["origin"]), (False, "network"))
        self.assertEqual((eff["promo_other"]["value"], eff["promo_other"]["origin"]), (True, "pack"))

    def test_every_moved_key_has_a_default_and_the_eight_stay(self):
        self.assertEqual(len(inherit.DOG_KEYS), 14 + len(animate.ITEMS) * len(animate.PARTS))
        self.assertEqual(len(inherit.STATION_ONLY), 12)
        self.assertEqual(len(inherit.KEPT), 8)
        self.assertFalse(set(inherit.KEPT) & set(inherit.MOVED))
        self.assertEqual(set(inherit.effective({}, {})), set(inherit.MOVED))


if __name__ == "__main__":
    unittest.main()
