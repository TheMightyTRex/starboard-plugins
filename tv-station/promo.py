"""Promos: short trailers for programmes coming up, made in quiet hours from the channel's broadcast pack.

Each promo is a background loop (the pack's promo background, or one uploaded on the plug-in's pages, chosen at
random; or, from 0.2.0, the channel's colour when it has neither), a few short clips of the programme playing in its
clip area with the programme's own sound (0.3.0), a music bed chosen at random from the music uploaded on the plug-in's
pages and the pack's promo/music, at about a fifth of its level under the programme's sound, and the words in its fields: Coming soon, the title, the episode, the day and time
from the schedule ("Sunday at 21:00", true all week) and the channel's name. They are made one at a time, by one
FFmpeg at the lowest priority with one thread, and never while anyone is watching. Each channel keeps a set number;
a promo is replaced when it is older than the setting says, and dropped before its programme starts, so they never
pile up. Each is played in the breaks like a clip: on its own channel, and on the others unless that is off.
"""
import os
import secrets
import subprocess
import threading
import time

import dog
import library
import pack
import promopick
import schedule
import tv_words as said_in
from guide import episode_words, is_new

LEAD = 2 * 3600  # never for a programme starting in under 2 hours; dropped then
HORIZON = 6 * 86400  # "Sunday at 21:00" is true for 6 days
FRACTIONS = (0.2, 0.42, 0.64)  # where the clips were taken from before 0.3.0
SPREAD = (0.12, 0.78)  # clips come from this part of a programme, clear of the opening titles and the end credits
SHORTEST, LONGEST = 10, 60  # seconds a promo may be (0.3.0: the setting Promo length; 10 to 30 before)
LEAD_IN = 1.0  # seconds of background and music before the first clip, and after the last
STATION_LOGO_SHARE = 0.12  # the station's logo on a promo: this share of the picture's width (0.5.2)
RAMP = 0.4  # seconds the music takes to fall under the programme's sound, and to rise again
VOICE_AT = 0.6  # audio description (0.7.0): seconds into the promo the voice starts
VOICE_CLEAR = 1.5  # ... and it ends at least this long before the promo does, clear of the closing fade
VOICE_UNDER = 0.3  # the music's and the programme's share of their level while the voice speaks
VOICE_GAIN = 0.0  # dB on the voice before the mix; eSpeak NG's level is steady, -20.5 LUFS measured, a little over the programme's -23
_proc = {"p": None}
_stop = threading.Event()


def group_of(entry):
    return str(entry.get("group") or entry.get("id"))


def design_of(p):
    """Which design a promo is made with (0.5.1): the pack's folder and when it was checked, so a new pack, or the same
    pack uploaded again, is a new design; or "plain" and the channel's colour. None when there is no design."""
    if not p:
        return None
    if p.get("name") == "Plain":
        return f"plain:{(p.get('promo') or {}).get('colour') or ''}"
    return f"{os.path.basename(str(p.get('folder') or ''))}:{int(p.get('checked') or 0)}"


def current(promo_, designs):
    """True when a kept promo was made with its channel's design as it is now. Promos from before 0.5.1 have no design
    and count as current, so an update alone never throws good promos away."""
    made_with = promo_.get("design")
    return made_with is None or made_with == designs.get(promo_.get("cid"))


def plan(channels, existing, keep, replace_days, now):
    """What to remove and what to make. Pure, so it can be tested.

    channels: [{"id", "sched": schedule.Channel, "can": True when its pack has a promo, "design": design_of(its design)}]
    existing: the promos kept, each {"id", "cid", "group", "airs", "made", "design"}; one made with another design
              than its channel's now (its pack changed, 0.5.1) is removed, and made again
    keep:     how many each channel keeps
    Returns (remove, make): promos to remove, and [{"cid", "airing"}] to make, soonest first.
    """
    keep = max(1, int(keep))
    can = {c["id"]: c for c in channels if c.get("can")}
    remove, kept = [], {}
    for p in sorted(existing, key=lambda p: -float(p.get("made") or 0)):
        old = float(p.get("made") or 0) < now - float(replace_days) * 86400
        old = old or not current(p, {c["id"]: c.get("design") for c in channels})
        if p.get("cid") not in can or float(p.get("airs") or 0) < now + LEAD or old:
            remove.append(p)
            continue
        mine = kept.setdefault(p["cid"], [])
        if len(mine) >= keep:  # never more than the setting: the oldest go
            remove.append(p)
        else:
            mine.append(p)
    make = []
    for cid, c in can.items():
        need = keep - len(kept.get(cid, []))
        if need <= 0:
            continue
        have = {p.get("group") for p in kept.get(cid, [])}
        seen, options = set(), []
        for a in c["sched"].airings(now + LEAD, now + HORIZON, limit=400):
            g = group_of(a["entry"])
            if a["start"] < now + LEAD or g in have or g in seen:
                continue
            seen.add(g)
            options.append(a)
        # New episodes first, then the soonest.
        options.sort(key=lambda a: (not is_new(a["entry"], a["start"]), a["start"]))
        make += [{"cid": cid, "airing": a} for a in options[:need]]
    make.sort(key=lambda m: m["airing"]["start"])
    return remove, make


