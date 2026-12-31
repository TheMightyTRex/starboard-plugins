"""Reads the music's tags (title, artist, album, year, genre, length) with ffprobe, once per file, and keeps them."""
import json
import os
import subprocess

import roots

CACHE = "library"


def probe(path):
    """{title, artist, album, year, genre, dur} for a file, or None when it cannot be read."""
    try:
        done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags", "-of", "json", path],
                              capture_output=True, timeout=30, check=False)
        f = json.loads(done.stdout or b"{}").get("format", {})
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    t = {k.lower(): str(v) for k, v in (f.get("tags") or {}).items()}
    try:
        dur = float(f.get("duration"))
    except (TypeError, ValueError):
        return None
    rating = None
    try:
        r = float(t.get("rating") or t.get("fmps_rating") or "")
        rating = round(r * 5) if r <= 1 else (round(r) if r <= 5 else min(5, max(1, round(r / 20))))  # 0 to 1, 1 to 5 or 0 to 100
    except ValueError:
        pass
    year = (t.get("date") or t.get("year") or t.get("originalyear") or "")[:4]
    stem = os.path.splitext(os.path.basename(path))[0]
    return {"title": t.get("title") or stem, "artist": t.get("artist") or t.get("album_artist") or "", "album": t.get("album", ""),
            "year": int(year) if year.isdigit() else None, "genre": t.get("genre", ""), "rating": rating, "dur": round(dur, 2)}


def scan(places, cache, probe_fn=probe, limit=20000):
    """The tracks in the places. `cache` is {path|mtime|size: tags} and is added to. Returns [{"path", ...tags}]."""
    out = []
    for path in roots.audio_files(places, limit):
        try:
            st = os.stat(path)
        except OSError:
            continue
        key = f"{path}|{int(st.st_mtime)}|{st.st_size}"
        if key not in cache:
            cache[key] = probe_fn(path)
        if cache[key]:
            out.append({"path": path, **cache[key]})
    return out
