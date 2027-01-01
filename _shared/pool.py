"""The music pool (0.20.0, DASH-666): tracks kept once, with their credit and licence, for the idents and trailers of a channel.

A pool volume is a zip: pool.json (the record of each track), LICENCE.txt (each credit line, word for word) and tracks/<hash>.m4a
(or .mp3). It is installed into the plug-in's own folder, /data/music-pool:

  volumes/<volume id>/pool.json     the record of each volume, kept to check again and to say which volume brought a track
  tracks/<first 16 of sha256>.<ext> each track once, whatever volume brought it
  index.json                        the merged list the chooser reads, made again when a volume is added or removed
  cuts/<hash>.m4a                   the part of a track chosen for an ident (trim.py), safe to delete

pool.check(folder) is the upload check, like pack.check. It refuses a track with no credit, no source link or a licence that is not on
the allowed list, a hash that does not match the file, a length outside 30 to 60 seconds, or a LICENCE.txt that leaves a credit out.
Nothing here is trusted: the zip is unpacked by name and size only, and nothing is run from it.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile

import packchecks as pack
import safepath

POOL = 1
# The licences a track may carry (style-library/README.md, rules of 28 November 2026). Share-alike, GPL family, NonCommercial,
# NoDerivatives and unknown licences are never in a volume.
ALLOWED = ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0", "Unlicense", "CC-BY-3.0", "CC-BY-4.0", "OFL-1.1")
CREDIT_NEEDED = ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC-BY-3.0", "CC-BY-4.0", "OFL-1.1")
LICENCE_URLS = {"CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/", "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
                "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/", "MIT": "https://opensource.org/license/mit",
                "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0", "BSD-2-Clause": "https://opensource.org/license/bsd-2-clause",
                "BSD-3-Clause": "https://opensource.org/license/bsd-3-clause", "ISC": "https://opensource.org/license/isc-license-txt",
                "Unlicense": "https://unlicense.org/", "OFL-1.1": "https://openfontlicense.org/"}
MOODS = ("calm", "warm", "playful", "serious", "night", "tech", "energetic", "retro")
TEMPOS = ("slow", "medium", "fast")
SECONDS = (30.0, 60.0)  # a track's length
MAX_TRACK = int(1.5 * 1024 * 1024)
MAX_VOLUME = 25 * 1024 * 1024
MAX_TRACKS = 40  # in one volume
POOL_TRACKS = 200  # in the whole pool
POOL_BYTES = 160 * 1024 * 1024
LOUD_NOTE = 2.0  # a track further than this from -23 LUFS is a note
AUDIO = ("m4a", "mp3")
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,48}")
HASH = re.compile(r"[0-9a-f]{64}")
MEMBER = re.compile(r"(pool\.json|LICENCE\.txt|tracks/[0-9a-f]{16}\.(m4a|mp3))")
TEXT = 65536


class PoolError(ValueError):
    pass


def squash(text):
    """Words only, so a credit line is found whatever the line breaks or spaces around it."""
    return " ".join(str(text or "").split())


def track_name(sha, ext):
    return f"{sha[:16]}.{ext}"


def read_pool_json(folder):
    try:
        with open(os.path.join(folder, "pool.json"), encoding="utf-8") as f:
            raw = f.read(TEXT * 8 + 1)
    except FileNotFoundError:
        raise PoolError("pool.json is missing from the top of the volume") from None
    except (OSError, ValueError) as e:
        raise PoolError(f"pool.json cannot be read: {str(e)[:80]}") from None
    if len(raw) > TEXT * 8:
        raise PoolError("pool.json is over 512 KB")
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise PoolError(f"pool.json is not JSON: {str(e)[:80]}") from None
    if not isinstance(doc, dict):
        raise PoolError("pool.json should be an object")
    return doc


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _tags_problems(tags, label):
    out = []
    if not isinstance(tags, dict):
        return [f"{label}: tags should be an object"]
    mood = tags.get("mood")
    if not isinstance(mood, list) or not mood or len(mood) > 2 or any(m not in MOODS for m in mood):
        out.append(f"{label}: mood is one or two of {', '.join(MOODS)}")
    if tags.get("tempo") not in TEMPOS:
        out.append(f"{label}: tempo is slow, medium or fast")
    if not isinstance(tags.get("loop"), bool):
        out.append(f"{label}: loop is true or false")
    return out


def check_track(folder, t, licence_text, measure=True):
    """Problems and notes for one track of a volume: (problems, notes)."""
    problems, notes = [], []
    if not isinstance(t, dict):
        return ["a track is not an object"], notes
    tid = str(t.get("id") or "")
    label = tid or "a track without an id"
    if not ID.fullmatch(tid):
        problems.append(f"{label}: the id is lower case letters, numbers and hyphens, up to 49")
    licence = t.get("licence")
    if licence not in ALLOWED:
        problems.append(f"{label}: licence {str(licence or 'missing')[:40]} is not on the allowed list ({', '.join(ALLOWED)})")
    credit = str(t.get("credit") or "").strip()
    if not credit:
        problems.append(f"{label}: no credit line")
    elif squash(credit) not in squash(licence_text):
        problems.append(f"{label}: its credit line is not in LICENCE.txt, word for word")
    if not re.fullmatch(r"https://[^\s<>\"']{4,280}", str(t.get("source") or "")):
        problems.append(f"{label}: no https source link")
    if licence in ALLOWED and not re.fullmatch(r"https://[^\s<>\"']{4,280}", str(t.get("licence_url") or "")):
        problems.append(f"{label}: no https link to the licence")
    if not str(t.get("title") or "").strip() or not str(t.get("maker") or "").strip():
        problems.append(f"{label}: needs a title and a maker")
    problems += _tags_problems(t.get("tags"), label)
    sha = str(t.get("sha256") or "")
    rel = str(t.get("file") or "")
    m = re.fullmatch(r"tracks/([0-9a-f]{16})\.(m4a|mp3)", rel)
    if not HASH.fullmatch(sha):
        problems.append(f"{label}: sha256 is 64 letters and numbers")
        return problems, notes
    if not m or m.group(1) != sha[:16]:
        problems.append(f"{label}: the file is named tracks/<the first 16 of its sha256>.m4a")
        return problems, notes
    path = os.path.join(folder, rel)
    if not os.path.isfile(path) or os.path.islink(path):
        problems.append(f"{label}: {rel} is missing")
        return problems, notes
    size = os.path.getsize(path)
    if size > MAX_TRACK:
        problems.append(f"{label}: {size // 1024} KB, over the 1.5 MB a track may be")
    if sha256_of(path) != sha:
        problems.append(f"{label}: the file does not match its sha256")
        return problems, notes
    if measure:
        info = pack.probe(path)
        if not info.get("ok") or not info.get("audio") or info.get("video"):
            problems.append(f"{label}: not a sound file FFmpeg can read")
            return problems, notes
        dur = float(info.get("duration") or 0)
        if not SECONDS[0] - 0.25 <= dur <= SECONDS[1] + 0.25:
            problems.append(f"{label}: {dur:.1f} seconds long. A track is 30 to 60 seconds")
        lufs = pack.loudness(path)
        if lufs is None:
            problems.append(f"{label}: no sound to measure")
        elif abs(lufs - pack.LOUDNESS) > LOUD_NOTE:
            notes.append(f"{label}: {lufs:.1f} LUFS, so it is played with {pack.gain_for(lufs):+.1f} dB to reach {pack.LOUDNESS:g}")
    return problems, notes


def check(folder, measure=True):
    """Checks an unpacked volume. Returns {"ok", "problems", "notes", "volume", "tracks", "bytes"}."""
    problems, notes = [], []
    try:
        doc = read_pool_json(folder)
    except PoolError as e:
        return {"ok": False, "problems": [str(e)], "notes": [], "volume": None, "tracks": 0, "bytes": 0}
    if doc.get("pool") != POOL:
        problems.append("pool.json says pool is not 1, so this plug-in cannot read it")
    vid = str(doc.get("id") or "")
    if not ID.fullmatch(vid):
        problems.append("the volume id is lower case letters, numbers and hyphens")
    if not str(doc.get("name") or "").strip():
        problems.append("the volume needs a name")
    try:
        with open(os.path.join(folder, "LICENCE.txt"), encoding="utf-8") as f:
            licence_text = f.read(TEXT * 8)
    except OSError:
        licence_text = ""
        problems.append("LICENCE.txt is missing, and it must carry each credit line")
    tracks = doc.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        problems.append("the volume has no tracks")
        tracks = []
    if len(tracks) > MAX_TRACKS:
        problems.append(f"{len(tracks)} tracks, more than the {MAX_TRACKS} a volume may hold")
    seen = set()
    total = 0
    for t in tracks[:MAX_TRACKS + 5]:
        p, n = check_track(folder, t, licence_text, measure)
        problems += p
        notes += n
        if isinstance(t, dict):
            if t.get("id") in seen:
                problems.append(f"{t.get('id')}: listed twice")
            seen.add(t.get("id"))
            try:
                total += os.path.getsize(os.path.join(folder, str(t.get("file") or "")))
            except OSError:
                pass
    if total > MAX_VOLUME:
        problems.append(f"The tracks come to {total // (1024 * 1024)} MB, more than the 25 MB a volume may be")
    listed = {t.get("file") for t in tracks if isinstance(t, dict)}
    for base, _dirs, files in os.walk(os.path.join(folder, "tracks")):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), folder).replace(os.sep, "/")
            if rel not in listed:
                notes.append(f"{rel} is not in pool.json, so it is not used")
    return {"ok": not problems, "problems": problems, "notes": notes, "volume": vid or None, "tracks": len(tracks), "bytes": total}


# Unpacking a zip ----------------------------------------------------------------------------------------------------
def unpack(zip_path, dest):
    """Unpacks a volume zip into dest (which must not exist yet) after checking every name and size. Raises PoolError."""
    if not zipfile.is_zipfile(zip_path):
        raise PoolError("That file is not a zip")
    if os.path.getsize(zip_path) > pack.MAX_ZIP:
        raise PoolError("The zip is over 60 MB, the most Starboard takes")
    problems, plan, total = [], [], 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.is_dir() or pack.JUNK.search(info.filename):
                continue
            name, why = pack._safe_name(info.filename)
            if why:
                problems.append(f"{info.filename[:80]}: {why}")
            elif stat.S_ISLNK(info.external_attr >> 16):
                problems.append(f"{name}: a link, which a volume may not hold")
            elif info.flag_bits & 0x1:
                problems.append(f"{name}: has a password")
            elif not MEMBER.fullmatch(name):
                problems.append(f"{name[:80]}: not a name a pool volume uses (pool.json, LICENCE.txt and tracks/)")
            else:
                if info.file_size > (TEXT * 8 if not name.startswith("tracks/") else MAX_TRACK):
                    problems.append(f"{name}: too big for a file of its kind")
                total += info.file_size
                plan.append((name, info))
        if len(plan) > MAX_TRACKS + 2:
            problems.append(f"The zip has {len(plan)} files, more than a volume may hold")
        if total > MAX_VOLUME + TEXT * 16:
            problems.append("The files come to more than 25 MB unpacked")
        if not any(n == "pool.json" for n, _ in plan):
            problems.append("pool.json is missing from the top of the volume")
        if problems:
            raise PoolError("; ".join(problems[:6]) + (f"; and {len(problems) - 6} more" if len(problems) > 6 else ""))
        os.makedirs(dest)
        for name, info in plan:
            out = os.path.join(dest, name)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            left = info.file_size
            with z.open(info) as src, open(out, "wb") as f:
                for chunk in iter(lambda: src.read(1 << 20), b""):
                    left -= len(chunk)
                    if left < 0:
                        raise PoolError(f"{name}: bigger than the zip says")
                    f.write(chunk)


# The installed pool -------------------------------------------------------------------------------------------------
def root_of(data):
    return os.path.join(data, "music-pool")


def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    os.replace(path + ".part", path)


def volumes(root):
    """The installed volumes: [{"id", "name", "made", "tracks": [ids]}], by name."""
    out = []
    base = os.path.join(root, "volumes")
    for vid in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        doc = _read_json(os.path.join(base, vid, "pool.json"), None)
        if isinstance(doc, dict):
            out.append({"id": vid, "name": str(doc.get("name") or vid), "made": str(doc.get("made") or ""),
                        "tracks": [t.get("id") for t in doc.get("tracks") or [] if isinstance(t, dict)]})
    return sorted(out, key=lambda v: v["name"].lower())


def rebuild_index(root):
    """Makes index.json from the installed volumes: each track once, the first volume (by id) that has it winning."""
    tracks, seen = [], set()
    base = os.path.join(root, "volumes")
    for vid in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        doc = _read_json(os.path.join(base, vid, "pool.json"), {}) or {}
        for t in doc.get("tracks") or []:
            if not isinstance(t, dict) or t.get("id") in seen or not t.get("sha256"):
                continue
            ext = str(t.get("file") or "").rpartition(".")[2]
            if not os.path.isfile(os.path.join(root, "tracks", track_name(t["sha256"], ext))):
                continue
            seen.add(t["id"])
            tracks.append({**t, "volume": vid, "name": track_name(t["sha256"], ext)})
    tracks.sort(key=lambda t: (str(t.get("from_pack") or "~"), str(t.get("title") or "").lower()))
    _write_json(os.path.join(root, "index.json"), {"pool": POOL, "tracks": tracks})
    return tracks


def index(root):
    """Every track in the installed pool, read from index.json (made again when it is missing)."""
    doc = _read_json(os.path.join(root, "index.json"), None)
    if not isinstance(doc, dict) or not isinstance(doc.get("tracks"), list):
        return rebuild_index(root) if os.path.isdir(os.path.join(root, "volumes")) else []
    return doc["tracks"]


def find(root, tid):
    for t in index(root):
        if t.get("id") == tid:
            return t
    return None


def track_path(root, t):
    """The file of an index entry, only when it is inside the pool's tracks folder."""
    path = os.path.join(root, "tracks", str(t.get("name") or ""))
    real, base = os.path.realpath(path), os.path.realpath(os.path.join(root, "tracks"))
    return path if real.startswith(base + os.sep) and os.path.isfile(path) else None


