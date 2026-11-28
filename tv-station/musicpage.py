"""The plug-in's own page Music for your channel (0.20.0, DASH-667): the server side of the chooser, the part of a track for a short title
clip, Export with the music I use and the Music credits page. It is drawn by music.html and music.js.

A channel keeps, in its own settings:
  music_uses  [{"pack_file": "*" or "idents/ident01.mp4", "track": "pool:<id>" | "mine:<file>" | "own:<path in the pack>", "from": 12, "to": 17,
                "fit": "fade" or "repeat"}]       the part of a track a short title clip plays (trim.py cuts it once, on Save)
  pool_music  ["pool:<id>", ...]                  tracks from the pool the coming-up trailers may use, whole and looped as before
Nothing here changes the pack or the pool. The pool is /data/music-pool (pool.py).
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

import credits
import kit
import pack
import pool
import sbplugin
import trim

MOST_USES = 40
MOST_TRAILER = 10
_ctx = {}
_index_cache = {"mtime": None, "tracks": []}


def bind(**things):
    """What the page needs from app.py: state, save, lock, channel_pack, music_files (uploaded music), data (the plug-in's folder)."""
    _ctx.update(things)


def root():
    return pool.root_of(_ctx.get("data") or sbplugin.DATA)


def pool_tracks():
    """The installed pool, read again only when index.json changes."""
    path = os.path.join(root(), "index.json")
    try:
        m = os.path.getmtime(path)
    except OSError:
        return []
    if _index_cache["mtime"] != m:
        _index_cache.update(mtime=m, tracks=pool.index(root()))
    return _index_cache["tracks"]


def _forget():
    _index_cache["mtime"] = None


# Tracks -----------------------------------------------------------------------------------------------------------------
def kit_of(folder):
    """What a pack's kit.json says (suggestions, its own bed's credit), or {} when it has none."""
    try:
        with open(os.path.join(folder, "kit.json"), encoding="utf-8") as f:
            return kit.read_kit_json(f.read(70000))
    except (OSError, kit.KitError):
        return {}


def own_beds(p):
    """A pack's own music, as records."""
    music = kit_of(p["folder"]).get("music") or {}
    out = []
    for m in p.get("music") or []:
        name = os.path.basename(m["path"])
        out.append({"ref": f"own:{m['path']}", "id": f"own-{name}", "title": f"{p.get('name') or 'The pack'}, its own music", "maker": "", "licence": "",
                    "credit": music.get("own_credit") or "This music is part of the pack. Its licence is in the pack's LICENCE.txt.",
                    "path": os.path.join(p["folder"], m["path"]), "dur": float(m.get("dur") or 0), "kind": "own", "gain": float(m.get("gain") or 0),
                    "tags": {}, "sha256": "", "own_use": False, "in_pack": True})
    return out


def pool_record(t):
    path = pool.track_path(root(), t)
    return {**t, "ref": f"pool:{t['id']}", "kind": "pool", "path": path, "own_use": False, "gain": 0.0}


def mine_records(s, ch):
    """The music the owner uploaded before (for the station and for this channel): their own use only unless they state a licence."""
    out = []
    mine = _ctx["music_files"]
    for tracks in (ch.get("music"), s.get("music")):
        for m in tracks or []:
            got = mine([m])
            if got:
                out.append({"ref": f"mine:{m['file']}", "id": f"mine-{m.get('id')}", "title": str(m.get("title") or m["file"]), "maker": "", "licence": "",
                            "credit": credits.UNKNOWN, "path": got[0]["file"], "dur": float(m.get("dur") or 0), "kind": "mine", "tags": {},
                            "sha256": hashlib.sha256(f"{m['file']}|{os.path.getsize(got[0]['file'])}".encode()).hexdigest(), "own_use": True,
                            "gain": float(m.get("gain") or 0)})
    return out


def resolve(s, ch, ref, p=None):
    """A track by its ref ("pool:<id>", "own:<path>", "mine:<file>") for this channel, or None."""
    kind, _, rest = str(ref or "").partition(":")
    if kind == "pool":
        t = next((x for x in pool_tracks() if x.get("id") == rest), None)
        return pool_record(t) if t and pool.track_path(root(), t) else None
    if kind == "own" and p:
        return next((r for r in own_beds(p) if r["ref"] == ref), None)
    if kind == "mine":
        return next((r for r in mine_records(s, ch) if r["ref"] == ref), None)
    return None


def sha_of(rec):
    """What names the track in a cut: its hash for a pool track, and for the others a hash of the file."""
    if rec.get("sha256"):
        return rec["sha256"]
    with contextlib.suppress(OSError):
        st = os.stat(rec["path"])
        return hashlib.sha256(f"{rec['path']}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()
    return hashlib.sha256(rec["path"].encode()).hexdigest()


def length_of(rec):
    if rec.get("dur"):
        return float(rec["dur"])
    info = pack.probe(rec["path"])
    return float(info.get("duration") or 0)


# Uses -------------------------------------------------------------------------------------------------------------------
def idents_of(p):
    return [{"file": i["path"], "dur": float(i["dur"])} for i in (p or {}).get("idents") or []]


def use_for(ch, ident_path):
    """The use that applies to one short title clip of the pack: its own, else the one for every clip."""
    uses = ch.get("music_uses") or []
    return next((u for u in uses if u.get("pack_file") == ident_path), None) or next((u for u in uses if u.get("pack_file") == "*"), None)


def shortest(p, pack_file):
    clips = [i for i in idents_of(p) if pack_file in ("*", i["file"])]
    return min((c["dur"] for c in clips), default=0.0), clips


def prepare_use(s, ch, p, body):
    """Checks one use and cuts the sound for each clip it covers, without changing anything kept. Returns the use.
    Raises trim.TrimError (messages for the fields) or ValueError."""
    if not p or not p.get("idents"):
        raise ValueError("This channel's branding has no short title clips to put music on")
    pack_file = str(body.get("pack_file") or "*")
    if pack_file != "*" and pack_file not in {i["file"] for i in idents_of(p)}:
        raise ValueError("That short title clip is not in the pack")
    rec = resolve(s, ch, body.get("track"), p)
    if not rec or not rec.get("path"):
        raise ValueError("That track is not installed. Add its volume first")
    short, clips = shortest(p, pack_file)
    start, end = trim.validate(body.get("from"), body.get("to"), length_of(rec), short)
    fit = "repeat" if body.get("fit") == "repeat" else "fade"
    trim.fit_for(end - start, short, fit)
    for c in clips:  # one cut for each clip, so a clip of another length ends with its picture
        trim.render(root(), rec["path"], sha_of(rec), start, end, c["dur"], fit)
    return {"pack_file": pack_file, "track": rec["ref"], "from": start, "to": end, "fit": fit}


def keep_use(ch, use):
    """Keeps a use on the channel, in place of any for the same clip."""
    uses = [u for u in ch.get("music_uses") or [] if u.get("pack_file") != use["pack_file"]]
    if len(uses) >= MOST_USES:
        raise ValueError("There are too many parts chosen. Clear one first")
    ch["music_uses"] = uses + [use]


def sound_for(s, ch, p, ident):
    """The cut file the stream should play for a pack's short title clip, or None (the clip then plays its own sound). Never cuts."""
    use = use_for(ch, ident["path"])
    if not use:
        return None
    rec = resolve(s, ch, use.get("track"), p)
    if not rec or not rec.get("path"):
        return None
    try:
        fit = trim.fit_for(use["to"] - use["from"], float(ident["dur"]), use.get("fit") or "fade")
    except trim.TrimError:
        return None
    path = trim.cut_path(root(), trim.key_of(sha_of(rec), use["from"], use["to"], float(ident["dur"]), fit))
    return path if os.path.isfile(path) else None


def trailer_files(s, ch):
    """Pool tracks chosen for a channel's trailers, as promo.py takes them: [{"file", "gain"}]."""
    out = []
    for ref in ch.get("pool_music") or []:
        rec = resolve(s, ch, ref)
        if rec and rec.get("path"):
            out.append({"file": rec["path"], "gain": rec["gain"]})
    return out


def in_use(tid):
    """The names of the channels that use a pool track, for pool.remove."""
    s = _ctx["state"]()
    ref = f"pool:{tid}"
    out = []
    for ch in s["channels"]:
        if ref in (ch.get("pool_music") or []) or any(u.get("track") == ref for u in ch.get("music_uses") or []):
            out.append(ch["name"])
    return out


# What the page shows --------------------------------------------------------------------------------------------------
def card(rec, base, state_label=""):
    """One track as the page draws it."""
    tags = rec.get("tags") or {}
    return {"ref": rec["ref"], "title": rec.get("title") or rec["id"], "maker": rec.get("maker") or "", "licence": rec.get("licence") or "",
            "credit": rec.get("credit") or "", "mood": tags.get("mood") or [], "tempo": tags.get("tempo") or "", "loop": bool(tags.get("loop")),
            "dur": round(float(rec.get("dur") or 0), 1), "from_pack": rec.get("from_pack") or "", "kind": rec["kind"], "own_use": bool(rec.get("own_use")),
            "audio": f"music/api/audio?ref={rec['ref']}", "state": state_label}


def overview(cid="", base=""):
    s = _ctx["state"]()
    chans = [{"id": c["id"], "name": c["name"], "number": c.get("number")} for c in s["channels"] if c.get("on", True)]
    ch = next((c for c in s["channels"] if c["id"] == cid), None) or (s["channels"][0] if s["channels"] else None)
    out = {"channels": chans, "cid": ch["id"] if ch else "", "volumes": pool.volumes(root()), "pool": {"tracks": len(pool_tracks()), "bytes": pool.pool_size(root()),
           "most": pool.POOL_TRACKS}, "moods": list(pool.MOODS), "tempos": list(pool.TEMPOS), "base": base}
    if not ch:
        return {**out, "pack": None, "idents": [], "pack_tracks": [], "all_tracks": [], "mine": [], "uses": [], "trailers": [], "credits": credit_rows()}
    p = _ctx["channel_pack"](s, ch)
    sug = (kit_of(p["folder"]).get("music") or {}).get("suggested", []) if p else []
    have = {t["id"]: t for t in pool_tracks()}
    pack_tracks = [card(r, base, "Pack's own") for r in own_beds(p)] if p else []
    for sgg in sug:
        t = have.get(sgg["pool"])
        if t and pool.track_path(root(), t):
            pack_tracks.append(card(pool_record(t), base, "Suggested"))
        else:
            pack_tracks.append({"ref": f"pool:{sgg['pool']}", "title": sgg.get("title") or sgg["pool"], "state": "Not installed", "credit": sgg.get("credit") or "",
                                "licence": sgg.get("licence") or "", "kind": "missing", "mood": [], "tempo": "", "loop": False, "dur": 0, "maker": "",
                                "from_pack": "", "own_use": False, "audio": ""})
    suggested_ids = {x["ref"] for x in pack_tracks}
    all_tracks = [card(pool_record(t), base, "From the pool") for t in pool_tracks() if f"pool:{t['id']}" not in suggested_ids and pool.track_path(root(), t)]
    uses = []
    for u in ch.get("music_uses") or []:
        rec = resolve(s, ch, u.get("track"), p)
        uses.append({**u, "title": rec["title"] if rec else "A track that is not installed", "from_words": trim.words(u["from"]), "to_words": trim.words(u["to"]),
                     "missing": not rec})
    trailers = []
    for ref in ch.get("pool_music") or []:
        rec = resolve(s, ch, ref)
        trailers.append({"ref": ref, "title": rec["title"] if rec else "A track that is not installed", "missing": not rec})
    return {**out, "pack": {"name": p.get("name") or "", "has_idents": bool(p.get("idents"))} if p else None, "idents": idents_of(p), "pack_tracks": pack_tracks,
            "all_tracks": all_tracks, "mine": [card(r, base, "My music") for r in mine_records(s, ch)], "uses": uses, "trailers": trailers,
            "credits": credit_rows()}


def credit_rows():
    """The Music credits page: every track in use anywhere, once, with where it is used and the change lines."""
    s = _ctx["state"]()
    used = []
    for ch in s["channels"]:
        p = _ctx["channel_pack"](s, ch)
        for u in ch.get("music_uses") or []:
            rec = resolve(s, ch, u.get("track"), p)
            if rec:
                used.append({"rec": rec, "where": [f"{ch['name']}, short title clips"], "changes": trim.change_line(u["from"], u["to"], u.get("fit") or "fade")})
        for ref in ch.get("pool_music") or []:
            rec = resolve(s, ch, ref)
            if rec:
                used.append({"rec": rec, "where": [f"{ch['name']}, coming-up trailers"], "changes": ""})
        if p and p.get("music"):
            for r in own_beds(p)[:1]:
                used.append({"rec": r, "where": [f"{ch['name']}, coming-up trailers (the pack's own music)"], "changes": ""})
    return credits.page_rows(used)


# Pool volumes -------------------------------------------------------------------------------------------------------------
def install_volume(zip_path):
    got = pool.install(zip_path, root())
    _forget()
    return got


def remove_volume(vid):
    gone = pool.remove(root(), vid, in_use=in_use)
    _forget()
    return gone


# Export with the music I use ---------------------------------------------------------------------------------------------
def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40] or "track"


def export(s, ch, p, out_dir):
    """A copy of the channel's pack with the music it uses: the part of a track chosen for a short title clip baked into that clip's sound
    (the picture is copied), the trailer tracks added under promo/music (at most 20 files), LICENCE.txt and kit.json carrying every credit.
    A track that may not travel is left out, and said so. Returns {"file", "name", "left_out": [sentences], "embedded": n}."""
    if not p:
        raise ValueError("This channel has no branding to export")
    os.makedirs(out_dir, exist_ok=True)
    left, entries, uses = [], [], []
    top = re.sub(r"[^A-Za-z0-9-]+", "-", p.get("name") or "My-pack").strip("-")[:40] or "My-pack"
    with tempfile.TemporaryDirectory(prefix="export-", dir=out_dir) as work:
        folder = os.path.join(work, "pack")
        shutil.copytree(p["folder"], folder, ignore=shutil.ignore_patterns("checked.json", ".*"))
        # short title clips: bake the chosen part into the clip's own sound
        for ident in p.get("idents") or []:
            use = use_for(ch, ident["path"])
            if not use:
                continue
            rec = resolve(s, ch, use["track"], p)
            why = credits.exportable(rec) if rec and rec["kind"] != "own" else ("" if rec else "Its track is no longer installed")
            if why:
                left.append(f"{ident['path']}: left with its own sound. {why}")
                continue
            fit = trim.fit_for(use["to"] - use["from"], float(ident["dur"]), use.get("fit") or "fade")
            cut = trim.render(root(), rec["path"], sha_of(rec), use["from"], use["to"], float(ident["dur"]), fit)
            target = os.path.join(folder, ident["path"])
            tmp = target + ".new.mp4"
            r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-threads", "1", "-filter_threads", "1",
                                "-i", target, "-i", cut, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                                "-y", tmp], capture_output=True, timeout=300, check=False, preexec_fn=pack._nice)
            if r.returncode != 0 or not os.path.isfile(tmp):
                left.append(f"{ident['path']}: left with its own sound. The part could not be added")
                continue
            os.replace(tmp, target)
            entries.append({"file": ident["path"], "note": "short title clip, with a part of a track", "rec": rec,
                            "changes": trim.change_line(use["from"], use["to"], fit)})
            uses.append({"pack_file": ident["path"], "track": rec["ref"], "from": use["from"], "to": use["to"], "fit": fit})
        # trailer music: the whole track, into promo/music
        doc_path = os.path.join(folder, "pack.json")
        with open(doc_path, encoding="utf-8") as f:
            doc = json.load(f)
        promo = doc.get("promo") if isinstance(doc.get("promo"), dict) else None
        listed = list(promo.get("music") or []) if promo else []
        embedded = 0
        for ref in ch.get("pool_music") or []:
            rec = resolve(s, ch, ref)
            why = credits.exportable(rec) if rec else "It is no longer installed. Add its volume again, or remove it from the trailers"
            if not why and not promo:
                why = f"{rec['title']}: this branding has no coming-up trailer to put music on"
            if not why and len(listed) >= pack.MOST["music"]:
                why = f"{rec['title']}: a pack holds {pack.MOST['music']} music files at most"
            if why:
                left.append(f"Not added: {why}" if rec else f"A track used for the trailers was not added. {why}")
                continue
            ext = rec["path"].rpartition(".")[2]
            rel = f"promo/music/{slug(rec['title'])}.{ext}"
            os.makedirs(os.path.join(folder, "promo", "music"), exist_ok=True)
            shutil.copyfile(rec["path"], os.path.join(folder, rel))
            listed.append(rel)
            entries.append({"file": rel, "note": "from the music pool", "rec": rec, "changes": ""})
            embedded += 1
        if promo is not None and embedded:
            promo["music"] = listed
            with open(doc_path, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=1)
        # credits
        kit_doc = {}
        with contextlib.suppress(OSError, ValueError):
            with open(os.path.join(folder, "kit.json"), encoding="utf-8") as f:
                kit_doc = json.load(f)
        old = kit.read_music(kit_doc.get("music")) if isinstance(kit_doc, dict) else {}
        used_ids = {e["rec"].get("id") for e in entries}
        suggested = [x for x in old.get("suggested", []) if x["pool"] not in used_ids]
        block = credits.music_block(entries, [{"id": x["pool"], "title": x["title"], "credit": x["credit"], "licence": x["licence"]} for x in suggested])
        text = ""
        with contextlib.suppress(OSError):
            with open(os.path.join(folder, "LICENCE.txt"), encoding="utf-8") as f:
                text = f.read()
        with open(os.path.join(folder, "LICENCE.txt"), "w", encoding="utf-8") as f:
            f.write(credits.with_music(text or f"{p.get('name') or 'This pack'}: where each file came from\n", block))
        music = credits.kit_music(old.get("own"), [], uses)
        music["suggested"] = [dict(x) for x in suggested]
        if old.get("own_credit"):
            music["own_credit"] = old["own_credit"]
        music["included"] = [{"file": e["file"], "pool": e["rec"].get("id"), "title": e["rec"].get("title"), "licence": e["rec"].get("licence"),
                              "credit": str(e["rec"].get("credit") or "").strip(), "changes": e["changes"]} for e in entries]
        kit_doc = kit_doc if isinstance(kit_doc, dict) else {}
        kit_doc.update({"kit": 2, "music": music})
        kit_doc.setdefault("name", p.get("name") or "")
        with open(os.path.join(folder, "kit.json"), "w", encoding="utf-8") as f:
            f.write(credits.json_text(kit_doc))
        data = pack.zip_folder(folder, top)
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, f"{ch['id']}-{top}.zip")
    with open(target + ".part", "wb") as f:
        f.write(data)
    os.replace(target + ".part", target)
    return {"file": target, "name": f"{top}-with-music.zip", "left_out": left, "embedded": embedded, "baked": len(uses)}