def words(airing, channel_name, lang="en"):
    """The words in a promo's fields, in the station's language (`lang`, 0.6.0)."""
    e = airing["entry"]
    return {"Heading": said_in.word("coming_soon", lang), "Title": e.get("title") or "Programme", "Episode": episode_words(e, lang),
            "Day and time": dog.day_time_words(airing["start"], lang), "Synopsis": (e.get("plot") or "")[:240], "Channel name": channel_name}


def first_sentence(text, most=160):
    """The first sentence of a description, when it is short enough to be said in a promo; else ""."""
    text = " ".join(str(text or "").split())
    for end in (". ", "! ", "? "):
        cut = text.find(end)
        if 0 < cut < most:
            return text[:cut + 1]
    return text if 0 < len(text) <= most and text[-1:] in ".!?" else ""


def spoken(airing, channel_name, lang="en"):
    """What the voice says for a promo (0.7.0), longest first, so the longest that fits its length is used: the words
    on screen in the order they are read (Coming soon, the title, the episode, the day and time, the channel), with
    the first sentence of the programme's description when there is room; then without it; then the title, the day
    and time and the channel alone. The time is given as a voice says it ("21 o'clock", not "21:00")."""
    e = airing["entry"]
    w = words(airing, channel_name, lang)
    when = said_in.day_time_spoken(airing["start"], lang)
    line = lambda *bits: " ".join(b.rstrip(" .") + "." for b in bits if b and b.strip(" ."))  # noqa: E731
    full = line(w["Heading"], w["Title"], w["Episode"], when, channel_name)
    short = line(w["Title"], when, channel_name)
    about = first_sentence(e.get("plot"))
    return ([f"{full} {about}"] if about else []) + [full] + ([short] if short != full else [])


def voice_room(seconds):
    """How many seconds of speech fit in a promo of this length."""
    return max(0.0, float(seconds) - VOICE_AT - VOICE_CLEAR)


def png_size(path):
    """A PNG's width and height from its header, or None: no picture library is needed for it."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return None
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def clip_count(seconds, wanted=None):
    """How many clips a promo shows: the setting when given (2 to 6), else about one for every 5 seconds."""
    if wanted:
        return max(2, min(6, int(wanted)))
    return max(2, min(6, round((seconds - 2 * LEAD_IN) / 5)))


def clip_starts(dur, n, seed=0):
    """Where each clip starts, as seconds into a programme of `dur` seconds: n spread evenly over SPREAD, each moved a
    little either way by the seed, so two promos for one programme seldom show the same moments."""
    rng = schedule.Rng(seed)
    a, b = SPREAD
    step = (b - a) / max(1, n)
    return [dur * (a + step * (i + 0.15 + 0.7 * rng.below(1000) / 1000)) for i in range(n)]


def music_level(level):
    """The setting Music under the programme's sound, as a share of full: 0.05 to 1, 0.2 unless chosen."""
    try:
        v = float(level)
    except (TypeError, ValueError):
        return 0.2
    v = v / 100 if v > 1 else v
    return max(0.05, min(1.0, v)) if v > 0 else 0.2


def duck(level, start, end):
    """A volume expression of t: full before `start`, falling to `level` over RAMP seconds, rising again at `end`."""
    a, b = start - RAMP, end + RAMP
    return f"1-{1 - level:.3f}*clip(min((t-{a:.2f})/{RAMP},({b:.2f}-t)/{RAMP}),0,1)"


def duck_windows(spans, base=1.0):
    """A volume expression of t from several (start, end, level) spans: `base` outside them, each span's level inside it,
    with RAMP seconds to fall and to rise, so the music dips under each clip with speech and comes back up between them."""
    terms = [f"{base - lv:.3f}*clip(min((t-{a - RAMP:.2f})/{RAMP},({b + RAMP:.2f}-t)/{RAMP}),0,1)" for a, b, lv in spans if base - lv > 0.001]
    if not terms:
        return f"{base:.3f}"
    expr = terms[0]
    for x in terms[1:]:
        expr = f"max({expr},{x})"
    return f"{base:.3f}-{expr}"


