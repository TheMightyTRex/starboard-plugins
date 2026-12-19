"""How often each break file has shown to someone watching (DASH-545, DASH-546): a count and the time of the last showing for each
file, kept in one small file in the plug-in's folder. A file is counted once for each time it plays, never for every frame."""
import json
import os
import threading
import time

MIN_SECONDS = 1.0  # a showing counts when at least this much was streamed to a viewer
KEEP_TIMES = 4  # the times of the last few showings of each file, for the cooldown (DASH-845)
_lock = threading.Lock()
_shown = {}  # the folder: (the file's time and size, {clip id: [times]}), read again only when the file changes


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
        at = int(time.time() if now is None else now)
        # The last few showings (DASH-845): the cooldown counts only those before a programme started, so its breaks never change
        # while it plays, even after one of their clips is counted.
        times = [int(t) for t in row.get("t") or ([row["last"]] if row.get("last") else []) if isinstance(t, (int, float))][-(KEEP_TIMES - 1):]
        got[key] = {"n": int(row.get("n") or 0) + 1, "last": at, "t": times + [at]}
        if len(got) > 5000:
            for k in sorted(got, key=lambda k: got[k]["last"])[:len(got) - 5000]:
                del got[k]
        tmp = _path(data) + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(got, f)
        os.replace(tmp, _path(data))
    return True


def last_shown(data):
    """A function (clip id, before) giving when a break file last showed before a moment, or None (the cooldown, DASH-845). The
    file is read once and again only when it changes; the key's kind ("idents:") is not needed, as clip ids are unique."""
    try:
        st = os.stat(_path(data))
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None
    got = _shown.get(data)
    if not got or got[0] != stamp:
        times = {}
        for key, row in (read(data) if stamp else {}).items():
            if isinstance(row, dict):
                ts = [int(t) for t in (row.get("t") or [row.get("last") or 0]) if isinstance(t, (int, float)) and t]
                times.setdefault(key.partition(":")[2], []).extend(ts)
        got = (stamp, {k: sorted(v) for k, v in times.items()})
        _shown[data] = got
    table = got[1]

    def when(cid, before):
        best = None
        for t in table.get(cid) or ():
            if t < before:
                best = t
        return best
    return when
