"""Break marks made by hand on the programme grid (DASH-539, phase 4b): the times inside one programme where its breaks start.

A mark is kept with the programme (breaks.json, under "manual", breaks.Found.set_manual) and wins over every automatic place
(DASH-538): when a programme has any marks, they are its breaks and nothing else is. Taking every mark off brings the automatic
places back. Everything here is plain arithmetic on a list of seconds, so it is tested without FFmpeg or Jellyfin.
"""
import re

EDGE = 60  # seconds: a mark is at least this far from the start and the end of the programme
APART = 120  # seconds between two marks, at least
MOST = 8  # marks in one programme, at most (breaks.MOST_BREAKS)


class MarkError(ValueError):
    pass


def seconds_of(text):
    """A typed time as seconds into the programme: "12:30" (minutes and seconds), "1:05:00" (hours, minutes and seconds) or "750"
    (seconds). None when it cannot be read."""
    t = str(text or "").strip().replace(".", ":")
    if not re.fullmatch(r"\d{1,5}(:\d{1,2}){0,2}", t):
        return None
    parts = [int(x) for x in t.split(":")]
    if len(parts) > 1 and any(p > 59 for p in parts[1:]):
        return None
    total = 0
    for p in parts:
        total = total * 60 + p
    return total


def words(seconds):
    """Seconds as a clock: 750 is 12:30, 3900 is 1:05:00."""
    s = int(round(float(seconds)))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def spoken(seconds):
    """Seconds as words for a screen reader and the status line: "12 minutes 30 seconds in"."""
    s = int(round(float(seconds)))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    bits = []
    if h:
        bits.append(f"{h} hour{'s' if h != 1 else ''}")
    if m:
        bits.append(f"{m} minute{'s' if m != 1 else ''}")
    if sec or not bits:
        bits.append(f"{sec} second{'s' if sec != 1 else ''}")
    return " ".join(bits) + " in"


def check(marks, length):
    """The marks, cleaned and in order, or a MarkError in plain words naming the first one that cannot be kept."""
    length = float(length or 0)
    if length <= 2 * EDGE:
        raise MarkError("This programme is too short for a break inside it")
    out = []
    for m in marks or []:
        try:
            v = round(float(m), 1)
        except (TypeError, ValueError):
            raise MarkError("Enter the time as minutes and seconds, such as 12:30") from None
        if v < EDGE:
            raise MarkError(f"A break cannot start in the first minute. Enter a time after {words(EDGE)}")
        if v > length - EDGE:
            raise MarkError(f"A break cannot start in the last minute. Enter a time before {words(length - EDGE)}")
        out.append(v)
    out.sort()
    for a, b in zip(out, out[1:]):
        if b - a < APART:
            raise MarkError(f"The breaks at {words(a)} and {words(b)} are less than 2 minutes apart. Move one of them")
    if len(out) > MOST:
        raise MarkError(f"A programme can have up to {MOST} breaks")
    return out


def add(marks, at, length):
    return check(list(marks or []) + [at], length)


def move(marks, old, new, length):
    """One mark moved: the one nearest `old` (within a second) goes to `new`."""
    rest = list(marks or [])
    i = min(range(len(rest)), key=lambda k: abs(float(rest[k]) - float(old)), default=None)
    if i is None or abs(float(rest[i]) - float(old)) > 1:
        raise MarkError("That break has gone. Refresh the list")
    rest[i] = new
    return check(rest, length)


def remove(marks, at):
    rest = [m for m in marks or [] if abs(float(m) - float(at)) > 1]
    if len(rest) == len(marks or []):
        raise MarkError("That break has gone. Refresh the list")
    return rest


def parts(length, places):
    """The programme cut at its breaks, as shares of 100 for the picture: [{"kind": "part"|"break", "share", "n"}]."""
    length = float(length or 0)
    if length <= 0:
        return []
    out, last = [], 0.0
    for i, p in enumerate(sorted(places)):
        out.append({"kind": "part", "share": round(100 * (p - last) / length, 2), "n": i + 1})
        out.append({"kind": "break", "share": 0, "n": i + 1})
        last = p
    out.append({"kind": "part", "share": round(100 * (length - last) / length, 2), "n": len(places) + 1})
    return out
