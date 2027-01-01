"""The station's schedule, one item at a time. Pure logic: no files, no clock and no sound, so a made-up clock tests it.

next(t) says what plays from second t (seconds since 1970, the station clock): a song, a jingle, the top of the hour, or
a short silence when there is nothing to play. Each item starts exactly where the one before it ended.

- A song is never cut off. When the hour is near, only a song that ends at least MIN_GAP seconds before it is chosen.
- Jingle every N songs, and not sooner than a number of minutes after the last one.
- The top of the hour (when a bed, pips or speech is on) is one item that ends exactly on the hour: a bed that fills
  the gap with a fade in and a fade out, spoken words over it, and the pips over its end. A jingle follows it.
  The sixth pip starts on the hour and lasts PIP_LONG seconds, as a time signal does, so that item ends that much later.
  With End on the hour on, the bed is the track whose length fits the gap best, so it is trimmed as little as possible.
"""
import random

import blocks as blocklib
import shows as showlib

MIN_GAP = 20.0       # seconds the last song must end before the hour, for the top of the hour to fit in
PIP_SHORT, PIP_LONG = 0.1, 0.5
PIP_COUNT = 5        # short pips, one a second, ending a second before the hour
FADE_IN, FADE_OUT = 1.5, 3.0
SPEECH_LEAD = 1.0    # silence before the first spoken words
SPEECH_GAP = 0.6


