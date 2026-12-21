"""Create your own TV channel (id tv-station): your own TV channels in Jellyfin's Live TV, made from your films and
series, with idents, trailers, promos and Coming up next cards in the breaks, your own on-screen logo, and a broadcast
pack for the channels' own branding. Nothing streams until a channel is chosen.

Answers Starboard (cards, its pages, buttons and jobs) and Jellyfin (the channel list, the guide and the streams) on
port 8080, which Starboard puts on the home network. What Jellyfin reads is under /t/<token>/, a random word kept in
this plug-in's folder, so nobody else on the network can guess the addresses.
"""
import contextlib
import hashlib
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import animate
import catalogue
import breakgrid
import breaks
import credits
import dog
import draw
import overlays
import filelist
import flash
import folders
import grid
import guards
import guide
import inherit
import handoff
import library
import marks
import migrate
import model
import musicpage
import pack
import playback
import played
import plays
import presets
import wizard
import safepath
import pool
import promopick
import promo
import speak
import sbplugin
import stylepage
import studiopacks
import studiopage
import schedule
import stream
import styles
import three_d
import troubleshoot
import titles
import youtarr
import trim
import tv_words

VERSION = "1.0.0"
CLIPS = "clips"  # folder in /data for idents and clips the owner adds
LOGOS = "logos"
PACKS = "packs"  # broadcast packs: station, example, and ch-<channel> for a channel's own
PROMOS = "promos"
GRIDS = "grid"  # the schedule grid: <channel>.json, and .draft.json for a suggestion, .prev.json for Undo
MUSIC = "music"  # music for promos the owner uploads (0.2.0): station/ for every channel, ch-<channel>/ for one
HOLDING = "holding"  # holding slides (0.2.0): station.<ending> and ch-<channel>.<ending>
BACKS = "promo-backgrounds"  # background loops for promos the owner uploads (0.3.0): station/ and ch-<channel>/
PLAYED = "played"  # what each channel has played to someone watching (0.3.0): <channel>.json
MAX_UPLOAD = 60 * 1024 * 1024
CLIP_TYPES = (".mp4", ".mkv", ".mov", ".ts", ".webm", ".m4v")
MUSIC_USE = {"both": "Your music and the pack's", "mine": "Only your music", "pack": "Only the pack's music"}
HOLDING_MODES = {"": "The station's waiting screen", "own": "Its own waiting screen", "none": "No waiting screen"}
COLOURS = {"0x1f5f99": "Blue", "0x2e7d32": "Green", "0xb3261e": "Red", "0x6a3d9a": "Purple", "0xb35c00": "Orange",
           "0x00695c": "Teal", "0xad1457": "Pink", "0x455a64": "Grey", "0x8d6e00": "Gold", "0x1a237e": "Navy"}
START_ON = {"0": "Back to back", "15": "On the quarter hour", "30": "On the half hour", "60": "On the hour"}
BREAKS = {"0": "No break", "60": "1 minute", "120": "2 minutes", "180": "3 minutes", "300": "5 minutes"}
ORDERS = {"in_order": "In order", "shuffle": "Shuffled", "release": "By release date"}  # By release date: DASH-847
IN_A_ROW = {str(n): f"{n} in a row" for n in (1, 2, 3, 4, 5, 6, 8, 10, 12)}  # episodes of a series in a row (DASH-853)
PARTS = {"on": "Keep them together", "off": "Play each on its own"}  # two-part episodes (DASH-848)
COOLDOWN = {"0": "Off", "60": "1 hour", "180": "3 hours", "360": "6 hours", "720": "12 hours", "1440": "1 day"}  # break items (DASH-845)
COOLDOWN_DEFAULT = "180"
MID_BREAKS = {"0": "Off", "60": "Up to 1 minute each", "120": "Up to 2 minutes each", "180": "Up to 3 minutes each"}  # 0.4.0
PLACE_HOW = breaks.METHOD_WORDS  # 0.8.0: where breaks go inside a programme
PER_30 = {"": "Automatic", "1": "1 break", "2": "2 breaks", "3": "3 breaks", "4": "4 breaks"}  # in each 30 minutes of a programme
PER_FILM = {"": "Automatic", "1": "1 break", "2": "2 breaks", "3": "3 breaks", "4": "4 breaks", "5": "5 breaks", "6": "6 breaks"}
BREAKS_FILE = "breaks.json"  # breaks inside programmes found in quiet hours (0.4.0)
BREAKS_AHEAD = 48 * 3600  # programmes airing this soon are looked at
THREE_D_FILE = "three_d.json"  # films looked at for 3D in quiet hours (0.5.5)
THREE_D_MOST = 60  # films looked at in one quiet-hours run
TITLES_FILE = "titles.json"  # titles and descriptions in the station's language, kept per item and language (0.6.0)
TITLES_AHEAD = 3 * 3600  # programmes on a channel being watched airing this soon are asked for in that language
PER_BREAK = {"2": "Up to 2", "3": "Up to 3", "4": "Up to 4", "6": "Up to 6"}  # promos, trailers and clips in a break (0.5.0)
EXTRA_MOST = 90 * 1024 * 1024  # bytes: an extra video for the breaks (0.5.0)
_lock = threading.RLock()
_streams = stream.Streams()
_refreshing = set()
_promo_lock = threading.Lock()
_example = {"making": False, "error": "", "use": False}
_previewing = threading.Lock()  # one animation preview at a time
_record = None


def record():
    """What each channel has played (played.py), in the plug-in's folder."""
    global _record
    if _record is None or _record.folder != os.path.join(sbplugin.DATA, PLAYED):
        _record = played.Record(os.path.join(sbplugin.DATA, PLAYED))
    return _record


# Kept state ---------------------------------------------------------------------------------------------------------
_mig = {}  # what the move to schema 2 did (migrate.run), once for each start
_saves = [0]  # counts saves, so the settings read from the station file are read again only after a change
_seen = {}


def _upgrade_station(s):
    """A station file that is not schema 2 yet: backed up and brought up to date (migrate.py), once; or left as it is
    after going back to the old version."""
    global _mig
    with _lock:
        got = migrate.run(sbplugin.DATA, sbplugin.settings())
        _mig = got
        _saves[0] += 1
        s = sbplugin.remember("station", None)
    return s


def state():
    s = sbplugin.remember("station", None)
    if not model.is_v2(s) and _mig.get("state") != "reverted":
        s = _upgrade_station(s)
    fresh = not isinstance(s, dict)
    if fresh:
        s = {"channels": [], "shared": {"idents": [], "clips": [], "sources": []}, "removed": []}
        if _mig.get("state") != "reverted":
            st = sbplugin.settings()
            model.upgrade(s, st, st.get("station_name"))
    s.setdefault("channels", [])
    s.setdefault("shared", {"idents": [], "clips": [], "sources": []})
    s.setdefault("removed", [])
    s.setdefault("station_pack", "")
    s.setdefault("promos", [])
    if not s.get("token"):
        s["token"] = secrets.token_urlsafe(18)
        save(s)
    return s


def save(s):
    model.sync(s)
    _saves[0] += 1
    sbplugin.keep("station", s)


def settings():
    """Starboard's settings, and the ones that moved into the station file (0.22.0): the network's, once on schema 2."""
    base = sbplugin.settings()
    p = os.path.join(sbplugin.DATA, "station.json")
    try:
        key = (p, _saves[0], os.stat(p).st_mtime_ns)
    except OSError:
        return base
    if _seen.get("key") != key:
        _seen["key"], _seen["raw"] = key, sbplugin.remember("station", None)
    return model.merged_settings(base, _seen["raw"])


def station_name(cfg=None):
    return str((cfg or settings()).get("station_name") or "Home TV").strip()[:40] or "Home TV"


def language(cfg=None):
    """The station's language for the words drawn and the guide (0.6.0): its setting, English unless changed."""
    return tv_words.code((settings() if cfg is None else cfg).get("language"))


_titles = None


def titles_kept():
    """Titles in the station's language (titles.py), kept in the plug-in's folder."""
    global _titles
    path = os.path.join(sbplugin.DATA, TITLES_FILE)
    if _titles is None or _titles.path != path:
        _titles = titles.Titles(path, jf=lambda *a, **k: jf(*a, **k))  # jf looked up as it is used
    return _titles


def localiser(lang):
    """A function giving a programme its title in `lang` where one is kept; for English, the programme as it is."""
    if lang == tv_words.DEFAULT:
        return None
    kept = titles_kept()
    return lambda e: kept.localise(e, lang)


def ask_titles(entries, lang):
    """Programmes about to be drawn, asked for in `lang` on a thread of their own, within titles.PER_HOUR."""
    if lang == tv_words.DEFAULT:
        return
    kept = titles_kept()
    kept.want(entries, lang)
    kept.work_soon(stop=sbplugin.holding)  # nothing when none is waiting, or one is being asked for already


def number(s, ch):
    if ch.get("number_set"):
        return int(ch["number_set"])
    first = int(settings().get("first_number") or 1)
    return first + [c["id"] for c in s["channels"]].index(ch["id"])


def numbered(s):
    """The channels in the owner's order, each with its number and its schedule grid (for the guide)."""
    return [{**ch, "number": number(s, ch), "_grid": grid_doc(ch["id"])} for ch in s["channels"]]


_grids = {}


def grid_folder():
    return os.path.join(sbplugin.DATA, GRIDS)


def grid_doc(cid, kind=""):
    """A channel's saved grid (or its draft), read again only when its file changes. None when it has none."""
    p = grid.path(grid_folder(), cid, kind)
    try:
        mtime = os.path.getmtime(p)
    except OSError:
        return None
    got = _grids.get((cid, kind))
    if not got or got[0] != mtime:
        got = (mtime, grid.load(grid_folder(), cid, kind))
        _grids[(cid, kind)] = got
    return got[1]


def sched_of(ch):
    """What a channel shows: its schedule grid's fixed slots, over its automatic line-up, and on the days of a schedule by date
    (DASH-851) that schedule's own grid."""
    dated = [(d["when"], grid_doc(ch["id"], variant_of(d))) for d in ch.get("dated") or []]
    return grid.channel_of(ch, grid_doc(ch["id"]), dated=dated or None)


def variant_of(d):
    """The grid files of a schedule by date: <channel>.d-<id>.json, with its own draft and Undo (DASH-851)."""
    return f"d-{d['id']}"


def vkind(variant, kind=""):
    """The kind of grid file for a variant ("" the usual week, "d-<id>" a schedule by date) and a kind ("", "draft" or "prev")."""
    return "-".join(x for x in (variant, kind) if x)


def find(s, cid):
    return next((c for c in s["channels"] if c["id"] == cid), None)


def new_channel(s, name):
    """A new channel (0.12.0: it uses the station's style, and takes its values when one is chosen)."""
    ch = _new_channel(s, name)
    styles.apply(ch, s.get("style") or "")
    return ch


def _new_channel(s, name):
    cid = secrets.token_hex(4)
    colour = list(COLOURS)[len(s["channels"]) % len(COLOURS)]
    return {"id": cid, "name": name.strip()[:40] or "Channel", "colour": colour, "on": True, "sources": [],
            "order": "in_order", "run": 1, "start_on": 30, "break_seconds": 0, "seed": secrets.randbits(48),
            "idents": "both", "ident_order": "in_order", "trailers": False, "clips": "both", "dog": {},
            "own": {"idents": [], "clips": [], "sources": []}, "eras": [], "lineup_hash": "", "trailer_clips": [], "style": ""}


# The studio's JSON API: the model, read and changed.
def studio_get(what, s=None, query=None):
    """What the studio reads: 'model' (networks, channels, their overrides), 'channel/<id>' (every value with its origin),
    'migration' (what the move to schema 2 did, and the backups kept)."""
    s = s or state()
    if what == "model":
        got = model.view(s, lambda pid: load_pack(pid) if pid else None)
        for c in got["channels"]:
            ch = find(s, c["id"])
            c.update(studio_channel_facts(s, ch))
        got["first_number"] = int(settings().get("first_number") or 1)
        return got
    if what == "make":  # Make a channel for me (DASH-843): the presets and their questions
        return presets.view()
    if what == "make/preview":  # what a preset will make, before anything is written (Check your answers)
        q = query or {}
        try:
            made = presets.build(str(q.get("preset") or ""), q.get("choice"), q.get("choice_name"))
        except presets.PresetError as e:
            raise LookupError(str(e)) from None
        return {"name": made["name"], "words": presets.words(made), "order": made["order"], "run": made["run"], "start_on": made["start_on"]}
    if what == "setup/ready":  # Set up a channel or network: what is missing before a first channel, each with its fix
        return {"items": setup_ready()}
    if what == "setup/fill":  # Fill it for me (DASH-854): read once, only when selected
        try:
            return {"items": setup_fill()}
        except (LookupError, urllib.error.URLError, OSError, ValueError) as e:
            raise LookupError(f"The library did not answer: {str(e)[:120]}") from None
    if what == "setup":  # Set up a channel or network (DASH-854): every step's choices, with the recommended one first
        return {**wizard.view(setup_packs(), model.networks(s), model.MOST_NETWORKS, COLOURS, setup_timing(), studiopage.fields()["fields"]),
                "kinds": [{"value": k, "label": v} for k, v in PICK_KINDS]}
    m = re.match(r"^make/(series|film_genre|genre|person|decade|studio)$", what)
    if m:  # the choices for a preset's question, from Jellyfin's own lists and search
        try:
            return {"items": make_choices(m.group(1), str((query or {}).get("q") or "")[:80])}
        except (LookupError, urllib.error.URLError, OSError, ValueError) as e:
            raise LookupError(f"The library did not answer: {str(e)[:120]}") from None
    m = re.match(r"^sources/([0-9a-f]{8})$", what)
    if m:
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return studio_sources(ch)
    m = re.match(r"^library/([0-9a-f]{8}|new)$", what)
    if m:  # a page of the library for the picker: what the channel has already cannot be ticked again ("new": Set up a channel)
        ch = {"sources": []} if m.group(1) == "new" else find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        q = query or {}
        try:
            return browse(ch, str(q.get("q") or "")[:80], str(q.get("kind") or ""), q.get("start"))
        except (LookupError, urllib.error.URLError, OSError, ValueError) as e:
            raise LookupError(f"The library did not answer: {str(e)[:120]}") from None
    m = re.match(r"^playback/([0-9a-f]{8})$", what)
    if m:  # Sound and subtitles (1.0.1): the channel's rules, their choices, and whether the channel converts
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        cfg = settings()
        opts = opts_for(s, ch, cfg, channel_pack(s, ch))
        return {"id": ch["id"], "rules": ch.get("tracks") or [], "choices": playback.choices(),
                "converts": not (truthy(cfg.get("copy_plain"), True) and dog.needs_encoding(opts))}
    m = re.match(r"^channel/([0-9a-f]{8})$", what)
    if m:
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        got = model.effective_channel(s, ch, channel_pack(s, ch))
        return {"id": ch["id"], "name": ch["name"], "network": ch.get("network") or model.networks(s)[0].id, "values": got,
                "basics": studio_channel_facts(s, ch),
                "flags": ch.get("flags") or {},
                "timing": {"order": str(ch.get("order") or "in_order"), "run": str(ch.get("run") or 1), "parts": "on" if ch.get("parts", True) else "off", "cooldown": str(cooldown_of(ch)), "start_on": str(ch.get("start_on", 30)),
                           "break_seconds": str(ch.get("break_seconds", 0)), "mid_break_seconds": str(ch.get("mid_break_seconds") or 0)}}
    if what == "catalogue":  # the 210 designs and the 7 parts (phase 5)
        return catalogue.public()
    m = re.match(r"^recipes/(start_bar|during_show|up_next|trailer_card|waiting|station_ident|break_bumper)$", what)
    if m:  # the recipes the stream draws for one part, so the preview draws the same (one JSON each, about 3 KB)
        return {k: r for k, r in sorted(overlays.load().items()) if r.get("area") == m.group(1)}
    m = re.match(r"^designs/(channel|network)/([0-9a-z-]{1,24})$", what)
    if m:
        return studio_designs(s, m.group(1), m.group(2))
    if what == "fields":
        return {**studiopage.fields(), "timing": studiopage.timing(START_ON, BREAKS, MID_BREAKS, IN_A_ROW, PARTS, COOLDOWN)}
    if what == "settings":
        net = model.networks(s)[0]
        return {"network": net.id, "kept": studiopage.kept(settings()), "starboard_url": str(os.environ.get("STARBOARD_URL") or "").rstrip("/"),
                "values": inherit.effective(inherit.network_tier({}, None, model.network_values(s, net)), None, load_pack(net.pack) if net.pack else None)}
    m = re.match(r"^network/([a-z0-9-]{1,24})$", what)
    if m:
        net = next((n for n in model.networks(s) if n.id == m.group(1)), None)
        if not net:
            raise LookupError("That network has gone")
        pk = load_pack(net.pack) if net.pack else None
        return {"id": net.id, "name": net.name, "pack": net.pack, "pack_name": model.Pack.of(pk, net.pack).name,
                "values": inherit.effective(inherit.network_tier({}, None, model.network_values(s, net)), None, pk),
                "channels": [{"id": c["id"], "name": c["name"]} for c in s["channels"] if (c.get("network") or model.MAIN) == net.id or (net is model.networks(s)[0] and not c.get("network"))]}
    m = re.match(r"^programmes/([0-9a-f]{8})$", what)
    if m:
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return {"id": ch["id"], "programmes": studiopage.programmes(ch, ch.get("flags") or {})}
    m = re.match(r"^schedule/([0-9a-f]{8})$", what)
    if m:  # the week grid, Shows at set times and the saved or suggested grid, as the old grid page reads them (phase 3)
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return {**grid_state(ch["id"], variant=str((query or {}).get("variant") or "")), "flags": ch.get("flags") or {},
                "start_modes": ["first", "unwatched", "episode"], "step": grid.STEP}
    m = re.match(r"^guide/([0-9a-f]{8})$", what)
    if m:
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return studio_guide(ch)
    m = re.match(r"^breaks/([0-9a-f]{8})$", what)
    if m:
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return studio_breaks(s, ch)
    m = re.match(r"^marks/([0-9a-f]{8})/([0-9A-Za-z-]{1,64})$", what)
    if m:  # break marks made by hand in one programme (DASH-539, phase 4b)
        ch = find(s, m.group(1))
        if not ch:
            raise LookupError("That channel has gone")
        return studio_marks(ch, m.group(2))
    if what == "adverts_web":  # adverts from a YouTube address, fetched by Youtarr (DASH-544, phase 4b)
        return webads_view(s)
    m = re.match(r"^search/(.{1,80})$", what)
    if m:
        return {"results": grid_search(urllib.parse.unquote(m.group(1)))}
    if what == "packs":
        return studio_packs(s)
    if what == "kits":
        return {"kits": stylepage.listing(), **stylepage.overview("")}
    m = re.match(r"^kit/([0-9a-f]{12})$", what)
    if m:
        try:
            return stylepage.overview(m.group(1))
        except ValueError as e:
            raise LookupError(str(e)) from None
    if what == "media":
        return studio_media(s, query or {})
    if what == "music":
        return musicpage.overview(str((query or {}).get("channel") or ""))
    if what == "folders":
        return studio_folders(s)
    m = re.match(r"^browse/?(.{0,300})$", what)
    if m:
        return studio_browse(urllib.parse.unquote(m.group(1)))
    if what == "migration":
        root = os.path.join(sbplugin.DATA, migrate.BACKUPS)
        return {**migrate.note(sbplugin.DATA), "said": _mig.get("said", ""),
                "backups": sorted(os.listdir(root)) if os.path.isdir(root) else []}
    raise LookupError("Not found")


def studio_guide(ch, now=None):
    """The live programme guide for one channel for the next 24 hours (the same airings the guide page and the stream use)."""
    now = time.time() if now is None else now
    rows = []
    for a in sched_of(ch).airings(now, now + 86400, limit=100):
        e = a["entry"]
        rows.append({"start": a["start"], "end": a["end"], "when": day_hm(a["start"], now), "until": hm(a["end"]), "title": (e.get("title") or "Programme")[:120],
                     "item": str(e.get("id") or ""), "dur": float(e.get("dur") or 0),
                     "detail": guide.episode_words(e)[:80], "label": "New" if guide.is_new(e, a["start"]) else "Repeat"})
    return {"id": ch["id"], "name": ch["name"], "rows": rows, "status": guide_status(now), "now": now}


def studio_breaks(s, ch):
    """The break grids editor's reads (phase 3): the page's own state, each column's break worked out with the stream's rules
    (breakpreview), and where and how many breaks go inside a programme."""
    import breakpreview
    got = breaks_state(ch["id"])
    shortest = breaks_shortest(s, ch)
    gap = {"between": int(ch.get("break_seconds") or 0) or 240, "inside": int(ch.get("mid_break_seconds") or 0) or 120}
    for g in got["grids"]:
        doc = breakgrid.grid_of(ch, g["which"]) or breakgrid.view_of(ch, g["which"])
        g["gap"] = gap[g["which"]]
        for i, col in enumerate(g["columns"]):
            col["preview"] = breakpreview.simulate(doc, i, gap[g["which"]], g["which"], shortest)
            col["text"] = breakgrid.column_words(doc, i)
    how, per_30, per_film = place_choice(ch)
    got["place"] = {"how": how, "per_30": str(per_30 or ""), "per_film": str(per_film or ""), "how_choices": PLACE_HOW, "per_30_choices": PER_30,
                    "per_film_choices": PER_FILM}
    got["timing"] = {"break_seconds": str(ch.get("break_seconds", 0)), "mid_break_seconds": str(ch.get("mid_break_seconds") or 0),
                     "break_choices": BREAKS, "mid_choices": MID_BREAKS}
    got["said"] = ""
    return got


def entry_by_id(ch, item):
    """A programme this channel can show, by its Jellyfin id: from its line-up, or a series or film fixed on its grid. None if not found."""
    item = str(item or "")
    for era in ch.get("eras") or []:
        for e in era.get("lineup") or []:
            if str(e.get("id")) == item:
                return e
    doc = grid_doc(ch["id"]) or grid.empty()
    for sr in (doc.get("series") or {}).values():
        for e in sr.get("episodes") or []:
            if str(e.get("id")) == item:
                return e
    for f in (doc.get("films") or {}).values():
        if str(f.get("id")) == item:
            return f
    return None


def studio_marks(ch, item, said=""):
    """Break marks in one programme (DASH-539): the length, the marks made by hand, and the places the channel's choice gives without
    them, so the screen can say what taking the marks off would bring back."""
    e = entry_by_id(ch, item)
    if not e:
        raise LookupError("That programme is not on this channel any more")
    length = float(e.get("dur") or 0)
    found = found_breaks()
    manual = sorted(float(x) for x in (found.item(item).get("manual") or []))
    how, per_30, per_film = place_choice(ch)
    auto = found.places(e, how, per_30, per_film, by_hand=False)
    detail = guide.episode_words(e)[:80]
    return {"cid": ch["id"], "item": str(item), "title": (e.get("title") or "Programme")[:120], "detail": detail, "length": length,
            "manual": manual, "auto": auto, "how": PLACE_HOW.get(how, ""), "inside_on": bool(int(ch.get("mid_break_seconds") or 0)),
            "searched": found.known(item), "edge": marks.EDGE, "apart": marks.APART, "most": marks.MOST, "said": said}