QUIET_CLIP = 0.55  # the music's share under a clip with little speech (0.22): it carries the promo there
SPEECH_CLIP = 0.3  # a clip counts as having speech above this share of it
HOLD_UNDER_VOICE = 0.0  # the programme's sound under the voice over, over a clip with speech: none, so the two never overlap


def command(p, airing, channel_name, music, W, H, jf_url, jf_key, texts, out, seed=0, seconds=None, background=None,
            level=0.2, clips=None, clip_sound=True, station_logo=None, lang="en", voice=None, candidates=None, beat=None):
    """The FFmpeg command for one promo, written to `out` (an MP4).

    seconds:    the setting Promo length (0.3.0), else the pack's own, else 15; 10 to 60
    background: an uploaded background loop to use in place of the pack's, {"file", "still"} (0.3.0)
    level:      the music's share of full while the programme's sound plays (0.3.0)
    clips:      how many clips, else one for about every 5 seconds
    clip_sound: the programme's sound under its clips (0.3.0); False for a programme with none
    station_logo: a PNG of the station's logo, drawn small in the top right corner (0.5.2, owner, 19 November 2026:
                "I want the T-Rex TV logo to also show somewhere in the promos"), for a channel with a pack of its own
    lang:       the station's language for the words (0.6.0)
    voice:      audio description (0.7.0): {"file", "dur"}, the promo's words spoken (speak.py), mixed into the one
                sound track from VOICE_AT, with the music and the programme's sound held under it while it speaks.
                With a voice, a clip's sound is the programme's own described track when it has one.
    candidates: the moments this programme may show (0.22, DASH-540, promopick.look): [[seconds, score, speech share]]; the best
                spread over it are shown (promopick.pick). Without them, or with too few, the clips are spread evenly as before
    beat:       the music's beat in seconds (promopick.music_beat), so each clip is whole bars and every cut is on the beat
    """
    lay = p["promo"]
    seconds = max(SHORTEST, min(LONGEST, int(seconds or lay.get("seconds") or 15)))
    sx, sy = W / pack.W, H / pack.H
    x0, y0, x1, y1 = lay["clip"]
    cx, cy, cw, ch = int(x0 * sx), int(y0 * sy), int((x1 - x0) * sx) // 2 * 2, int((y1 - y0) * sy) // 2 * 2
    bg = os.path.join(p["folder"], lay["background"]) if lay.get("background") else None
    still = lay.get("still")
    if background and background.get("file"):
        bg, still = background["file"], bool(background.get("still"))
    # One thread everywhere, for each input's decoder and for the encoder: lowest priority, and well inside the
    # container's limit on threads (an FFmpeg left to choose starts a dozen or more for each input).
    one = ["-threads", "1"]
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-filter_threads", "1", "-filter_complex_threads", "1"]
    if bg:
        args += one + (["-loop", "1", "-framerate", str(pack.FPS)] if still else ["-stream_loop", "-1"]) + ["-t", str(seconds), "-i", bg]
    else:  # a plain promo (0.2.0): the channel's colour, drawn by FFmpeg, for a channel with music but no pack promo
        args += ["-f", "lavfi", "-t", str(seconds), "-i", f"color=c={lay.get('colour') or '0x1f5f99'}:s={W}x{H}:r={pack.FPS}"]
    e = airing["entry"]
    dur = float(e.get("dur") or 1800)
    n_clips = clip_count(seconds, clips)
    lead, each = promopick.fit(seconds, n_clips, beat if music else None, LEAD_IN)
    has_voice = bool(voice and voice.get("file") and 0 < float(voice.get("dur") or 0) <= voice_room(seconds))
    chosen = promopick.pick(candidates or [], n_clips, dur, seed)
    speechy_under_voice = False
    if chosen and has_voice:
        chosen, speechy_under_voice = promopick.voice_first(chosen, VOICE_AT + float(voice["dur"]), lead, each)
    starts = [c[0] for c in chosen] if chosen else clip_starts(dur, n_clips, seed)
    speech = [c[2] for c in chosen] if chosen else [1.0] * n_clips
    for start in starts:
        args += one + ["-ss", f"{start:.2f}", "-t", f"{each + 0.5:.2f}", "-headers", f'Authorization: MediaBrowser Token="{jf_key}"\r\n',
                 "-i", f"{jf_url.rstrip('/')}/Videos/{e['id']}/stream?static=true"]
    n = 1 + n_clips
    if music:
        args += ["-stream_loop", "-1", "-t", str(seconds), "-i", music["file"]]
    else:
        args += ["-f", "lavfi", "-t", str(seconds), "-i", "anullsrc=r=48000:cl=stereo"]
    logo_in = None
    if station_logo:
        logo_in = n + 1
        args += ["-loop", "1", "-framerate", str(pack.FPS), "-t", str(seconds), "-i", station_logo]
    voice_in = None
    if has_voice:
        voice_in = n + 1 + (1 if station_logo else 0)
        args += ["-i", voice["file"]]
    parts = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={pack.FPS},format=yuv420p[bg]"]
    for i in range(n_clips):
        parts.append(f"[{i + 1}:v]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},setsar=1,fps={pack.FPS},"
                     f"format=yuv420p,trim=duration={each:.2f},setpts=PTS-STARTPTS[c{i}]")
    parts.append("".join(f"[c{i}]" for i in range(n_clips)) + f"concat=n={n_clips}:v=1:a=0,setpts=PTS-STARTPTS+{lead:.3f}/TB[clips]")
    said = words(airing, channel_name, lang)
    chain = []
    for name, style in (lay.get("fields") or {}).items():
        if said.get(name):
            chain += dog.box_text(texts, said[name], style, sx, sy)
    chain += [f"fade=t=in:st=0:d=0.4", f"fade=t=out:st={seconds - 0.5}:d=0.5"]
    if logo_in is None:
        parts.append(f"[bg][clips]overlay=x={cx}:y={cy}:eof_action=pass," + ",".join(chain) + "[v]")
    else:
        # The station's logo, about an eighth of the width, in the top right corner inside the title safe area, above
        # the clip area; it fades in with the clips and out with the rest.
        # It sits on a dark plate, so it reads over any design (such as a pack's own splash of colour in that corner).
        lw = int(W * STATION_LOGO_SHARE) // 2 * 2
        iw, ih = png_size(station_logo) or (2, 1)
        lh = max(2, round(lw * ih / iw) // 2 * 2)
        pad = max(4, round(lw * 0.06)) // 2 * 2
        pw, ph = lw + 2 * pad, lh + 2 * pad
        lx, ly = W - pw - int(pack.TITLE_SAFE[0] * sx), int(pack.TITLE_SAFE[1] * sy)
        parts.append(f"color=c=0x0e0e14@0.72:s={pw}x{ph}:r={pack.FPS}:d={seconds},format=rgba[pl]")
        parts.append(f"[{logo_in}:v]format=rgba,scale={lw}:{lh}[lg]")
        parts.append(f"[pl][lg]overlay=x={pad}:y={pad}:format=auto:shortest=1,format=rgba,"
                     f"fade=t=in:st={LEAD_IN * 0.6:.2f}:d=0.5:alpha=1[sl]")
        parts.append(f"[bg][clips]overlay=x={cx}:y={cy}:eof_action=pass[b1]")
        parts.append(f"[b1][sl]overlay=x={lx}:y={ly}:format=auto:shortest=1," + ",".join(chain) + "[v]")
    gain = float((music or {}).get("gain") or 0)
    stereo = "aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    voice_end = VOICE_AT + float(voice["dur"]) if voice_in is not None else 0.0
    # The music bed (0.22, DASH-540): under each clip with speech it falls to `level`, under a quiet clip only to QUIET_CLIP, and
    # between clips and before and after them it is at full; under the voice over it falls to VOICE_UNDER; it fades out at the end.
    lvl = music_level(level)
    spans = []
    if clip_sound:
        spans = [(lead + i * each, lead + (i + 1) * each, lvl if speech[i] > SPEECH_CLIP else max(lvl, QUIET_CLIP)) for i in range(n_clips)]
    bed_expr = duck_windows(spans)
    if voice_in is not None:
        bed_expr = f"({bed_expr})*({duck(VOICE_UNDER, VOICE_AT, voice_end)})"
    parts.append(f"[{n}:a]{stereo},volume={gain:+.1f}dB,volume=eval=frame:volume='{bed_expr}'[bed]")
    mix = ["[bed]"]
    if clip_sound:
        # The programme's sound for each clip, faded in and out a little so the joins do not click, brought to -23 LUFS
        # like the music. The sound track in the station's language when the file has one, else its default (0.6.0, library.sound_for).
        track = library.sound_for(e, lang, described=voice_in is not None)
        pick = f":{int(track)}" if isinstance(track, int) and track > 0 else ""
        for i in range(n_clips):
            parts.append(f"[{i + 1}:a{pick}]{stereo},atrim=duration={each:.2f},asetpts=PTS-STARTPTS,"
                         f"afade=t=in:st=0:d=0.12,afade=t=out:st={max(0.0, each - 0.15):.2f}:d=0.15[s{i}]")
        delay = int(lead * 1000)
        prog = "".join(f"[s{i}]" for i in range(n_clips)) + f"concat=n={n_clips}:v=0:a=1,loudnorm=I=-23:TP=-2:LRA=11,aresample=48000,adelay={delay}|{delay},apad"
        if voice_in is not None:
            # Under the voice the programme's sound falls too; over a clip with speech it is held right down, so the voice over never
            # talks over a line of dialogue (the quietest clips are put under the voice first, promopick.voice_first).
            under = HOLD_UNDER_VOICE if speechy_under_voice else VOICE_UNDER
            prog += f",volume=eval=frame:volume='{duck(under, VOICE_AT, voice_end)}'"
        parts.append(prog + "[prog]")
        mix.append("[prog]")
    if voice_in is not None:
        at = int(VOICE_AT * 1000)
        parts.append(f"[{voice_in}:a]{stereo},volume={VOICE_GAIN:+.1f}dB,adelay={at}|{at},apad[voice]")
        mix.append("[voice]")
    # The whole promo levelled to -23 LUFS like the channel (0.22), then the limiter, and the fade in and out.
    tail = f"loudnorm=I=-23:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.95,afade=t=in:st=0:d=0.5,afade=t=out:st={seconds - 1.5}:d=1.5[a]"
    if len(mix) > 1:
        parts.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0,{tail}")
    else:
        parts.append(f"[bed]{tail}")
    args += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", "-t", str(seconds), "-threads", "1",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-g", str(pack.FPS * 2),
             "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-f", "mp4", out]
    return args, seconds


