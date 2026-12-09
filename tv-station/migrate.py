"""Moving a station from schema 1 to schema 2 (0.22.0, DASH-699), and back.

At the first start with a schema 1 station file: copy station.json and every schedule grid (grid/) into
backups/schema1-<date and time>/ first, then write the new file in one atomic step. Nothing is ever deleted: the
plug-in never removes a backup. The new file keeps every old key, so 0.21.0 can still read it. `revert` puts the
backup back (and keeps what it replaced), after which the plug-in leaves the station alone until `again` is asked.

Stops without touching anything, with a plain message, when the file is damaged. Safe to stop at any moment (power
loss): the file is replaced in one step, and a start that finds a backup of the very same file reuses it.
"""
import hashlib
import json
import os
import shutil
import time

import model

STATION = "station.json"
BACKUPS = "backups"
NOTE = "migration.json"  # what happened last: {"state": done|reverted|failed, "backup": folder name, "at": time, ...}
GRIDS = "grid"


def _stamp(now):
    return time.strftime("%Y%m%d-%H%M%S", time.gmtime(now))


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def note(data):
    try:
        return json.loads(_read(os.path.join(data, NOTE)))
    except (OSError, ValueError):
        return {}


def _note(data, **what):
    _write(os.path.join(data, NOTE), json.dumps(what).encode())


def backup(data, now, moved=None, label="schema1"):
    """Copies station.json and grid/ into backups/<label>-<stamp>/ and checks the copies. Returns the folder's name.
    A backup of the very same station.json already there is reused."""
    src = os.path.join(data, STATION)
    raw = _read(src) if os.path.exists(src) else b""
    digest = hashlib.sha256(raw).hexdigest()
    root = os.path.join(data, BACKUPS)
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        mark = os.path.join(root, name, "complete.json")
        if name.startswith(label) and os.path.exists(mark):
            try:
                if json.loads(_read(mark)).get("station") == digest:
                    return name
            except (OSError, ValueError):
                pass
    name = f"{label}-{_stamp(now)}"
    dest = os.path.join(root, name)
    n = 1
    while os.path.exists(dest):
        n += 1
        dest = os.path.join(root, f"{name}-{n}")
    name = os.path.basename(dest)
    os.makedirs(dest)
    files = {}
    if raw:
        _write(os.path.join(dest, STATION), raw)
        files[STATION] = hashlib.sha256(_read(os.path.join(dest, STATION))).hexdigest()
    grids = os.path.join(data, GRIDS)
    for f in sorted(os.listdir(grids)) if os.path.isdir(grids) else []:
        p = os.path.join(grids, f)
        if os.path.isfile(p) and not f.endswith(".tmp"):
            os.makedirs(os.path.join(dest, GRIDS), exist_ok=True)
            shutil.copy2(p, os.path.join(dest, GRIDS, f))
            files[f"{GRIDS}/{f}"] = hashlib.sha256(_read(os.path.join(dest, GRIDS, f))).hexdigest()
    if moved is not None:
        _write(os.path.join(dest, "starboard-settings.json"), json.dumps(moved, indent=1).encode())
    if files.get(STATION, digest) != digest:
        raise OSError("The copy of the station file does not match")
    _write(os.path.join(dest, "complete.json"), json.dumps({"station": digest, "files": files, "at": now}).encode())
    return name


def run(data, starboard, now=None):
    """Brings the station file to schema 2 when it is schema 1. `starboard` is Starboard's settings (the moved ones are
    read from it once). Returns {"state": ..., "said": words}: current, migrated, fresh, reverted or failed."""
    now = time.time() if now is None else now
    path = os.path.join(data, STATION)
    if note(data).get("state") == "reverted":
        return {"state": "reverted", "said": "The settings are on the old version, as you asked."}
    if not os.path.exists(path):
        return {"state": "fresh", "said": ""}
    try:
        s = json.loads(_read(path))
        if not isinstance(s, dict):
            raise ValueError("not a station")
    except (OSError, ValueError):
        name = None
        try:
            name = backup(data, now, label="damaged")
        except OSError:
            pass
        _note(data, state="failed", at=now, backup=name)
        return {"state": "failed", "said": "The station file could not be read, so nothing was changed. "
                                           f"A copy is in {BACKUPS}/{name}." if name else "The station file could not be read, so nothing was changed."}
    if model.is_v2(s):
        return {"state": "current", "said": ""}
    moved = {k: v for k, v in (starboard or {}).items() if k.startswith(("dog_", "promo")) or k in ("copy_plain", "leave_out_3d")}
    try:
        name = backup(data, now, moved)
        _note(data, state="started", at=now, backup=name)
        model.upgrade(s, moved, (starboard or {}).get("station_name") or "Home TV")
        _write(path, json.dumps(s).encode())
    except OSError as e:
        _note(data, state="failed", at=now, error=str(e)[:200])
        return {"state": "failed", "said": "The settings could not be backed up, so nothing was changed."}
    _note(data, state="done", at=now, backup=name, **{"from": 1})
    return {"state": "migrated", "said": f"Your settings were copied to {BACKUPS}/{name} before they were brought up to date."}


def revert(data, now=None):
    """Puts the schema 1 backup back: station.json and grid/ as they were. What is there now is kept first in
    backups/schema2-<stamp>/. Returns words."""
    now = time.time() if now is None else now
    last = note(data)
    name = last.get("backup")
    src = os.path.join(data, BACKUPS, str(name or ""))
    if not name or not os.path.exists(os.path.join(src, "complete.json")) or "/" in str(name) or ".." in str(name):
        raise FileNotFoundError("There is no backup to go back to")
    kept = backup(data, now, label="schema2")
    try:
        marks = json.loads(_read(os.path.join(src, "complete.json")))["files"]
    except (OSError, ValueError, KeyError):
        raise FileNotFoundError("The backup cannot be read")
    for rel in marks:
        if hashlib.sha256(_read(os.path.join(src, rel))).hexdigest() != marks[rel]:
            raise OSError("The backup does not match what was copied")
    for rel in marks:
        _write(os.path.join(data, rel), _read(os.path.join(src, rel)))
    _note(data, state="reverted", at=now, backup=name, kept=kept)
    return f"Your settings are back as they were on {name[8:]}. What you had until now is in {BACKUPS}/{kept}."


def again(data):
    """Lets the plug-in bring the settings up to date again after a revert."""
    last = note(data)
    if last.get("state") == "reverted":
        _note(data, state="done", at=time.time(), backup=last.get("backup"), again=True)
        return "The settings are brought up to date again."
    return "Nothing to do."
