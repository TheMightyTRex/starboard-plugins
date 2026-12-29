"""The checks a plug-in's media pack shares with every other plug-in that unpacks a zip or measures a sound: what
ffprobe and FFmpeg say of a file, its loudness against EBU R 128, the limits on a zip (size, files, packing ratio),
and a zip member's name and unpacking. Moved out of the TV plug-in's pack.py (DASH-872) so Radio uses the same
code. pack.py and pool.py still answer to the same names.
"""
import json
import os
import re
import subprocess

LOUDNESS = -23.0  # LUFS, EBU R 128
MOST_GAIN = 12.0  # dB: a sound further from -23 LUFS than this is brought this far and no further
MAX_ZIP = 60 * 1024 * 1024  # Starboard's upload limit for a plug-in page
MAX_TOTAL = 400 * 1024 * 1024  # every file in the pack, unpacked
MAX_FILE = 100 * 1024 * 1024
MAX_FILES = 150
MAX_RATIO = 200  # a file packed smaller than 1/200 of its size is refused (a zip bomb)
JUNK = re.compile(r"(^|/)(__MACOSX|\.DS_Store|Thumbs\.db|desktop\.ini|\._[^/]*)(/|$)")


class PackError(ValueError):
    pass


def _nice():
    try:
        os.nice(19)
    except OSError:
        pass


def probe(path):
    """What ffprobe says of a file: {"video": {...} or None, "audio": bool, "duration": seconds, "format": name}."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,format_name:stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate:stream_tags=alpha_mode",
                        "-of", "json", path], capture_output=True, timeout=60, check=False, preexec_fn=_nice)
    try:
        info = json.loads(r.stdout or b"{}")
    except ValueError:
        info = {}
    streams = info.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    fmt = info.get("format") or {}
    try:
        dur = float(fmt.get("duration") or 0)
    except ValueError:
        dur = 0.0
    if v:
        num, _, den = str(v.get("r_frame_rate") or "0/1").partition("/")
        try:
            v["fps"] = float(num) / float(den or 1)
        except (ValueError, ZeroDivisionError):
            v["fps"] = 0.0
        v["alpha_mode"] = str((v.get("tags") or {}).get("alpha_mode") or "")
    return {"video": v, "audio": any(s.get("codec_type") == "audio" for s in streams), "duration": dur,
            "format": str(fmt.get("format_name") or ""), "ok": r.returncode == 0}


def loudness(path):
    """The integrated loudness of a file's sound, in LUFS (EBU R 128), or None with no sound to measure."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=framelog=quiet",
                        "-f", "null", "-"], capture_output=True, timeout=180, check=False, preexec_fn=_nice)
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr.decode("utf-8", "replace"))
    if not m or m[-1] == "-inf":
        return None
    return float(m[-1])


def gain_for(lufs):
    if lufs is None:
        return 0.0
    return round(max(-MOST_GAIN, min(MOST_GAIN, LOUDNESS - lufs)), 1)


def _safe_name(raw):
    """A member's name as a path inside the pack, or a reason it may not be one."""
    if "\\" in raw or "\x00" in raw:
        return None, "a name with a backslash"
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        return None, "a path from the top of a disk"
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None, "a path outside the pack's folder"
    return "/".join(parts), None


def extract_member(z, info, out, rel):
    """Writes one zip member to out, never more bytes than the zip says it holds."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    left = info.file_size
    with z.open(info) as src, open(out, "wb") as f:
        while True:
            chunk = src.read(1 << 20)
            if not chunk:
                break
            left -= len(chunk)
            if left < 0:  # more than the zip said: never trusted
                raise PackError(f"{rel}: bigger than the zip says")
            f.write(chunk)