def studio_marks_op(body):
    """One change to the break marks in a programme: add, move, remove, or clear (the automatic places come back)."""
    ch = find(state(), str(body.get("cid") or ""))
    if not ch:
        raise ValueError("That channel has gone")
    item = str(body.get("item") or "")
    e = entry_by_id(ch, item)
    if not e:
        raise ValueError("That programme is not on this channel any more")
    length = float(e.get("dur") or 0)
    found = found_breaks()
    now = sorted(float(x) for x in (found.item(item).get("manual") or []))
    what = str(body.get("what") or "")

    def typed(key):
        v = body.get(key)
        got = v if isinstance(v, (int, float)) and not isinstance(v, bool) else marks.seconds_of(v)
        if got is None:
            raise marks.MarkError("Enter the time as minutes and seconds, such as 12:30, or hours, minutes and seconds, such as 1:05:00")
        return float(got)

    if what == "add":
        at = typed("at")
        new, said = marks.add(now, at, length), f"Break added at {marks.words(at)}"
    elif what == "move":
        at, to = typed("from"), typed("at")
        new, said = marks.move(now, at, to, length), f"Break moved from {marks.words(at)} to {marks.words(to)}"
    elif what == "remove":
        at = typed("at")
        new = marks.remove(now, at)
        said = f"Break at {marks.words(at)} removed" + ("" if new else ". The automatic places are used again")
    elif what == "clear":
        new, said = [], "Every break mark is off. The automatic places are used again"
    else:
        raise ValueError("That change is not known")
    found.set_manual(item, new)
    refresh_soon(ch["id"])
    return studio_marks(ch, item, said)


# Adverts from a YouTube address, fetched by Youtarr (DASH-544, phase 4b) ----------------------------------------------------------------
WEBADS_OPS = ("youtarr_set", "web_advert_add", "web_advert_remove", "web_advert_again")
YOUTARR_KEY = "youtarr-key"  # the download key, in its own file, readable by the plug-in only, never sent back to a page


