"""The folder structure for media (DASH-551): a Global folder and one folder for each channel, each with Breaks, Idents, Bumpers, Holding
and Promo inside, under one folder chosen in the studio. Nothing here moves or deletes anything by itself: folders are made when asked,
and a folder follows a renamed channel by being copied to the new name first, then switched; the old one is always left where it was."""
import os
import re
import shutil

SUB = ("Breaks", "Idents", "Bumpers", "Holding", "Promo")
GLOBAL = "Global"


class FolderPlanError(ValueError):
    pass


def safe_name(name):
    """A channel's name as a folder name: letters, numbers, spaces and a few marks, never a path."""
    got = re.sub(r"[^\w .()&-]", "", str(name or "")).strip(" .")[:60]
    return got or "Channel"


def names_for(channels, recorded):
    """The folder name each channel should have: its recorded one while that still exists in the plan, else its name; made unique."""
    out, used = {}, {GLOBAL.lower()}
    for ch in channels:
        base = safe_name(ch["name"])
        name, n = base, 2
        while name.lower() in used:
            name, n = f"{base} {n}", n + 1
        used.add(name.lower())
        out[ch["id"]] = name
    return out


def status(root, channels, recorded):
    """One row for Global and each channel: its folder, whether it is in order (every subfolder there), and whether its name differs
    from the one recorded (the channel was renamed, so the folder is copied to the new name when asked)."""
    want = names_for(channels, recorded)
    rows = [{"id": "global", "name": "Global", "folder": GLOBAL, "recorded": GLOBAL, "missing": _missing(root, GLOBAL), "renamed": False}]
    for ch in channels:
        rec = recorded.get(ch["id"]) or ""
        rows.append({"id": ch["id"], "name": ch["name"], "folder": want[ch["id"]], "recorded": rec or want[ch["id"]],
                     "missing": _missing(root, rec or want[ch["id"]]), "renamed": bool(rec) and rec != want[ch["id"]]})
    return rows


def _missing(root, folder):
    return [s for s in SUB if not os.path.isdir(os.path.join(root, folder, s))] if root else list(SUB)


def create(root, channels, recorded):
    """Makes the folders that are not there, and switches renamed channels to their new folder after copying: nothing is moved or
    deleted. Returns (the new record of names, made, copied)."""
    if not os.path.isdir(root):
        raise FolderPlanError("That folder is not there")
    want = names_for(channels, recorded)
    new, made, copied = {}, 0, []
    for folder in [GLOBAL] + [want[c["id"]] for c in channels]:
        for s in SUB:
            p = os.path.join(root, folder, s)
            if not os.path.isdir(p):
                os.makedirs(p, exist_ok=True)
                made += 1
    for ch in channels:
        rec, now = recorded.get(ch["id"]) or "", want[ch["id"]]
        if rec and rec != now and os.path.isdir(os.path.join(root, rec)):
            shutil.copytree(os.path.join(root, rec), os.path.join(root, now), dirs_exist_ok=True)  # copy first
            copied.append((rec, now))
        new[ch["id"]] = now  # then switch; the old folder stays
    return new, made, copied
