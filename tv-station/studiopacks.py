"""The studio's Broadcast packs and Media library reads (DASH-699 phase 4): cards for the pack gallery, the contrast of a colour on its
words, the media buckets in plain words, and the checks on a server folder before its files are added.

Pure functions apart from the folder listing; app.py holds the state they are given."""
import os

import draw
import pack
import safepath

TARGET = 7.0  # WCAG 1.4.6 (AAA), the level the plug-in's own recipes bring every colour to; 4.5 is AA (1.4.3)


def contrast_of(colour):
    """The ratio of a colour against the better of black and white (the words drawn on it) and whether it reaches 7 to 1."""
    ink = draw.text_colour(colour, colour)[0]
    ratio = draw.contrast(colour, ink)
    return {"ink": ink, "ratio": round(ratio, 2), "passes": ratio >= TARGET}


def colours_of(p):
    c = p.get("colours") or {}
    return {"text": draw.colour(c.get("text"), "#FFFFFF"), "accent": draw.colour(c.get("accent"), "#1B8A7F")}


def card(pid, kind, p, guard=None, name=None):
    """One pack for the gallery: what it holds in words and in counts, its two colours, and the guard result when it has been read."""
    c = colours_of(p)
    return {"id": pid, "kind": kind, "name": (name or p.get("name") or "Branding")[:40], "summary": pack.summary(p), "made": str(p.get("made") or ""),
            "colours": c, "accent": contrast_of(c["accent"]),
            "parts": {"logo": bool(p.get("dog")), "sting": bool(p.get("sting")), "idents": len(p.get("idents") or []), "bumpers": len(p.get("bumpers") or []),
                      "coming_next": bool(p.get("coming_next")), "promo": bool(p.get("promo")), "music": len(p.get("music") or []),
                      "transitions": len(p.get("transitions") or [])},
            "guard": guard}


def handoff_card(item, said=""):
    return {"id": f"handoff:{item['name']}", "kind": "handoff", "name": item["name"][:-4] if item["name"].lower().endswith(".zip") else item["name"],
            "summary": "Waiting in the hand-off folder. Using it checks it and installs it.", "made": "", "size": item["size"], "at": item["at"],
            "licence": said, "guard": None}


# The buckets of the Media library, in plain words. A bucket with a role is a list of files; bumpers come from the pack.
BUCKETS = [
    {"id": "idents", "name": "Short title clips", "about": "The clips with your station name that play in breaks between programmes.", "role": "idents"},
    {"id": "bumpers", "name": "Very short title clips", "about": "Very short clips that come with the broadcast pack, so choose them in Broadcast packs.", "role": ""},
    {"id": "clips", "name": "Coming-up trailers", "about": "Clips the coming-up trailers are made from.", "role": "clips"},
    {"id": "extras", "name": "Your own short videos", "about": "Short videos of your own that can play in a break.", "role": "extras"},
    {"id": "psa", "name": "Public messages", "about": "Short messages with sound that can play in a break.", "role": "psa"},
    {"id": "folders", "name": "Folders", "about": "One Global folder and one folder for each channel, with the same five folders inside each.", "role": ""},
    {"id": "music", "name": "Music pool", "about": "Music for the short title clips and the coming-up trailers, with its credit and licence.", "role": ""},
]
MEDIA_EXT = {"mp4", "mov", "webm", "mkv", "m4v"}
MOUNT_MOST = 20  # files added from a server folder in one go


class FolderError(ValueError):
    pass


def media_root():
    return os.environ.get("TV_MEDIA_ROOT", "/media")


def safe_folder(root, path):
    """The real path of a server folder under the folder this plug-in is allowed to read, or a FolderError in plain words.
    A path outside it, or a link that leads outside it, is refused."""
    if not os.path.isdir(root):
        raise FolderError("No server folder is shared with this plug-in. Share one in Starboard, in the settings for this plug-in, then try again")
    path = str(path or "").strip()
    if not path or "\x00" in path or len(path) > 300:
        raise FolderError("Enter the path of a folder on the server")
    real_root = os.path.realpath(root)
    if os.path.realpath(path if os.path.isabs(path) else os.path.join(root, path)) == real_root:
        real = real_root
    else:
        try:
            real = safepath.inside(root, path)
        except ValueError:
            raise FolderError(f"That folder is not one this plug-in may read. Use a folder inside {root}") from None
    if not os.path.isdir(real):
        raise FolderError("That folder is not there")
    return real


def folder_files(folder):
    """The video files directly in a folder (not inside folders, not links), at most MOUNT_MOST, by name."""
    out = []
    folder = safe_folder(media_root(), folder)  # whoever calls, the folder is read only when it is inside the shared media folder
    for e in sorted(os.scandir(folder), key=lambda x: x.name.lower()):
        if e.is_file(follow_symlinks=False) and e.name.rsplit(".", 1)[-1].lower() in MEDIA_EXT and not e.name.startswith("."):
            out.append(e.path)
    return out[:MOUNT_MOST]
