"""Better clips for promos (DASH-540, phase 4b): which moments of a programme a promo shows, and how its sound fits round them.

Before 0.22, a promo's clips were spread evenly over 12% to 78% of the programme, whatever was there: a black frame, a silence,
the opening titles. Now each programme is looked at once, in the quiet hours, by two cheap FFmpeg passes at the lowest priority
with one thread: the sound alone (the level of the speech band, 300 to 3400 Hz, each second; no picture is decoded) and the key
frames alone (scene changes and black pictures; a tenth of the work of decoding every frame). From those, up to KEEP moments
are kept as candidates, each [seconds, score, speech]: a moment just after a scene change, with speech or movement, never black
or silent, never in the titles, the credits or a recap (Jellyfin's media segments when it has them, else the first 6% and
everything after 75%, so the ending is never given away). They are kept in promo-picks.json (a few hundred bytes a programme,
the oldest go after MOST_PROGRAMMES), read only by the promo job in the quiet hours: nothing here runs while a channel plays.

The music's beat is found once for each music file (an energy envelope of its first 30 seconds), so each clip lasts a whole
number of bars and the cuts land on the beat. The sound then fits together: the music dips under a clip with speech and comes
back up under a quiet clip and between them; the voice over is placed over the quietest clips, and the programme's own sound
is held right down while it speaks over a clip with speech, so the voice never talks over a line of dialogue; the whole promo
is levelled to -23 LUFS like the channel, and the music fades out at the end.
"""
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request

import breaks

KEEP = 40  # candidate moments kept for a programme
MOST_PROGRAMMES = 600
FILE = "promo-picks.json"
BEATS_FILE = "music-beats.json"
FIRST, LAST = 0.06, 0.75  # without media segments: clear of the opening titles, and never the last quarter (the ending, the credits)
SKIP_SEGMENTS = ("Intro", "Outro", "Recap", "Preview", "Commercial")
STEP = 1.0  # seconds in each level reading
SPEECH_BAND = "highpass=f=300,lowpass=f=3400"
QUIET_DB = -50.0  # below this the speech band is silence
SPEECH_DB = 8.0  # this far over the programme's median level counts as speech or action
SCENE = 0.3
BLACK = "blackdetect=d=0:pix_th=0.12:pic_th=0.92"
CLIP = 6.0  # seconds a candidate moment is scored over
_lock = threading.Lock()


# The two passes ---------------------------------------------------------------------------------------------------------------
def sound_args(src, head=()):
    """The sound pass: the speech band's level for each STEP seconds, 8 kHz mono, nothing decoded but the sound."""
    n = int(8000 * STEP)
    return (["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-threads", "1", "-filter_threads", "1"] + list(head)
            + ["-i", src, "-map", "0:a:0", "-vn", "-sn", "-dn", "-af",
               f"aformat=channel_layouts=mono,aresample=8000,{SPEECH_BAND},asetnsamples=n={n}:p=0,astats=metadata=1:reset=1:measure_overall=RMS_level:measure_perchannel=none,"
               "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"])


def picture_args(src, head=()):
    """The picture pass: key frames only, small, for black pictures and scene changes."""
    return (["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-threads", "1", "-filter_threads", "1"] + breaks.SCENE_ARGS
            + list(head) + ["-i", src, "-an", "-sn", "-dn", "-vf", f"scale=160:-2,{BLACK},select=gt(scene\\,{SCENE}),showinfo", "-f", "null", "-"])


def levels(text):
    """The level in dB for each STEP seconds, from the sound pass (-inf and nan read as silence)."""
    out = []
    for m in re.finditer(r"lavfi\.astats\.Overall\.RMS_level=(\S+)", text):
        try:
            v = float(m.group(1))
        except ValueError:
            v = -120.0
        out.append(v if v == v and v > -120 else -120.0)
    return out


def blacks(text):
    """(start, end) of each black stretch the key frames show."""
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", text)]


def segments(jf_url, jf_key, item_id):
    """Jellyfin's media segments to keep clear of (titles, credits, recaps, previews, adverts): [(start, end)], [] if none."""
    req = urllib.request.Request(f"{jf_url.rstrip('/')}/MediaSegments/{item_id}",
                                 headers={"Authorization": f'MediaBrowser Token="{jf_key}"', "X-Emby-Token": jf_key})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # nosec B310 - the address is the Jellyfin address the owner saved
            items = json.load(r).get("Items") or []
    except (urllib.error.URLError, OSError, ValueError):
        return []
    return [(float(x.get("StartTicks") or 0) / 1e7, float(x.get("EndTicks") or 0) / 1e7) for x in items if str(x.get("Type")) in SKIP_SEGMENTS]