def youtarr_key():
    try:
        with open(os.path.join(sbplugin.DATA, YOUTARR_KEY), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def webads_view(s, said=""):
    """What the Add a video address panel shows: whether Youtarr is connected, and each address with its state."""
    yt = s.get("youtarr") or {}
    names = {c["id"]: c["name"] for c in s["channels"]}
    rows = [{**{k: r.get(k) for k in ("id", "url", "vid", "title", "keep", "to", "status", "fetched", "dur", "added")},
             "words": youtarr.row_words(r), "for": "Network-wide" if r.get("to") == "station" else names.get(r.get("to"), "A channel that has gone")}
            for r in s.get("web_adverts") or []]
    folder = yt.get("folder") or ""
    return {"connected": bool(yt.get("url") and youtarr_key() and folder), "url": yt.get("url") or "", "folder": folder,
            "folder_ready": bool(folder) and os.path.isdir(folder), "has_key": bool(youtarr_key()), "media_root": studiopacks.media_root(),
            "keep_choices": list(youtarr.KEEP_CHOICES), "rows": rows, "most": youtarr.MOST, "said": said}


def webads_op(op, body):
    """Connect Youtarr, add an address, take one off the list, or ask again. Nothing is fetched here: the quiet hours do that."""
    with _lock:
        s = state()
        if op == "youtarr_set":
            yt = s.setdefault("youtarr", {})
            yt["url"] = youtarr.clean_base(body.get("url"))
            yt["folder"] = studiopacks.safe_folder(studiopacks.media_root(), body.get("folder"))
            key = str(body.get("key") or "").strip()
            if key:
                if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{8,200}", key):
                    raise youtarr.AddressError("That is not a Youtarr key. Copy it again from Youtarr, in Settings, API Keys")
                path = os.path.join(sbplugin.DATA, YOUTARR_KEY)
                fd = os.open(path + ".part", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(key)
                os.replace(path + ".part", path)
            elif not youtarr_key():
                raise youtarr.AddressError("Enter Youtarr's download key")
            save(s)
            return webads_view(s, "Youtarr is connected. Addresses are fetched in the quiet hours")
        rows = s.setdefault("web_adverts", [])
        if op == "web_advert_add":
            if not (s.get("youtarr") or {}).get("url") or not youtarr_key():
                raise youtarr.AddressError("Connect Youtarr first")
            url = str(body.get("url") or "").strip()
            vid = youtarr.video_id(url)
            if any(r.get("vid") == vid for r in rows):
                raise youtarr.AddressError("That video is in the list already")
            if len(rows) >= youtarr.MOST:
                raise youtarr.AddressError(f"The list holds up to {youtarr.MOST} addresses. Take one off first")
            keep = int(body.get("keep") or 30)
            if keep not in youtarr.KEEP_CHOICES:
                raise youtarr.AddressError("Choose a length from the list")
            to = str(body.get("to") or "station")
            if to != "station" and not find(s, to):
                raise youtarr.AddressError("That channel has gone")
            rid = secrets.token_hex(4)
            rows.append({"id": rid, "url": url[:300], "vid": vid, "title": "", "keep": keep, "to": to, "status": "waiting", "added": int(time.time())})
            save(s)
            return {**webads_view(s, "Added. Youtarr fetches it in the next quiet hour"), "focus": rid}
        r = next((x for x in rows if x.get("id") == str(body.get("id") or "")), None)
        if not r:
            raise youtarr.AddressError("That address has gone. Refresh the list")
        if op == "web_advert_remove":
            s["web_adverts"] = [x for x in rows if x is not r]
            save(s)
            kept = " The advert made from it stays in the Adverts list" if r.get("clip") else ""
            return webads_view(s, f"Taken off the list.{kept}")
        r.update(status="waiting", why="")
        save(s)
        return webads_view(s, "It is asked for again in the next quiet hour")


def webads_job(now=None, limit_seconds=30 * 60):
    """In quiet hours: each waiting address is asked of Youtarr, and each one it has fetched is trimmed, levelled and added to the
    adverts, one at a time at the lowest priority, and never while anyone is watching."""
    now = time.time() if now is None else now
    s = state()
    yt, key = s.get("youtarr") or {}, youtarr_key()
    rows = [r for r in s.get("web_adverts") or [] if r.get("status") in ("waiting", "asked")]
    if not rows:
        return {"said": "No video addresses to fetch"}
    if not (yt.get("url") and key):
        return {"said": "Youtarr is not connected, so video addresses wait"}
    asked, added, failed, began = 0, 0, 0, time.monotonic()
    for r in rows:
        if time.monotonic() - began > limit_seconds or sbplugin.holding() or someone_watching():
            break
        change = {}
        if r["status"] == "waiting":
            ok, why = youtarr.ask(yt["url"], key, r["url"])
            change = {"status": "asked", "asked": int(now), "why": ""} if ok else {"status": "failed", "why": why}
            asked += ok
            failed += not ok
        else:
            path = youtarr.find_file(yt.get("folder") or "", r["vid"])
            if path:
                change = webads_take(r, path)
                added += change.get("status") == "ready"
                failed += change.get("status") == "failed"
            elif now - float(r.get("asked") or now) > youtarr.WAIT_DAYS * 86400:
                change = {"status": "failed", "why": f"Youtarr has not fetched it after {youtarr.WAIT_DAYS} days. Youtarr's own page says why"}
                failed += 1
        if change:
            with _lock:
                s2 = state()
                for x in s2.get("web_adverts") or []:
                    if x.get("id") == r["id"]:
                        x.update(change)
                save(s2)
    said = f"Asked Youtarr for {sbplugin.plural(asked, 'video')}, added {sbplugin.plural(added, 'advert')}"
    return {"said": (said + (f", {failed} not fetched" if failed else ""))[:200]}


def webads_take(r, path):
    """A video Youtarr has fetched: its first seconds, levelled, made into one of the adverts (add_clip_file, as an upload is)."""
    tmp = os.path.join(sbplugin.DATA, "tmp-web-advert.mp4")
    title = r.get("title") or youtarr.title_from(path, r["vid"])
    p = subprocess.run(youtarr.trim_args(path, tmp, r.get("keep") or 30), capture_output=True, timeout=1800, check=False, preexec_fn=lambda: os.nice(19))
    if p.returncode or not os.path.isfile(tmp):
        with contextlib.suppress(OSError):
            os.remove(tmp)
        return {"status": "failed", "why": "FFmpeg could not read the file Youtarr fetched"}
    try:
        name = re.sub(r"[^\w .()&-]", "", title)[:60].strip() or r["vid"]
        with open(tmp, "rb") as f, _lock:
            s = state()
            holder = studio_holder(s, r.get("to") or "station") if (r.get("to") == "station" or find(s, r.get("to"))) else studio_holder(s, "station")
            add_clip_file(holder, "extras", f"{name} [{r['vid']}].mp4", os.path.getsize(tmp), f)
            save(s)
        dur, _, _ = probe_seconds(tmp)
        return {"status": "ready", "title": title, "fetched": int(time.time()), "dur": round(dur, 1), "clip": True, "why": ""}
    except (ValueError, OSError) as e:
        return {"status": "failed", "why": str(e)[:160]}
    finally:
        with contextlib.suppress(OSError):
            os.remove(tmp)


def studio_op(body):
    """One change from the studio: a model change (model.change), or going back to the old settings."""
    global _mig
    op = str(body.get("op") or "")
    if op == "marks":
        try:
            return studio_marks_op(body)
        except marks.MarkError as e:
            raise ValueError(str(e)) from None
    if op in WEBADS_OPS:
        return webads_op(op, body)
    if op == "grid":  # one change to the week grid or Shows at set times: the old grid page's own operation, so both write the same files
        args = body.get("args") if isinstance(body.get("args"), dict) else {}
        return grid_op(args)
    if op == "breakgrid":  # one change to a break grid: the old page's own operation (breaks_op)
        args = body.get("args") if isinstance(body.get("args"), dict) else {}
        breaks_op(args)
        return {"said": "Saved"}
    if op in ("style", "music", "files"):  # the old pages' own operations, so both read and write the same files (phase 4)
        args = body.get("args") if isinstance(body.get("args"), dict) else {}
        if op == "files":
            return files_op(args)
        if op == "music":
            return musicpage.op(args)
        if args.get("op") == "use":  # a new design is read for flashing and loudness before it can be chosen
            built = pack.load(os.path.join(stylepage.kit_dir(str(args.get("kit") or "")), "pack"))
            if built:
                guards.allow(built, bool(body.get("confirm")))
        return stylepage.op(args)
    if op in DESIGN_OPS:
        return studio_design_op(op, body)
    if op == "pack_choose":
        return studio_pack_choose(body)
    if op == "handoff_use":
        return studio_handoff_use(str(body.get("name") or ""), bool(body.get("confirm")))
    if op == "handoff_remove":
        handoff.remove(str(body.get("name") or ""))
        return {"said": "That pack was taken out of the hand-off folder"}
    if op == "example_make":
        make_example(use=False)
        return {"said": "Making the example pack at the lowest priority: about 2 minutes" if not load_pack("example") else "The example pack is ready"}
    if op == "guard":
        p = studio_pack_by_id(str(body.get("pack") or ""))
        got = guards.get(p, fresh=True)
        return {"said": "Checked for flashing and loudness: nothing to change" if got["ok"] else "Checked: " + guards.words(got), "guard": got}
    if op == "mount":
        return studio_mount(body)
    if op == "troubleshoot":  # Troubleshoot a channel (1.0.1): on demand only, FFmpeg runs once for a few seconds
        return studio_troubleshoot(str(body.get("id") or ""))
    if op == "tracks":  # a channel's sound and subtitle rules (1.0.1)
        with _lock:
            s = state()
            ch = find(s, str(body.get("id") or ""))
            if not ch:
                raise model.ModelError("That channel has gone")
            try:
                ch["tracks"] = playback.clean(body.get("rules"))
            except ValueError as e:
                raise model.ModelError(str(e)) from None
            if not ch["tracks"]:
                ch.pop("tracks")
            save(s)
        return {"said": str(body.get("said") or "Sound and subtitle rules saved")[:120]}
    if op in ("folders_set", "folders_create"):
        return studio_folders_op(op, body)
    with _lock:
        if op == "revert":
            said = migrate.revert(sbplugin.DATA)
            _mig = {"state": "reverted"}
            _saves[0] += 1
            return {"said": said}
        if op == "again":
            said = migrate.again(sbplugin.DATA)
            _mig = {}
            _saves[0] += 1
            return {"said": said}
        s = state()
        if op == "channel":  # the timing of one channel: order, start_on, break_seconds, mid_break_seconds
            ch = find(s, str(body.get("id") or ""))
            key = str(body.get("key") or "")
            if not ch:
                raise model.ModelError("That channel has gone")
            if key not in ("order", "run", "parts", "cooldown", "start_on", "break_seconds", "mid_break_seconds", "place_how", "breaks_per_30", "breaks_per_film"):
                raise model.ModelError("That cannot be changed here")
            allowed = {"order": ORDERS, "run": IN_A_ROW, "parts": PARTS, "cooldown": COOLDOWN, "start_on": START_ON, "break_seconds": BREAKS, "mid_break_seconds": MID_BREAKS,
                       "place_how": PLACE_HOW, "breaks_per_30": PER_30, "breaks_per_film": PER_FILM}[key]
            if str(body.get("value")) not in allowed:
                raise model.ModelError("That is not one of the choices")
            choose(ch, key, body.get("value"))
            save(s)
            refresh_soon(ch["id"])
            return {"said": "Saved"}
        if op in CHANNEL_OPS:
            return studio_channel_op(s, op, body)
        if op in ("rule_add", "rule_remove", "rules_match"):
            return studio_rule_op(s, op, body)
        if op in ("dated_add", "dated_remove", "dated_order"):
            return studio_dated_op(s, op, body)
        if op == "preset_make":
            return preset_make(s, body)
        if op == "setup":
            return setup_make(s, body)
        if op == "series_run":  # how many episodes of one series play in a row on a channel (DASH-853); "" follows the channel
            return series_run(s, body)
        said = model.change(s, body)
        save(s)
        return {"said": said}


# Managing channels (DASH-772): the studio's own way to add, rename, number, put in order, turn off and remove a channel, choose what it
# shows, and set its own logo and colour. Each is one change, saved at once, in the same file the stream reads.
CHANNEL_OPS = ("channel_add", "channel_set", "channel_order", "channel_remove", "logo_remove", "source_add", "source_remove", "source_order")
LOGO_TYPES = (".png",)
LOGO_MOST = 2 * 1024 * 1024


def series_run(s, body):
    """Sets one series' own number of episodes in a row on a channel, or clears it ("") so it follows the channel's setting."""
    ch = find(s, str(body.get("id") or ""))
    sid, v = str(body.get("series") or "")[:64], str(body.get("value") if body.get("value") is not None else "")
    if not ch or not sid:
        raise model.ModelError("That channel or series has gone")
    if v and v not in IN_A_ROW:
        raise model.ModelError("That is not one of the choices")
    runs = ch.setdefault("runs", {})
    if v:
        runs[sid] = int(v)
    else:
        runs.pop(sid, None)
    if not runs:
        ch.pop("runs")
    save(s)
    refresh_soon(ch["id"])
    return {"said": f"In a row: {v}, saved" if v else f"In a row: the channel's setting ({ch.get('run') or 1}), saved"}


def make_choices(kind, words):
    """The choices for one preset question (DASH-843): [{"id", "label", "detail"}], up to 60."""
    if kind == "person":
        rows = library.people(jf, words)
    elif kind == "studio":
        rows = library.studios(jf, words)
    else:
        rows = library.browse(jf, "genre" if kind == "film_genre" else kind, words, 0, 60)[0]
    out = [{"id": str(i), "label": str(t)[:120], "detail": str(d)[:120]} for i, t, d in rows]
    if kind == "film_genre" and not words:
        out.insert(0, {"id": presets.ALL_FILMS, "label": "All films", "detail": "Every film in your library"})
    return out


def preset_make(s, body):
    """Makes a channel from a preset (DASH-843): a new channel whose line-up, order, episodes in a row and start times the preset fills
    in. Everything is an ordinary setting, changed afterwards as any other. Returns its id. Raises ModelError in words."""
    try:
        made = presets.build(str(body.get("preset") or ""), body.get("choice"), body.get("choice_name"))
    except presets.PresetError as e:
        raise model.ModelError(str(e)) from None
    name = str(body.get("name") or "").strip()[:40] or made["name"]
    ch = new_channel(s, name)
    s["channels"].append(ch)
    ch["number_set"] = _channel_number(body.get("number"), s, ch)
    ch.update({"sources": made["sources"], "order": made["order"], "run": made["run"], "start_on": made["start_on"], "parts": made["parts"]})
    if made["rules"]:
        ch["rules"] = made["rules"]
    save(s)
    refresh_soon(ch["id"])
    later_jellyfin()
    return {"said": f"Made {ch['name']}. Change anything on it as on any other channel", "id": ch["id"]}


def setup_packs():
    """The packs a new network can start from: those the station already has (the wizard never makes one)."""
    return [pid for pid in ("example", "station") if load_pack(pid)]


def setup_ready():
    """The ready check (DASH-854), read when the wizard opens: Jellyfin added in Starboard, the address Jellyfin reaches this plug-in
    at, and Jellyfin answering. Each item that is not ready says what to do, so nothing fails at the end."""
    sb = str(os.environ.get("STARBOARD_URL") or "").rstrip("/")
    c = jf_conf()
    added = bool(c.get("url") and c.get("api_key"))
    answers = False
    if added:
        try:
            jf("/System/Info/Public")
            answers = True
        except (LookupError, urllib.error.URLError, OSError, ValueError):
            answers = False
    return [
        {"id": "jellyfin", "ok": added, "title": "Jellyfin is added in Starboard",
         "text": "Add Jellyfin in Starboard: Settings, Apps. The channels play in Jellyfin's Live TV.", "fix": f"{sb}/settings/apps" if sb else ""},
        {"id": "address", "ok": bool(address()), "title": "The plug-in knows its address", "text": NO_ADDRESS, "fix": ""},
        {"id": "answers", "ok": answers, "title": "Jellyfin answers",
         "text": "Jellyfin did not answer. Check that it is running, then select Check again.", "fix": ""},
    ]


def setup_fill():
    """Fill it for me: three small reads of Jellyfin (how many films, the genres with their counts, the decades), then wizard.fill."""
    films = library.browse(jf, "film", "", 0, 1)[1]
    decades = [int(x) for x, _, _ in library.browse(jf, "decade", "", 0, 30)[0]]
    return wizard.fill(films, library.genre_counts(jf), decades)


def setup_timing():
    return studiopage.timing(START_ON, BREAKS, MID_BREAKS, IN_A_ROW, PARTS, COOLDOWN)


def setup_make(s, body):
    """Set up a channel or network (DASH-854): the whole draft from the wizard, made in one go with the changes the studio already has
    (model.change for networks and their settings, choose for a channel's timing and breaks), then saved once. The station was read
    from its file for this call, so when any part fails, SetupError names its step and nothing is kept. Returns the ids made."""
    nets = model.networks(s)
    plan = wizard.draft(body, networks=nets, most_networks=model.MOST_NETWORKS, timing=setup_timing(), fields=studiopage.fields()["fields"],
                        colours=COLOURS, packs_here=setup_packs())
    if plan["kind"] == "network":
        b = plan["network"]["branding"]
        try:
            model.change(s, {"op": "add_network", "name": plan["network"]["name"]})
            nid = s["networks"][-1]["id"]
            if b["pack"]:
                guards.allow(studio_pack_by_id(b["pack"]), False)
                model.change(s, {"op": "set_pack", "id": nid, "pack": b["pack"]})
            for key, value in b["dog"].items():
                model.change(s, {"op": "set", "scope": "network", "id": nid, "key": key, "value": value})
        except ValueError as e:
            raise wizard.SetupError(str(e), "network" if "network" in str(e) else "branding") from None
    else:
        nid = plan["network"]
    made = []
    for i, c in enumerate(plan["channels"]):
        at = i if plan["kind"] == "network" else None
        ch = new_channel(s, c["name"])
        s["channels"].append(ch)
        try:
            ch["number_set"] = _channel_number(c["number"], s, ch)
        except model.ModelError as e:
            raise wizard.SetupError(str(e), "name", at) from None
        try:
            model.change(s, {"op": "set_network", "id": ch["id"], "network": nid})
            m = c["what"]["made"]
            if c["what"]["pick"]:
                pick_sources(ch, c["what"]["pick"])
            else:
                ch["sources"] = m["sources"]
                if m["rules"]:
                    ch["rules"] = m["rules"]
            for key, value in c["play"].items():
                choose(ch, key, value)
        except model.ModelError as e:
            raise wizard.SetupError(str(e), "shows", at) from None
        b = c["branding"]
        if b["pack"]:
            choose(ch, "pack", b["pack"])
        if b["colour"]:
            choose(ch, "colour", b["colour"])
        for key, value in b["dog"].items():
            try:
                model.change(s, {"op": "set", "scope": "channel", "id": ch["id"], "key": key, "value": value})
            except model.ModelError as e:
                raise wizard.SetupError(str(e), "branding", at) from None
        for key, value in c["breaks"]["set"].items():
            choose(ch, key, value)
        if c["breaks"]["grids"]:
            ch["break_grids"] = c["breaks"]["grids"]
        if c["tracks"]:
            ch["tracks"] = c["tracks"]
        made.append(ch)
    save(s)
    for ch in made:
        refresh_soon(ch["id"])
    later_jellyfin()
    if plan["kind"] == "network":
        names = ", ".join(c["name"] for c in made[:-1]) + (f" and {made[-1]['name']}" if len(made) > 1 else made[-1]["name"])
        said = f"Made {plan['network']['name']} with {len(made)} channel{'s' if len(made) > 1 else ''}: {names}"
    else:
        said = f"Made {made[0]['name']}. Change anything on it as on any other channel"
    return {"said": said[:200], "ids": [c["id"] for c in made], "network": nid}


def studio_dated_op(s, op, body):
    """Adds, removes or puts in order a channel's schedules by date (DASH-851). Each has its own week grid; a new one starts as a copy
    of the usual week, so it can be changed from there. Raises ModelError in words."""
    ch = find(s, str(body.get("id") or ""))
    if not ch:
        raise model.ModelError("That channel has gone")
    dated = ch.setdefault("dated", [])
    if op == "dated_add":
        if len(dated) >= grid.MOST_DATED:
            raise model.ModelError(f"A channel has up to {grid.MOST_DATED} schedules by date. Remove one first")
        name = str(body.get("name") or "").strip()[:40]
        if not name:
            raise model.ModelError("Give the schedule a name, such as Christmas")
        if any(d["name"].lower() == name.lower() for d in dated):
            raise model.ModelError(f"This channel has a schedule called {name} already")
        try:
            when = grid.check_when(body.get("when"))
        except grid.GridError as e:
            raise model.ModelError(str(e)) from None
        d = {"id": secrets.token_hex(3), "name": name, "when": when}
        usual = grid_doc(ch["id"])
        if usual and usual.get("slots") and body.get("copy", True):
            grid.store(grid_folder(), ch["id"], {k: v for k, v in usual.items() if k not in ("suggested", "note")}, variant_of(d))
        dated.append(d)
        said = f"Added {name}: {grid.when_words(when)}"
    elif op == "dated_remove":
        d = next((x for x in dated if x["id"] == str(body.get("dated") or "")), None)
        if not d:
            raise model.ModelError("That schedule is not on this channel any more")
        dated.remove(d)
        for kind in ("", "draft", "prev"):
            grid.drop(grid_folder(), ch["id"], vkind(variant_of(d), kind))
        said = f"Removed {d['name']}. On its days the usual week plays"
    else:
        ids = [str(i) for i in body.get("order") or []]
        if sorted(ids) != sorted(d["id"] for d in dated):
            raise model.ModelError("The list changed. Open it again")
        by = {d["id"]: d for d in dated}
        dated[:] = [by[i] for i in ids]
        said = "Order saved. When two match a day, the first plays"
    if not dated:
        ch.pop("dated", None)
    save(s)
    later_jellyfin()
    return {"said": said, "dated": dated_view(ch)}


def studio_channel_facts(s, ch):
    """What the channel list and Basics show about one channel: its number (and whether you set it), on or off air, its colour, its own logo."""
    own = os.path.isfile(os.path.join(sbplugin.DATA, LOGOS, f"{ch['id']}.png"))
    return {"number": number(s, ch), "number_set": int(ch.get("number_set") or 0), "on": bool(ch.get("on", True)), "sources": len(ch.get("sources") or []),
            "colour": str(ch.get("colour") or ""), "colour_name": COLOURS.get(str(ch.get("colour") or ""), ""), "own_logo": own,
            "colours": [{"value": k, "label": v} for k, v in COLOURS.items()]}


def studio_sources(ch):
    """What a channel shows, in order, with a note on any that Jellyfin no longer has."""
    out = [{"kind": x["kind"], "kind_word": library.KINDS.get(x["kind"], "Source"), "id": str(x["id"]), "name": str(x.get("name") or x["id"])[:120],
            "detail": str(x.get("detail") or "")[:160], "missing": False} for x in ch.get("sources") or []]
    ids = [x["id"] for x in out if x["kind"] not in ("genre", "decade") and library.ID.match(x["id"])]
    if ids:
        try:
            found = library.names(jf, ids)
            for x in out:
                if x["id"] in ids and x["id"] not in found:
                    x["missing"] = True
        except (LookupError, urllib.error.URLError, OSError, ValueError):
            pass  # Jellyfin is not answering: nothing is marked missing on a guess
    return {"id": ch["id"], "name": ch["name"], "sources": out, "kinds": [{"value": k, "label": v} for k, v in PICK_KINDS], **studio_rules(ch)}


def studio_rules(ch):
    """A channel's rules for what it shows (DASH-844), in words, with the fields a rule can be about."""
    return {"rules": [{**r, "words": library.rule_words(r)} for r in ch.get("rules") or []], "match": str(ch.get("rules_match") or "all"),
            "most_rules": library.MOST_RULES,
            "rule_fields": [{"value": k, "label": f["label"], "ops": [{"value": o, "label": w} for o, w in f["ops"].items()], "kind": f["value"],
                             **({"choices": [{"value": c, "label": w} for c, w in f["choices"].items()]} if f["value"] == "choice" else {}),
                             **({"unit": f["unit"], "min": f["min"], "max": f["max"]} if f["value"] == "number" else {}),
                             **({"hint": f["hint"]} if f.get("hint") else {})} for k, f in library.RULE_FIELDS.items()]}


def studio_rule_op(s, op, body):
    """Adds or removes one rule, or chooses whether a programme must match every rule or any (DASH-844). Raises ModelError in words."""
    ch = find(s, str(body.get("id") or ""))
    if not ch:
        raise model.ModelError("That channel has gone")
    rules = ch.setdefault("rules", [])
    if op == "rule_add":
        if len(rules) >= library.MOST_RULES:
            raise model.ModelError(f"A channel has up to {library.MOST_RULES} rules. Remove one first")
        try:
            r = library.check_rule({"field": body.get("field"), "op": body.get("compare"), "value": body.get("value")})
        except ValueError as e:
            raise model.ModelError(str(e)) from None
        if r in rules:
            raise model.ModelError("This channel has that rule already")
        rules.append(r)
        said = f"Added the rule: {library.rule_words(r)}"
    elif op == "rule_remove":
        i = body.get("index") if isinstance(body.get("index"), int) else -1
        if not 0 <= i < len(rules):
            raise model.ModelError("That rule is not on this channel any more")
        said = f"Removed the rule: {library.rule_words(rules.pop(i))}"
    else:
        v = str(body.get("value") or "")
        if v not in ("all", "any"):
            raise model.ModelError("Choose every rule or any rule")
        ch["rules_match"] = v
        said = "Shows what matches " + ("every rule" if v == "all" else "any rule") + ", saved"
    if not rules:
        ch.pop("rules", None)
    save(s)
    refresh_soon(ch["id"])
    return {"said": said, **studio_rules(ch)}


def _channel_number(raw, s, ch=None):
    """A number from 1 to 9999 or 0 for none, refusing one another channel already has."""
    v = str(raw if raw is not None else "").strip()
    if not v:
        return 0
    if not (v.isdigit() and 1 <= int(v) <= 9999):
        raise model.ModelError("Use a whole number from 1 to 9999, or leave it empty")
    for c in s["channels"]:
        if c is not ch and number(s, c) == int(v):
            raise model.ModelError(f"{v} is already used by {c['name']}. Choose another number, or leave it empty.")
    return int(v)


def studio_channel_op(s, op, body):
    """One change to a channel or the list of channels (under the lock). Raises ModelError in plain words."""
    if op == "channel_add":
        name = str(body.get("name") or "").strip()[:40]
        if not name:
            raise model.ModelError("Give the channel a name")
        ch = new_channel(s, name)
        s["channels"].append(ch)
        ch["number_set"] = _channel_number(body.get("number"), s, ch)
        save(s)
        later_jellyfin()
        return {"said": f"Added {ch['name']}", "id": ch["id"]}
    if op == "channel_order":
        ids = [str(i) for i in body.get("order") or []]
        if sorted(ids) != sorted(c["id"] for c in s["channels"]):
            raise model.ModelError("The list of channels changed. Open the list again")
        by = {c["id"]: c for c in s["channels"]}
        s["channels"][:] = [by[i] for i in ids]
        save(s)
        later_jellyfin()
        return {"said": "Order saved", "numbers": {c["id"]: number(s, c) for c in s["channels"]}}
    ch = find(s, str(body.get("id") or ""))
    if not ch:
        raise model.ModelError("That channel has gone")
    if op == "channel_set":
        key, value = str(body.get("key") or ""), body.get("value")
        if key == "name":
            name = str(value or "").strip()[:40]
            if not name:
                raise model.ModelError("Give the channel a name")
            ch["name"] = name
            said = f"Name: saved"
        elif key == "number":
            ch["number_set"] = _channel_number(value, s, ch)
            said = f"Number: {number(s, ch)}, saved" if ch["number_set"] else f"Number: by its place ({number(s, ch)}), saved"
        elif key == "on":
            ch["on"] = bool(value)
            said = f"{ch['name']}: {'on' if ch['on'] else 'off'} air, saved"
        elif key == "colour":
            if str(value) not in COLOURS:
                raise model.ModelError("That is not one of the colours")
            ch["colour"] = str(value)
            said = f"Colour: {COLOURS[str(value)]}, saved"
        else:
            raise model.ModelError("That cannot be changed here")
        save(s)
        later_jellyfin()
        return {"said": said, **studio_channel_facts(s, ch), "name": ch["name"]}
    if op == "channel_remove":
        s["channels"].remove(ch)
        s["removed"] = (s["removed"] + [{**ch, "removed": int(time.time())}])[-10:]
        save(s)
        later_jellyfin()
        return {"said": f"{ch['name']} was removed"}
    if op == "logo_remove":
        with contextlib.suppress(OSError):
            os.remove(os.path.join(sbplugin.DATA, LOGOS, f"{ch['id']}.png"))
        return {"said": "The channel's own logo was removed. It uses the logo from its pack", **studio_channel_facts(s, ch)}
    srcs = ch.setdefault("sources", [])
    if op == "source_add" and isinstance(body.get("restore"), dict):  # Undo: the one that was removed, back in its place
        r = body["restore"]
        kind, iid = str(r.get("kind") or ""), str(r.get("id") or "")
        if kind not in dict(PICK_KINDS) or not iid or len(iid) > 80 or any(x["kind"] == kind and str(x["id"]) == iid for x in srcs):
            raise model.ModelError("That is on this channel already")
        srcs.insert(max(0, min(len(srcs), int(r.get("index") or 0))), {"kind": kind, "id": iid, "name": str(r.get("name") or iid)[:120]})
        said = f"Put back {srcs[max(0, min(len(srcs) - 1, int(r.get('index') or 0)))]['name']}"
    elif op == "source_add":
        said = pick_sources(ch, body.get("ids") or [])
    elif op == "source_remove":
        i = int(body.get("index") if isinstance(body.get("index"), int) else -1)
        if not 0 <= i < len(srcs):
            raise model.ModelError("That is not on this channel any more")
        gone = srcs.pop(i)
        said = f"Removed {gone.get('name')}"
    else:  # source_order
        order = [int(i) for i in body.get("order") or [] if isinstance(i, int)]
        if sorted(order) != list(range(len(srcs))):
            raise model.ModelError("The list changed. Open it again")
        srcs[:] = [srcs[i] for i in order]
        said = "Order saved"
    save(s)
    refresh_soon(ch["id"])
    return {"said": said}


def pick_sources(ch, ids):
    """Adds every ticked series, film, collection, playlist, genre or decade (up to 100 at once) to what the channel shows."""
    wanted = []
    for raw in [str(i) for i in ids][:100]:
        kind, _, iid = raw.partition(":")
        if kind not in dict(PICK_KINDS) or not iid or len(iid) > 80:
            continue
        if kind not in ("genre", "decade") and not library.ID.match(iid):
            continue
        if kind == "decade" and not re.fullmatch(r"(1[89]|20)[0-9]0", iid):
            continue
        if any(src["kind"] == kind and str(src["id"]) == iid for src in ch["sources"]) or (kind, iid) in wanted:
            continue
        wanted.append((kind, iid))
    if not wanted:
        raise model.ModelError("Tick at least one that is not on this channel already")
    found = library.names(jf, [iid for kind, iid in wanted if kind not in ("genre", "decade")])
    added = []
    for kind, iid in wanted:
        name = iid if kind == "genre" else f"The {iid}s" if kind == "decade" else found.get(iid)
        if not name:
            continue
        ch["sources"].append({"kind": kind, "id": iid, "name": name})
        added.append(name)
    if not added:
        raise model.ModelError("Jellyfin did not find the ones ticked. Open the picker again")
    words = ", ".join(added[:-1]) + f" and {added[-1]}" if len(added) > 1 else added[0]
    return f"Added {len(added)} to {ch['name']}: {words}"[:160]


def studio_pack_zip(to, filename, length, rfile):
    """Add a pack from a zip (DASH-773) for the station ("station") or for one channel (its id). The zip is saved, unpacked and checked in a
    work folder; the pack that is there stays until the new one has passed. A pack that fails changes nothing and is answered in full
    (ok false and every problem), not as an error, so the studio can list them."""
    s = state()
    if to == "station":
        name, owner = "station", None
    elif re.fullmatch(r"[0-9a-f]{8}", to or "") and find(s, to):
        name, owner = f"ch-{to}", find(s, to)
    else:
        raise ValueError("That channel has gone")
    work = os.path.join(sbplugin.DATA, PACKS, ".work")
    os.makedirs(work, exist_ok=True)
    if length > pack.MAX_ZIP:
        raise ValueError(f"Choose a zip of up to {pack.MAX_ZIP // (1024 * 1024)} MB")
    zpath, base = save_upload(filename, length, rfile, work, (".zip",), most=pack.MAX_ZIP)
    before = load_pack(name)
    try:
        got = pack.install_zip(zpath, pack_dir(name), work)
    except pack.PackError as e:
        problems = str(e).split("; ")[:12]
        sbplugin.keep("pack_check", {"at": int(time.time()), "file": base, "ok": False, "problems": problems, "notes": []})
        return {"ok": False, "file": base, "problems": problems, "said": f"{base} was not added: {len(problems)} problem{'' if len(problems) == 1 else 's'}"}
    finally:
        with contextlib.suppress(OSError):
            os.remove(zpath)
    _packs.pop(name, None)
    sbplugin.keep("pack_check", {"at": int(time.time()), "file": base, "ok": True, "problems": [], "notes": got["notes"]})
    with _lock:
        s = state()
        if owner is None:
            s["station_pack"] = "station"
            s.pop("pack_before_example", None)
        else:
            c = find(s, to)
            if c:
                c["pack"] = "own"
        save(s)
    new = load_pack(name)
    try:
        guard = guards.get(new, fresh=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        guard = None
    return {"ok": True, "file": base, "name": got["pack"]["name"], "summary": pack.summary(got["pack"]), "notes": got["notes"], "guard": guard,
            "replaced": (before or {}).get("name") or "", "target": "the station" if owner is None else owner["name"],
            "said": f"{got['pack']['name']} was added for {'the station' if owner is None else owner['name']}"}


class _Counting:
    """Counts the bytes read from a request body, so a refusal knows how much is left to read."""

    def __init__(self, f):
        self.f, self.n = f, 0

    def read(self, k=-1):
        got = self.f.read(k)
        self.n += len(got)
        return got


def studio_logo_upload(cid, name, length, rfile):
    """A channel's own logo (a PNG up to 2 MB), scaled to 256 pixels tall as the old page did, then shown from the studio's own route."""
    path, base = save_upload(name, length, rfile, os.path.join(tempfile.gettempdir(), "tv-station", "up"), LOGO_TYPES, most=LOGO_MOST)
    try:
        with _lock:
            ch = find(state(), cid)
            if not ch:
                raise ValueError("That channel has gone")
        out = safepath.inside(os.path.join(sbplugin.DATA, LOGOS), f"{ch['id']}.png")  # the stored id, never the text of the request
        os.makedirs(os.path.dirname(out), exist_ok=True)
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-vf", "scale=-1:256", "-frames:v", "1", "-y", out],
                           capture_output=True, timeout=30, check=False)
        if r.returncode != 0:
            raise ValueError(f"{base} could not be read as a picture. Choose a PNG")
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)
    return {"said": f"Logo: {base} saved", **studio_channel_facts(state(), find(state(), ch["id"]))}


DESIGN_OPS = ("design", "design_reset", "look", "look_reset", "look_all")


def _design_holders(s, scope, tid):
    """The channel (or None) and the network a part's choices are read from and written to."""
    if scope == "channel":
        ch = find(s, tid)
        if not ch:
            raise model.ModelError("That channel has gone")
        net = next((n for n in s.get("networks") or [] if n.get("id") == (ch.get("network") or model.MAIN)), None) or (s.get("networks") or [{}])[0]
        return ch, net
    net = next((n for n in s.get("networks") or [] if n.get("id") == tid), None)
    if not net:
        raise model.ModelError("That network has gone")
    return None, net


def studio_designs(s, scope, tid):
    """Each part's design and its logo and words, with where they come from, and the videos a part may use (phase 5)."""
    ch, net = _design_holders(s, scope, tid)
    parts = catalogue.resolve(net, ch) if scope == "channel" else catalogue.resolve(None, net)
    if scope == "network":  # a network's own choices read as its own; what it does not set is the pack's
        for p in parts:
            for k in ("design", "look"):
                if p[k]["origin"] == "channel":
                    p[k]["origin"] = "network"
    rows = filelist.rows(s, file_sizes(), plays.read(sbplugin.DATA))
    videos = sorted({str(r.get("title") or r["id"]) for r in rows if r.get("role") in ("idents", "clips", "extras", "psa")})[:200]
    return {"scope": scope, "id": tid, "parts": parts, "videos": videos}


def studio_design_op(op, body):
    """Choosing a design (or your own video) for a part, its logo and words, and putting either back (phase 5). A design
    also sets its part's plain movements to its closest one, so the stream shows something real until it draws the design."""
    scope = "network" if body.get("scope") == "network" else "channel"
    tid, aid = str(body.get("id") or ""), str(body.get("area") or "")
    with _lock:
        s = state()
        ch, net = _design_holders(s, scope, tid)
        holder = ch if scope == "channel" else net
        try:
            a = catalogue.area(aid) if op != "look_all" else None
            if op != "look_all" and not a:
                raise ValueError("That is not a part of the broadcast")
            if op == "design":
                value = catalogue.check_design(aid, body.get("design"))
                holder.setdefault("designs", {})[aid] = value
                move = catalogue.fallback(value)
                if catalogue.is_real(value):  # drawn on air by its own recipe: no plain movement on top of it
                    for key in catalogue.plain_keys(aid):
                        model.change(s, {"op": "reset", "scope": scope, "id": tid, "key": key})
                    move = None
                for key in catalogue.plain_keys(aid) if move else []:
                    model.change(s, {"op": "set", "scope": scope, "id": tid, "key": key, "value": move})
                name = "your own video" if value == catalogue.VIDEO else catalogue.BY_ID[value]["name"]
                said = f"{a['name']}: {name} chosen" + (". It is drawn on air as it is" if catalogue.is_real(value) else "") + (f". On air it uses the closest plain movement, {animate.MOVES[move][0].lower()}" if move and catalogue.plain_keys(aid) else "")
            elif op == "design_reset":
                (holder.get("designs") or {}).pop(aid, None)
                for key in catalogue.plain_keys(aid):
                    model.change(s, {"op": "reset", "scope": scope, "id": tid, "key": key})
                said = f"{a['name']}: back to the default"
            elif op == "look":
                holder.setdefault("looks", {})[aid] = catalogue.check_look(body.get("look"))
                said = f"{a['name']}: logo and words saved"
            elif op == "look_reset":
                (holder.get("looks") or {}).pop(aid, None)
                said = f"{a['name']}: logo and words back to the default"
            else:
                look = catalogue.check_look(body.get("look"))
                look.pop("video", None)
                looks = holder.setdefault("looks", {})
                for x in catalogue.AREA_IDS:
                    looks[x] = {**(looks.get(x) or {}), **look}
                said = "Logo and words used for all 7 parts"
        except ValueError as e:
            raise model.ModelError(str(e)) from None
        save(s)
        if ch:
            refresh_soon(ch["id"])
        return {"said": said}


PACK_ID = re.compile(r"^(station|example|ch-[0-9a-f]{8})$")


def studio_pack_by_id(pid):
    p = load_pack(pid) if PACK_ID.match(pid or "") else None
    if not p:
        raise model.ModelError("That pack is not here")
    return p


def studio_packs(s):
    """The gallery (phase 4): the plug-in's real packs (its own, the example, each channel's own), the packs waiting in the hand-off
    folder, the kits being made, and which network or channel uses what, with where each choice comes from."""
    nets = model.networks(s)
    first = nets[0].id if nets else ""
    cards, ids = [], []
    for pid, kind in [("station", "own"), ("example", "example")] + [(f"ch-{c['id']}", "channel") for c in s["channels"]]:
        p = load_pack(pid)
        if p:
            name = None
            if kind == "channel":
                owner = next(c for c in s["channels"] if f"ch-{c['id']}" == pid)
                name = f"{p['name']}, for {owner['name']}"
            cards.append(studiopacks.card(pid, kind, p, guards.cached(p), name))
            ids.append(pid)
    net_rows = []
    for n in nets:
        pid = n.pack or (s.get("station_pack") or "" if n.id == first else "")
        net_rows.append({"id": n.id, "name": n.name, "pack": pid if pid in ids else "", "pack_name": next((c["name"] for c in cards if c["id"] == pid), "None chosen")})
    chans = []
    for c in numbered(s):
        mode = c.get("pack") or ""
        net = next((x for x in net_rows if x["id"] == (c.get("network") or first)), net_rows[0] if net_rows else {"id": "", "pack": "", "pack_name": "None chosen", "name": ""})
        own = f"ch-{c['id']}" in ids
        eff = f"ch-{c['id']}" if mode == "own" and own else ("" if mode == "none" else net["pack"])
        chans.append({"id": c["id"], "name": c["name"], "network": net["id"], "mode": mode, "own_pack": own, "pack": eff,
                      "pack_name": next((x["name"] for x in cards if x["id"] == eff), "Plain: the channel name in the corner"),
                      "origin": "channel" if mode in ("own", "none") else "network"})
    for cd in cards:
        cd["used_by"] = [{"scope": "network", "id": n["id"], "name": n["name"]} for n in net_rows if n["pack"] == cd["id"]] + \
                        [{"scope": "channel", "id": c["id"], "name": c["name"]} for c in chans if c["pack"] == cd["id"] and c["origin"] == "channel"]
    handoff_rows = [studiopacks.handoff_card(i) for i in handoff.listing()]
    return {"packs": cards, "handoff": handoff_rows, "kits": stylepage.listing(), "networks": net_rows, "channels": chans,
            "network_tier_shown": len(nets) > 1, "example": {"making": bool(_example["making"]), "error": str(_example["error"] or ""), "made": bool(load_pack("example"))},
            "last_check": sbplugin.remember("pack_check", None) or {}, "playing": bool(stylepage._ctx["playing"]()),
            "moods": list(pool.MOODS), "tempos": list(pool.TEMPOS)}


def studio_pack_choose(body):
    """Choose a pack for a network (a pack's folder name, or none) or for a channel ("" follows its network, "none" is plain, "own" is
    its own pack). A pack is read for flashing and loudness first; a flashing warning needs confirm."""
    scope, target, pid, confirm = body.get("scope"), str(body.get("id") or ""), str(body.get("pack") or ""), bool(body.get("confirm"))
    if scope == "network" and pid:
        guards.allow(studio_pack_by_id(pid), confirm)
    if scope == "channel" and pid not in ("", "none", "own"):
        raise model.ModelError("That is not one of the choices")
    if scope == "channel" and pid == "own":
        guards.allow(studio_pack_by_id(f"ch-{target}"), confirm)
    with _lock:
        s = state()
        if scope == "network":
            said = model.change(s, {"op": "set_pack", "id": target, "pack": pid})
            if pid and model.networks(s)[0].id == target:
                s.pop("pack_before_example", None)
            words = "Pack chosen" if pid else "No pack: the channel name in the corner"
        elif scope == "channel":
            ch = find(s, target)
            if not ch:
                raise model.ModelError("That channel has gone")
            ch["pack"] = pid
            words = {"": "The channel follows its network's pack", "none": "The channel uses no pack", "own": "The channel uses its own pack"}[pid]
        else:
            raise model.ModelError("That cannot be changed here")
        save(s)
    return {"said": words}


def studio_handoff_use(name, confirm):
    """A pack from the hand-off folder: copied, checked, read for flashing and loudness in a candidate folder, and only then put in
    place of the station's pack. When a guard stops it, the zip stays in the hand-off folder."""
    work = os.path.join(sbplugin.DATA, PACKS, ".work")
    zcopy = handoff.take(name, work)
    cand = pack_dir(".candidate")
    shutil.rmtree(cand, ignore_errors=True)
    try:
        try:
            with sbplugin.working("a pack from another plug-in being checked"):
                got = handoff.install(zcopy, cand, work)
        except pack.PackError as e:
            sbplugin.keep("pack_check", {"at": int(time.time()), "file": name, "ok": False, "problems": str(e).split("; ")[:12], "notes": []})
            raise ValueError(f"{name} cannot be used: {e}"[:200]) from None
        p = pack.load(cand)
        guards.allow(p, confirm)
        with _lock:
            s = state()
            prev = pack_dir(".previous-station")
            shutil.rmtree(prev, ignore_errors=True)
            if os.path.isdir(pack_dir("station")):
                os.replace(pack_dir("station"), prev)
            os.replace(cand, pack_dir("station"))
            _packs.pop("station", None)
            s["station_pack"] = "station"
            s.pop("pack_before_example", None)
            if model.is_v2(s):
                s["networks"][0]["pack"] = "station"
            save(s)
        sbplugin.keep("pack_check", {"at": int(time.time()), "file": name, "ok": True, "problems": [], "notes": got["notes"]})
        handoff.remove(name)
    finally:
        with contextlib.suppress(OSError):
            os.remove(zcopy)
        shutil.rmtree(cand, ignore_errors=True)
    return {"said": f"{got['pack']['name']} is the station's pack: {pack.summary(got['pack']).lower()}"[:200]}


def studio_media(s, query):
    """The Media library's reads (phase 4): the old file lists page's own answer, with the buckets in plain words and what a server folder may be."""
    got = files_state(query)
    played = plays.read(sbplugin.DATA)
    for r in got["rows"]:
        r["plays"], r["last"] = int((played.get(r["key"]) or {}).get("n") or 0), int((played.get(r["key"]) or {}).get("last") or 0) or None
    rows = filelist.rows(s, file_sizes(), plays.read(sbplugin.DATA))
    sp = station_pack(s)
    buckets = []
    for b in studiopacks.BUCKETS:
        n = (len([c for c in s['channels'] if c['id'] in (s.get('media_folders') or {}).get('names', {})]) if b["id"] == "folders" else len([r for r in rows if r["role"] == b["role"]]) if b["role"] else len((sp or {}).get("bumpers") or []) if b["id"] == "bumpers" else len(musicpage.pool_tracks()))
        buckets.append({**b, "count": n})
    got["kinds"] = {b["role"]: b["name"] for b in studiopacks.BUCKETS if b["role"]}
    root = studiopacks.media_root()
    return {**got, "buckets": buckets, "mount": {"root": root, "ready": os.path.isdir(root), "most": studiopacks.MOUNT_MOST}}


def studio_holder(s, to):
    if to in ("", "station", "network"):
        return s.setdefault("shared", {"idents": [], "clips": []})
    ch = find(s, to)
    if not ch:
        raise ValueError("That channel has gone")
    return ch.setdefault("own", {"idents": [], "clips": [], "sources": []})


def studio_media_upload(role, to, name, length, rfile):
    """One file dropped or chosen in the Media library, kept for the station or one channel. The same function the old page's upload uses."""
    if role not in ("idents", "clips", "extras", "psa"):
        raise ValueError("That kind of file is not known")
    with _lock:
        s = state()
        said = add_clip_file(studio_holder(s, to), role, name, length, rfile)
        save(s)
    return {**studio_media(state(), {}), "said": said}


def studio_mount(body):
    """Server folder mounting (phase 4): the video files in a folder under the shared media folder are copied in, one at a time, through
    the same checks as an upload. The folder is never changed, and nothing outside the shared folder is read."""
    role, to = str(body.get("role") or ""), str(body.get("to") or "station")
    if role not in ("idents", "clips", "extras", "psa"):
        raise ValueError("That kind of file is not known")
    folder = studiopacks.safe_folder(studiopacks.media_root(), body.get("path"))
    files = studiopacks.folder_files(folder)
    if not files:
        raise ValueError("There are no video files in that folder")
    added, skipped = 0, []
    with sbplugin.working("files being added from a server folder"):
        for path in files:
            try:
                with open(path, "rb") as f, _lock:
                    s = state()
                    add_clip_file(studio_holder(s, to), role, os.path.basename(path), os.path.getsize(path), f)
                    save(s)
                added += 1
            except (ValueError, OSError) as e:
                skipped.append(f"{os.path.basename(path)}: {e}"[:200])
    said = f"Added {sbplugin.plural(added, 'file')} from {str(body.get('label') or 'the folder')[:40]}" + (f". Left out {len(skipped)}: {skipped[0]}" if skipped else "")
    return {**studio_media(state(), {}), "said": said, "skipped": skipped}


def studio_folders(s):
    """The folder structure (DASH-551): where it is kept, one row for Global and each channel, and what is missing."""
    mf = s.get("media_folders") or {}
    root = mf.get("root") or ""
    chans = [{"id": c["id"], "name": c["name"]} for c in numbered(s)]
    return {"root": root, "media_root": studiopacks.media_root(), "ready": os.path.isdir(studiopacks.media_root()), "sub": list(folders.SUB),
            "rows": folders.status(root, chans, mf.get("names") or {}) if root else [], "in_order": bool(root) and all(not r["missing"] and not r["renamed"] for r in folders.status(root, chans, mf.get("names") or {}))}


def studio_browse(path):
    """The folders directly inside a folder under the shared media folder, for choosing one (a file picker made of buttons)."""
    base = studiopacks.safe_folder(studiopacks.media_root(), path or studiopacks.media_root())
    root = os.path.realpath(studiopacks.media_root())
    subs = sorted(e.name for e in os.scandir(base) if e.is_dir(follow_symlinks=False) and not e.name.startswith("."))[:200]
    return {"path": base, "root": root, "up": os.path.dirname(base) if base != root else "", "folders": [{"name": n, "path": os.path.join(base, n)} for n in subs]}


def studio_folders_op(op, body):
    """Choose the folder (folders_set), or make what is missing and follow renamed channels (folders_create). Never moves or deletes."""
    with _lock:
        s = state()
        mf = s.setdefault("media_folders", {})
        if op == "folders_set":
            mf["root"] = studiopacks.safe_folder(studiopacks.media_root(), body.get("path"))
            mf.setdefault("names", {})
            save(s)
            return {"said": "The folder is chosen. Nothing was moved. Select Make the folders to add what is missing", **studio_folders(s)}
        if not mf.get("root"):
            raise ValueError("Choose a folder first")
        chans = [{"id": c["id"], "name": c["name"]} for c in numbered(s)]
        try:
            names, made, copied = folders.create(studiopacks.safe_folder(studiopacks.media_root(), mf["root"]), chans, mf.get("names") or {})
        except folders.FolderPlanError as e:
            raise ValueError(str(e)) from None
        mf["names"] = names
        save(s)
        words = f"Made {sbplugin.plural(made, 'folder')}" + (f". Copied {sbplugin.plural(len(copied), 'renamed channel folder')} to the new name; the old ones are still there" if copied else "")
        return {"said": words, **studio_folders(s)}


def studio_frame(key):
    """The first frame of one break file as a small PNG, made once and kept (DASH-546)."""
    role, _, fid = str(key).partition(":")
    if role not in filelist.KINDS:
        raise LookupError("Not found")
    s = state()
    rec = next((c for h in [s.get("shared") or {}] + [(x.get("own") or {}) for x in s["channels"]] for c in h.get(role) or [] if c["id"] == fid), None)
    src = str((rec or {}).get("src") or "")
    if not src.startswith("file:") or "/" in src[5:] or ".." in src[5:]:
        raise LookupError("Not found")
    video = os.path.join(sbplugin.DATA, CLIPS, src[5:])
    out = os.path.join(sbplugin.DATA, "frames", f"{hashlib.sha256(src.encode()).hexdigest()[:16]}.png")
    if not os.path.isfile(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", video, "-vf", "scale=-1:90", "-frames:v", "1", "-y", out], capture_output=True, timeout=30, check=False)
        if r.returncode or not os.path.isfile(out):
            raise LookupError("Not found")
    with open(out, "rb") as f:
        return f.read()


# Jellyfin -----------------------------------------------------------------------------------------------------------
def jf_conf():
    return sbplugin._json_file(os.path.join(sbplugin.RUN, "jellyfin.json"), {}) or {}


def jf(path, method=None, data=None):
    c = jf_conf()
    if not c.get("url") or not c.get("api_key"):
        raise LookupError("Starboard has no Jellyfin key to give yet: add Jellyfin in Settings, Apps")
    return sbplugin.fetch(c["url"].rstrip("/") + path, sbplugin.jellyfin_headers(c["api_key"]), data=data, method=method)


def refresh_channel(cid, now=None):
    """Reads the channel's programmes from Jellyfin again. A changed line-up starts at the end of the programme on air,
    so new episodes join at the next boundary and nobody watching sees a jump."""
    now = time.time() if now is None else now
    with _lock:
        s = state()
        ch = find(s, cid)
        if not ch:
            return "That channel has gone"
        sources = list(ch["sources"])
        rules, match = list(ch.get("rules") or []), str(ch.get("rules_match") or "all")
    entries = library.lineup(jf, sources, rules, match, now)
    entries, left_out = without_3d(entries)
    trailers = library.trailers(jf, entries) if ch.get("trailers") else []
    with _lock:
        s = state()
        ch = find(s, cid)
        if not ch:
            return "That channel has gone"
        ch["trailer_clips"] = trailers
        h = schedule.lineup_hash(entries) + f":{ch['order']}:{ch['run']}:{ch['start_on']}:{ch['break_seconds']}" + schedule.options_key(ch)
        if h != ch.get("lineup_hash"):
            ch["eras"] = schedule.new_era(ch, entries, now)
            ch["lineup_hash"] = h
        else:  # the same programmes: their details (such as which sound track, 0.5.5) are brought up to date in place
            schedule.refresh_details(ch.get("eras"), entries)
        ch["refreshed"] = int(now)
        save(s)
    later_jellyfin()
    return f"{ch['name']}: {sbplugin.plural(len(entries), 'programme')}" + (
        f", {sbplugin.plural(left_out, '3D film')} left out" if left_out else "")


def found_3d():
    """Films checked for 3D so far (three_d.py), in the plug-in's folder."""
    return three_d.Found(os.path.join(sbplugin.DATA, THREE_D_FILE))


def leave_out_3d(cfg=None):
    return truthy((cfg if cfg is not None else settings()).get("leave_out_3d"), True)


def is_3d(e, found=None):
    """Why a programme is 3D: what Jellyfin or its file name says, or what the quiet-hours check found; "" for 2D."""
    return e.get("three_d") or (found or found_3d()).how(e.get("id"))


def without_3d(entries, cfg=None):
    """The line-up without 3D films, unless Leave out 3D films is off; and how many were left out."""
    if not leave_out_3d(cfg):
        return entries, 0
    found = found_3d()
    keep = [e for e in entries if not is_3d(e, found)]
    return keep, len(entries) - len(keep)


def three_d_job(now=None, limit_seconds=40 * 60, most=None):
    """In quiet hours (0.5.5): each film on a channel checked once for 3D, at the lowest priority, at most `most` in a
    run, never while anyone is watching. A channel with a film found to be 3D is read again, so the film is left out."""
    if not leave_out_3d():
        return {"said": "Leave out 3D films is off, so films are not checked"}
    if not _promo_lock.acquire(blocking=False):
        return {"said": "Coming-up trailers are being made, so the check for 3D films waits for the next quiet hour"}
    try:
        return _three_d_run(limit_seconds, most or THREE_D_MOST)
    finally:
        _promo_lock.release()


def _three_d_run(limit_seconds, most):
    if someone_watching():
        return {"said": "Someone is watching, so the check for 3D films waits for the next quiet hour"}
    s = state()
    found = found_3d()
    todo, seen, where = [], set(), {}
    for ch in s["channels"]:
        eras = ch.get("eras") or []
        for e in (eras[-1].get("lineup") if eras else None) or []:
            if e.get("kind") != "Movie" or not e.get("id") or float(e.get("dur") or 0) < 20 * 60:
                continue
            where.setdefault(e["id"], set()).add(ch["id"])
            if e["id"] not in seen and not found.known(e["id"]) and not e.get("three_d"):
                seen.add(e["id"])
                todo.append(e)
    if not todo:
        return {"said": "Every film on the channels has been checked for 3D"}
    c = jf_conf()
    three_d.begin()
    looked, new, unread, stopped, began = 0, [], 0, "", time.monotonic()
    for e in todo[:most]:
        if time.monotonic() - began > limit_seconds or sbplugin.holding() or someone_watching():
            break
        try:
            how = three_d.look(c.get("url", ""), c.get("api_key", ""), e)
        except InterruptedError as err:
            stopped = str(err)
            break
        except OSError:
            how = None
        if how is None:
            unread += 1  # checked again in the next quiet hour
            continue
        found.put(e["id"], how)
        looked += 1
        if how:
            new.append(e)
    for cid in sorted({cid for e in new for cid in where.get(e["id"], ())}):
        refresh_soon(cid)
    said = f"Checked {sbplugin.plural(looked, 'film')} for 3D: {len(new)} 3D"
    if new:
        said += " (" + ", ".join(e.get("title") or "a film" for e in new[:3]) + (", and more" if len(new) > 3 else "") + "), left out"
    left = len(todo) - looked - unread
    if left > 0:
        said += f". {left} more in the next quiet hour"
    if unread:
        said += f". {sbplugin.plural(unread, 'film')} could not be read"
    if stopped:
        said += f". {stopped}"
    return {"said": said[:200]}


def refresh_soon(cid):
    if cid in _refreshing:
        return

    def run():
        try:
            with sbplugin.working("a channel refresh"):
                refresh_channel(cid)
        except Exception as e:  # noqa: BLE001 - kept for the card and the page
            sbplugin.keep("_error", {"at": time.time(), "text": f"{type(e).__name__}: {e}"[:200]})
        finally:
            _refreshing.discard(cid)
    _refreshing.add(cid)
    threading.Thread(target=run, daemon=True).start()


def refresh_all(body=None):
    said = []
    for ch in list(state()["channels"]):
        said.append(refresh_channel(ch["id"]))
        refresh_grid(ch["id"])
    sbplugin.clear_error()
    note = connect_jellyfin()
    got = guide_titles()
    if got:
        said.append(f"{sbplugin.plural(got, 'title')} read in the station's language")
    return {"said": ("; ".join(said) or "No channels yet") + (f". {note}" if note else "")[:160]}


def guide_titles(now=None):
    """In the nightly refresh (0.6.0): titles in the station's language for the programmes in the guide's days, so
    Jellyfin has them when it next reads the guide. Within titles.PER_HOUR; the rest wait for the next night or for
    the guide being read. Nothing for English. Returns how many were asked for."""
    cfg = settings()
    lang = language(cfg)
    if lang == tv_words.DEFAULT:
        return 0
    now = time.time() if now is None else now
    days = max(1, min(14, int(cfg.get("guide_days") or 7)))
    kept = titles_kept()
    for ch in state()["channels"]:
        if ch.get("on", True):
            kept.want([a["entry"] for a in sched_of(ch).airings(now, now + days * 86400, limit=600)], lang)
    return kept.work(stop=sbplugin.holding)


def address():
    """How Jellyfin reaches this plug-in: the setting when you gave one, else the address Starboard gives it on the
    home network (STARBOARD_HOME_ADDRESS, Starboard 0.23.0 and later), else the one learned when its page was opened."""
    a = str(settings().get("address") or "").strip().rstrip("/")
    given = str(os.environ.get("STARBOARD_HOME_ADDRESS") or "").strip().rstrip("/")
    return a or given or str((sbplugin.remember("learned", {}) or {}).get("address") or "")


def connect_jellyfin():
    """Adds the channel list and the guide to Jellyfin's Live TV, once, by address: the guide linked to this list only.
    Safe to run again; the owner's own tuners and guides are left alone."""
    base = address()
    if not base or not jf_conf().get("api_key"):
        return ""
    s = state()
    m3u_url, xml_url = f"{base}/t/{s['token']}/channels.m3u", f"{base}/t/{s['token']}/guide.xml"
    try:
        options = jf("/System/Configuration/livetv") or {}
        tuners = {t.get("Url"): t for t in options.get("TunerHosts") or []}
        added = 0
        most = int(settings().get("most_at_once") or 2)
        if m3u_url not in tuners:
            jf("/LiveTv/TunerHosts", method="POST", data={"Type": "m3u", "Url": m3u_url, "FriendlyName": station_name(), "TunerCount": most,
                                                          "ImportFavoritesOnly": False, "AllowHWTranscoding": True,
                                                          "EnableStreamLooping": False, "IgnoreDts": True})
            added += 1
            options = jf("/System/Configuration/livetv") or {}
        host = next((t for t in options.get("TunerHosts") or [] if t.get("Url") == m3u_url), None)
        tuner = (host or {}).get("Id")
        if host and host.get("FriendlyName") != station_name():
            # The station was renamed (0.2.0): the tuner in Jellyfin's Live TV takes the new name. The same tuner,
            # changed in place, so its channels and guide stay as they are.
            jf("/LiveTv/TunerHosts", method="POST", data={**host, "FriendlyName": station_name()})
            added += 1
        sbplugin.keep("tuner_name", {"name": station_name()})
        if not any(g.get("Path") == xml_url for g in options.get("ListingProviders") or []):
            want = {"EnableAllTuners": False, "EnabledTuners": [tuner]} if tuner else {"EnableAllTuners": True}
            jf("/LiveTv/ListingProviders?validateListings=false&validateLogin=false", method="POST",
               data={"Type": "xmltv", "Path": xml_url, **want})
            added += 1
        if added:
            refresh_jellyfin_guide()
            return "Added to Jellyfin's Live TV"
        return ""
    except (urllib.error.URLError, OSError, ValueError, LookupError) as e:
        return f"Jellyfin did not take the channels: {getattr(e, 'reason', e)}"[:160]


def renamed():
    """True when the station's name is not the one Jellyfin's tuner was last given: Jellyfin is then told again."""
    return address() and (sbplugin.remember("tuner_name", {}) or {}).get("name") not in (None, station_name())


def guide_status(now=None):
    """When Jellyfin last read the guide, and how many programmes it had, in words (0.2.0)."""
    now = time.time() if now is None else now
    got = sbplugin.remember("guide_read", None) or {}
    if not got.get("at"):
        return ("Jellyfin has not read the guide yet. Select Refresh Jellyfin's guide in Actions, or wait: Jellyfin reads it about once a day."
                if address() else "Jellyfin has not read the guide yet: " + NO_ADDRESS[0].lower() + NO_ADDRESS[1:])
    when = dog.when_words(got["at"], now)
    when = when[0].lower() + when[1:] if when.startswith(("Today", "Tomorrow")) else f"on {when}"
    return (f"Jellyfin last read the guide {when}: "
            f"{sbplugin.plural(int(got.get('programmes') or 0), 'programme')} on {sbplugin.plural(int(got.get('channels') or 0), 'channel')}, "
            f"for {sbplugin.plural(int(got.get('days') or 0), 'day')}.")


def refresh_jellyfin_guide():
    tasks = jf("/ScheduledTasks?isHidden=false") or []
    task = next((t.get("Id") for t in tasks if t.get("Key") == "RefreshGuide"), None)
    if task:
        jf(f"/ScheduledTasks/Running/{task}", method="POST")


_later = {"timer": None}


def later_jellyfin():
    """After a change to the channels, Jellyfin reads the list and the guide again, once, a minute later."""
    t = _later["timer"]
    if t and t.is_alive():
        return

    def go():
        with contextlib.suppress(Exception):
            if not connect_jellyfin() and address():
                refresh_jellyfin_guide()
    _later["timer"] = threading.Timer(60, go)
    _later["timer"].daemon = True
    _later["timer"].start()


# What plays ---------------------------------------------------------------------------------------------------------
def clip_path(src):
    """The file for a clip: file:<name> in the clips folder, pack:<pack>/<path> in a broadcast pack, promo:<id>."""
    kind, _, rest = src.partition(":")
    if kind == "pack":
        name, _, rel = rest.partition("/")
        base = os.path.realpath(pack_dir(os.path.basename(name)))
        path = os.path.realpath(os.path.join(base, rel))
        if not path.startswith(base + os.sep):
            raise ValueError("Not a file in the pack")
        return path
    if kind == "promo":
        return os.path.join(sbplugin.DATA, PROMOS, re.sub(r"[^0-9a-f]", "", rest)[:20] + ".mp4")
    return os.path.join(sbplugin.DATA, CLIPS, os.path.basename(rest))


def pack_dir(name):
    return safepath.inside(os.path.join(sbplugin.DATA, PACKS), name)


_packs = {}


def load_pack(name):
    """A checked pack by its folder's name, read again only when its checked.json changes."""
    if not name:
        return None
    path = os.path.join(pack_dir(name), "checked.json")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None
    got = _packs.get(name)
    if not got or got[0] != mtime:
        got = (mtime, pack.load(pack_dir(name)))
        _packs[name] = got
    return got[1]


def station_pack(s):
    return load_pack(s.get("station_pack") or "")


def station_logo_for(s, design, cfg=None):
    """The station's logo for a promo (0.5.2): its pack's logo/dog.png, for a promo made with any other design (a
    channel's own pack, or a plain promo), unless Show the station's logo on promos is off. None for promos
    made with the station's own pack, whose design carries it already."""
    if not truthy((cfg or {}).get("promo_station_logo"), True):
        return None
    sp = station_pack(s)
    if not sp or not sp.get("dog"):
        return None
    if design and design.get("folder") and os.path.realpath(design["folder"]) == os.path.realpath(sp["folder"]):
        return None
    path = os.path.join(sp["folder"], sp["dog"])
    return path if os.path.isfile(path) else None


def channel_pack(s, ch):
    """The pack a channel uses: its own, the station's, or none."""
    mode = ch.get("pack") or ""
    if mode == "none":
        return None
    if mode == "own":
        own = load_pack(f"ch-{ch['id']}")
        if own:
            return own
    return station_pack(s)


def pack_name(p):
    return os.path.basename(p["folder"])


def opts_for(s, ch, cfg=None, pk=None):
    """Everything drawn on a channel: its own choices, the station's, then its broadcast pack's. With the design chosen for each part
    (opts["designs"], only those the stream draws) and the logo and words choices of each part (opts["looks"], phase 6)."""
    opts = model.channel_options(s, ch, pk, settings() if cfg is None else cfg)
    net = next((n for n in s.get("networks") or [] if n.get("id") == (ch or {}).get("network")), None) or next(iter(s.get("networks") or []), None)
    designs, looks = {}, {}
    for p in catalogue.resolve(net, ch):
        if catalogue.is_real(p["design"]["value"]):
            designs[p["id"]] = p["design"]["value"]
        looks[p["id"]] = p["look"]["value"]
    return {**opts, "designs": designs, "looks": looks}


def truthy(v, default=True):
    if v in (None, ""):
        return default
    return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")


def promo_design_key(s, ch, cfg=None):
    """Which design a channel's promos are made with now: its pack (promo.design_of), and the station's language when
    that is not English (0.6.0), so a change of language makes its promos again in the next quiet hours."""
    d = promo.design_of(promo_design(s, ch))
    lang = language(cfg)
    d = f"{d}|{lang}" if d and lang != tv_words.DEFAULT else d
    # 0.7.0: with Audio description on promos turned on, promos made without the voice are made again, and the other
    # way round. Turned off (as it is unless changed), the key is as it was, so an update alone keeps every promo.
    return f"{d}|ad" if d and promo_described(cfg) else d


def promo_described(cfg=None):
    """True when Audio description on promos is on (0.7.0); it is not unless changed."""
    return truthy((cfg if cfg is not None else settings()).get("promo_audio_description"), False)


def promo_clips(s, ch, cfg=None):
    """The promos a channel shows in its breaks: its own, and the other channels' unless that is off."""
    cfg = cfg or settings()
    others = truthy(cfg.get("promo_other"), True)
    on = {c["id"]: c for c in s["channels"] if c.get("on", True)}
    designs = {cid: promo_design_key(s, c, cfg) for cid, c in on.items()}
    out = []
    for p in s.get("promos") or []:
        if p.get("cid") not in on or (p["cid"] != ch["id"] and not others):
            continue
        if not promo.current(p, designs):  # made with a pack the channel no longer uses (0.5.1): not shown, made again
            continue
        out.append({"id": f"promo-{p['id']}", "src": f"promo:{p['id']}", "dur": float(p.get("dur") or 15), "title": f"Coming-up trailer: {p.get('title')}",
                    "has_audio": True, "airs": float(p.get("airs") or 0), "role": "promo", "cid": p["cid"]})
    return out


_lengths = {"seen": None, "said": set()}


def lengths_seen():
    """The length last seen for each clip (0.9.0, DASH-550), read once from lengths.json in the plug-in's folder."""
    if _lengths["seen"] is None:
        try:
            with open(os.path.join(sbplugin.DATA, "lengths.json")) as f:
                _lengths["seen"] = {str(k): float(v) for k, v in json.load(f).items()}
        except (OSError, ValueError, AttributeError):
            _lengths["seen"] = {}
    return _lengths["seen"]


def note_lengths(clips):
    """Keep each clip's length for the day one cannot be read, and say so in the log once for each clip. The file is only
    written when a length is new or has changed."""
    seen = lengths_seen()
    before = dict(seen)
    for line in schedule.remember_lengths(clips, seen):
        if line not in _lengths["said"]:
            _lengths["said"].add(line)
            print(line, flush=True)
    if seen != before:
        try:
            tmp = os.path.join(sbplugin.DATA, "lengths.json.tmp")
            with open(tmp, "w") as f:
                json.dump(seen, f)
            os.replace(tmp, os.path.join(sbplugin.DATA, "lengths.json"))
        except OSError:
            pass


def musicpage_sound(s, ch, p, ident):
    """0.20.0: the cut of a track chosen for this short title clip, played in place of the sound inside the clip."""
    got = musicpage.sound_for(s, ch, p, ident)
    return {"sound": got} if got else {}


def clips_for(s, ch, p=None, cfg=None):
    out = clips_made(s, ch, p, cfg)
    note_lengths(out)
    return out


def clips_made(s, ch, p=None, cfg=None):
    shared, own = s["shared"], ch.get("own") or {}
    idents = []
    if ch.get("idents") in ("own", "both"):
        idents += own.get("idents") or []
    if ch.get("idents") in ("shared", "both"):
        idents += shared.get("idents") or []
    fillers = list(ch.get("trailer_clips") or [])
    if ch.get("clips") in ("own", "both"):
        fillers += own.get("clips") or []
    if ch.get("clips") in ("shared", "both"):
        fillers += shared.get("clips") or []
    fillers += promo_clips(s, ch, cfg)
    extras = []  # 0.5.0: the owner's extra videos, one at random after the promos
    if (ch.get("extras") or "both") in ("own", "both"):
        extras += own.get("extras") or []
    if (ch.get("extras") or "both") in ("shared", "both"):
        extras += shared.get("extras") or []
    psa = []  # 0.9.0 (DASH-545): the owner's public service announcements, chosen in the grids like the extra videos
    if (ch.get("psa") or "both") in ("own", "both"):
        psa += own.get("psa") or []
    if (ch.get("psa") or "both") in ("shared", "both"):
        psa += shared.get("psa") or []
    out = {"idents": idents, "fillers": fillers, "sting": None, "random_idents": False, "holding": holding_for(s, ch), "bumpers": [],
           "extras": extras, "psa": psa}
    if p:
        name = pack_name(p)
        out["bumpers"] = [{"id": f"pk-{b['path']}", "src": f"pack:{name}/{b['path']}", "dur": b["dur"], "title": os.path.basename(b["path"]),
                           "has_audio": False} for b in p.get("bumpers") or []]
        if ch.get("idents") != "none" and p.get("idents"):
            out["idents"] = idents + [{"id": f"pk-{i['path']}", "src": f"pack:{name}/{i['path']}", "dur": i["dur"],
                                       "title": os.path.basename(i["path"]), "has_audio": i.get("has_audio", True), "gain": i.get("gain", 0),
                                       **musicpage_sound(s, ch, p, i)}
                                      for i in p["idents"]]
            out["random_idents"] = True  # a pack's idents always play in a random order
        if p.get("sting"):
            st = p["sting"]
            out["sting"] = {"id": "pk-sting", "src": f"pack:{name}/{st['path']}", "dur": st["dur"], "title": "The logo with music",
                            "has_audio": True, "gain": st.get("gain", 0)}
    return drawn_clips(s, ch, out)


def drawn_clips(s, ch, out):
    """Phase 7: a drawn design chosen for the Short title clip or the Break bumper takes the place of the clips of that part. It is
    drawn live on a flat colour by stream.py (no file, no cache, no sound of its own), as long as the design says."""
    net = next((n for n in s.get("networks") or [] if n.get("id") == (ch or {}).get("network")), None) or next(iter(s.get("networks") or []), None)
    for p in catalogue.resolve(net, ch):
        rec = overlays.load().get(p["design"]["value"])
        if rec and p["id"] in ("station_ident", "break_bumper"):
            key = "idents" if p["id"] == "station_ident" else "bumpers"
            out[key] = [{"id": f"dz-{rec['id']}", "src": f"design:{rec['id']}", "dur": float(rec["shown"]), "title": rec["name"], "has_audio": False}]
            if key == "idents":
                out["random_idents"] = False
    return out


def holding_for(s, ch):
    """The holding slide a channel's breaks end on (0.2.0): its own when it uses its own and has one, else the
    station's, else none; with the words over it. None when there is no slide, so the breaks end on cards as before."""
    mode = ch.get("holding_mode") or ""
    if mode == "none":
        return None
    h = (ch.get("holding") if mode == "own" else None) or s.get("holding")
    if not h:
        return None
    path = os.path.join(sbplugin.DATA, HOLDING, os.path.basename(h.get("file") or ""))
    if not os.path.isfile(path):
        return None
    words = ch.get("holding_words") or s.get("holding_words") or "countdown"
    return {"file": path, "still": bool(h.get("still")), "has_audio": bool(h.get("has_audio")), "gain": float(h.get("gain") or 0),
            "words": words if words in dog.HOLDING_WORDS else "countdown"}


def holding_words(h):
    if not h:
        return ""
    return f"{h.get('title') or 'A slide'}, " + ("a picture" if h.get("still") else f"a {round(h.get('dur') or 0)} second video")


def music_files(tracks):
    """Uploaded music that is still there, as promo.py takes it: [{"file", "gain"}]."""
    out = []
    for m in tracks or []:
        path = os.path.join(sbplugin.DATA, MUSIC, m.get("file") or "")
        if os.path.realpath(path).startswith(os.path.realpath(os.path.join(sbplugin.DATA, MUSIC)) + os.sep) and os.path.isfile(path):
            out.append({"file": path, "gain": float(m.get("gain") or 0)})
    return out


def back_files(backs):
    """Uploaded background loops that are still there, as promo.py takes them: [{"file", "still"}]."""
    out, top = [], os.path.realpath(os.path.join(sbplugin.DATA, BACKS))
    for b in backs or []:
        path = os.path.join(top, b.get("file") or "")
        if os.path.realpath(path).startswith(top + os.sep) and os.path.isfile(path):
            out.append({"file": path, "still": bool(b.get("still"))})
    return out


def promo_design(s, ch):
    """What a channel's promos are made with: its pack when the pack has a promo, else a plain design (the default
    layout on its colour) when there is music or a background loop uploaded for it or for the station (0.2.0, loops
    0.3.0), else nothing, so it has no promos."""
    pk = channel_pack(s, ch)
    if pk and pk.get("promo"):
        return pk
    if (music_files(ch.get("music")) or music_files(s.get("music")) or back_files(ch.get("promo_backgrounds"))
            or back_files(s.get("promo_backgrounds"))):
        return promo.plain_pack(ch.get("colour"))
    return None


def backgrounds_for(s, ch, design):
    """The background loops a promo chooses from (0.3.0): the channel's own and the station's uploaded loops, and the
    pack's promo background (None in the list, as promo.command takes it). With no loops uploaded, only the pack's."""
    pool = back_files(ch.get("promo_backgrounds")) + back_files(s.get("promo_backgrounds"))
    if (design or {}).get("promo", {}).get("background"):
        pool.append(None)
    return pool


def promo_seconds(cfg):
    """The setting Promo length (0.3.0): seconds, or None for what the pack says (15 unless it says otherwise)."""
    try:
        v = int(cfg.get("promo_seconds") or 0)
    except (TypeError, ValueError):
        return None
    return max(promo.SHORTEST, min(promo.LONGEST, v)) if v else None


def music_for(s, ch, design):
    use = s.get("music_use") or "both"
    got = promo.music_pool((design or {}).get("music"), (design or {}).get("folder") or "", music_files(ch.get("music")),
                           music_files(s.get("music")), use if use in MUSIC_USE else "both")
    return musicpage.trailer_files(s, ch) + got  # 0.20.0: tracks chosen from the music pool come first, as the channel's own do


def logo_file(cid, p=None):
    """The on-screen logo: the channel's own picture, else its broadcast pack's logo/dog.png."""
    own = os.path.join(sbplugin.DATA, LOGOS, f"{cid}.png")
    if os.path.isfile(own):
        return own
    if p and p.get("dog"):
        path = os.path.join(p["folder"], p["dog"])
        return path if os.path.isfile(path) else None
    return None


def pick_transition(p, seed, at):
    """The same transition for both halves of one cut: chosen from the boundary's time and the channel's seed."""
    tr = (p or {}).get("transitions") or []
    if not tr:
        return None
    t = tr[schedule.Rng(schedule.seed_of(seed, "cut", int(at))).below(len(tr))]
    return {"file": os.path.join(p["folder"], t["path"]), "dur": float(t["dur"]), "codec": t.get("codec", "")}


def found_breaks():
    """Breaks inside programmes found so far (breaks.py), in the plug-in's folder."""
    return breaks.Found(os.path.join(sbplugin.DATA, BREAKS_FILE))


def break_options(ch, opts):
    """What schedule.pieces_at needs to plan a channel's breaks."""
    out = {"seed": ch["seed"], "cards": opts["cards"], "ident_order": ch.get("ident_order", "in_order"),
           "fill_most": int(ch.get("per_break") or 3), "cid": ch["id"]}  # 0.5.0: each once, up to this many
    cool = cooldown_of(ch)
    if cool:  # DASH-845: a break item not shown for a while is chosen first, from the showings plays.py keeps
        out["cooldown"] = cool * 60
        out["last_shown"] = plays.last_shown(sbplugin.DATA)
    grids = {w: g for w in breakgrid.GRIDS if (g := breakgrid.grid_of(ch, w))}  # 0.8.0: a saved grid replaces the classic order
    if grids:
        out["grids"] = grids
    mid = int(ch.get("mid_break_seconds") or 0)
    if mid:
        found = found_breaks()
        how, per_30, per_film = place_choice(ch)
        out["mid_seconds"] = mid
        out["breaks_in"] = lambda e: found.places(e, how, per_30, per_film)  # reads the small file: nothing is run
    return out


def cooldown_of(ch):
    """Minutes before a break item is shown again when another can be (DASH-845): the channel's choice, else COOLDOWN_DEFAULT."""
    v = str(ch.get("cooldown", COOLDOWN_DEFAULT))
    return int(v) if v in COOLDOWN else int(COOLDOWN_DEFAULT)


def place_choice(ch):
    """Where and how many (0.8.0): At silence unless chosen, and the number automatic unless chosen."""
    how = ch.get("place_how") if ch.get("place_how") in PLACE_HOW else "silence"
    return how, int(ch.get("breaks_per_30") or 0), int(ch.get("breaks_per_film") or 0)


def breaks_job(now=None, limit_seconds=40 * 60, most=12):
    """In quiet hours (0.4.0): breaks inside programmes looked for, for channels with Breaks inside programmes on and
    the programmes they air in the next 48 hours, one at a time at the lowest priority, at most `most` in a run, and
    never while anyone is watching."""
    if not _promo_lock.acquire(blocking=False):
        return {"said": "Coming-up trailers are being made, so the search for breaks waits for the next quiet hour"}
    try:
        return _breaks_run(now, limit_seconds, most)
    finally:
        _promo_lock.release()


def _breaks_run(now, limit_seconds, most):
    now = time.time() if now is None else now
    if someone_watching():
        return {"said": "Someone is watching, so the search for breaks waits for the next quiet hour"}
    s = state()
    found = found_breaks()
    wanted, first = {}, {}
    for ch in s["channels"]:
        if not ch.get("on", True) or not int(ch.get("mid_break_seconds") or 0):
            continue
        how = place_choice(ch)[0]
        for a in sched_of(ch).airings(now, now + BREAKS_AHEAD, limit=400):
            e = a["entry"]
            if e.get("id") and float(e.get("dur") or 0) >= 15 * 60:
                wanted.setdefault(e["id"], (e, set()))[1].add(how)
                first.setdefault(e["id"], a["start"])
    # Each programme once for what its channels need: At set times needs no search at all (0.8.0).
    todo = [(first[i], e, tuple(sorted(m - {"times"}))) for i, (e, m) in wanted.items() if not found.has(i, m)]
    if not todo:
        return {"said": "Nothing new to check for breaks inside programmes"}
    todo.sort(key=lambda x: x[0])
    c = jf_conf()
    breaks.begin()
    looked, with_breaks, failed, began = 0, 0, "", time.monotonic()
    for _, e, methods in todo[:most]:
        if time.monotonic() - began > limit_seconds or sbplugin.holding() or someone_watching():
            break
        try:
            got = breaks.look(c.get("url", ""), c.get("api_key", ""), e, methods)
        except InterruptedError as err:
            failed = str(err)
            break
        except (OSError, ValueError) as err:
            failed = str(err)[:100]
            continue
        found.put_survey(e["id"], got)
        looked += 1
        with_breaks += any(got.get(k) for k in ("sil", "scn", "seg"))
    said = f"Checked {sbplugin.plural(looked, 'programme')}: {with_breaks} with breaks inside"
    if len(todo) > looked:
        said += f". {len(todo) - looked} more in the next quiet hour"
    if failed:
        said += f". Stopped: {failed}"
    return {"said": said[:200]}


def with_transitions(pieces, p, seed):
    """The pieces with a pack's transitions at each cut between programme and break. A transition's second half
    plays over the start of the programme and of the break, its first half over the end of each, and the cut is at
    its middle. The last half of a piece that ends on a cut becomes a piece of its own (its tail, with "tail_from"),
    so every FFmpeg run starts its transition at its own start and never holds frames waiting."""
    if not (p and p.get("transitions")) or not pieces:
        return pieces
    out = [dict(x) for x in pieces]
    prog = out[0]
    prog["trans_in_at"] = prog["airing"]["start"]
    if len(out) > 1:
        # Every cut between the programme (or a part of it, 0.4.0) and a break, and the start of the next programme.
        for x, y in zip(out, out[1:]):
            if (x["kind"] == "programme") != (y["kind"] == "programme"):
                x["trans_out_at"] = x["end"]
                y["trans_in_at"] = x["end"]
        out[-1]["trans_out_at"] = out[-1]["end"]
    else:
        prog["trans_out_at"] = prog["airing"]["end"]
    final = []
    for piece in out:
        at = piece.pop("trans_out_at", None)
        tr = pick_transition(p, seed, at) if at is not None else None
        half = tr["dur"] / 2 if tr else 0.0
        if tr and piece["end"] - half - piece["start"] > 1.0:
            final.append({**piece, "end": piece["end"] - half})
            tail = {k: v for k, v in piece.items() if k != "trans_in_at"}
            final.append({**tail, "tail_from": piece["end"] - half, "trans_out_at": at})
        else:
            final.append(piece)
    return final


def _art_ok(url, key):
    try:
        req = urllib.request.Request(url, method="HEAD", headers=sbplugin.jellyfin_headers(key))
        with urllib.request.urlopen(req, timeout=3) as r:  # Jellyfin, from Starboard's settings  # nosec B310
            return r.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def studio_troubleshoot(cid):
    """Runs a channel's FFmpeg once, as the stream would now, for troubleshoot.SECONDS, with its output thrown away, and
    says how it went: the log, the settings that made the command and what the programme's file holds (DASH-850)."""
    s = state()
    ch = find(s, cid)
    if not ch:
        raise model.ModelError("That channel has gone")
    cfg = settings()
    most = max(1, min(6, int(cfg.get("most_at_once") or 2)))
    if len(_streams.playing()) >= most and cid not in _streams.playing():
        raise model.ModelError(f"{most} channels are playing, the most at once. Try again when one stops")
    now = time.time()
    piece, ctx, cleanup = plan_for(cid)(now, now)
    if piece is None:
        raise model.ModelError("This channel has nothing to play now. Add programmes in What it shows")
    key = ctx["jf_key"]
    try:
        argv = stream.piece_command(piece, now, ctx)
        try:
            got = troubleshoot.run(argv, key)
        except troubleshoot.Busy as e:
            raise model.ModelError(str(e)) from None
    finally:
        cleanup()
    tone, said = troubleshoot.summary(got)
    entry = (piece.get("airing") or {}).get("entry") or {}
    opts = ctx["opts"]
    copies = stream.copies(piece, ctx)
    W, H = ctx["W"], ctx["H"]
    track, sub, rule = playback.pick(entry, ctx.get("tracks"), ctx.get("lang") or "en") if piece["kind"] == "programme" else (None, None, None)
    kinds = {"programme": "A programme", "clip": "A short clip or trailer", "card": "A Coming up next card", "holding": "The waiting screen", "slate": "The fallback slate"}
    settings_rows = [
        {"what": "Playing now", "value": f"{kinds.get(piece['kind'], piece['kind'])}" + (f": {entry.get('title')}" if entry.get("title") else "")},
        {"what": "Picture", "value": f"{W} by {H}, {ctx['kbps']} kilobits a second" + ("" if not copies else ", but this programme is copied as it is")},
        {"what": "Converting", "value": "No: nothing is drawn on it, so the programme is copied as it is" if copies else "Yes"},
        {"what": "Drawn on the picture", "value": ", ".join(x for x in (
            "a corner logo" if opts.get("kind") != "none" else "", "the clock" if opts.get("clock") else "", "a label" if opts.get("label") != "none" else "",
            "title bars" if opts.get("strap_start") or opts.get("strap_end") else "") if x) or "Nothing"},
        {"what": "Language", "value": str(ctx.get("lang") or "en")},
        {"what": "Sound and subtitle rule", "value": (f"Rule {rule + 1}" if rule is not None else "None matched") if ctx.get("tracks") else "No rules"},
        {"what": "Sound track", "value": f"0:a:{track}" if track is not None else "The usual choice"},
        {"what": "Subtitles", "value": ("None" if not sub else f"{sub.get('lang') or 'no language'}, " + ("text" if sub.get("text") else "picture")
                                        + (", not shown: the programme is copied" if copies else ""))},
        {"what": "HDR", "value": (f"Yes ({entry['hdr']}), " + ("left as it is: the programme is copied" if copies else "tone mapped to normal colour")) if entry.get("hdr") else "No"},
    ]
    url = f"{ctx['jf_url'].rstrip('/')}/Videos/{entry['id']}/stream?static=true" if piece["kind"] == "programme" and entry.get("id") and ctx.get("jf_url") else ""
    return {"said": said, "report": {"tone": tone, "summary": said, "ran_for": got["ran_for"], "exit": got["exit"], "log": got["log"],
                                     "command": troubleshoot.hide(" ".join(argv), key), "settings": settings_rows, "media": troubleshoot.probe(url, key)}}


def plan_for(cid, still=False):
    """For a channel's Hub: what to play at a moment, with all it needs to draw it."""
    def plan(now, started, piece=None):
        s = state()
        ch = find(s, cid)
        cfg = settings()
        if not ch:
            return None, None, None
        sched = sched_of(ch)
        pk = channel_pack(s, ch)
        opts = opts_for(s, ch, cfg, pk)
        if piece is None:
            a, pieces = schedule.pieces_at(sched, now, clips_for(s, ch, pk, cfg), break_options(ch, opts))
            if not a:
                return None, None, None
            pieces = with_transitions(pieces, pk, ch["seed"])
            piece = next((p for p in pieces if p["start"] <= now < p["end"] and now >= p.get("tail_from", p["start"])), None)
            piece = piece or {"kind": "slate", "start": now, "end": a["end"]}
        else:
            a = sched.airing(now)
        W, H, kbps = stream.SIZES.get(str(cfg.get("picture") or "720"), stream.SIZES["720"])
        folder = os.path.join("/tmp", "tv-station", f"{cid}-{secrets.token_hex(3)}")  # nosec B108 - the plug-in's own container /tmp, not shared
        texts = dog.Texts(folder)
        names = {"channel": ch["name"], "station": station_name(cfg)}
        c = jf_conf()
        lang = language(cfg)
        localise = localiser(lang)
        ctx = {"W": W, "H": H, "kbps": kbps, "opts": opts, "names": names, "logo": logo_file(cid, pk), "jf_url": c.get("url", ""),
               "jf_key": c.get("api_key", ""), "ts_offset": max(0.0, now - started) + 1.0, "texts": texts, "clip_path": clip_path,
               "colour": ch.get("colour"), "copy_ok": bool(cfg.get("copy_plain", True)), "still": still, "lang": lang,
               "tracks": ch.get("tracks") or []}
        if localise:
            ctx["localise"] = localise
            ask_titles([x["entry"] for x in sched.airings(now, now + TITLES_AHEAD, limit=60)], lang)
        if pk and pk.get("coming_next") and piece["kind"] == "card":
            lay = pk["coming_next"]
            ctx["layout"] = {**lay, "file": os.path.join(pk["folder"], lay["background"])}
        if "trans_in_at" in piece:
            ctx["trans_in"] = pick_transition(pk, ch["seed"], piece["trans_in_at"])
        if "trans_out_at" in piece:
            ctx["trans_out"] = pick_transition(pk, ch["seed"], piece["trans_out_at"])
        if a:
            nxt = sched.airing(a["end"])
            if nxt:
                ctx["next_words"] = tv_words.up_next(nxt["start"], (localise(nxt["entry"]) if localise else nxt["entry"]).get("title"), lang)
                ctx["next"] = {"title": (localise(nxt["entry"]) if localise else nxt["entry"]).get("title"), "start": nxt["start"]}
                after = sched.airing(nxt["end"])
                if after:
                    ctx["later"] = {"title": (localise(after["entry"]) if localise else after["entry"]).get("title"), "start": after["start"]}
        if piece["kind"] == "programme" and ctx["tracks"] and not still and not stream.copies(piece, ctx):
            # Text subtitles the rules choose are read from Jellyfin for this programme only, into the piece's folder (1.0.1).
            _, sub, _ = playback.pick(piece["airing"]["entry"], ctx["tracks"], lang)
            if sub and sub.get("text"):
                ctx["sub_file"] = playback.fetch_subs(ctx["jf_url"], ctx["jf_key"], piece["airing"]["entry"]["id"], sub["i"], folder)
        if piece["kind"] == "card":
            url = f"{c.get('url', '').rstrip('/')}/Items/{piece['airing']['entry'].get('backdrop')}/Images/Backdrop?maxWidth={W}&quality=85"
            if c.get("url") and _art_ok(url, c.get("api_key", "")):
                ctx["art"] = url

        def cleanup():
            with contextlib.suppress(OSError):
                for f in os.listdir(folder):
                    os.remove(os.path.join(folder, f))
                os.rmdir(folder)
        return piece, ctx, cleanup
    return plan


def preview(cid, kind="programme", at=None):
    """One frame of the channel as it would be drawn now, as a PNG: the DOG on the programme, a Coming up next card, or
    from its broadcast pack an ident (kind ident) or the logo with music (sting), or one of its promos (promo)."""
    s = state()
    ch = find(s, cid)
    if not ch:
        raise LookupError("No such channel")
    now = time.time() if at is None else at
    a = sched_of(ch).airing(now)
    if not a:
        raise LookupError("The channel has nothing to show yet")
    if kind in ("ident", "sting", "promo"):
        got = clips_for(s, ch, channel_pack(s, ch))
        pool = {"ident": got["idents"], "sting": [got["sting"]] if got["sting"] else [],
                "promo": [c for c in got["fillers"] if c.get("role") == "promo" and c.get("cid") == cid] or
                         [c for c in got["fillers"] if c.get("role") == "promo"]}[kind]
        if not pool:
            raise LookupError({"ident": "No short title clips yet", "sting": "No logo with music in the pack", "promo": "No coming-up trailers yet"}[kind])
        clip = pool[int(now) % len(pool)]
        seek = min(clip["dur"] * 0.55, clip["dur"] - 0.5)
        piece = {"kind": "clip", "clip": clip, "role": kind, "start": now - seek, "end": now - seek + clip["dur"], "airing": a}
    elif kind == "card":
        nxt = sched_of(ch).airing(a["end"]) or a
        piece = {"kind": "card", "card": "next", "start": now, "end": now + 10, "airing": nxt}
    elif kind == "holding":
        h = holding_for(s, ch)
        if not h:
            raise LookupError("No waiting screen yet")
        nxt = sched_of(ch).airing(a["end"]) or a
        piece = {"kind": "holding", "holding": h, "start": now, "end": now + 272, "airing": nxt}
    else:
        piece = {"kind": "programme", "start": a["start"], "end": a["content_end"], "airing": a}
        early = a["start"] + min(90.0, (a["content_end"] - a["start"]) / 2)
        now = now if early <= now < a["content_end"] - 5 else early  # in a break: a frame from the programme
    piece, ctx, cleanup = plan_for(cid, still=True)(now, now, piece=piece)
    try:
        r = subprocess.run(stream.piece_command(piece, now, ctx), capture_output=True, timeout=60, check=False)
    finally:
        cleanup()
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError((r.stderr.decode("utf-8", "replace").strip().splitlines() or ["FFmpeg did not draw the frame"])[-1][:200])
    return r.stdout


PREVIEW_SECONDS = {"straps": 8.0}  # the start strap shows for 8 seconds; everything else for 5


def anim_words(item, part, value):
    if part == "speed":
        return animate.SPEED_WORDS.get(value, value)
    return animate.MOVES.get(value, (value, value))[0 if part == "in" else 1]


def set_anim(holder, key, value):
    """Saves one animation choice: holder is a channel's "dog" (where "" is the station's choice) or the station's
    "anim" (where "pack" is the pack's). Returns the words for what was saved."""
    m = re.match(r"^anim-([a-z]+)-(in|out|speed)$", key)
    if not m or m.group(1) not in animate.ITEMS:
        raise ValueError("That is not one of the choices")
    item, part = m.groups()
    allowed = animate.SPEEDS if part == "speed" else animate.MOVES
    k = animate.key(item, part)
    v = "" if value is None else str(value)
    if v in ("", "pack"):
        holder.pop(k, None)
    elif v in allowed:
        holder[k] = v
    else:
        raise ValueError("That is not one of the choices")
    words = anim_words(item, part, v) if v in allowed else ("the station's choice" if v == "" else "the branding's choice")
    return f"{animate.ITEMS[item]}, {('coming on' if part == 'in' else 'going off' if part == 'out' else 'speed')}: {words}. Saved"


def anim_preview(target, item):
    """A few seconds of one thing animating on and off, with the choices saved for a channel (target: its id) or the
    station ("station"), as an MP4. Drawn over a made-up picture, so it needs nothing from Jellyfin; everything else
    stays still, so the one thing chosen is what moves."""
    if item not in animate.ITEMS:
        raise LookupError("No such thing to animate")
    s = state()
    cfg = settings()
    ch = None if target == "station" else find(s, target)
    if target != "station" and not ch:
        raise LookupError("No such channel")
    pk = channel_pack(s, ch) if ch else station_pack(s)
    opts = opts_for(s, ch, cfg, pk)
    for i in animate.ITEMS:
        if i != item:
            opts[animate.key(i, "in")] = opts[animate.key(i, "out")] = "none"
    if item in ("logo", "clock"):
        opts.update({"when": "programmes", "fade_in": 0})
        if item == "logo" and opts["kind"] == "none":
            opts["kind"] = "channel_name"
        if item == "clock":
            opts["clock"] = True
    if item == "label" and opts["label"] == "none":
        opts["label"] = "new_repeat"
    # Only the start strap for Straps, and none for the rest, so the one thing chosen is all that moves.
    opts.update({"strap_start": item == "straps", "strap_end": False})
    W, H, kbps = stream.SIZES.get(str(cfg.get("picture") or "720"), stream.SIZES["720"])
    lang = language(cfg)
    secs = PREVIEW_SECONDS.get(item, 5.0)
    now = time.time()
    entry = {"id": "0" * 32, "title": "Your next programme", "kind": "Episode", "s": 1, "e": 2, "ep": "The middle",
             "plot": "What the programme is about, in a sentence or two, from Jellyfin.", "has_audio": False, "premiere": "2000-01-01"}
    airing = {"entry": entry, "start": now, "end": now + secs, "content_end": now + secs}
    folder = os.path.join("/tmp", "tv-station", f"anim-{secrets.token_hex(4)}")  # nosec B108 - the plug-in's own container /tmp, not shared
    texts = dog.Texts(folder)
    out = os.path.join(folder, "preview.mp4")
    names = {"channel": ch["name"] if ch else "Your channel", "station": station_name(cfg)}
    ctx = {"W": W, "H": H, "kbps": kbps, "opts": opts, "names": names, "texts": texts, "ts_offset": 0.0, "to_file": out,
           "colour": (ch or {}).get("colour") or "0x1f5f99", "logo": logo_file(ch["id"], pk) if ch else logo_file("station", pk),
           "start_words": "Your programme" + tv_words.sep(lang) + tv_words.episode(1, 2, lang),
           "next_words": tv_words.up_next(time.mktime(time.localtime()[:3] + (21, 0, 0, 0, 0, -1)), "Your next programme", lang), "lang": lang}
    if item == "cards":
        piece = {"kind": "card", "card": "next", "start": now, "end": now + secs, "airing": {**airing, "start": now + 300}}
        if pk and pk.get("coming_next"):
            ctx["layout"] = {**pk["coming_next"], "file": os.path.join(pk["folder"], pk["coming_next"]["background"])}
    elif item == "holding":
        h = holding_for(s, ch) if ch else None
        if not h:
            bg = os.path.join(folder, "slide.png")
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x10202c:s={W}x{H}", "-frames:v", "1",
                            "-y", bg], capture_output=True, timeout=30, check=False)
            words = ((ch or {}).get("holding_words") or s.get("holding_words") or "countdown")
            h = {"file": bg, "still": True, "has_audio": False, "words": words if words in dog.HOLDING_WORDS else "countdown"}
        piece = {"kind": "holding", "holding": {**h, "has_audio": False}, "start": now, "end": now + secs, "airing": airing}
    else:
        piece = {"kind": "programme", "start": now, "end": now + secs, "airing": airing}
        ctx["stand_in"] = ["-f", "lavfi", "-t", f"{secs + 1:.0f}", "-i",
                           f"gradients=s={W}x{H}:r={stream.FPS}:c0=0x1f5f99:c1=0x10202c:nb_colors=2:speed=0.02"]
    if not _previewing.acquire(timeout=60):
        raise RuntimeError("Another preview is being made. Try again in a moment")
    try:
        r = subprocess.run(stream.piece_command(piece, now, ctx), capture_output=True, timeout=120, check=False)
        if r.returncode != 0 or not os.path.isfile(out):
            raise RuntimeError((r.stderr.decode("utf-8", "replace").strip().splitlines() or ["FFmpeg did not make the preview"])[-1][:200])
        with open(out, "rb") as f:
            return f.read()
    finally:
        _previewing.release()
        shutil.rmtree(folder, ignore_errors=True)