def pool_size(root):
    folder = os.path.join(root, "tracks")
    return sum(os.path.getsize(os.path.join(folder, f)) for f in os.listdir(folder)) if os.path.isdir(folder) else 0


def install(zip_path, root, measure=True):
    """Installs a volume zip: unpacked and checked in a work folder first, then each track not already there copied by its hash.
    Returns {"volume", "name", "added", "had"}. A volume with the same id is replaced. Raises PoolError with the sentence to show."""
    os.makedirs(root, exist_ok=True)
    work = tempfile.mkdtemp(prefix="volume-", dir=root)
    try:
        folder = os.path.join(work, "v")
        unpack(zip_path, folder)
        got = check(folder, measure)
        if not got["ok"]:
            raise PoolError("; ".join(got["problems"][:5]) + (f"; and {len(got['problems']) - 5} more" if len(got["problems"]) > 5 else ""))
        doc = read_pool_json(folder)
        have = {t["id"]: t for t in index(root) if t.get("volume") != doc["id"]}
        for t in doc["tracks"]:
            old = have.get(t["id"])
            if old and old.get("sha256") != t["sha256"]:
                raise PoolError(f"{t['id']} is already in the pool from another volume, as a different file")
        new = [t for t in doc["tracks"] if not os.path.isfile(os.path.join(root, "tracks", track_name(t["sha256"], t["file"].rpartition(".")[2])))]
        count = len(have) + sum(1 for t in doc["tracks"] if t["id"] not in have)
        if count > POOL_TRACKS:
            raise PoolError(f"The pool would hold {count} tracks, more than the {POOL_TRACKS} it may")
        if pool_size(root) + sum(os.path.getsize(os.path.join(folder, t["file"])) for t in new) > POOL_BYTES:
            raise PoolError("The pool would be over 160 MB, the most it may be")
        os.makedirs(os.path.join(root, "tracks"), exist_ok=True)
        for t in new:
            dst = os.path.join(root, "tracks", track_name(t["sha256"], t["file"].rpartition(".")[2]))
            shutil.copyfile(os.path.join(folder, t["file"]), dst + ".part")
            os.replace(dst + ".part", dst)
        vdir = os.path.join(root, "volumes", doc["id"])
        os.makedirs(vdir, exist_ok=True)
        shutil.copyfile(os.path.join(folder, "pool.json"), os.path.join(vdir, "pool.json"))
        shutil.copyfile(os.path.join(folder, "LICENCE.txt"), os.path.join(vdir, "LICENCE.txt"))
        rebuild_index(root)
        return {"volume": doc["id"], "name": str(doc.get("name") or doc["id"]), "added": len(new), "had": len(doc["tracks"]) - len(new)}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def remove(root, vid, in_use=lambda tid: []):
    """Removes a volume and the track files no other volume holds. in_use(track id) gives the names of the channels that use it: any
    use blocks the removal with a sentence naming them. Returns the number of track files removed."""
    if not ID.fullmatch(str(vid)):
        raise PoolError("That volume is not installed")
    try:
        vdir = safepath.inside(os.path.join(root, "volumes"), vid)
    except ValueError:
        raise PoolError("That volume is not installed") from None
    if not os.path.isdir(vdir):
        raise PoolError("That volume is not installed")
    doc = _read_json(os.path.join(vdir, "pool.json"), {}) or {}
    others = set()
    for other in volumes(root):
        if other["id"] != vid:
            others.update(other["tracks"])
    blocked = {}
    for t in doc.get("tracks") or []:
        if t.get("id") not in others:
            for who in in_use(t.get("id")):
                blocked.setdefault(who, []).append(t.get("title") or t.get("id"))
    if blocked:
        who, titles = next(iter(blocked.items()))
        raise PoolError(f"{who} uses {titles[0]}, so this volume is kept. Choose other music for {who} first")
    gone = 0
    held = {t["sha256"] for o in volumes(root) if o["id"] != vid
            for t in (_read_json(os.path.join(root, "volumes", o["id"], "pool.json"), {}) or {}).get("tracks") or [] if t.get("sha256")}
    for t in doc.get("tracks") or []:
        if t.get("sha256") and t["sha256"] not in held:
            try:
                os.remove(os.path.join(root, "tracks", track_name(t["sha256"], t["file"].rpartition(".")[2])))
                gone += 1
            except OSError:
                pass
    shutil.rmtree(vdir, ignore_errors=True)
    rebuild_index(root)
    return gone


def length_words(seconds):
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"