# The choice ----------------------------------------------------------------------------------------------------------------------
def median(xs):
    s = sorted(xs)
    return s[len(s) // 2] if s else -120.0


def allowed(length, avoid=()):
    """The part of the programme clips may come from: from FIRST to LAST, and never inside a segment to avoid. An intro segment
    that ends after FIRST moves the start on; an outro or credits segment that starts before LAST brings the end in."""
    lo, hi = FIRST * length, LAST * length
    for a, b in avoid:
        if a < 0.3 * length and b > lo:
            lo = min(b + 5, hi)
        if a > 0.5 * length and a < hi:
            hi = a - 5
    return lo, max(lo, hi)


def candidates(lv, cuts, black, length, avoid=()):
    """Up to KEEP moments a promo may show: [[seconds, score, speech share], ...], best first. A moment starts just after a
    scene change (or every 12 seconds where there is none), and is scored over the next CLIP seconds: speech or action counts
    for it, scene changes (movement) a little, and any black picture, silence or avoided segment rules it out."""
    lo, hi = allowed(length, avoid)
    if not lv or hi - lo < CLIP:
        return []
    mid = median([v for v in lv if v > QUIET_DB] or [-120.0])
    starts = sorted({round(c + 0.3, 1) for c in cuts if lo <= c + 0.3 <= hi - CLIP})
    if len(starts) < 8:  # few or no scene changes found: every 12 seconds as well
        t = lo
        while t <= hi - CLIP:
            starts.append(round(t, 1))
            t += 12.0
        starts = sorted(set(starts))
    out = []
    for t in starts:
        if any(a - 1 <= t + CLIP and t <= b + 1 for a, b in black) or any(a <= t + CLIP and t <= b for a, b in avoid):
            continue
        i0, i1 = int(t / STEP), int((t + CLIP) / STEP)
        win = lv[i0:i1]
        if len(win) < max(1, int(CLIP / STEP) - 1):
            continue
        quiet = sum(1 for v in win if v <= QUIET_DB) / len(win)
        if quiet > 0.4:
            continue
        speech = sum(1 for v in win if v >= mid + SPEECH_DB - 6) / len(win)  # loud in the speech band: words, or action
        moves = sum(1 for c in cuts if t < c < t + CLIP)
        score = round(1.0 * speech + 0.15 * min(moves, 3) - 0.8 * quiet, 3)
        out.append([round(t, 1), score, round(speech, 2)])
    out.sort(key=lambda x: -x[1])
    return out[:KEEP]


def pick(cands, n, length, seed=0):
    """n moments for one promo, in the order they happen: the programme's allowed part is cut into n equal stretches and the best
    moment in each is taken (the seed chooses between the two best, so two promos for one programme seldom match). A stretch with
    no candidate borrows the next best one not too near another. [] when there are fewer candidates than clips."""
    if len(cands) < n or n <= 0:
        return []
    ts = [c[0] for c in cands]
    lo, hi = min(ts), max(ts) + 1
    step = (hi - lo) / n
    chosen = []
    for i in range(n):
        a, b = lo + i * step, lo + (i + 1) * step
        here = sorted((c for c in cands if a <= c[0] < b and all(abs(c[0] - x[0]) > CLIP for x in chosen)), key=lambda c: -c[1])
        if not here:
            here = sorted((c for c in cands if all(abs(c[0] - x[0]) > CLIP for x in chosen)), key=lambda c: -c[1])
        if not here:
            return []
        k = 1 if len(here) > 1 and (seed >> i) & 1 and here[0][1] - here[1][1] < 0.2 else 0
        chosen.append(here[k])
    return sorted(chosen, key=lambda c: c[0])


def voice_first(chosen, voice_end, lead, each):
    """The clips with the quietest put first, so the voice over speaks over them: as many as the voice covers. Returns the clips
    in playing order and whether any clip under the voice has speech (then its sound is held right down while the voice speaks)."""
    if not chosen or voice_end <= 0:
        return chosen, False
    under = max(0, min(len(chosen), math.ceil((voice_end - lead) / each - 1e-6))) if voice_end > lead else 0
    if under == 0:
        return chosen, False
    quiet = sorted(chosen, key=lambda c: c[2])[:under]
    rest = [c for c in chosen if c not in quiet]
    order = sorted(quiet, key=lambda c: c[0]) + rest
    return order, any(c[2] > 0.3 for c in quiet)


# The music's beat ----------------------------------------------------------------------------------------------------------------
def envelope_args(path, seconds=30):
    """The music's loudness each 50 ms over its first `seconds`: enough to hear its beat."""
    return ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-threads", "1", "-t", str(seconds), "-i", path, "-vn",
            "-af", "aformat=channel_layouts=mono,aresample=8000,asetnsamples=n=400:p=0,astats=metadata=1:reset=1:measure_overall=RMS_level:measure_perchannel=none,"
            "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"]


