"""Troubleshoot a channel (DASH-850, issue 347): on demand only, the channel's FFmpeg runs once for a few seconds, as the stream
would run it now, and the studio shows its log, the settings that made the command and what the programme's file holds.

Nothing here runs unless someone selects the button: there is no background check, and one check runs at a time. The output
goes nowhere (FFmpeg writes it to nothing), so no viewer is affected. The Jellyfin key never leaves the plug-in: it is taken
out of the command and the log before they are shown.
"""
import json
import os
import re
import signal
import subprocess
import threading
import time

SECONDS = 6  # how long FFmpeg runs
PROBE_SECONDS = 10  # the most ffprobe may take to read the file's details
LOG_LINES = 400  # the newest lines kept
_one = threading.Lock()
LEVEL = re.compile(r"^\[(?:[^\]]*@ 0x[0-9a-f]+\] \[)?(panic|fatal|error|warning|info|verbose|debug|trace)\] ?")


class Busy(Exception):
    pass


def hide(text, key):
    """The command or log with the Jellyfin key taken out."""
    text = str(text)
    if key and len(key) >= 8:  # a real key; a very short one would hide ordinary letters
        text = text.replace(key, "(hidden)")
    return re.sub(r'(MediaBrowser Token=)"[^"]*"', r'\1"(hidden)"', text)


def lines(err, key):
    """FFmpeg's log as lines with their level (error, warning or info), the newest LOG_LINES."""
    out = []
    for raw in hide(err, key).splitlines()[-LOG_LINES:]:
        m = LEVEL.match(raw)
        level = (m.group(1) if m else "info")
        level = "error" if level in ("panic", "fatal", "error") else "warning" if level == "warning" else "info"
        out.append({"level": level, "text": (LEVEL.sub("", raw) if m else raw)[:600]})
    return out


def run(argv, key, seconds=SECONDS):
    """Runs FFmpeg once, at most `seconds`, with its output thrown away: {"ran_for", "stopped", "exit", "log"}."""
    if not _one.acquire(blocking=False):
        raise Busy("A check is already running. Try again in a few seconds")
    try:
        argv = list(argv)
        if "-loglevel" in argv:
            argv[argv.index("-loglevel") + 1] = "level+info"
        if argv and argv[-1] == "pipe:1":
            argv[-1] = "-"  # the stream's output, sent to nothing below
        began = time.monotonic()
        try:
            p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            return {"ran_for": 0.0, "stopped": False, "exit": None, "log": [{"level": "error", "text": f"FFmpeg did not start: {e}"}]}
        stopped = False
        try:
            _, err = p.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)  # FFmpeg and anything it started
            except OSError:
                p.kill()
            _, err = p.communicate()
            stopped = True
        return {"ran_for": round(time.monotonic() - began, 1), "stopped": stopped, "exit": None if stopped else p.returncode,
                "log": lines(err.decode("utf-8", "replace"), key)}
    finally:
        _one.release()


def probe(url, key):
    """What the programme's file holds, read by ffprobe through Jellyfin: rows of {"what", "details"}, or one row saying why not."""
    if not url:
        return [{"what": "File", "details": "Not read: this piece is not a programme from Jellyfin"}]
    argv = ["ffprobe", "-v", "error", "-headers", f'Authorization: MediaBrowser Token="{key}"\r\n', "-show_entries",
            "format=format_long_name,duration,bit_rate:stream=index,codec_type,codec_name,profile,width,height,pix_fmt,color_transfer,"
            "color_primaries,r_frame_rate,channels,channel_layout:stream_tags=language,title:stream_disposition=default,forced",
            "-of", "json", url]
    got, why = {}, ""
    try:
        r = subprocess.run(argv, capture_output=True, timeout=PROBE_SECONDS, check=False)
        got = json.loads(r.stdout or b"{}")
        why = hide((r.stderr.decode("utf-8", "replace").strip().splitlines() or [""])[-1], key)
    except subprocess.TimeoutExpired:
        why = f"no answer in {PROBE_SECONDS} seconds"
    except (OSError, ValueError) as e:
        why = str(e)
    if not got.get("streams"):
        return [{"what": "File", "details": "ffprobe could not read the file" + (f": {why[:200]}" if why else "")}]
    f = got.get("format") or {}
    rows = [{"what": "File", "details": ", ".join(x for x in (f.get("format_long_name"), _dur(f.get("duration")), _rate(f.get("bit_rate"))) if x)}]
    for s in got["streams"][:24]:
        tags, disp = s.get("tags") or {}, s.get("disposition") or {}
        kind = {"video": "Picture", "audio": "Sound", "subtitle": "Subtitles"}.get(s.get("codec_type"), str(s.get("codec_type") or "Other").title())
        bits = [s.get("codec_name"), s.get("profile")]
        if kind == "Picture":
            bits += [f"{s.get('width')} by {s.get('height')}" if s.get("width") else "", s.get("pix_fmt"), _fps(s.get("r_frame_rate")),
                     f"HDR ({s['color_transfer']})" if s.get("color_transfer") in ("smpte2084", "arib-std-b67") else s.get("color_transfer")]
        if kind == "Sound":
            bits += [s.get("channel_layout") or (f"{s['channels']} channels" if s.get("channels") else "")]
        bits += [tags.get("language"), tags.get("title"), "default" if disp.get("default") else "", "forced" if disp.get("forced") else ""]
        rows.append({"what": f"{kind} {s.get('index')}", "details": ", ".join(str(b) for b in bits if b)[:240]})
    return rows


def _dur(v):
    try:
        s = int(float(v))
    except (TypeError, ValueError):
        return ""
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d} long"


def _rate(v):
    try:
        return f"{int(v) // 1000} kilobits a second"
    except (TypeError, ValueError):
        return ""


def _fps(v):
    try:
        a, b = str(v).split("/")
        return f"{int(a) / int(b):.3g} frames a second" if int(b) else ""
    except ValueError:
        return ""


def summary(result):
    """One plain sentence on how the run went, and its tone (success or danger)."""
    errors = [x["text"] for x in result["log"] if x["level"] == "error"]
    if result["stopped"] and not errors:
        return "success", f"The channel played for {result['ran_for']:g} seconds with no errors, then the check stopped it."
    if result["stopped"]:
        return "danger", f"The channel played for {result['ran_for']:g} seconds but FFmpeg reported {len(errors)} errors. The first is: {errors[0]}"
    if result["exit"] == 0:
        return "success", "The piece finished in the time of the check with no errors."
    return "danger", f"FFmpeg stopped after {result['ran_for']:g} seconds" + (f": {errors[-1]}" if errors else ", with no message.")
