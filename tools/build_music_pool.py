#!/usr/bin/env python3
"""Builds the music pool volumes for Create your own TV channel (DASH-666): python3 tools/build_music_pool.py --pool pool.json --out DIR

Reads a catalogue (the pool.json of the music-pool folder: one record per downloaded track), and for each track with an allowed licence:
cuts a part of 30 to 60 seconds, brings it to -23 LUFS with a true peak at or below -1 dBTP (two passes of FFmpeg's loudnorm, then the
result is measured again and corrected once if the peak is over), and encodes it as AAC at 128 kbps, named by its hash. The tracks are
packed into volumes of at most 25 MB and 40 tracks, each a zip with pool.json, LICENCE.txt and tracks/. Every volume is then checked with
tv-station/pool.py's own check (the upload check), and the build stops if one fails.

Left out, and said so in build-report.json: a licence that is not on the allowed list (tv-station/pool.py ALLOWED, the style library's
list), an unknown licence, a maker whose licence is in doubt (LINK_ONLY: kjartan_abel's tracks say CC BY-SA 4.0 in their own text), a
file that is missing or too short.

FFmpeg runs one at a time with one thread, at the lowest priority. Run it through /mnt/pool/build-cache/heavy-run-wt2. Nothing is
listened to: the cut points come from the catalogue (cuts.json, optional), else the start for a track over a minute is one fifth in.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tv-station"))
import pool  # noqa: E402

TARGET = -23.0
TRUE_PEAK = -1.0  # the most a finished file may reach
AIM_PEAK = -1.5  # what loudnorm is asked for, so AAC's own overshoot stays under the most
LINK_ONLY = ("kjartan_abel",)  # makers whose licence statement conflicts with the badge: never hosted
BUCKETS = (("calm-and-warm", "Calm and warm", ("calm", "warm", "night")), ("playful-and-retro", "Playful and retro", ("playful", "retro", "energetic")),
           ("tech-and-serious", "Tech and serious", ("tech", "serious")))
MOOD_OF = {"calm": "calm", "ambient": "calm", "warm": "warm", "acoustic": "warm", "bright": "playful", "playful": "playful", "retro": "retro",
           "chiptune": "retro", "funk": "retro", "electronic": "tech", "tense": "serious", "epic": "serious", "orchestral": "serious"}
TEMPO_OF = {"slow": "slow", "mid": "medium", "medium": "medium", "fast": "fast"}
SOLE = ["-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1"]


def run(args, timeout=900):
    return subprocess.run(["nice", "-n", "19", *args], capture_output=True, timeout=timeout, check=False)


def measure_file(path):
    """(integrated LUFS, true peak dBTP, seconds) of a file, by FFmpeg's EBU R 128 filter."""
    r = run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", *SOLE, "-i", path, "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"])
    text = r.stderr.decode("utf-8", "replace")
    summary = text.rsplit("Summary:", 1)[-1]
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", summary)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    d = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    try:
        secs = float(d.stdout.decode().strip())
    except ValueError:
        secs = 0.0
    return (float(i[-1]) if i else None, float(p[-1]) if p else None, secs)


def loudnorm_pass_one(src, start, length):
    r = run(["ffmpeg", "-nostdin", "-hide_banner", *SOLE, "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", src, "-vn", "-af",
             f"loudnorm=I={TARGET}:TP={AIM_PEAK}:LRA=11:print_format=json", "-f", "null", "-"])
    text = r.stderr.decode("utf-8", "replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", text, re.S)
    if not m:
        raise RuntimeError("loudnorm gave no measurement: " + text[-200:])
    return json.loads(m.group(0))


