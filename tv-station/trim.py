"""The part of a track used for a short title clip (0.20.0, DASH-667): From and To, checked in words, cut once, kept.

A channel's use of a track says which clip it is for ("*" for every short title clip of the pack, or one file), the track, From and To
in whole seconds, and what to do when the part is shorter than the clip (fade out, or repeat). Nothing is cut while a channel plays.
When the person saves, one short single-thread FFmpeg job writes the part, with the fades and the loudness worked out, as one small
file named by a hash of everything that went into it (cuts/<hash>.m4a). The stream then takes that file as the clip's sound.

The cut is always exactly as long as the clip, with silence after a part that is shorter, so the clip's picture and sound end together.
"""
import hashlib
import os
import re
import subprocess
import threading

import packchecks as pack

MIN_PART = 2  # seconds
FADE_IN = 0.25
FADE_OUT = 0.5
BLEND = 0.1  # the join when a part is repeated
REPEAT_MOST = 5  # a clip may be at most this many times the part for the part to be repeated
FITS = ("fade", "repeat")
TIME = re.compile(r"^\s*(\d{1,3}):([0-5]\d)\s*$")
_lock = threading.Lock()  # one cut at a time


class TrimError(ValueError):
    """errors: [{"field": "from" or "to" or "fit", "message"}], one for each field at most."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(e["message"] for e in errors))


def words(seconds):
    """Whole seconds as minutes and seconds: 12 is 0:12."""
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def parse(text):
    """Minutes and seconds ("0:12") as whole seconds, or None when it is not that."""
    m = TIME.match(str(text if text is not None else ""))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def validate(start, end, track_len, clip_len):
    """The checks, in the order a person meets them. start and end are what was typed (or whole seconds); track_len and clip_len are
    seconds. Returns (from, to) in whole seconds, or raises TrimError with one message for each field that is wrong. Messages say what to do,
    not what went wrong, and use the numbers of this track and clip."""
    errors = []
    last = int(track_len)  # the track's last whole second
    clip = int(round(clip_len))
    got = {}
    for field, label, value in (("from", "From", start), ("to", "To", end)):
        if value is None or str(value).strip() == "":
            errors.append({"field": field, "message": f"Enter a {label} time"})
            continue
        s = value if isinstance(value, int) and not isinstance(value, bool) else parse(value)
        if s is None:
            errors.append({"field": field, "message": f"Enter {label} as minutes and seconds, for example 0:12"})
        else:
            got[field] = s
    if "from" in got and got["from"] >= last:
        errors.append({"field": "from", "message": f"From must be before the end of the track, {words(last)}"})
        got.pop("from")
    if "to" in got and got["to"] > last:
        errors.append({"field": "to", "message": f"To must be {words(last)} or earlier, the end of the track"})
        got.pop("to")
    if "from" in got and "to" in got:
        a, b = got["from"], got["to"]
        if b <= a:
            errors.append({"field": "to", "message": f"To must be after From, which is {words(a)}"})
        elif b - a < MIN_PART:
            errors.append({"field": "to", "message": f"The part must be at least {MIN_PART} seconds long. Make To {words(a + MIN_PART)} or later"})
        elif b - a > clip:
            errors.append({"field": "to", "message": f"The part must be no longer than the {clip} second clip. Make To {words(a + clip)} or earlier"})
    if errors:
        raise TrimError(errors)
    return got["from"], got["to"]


def whole_clip(track_len, clip_len):
    """The default, Use the whole clip length: From and To so the part is as long as the clip, From moved back when the track would run out."""
    clip = int(round(clip_len))
    last = int(track_len)
    end = min(last, clip)
    return max(0, end - clip), end


def can_repeat(part, clip_len):
    return clip_len <= part * REPEAT_MOST + 1e-6


def fit_for(part, clip_len, fit):
    """"fade" or "repeat" as it will be done: a part as long as the clip has nothing to fit, so it is "fade"."""
    if part >= clip_len - 0.05:
        return "fade"
    if fit == "repeat":
        if not can_repeat(part, clip_len):
            raise TrimError([{"field": "fit", "message": "Choose a longer part, or fade out: the clip is more than 5 times as long as the part"}])
        return "repeat"
    return "fade"


def change_line(start, end, fit):
    """The line the licence asks for, written under the track's credit."""
    return (f"Changes: part from {words(start)} to {words(end)}, " + ("repeated to fill the clip, " if fit == "repeat" else "") + "fades added.")


