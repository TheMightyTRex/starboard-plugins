"""How often each break file has shown to someone watching (DASH-545, DASH-546): a count and the time of the last showing for each
file, kept in one small file in the plug-in's folder. A file is counted once for each time it plays, never for every frame."""
import json
import os
import threading
import time

MIN_SECONDS = 1.0  # a showing counts when at least this much was streamed to a viewer
_lock = threading.Lock()


def _path(data):
    return os.path.join(data, "plays.json")


def read(data):
    try:
        with open(_path(data), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def note(data, key, seconds, now=None):
    """One more showing of a file (key "role:id") when `seconds` were streamed to a viewer."""
    if not key or seconds < MIN_SECONDS:
        return False
    with _lock:
        got = read(data)
        row = got.get(key) or {"n": 0, "last": 0}
        got[key] = {"n": int(row.get("n") or 0) + 1, "last": int(time.time() if now is None else now)}
        if len(got) > 5000:
            for k in sorted(got, key=lambda k: got[k]["last"])[:len(got) - 5000]:
                del got[k]
        tmp = _path(data) + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(got, f)
        os.replace(tmp, _path(data))
    return True