def export_dir():
    return os.path.join(root(), "exports")


def clean_exports(keep_seconds=86400):
    """Exports older than a day go: they are made again in a moment."""
    with contextlib.suppress(OSError):
        for f in os.listdir(export_dir()):
            path = os.path.join(export_dir(), f)
            if os.path.isfile(path) and time.time() - os.path.getmtime(path) > keep_seconds:
                os.remove(path)


# Changes ----------------------------------------------------------------------------------------------------------------
def op(body, base=""):
    """One change from the page. Returns the page's state with what was said. trim.TrimError carries messages for the fields.
    The slow parts, cutting a part of a track and making an export, run without the station's lock, so a channel being watched is never held up."""
    action = str(body.get("action") or "")
    lock = _ctx["lock"]
    s = _ctx["state"]()
    cid = str(body.get("cid") or "")
    ch = next((c for c in s["channels"] if c["id"] == cid), None)
    said, extra = "", {}
    if action in ("save_ident", "clear_ident", "add_trailer", "remove_trailer", "export") and not ch:
        raise ValueError("That channel is not here any more")
    p = _ctx["channel_pack"](s, ch) if ch else None
    if action == "save_ident":
        use = prepare_use(s, ch, p, body)
        with lock:
            s = _ctx["state"]()
            keep_use(next(c for c in s["channels"] if c["id"] == cid), use)
            _ctx["save"](s)
        said = (f"Saved. {'Every short title clip' if use['pack_file'] == '*' else use['pack_file']} plays the part from "
                f"{trim.words(use['from'])} to {trim.words(use['to'])}")
    elif action == "export":
        got = export(s, ch, p, export_dir())
        extra = {"export": {"link": f"music/api/export?channel={ch['id']}", "name": got["name"], "left_out": got["left_out"],
                            "embedded": got["embedded"], "baked": got["baked"]}}
        said = (f"The pack with the music you use is ready: {got['embedded']} track{'s' if got['embedded'] != 1 else ''} added, "
                f"{got['baked']} short title clip{'s' if got['baked'] != 1 else ''} with a part of a track")
    elif action == "remove_volume":
        gone = remove_volume(str(body.get("volume") or ""))
        said = f"Removed the volume and {gone} track file{'s' if gone != 1 else ''}"
    elif action in ("clear_ident", "add_trailer", "remove_trailer"):
        with lock:
            s = _ctx["state"]()
            ch = next(c for c in s["channels"] if c["id"] == cid)
            if action == "clear_ident":
                ch["music_uses"] = [u for u in ch.get("music_uses") or [] if u.get("pack_file") != str(body.get("pack_file") or "*")]
                said = "The short title clips play their own sound again"
            elif action == "add_trailer":
                rec = resolve(s, ch, body.get("track"), p)
                if not rec or rec["kind"] == "own":
                    raise ValueError("Choose a track from the pool or your own music")
                if rec["ref"] not in (ch.get("pool_music") or []):
                    if len(ch.get("pool_music") or []) >= MOST_TRAILER:
                        raise ValueError(f"There are {MOST_TRAILER} tracks for the trailers already, the most. Remove one first")
                    ch["pool_music"] = (ch.get("pool_music") or []) + [rec["ref"]]
                said = f"{rec['title']} is now used for the coming-up trailers"
            else:
                ch["pool_music"] = [r for r in ch.get("pool_music") or [] if r != body.get("track")]
                said = "That track is no longer used for the coming-up trailers"
            _ctx["save"](s)
    else:
        raise ValueError("That is not something this page does")
    return {**overview(cid, base), "said": said, **extra}