def made_logo(ch):
    """A plain logo for a channel with none of its own: its number and name on its colour, made once and kept."""
    s = state()
    n = number(s, ch)
    key = hashlib.sha256(f"{n}|{ch['name']}|{ch.get('colour')}".encode()).hexdigest()[:10]
    path = os.path.join(sbplugin.DATA, LOGOS, f"made-{ch['id']}-{key}.png")
    if os.path.isfile(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    texts = dog.Texts(os.path.join("/tmp", "tv-station", "logo-" + key))  # nosec B108 - the plug-in's own container /tmp, not shared
    graph = ",".join([dog._text(texts.file(str(n)), 120, "(w-tw)/2", "60", border=False),
                      dog._text(texts.file(ch["name"][:14]), 30, "(w-tw)/2", "200", border=False)])
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={ch.get('colour') or '0x1f5f99'}:s=256x256",
                    "-vf", graph, "-frames:v", "1", "-y", path], capture_output=True, timeout=30, check=False)
    for f in os.listdir(os.path.dirname(path)):
        if f.startswith(f"made-{ch['id']}-") and f != os.path.basename(path):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(os.path.dirname(path), f))
    return path if os.path.isfile(path) else None


# Words for the pages --------------------------------------------------------------------------------------------------
def hm(t):
    return time.strftime("%H:%M", time.localtime(t))


