"""Guards that run on every broadcast design before it can be chosen (DASH-699 phase 4).

Two guards, both for the station's own protection and the viewer's:
  flash       the clips are read for fast flashing (flash.py, WCAG 2.3.1). A warning is said in plain words and the person may
              still choose the design after confirming, because the guard is not the full broadcaster test.
  loudness    every sound is played at -23 LUFS (pack.py measured it and set a gain). A sound that could not be brought to -23 LUFS,
              because it is further away than the most the plug-in will change it, stops the design being chosen.
The result is kept beside the pack (.guard.json) for as long as the pack's own check (checked.json) is the same one, so a design is
read once, not each time it is shown. Phases 5 to 7 add designs; each goes through `allow` before it can be chosen.
"""
import json
import os
import time

import flash
import pack

LOUD_TOLERANCE = 1.0  # LU: after the gain, a sound must be this close to -23 LUFS


class GuardError(ValueError):
    pass


def parts(p):
    """Every media item of a loaded pack: dicts with a "path" (the stream's own record of each file)."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("path"), str):
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for key in ("sting", "idents", "bumpers", "coming_next", "promo", "music", "transitions"):
        walk(p.get(key))
    return out


def run(p, check=None):
    """Reads one loaded pack: {"for", "ran", "flash": [{file, words}], "loudness": [{file, words}], "ok", "files"}."""
    check = check or flash.check
    folder = p["folder"]
    bad_flash, bad_loud, seen = [], [], set()
    for it in parts(p):
        rel = it["path"]
        if rel in seen:
            continue
        seen.add(rel)
        if it.get("codec") and not it.get("still"):
            said = flash.words(check(os.path.join(folder, rel)))
            if said:
                bad_flash.append({"file": rel, "words": said})
        if it.get("has_audio") and "lufs" in it:
            lufs = it.get("lufs")
            if lufs is None:
                bad_loud.append({"file": rel, "words": "its sound could not be measured, so it cannot be set to -23 LUFS"})
            elif abs(lufs + float(it.get("gain") or 0) - pack.LOUDNESS) > LOUD_TOLERANCE:
                bad_loud.append({"file": rel, "words": f"it is {lufs:.0f} LUFS, further from -23 LUFS than the plug-in will change it"})
    return {"for": p.get("checked"), "ran": int(time.time()), "flash": bad_flash, "loudness": bad_loud, "ok": not bad_flash and not bad_loud, "files": len(seen)}


def cached(p):
    """The kept result for a pack when it is still for the pack's own check, else None (nothing is read)."""
    try:
        with open(os.path.join(p["folder"], ".guard.json"), encoding="utf-8") as f:
            got = json.load(f)
        return got if got.get("for") == p.get("checked") else None
    except (OSError, ValueError):
        return None


def get(p, check=None, fresh=False):
    """The guard result for a pack, from guard.json when it is still the pack's own check, else read again and kept."""
    path = os.path.join(p["folder"], ".guard.json")
    if not fresh:
        try:
            with open(path, encoding="utf-8") as f:
                got = json.load(f)
            if got.get("for") == p.get("checked"):
                return got
        except (OSError, ValueError):
            pass
    got = run(p, check)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(got, f)
    except OSError:
        pass
    return got


def words(got):
    lines = [f"{g['file']}: {g['words']}" for g in got["flash"]] + [f"{g['file']}: {g['words']}" for g in got["loudness"]]
    return "; ".join(lines)[:600]


def allow(p, confirm=False, check=None):
    """Raises GuardError unless the design may be chosen. Returns the guard result."""
    got = get(p, check)
    if got["loudness"]:
        raise GuardError("This design cannot be chosen: " + "; ".join(f"{g['file']}: {g['words']}" for g in got["loudness"])[:400])
    if got["flash"] and not confirm:
        raise GuardError("This design has a flashing warning: " + "; ".join(f"{g['file']}: {g['words']}" for g in got["flash"])[:400]
                         + ". Choose it again to use it anyway")
    return got