def key_of(sha, start, end, clip_len, fit):
    """The name of a cut: a hash of what went into it, so a changed choice is a new file and an old one is never reused wrongly."""
    raw = f"{sha}|{start}|{end}|{clip_len:.3f}|{fit}|{FADE_IN}|{FADE_OUT}|{BLEND}|{pack.LOUDNESS}"
    return hashlib.sha1(raw.encode()).hexdigest()  # nosec B324 - a cache name, not security


def cut_path(root, key):
    return os.path.join(root, "cuts", f"{key}.m4a")


def cut_args(src, start, end, clip_len, fit, out, gain=0.0):
    """The FFmpeg command: one thread, audio only. Fades are 0.25 s in and 0.5 s out, each cut to a quarter of a short part."""
    part = float(end - start)
    fin, fout = min(FADE_IN, part / 4), min(FADE_OUT, part / 4)
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1"]
    tail = f"volume={gain:+.1f}dB,alimiter=limit=0.89,apad=whole_dur={clip_len:.3f}"
    if fit == "repeat":
        n = max(2, int(-(-(clip_len - BLEND) // (part - BLEND))))  # copies of the part, so the joins and the end cover the clip
        for _ in range(n):
            args += ["-ss", f"{start}", "-t", f"{part:.3f}", "-i", src]
        chain = "".join(f"[{i}:a]" for i in range(2))
        graph = f"{chain}acrossfade=d={BLEND}[x1]"
        for i in range(2, n):
            graph += f";[x{i - 1}][{i}:a]acrossfade=d={BLEND}[x{i}]"
        graph += f";[x{n - 1}]atrim=0:{clip_len:.3f},afade=t=in:d={fin:.3f},afade=t=out:st={max(0.0, min(clip_len, part * n) - fout):.3f}:d={fout:.3f},{tail}[a]"
        args += ["-filter_complex", graph, "-map", "[a]"]
    else:
        args += ["-ss", f"{start}", "-t", f"{part:.3f}", "-i", src, "-af",
                 f"afade=t=in:d={fin:.3f},afade=t=out:st={max(0.0, part - fout):.3f}:d={fout:.3f},{tail}"]
    return args + ["-t", f"{clip_len:.3f}", "-vn", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "128k", "-y", out]


def part_loudness(src, start, end):
    """The loudness of the part alone, in LUFS, so a loud or quiet part still plays at -23: the whole track's gain is not enough."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1",
                        "-ss", f"{start}", "-t", f"{end - start}", "-i", src, "-vn", "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       capture_output=True, timeout=120, check=False, preexec_fn=pack._nice)
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr.decode("utf-8", "replace"))
    return None if not m or m[-1] == "-inf" else float(m[-1])


def render(root, src, sha, start, end, clip_len, fit):
    """Writes the cut if it is not there yet and returns its path. One at a time, at the lowest priority. Raises TrimError with a sentence."""
    fit = fit_for(end - start, clip_len, fit)
    key = key_of(sha, start, end, clip_len, fit)
    out = cut_path(root, key)
    if os.path.isfile(out):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with _lock:
        if os.path.isfile(out):
            return out
        gain = pack.gain_for(part_loudness(src, start, end))
        tmp = out + ".part.m4a"
        try:
            r = subprocess.run(cut_args(src, start, end, clip_len, fit, tmp, gain), capture_output=True, timeout=120, check=False,
                               preexec_fn=pack._nice)
        except (OSError, subprocess.SubprocessError):
            r = None
        if r is None or r.returncode != 0 or not os.path.isfile(tmp):
            if os.path.isfile(tmp):
                os.remove(tmp)
            raise TrimError([{"field": "to", "message": "The part could not be cut. Choose another part, or try again in a moment"}])
        os.replace(tmp, out)
    return out
