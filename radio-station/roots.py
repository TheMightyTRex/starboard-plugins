"""The shared folders a station may use, and nothing else. A place is written "music:Big Cheese" or "radio:mystation/jingles":
a root name, a colon and a path inside that root. A path that leaves its root (.., a link) is refused, so a station can
never name a file outside the shared folders."""
import os

import safepath

AUDIO = (".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wav", ".wma")


def roots():
    return {"music": os.environ.get("MUSIC_ROOT", "/media/music"), "radio": os.environ.get("RADIO_ROOT", "/media/radio")}


class PlaceError(ValueError):
    pass


def split(place):
    root, _, rel = str(place or "").partition(":")
    if root not in roots() or "\x00" in rel:
        raise PlaceError("Choose a place inside the music or radio folder")
    return root, rel.strip("/")


def resolve(place):
    """The real path of a place, inside its root."""
    root, rel = split(place)
    base = roots()[root]
    try:
        return safepath.inside(base, rel) if rel else os.path.realpath(base)
    except ValueError:
        raise PlaceError("That place is outside the shared folders") from None


def is_audio(name):
    return name.lower().endswith(AUDIO)


def audio_files(places, limit=20000):
    """Every audio file in the places (a folder is searched below, a file stands for itself), sorted, without repeats."""
    out, seen = [], set()
    for place in places:
        try:
            p = resolve(place)
        except PlaceError:
            continue
        if os.path.isfile(p):
            found = [p] if is_audio(p) else []
        else:
            found = []
            for dirpath, dirs, files in os.walk(p):
                dirs.sort()
                found += [os.path.join(dirpath, f) for f in sorted(files) if is_audio(f)]
                if len(found) > limit:
                    break
        for f in found:
            real = os.path.realpath(f)
            base = [os.path.realpath(r) for r in roots().values()]
            if real not in seen and any(real.startswith(b.rstrip(os.sep) + os.sep) for b in base):  # a link out of the roots is dropped
                seen.add(real)
                out.append(real)
    return out[:limit]


def browse(place):
    """{"place", "up", "folders": [{name, place}], "files": [{name, place}]} for the folder a place names; no place lists the roots."""
    if not place:
        return {"place": "", "up": None, "folders": [{"name": n.capitalize() + " folder", "place": n + ":"} for n in roots() if os.path.isdir(roots()[n])], "files": []}
    root, rel = split(place)
    p = resolve(place)
    if not os.path.isdir(p):
        raise PlaceError("That folder does not exist")
    folders, files = [], []
    for n in sorted(os.listdir(p), key=str.lower):
        if n.startswith("."):
            continue
        full = os.path.join(p, n)
        sub = f"{root}:{rel + '/' if rel else ''}{n}"
        if os.path.isdir(full) and not os.path.islink(full):
            folders.append({"name": n, "place": sub})
        elif os.path.isfile(full) and is_audio(n):
            files.append({"name": n, "place": sub})
    up = f"{root}:{rel.rsplit('/', 1)[0] if '/' in rel else ''}" if rel else ""
    return {"place": place, "up": up, "folders": folders[:500], "files": files[:500]}
