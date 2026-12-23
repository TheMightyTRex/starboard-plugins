"""Convert: re-encodes films and series to HEVC or AV1 at night, in its own container, and keeps a new file only when
it is at least 20% smaller and passes a VMAF check against the original (David, 18 December 2026).

- Off until you turn on Convert files. Then it starts a file only in the hours you choose, one at a time, at the
  lowest priority. A file it started is finished, so a long film can run past the end of the hours.
- It reads films (media/movies) and series (media/tv). It skips a file that is already HEVC or AV1, one smaller than
  200 MB, one larger than 1080p unless 4K files is on, one changed in the last hour (still arriving)
  and one that is not .mkv, .mp4 or .m4v. Each file is tried once.
- The new file is made in the plug-in's holding folder, media/.holding/convert/.work, then checked: at least the
  saving you set (20% or more) and a VMAF score of at least the one you set (Netflix's VMAF tool, built into the image).
- Kept: the original moves to media/.holding/convert, at the same place it was, and the new file takes its name, so
  Jellyfin and Reelix follow it. Originals are never deleted. Put back on Holding folder returns one, and the
  converted file moves to media/.holding/convert/.replaced.
- Not kept: the original stays where it is, and the new file, which only this plug-in made, is removed.
"""
import datetime as dt
import errno
import json
import os
import signal
import subprocess
import tempfile
import threading
import time

import sbplugin
from sbplugin import band, keep, plural, remember, serve, setting

PID = "convert"
MEDIA = os.environ.get("MEDIA", "/media")
LIBRARIES = {"films": "movies", "series": "tv"}
VIDEO = (".mkv", ".mp4", ".m4v")
DONE_CODECS = {"hevc", "av1"}
SMALLEST = 200 * 1024 * 1024
QUIET_SECONDS = 3600
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
VMAF = os.environ.get("VMAF", "vmaf")
# 0.2.0 (DASH-885): with resources:more (plug-in API 1.35) Starboard lets it use up to 4 cores and 2048 MB. The
# Processor cores setting (2, 3 or 4, David chose 2 to 4) sets the threads; Docker holds it to 4 cores whatever it says.
CORES = (2, 3, 4)


def cores():
    try:
        n = int(setting("cores", 2))
    except (TypeError, ValueError):
        n = 2
    return n if n in CORES else 2


def encoder(codec, n):
    if codec == "av1":
        return ["-c:v", "libsvtav1", "-crf", "32", "-preset", "8", "-svtav1-params", f"lp={n}", "-threads", str(n)]
    return ["-c:v", "libx265", "-crf", "24", "-preset", "medium",
            "-x265-params", f"log-level=error:pools={n}:frame-threads={max(1, n // 2)}", "-threads", str(n)]


def largest():
    """1080p, or 4K (3840 by 2160) when 4K files is on."""
    return (3840, 2160) if setting("four_k", False) is True else (1920, 1080)
_job = {"proc": None, "file": "", "step": "", "percent": 0, "stop": False, "paused": False, "thread": None}
_lock = threading.Lock()


def hold_root():
    return os.path.join(MEDIA, ".holding", PID)


def work_dir():
    return os.path.join(hold_root(), ".work")


def on():
    return setting("enabled") is True


def wanted_saving():
    return max(20, min(80, int(setting("saving", 20))))


def wanted_vmaf():
    return max(80.0, min(99.0, float(setting("vmaf", 93))))


def _minutes(text, default):
    try:
        h, m = str(text).split(":")
        return int(h) * 60 + int(m)
    except ValueError:
        return default


def in_hours(now=None):
    """True inside the hours from start to stop, which may run past midnight (01:00 to 06:00, or 22:00 to 06:00)."""
    now = now or dt.datetime.now()
    start, stop, t = _minutes(setting("start", "01:00"), 60), _minutes(setting("stop", "06:00"), 360), now.hour * 60 + now.minute
    return start <= t < stop if start < stop else (t >= start or t < stop)


# Records: every file tried, with what happened --------------------------------------------------------------------

def records():
    return remember("records", None) or []


def _record(rec):
    rows = [r for r in records() if r["rel"] != rec["rel"]] + [rec]
    keep("records", rows[-5000:])


def tried(rel, st):
    return any(r["rel"] == rel and r.get("size") == st.st_size for r in records())


def held():
    return [r for r in records() if r.get("result") == "kept" and not r.get("put_back")]


# Choosing a file --------------------------------------------------------------------------------------------------