def encode(src, dest, start, length, fades, extra_db=0.0):
    """One track: cut, loudnorm with the measured values (linear), fades when cut from inside a longer piece, AAC 128 kbps."""
    m = loudnorm_pass_one(src, start, length)
    ln = (f"loudnorm=I={TARGET}:TP={AIM_PEAK}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    chain = [ln, "aresample=44100"]
    if extra_db:
        chain.append(f"volume={extra_db:.2f}dB")
    if fades:
        chain.append(f"afade=t=in:d=0.5,afade=t=out:st={max(0.0, length - 1.0):.3f}:d=1.0")
    r = run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *SOLE, "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", src, "-vn",
             "-map_metadata", "-1", "-af", ",".join(chain), "-ac", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-y", dest])
    if r.returncode != 0:
        raise RuntimeError("FFmpeg failed: " + r.stderr.decode("utf-8", "replace")[-200:])


def process(src, work, start, length, fades):
    """Encodes and verifies one track. Returns (path, lufs, peak, seconds, extra_db)."""
    dest = os.path.join(work, "t.m4a")
    extra = 0.0
    for _ in range(3):
        encode(src, dest, start, length, fades, extra)
        lufs, peak, secs = measure_file(dest)
        if lufs is None or peak is None:
            raise RuntimeError("could not measure the result")
        if peak > TRUE_PEAK:
            extra -= (peak - TRUE_PEAK) + 0.3
            continue
        break
    return dest, lufs, peak, secs, extra


def cut_for(rec, cuts, probe_dur):
    """(start, length) in seconds: from cuts.json when given, else the whole track under a minute, else 45 seconds from one fifth in."""
    c = (cuts or {}).get(rec["id"]) or {}
    if c.get("dur"):
        length = max(30.0, min(60.0, float(c["dur"])))
        start = max(0.0, min(float(c.get("start") or 0), probe_dur - length))
        return start, min(length, probe_dur - start)
    if probe_dur <= 60.0:
        return 0.0, probe_dur
    return min(probe_dur * 0.2, probe_dur - 45.0), 45.0


def time_words(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def tags_for(rec, is_whole):
    moods = []
    for m in rec.get("moods") or []:
        t = MOOD_OF.get(m)
        if t and t not in moods:
            moods.append(t)
    if str(rec.get("tempo_class")) == "fast" and "energetic" not in moods and len(moods) < 2:
        moods.append("energetic")
    moods = moods[:2] or ["calm"]
    loop = bool(is_whole and re.search(r"\b(loop|loops|looped)\b", f"{rec.get('title')} {rec.get('loop')}", re.I)
                and not re.search(r"not stated|not checked|arithmetic|easy to loop", str(rec.get("loop")), re.I))
    tags = {"mood": moods, "tempo": TEMPO_OF.get(str(rec.get("tempo_class")), "medium"), "loop": loop}
    if rec.get("tempo_bpm"):
        tags["bpm"] = int(rec["tempo_bpm"])
    return tags


def why_left_out(rec, root):
    if rec.get("licence") not in pool.ALLOWED:
        return f"licence {rec.get('licence') or 'unknown'} is not on the allowed list"
    if any(k in str(rec.get("artist") or "").lower() for k in LINK_ONLY):
        return "licence in doubt (the maker's own text says share-alike): link only"
    if not str(rec.get("credit") or "").strip():
        return "no credit line"
    if not re.fullmatch(r"https://\S+", str(rec.get("source_url") or "")):
        return "no https source link"
    if not os.path.isfile(os.path.join(root, rec.get("file") or "")):
        return "the file is missing"
    return ""


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40] or "track"


def pack_slug_of(rec, names):
    packs = rec.get("packs") or []
    return slug(names.get(str(packs[0]), "")) if packs else ""


def plan_volumes(tracks):
    """Groups the encoded tracks by their first mood into volumes, each within 25 MB and 40 tracks."""
    groups = []
    for vid, name, moods in BUCKETS:
        mine = [t for t in tracks if t["tags"]["mood"][0] in moods]
        mine.sort(key=lambda t: (t.get("from_pack") or "~", t["title"].lower()))
        part, size, n = [], 0, 1
        for t in mine:
            if part and (len(part) >= pool.MAX_TRACKS - 5 or size + t["size"] > pool.MAX_VOLUME - 1024 * 1024):
                groups.append((vid + (f"-{n}" if n > 1 else ""), name + (f" ({n})" if n > 1 else ""), part))
                part, size, n = [], 0, n + 1
            part.append(t)
            size += t["size"]
        if part:
            groups.append((vid + (f"-{n}" if n > 1 else ""), name + (f" ({n})" if n > 1 else ""), part))
    return groups


def licence_file(name, made, tracks):
    lines = [f"{name}: credits for the music in this volume", "=" * (len(name) + 40), "",
             f"Made {made} for Create your own TV channel. Each track is a part of a longer piece, brought to a steady loudness and re-encoded.",
             "Show the credit line of each track you use, as its licence asks. A track marked CC0 needs no credit; the line is a courtesy.", ""]
    for t in tracks:
        lines += [f"{t['title']} ({t['file']})", f"  Licence: {t['licence']}, {t['licence_url']}", "  Credit line:"]
        lines += ["    " + ln for ln in t["credit"].splitlines()]
        lines += [f"  Changes: {t['changes']}", f"  Source: {t['source']}", ""]
    return "\n".join(lines).rstrip() + "\n"


def write_zip(path, folder):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for rel in ["pool.json", "LICENCE.txt"] + sorted("tracks/" + f for f in os.listdir(os.path.join(folder, "tracks"))):
            info = zipfile.ZipInfo(rel, date_time=(2026, 11, 28, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with open(os.path.join(folder, rel), "rb") as f:
                z.writestr(info, f.read(), zipfile.ZIP_STORED)  # AAC does not compress, and a stored zip is read faster


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pool", required=True, help="the catalogue pool.json")
    ap.add_argument("--cuts", help="cuts.json: {id: {start, dur}}; default is next to the catalogue")
    ap.add_argument("--out", required=True, help="where the volume zips and build-report.json go")
    ap.add_argument("--made", default="28 November 2026")
    ap.add_argument("--only", help="build only these ids (comma separated), for a trial")
    a = ap.parse_args(argv)
    root = os.path.dirname(os.path.abspath(a.pool))
    cat = json.load(open(a.pool, encoding="utf-8"))
    cuts_path = a.cuts or os.path.join(root, "cuts.json")
    cuts = json.load(open(cuts_path, encoding="utf-8")) if os.path.isfile(cuts_path) else {}
    names = {str(k): v for k, v in (cat.get("packs") or {}).items()}
    os.makedirs(a.out, exist_ok=True)
    built, left_out = [], []
    only = set(a.only.split(",")) if a.only else None
    with tempfile.TemporaryDirectory(prefix="pool-build-", dir=a.out) as work:
        keep = os.path.join(work, "tracks")
        os.makedirs(keep)
        for rec in cat["tracks"]:
            if only and rec["id"] not in only:
                continue
            why = why_left_out(rec, root)
            if why:
                left_out.append({"id": rec["id"], "title": rec.get("title"), "why": why})
                continue
            src = os.path.join(root, rec["file"])
            probe = measure_file(src)[2]
            if probe < 30.0:
                left_out.append({"id": rec["id"], "title": rec.get("title"), "why": f"only {probe:.0f} seconds long"})
                continue
            start, length = cut_for(rec, cuts, probe)
            whole = start == 0.0 and length >= probe - 0.5
            tmp, lufs, peak, secs, extra = process(src, work, start, length, fades=not whole)
            sha = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
            final = os.path.join(keep, f"{sha[:16]}.m4a")
            os.replace(tmp, final)
            changes = ("brought to a steady loudness, re-encoded" if whole else
                       f"part from {time_words(start)} to {time_words(start + length)}, fades added, brought to a steady loudness, re-encoded")
            built.append({"id": slug(rec["id"]), "file": f"tracks/{sha[:16]}.m4a", "sha256": sha, "title": rec["title"], "maker": rec["artist"],
                          "dur": round(secs, 1), "bitrate": 128, "tags": tags_for(rec, whole), "licence": rec["licence"],
                          "licence_url": rec.get("licence_url") or pool.LICENCE_URLS[rec["licence"]], "credit": rec["credit"].strip(),
                          "source": rec["source_url"], "changes": changes, "from_pack": pack_slug_of(rec, names), "size": os.path.getsize(final),
                          "lufs": round(lufs, 1), "peak": round(peak, 1)})
            print(f"{rec['id']}: {secs:.1f} s, {lufs:.1f} LUFS, {peak:.1f} dBTP, {built[-1]['size'] // 1024} KB", flush=True)
        report = {"made": a.made, "volumes": [], "left_out": left_out}
        for vid, name, tracks in plan_volumes(built):
            folder = os.path.join(work, "v-" + vid)
            os.makedirs(os.path.join(folder, "tracks"))
            for t in tracks:
                os.link(os.path.join(work, t["file"]), os.path.join(folder, t["file"]))
            doc = {"pool": pool.POOL, "id": vid, "name": name, "made": a.made,
                   "tracks": [{k: v for k, v in t.items() if k not in ("size", "lufs", "peak")} for t in tracks]}
            with open(os.path.join(folder, "pool.json"), "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=1, ensure_ascii=False)
            with open(os.path.join(folder, "LICENCE.txt"), "w", encoding="utf-8") as f:
                f.write(licence_file(name, a.made, tracks))
            got = pool.check(folder)
            if not got["ok"]:
                sys.exit(f"{vid} failed the pool check: {got['problems'][:5]}")
            out = os.path.join(a.out, f"music-pool-{vid}.zip")
            write_zip(out, folder)
            report["volumes"].append({"id": vid, "name": name, "file": os.path.basename(out), "tracks": len(tracks), "bytes": os.path.getsize(out),
                                      "sha256": hashlib.sha256(open(out, "rb").read()).hexdigest(), "notes": got["notes"]})
            print(f"{vid}: {len(tracks)} tracks, {os.path.getsize(out) / 1048576:.1f} MB, checked", flush=True)
    with open(os.path.join(a.out, "build-report.json"), "w", encoding="utf-8") as f:
        json.dump({**report, "tracks": [{k: t[k] for k in ("id", "title", "maker", "licence", "dur", "lufs", "peak", "size", "tags", "from_pack")}
                                        for t in built]}, f, indent=1)
    print(f"{len(built)} tracks in {len(report['volumes'])} volumes; {len(left_out)} left out")
    return 0


if __name__ == "__main__":
    sys.exit(main())