def day_hm(t, now=None):
    now = time.time() if now is None else now
    words = dog.when_words(t, now)
    return words.replace(" at ", " ")


def describe(e):
    return f"{e.get('title')}" + (f", {guide.episode_words(e)}" if guide.episode_words(e) else "")


# What the Starboard drawing the page can do, from its X-Starboard-Can header (Starboard 0.24.0 and later): partial
# (an answer for one channel only), picker (Choose from your library, a slide-out) and cards (each group on a card of
# its own). An older Starboard sends none, and gets the pages as before.
_req = threading.local()


def can(what):
    return what in getattr(_req, "can", frozenset())


PICK_KINDS = (("series", "Series"), ("film", "Films"), ("collection", "Collections"), ("playlist", "Playlists"), ("genre", "Genres"),
              ("decade", "Decades"))


NO_ADDRESS = ("It does not know its address yet. Update Starboard in Settings, Updates (0.23.0 and later give it), "
              "or open this plug-in's web page once from its page in Settings, Plug-ins.")


def browse(ch, words, kind, start):
    """A page of the library for the slide-out (Choose from your library, Starboard 0.23.0): what is on the channel
    already is ticked and cannot be ticked again."""
    kind = kind if kind in dict(PICK_KINDS) else "series"
    try:
        start = max(0, min(100000, int(start or 0)))
    except (TypeError, ValueError):
        start = 0
    got, total = library.browse(jf, kind, words, start)
    have = {f"{src['kind']}:{src['id']}" for src in ch["sources"]}
    items = [{"id": f"{kind}:{iid}", "title": title[:120], "detail": detail[:200], "on": f"{kind}:{iid}" in have} for iid, title, detail in got]
    return {"type": "picker", "filter": kind, "start": start, "total": total, "more": start + len(items) < total, "items": items}


