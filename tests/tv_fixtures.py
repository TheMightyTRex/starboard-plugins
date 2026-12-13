"""Real-shaped station fixtures for the schema 2 tests (0.22.0, DASH-699): what a station file and Starboard's settings
looked like on 0.21.0. Made up, but shaped as the plug-in keeps them."""
import copy
import secrets

import animate

# Starboard's settings as 0.21.0 gave them to a station nobody changed: the manifest's defaults.
DEFAULT_SETTINGS = {"station_name": "Home TV", "language": "en", "picture": "720", "most_at_once": 2, "stop_after": 30,
                    "first_number": 1, "guide_days": 7, "address": "", "copy_plain": True, "leave_out_3d": True,
                    "promos": True, "promo_keep": 3, "promo_replace_days": "2", "promo_seconds": "", "promo_clips": "",
                    "promo_sound": True, "promo_music_level": "20", "promo_station_logo": True,
                    "promo_audio_description": False, "promo_other": True, "dog_kind": "channel_logo",
                    "dog_corner": "top_right", "dog_size": "medium", "dog_margin": "medium", "dog_opacity": 80,
                    "dog_when": "always", "dog_fade_in": "0", "dog_clock": False, "dog_label": "none", "dog_plate": True,
                    "dog_strap_start": True, "dog_strap_end": True, "dog_strap_seconds": 30, "dog_cards": True}
# A station whose owner changed a lot.
CHANGED_SETTINGS = {**DEFAULT_SETTINGS, "station_name": "Rex Television", "language": "de", "picture": "1080",
                    "promos": False, "promo_keep": 5, "promo_replace_days": "7", "promo_clips": "4", "promo_sound": False,
                    "promo_music_level": "50", "promo_audio_description": True, "promo_other": False, "copy_plain": False,
                    "leave_out_3d": False, "dog_kind": "station_name", "dog_corner": "bottom_left", "dog_size": "large",
                    "dog_margin": "small", "dog_opacity": 55, "dog_when": "programmes", "dog_fade_in": "2",
                    "dog_clock": True, "dog_label": "new_repeat", "dog_plate": False, "dog_strap_start": False,
                    "dog_strap_end": True, "dog_strap_seconds": 45, "dog_cards": False}
# Values that should never be there but may be: out of range, not a choice, text for a number, switches as text.
ODD_SETTINGS = {**DEFAULT_SETTINGS, "dog_opacity": "500", "dog_kind": "bogus", "dog_corner": "", "dog_size": None,
                "dog_strap_seconds": "soon", "dog_clock": "yes", "dog_plate": "off", "dog_cards": "false", "dog_fade_in": "9",
                "promo_keep": "4", "promo_other": "no"}
SETTINGS = {"default": DEFAULT_SETTINGS, "changed": CHANGED_SETTINGS, "odd": ODD_SETTINGS}


def channel(name, **dog):
    return {"id": secrets.token_hex(4), "name": name, "colour": "0x1f5f99", "on": True, "sources": [], "order": "in_order",
            "run": 1, "start_on": 30, "break_seconds": 0, "seed": 1, "idents": "both", "ident_order": "in_order",
            "trailers": False, "clips": "both", "dog": dict(dog), "own": {"idents": [], "clips": [], "sources": []},
            "eras": [], "lineup_hash": "", "trailer_clips": [], "style": ""}


def station(channels=(), **more):
    return {"channels": [copy.deepcopy(c) for c in channels], "shared": {"idents": [], "clips": [], "sources": []},
            "removed": [], "station_pack": "", "promos": [], "token": "tok-" + "a" * 20, **more}


def all_anim(item_move, speed="normal"):
    return {animate.key(i, p): (speed if p == "speed" else item_move) for i in animate.ITEMS for p in animate.PARTS}


def fixtures():
    """name: a schema 1 station file (a dict), or None where there is no file."""
    own = channel("Comedy", kind="channel_name", corner="top_left", opacity=40, clock=True, label="live")
    many = [channel(f"Channel {n}", **({"corner": "bottom_right"} if n % 3 == 0 else {}),
                    **({"opacity": 100, "strap_seconds": 12, "plate": False, "cards": False} if n % 4 == 0 else {}),
                    **({"anim_cards_in": "fade", "anim_cards_out": "wipe", "anim_logo_speed": "slow"} if n % 5 == 0 else {}),
                    **({"kind": "bogus", "opacity": 900, "anim_straps_in": "spin"} if n == 7 else {}))
            for n in range(1, 13)]
    return {
        "empty": None,
        "no channels": station(),
        "one channel": station([channel("Films")]),
        "one channel with its own": station([own]),
        "many channels": station(many),
        "station animation": station([channel("A"), channel("B", anim_cards_in="left")],
                                     anim={**all_anim("fade", "quick"), "anim_logo_in": "pack", "anim_clock_out": ""}),
        "hand-off pack": station([channel("Kids", clock=False, label="new_repeat"), channel("Drama")], station_pack="station",
                                 pack_before_example="station"),
        "example pack in use": station([channel("Old films", opacity=65)], station_pack="example"),
    }


# What a pack gives each thing to move, as pack.json says it ("animation"): a hand-off pack from a designer.
HANDOFF_PACK = {"id": "station", "name": "Evening news", "animation": {"cards": {"in": "slide_bottom_none", "out": "fade", "speed": "slow"},
                                                                        "straps": {"in": "left", "out": "left", "speed": "quick"},
                                                                        "logo": {"in": "fade"}, "clock": {"speed": "bogus"}}}