def probe(path):
    """The first video stream's codec, width and height, and the length in seconds, from ffprobe."""
    out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=codec_name,width,height",
                          "-show_entries", "format=duration", "-of", "json", path], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise ValueError("FFmpeg could not read it")
    data = json.loads(out.stdout or "{}")
    s = (data.get("streams") or [{}])[0]
    return {"codec": s.get("codec_name") or "", "width": int(s.get("width") or 0), "height": int(s.get("height") or 0),
            "seconds": float((data.get("format") or {}).get("duration") or 0)}


def candidates():
    """Files that may be converted, largest first, so the biggest savings come first."""
    out, now = [], time.time()
    for key, folder in LIBRARIES.items():
        if setting(key, True) is not True:
            continue
        top = os.path.join(MEDIA, folder)
        for here, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in names:
                if n.startswith(".") or not n.lower().endswith(VIDEO):
                    continue
                path = os.path.join(here, n)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                rel = os.path.relpath(path, MEDIA)
                if st.st_size >= SMALLEST and now - st.st_mtime > QUIET_SECONDS and not tried(rel, st):
                    out.append((st.st_size, rel))
    return [rel for _, rel in sorted(out, reverse=True)]


# Converting one file ----------------------------------------------------------------------------------------------

def _run(cmd, seconds=None):
    """Runs one FFmpeg or VMAF step at the lowest priority; Stop ends it. Returns its exit code and last words."""
    with _lock:
        if _job["stop"]:
            return -1, "Stopped"
        _job["proc"] = subprocess.Popen(["nice", "-n", "19", *cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        text=True, start_new_session=True)
    proc = _job["proc"]
    for line in proc.stdout:
        if seconds and line.startswith("out_time_us="):
            try:
                _job["percent"] = min(99, int(int(line.split("=")[1]) / 1e6 * 100 / seconds))
            except ValueError:
                pass
    err = proc.stderr.read()[-300:]
    code = proc.wait()
    _job["proc"] = None
    return code, " ".join(err.split())[-200:]


def encode(src, dst, codec, seconds):
    mp4 = not src.lower().endswith(".mkv")
    n = cores()
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-y", "-threads", str(n), "-i", src, "-map", "0:V", "-map", "0:a?", "-map", "0:s?"]
    cmd += ([] if mp4 else ["-map", "0:t?"]) + ["-c", "copy", *encoder(codec, n)]
    if mp4:
        cmd += (["-tag:v", "hvc1"] if codec == "hevc" else []) + ["-movflags", "+faststart", "-f", "mp4"]
    else:
        cmd += ["-f", "matroska"]
    return _run(cmd + ["-progress", "pipe:1", "-nostats", dst], seconds)


def vmaf_score(original, converted):
    """Netflix's VMAF of the converted file against the original, every 5th frame, through two pipes in /tmp."""
    with tempfile.TemporaryDirectory() as tmp:
        ref, dis, out = (os.path.join(tmp, n) for n in ("ref.y4m", "dis.y4m", "vmaf.json"))
        os.mkfifo(ref)
        os.mkfifo(dis)
        feeds = [subprocess.Popen(["nice", "-n", "19", FFMPEG, "-nostdin", "-v", "error", "-threads", "1", "-i", p, "-map", "0:V:0",
                                   "-pix_fmt", "yuv420p", "-f", "yuv4mpegpipe", "-y", f], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, start_new_session=True) for p, f in ((original, ref), (converted, dis))]
        try:
            code, why = _run([VMAF, "-r", ref, "-d", dis, "--json", "-o", out, "--subsample", "5", "--threads", str(cores()), "-q"])
        finally:
            for f in feeds:
                if f.poll() is None:
                    f.kill()
                f.wait()
        if code != 0:
            raise ValueError(f"The VMAF check did not finish: {why or code}")
        with open(out, encoding="utf-8") as f:
            return round(float(json.load(f)["pooled_metrics"]["vmaf"]["mean"]), 1)


def _remove_own(path):
    """Removes a file this plug-in made in its own work folder, and nothing else."""
    if os.path.dirname(os.path.realpath(path)) == os.path.realpath(work_dir()):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def convert(rel):
    """Tries one file. Returns its record."""
    src = os.path.join(MEDIA, rel)
    st = os.stat(src)
    rec = {"rel": rel, "size": st.st_size, "at": int(time.time()), "codec": setting("codec", "hevc")}
    try:
        info = probe(src)
    except (ValueError, subprocess.TimeoutExpired, OSError):
        return {**rec, "result": "skipped", "why": "FFmpeg could not read it"}
    if info["codec"] in DONE_CODECS:
        return {**rec, "result": "skipped", "why": f"Already {info['codec'].upper()}"}
    if not info["codec"]:
        return {**rec, "result": "skipped", "why": "It has no picture"}
    w, h = largest()
    if info["width"] > w or info["height"] > h:
        return {**rec, "result": "skipped", "why": "Larger than 4K" if w > 1920 else "Larger than 1080p. To include it, turn on 4K files"}
    os.makedirs(work_dir(), exist_ok=True)
    tmp = os.path.join(work_dir(), f"{int(time.time())}-{os.path.basename(src)}")
    try:
        _job.update(file=rel, step="Converting", percent=0)
        code, why = encode(src, tmp, rec["codec"], info["seconds"])
        if code != 0:
            return {**rec, "result": "stopped" if _job["stop"] else "failed", "why": "Stopped" if _job["stop"] else f"FFmpeg stopped: {why or code}"[:200]}
        new = os.path.getsize(tmp)
        saved = round(100 * (1 - new / st.st_size), 1)
        rec.update(new_size=new, saved=saved)
        if saved < wanted_saving():
            return {**rec, "result": "not kept", "why": f"Saved only {saved:g}%, less than {wanted_saving()}%"}
        _job.update(step="Checking the picture", percent=0)
        score = vmaf_score(src, tmp)
        rec["vmaf"] = score
        if score < wanted_vmaf():
            return {**rec, "result": "not kept", "why": f"VMAF {score:g}, under {wanted_vmaf():g}"}
        if os.stat(src).st_mtime != st.st_mtime or os.path.getsize(src) != st.st_size:
            return {**rec, "result": "not kept", "why": "The original changed while it was converted"}
        swap(rel, tmp)
        return {**rec, "result": "kept", "why": f"Saved {saved:g}%, VMAF {score:g}"}
    except ValueError as e:
        return {**rec, "result": "failed", "why": str(e)[:200]}
    finally:
        _remove_own(tmp)
        _job.update(file="", step="", percent=0)


def swap(rel, tmp):
    """The original into the holding folder at the same place, then the new file into its name. Renames only, on one
    mount, so nothing is copied; if the second rename fails the original goes straight back."""
    src, keepat = os.path.join(MEDIA, rel), os.path.join(hold_root(), rel)
    if os.path.lexists(keepat):
        raise ValueError("An original with that name is in the holding folder already")
    os.makedirs(os.path.dirname(keepat), exist_ok=True)
    try:
        os.rename(src, keepat)
    except OSError as e:
        raise ValueError("The holding folder is on another disk here, so nothing was changed" if e.errno == errno.EXDEV else f"It could not be moved: {e.strerror}") from None
    try:
        os.rename(tmp, src)
    except OSError:
        os.rename(keepat, src)
        raise ValueError("The new file could not take its place, so the original was put back") from None


def put_back(rel):
    rec = next((r for r in held() if r["rel"] == rel), None)
    if not rec:
        raise LookupError("That is not in the holding folder any more. Reload the page")
    src, keepat = os.path.join(MEDIA, rel), os.path.join(hold_root(), rel)
    if not os.path.lexists(keepat):
        raise FileNotFoundError("The original is not in the holding folder any more, so nothing was put back")
    aside = os.path.join(hold_root(), ".replaced", rel)
    if os.path.lexists(src):
        if os.path.lexists(aside):
            raise FileExistsError("A converted copy with that name is set aside already, so nothing was put back")
        os.makedirs(os.path.dirname(aside), exist_ok=True)
        os.rename(src, aside)
    os.rename(keepat, src)
    _record({**rec, "put_back": int(time.time())})
    return f"Put back {os.path.basename(rel)}. The converted copy is in media/.holding/{PID}/.replaced"


# The background run -----------------------------------------------------------------------------------------------

def tick():
    """Once a minute: when on and in the hours, starts the next file in its own thread, one at a time."""
    if not in_hours():
        _job["paused"] = False  # Stop holds until these hours end
    if not on() or not in_hours() or _job["paused"] or sbplugin.holding() or running():
        return
    todo = candidates()
    if not todo:
        keep("idle", {"at": int(time.time())})
        return
    _job["stop"] = False
    _job["thread"] = threading.Thread(target=_one, args=(todo[0],), daemon=True)
    _job["thread"].start()


def _one(rel):
    with sbplugin.working("converting"):
        try:
            rec = convert(rel)
        except OSError as e:
            rec = {"rel": rel, "at": int(time.time()), "result": "failed", "why": f"{e.strerror or e}"[:200]}
        if rec.get("result") != "stopped":
            _record(rec)


def running():
    return bool(_job["thread"] and _job["thread"].is_alive())


def stop():
    _job["paused"] = True
    if not running():
        return {"said": "Nothing is being converted. Nothing more starts until the next hours"}
    with _lock:
        _job["stop"] = True
        proc = _job["proc"]
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
    return {"said": "Stopped. The original is unchanged, and nothing more starts until the next hours"}


# What Starboard shows -----------------------------------------------------------------------------------------------

def size_words(n):
    for unit, size in (("TB", 1e12), ("GB", 1e9), ("MB", 1e6)):
        if n >= size:
            return f"{n / size:.1f} {unit}"
    return f"{n:,} bytes"


def card():
    rows = records()
    kept = [r for r in rows if r.get("result") == "kept" and not r.get("put_back")]
    saved = sum(r["size"] - r["new_size"] for r in kept)
    others = sum(1 for r in rows if r.get("result") in ("not kept", "failed"))
    answer = {"value": saved, "label": "saved", "note": f"{plural(len(kept), 'file')} converted, {plural(others, 'file')} kept as they were"}
    error = sbplugin.last_error()
    if not on():
        return band(answer, "inactive", label="Off")
    if error:
        return band({**answer, "note": error[:80]}, "warning", label="Problem")
    if running():
        name = os.path.basename(_job["file"]) or "a file"
        return band({**answer, "note": f"{_job['step'] or 'Converting'} {name}"[:76] + f" {_job['percent']}%"}, "converting", label=_job["step"] or "Converting")
    if _job["paused"] and in_hours():
        return band(answer, "paused", label="Stopped until tomorrow")
    if not in_hours():
        return band(answer, "scheduled", label=f"Waits for {setting('start', '01:00')}")
    return band(answer, "ok", updated=sbplugin.changed("records"))


def held_screen(said=None):
    items = []
    for r in sorted(held(), key=lambda r: -r["at"]):
        there = os.path.lexists(os.path.join(hold_root(), r["rel"]))
        items.append({"id": r["rel"], "title": os.path.basename(r["rel"]), "group": r["rel"].split("/")[0],
                      "detail": f"Converted {dt.datetime.fromtimestamp(r['at']):%A %-d %B}. {r['why']}. Original {size_words(r['size'])}, now {size_words(r['new_size'])}."[:200],
                      "state": "off" if there else "problem", "state_label": "In holding" if there else "Not found",
                      "actions": ["restore"] if there else []})
    total = sum(r["size"] for r in held())
    intro = (f"{plural(len(items), 'original')} in media/.holding/{PID}, {size_words(total)}. Put back returns one to where it was "
             "and sets the converted copy aside. Nothing here is deleted; to free the space for good, delete them yourself.")
    out = {"type": "list", "title": "Holding folder", "intro": intro[:400], "items": items}
    if said:
        out["said"] = said
    return out


def held_post(body=None):
    body = body or {}
    if body.get("action") != "restore":
        return held_screen("Not something this list does")
    if running():
        return held_screen("A file is being converted now. Put it back when that finishes, or select Stop converting")
    try:
        said = put_back(str(body.get("id") or ""))
    except (OSError, LookupError) as e:
        said = str(e)
    return held_screen(said[:200])


def results_screen():
    rows = sorted(records(), key=lambda r: -r["at"])[:100]
    words = {"kept": ("ok", "Converted"), "not kept": ("off", "Kept as it was"), "skipped": ("off", "Skipped"),
             "failed": ("problem", "Failed")}
    items = [{"id": r["rel"], "title": os.path.basename(r["rel"]), "group": r["rel"].split("/")[0],
              "detail": f"{dt.datetime.fromtimestamp(r['at']):%A %-d %B}. {r['why']}."[:200],
              "state": words.get(r["result"], ("off", r["result"]))[0], "state_label": words.get(r["result"], ("off", r["result"].capitalize()))[1],
              "actions": []} for r in rows]
    return {"type": "list", "title": "Last files tried", "readonly": True,
            "intro": f"The last {plural(len(items), 'file')} tried, newest first. Each file is tried once.", "items": items}


def main():
    if os.path.isdir(work_dir()):  # a file left half made when the container stopped: only this plug-in's own
        for n in os.listdir(work_dir()):
            _remove_own(os.path.join(work_dir(), n))
    sbplugin.every(60, tick, first=30)
    serve({"/card": card, "/held": held_screen, ("POST", "/held"): held_post, "/results": results_screen,
           ("POST", "/stop"): stop})


if __name__ == "__main__":
    main()