def choose(ch, key, value):
    v = "" if value is None else str(value)
    before = styles.values_of(ch)
    if key == "colour" and v in COLOURS:
        ch["colour"] = v
    elif key == "order" and v in ORDERS:
        ch["order"] = v
    elif key == "run" and v in IN_A_ROW:
        ch["run"] = int(v)
    elif key == "parts" and v in PARTS:
        ch["parts"] = v == "on"
    elif key == "cooldown" and v in COOLDOWN:
        ch["cooldown"] = int(v)
    elif key == "start_on" and v in START_ON:
        ch["start_on"] = int(v)
    elif key == "break_seconds" and v in BREAKS:
        ch["break_seconds"] = int(v)
    elif key == "mid_break_seconds" and v in MID_BREAKS:
        ch["mid_break_seconds"] = int(v)
    elif key == "place_how" and v in PLACE_HOW:
        ch["place_how"] = v
        return f"Saved: breaks go {PLACE_HOW[v].lower()}"
    elif key == "breaks_per_30" and v in PER_30:
        ch["breaks_per_30"] = int(v or 0)
    elif key == "breaks_per_film" and v in PER_FILM:
        ch["breaks_per_film"] = int(v or 0)
    elif key in ("idents", "clips") and v in ("none", "own", "shared", "both"):
        ch[key] = v
    elif key == "per_break" and v in PER_BREAK:
        ch["per_break"] = int(v)
    elif key in ("extras", "psa") and v in ("none", "own", "shared", "both"):
        ch[key] = v
    elif key == "ident_order" and v in ("in_order", "random"):
        ch["ident_order"] = v
    elif key == "trailers" and v in ("on", "off"):
        ch["trailers"] = v == "on"
    elif key == "pack" and v in PACK_MODES:
        ch["pack"] = v
        return f"{ch['name']} now uses {PACK_MODES[v].lower()}"
    elif key == "holding_mode" and v in HOLDING_MODES:
        ch["holding_mode"] = v
        return f"{ch['name']} now uses {HOLDING_MODES[v].lower()}"
    elif key == "holding_words" and (v == "" or v in dog.HOLDING_WORDS):
        ch["holding_words"] = v
        return "Saved: " + (dog.HOLDING_WORDS[v] if v else "the station's words") + " on the waiting screen"
    elif key.startswith("anim-"):
        return set_anim(ch.setdefault("dog", {}), key, v)
    elif key == "count_played" and v in ("on", "off"):
        ch["count_played"] = v == "on"
        return ("What it plays counts as watched" if v == "on" else "Only Jellyfin's watched marks count") + " for From the next episode not watched"
    elif key.startswith("dog-") and key[4:] in dog.DEFAULTS:
        k = key[4:]
        d = dog.DEFAULTS[k]
        if v == "":
            (ch.setdefault("dog", {})).pop(k, None)
        elif isinstance(d, bool):
            ch.setdefault("dog", {})[k] = v == "true"
        elif isinstance(d, int):
            ch.setdefault("dog", {})[k] = int(v) if v.isdigit() else d
        else:
            ch.setdefault("dog", {})[k] = v
    else:
        raise ValueError("That is not one of the choices")
    if styles.values_of(ch) != before and styles.style_of(ch) != styles.CUSTOM:
        styles.edited(ch)  # a break setting changed by hand: this channel now has its own settings
        return "Saved. It now has its own settings, not the style"
    return "Saved"


def probe_seconds(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", path],
                       capture_output=True, timeout=30, check=False)
    info = json.loads(r.stdout or b"{}")
    dur = float((info.get("format") or {}).get("duration") or 0)
    has_audio = any(st.get("codec_type") == "audio" for st in info.get("streams") or [])
    has_video = any(st.get("codec_type") == "video" for st in info.get("streams") or [])
    return dur, has_audio, has_video


def save_upload(name, length, rfile, folder, types, most=MAX_UPLOAD):
    if length <= 0 or length > most:
        raise ValueError(f"Choose a file of up to {most // (1024 * 1024)} MB")
    base = re.sub(r"[^A-Za-z0-9._ -]", "", os.path.basename(name or ""))[:80].strip() or "file"
    if not base.lower().endswith(types):
        raise ValueError(f"Choose a file ending {', '.join(types)}")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, base)
    left = length
    with open(path + ".part", "wb") as f:
        while left > 0:
            got = rfile.read(min(65536, left))
            if not got:
                break
            f.write(got)
            left -= len(got)
    if left:
        os.remove(path + ".part")
        raise ValueError("The file did not arrive whole. Try again")
    os.replace(path + ".part", path)
    return path, base


def add_clip_file(holder, role, name, length, rfile):
    path, base = save_upload(name, length, rfile, os.path.join(sbplugin.DATA, CLIPS), CLIP_TYPES,
                             most=EXTRA_MOST if role in ("extras", "psa") else MAX_UPLOAD)
    dur, has_audio, has_video = probe_seconds(path)
    if not has_video or dur <= 0:
        raise ValueError(f"{base} has no picture FFmpeg can read")
    if role == "psa" and not has_audio:
        raise ValueError(f"{base} has no sound track: a public message needs one")
    if dur > 600:
        raise ValueError(f"{base} is over 10 minutes: too long for a break")
    cid = hashlib.sha256(base.encode()).hexdigest()[:10]
    rec = {"id": cid, "src": f"file:{base}", "dur": round(dur, 2), "title": base, "role": role, "has_audio": has_audio, "audio": None}
    if role == "psa" and has_audio:  # levelled to -23 LUFS like every other sound (DASH-545); the stream applies "gain"
        lufs = pack.loudness(path)
        if lufs is not None:
            rec["lufs"], rec["gain"] = round(lufs, 1), pack.gain_for(lufs)
    holder[role] = [c for c in holder.get(role) or [] if c["id"] != cid] + [rec]
    warn = flash.words(flash.check(path)) if has_video else ""  # 0.13.0: said, never refused
    return f"Added {base}, {round(dur)} seconds" + (f". Warning: {warn}" if warn else "")


def card(now=None):
    """What is on now: each channel's programme, how far through, and what is next."""
    now = time.time() if now is None else now
    s = state()
    playing = _streams.playing()
    items = []
    for ch in numbered(s):
        if not ch.get("on", True):
            continue
        sched = sched_of(ch)
        a = sched.airing(now)
        if not a:
            continue
        nxt = sched.airing(a["end"])
        e = a["entry"]
        name = ch["name"] + (f" ({sbplugin.plural(playing[ch['id']], 'viewer')})" if ch["id"] in playing else "")
        item = {"channel": name, "number": str(ch["number"]), "now": describe(e), "start": int(a["start"]), "stop": int(a["end"])}
        if nxt:
            item.update({"next": describe(nxt["entry"]), "next_start": int(nxt["start"])})
        items.append(item)
    if renamed():
        later_jellyfin()
    if not s["channels"]:
        return sbplugin.band({"items": [], "note": "No channels yet. Add one in the studio: Settings, Plug-ins, Create your own TV channel, Studio"}, "needs_setup")
    note = ""
    if not address():
        note = "Open the plug-in's web page once from its page in Settings, Plug-ins, so Jellyfin can be given its channels"
    elif sbplugin.last_error():
        note = f"Last refresh: {sbplugin.last_error()}"
    status = "running" if playing else "ok"
    label = f"{sbplugin.plural(len(playing), 'channel')} playing" if playing else "Nothing streaming"
    return sbplugin.band({"items": items[:12], "note": note[:160]}, "warning" if note else status, label=label, refresh=60)


# Broadcast packs ------------------------------------------------------------------------------------------------------
PACK_MODES = {"": "The station's pack", "own": "Its own pack", "none": "No pack"}


def make_example(use=True):
    """Makes the Example TV pack once, at the lowest priority, then uses it as the station's pack when asked."""
    with _lock:
        if _example["making"]:
            _example["use"] = _example["use"] or use
            return False
        if _streams.playing():  # it takes up to about 500 MB for a minute or so: never beside a channel playing
            _example.update({"error": "A channel is playing. Try the example pack again when nothing is", "making": False})
            return False
        _example.update({"making": True, "error": "", "use": use, "since": time.time()})

    def run():
        try:
            with sbplugin.working("the example pack being made"):
                import example_pack  # only when it is made, so it takes no memory at rest
                if not load_pack("example"):
                    tmp = pack_dir(".example-new")
                    example_pack.make(tmp)
                    got = pack.install_folder(tmp, tmp)
                    if not got["ok"]:
                        raise RuntimeError("; ".join(got["problems"][:3]))
                    shutil.rmtree(pack_dir("example"), ignore_errors=True)
                    os.replace(tmp, pack_dir("example"))
                    _packs.pop("example", None)
                if _example["use"]:
                    with _lock:
                        s = state()
                        if s.get("station_pack") and s["station_pack"] != "example":
                            s["pack_before_example"] = s["station_pack"]
                        s["station_pack"] = "example"
                        save(s)
        except Exception as e:  # noqa: BLE001 - shown on the page
            _example["error"] = f"{e}"[:200]
        finally:
            _example["making"] = False
    threading.Thread(target=run, name="example-pack", daemon=True).start()
    return True


def handoff_use(name):
    """Packs ready to use (0.13.3): the zip is copied out of the shared folder first, checked as an upload, and removed from it only after it is installed."""
    work = os.path.join(sbplugin.DATA, PACKS, ".work")
    zcopy = handoff.take(name, work)
    try:
        with sbplugin.working("a pack from another plug-in being checked"):
            got = handoff.install(zcopy, pack_dir("station"), work)
    except pack.PackError as e:
        sbplugin.keep("pack_check", {"at": int(time.time()), "file": name, "ok": False, "problems": str(e).split("; ")[:12], "notes": []})
        raise ValueError(f"{name} cannot be used: {e}"[:200]) from None
    finally:
        with contextlib.suppress(OSError):
            os.remove(zcopy)
    _packs.pop("station", None)
    sbplugin.keep("pack_check", {"at": int(time.time()), "file": name, "ok": True, "problems": [], "notes": got["notes"]})
    with _lock:
        s = state()
        s["station_pack"] = "station"
        s.pop("pack_before_example", None)
        save(s)
    handoff.remove(name)  # only now
    return got


def music_upload(length, rfile):
    """A pool volume sent to the music page (0.20.0): up to 60 MB, kept in a work file, checked by pool.install, then removed."""
    if length <= 0 or length > pack.MAX_ZIP:
        raise ValueError("Choose a zip of up to 60 MB")
    work = os.path.join(sbplugin.DATA, "music-pool")
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, f"upload-{secrets.token_hex(4)}.zip")
    try:
        with sbplugin.working("a music volume being added"):
            with open(path, "wb") as f:
                left = length
                while left > 0:
                    chunk = rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            try:
                got = musicpage.install_volume(path)
            except pool.PoolError as e:
                raise ValueError(f"{e}"[:300]) from None
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)
    return {**musicpage.overview(""), "said": f"Added {got['name']}: {sbplugin.plural(got['added'], 'new track')}" + (f", {got['had']} already there" if got["had"] else "")}


DOWNLOAD_NAMES = ("broadcast-pack-template.zip", "placement-coming-next.png", "placement-promo.png", "placement-logo.png",
                  "example-tv-broadcast-pack.zip")


def download_file_name(name):
    """The file name shown for a download: one of the fixed names above, never text from the request."""
    return next((n for n in DOWNLOAD_NAMES if n == name), "download")


def download(name, query):
    """The downloads on the pack's page: (bytes, type, file name)."""
    which = (query.get("pack") or [""])[0]
    pk = load_pack(which) if re.fullmatch(r"(station|example|ch-[0-9a-f]{8})", which or "") else None
    if name == "template.zip":
        return pack.template_zip(dog.FONT), "application/zip", "broadcast-pack-template.zip"
    if name in ("placement-coming-next.png", "placement-promo.png"):
        part = "coming_next" if "coming" in name else "promo"
        lay, bg = pack.DEFAULT_LAYOUT[part], None
        if pk and pk.get(part):
            lay = pk[part]
            bg = os.path.join(pk["folder"], lay["background"])
        return pack.placement_png(part, lay, dog.FONT, background=bg), "image/png", name
    if name == "placement-logo.png":
        return pack.placement_png("logo", {}, dog.FONT), "image/png", name
    if name == "example-pack.zip":
        ex = load_pack("example")
        if not ex:
            raise LookupError("The example pack is not made yet: turn on Try the example pack first")
        cached = os.path.join(sbplugin.DATA, PACKS, "example-pack.zip")
        if not os.path.isfile(cached) or os.path.getmtime(cached) < os.path.getmtime(os.path.join(ex["folder"], "checked.json")):
            with open(cached + ".part", "wb") as f:
                f.write(pack.zip_folder(ex["folder"], "Example-TV"))
            os.replace(cached + ".part", cached)
        with open(cached, "rb") as f:
            return f.read(), "application/zip", "example-tv-broadcast-pack.zip"
    raise LookupError("No such download")


# Promos ---------------------------------------------------------------------------------------------------------------
def someone_watching():
    """True while a channel plays, or anyone plays anything in Jellyfin: promos are never made then."""
    if _streams.playing():
        return True
    try:
        return any(x.get("NowPlayingItem") for x in jf("/Sessions?activeWithinSeconds=300") or [])
    except (urllib.error.URLError, OSError, ValueError, LookupError):
        return False


def promo_settings(cfg=None):
    cfg = cfg or settings()
    keep = max(1, min(6, int(cfg.get("promo_keep") or 3)))
    days = str(cfg.get("promo_replace_days") or "2")
    return keep, int(days) if days in ("1", "2", "3", "7") else 2


def promo_store():
    return promopick.Store(os.path.join(sbplugin.DATA, promopick.FILE))


def promo_candidates(e, c):
    """The moments of a programme a promo may show (DASH-540): from promo-picks.json, or looked for now (two cheap FFmpeg passes at
    the lowest priority, measured at about 75 processor seconds and 78 MB for a 46 minute 1080p episode) and kept. [] when it
    cannot be read: the promo then spreads its clips evenly, as before. Someone starting to watch stops it (InterruptedError)."""
    store = promo_store()
    got = store.get(e.get("id"))
    if got is not None:
        return got.get("c") or []
    breaks.begin()
    try:
        cands = promopick.look(c.get("url", ""), c.get("api_key", ""), e)
    except (OSError, ValueError):
        cands = []
    store.put(e.get("id"), {"c": cands})
    return cands