def beat_of(env, hop=0.05):
    """The beat in seconds from a loudness envelope (dB each `hop` seconds), by autocorrelation of its rises, between 60 and 180
    beats a minute; None when there is no clear beat (a drone, a pad)."""
    if len(env) < 100:
        return None
    lin = [10 ** (v / 20) if v > -120 else 0.0 for v in env]
    rise = [max(0.0, b - a) for a, b in zip(lin, lin[1:])]
    m = sum(rise) / len(rise)
    x = [r - m for r in rise]
    energy = sum(v * v for v in x) or 1e-9
    best, lag_best = 0.0, None
    for lag in range(int(round(60 / 180 / hop)), int(round(60 / 60 / hop)) + 1):
        c = sum(x[i] * x[i + lag] for i in range(len(x) - lag)) / energy
        if c > best:
            best, lag_best = c, lag
    return round(lag_best * hop, 3) if lag_best and best > 0.12 else None


def fit(seconds, n, beat=None, lead=1.0):
    """The lead-in and each clip's length for a promo of `seconds` with n clips: with a beat, the lead-in is the whole beats
    nearest to `lead` and each clip a whole number of bars (4 beats), or beats when a bar is too long, so every cut is on the
    beat; without one, as before 0.22 (an even share). The time left at the end is the background and the music's fade."""
    room = seconds - 2 * lead
    if not beat or beat <= 0:
        return lead, room / n
    lead_b = max(1, round(lead / beat)) * beat
    room = seconds - lead_b - max(lead, 1.0)
    bar = 4 * beat
    k = int(room / n // bar)
    each = k * bar if k >= 1 and k * bar >= 2.5 else max(1, int(room / n // beat)) * beat
    return round(lead_b, 3), round(each, 3)


# Kept results --------------------------------------------------------------------------------------------------------------------
class Store:
    """{key: {"t": time, "c": candidates or "b": beat}} in one small JSON file in the plug-in's folder, the oldest going first."""

    def __init__(self, path, most=MOST_PROGRAMMES):
        self.path, self.most = path, most

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                got = json.load(f)
            return got if isinstance(got, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, key):
        return self._load().get(str(key))

    def put(self, key, value, now=None):
        with _lock:
            doc = self._load()
            doc[str(key)] = {**value, "t": int(now or time.time())}
            if len(doc) > self.most:
                for k in sorted(doc, key=lambda k: doc[k].get("t", 0))[: len(doc) - self.most]:
                    doc.pop(k, None)
            tmp = self.path + ".part"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(doc, f, separators=(",", ":"))
            os.replace(tmp, self.path)


def look(jf_url, jf_key, entry, limit=1800):
    """Both passes for one programme, as candidates. Lowest priority, one thread, stopped at once by breaks.stop()."""
    length = float(entry.get("dur") or 0)
    src, head = breaks.source(jf_url, entry["id"]), breaks.headers(jf_key)
    lv = levels(breaks._run(sound_args(src, head), limit))
    text = breaks._run(picture_args(src, head), limit)
    cuts = sorted({round(t, 1) for t in breaks.scenes(text)})
    return candidates(lv, cuts, blacks(text), length, segments(jf_url, jf_key, entry["id"]))


def music_beat(store, path, limit=120):
    """The beat of a music file, found once and kept by its path, size and time; None when it has none."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = f"beat:{path}:{st.st_size}:{int(st.st_mtime)}"
    got = store.get(key)
    if got is not None:
        return got.get("b")
    b = beat_of(levels(breaks._run(envelope_args(path), limit)), 0.05)
    store.put(key, {"b": b})
    return b