def next_hour(t, tz_offset=0):
    """The first full hour after t on the station's clock. tz_offset is the station's seconds ahead of UTC."""
    local = t + tz_offset
    return (local // 3600 + 1) * 3600 - tz_offset


NUMBERS = ["twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"]


def time_words(toh, tz_offset=0):
    """What is said at the hour: 'It is nine o'clock.' (British)."""
    hour = int(((toh + tz_offset) // 3600) % 24)
    if hour == 0:
        return "It is midnight."
    if hour == 12:
        return "It is twelve noon."
    return f"It is {NUMBERS[hour % 12]} o'clock."


def song_words(song):
    if not song:
        return ""
    return f"That was {song['title']}" + (f" by {song['artist']}." if song.get("artist") else ".")


ORDER = ("song", "weather", "transport", "time")  # the order they are said in
KEEP_FIRST = ("time", "song", "weather", "transport")  # the order they are kept in when there is not room for all


def layout(lines, room, pips):
    """Places spoken lines {kind, text, len} in a gap of `room` seconds that ends on the hour: each starts SPEECH_LEAD after the
    start or after the one before, and the time ends just before the first pip. When they do not fit, the least needed are left out
    (the transport status, then the weather, then the song name, then the time). Returns (placed lines with "at", left out)."""
    end = room - (PIP_COUNT + 1.0 if pips else 1.0)  # the last spoken word ends here
    kept, used, dropped = [], SPEECH_LEAD, []
    for w in sorted(lines, key=lambda w: KEEP_FIRST.index(w["kind"])):
        if used + w["len"] <= end:
            kept.append(w)
            used += w["len"] + SPEECH_GAP
        else:
            dropped.append(w)
    out, cursor = [], SPEECH_LEAD
    for w in sorted(kept, key=lambda w: ORDER.index(w["kind"])):
        at = (end - w["len"]) if w["kind"] == "time" else cursor
        out.append({**w, "at": round(max(at, cursor), 2)})
        cursor = max(at, cursor) + w["len"] + SPEECH_GAP
    return out, dropped


def estimate(text):
    """Seconds of speech for text when nothing better is known: about 2.6 words a second, plus a moment."""
    return round(len(str(text).split()) / 2.6 + 0.4, 2)


class Planner:
    def __init__(self, cfg, songs, jingles=(), beds=(), pips_file=None, seed=0, tz_offset=0, voice_len=estimate, blocks=(), extras=None):
        """songs, jingles, beds: lists of {"path", "dur", "title", "artist", ...}. pips_file: {"path", "dur"} or None.
        blocks: time blocks and shows, each with its jingle and bed tracks already read (blocks.prepare adds the time they cover)."""
        self.cfg, self.songs, self.jingles, self.beds, self.pips_file = cfg, list(songs), list(jingles), list(beds), pips_file
        self.rng = random.Random(seed)
        self.tz, self.voice_len = tz_offset, voice_len
        self.since_jingle, self.last_jingle_t, self.last_jingle = 0, None, None
        self.jingle_next = False
        self.recent, self.recent_artists, self.last_song = [], [], None
        self.warnings = []
        self.blocks = blocklib.prepare_all(blocks) if blocks else []
        self._shows = {}
        self.extras = extras  # extras(cfg) -> [(kind, text)]: the weather and the transport status, from what is kept
        self.last_id_t, self.queued_song, self.songs_since_coming_up = None, None, 0

    def fork(self):
        """A copy that plans the same items from here on, without changing this one (for 'what plays next')."""
        c = Planner.__new__(Planner)
        c.__dict__.update(self.__dict__)
        c.rng = random.Random()
        c.rng.setstate(self.rng.getstate())
        c.recent, c.recent_artists, c.warnings = list(self.recent), list(self.recent_artists), list(self.warnings)
        return c

    def block(self, t):
        return blocklib.block_at(self.blocks, t, self.tz) if self.blocks else None

    def warn(self, text):
        if text not in self.warnings:
            self.warnings.append(text)

    def show_songs(self, b):
        """The songs a show plays, or None when the block is not a show or too few match (the station's music plays instead)."""
        rules = b.get("rules")
        if not showlib.has_rules(rules):
            return None
        if b["id"] not in self._shows:
            found, _ = showlib.select(self.songs, rules)
            self._shows[b["id"]] = found
            if len(found) < showlib.MIN_MATCHES:
                self.warn(f"The show {b['name']} has only {len(found)} matching songs, so the station's own music plays in its place. It needs at least {showlib.MIN_MATCHES}.")
        found = self._shows[b["id"]]
        return found if len(found) >= showlib.MIN_MATCHES else None

    def song_pool(self, t):
        b = self.block(t)
        return (self.show_songs(b) if b else None) or self.songs

    def jingle_pool(self, t):
        b = self.block(t)
        if b and b.get("jingle_tracks"):
            return b["jingle_tracks"] if b.get("jingle_mode") == "replace" else self.jingles + b["jingle_tracks"]
        return self.jingles

    def bed_pool(self, t):
        b = self.block(t)
        return b["bed_tracks"] if b and b.get("bed_tracks") else self.beds

    def closing_on(self):
        c = self.cfg
        return bool(c.get("bed_to_hour") or c.get("pips") or c.get("speech", "none") != "none")

    def next(self, t):
        toh = next_hour(t, self.tz)
        if self.closing_on() and toh - t < MIN_GAP:
            toh += 3600  # too late for this hour: the next one is the target
        room = toh - t
        if self.jingle_next:
            self.jingle_next = False
            j = self.pick_jingle(t, force=True)
            if j:
                return j
        if self.closing_on():
            cap = float(self.cfg.get("bed_max_seconds", 180)) if self.cfg.get("bed_to_hour") else MIN_GAP
            fit = [s for s in self.song_pool(t) if s["dur"] <= room - MIN_GAP]
            if room <= cap or not fit:
                return self.closing(t, toh)
        else:
            fit = list(self.song_pool(t))
        if self.queued_song:
            song, self.queued_song = self.queued_song, None
            return self.song_item(t, song)
        j = self.pick_jingle(t)
        if j:
            return j
        liner = self.liner(t, room, fit)
        if liner:
            return liner
        song = self.pick_song(fit, t)
        if not song:
            return {"kind": "silence", "start": t, "len": 5.0, "end": t + 5.0}
        return self.song_item(t, song)

    def song_item(self, t, song):
        self.since_jingle += 1
        self.songs_since_coming_up += 1
        self.last_song = song
        return {"kind": "song", "start": t, "len": song["dur"], "end": t + song["dur"], "path": song["path"],
                "title": song["title"], "artist": song.get("artist", "")}

    LINER_ROOM = 15.0  # seconds a spoken announcement may take, kept free before the hour

    def liner(self, t, room, fit):
        """A spoken station ID every so many minutes, or a 'coming up' before the next song every so many songs. Never within two
        minutes of the hour, and the song it names is chosen first so that it is the one that plays."""
        c = self.cfg
        gap = float(c.get("id_every_minutes") or 0) * 60
        if self.closing_on() and room < 120:
            return None
        if gap and (self.last_id_t is None or t - self.last_id_t >= gap):
            self.last_id_t = t
            text = f"You are listening to {c.get('name') or 'your station'}" + (f", {c['slogan']}" if c.get("slogan") else "") + "."
            return self.liner_item(t, "id", text)
        every = int(c.get("coming_up_every") or 0)
        if every and self.songs_since_coming_up >= every:
            ok = [s for s in fit if not self.closing_on() or s["dur"] <= room - MIN_GAP - self.LINER_ROOM]
            song = self.pick_song(ok, t)
            if song:
                self.queued_song, self.songs_since_coming_up = song, 0
                if c.get("public"):  # a public stream names the artist, never the song
                    text = f"Coming up next, music from {song['artist']}." if song.get("artist") else "Coming up next, more music."
                else:
                    text = f"Coming up next, {song['title']}" + (f" by {song['artist']}." if song.get("artist") else ".")
                return self.liner_item(t, "coming_up", text)
        return None

    def liner_item(self, t, kind, text):
        n = self.voice_len(text) + 0.4
        beds = self.bed_pool(t)
        bed = self.rng.choice(beds) if beds else None
        return {"kind": "liner", "what": kind, "start": t, "len": n, "end": t + n, "text": text, "bed": bed and {"path": bed["path"], "dur": bed["dur"]},
                "title": "Announcement", "artist": ""}

    def pick_jingle(self, t, force=False):
        pool = self.jingle_pool(t)
        every, gap = int(self.cfg.get("jingle_every", 0)), float(self.cfg.get("jingle_gap_minutes", 0)) * 60
        if not pool:
            return None
        if not force:
            if every <= 0 or self.since_jingle < every:
                return None
            if self.last_jingle_t is not None and t - self.last_jingle_t < gap:
                return None
        choices = [j for j in pool if j["path"] != self.last_jingle] or pool
        j = self.rng.choice(choices)
        self.since_jingle, self.last_jingle_t, self.last_jingle = 0, t, j["path"]
        return {"kind": "jingle", "start": t, "len": j["dur"], "end": t + j["dur"], "path": j["path"], "title": j.get("title", "Jingle"), "artist": ""}

    def pick_song(self, fit, t=0):
        if not fit:
            return None
        b = self.block(t)
        rules = b.get("rules") if b and self._shows.get(b["id"]) else None
        pool = len(self.song_pool(t))
        keep = min(int(rules["gap_songs"]), pool - 1) if rules else min(len(self.songs) // 2, 40)
        apart_n = int(rules["gap_artists"]) if rules else 3
        recent = set(self.recent[-keep:]) if keep > 0 else set()
        fresh = [s for s in fit if s["path"] not in recent] or fit
        apart = [s for s in fresh if not s.get("artist") or s["artist"] not in self.recent_artists[-apart_n:]] if apart_n else fresh
        s = self.rng.choice(apart or fresh)
        self.recent.append(s["path"])
        self.recent_artists.append(s.get("artist", ""))
        del self.recent[:-200], self.recent_artists[:-20]
        return s

    def pick_bed(self, room, t=0):
        beds = self.bed_pool(t)
        if not self.cfg.get("bed_to_hour") or not beds:
            return None
        if self.cfg.get("end_on_hour"):
            longer = sorted((b for b in beds if b["dur"] >= room), key=lambda b: b["dur"])
            b = longer[0] if longer else max(beds, key=lambda b: b["dur"])  # the closest: the longest, played again to fill
        else:
            b = self.rng.choice(beds)
        return {"path": b["path"], "dur": b["dur"], "title": b.get("title", "Bed"), "trim": b["dur"] > room + 0.05,
                "loop": b["dur"] < room - 0.05, "fade_in": FADE_IN, "fade_out": FADE_OUT}

    def voice(self, room, pips):
        """Spoken lines as {at, len, text, kind}, from what is to be said and how long each takes (an estimate here)."""
        speech = self.cfg.get("speech", "none")
        want = []
        if speech in ("song", "both") and self.last_song:
            want.append({"kind": "song", "text": song_words(self.last_song)})
        if self.extras:
            want += [{"kind": k, "text": text} for k, text in self.extras(self.cfg) if text]
        if speech in ("time", "both"):
            want.append({"kind": "time", "text": time_words(self.toh, self.tz)})
        for w in want:
            w["len"] = self.voice_len(w["text"])
        out, dropped = layout(want, room, pips)
        for w in dropped:
            self.warn(f"Not enough room to say: {w['text']}")
        return out

    def closing(self, t, toh):
        self.toh = toh
        room = toh - t
        pips = bool(self.cfg.get("pips"))
        bed = self.pick_bed(room, t)
        item = {"kind": "hour", "start": t, "toh": toh, "room": room, "bed": bed, "title": "Top of the hour", "artist": ""}
        item["voice"] = self.voice(room, pips)
        item["pips"] = None
        tail = 0.0
        if pips:
            if self.pips_file:
                n = self.pips_file["dur"]
                item["pips"] = {"file": self.pips_file["path"], "at": round(max(0.0, room - n), 3), "len": n}
                tail = 0.0
            else:
                item["pips"] = {"file": None, "at": room - PIP_COUNT,
                                "beeps": [{"at": room - PIP_COUNT + i, "len": PIP_SHORT} for i in range(PIP_COUNT)] + [{"at": room, "len": PIP_LONG}]}
                tail = PIP_LONG
        item["len"] = room + tail
        item["end"] = t + room + tail
        self.last_song_for_voice = self.last_song
        self.jingle_next = bool(self.jingle_pool(t + room))
        self.since_jingle = 0
        return item