def promos_job(now=None, limit_seconds=40 * 60):
    """In quiet hours, from Starboard's quiet-hours job: old promos replaced, new ones made, one at a time."""
    cfg = settings()
    if not truthy(cfg.get("promos"), True):
        return {"said": "Making coming-up trailers is off"}
    if not _promo_lock.acquire(blocking=False):
        return {"said": "Coming-up trailers are being made already"}
    try:
        if someone_watching():
            return {"said": "Someone is watching, so coming-up trailers wait for the next quiet hour"}
        keep, days = promo_settings(cfg)
        now = time.time() if now is None else now
        s = state()
        chans = [{"id": ch["id"], "sched": sched_of(ch), "can": bool(promo_design(s, ch)) and ch.get("on", True),
                  "design": promo_design_key(s, ch, cfg)}
                 for ch in s["channels"]]
        remove, make = promo.plan(chans, s.get("promos") or [], keep, days, now)
        gone = {p["id"] for p in remove}
        for p in remove:
            with contextlib.suppress(OSError):
                os.remove(clip_path(f"promo:{p['id']}"))
        with _lock:
            s = state()
            s["promos"] = [p for p in s.get("promos") or [] if p["id"] not in gone]
            save(s)
        made, failed, began = 0, "", time.monotonic()
        W, H, _ = stream.SIZES.get(str(cfg.get("picture") or "720"), stream.SIZES["720"])
        c = jf_conf()
        os.makedirs(os.path.join(sbplugin.DATA, PROMOS), exist_ok=True)
        for job in make:
            if time.monotonic() - began > limit_seconds or sbplugin.holding() or someone_watching():
                break
            s = state()
            ch = find(s, job["cid"])
            pk = promo_design(s, ch) if ch else None
            if not pk:
                continue
            pid = promo.new_id()
            a = job["airing"]
            out = clip_path(f"promo:{pid}")
            texts = dog.Texts(os.path.join("/tmp", "tv-station", f"promo-{pid}"))  # nosec B108 - the plug-in's own container /tmp, not shared
            seed = schedule.seed_of(ch["seed"], "promo", a["start"])
            how = dict(seed=seed, seconds=promo_seconds(cfg), level=promo.music_level(cfg.get("promo_music_level") or 20),
                       clips=int(cfg.get("promo_clips") or 0) or None,
                       background=promo.pick_background(backgrounds_for(s, ch, pk), schedule.seed_of(ch["seed"], "back", a["start"])),
                       station_logo=station_logo_for(s, pk, cfg))
            music = promo.pick_music(music_for(s, ch, pk), schedule.seed_of(ch["seed"], "music", a["start"]))
            sound = truthy(cfg.get("promo_sound"), True)
            lang = language(cfg)
            if lang != tv_words.DEFAULT:  # its title in the station's language, asked for now (0.6.0), within the hourly limit
                titles_kept().want([a["entry"]], lang, first=True)
                titles_kept().work(most=1, stop=sbplugin.holding)
                a = {**a, "entry": localiser(lang)(a["entry"])}
            how["lang"] = lang
            try:  # 0.22 (DASH-540): the moments worth showing, found once for each programme and kept
                how["candidates"] = promo_candidates(a["entry"], c)
            except InterruptedError as err:
                failed = str(err)
                break
            if music and music.get("file"):
                with contextlib.suppress(InterruptedError, OSError, ValueError):
                    how["beat"] = promopick.music_beat(promo_store(), music["file"])
            if promo_described(cfg):  # 0.7.0: the promo's words spoken; with no speech program the promo is made without
                length = max(promo.SHORTEST, min(promo.LONGEST, int(how["seconds"] or (pk.get("promo") or {}).get("seconds") or 15)))
                how["voice"] = speak.fitting(promo.spoken(a, ch["name"], lang), lang, texts.folder, promo.voice_room(length))
            argv, seconds = promo.command(pk, a, ch["name"], music, W, H, c.get("url", ""), c.get("api_key", ""), texts, out + ".part",
                                          clip_sound=sound, **how)
            ok, why = promo.run(argv)
            if not ok and sound and "watching" not in (why or ""):
                # A programme with no sound FFmpeg can read: made again with the music alone.
                argv, seconds = promo.command(pk, a, ch["name"], music, W, H, c.get("url", ""), c.get("api_key", ""), texts, out + ".part",
                                              clip_sound=False, **how)
                ok, why = promo.run(argv)
            shutil.rmtree(texts.folder, ignore_errors=True)
            if not ok:
                with contextlib.suppress(OSError):
                    os.remove(out + ".part")
                failed = why or "FFmpeg did not finish"
                if "watching" in failed:
                    break
                continue
            os.replace(out + ".part", out)
            e = a["entry"]
            with _lock:
                s = state()
                s["promos"] = (s.get("promos") or []) + [{"id": pid, "cid": job["cid"], "group": promo.group_of(e), "entry": e["id"],
                                                          "title": e.get("title") or "Programme", "airs": int(a["start"]), "made": int(time.time()),
                                                          "dur": seconds, "design": promo_design_key(s, ch, cfg)}]
                save(s)
            made += 1
        said = f"Made {sbplugin.plural(made, 'promo')}" + (f", removed {len(remove)}" if remove else "")
        if failed:
            said += f". One did not finish: {failed}"
        if made < len(make) and not failed:
            said += f". {len(make) - made} more in the next quiet hour"
        return {"said": said[:200]}
    finally:
        _promo_lock.release()


# The schedule grid ----------------------------------------------------------------------------------------------------
_grid_lock = threading.Lock()


def grid_target(cid, variant=""):
    """What a change applies to: the suggestion being looked over, when there is one, else the saved grid."""
    draft = grid_doc(cid, vkind(variant, "draft"))
    return (draft, "draft") if draft is not None else (grid_doc(cid, variant) or grid.empty(), "")


def grid_variant(ch, raw):
    """A schedule by date's grid ("d-<id>") when it is one of the channel's, else the usual week ("")."""
    v = str(raw or "")
    return v if any(variant_of(d) == v for d in ch.get("dated") or []) else ""


def dated_view(ch):
    return [{"id": d["id"], "variant": variant_of(d), "name": d["name"], "words": grid.when_words(d["when"]), "when": d["when"]} for d in ch.get("dated") or []]


def grid_state(cid, said="", now=None, variant=""):
    now = time.time() if now is None else now
    s = state()
    chans = numbered(s)
    if not chans:
        # Every field the grid page reads, so it says what to do in place of failing to draw (0.2.0).
        return {"channels": [], "cid": "", "monday": grid.week_start(now), "today": time.localtime(now).tm_wday, "days": list(grid.DAYS),
                "draft": False, "can_undo": False, "slots": [], "series": {},
                "said": "Add a channel first, in the studio: Settings, Plug-ins, Create your own TV channel, Studio"}
    if not find(s, cid):
        cid = chans[0]["id"]
    variant = grid_variant(find(s, cid), variant)
    doc, kind = grid_target(cid, variant)
    monday = grid.week_start(now)
    out = {"channels": [{"id": c["id"], "name": c["name"], "number": c["number"]} for c in chans], "cid": cid, "monday": monday,
           "today": time.localtime(now).tm_wday, "days": list(grid.DAYS), "draft": kind == "draft",
           "can_undo": kind == "" and grid_doc(cid, vkind(variant, "prev")) is not None, "said": said, **grid.view(doc, monday),
           "variant": variant, "dated": dated_view(find(s, cid)), "most_dated": grid.MOST_DATED,
           "rules": [{k: r[k] for k in ("id", "words", "name", "days", "start", "n")} for r in grid.rules(doc)],
           "suggest_from": find(s, cid).get("suggest_from") or "history",
           "suggest_hours": find(s, cid).get("suggest_hours") or suggest_defaults()}
    if kind == "draft":
        out["note"] = doc.get("note") or []
    return out


def note_played(cid, piece, seconds):
    """From a channel's stream: `seconds` of a programme piece were streamed to someone watching. (None, 0) as the
    stream stops, so the record is written then. Only kept in the plug-in's folder: nothing goes to Jellyfin."""
    if piece is None:
        record().flush(cid, force=True)
        return
    a = piece.get("airing") or {}
    e = a.get("entry") or {}
    if piece.get("kind") == "clip":  # a break file showed to someone watching: counted for the Media library (DASH-545)
        role = {"ident": "idents", "advert": "extras", "extra": "extras"}.get(str(piece.get("role")), str(piece.get("role") or ""))
        if role in filelist.KINDS and (piece.get("clip") or {}).get("id"):
            plays.note(sbplugin.DATA, f"{role}:{piece['clip']['id']}", seconds)
        return
    if e.get("id") and a.get("content_end"):
        record().note(cid, e, a["start"], a["content_end"] - a["start"], seconds)


def seen_on(cid):
    """What a channel has played to someone watching, when it counts that as watched (its setting, Yes unless changed)."""
    ch = find(state(), cid) if cid else None
    return record().seen_ids(cid) if ch and ch.get("count_played", True) else set()


def unwatched_index(series_id, episodes, seen=None):
    """The position of the next episode not watched: the first, in the channel's order, that the first Jellyfin
    administrator has not played and that the channel has not played to someone watching (seen, from played.py)."""
    seen = seen or set()

    def first(watched):
        return next((i for i, e in enumerate(episodes) if not watched(e["id"])), 0)
    try:
        users = jf("/Users") or []
        admin = next((u for u in users if (u.get("Policy") or {}).get("IsAdministrator")), users[0] if users else None)
        if not admin:
            return first(seen.__contains__)
        got = jf(f"/Users/{admin['Id']}/Items?" + urllib.parse.urlencode({
            "ParentId": series_id, "IncludeItemTypes": "Episode", "Recursive": "true", "Filters": "IsUnplayed",
            "SortBy": "ParentIndexNumber,IndexNumber", "Limit": 2000})) or {}
        unplayed = {i.get("Id") for i in got.get("Items") or []}
        return first(lambda iid: iid not in unplayed or iid in seen)
    except (urllib.error.URLError, OSError, ValueError, LookupError):
        return first(seen.__contains__)


def grid_search(words):
    """Films and series in Jellyfin for the grid's search: [{"id", "kind", "name"}]."""
    out = []
    for kind in ("series", "film"):
        for iid, name in library.search(jf, kind, words)[:8]:
            out.append({"id": iid, "kind": kind, "name": name})
    return out[:16]


def _int(v, lo, hi, what):
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise grid.GridError(f"Choose {what}") from None
    if not lo <= n <= hi:
        raise grid.GridError(f"Choose {what}")
    return n


def grid_op(body, now=None):
    """One change to a channel's grid, from the grid page. Every change is kept at once (a suggestion stays a draft
    until it is saved); the change before is kept for Undo."""
    now = time.time() if now is None else now
    cid = str(body.get("cid") or "")
    op = str(body.get("op") or "")
    with _grid_lock:
        s = state()
        ch = find(s, cid)
        if not ch:
            raise grid.GridError("That channel has gone")
        v = grid_variant(ch, body.get("variant"))  # a schedule by date's own grid (DASH-851), else the usual week
        doc, kind = grid_target(cid, v)
        focus = str(body.get("slot") or "")
        if op == "add":
            day, start = _int(body.get("day"), 0, 6, "a day"), _int(body.get("start"), 0, grid.DAY - grid.STEP, "a time")
            item_kind, iid = str(body.get("kind") or ""), str(body.get("id") or "")
            if not library.ID.match(iid):
                raise grid.GridError("Choose a film or series from the search")
            if item_kind == "series":
                eps = library.lineup(jf, [{"kind": "series", "id": iid}])
                if not eps:
                    raise grid.GridError("Jellyfin has no episodes of that series to play")
                mode = str(body.get("start_mode") or "first")
                sm = {"mode": mode}
                if mode == "episode":
                    sm.update({"s": _int(body.get("s"), 0, 999, "a series number"), "e": _int(body.get("e"), 0, 9999, "an episode number")})
                elif mode == "unwatched":
                    sm["unwatched_index"] = unwatched_index(iid, eps, seen_on(cid))
                doc, focus, said = grid.add(doc, day, start, "series", {"id": iid, "name": eps[0]["title"]}, now, eps,
                                            start_mode=sm if iid not in doc["series"] else None)
            elif item_kind == "film":
                got = library.lineup(jf, [{"kind": "film", "id": iid}])
                if not got:
                    raise grid.GridError("Jellyfin cannot play that film")
                doc, focus, said = grid.add(doc, day, start, "film", got[0], now)
            else:
                raise grid.GridError("Choose a film or series from the search")
        elif op == "rule_add":  # Shows at set times (0.15.0): a film or series, the days, the time and how many in a row
            iid, item_kind = str(body.get("id") or ""), str(body.get("kind") or "")
            if not library.ID.match(iid):
                raise grid.GridError("Choose a film or series from the search")
            days = [int(d) for d in body.get("days") or [] if str(d).isdigit()]
            start = _int(body.get("start"), 0, grid.DAY - grid.STEP, "a time")
            n = _int(body.get("n") or 1, 1, 6, "how many episodes")
            if item_kind == "series":
                eps = library.lineup(jf, [{"kind": "series", "id": iid}])
                if not eps:
                    raise grid.GridError("Jellyfin has no episodes of that series to play")
                sm = {"mode": "unwatched", "unwatched_index": unwatched_index(iid, eps, seen_on(cid))} if iid not in doc["series"] else None
                doc, said = grid.add_rule(doc, days, start, "series", {"id": iid, "name": eps[0]["title"]}, n, now, eps, start_mode=sm)
            elif item_kind == "film":
                got = library.lineup(jf, [{"kind": "film", "id": iid}])
                if not got:
                    raise grid.GridError("Jellyfin cannot play that film")
                doc, said = grid.add_rule(doc, days, start, "film", got[0], 1, now)
            else:
                raise grid.GridError("Choose a film or series from the search")
            focus = ""
        elif op == "rule_remove":
            doc, said = grid.remove_rule(doc, str(body.get("rule") or ""), now)
            focus = ""
        elif op == "move":
            doc, said = grid.move(doc, focus, _int(body.get("day"), 0, 6, "a day"), _int(body.get("start"), 0, grid.DAY - grid.STEP, "a time"), now)
        elif op == "set_flag":
            doc, said = grid.set_flag(doc, focus, str(body.get("flag") or ""), now)
        elif op == "nudge":
            doc, said = grid.nudge(doc, focus, _int(body.get("minutes"), -grid.DAY, grid.DAY, "how far"), now)
        elif op == "remove":
            doc, said = grid.remove(doc, focus, now)
            focus = ""
        elif op == "copy_day":
            to = [int(d) for d in body.get("to") or [] if str(d).isdigit()]
            doc, said = grid.copy_day(doc, _int(body.get("from"), 0, 6, "a day to copy"), to, now)
            focus = ""
        elif op == "stripe":
            days = [int(d) for d in body.get("weekdays") or [] if str(d).isdigit()]
            doc, said = grid.stripe(doc, focus, days, _int(body.get("per_day"), 1, 6, "how many episodes a day"),
                                    bool(body.get("weekends")), now)
        elif op == "set_start":
            sid = str(body.get("series") or "")
            mode = str(body.get("mode") or "first")
            extra = {}
            if mode == "episode":
                extra = {"s": _int(body.get("s"), 0, 999, "a series number"), "e": _int(body.get("e"), 0, 9999, "an episode number")}
            elif mode == "unwatched":
                extra = {"unwatched_index": unwatched_index(sid, (doc["series"].get(sid) or {}).get("episodes") or [], seen_on(cid))}
            doc, said = grid.set_start(doc, sid, mode, now, **extra)
        elif op == "undo":
            prev = grid_doc(cid, vkind(v, "prev"))
            if kind == "draft" or prev is None:
                raise grid.GridError("Nothing to undo")
            grid.store(grid_folder(), cid, prev, v)
            grid.drop(grid_folder(), cid, vkind(v, "prev"))
            return grid_state(cid, "Undone: the grid is as it was before the last change", now, v)
        elif op == "suggest":
            import suggest  # only when asked
            source = str(body.get("from") or ch.get("suggest_from") or "history")
            if source not in suggest.SOURCES:
                raise grid.GridError("Choose what to make the schedule from")
            raw_hours = body.get("hours")
            try:
                hours = suggest.parse_hours(raw_hours) if raw_hours else None
            except ValueError as e:
                raise grid.GridError(str(e)) from None
            doc, notes = suggest_for(s, ch, now, source, hours)
            with _lock:  # the choice and the hours are remembered for the channel, for next time
                s2 = state()
                c2 = find(s2, cid)
                if c2:
                    c2["suggest_from"] = source
                    if hours:
                        c2["suggest_hours"] = {k: ([suggest.hm24(v[0]), suggest.hm24(v[1])] if v else None) for k, v in hours.items()}
                    save(s2)
            grid.store(grid_folder(), cid, doc, vkind(v, "draft"))
            n = len(doc["slots"])
            return grid_state(cid, (f"Suggested {n} slot{'s' if n != 1 else ''} from {suggest.SOURCES[source]}. Change them, then save or discard the suggestion"
                                    if n else notes[-1]), now, v)
        elif op == "save_draft":
            if kind != "draft":
                raise grid.GridError("There is no suggestion to save")
            old = grid_doc(cid, v)
            if old is not None:
                grid.store(grid_folder(), cid, old, vkind(v, "prev"))
            doc = {k: x for k, x in doc.items() if k not in ("suggested", "note")}
            grid.store(grid_folder(), cid, doc, v)
            grid.drop(grid_folder(), cid, vkind(v, "draft"))
            later_jellyfin()
            return grid_state(cid, "Saved the suggestion: it is the grid now. Undo goes back to the grid before it", now, v)
        elif op == "discard_draft":
            grid.drop(grid_folder(), cid, vkind(v, "draft"))
            return grid_state(cid, "Discarded the suggestion. The saved grid is as it was", now, v)
        else:
            raise grid.GridError("That is not something the grid does")
        if kind == "draft":
            grid.store(grid_folder(), cid, doc, vkind(v, "draft"))
        else:
            old = grid_doc(cid, v)
            grid.store(grid_folder(), cid, old or grid.empty(), vkind(v, "prev"))
            doc["saved"] = int(now)
            grid.store(grid_folder(), cid, doc, v)
            later_jellyfin()
    out = grid_state(cid, said, now, v)
    out["focus"] = focus
    return out


def suggest_defaults():
    """The hours a suggestion fills until the owner chooses others, as the page shows them."""
    import suggest  # only when asked
    return {k: [suggest.hm24(a), suggest.hm24(b)] for k, (a, b) in suggest.DEFAULT_HOURS.items()}