def pick_background(pool, seed):
    """One background loop from the pool, each {"file", "still"}: the same one for the same promo. None is the pack's."""
    return pool[schedule.Rng(seed).below(len(pool))] if pool else None


def pick_music(pool, seed):
    """One music bed from the pool, each {"file", "gain"}: the same one for the same promo."""
    return pool[schedule.Rng(seed).below(len(pool))] if pool else None


def music_pool(pack_music, folder, own, station, use="both"):
    """The music a promo chooses from (0.2.0). pack_music: the pack's beds ({"path", "gain"} in `folder`); own and
    station: music the owner uploaded for the channel and for every channel ({"file", "gain"}, files that exist).
    use: both (the uploaded music and the pack's), mine (uploaded only, the pack's when there is none) or pack (the
    pack's only, the uploaded when the pack has none). A channel's own music comes before the station's."""
    from_pack = [{"file": os.path.join(folder, m["path"]), "gain": float(m.get("gain") or 0)} for m in pack_music or []]
    mine = list(own or []) or list(station or [])
    if use == "pack":
        return from_pack or mine
    if use == "mine":
        return mine or from_pack
    return mine + from_pack


def plain_pack(colour):
    """A promo design with no broadcast pack (0.2.0): the default layout on the channel's colour, its words in white."""
    lay = pack.DEFAULT_LAYOUT["promo"]
    fields = {name: {"box": box, "colour": "#FFFFFF", "lines": pack.LINES.get(name, 1)} for name, box in lay["fields"].items()}
    return {"name": "Plain", "folder": "", "music": [],
            "promo": {"background": None, "clip": lay["clip"], "seconds": lay["seconds"], "fields": fields, "colour": colour or "0x1f5f99"}}


def _nice():
    try:
        os.nice(19)
    except OSError:
        pass


def run(argv, limit=600):
    """Runs one promo's FFmpeg at the lowest priority. False when it failed or was stopped (someone began watching)."""
    _stop.clear()
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, preexec_fn=_nice)
    except OSError:
        return False, "FFmpeg could not start"
    _proc["p"] = proc
    began = time.monotonic()
    try:
        while proc.poll() is None:
            if _stop.wait(0.5) or time.monotonic() - began > limit:
                proc.kill()
                proc.wait()
                return False, "Stopped: someone began watching" if _stop.is_set() else "Took too long"
        err = proc.stderr.read(2000).decode("utf-8", "replace").strip() if proc.stderr else ""
        return proc.returncode == 0, (err.splitlines() or [""])[-1][:200]
    finally:
        _proc["p"] = None
        if proc.stderr:
            proc.stderr.close()


def stop():
    """Stops a promo being made, at once: a channel is about to play."""
    _stop.set()
    p = _proc["p"]
    if p and p.poll() is None:
        p.kill()


def new_id():
    return secrets.token_hex(5)
