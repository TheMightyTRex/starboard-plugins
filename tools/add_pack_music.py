#!/usr/bin/env python3
"""Adds the music pool's suggestions to broadcast packs (DASH-668): python3 tools/add_pack_music.py --packs DIR --pool pool.json --volumes DIR

For each pack folder in DIR (and its zip beside it) it writes, into kit.json, the pack's own music and up to 10 suggested tracks as
references (pool id, hash, title, licence and the credit text repeated), and into LICENCE.txt a "Suggested music (not included)" block, then
makes the zip again. pack.json is not touched and no music file is added, so the pack stays valid on every plug-in version.

Which tracks: only tracks that are in the built volumes (a track that was not built, such as one with a licence that is not allowed, is never
suggested). Order: a track the research file MUSIC-POOL-CANDIDATES.md names for the pack first, then the pool catalogue's own list of packs a
track fits (its first pack before its later ones), then by id, so the same input gives the same answer.

Nothing is listened to. Run it on a copy of the packs; the originals are kept by the caller.
"""
import argparse
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tv-station"))
sys.path.insert(0, HERE)
import credits  # noqa: E402
import pool  # noqa: E402
from build_music_pool import slug  # noqa: E402

MOST = credits.KIT_MUSIC_MOST


def pack_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def built_tracks(volumes_dir):
    """The tracks of the built volumes by id: {id: track record}."""
    out = {}
    for f in sorted(os.listdir(volumes_dir)):
        if f.endswith(".zip"):
            with zipfile.ZipFile(os.path.join(volumes_dir, f)) as z:
                doc = json.loads(z.read("pool.json"))
            for t in doc["tracks"]:
                out[t["id"]] = t
    return out


def research_rows(md_text, titles):
    """{pack number: [track ids]} for the rows of MUSIC-POOL-CANDIDATES.md whose title is a track of the pool (by title)."""
    out, sec = {}, None
    for line in md_text.split("\n"):
        m = re.match(r"## Pack (\d+):", line)
        if m:
            sec = int(m.group(1))
            continue
        m = re.match(r"\| \d+[a-z] \| \*\*(.+?)\*\*, ", line)
        if m and sec and m.group(1).lower() in titles:
            out.setdefault(sec, []).append(titles[m.group(1).lower()])
    return out


def suggestions_for(number, catalogue, built, research):
    """Up to 10 built tracks for pack `number`, best fit first."""
    first = [slug(i) for i in research.get(number, [])]
    ranked = []
    for rec in catalogue["tracks"]:
        tid = slug(rec["id"])
        if tid not in built:
            continue
        packs = [int(p) for p in rec.get("packs") or []]
        if number in packs or tid in first:
            ranked.append(((0 if tid in first else 1, packs.index(number) if number in packs else 9, tid), tid))
    return [built[t] for _, t in sorted(ranked)[:MOST]]


def update_pack(folder, tracks):
    """Writes kit.json's music key and the Suggested music block of LICENCE.txt. Returns the pack's name."""
    with open(os.path.join(folder, "pack.json"), encoding="utf-8") as f:
        name = json.load(f).get("name") or os.path.basename(folder)
    with open(os.path.join(folder, "kit.json"), encoding="utf-8") as f:
        kit = json.load(f)
    own = "promo/music/music01.m4a"
    music = credits.kit_music(own, tracks)
    music["own_credit"] = f"{name} music, made by TheMightyTRexUK. Licence: MIT."
    kit["kit"] = 2
    kit["music"] = music
    with open(os.path.join(folder, "kit.json"), "w", encoding="utf-8") as f:
        f.write(credits.json_text(kit))
    path = os.path.join(folder, "LICENCE.txt")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    block = credits.music_block([], tracks)
    with open(path, "w", encoding="utf-8") as f:
        f.write(credits.with_music(text, block))
    return name


def write_zip(folder, path):
    if os.path.exists(path):
        os.remove(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for base, _, names in sorted(os.walk(folder)):
            for n in sorted(names):
                full = os.path.join(base, n)
                z.write(full, os.path.relpath(full, folder))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--packs", required=True, help="the folder of pack folders and their zips")
    ap.add_argument("--pool", required=True, help="the catalogue pool.json")
    ap.add_argument("--volumes", required=True, help="the folder of built volume zips")
    ap.add_argument("--research", help="MUSIC-POOL-CANDIDATES.md (optional)")
    a = ap.parse_args(argv)
    with open(a.pool, encoding="utf-8") as f:
        catalogue = json.load(f)
    built = built_tracks(a.volumes)
    titles = {t["title"].lower(): t["id"] for t in catalogue["tracks"]}
    research = research_rows(open(a.research, encoding="utf-8").read(), titles) if a.research else {}
    done = []
    for number, name in sorted(catalogue["packs"].items(), key=lambda kv: int(kv[0])):
        folder = os.path.join(a.packs, pack_slug(name))
        if not os.path.isdir(folder):
            continue
        tracks = suggestions_for(int(number), catalogue, built, research)
        update_pack(folder, tracks)
        write_zip(folder, folder + ".zip")
        done.append({"pack": pack_slug(name), "number": int(number), "suggested": [t["id"] for t in tracks], "zip_bytes": os.path.getsize(folder + ".zip")})
        print(f"{number:>2} {name}: {len(tracks)} suggested", flush=True)
    with open(os.path.join(a.packs, "music-suggestions.json"), "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