def suggest_for(s, ch, now, source="history", hours=None):
    """A proposed week for one channel (suggest.py), not saved, from watch history, everyone's watch history, or the
    whole library (All TV, All films, TV and Films)."""
    import suggest  # only when asked
    groups = {e.get("group") or e["id"] for era in ch.get("eras") or [] for e in era.get("lineup") or []} or None
    if groups is not None:
        groups |= {e["id"] for era in ch.get("eras") or [] for e in era.get("lineup") or [] if e.get("kind") == "Movie"}
    c = jf_conf()

    def jf_post(path, body):
        return sbplugin.fetch(c["url"].rstrip("/") + path, sbplugin.jellyfin_headers(c["api_key"]), data=body, method="POST")
    plays = suggest.history(jf, jf_post)
    cache = {}
    seen = seen_on(ch["id"])

    def series_info(sid):
        if sid not in cache:
            eps = library.lineup(jf, [{"kind": "series", "id": sid}])
            cache[sid] = {"id": sid, "name": eps[0]["title"], "episodes": eps, "unwatched": unwatched_index(sid, eps, seen)} if eps else None
        return cache[sid]

    def film_info(fid):
        got = library.lineup(jf, [{"kind": "film", "id": fid}])
        return got[0] if got else None
    pool = suggest.library_pool(jf, source) if source in ("tv", "films", "both") else None
    if source == "channel":  # the channel's own series and films, in its order (0.3.2)
        pool, seen_ids = [], set()
        for era in (ch.get("eras") or [])[-1:]:
            for e in era.get("lineup") or []:
                kind = "film" if e.get("kind") == "Movie" else "series"
                key = (kind, str(e["id"] if kind == "film" else (e.get("group") or e["id"])))
                title = (e.get("title") or "").strip().lower()
                if key not in seen_ids and not (kind == "film" and title and ("title", title) in seen_ids):
                    seen_ids.add(key)
                    if kind == "film":
                        seen_ids.add(("title", title))  # two copies of one film in Jellyfin are used once
                    pool.append((key[0], key[1], e.get("title") or ""))
        if ch.get("order") == "shuffle":  # a shuffled channel gets a shuffled week, the same each time for a day
            pool = schedule.shuffled(pool, schedule.seed_of(ch.get("seed", 0), "initial", int(now // 86400)))
    return suggest.propose(groups, plays, now, series_info, film_info, source=source, pool=pool, hours=hours)


def refresh_grid(cid):
    """Once a night with the line-up: each series on the grid has its new episodes, and carries on where it was."""
    doc = grid_doc(cid)
    if not doc or not doc["series"]:
        return
    now = time.time()
    changed = False
    for sid, item in doc["series"].items():
        try:
            eps = library.lineup(jf, [{"kind": "series", "id": sid}])
        except (urllib.error.URLError, OSError, ValueError, LookupError):
            continue
        if eps and [e["id"] for e in eps] != [e["id"] for e in item["episodes"]]:
            occ = grid.occurrences(doc, sid)
            due = item["episodes"][grid.episode_index(doc, sid, occ[0]["id"], grid.week_start(now))]["id"] if occ else None
            item["episodes"] = eps[:grid.MAX_EPISODES]
            item["first"] = next((i for i, e in enumerate(eps) if e["id"] == due), 0)
            item["anchor"] = grid.week_start(now)
            changed = True
    if changed:
        grid.store(grid_folder(), cid, doc)


def breaks_available(s, ch, cfg=None):
    """How many of each kind of thing a channel has to play in its breaks now, for the grids' page."""
    clips = clips_for(s, ch, channel_pack(s, ch), cfg)
    made = [c for c in clips["fillers"] if c.get("role") == "promo"]
    return {"bumper": len(clips["bumpers"]), "promo": len(clips["fillers"]), "adverts": len(clips["extras"]), "psa": len(clips["psa"]),
            "ident": len(clips["idents"]) or (1 if clips.get("sting") else 0), "other_promo": sum(1 for c in made if c.get("cid") != ch["id"]),
            "coming_promo": sum(1 for c in made if c.get("cid") == ch["id"]), "holding": 1 if clips.get("holding") else 0,
            "back_soon": 1 if clips.get("holding") else 0}


def breaks_shortest(s, ch, cfg=None):
    """The shortest clip of each kind a channel has, in seconds, for the grids' warnings (a kind with none is missing)."""
    clips = clips_for(s, ch, channel_pack(s, ch), cfg)
    made = [c for c in clips["fillers"] if c.get("role") == "promo"]
    pools = {"bumper": clips["bumpers"], "promo": clips["fillers"], "adverts": clips["extras"], "psa": clips["psa"],
             "ident": clips["idents"] or ([clips["sting"]] if clips.get("sting") else []),
             "other_promo": [c for c in made if c.get("cid") != ch["id"]], "coming_promo": [c for c in made if c.get("cid") == ch["id"]]}
    return {k: min(float(c["dur"]) for c in v) for k, v in pools.items() if v and all(float(c.get("dur") or 0) > 0 for c in v)}


def breaks_grid_view(ch, which, shortest=None):
    """One grid for the grids' page: its mode, its columns as shown, and what each holds."""
    saved = breakgrid.grid_of(ch, which)
    g = saved or breakgrid.view_of(ch, which)
    names = breakgrid.column_names(g)
    cols = []
    for i, name in enumerate(names):
        cols.append({"name": name, "length": breakgrid.length_of(g, i), "length_words": breakgrid.length_words(breakgrid.length_of(g, i)),
                     "warning": breakgrid.warning(g, i, shortest or {}),
                     "items": [{"kind": it["kind"], "name": breakgrid.KINDS[it["kind"]][0], "times": it["times"], "fit": bool(it.get("fit")),
                                "counts": breakgrid.KINDS[it["kind"]][1]} for it in g["columns"][i]]})
    kept = sum(len(c) for c in g["columns"][len(names):])
    return {"which": which, "name": breakgrid.GRID_WORDS[which], "saved": saved is not None, "mode": g["mode"], "count": g["count"],
            "columns": cols, "unused_items": kept, "fixed_count": g["mode"] in ("day", "time")}


def breaks_state(cid, said="", now=None):
    s = state()
    chans = numbered(s)
    if not chans:
        return {"channels": [], "cid": "", "grids": [], "kinds": breakgrid.kinds_words(), "modes": [],
                "said": "Add a channel first, in the studio: Settings, Plug-ins, Create your own TV channel, Studio"}
    ch = find(s, cid) or chans[0]
    shortest = breaks_shortest(s, ch)
    return {"channels": [{"id": c["id"], "name": c["name"], "number": c["number"]} for c in chans], "cid": ch["id"],
            "grids": [breaks_grid_view(ch, w, shortest) for w in breakgrid.GRIDS], "lengths": [{"seconds": 0, "name": "Automatic"}] + [
                {"seconds": n, "name": breakgrid.length_words(n)} for n in breakgrid.LENGTHS], "kinds": breakgrid.kinds_words(), "available": breaks_available(s, ch),
            "modes": [{"mode": m, "name": breakgrid.MODE_WORDS[m], "help": breakgrid.MODE_HELP[m]} for m in breakgrid.MODES],
            "most_columns": breakgrid.MOST_COLUMNS, "said": said}


def breaks_op(body):
    """One change to a channel's break grid, from its page. Kept at once. reset: the channel goes back to the order it had
    before grids, and the page shows that order as its grid again."""
    cid, which = str(body.get("cid") or ""), str(body.get("grid") or "")
    op = body.get("op") if isinstance(body.get("op"), dict) else {}
    with _grid_lock:
        s = state()
        ch = find(s, cid)
        if not ch:
            raise breakgrid.GridError("That channel has gone")
        if which not in breakgrid.GRIDS:
            raise breakgrid.GridError("That grid is not known")
        if op.get("op") == "reset":
            (ch.get("break_grids") or {}).pop(which, None)
        else:
            ch.setdefault("break_grids", {})[which] = breakgrid.apply(breakgrid.view_of(ch, which), op)
        save(s)
    return breaks_state(cid)


def file_sizes():
    """What each file in the plug-in's clips folder weighs and when it was added: {name: (bytes, seconds since 1970)}."""
    out = {}
    try:
        with os.scandir(os.path.join(sbplugin.DATA, CLIPS)) as it:
            for e in it:
                if e.is_file():
                    st = e.stat()
                    out[e.name] = (st.st_size, st.st_mtime)
    except OSError:
        pass
    return out


def files_state(query, said=""):
    """One page of the file lists for the page: the rows asked for and what it needs to draw its filters."""
    s = state()
    chans = numbered(s)
    names = {c["id"]: c["name"] for c in chans}
    cid = str(query.get("channel") or "")
    cid = cid if cid in names else (chans[0]["id"] if chans else "")

    def one(k, allowed, default):
        v = str(query.get(k) or default)
        return v if v in allowed else default
    try:
        page = int(query.get("page") or 1)
    except ValueError:
        page = 1
    got = filelist.query(filelist.rows(s, file_sizes(), plays.read(sbplugin.DATA)), str(query.get("q") or "")[:80], one("kind", filelist.KINDS, ""), cid,
                         one("scope", filelist.SCOPES, "all"), one("length", filelist.LENGTHS, "any"), one("sound", filelist.SOUNDS, "any"),
                         one("sort", filelist.SORTS, "name"), str(query.get("order") or "") == "desc", page)
    for r in got["rows"]:
        r["held_names"] = ["The station" if h == "station" else names.get(h, "A removed channel") for h in r["held"]]
        r["used_names"] = [names[u] for u in r["used_by"] if u in names]
    return {**got, "cid": cid, "channels": [{"id": c["id"], "name": c["name"], "number": c["number"]} for c in chans],
            "kinds": filelist.KINDS, "sorts": filelist.SORTS, "scopes": filelist.SCOPES, "lengths": filelist.LENGTHS, "sounds": filelist.SOUNDS, "said": said}


def files_op(body):
    """Several files added to, or taken off, one channel's own list (or the station's), in one change."""
    with _lock:
        s = state()
        where = str(body.get("to") or "")
        n = filelist.change(s, body.get("keys"), where, str(body.get("op") or ""))
        save(s)
    name = "the station" if where == "station" else (find(s, where) or {}).get("name", "the channel")
    verb = "Added to" if body.get("op") == "add" else "Removed from"
    return {"said": f"{verb} {name}: {sbplugin.plural(n, 'file')}. Files stay in the plug-in's folder", "changed": n}


# The web server -------------------------------------------------------------------------------------------------------
def studio_entry():
    """The one page Starboard lists for this plug-in (1.0.0): a link to the studio, which holds everything else. Starboard alone
    can ask for it (the key), so the studio's address, which carries the station's token, is never sent to anyone else."""
    s = state()
    base = address()
    n = sbplugin.plural(len(s["channels"]), "channel")
    item = {"id": "studio", "title": "The studio", "group": "Studio", "state": "ok", "state_label": "Ready",
            "detail": f"{station_name()}: {n}. Networks and channels, the schedule, breaks, broadcast packs, the media library and the station's settings.",
            "actions": []}
    out = {"type": "list", "title": "Studio", "items": [item],
           "intro": "Everything about your channels is in the studio. It opens in its own tab and is made for a computer screen."}
    if base:
        item["link"] = {"url": f"{base}/t/{s['token']}/studio", "label": "Open the studio"}
        if not s["channels"]:  # Set up your first channel (DASH-854): the studio opened straight at the wizard
            out["items"].insert(0, {"id": "setup", "title": "Set up your first channel", "group": "Studio", "state": "ok", "state_label": "Start here",
                                    "detail": "A few questions take you from nothing to a channel in Jellyfin's Live TV, or a network with its channels.",
                                    "actions": [], "link": {"url": f"{base}/t/{s['token']}/studio#/setup", "label": "Set up your first channel"}})
    else:
        out["notices"] = [{"id": "address", "tone": "warning", "title": "The studio cannot be opened yet", "text": NO_ADDRESS}]
    err = sbplugin.last_error()
    if err:
        out["notices"] = out.get("notices", []) + [{"id": "error", "tone": "warning", "title": "The last refresh did not finish", "text": err}]
    return out


# The plain home page, on the design system (DASH-866): its tokens, components and font from /assets/, and the device's light or dark.
HOME = """<!doctype html><html lang="en-GB" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}</title><link rel="stylesheet" href="/assets/tokens.css"><link rel="stylesheet" href="/assets/components.css">
<script src="/assets/theme.js"></script></head>
<body><main class="page"><div class="prose"><h1>{name}</h1><p>{count}. They are in Jellyfin's Live TV, at the top of the channel list.</p>
<p>Change the channels in the studio. Open it from Starboard: Settings, Plug-ins, Create your own TV channel, then <strong>Open the studio</strong>,
in a desktop browser.</p></div></main></body></html>"""
HOME_ASSETS = ("tokens.css", "components.css", "font.woff2", "theme.js")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def version_string(self):
        return "tv-station"  # not the Python and server version (a scanner's "Server leaks version" warning)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")  # every answer, so a browser never guesses a type
        super().end_headers()

    def _json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _drain(self, left):
        """Reads and drops what is left of a request body a refusal did not read, so the connection stays in step with the next request.
        A body too large to be worth reading closes the connection instead."""
        if left <= 0:
            return
        if left > 8 * 1024 * 1024:
            self.close_connection = True
            return
        while left > 0:
            got = self.rfile.read(min(65536, left))
            if not got:
                self.close_connection = True
                return
            left -= len(got)

    def _bytes(self, status, data, kind, cache=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        if cache:
            self.send_header("Cache-Control", cache)
        if kind.startswith("text/html"):  # the plain home page: no scripts, no framing (a scanner's CSP and clickjacking warnings)
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; font-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        return sbplugin.read_json_body(self.headers, self.rfile)

    def _keyed(self):
        return secrets.compare_digest(self.headers.get("X-Api-Key") or "", sbplugin._key() or secrets.token_hex(8))

    def _base(self, token):
        host = self.headers.get("Host") or ""
        if not re.match(r"^[A-Za-z0-9.\-\[\]:]+$", host):
            return address() + f"/t/{token}"
        return f"http://{host}/t/{token}"

    def _can(self):
        _req.can = frozenset(w.strip() for w in (self.headers.get("X-Starboard-Can") or "").split(",") if w.strip())

    def do_GET(self):  # noqa: N802
        self._can()
        url = urllib.parse.urlparse(self.path)
        p = url.path
        try:
            if p == "/health":
                return self._json(200, {"ok": True, "ffmpeg": stream.has_ffmpeg()})
            if p == "/card":
                return self._json(200, card())
            if p == "/channels":  # the one page Starboard lists for this plug-in: a link to the studio (1.0.0)
                if not self._keyed():
                    return self._json(403, {"error": "Only Starboard may open this"})
                return self._json(200, studio_entry())
            if p == "/":
                self._learn()
                s = state()
                page = HOME.format(name=html.escape(station_name()), count=html.escape(sbplugin.plural(len(s["channels"]), "channel").capitalize()))
                return self._bytes(200, page.encode(), "text/html; charset=utf-8")
            if p.startswith("/assets/") and p[len("/assets/"):] in HOME_ASSETS:  # the home page's design system files
                data, kind = studiopage.asset(p[len("/assets/"):])
                return self._bytes(200, data, kind, "max-age=86400")
            m = re.match(r"^/t/([A-Za-z0-9_-]+)/(.+)$", p)
            if m:
                return self._tv(m.group(1), m.group(2), urllib.parse.parse_qs(url.query))
            return self._json(404, {"error": "Not found"})
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as e:  # noqa: BLE001 - the caller reads why
            return self._json(502, {"error": f"{e}"[:200]})

    def _learn(self):
        host = self.headers.get("Host") or ""
        if re.match(r"^[A-Za-z0-9.\-]+:\d+$", host) and not host.startswith(("localhost", "127.")):
            learned = sbplugin.remember("learned", {}) or {}
            if learned.get("address") != f"http://{host}":
                sbplugin.keep("learned", {"address": f"http://{host}", "at": int(time.time())})
                threading.Thread(target=connect_jellyfin, daemon=True).start()

    def _tv(self, token, rest, query):
        s = state()
        if not secrets.compare_digest(token, s["token"]):
            return self._json(404, {"error": "Not found"})
        base = self._base(token)
        chans = numbered(s)
        if rest == "channels.m3u":
            return self._bytes(200, guide.m3u(chans, base, station_name()).encode(), "audio/x-mpegurl; charset=utf-8")
        if rest == "guide.xml":
            cfg = settings()
            days = max(1, min(14, int(cfg.get("guide_days") or 7)))
            lang = language(cfg)
            xml = guide.xmltv(chans, base, station_name(cfg), days=days, lang=lang, localise=localiser(lang))
            ask_titles([], lang)  # programmes with no title in the language yet were put in the queue: asked for now
            # Kept for the pages (0.2.0): when Jellyfin last read it and how many programmes it held, so the owner can
            # tell it worked. About once a day, so the small file is rarely written.
            sbplugin.keep("guide_read", {"at": int(time.time()), "programmes": xml.count("<programme "), "days": days,
                                         "channels": sum(1 for c in chans if c.get("on", True))})
            if renamed():
                later_jellyfin()
            return self._bytes(200, xml.encode(), "application/xml; charset=utf-8")
        m = re.match(r"^logo/([0-9a-f]{8})\.png$", rest)
        if m:
            ch = find(s, m.group(1))
            path = ch and (logo_file(ch["id"], channel_pack(s, ch)) or made_logo(ch))
            if not path:
                return self._json(404, {"error": "No logo"})
            with open(path, "rb") as f:
                return self._bytes(200, f.read(), "image/png", "max-age=3600")
        m = re.match(r"^art/([0-9a-fA-F]{32})\.jpg$", rest)
        if m:
            c = jf_conf()
            data = sbplugin.fetch(f"{c.get('url', '').rstrip('/')}/Items/{m.group(1)}/Images/Primary?maxWidth=600&quality=85",
                                  sbplugin.jellyfin_headers(c.get("api_key", "")), raw=True)
            return self._bytes(200, data, "image/jpeg", "max-age=86400")
        m = re.match(r"^preview/([0-9a-f]{8})\.png$", rest)
        if m:
            kind = (query.get("kind") or [""])[0]
            kind = kind if kind in ("card", "ident", "sting", "promo", "holding") else "programme"
            return self._bytes(200, preview(m.group(1), kind), "image/png", "no-store")
        m = re.match(r"^animation/([0-9a-f]{8}|station)/([a-z]+)\.mp4$", rest)
        if m:
            return self._bytes(200, anim_preview(m.group(1), m.group(2)), "video/mp4", "no-store")
        m = re.match(r"^stream/([0-9a-f]{8})\.ts$", rest)
        if m:
            return self._stream(m.group(1))
        if rest == "studio" or rest.startswith("studio/assets/"):
            return self._studio_page(token, rest)
        m = re.match(r"^studio/api/logo/([0-9a-f]{8})$", rest)
        if m:
            try:
                p = safepath.inside(os.path.join(sbplugin.DATA, LOGOS), f"{m.group(1)}.png")
                with open(p, "rb") as f:
                    return self._bytes(200, f.read(), "image/png", "no-cache")
            except (OSError, ValueError):
                return self._json(404, {"error": "Not found"})
        if rest == "studio/api/frame":
            try:
                return self._bytes(200, studio_frame(query.get("key", [""])[0]), "image/png", "max-age=3600")
            except (LookupError, OSError, subprocess.SubprocessError):
                return self._json(404, {"error": "Not found"})
        if rest.startswith("studio/api/"):
            try:
                return self._json(200, studio_get(rest[len("studio/api/"):], s, {k: (v or [""])[0] for k, v in query.items()}))
            except LookupError as e:
                return self._json(404, {"error": str(e)})
        if rest == "music" or rest.startswith("music/"):
            return self._music_get(rest, query)
        m = re.match(r"^download/([a-z-]+\.(png|zip))$", rest)
        if m:
            data, kind, filename = download(m.group(1), query)
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", f'attachment; filename="{download_file_name(filename)}"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return None
        return self._json(404, {"error": "Not found"})


    def _music_get(self, rest, query):
        """What the studio reads about music: the credits as plain text, a track to play, and a pack made with the music."""
        one = {k: (v or [""])[0] for k, v in query.items()}
        if rest == "music/credits.txt":
            return self._bytes(200, credits.plain_text(musicpage.credit_rows()).encode(), "text/plain; charset=utf-8", "no-cache")
        if rest == "music/api/audio":
            s = state()
            ch = find(s, one.get("channel", "")) or (s["channels"][0] if s["channels"] else {})
            rec = musicpage.resolve(s, ch, one.get("ref", ""), channel_pack(s, ch) if ch else None)
            if not rec or not rec.get("path"):
                return self._json(404, {"error": "That track is not here"})
            return self._file(rec["path"], "audio/mp4" if rec["path"].endswith(".m4a") else "audio/mpeg")
        if rest == "music/api/export":
            m = re.fullmatch(r"[0-9a-f]{8}", one.get("channel", ""))
            ch = m and find(state(), one["channel"])
            folder = musicpage.export_dir()
            name = next((f for f in sorted(os.listdir(folder)) if ch and f.startswith(ch["id"] + "-") and f.endswith(".zip")), None) if os.path.isdir(folder) else None
            if not name:
                return self._json(404, {"error": "Make the pack with your music first"})
            with open(os.path.join(folder, name), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", f'attachment; filename="{name.split("-", 1)[1][:-4]}-with-music.zip"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return None
        return self._json(404, {"error": "Not found"})

    def _file(self, path, kind):
        """A file of the plug-in's own, with byte ranges so a player can start part way in (the part of a track is played from From)."""
        size = os.path.getsize(path)
        start, end = 0, size - 1
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start >= size or end < start:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return None
            end = min(end, size - 1)
        partial = (start, end) != (0, size - 1)
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", kind)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        return None

    def _studio_page(self, token, rest):
        """The studio's page and its static files (0.23.0): built in CI into studio-dist/, so nothing here needs Node."""
        if rest == "studio":
            data, kind = studiopage.page(token).encode(), "text/html; charset=utf-8"
        else:
            got = studiopage.asset(rest[len("studio/assets/"):])
            if got is None:
                return self._json(404, {"error": "Not found"})
            data, kind = got
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)
        return None


    def _stream(self, cid):
        s = state()
        ch = find(s, cid)
        if not ch or not ch.get("on", True):
            return self._json(404, {"error": "No such channel"})
        cfg = settings()
        most = max(1, min(6, int(cfg.get("most_at_once") or 2)))
        grace = max(5, min(300, int(cfg.get("stop_after") or 30)))
        if _example["making"]:
            return self._json(503, {"error": "The example pack is being made, which takes a minute or two. Choose the channel again then"})
        promo.stop()  # a promo being made gives way at once: nothing is made while anyone watches
        draw.stop()  # and so does a style being made (0.13.0)
        breaks.stop()  # and so does a search for breaks inside programmes (0.4.0)
        three_d.stop()  # and a check for 3D films (0.5.5)
        try:
            hub = _streams.get(cid, plan_for(cid), most, grace, on_piece=lambda piece, secs: note_played(cid, piece, secs))
        except stream.Busy as e:
            return self._json(503, {"error": str(e)})
        q = hub.join()
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            while True:
                chunk = q.get(timeout=60)
                if chunk is None:
                    break
                self.wfile.write(chunk)
        except Exception:  # noqa: BLE001 - the viewer went, or nothing came for a minute
            pass
        finally:
            hub.leave(q)

    def do_POST(self):  # noqa: N802
        self._can()
        url = urllib.parse.urlparse(self.path)
        p = url.path
        try:
            if p in ("/update/before", "/update/after"):
                body = self._body()
                if p == "/update/before":
                    _streams.stop_all()
                    return self._json(200, sbplugin.before_update(body))
                return self._json(200, sbplugin.after_update(body))
            if p == "/channels":
                if not self._keyed():
                    return self._json(403, {"error": "Only Starboard may change this"})
                self._body()
                return self._json(200, studio_entry())
            if p == "/jobs/refresh":
                if sbplugin.holding():
                    return self._json(200, {"said": "Not started: the plug-in is about to be updated"})
                with sbplugin.working("refresh"):
                    return self._json(200, refresh_all())
            m = re.match(r"^/t/([A-Za-z0-9_-]+)/studio/api/op$", p)
            if m:
                if not secrets.compare_digest(m.group(1), state()["token"]):
                    return self._json(404, {"error": "Not found"})
                if (self.headers.get("Content-Type") or "").split(";")[0] != "application/json":
                    return self._json(415, {"error": "Send JSON"})
                try:
                    return self._json(200, studio_op(self._body()))
                except trim.TrimError as e:
                    return self._json(400, {"error": str(e)[:300], "fields": e.errors})
                except wizard.SetupError as e:  # Set up a channel or network: the step (and channel) the problem belongs to
                    return self._json(400, {"error": str(e)[:300], "step": e.step, "index": e.index})
                except (model.ModelError, grid.GridError, breakgrid.GridError, FileNotFoundError, OSError, ValueError) as e:  # ValueError: the sentences of guards, kits, files and music
                    return self._json(400, {"error": str(e)[:300]})
            m = re.match(r"^/t/([A-Za-z0-9_-]+)/studio/api/upload/(style|media|music|logo|packzip)$", p)
            if m:  # a file chosen or dropped in the studio: streamed to disk by the same functions the old pages use (phase 4)
                if not secrets.compare_digest(m.group(1), state()["token"]):
                    return self._json(404, {"error": "Not found"})
                q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items() if v}
                body, n = _Counting(self.rfile), 0
                try:
                    n = sbplugin.content_length(self.headers)  # a bad length is refused, never read (the shared check)
                    if m.group(2) == "style":
                        with sbplugin.working("a file being added"):
                            return self._json(200, stylepage.upload(q.get("kit", ""), q.get("name", ""), n, body))
                    if m.group(2) == "music":
                        return self._json(200, music_upload(n, body))
                    if m.group(2) == "logo":
                        with sbplugin.working("a logo being added"):
                            return self._json(200, studio_logo_upload(q.get("channel", ""), q.get("name", ""), n, body))
                    if m.group(2) == "packzip":
                        with sbplugin.working("a pack being checked"):
                            return self._json(200, studio_pack_zip(q.get("to", "station"), q.get("name", ""), n, body))
                    with sbplugin.working("a file being added"):
                        return self._json(200, studio_media_upload(q.get("role", ""), q.get("to", "station"), q.get("name", ""), n, body))
                except (ValueError, OSError) as e:
                    self._drain(n - body.n)  # a refusal before the file was read must not leave it to be read as the next request
                    return self._json(400, {"error": str(e)[:300]})
            if p == "/jobs/promos":
                if sbplugin.holding():
                    return self._json(200, {"said": "Not started: the plug-in is about to be updated"})
                with sbplugin.working("promos"):
                    return self._json(200, promos_job())
            if p == "/jobs/three-d":
                if sbplugin.holding():
                    return self._json(200, {"said": "Not started: the plug-in is about to be updated"})
                with sbplugin.working("3D films"):
                    return self._json(200, three_d_job())
            if p == "/jobs/adverts":
                if sbplugin.holding():
                    return self._json(200, {"said": "Not started: the plug-in is about to be updated"})
                with sbplugin.working("adverts from video addresses"):
                    return self._json(200, webads_job())
            if p == "/jobs/breaks":
                if sbplugin.holding():
                    return self._json(200, {"said": "Not started: the plug-in is about to be updated"})
                with sbplugin.working("breaks"):
                    return self._json(200, breaks_job())
            if p == "/actions/promos":
                threading.Thread(target=lambda: _safe(promos_job), daemon=True).start()
                return self._json(200, {"said": "Making coming-up trailers one at a time, at the lowest priority, unless someone is watching"})
            if p == "/actions/example":
                if load_pack("example") and state().get("station_pack") == "example":
                    return self._json(200, {"said": "The example pack is in use already"})
                make_example(use=True)
                return self._json(200, {"said": "The example pack is being made, and is used for every channel without a pack of its own"})
            if p == "/actions/refresh":
                threading.Thread(target=lambda: _safe(refresh_all), daemon=True).start()
                return self._json(200, {"said": "Reading every channel's programmes from Jellyfin again"})
            if p == "/actions/guide":
                def again():
                    note = connect_jellyfin()
                    if not note and address():
                        refresh_jellyfin_guide()
                threading.Thread(target=lambda: _safe(again), daemon=True).start()
                return self._json(200, {"said": "Jellyfin is reading the guide again."})
            if p == "/actions/stop":
                n = _streams.stop_all()
                return self._json(200, {"said": f"Stopped {sbplugin.plural(n, 'channel')}" if n else "Nothing was streaming"})
            return self._json(404, {"error": "Not found"})
        except ValueError as e:
            return self._json(400, {"error": f"{e}"[:200]})
        except Exception as e:  # noqa: BLE001 - Starboard shows the sentence
            return self._json(502, {"error": f"{e}"[:200]})


stylepage.bind(state=lambda: state(), save=lambda s: save(s), lock=_lock, pack_dir=lambda n: pack_dir(n),
               drop_pack=lambda n: _packs.pop(n, None), playing=lambda: _streams.playing())
musicpage.bind(state=lambda: state(), save=lambda s: save(s), lock=_lock, channel_pack=lambda s, ch: channel_pack(s, ch),
               music_files=lambda tracks: music_files(tracks), data=sbplugin.DATA)


def _safe(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001 - kept for the card
        sbplugin.keep("_error", {"at": time.time(), "text": f"{type(e).__name__}: {e}"[:200]})


def main():
    os.makedirs(os.path.join("/tmp", "tv-station"), exist_ok=True)  # nosec B108 - the plug-in's own container /tmp, not shared
    state()  # brings the station file to schema 2 first, with a backup (migrate.py)
    if _mig.get("said"):
        print(_mig["said"], flush=True)
    # Once after a start, the channels are added to Jellyfin if they are not there yet. Nothing else runs at rest.
    threading.Timer(20, lambda: _safe(connect_jellyfin)).start()
    port = int(os.environ.get("PORT", 8080))
    print(f"Create your own TV channel {VERSION} listening on {port}", flush=True)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
    Server(("0.0.0.0", port), Handler).serve_forever(poll_interval=60)  # inside its own container  # nosec B104


if __name__ == "__main__":
    main()
