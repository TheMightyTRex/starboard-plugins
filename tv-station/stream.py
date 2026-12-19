"""The stream: nothing plays until someone chooses a channel. The first viewer starts one FFmpeg for that channel, at
the point the schedule says (part way through a programme when that is what is on); everyone else watching that
channel shares the same stream; it stops shortly after the last viewer leaves.

Each piece of the schedule (a programme, an ident, a trailer, a card) is one FFmpeg run, writing MPEG-TS at real
time; their timestamps carry on from one to the next, so the player sees one stream.
"""
import os
import re
import queue
import shutil
import subprocess
import threading
import time

import animate
import dog
import library
import overlays
import playback
import played
import sting
import tv_words as words
from guide import episode_words, is_new

CHUNK = 188 * 348  # whole MPEG-TS packets, about 64 KB
VIEWER_QUEUE = 96  # chunks held for a slow viewer (about 6 MB) before it is let go
FPS = 25
SIZES = {"720": (1280, 720, 3000), "1080": (1920, 1080, 6000)}  # width, height, video kilobits a second
FAIL_PAUSE = 20  # a piece that fails is replaced by a slate for at most this long, then the next piece is tried
AHEAD = 8  # the stream may run this many seconds ahead of the clock (FFmpeg's first burst); never more
SHORTEST = 0.4  # what is left of a piece shorter than this is passed over, not started


def jellyfin_input(base, key, item_id):
    return ["-headers", f'Authorization: MediaBrowser Token="{key}"\r\n', "-i",
            f"{base.rstrip('/')}/Videos/{item_id}/stream?static=true"]


def output_args(W, H, kbps, ts_offset, duration, copy=False):
    if copy:
        video = ["-c:v", "copy"]
    else:
        video = ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", str(FPS * 2),
                 "-keyint_min", str(FPS), "-sc_threshold", "0", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.2)}k",
                 "-bufsize", f"{kbps * 2}k", "-threads", "3"]
    return video + ["-c:a", "aac", "-b:a", "160k", "-ac", "2", "-ar", "48000", "-t", f"{max(0.5, duration):.3f}",
                    "-output_ts_offset", f"{ts_offset:.3f}", "-f", "mpegts", "-pat_period", "0.5", "-mpegts_flags", "+resend_headers",
                    "pipe:1"]


PREVIEW_INTO = 1.5  # seconds into a card's background video that a preview frame is taken (0.3.1)


def sound_map(item, lang="en"):
    """The -map for a programme's or clip's sound: its default track among the file's own sound tracks (0:a:N, 0.5.4),
    or the first in the station's language when the file has one (0.6.0, library.sound_for).
    A line-up read before 0.5.4 has only Jellyfin's Index ("audio"), which counts external subtitle files and so can
    name a subtitle stream; it gets the first sound track until the line-up is read again."""
    n = library.sound_for(item, lang)
    return f"0:a:{int(n)}" if isinstance(n, int) and n >= 0 else "0:a:0"


def _pack_input(path, still, pace, most, into=0.0):
    """A pack's background, looped, and never longer than the piece: no input here is ever endless. into: seconds to
    start in, for a preview frame of a background that opens with a movement, such as bands sweeping off (0.3.1)."""
    if still:
        return pace + ["-loop", "1", "-framerate", str(FPS), "-t", f"{most:.3f}", "-i", path]
    seek = ["-ss", f"{into:.3f}"] if into > 0 else []
    return pace + ["-stream_loop", "-1", *seek, "-t", f"{most:.3f}", "-i", path]


def _transition_input(tr, start, pace):
    """A transition's input: decoded with libvpx when it is VP9, which is what keeps its transparency."""
    dec = ["-c:v", "libvpx-vp9"] if tr.get("codec") == "vp9" else []
    return pace + (["-ss", f"{start:.3f}"] if start > 0 else []) + dec + ["-i", tr["file"]]


def piece_command(piece, now, ctx):
    """The FFmpeg command for what is left of one piece at `now`.

    A holding piece has "holding": {"file", "still", "words", "has_audio"} and "airing", the next programme.
    ctx: {"W", "H", "kbps", "opts", "names", "logo", "jf_url", "jf_key", "ts_offset", "texts", "clip_path", "art",
          "colour", "next_words", "start_words", "layout", "trans_in", "trans_out", "lang", "localise"}
    lang:      the station's language for the words drawn (0.6.0), else English
    localise:  gives a programme its title and description in that language where one is kept (titles.py, 0.6.0)
    layout:    a broadcast pack's Coming up next layout, with "file" its background, for cards
    trans_in:  a pack's transition, {"file", "dur", "codec"}: its second half plays over the start of this piece
    trans_out: the same, its first half over the end; the piece then has "tail_from", where its last half starts
    stand_in:  in place of a programme from Jellyfin, these input arguments (an animation's preview)
    to_file:   an MP4 file to write, as fast as it can, in place of the stream (an animation's preview)
    """
    W, H = ctx["W"], ctx["H"]
    lang = ctx.get("lang") or "en"
    localise = ctx.get("localise") or (lambda e: e)
    still = bool(ctx.get("still"))
    opts = dog.still(ctx["opts"]) if still else ctx["opts"]  # a still frame shows each thing where it rests
    to_file = ctx.get("to_file")
    into = max(0.0, now - piece["start"])
    left = piece["end"] - now
    kind = piece["kind"]
    # Two decoder threads for each input: FFmpeg left to choose starts one for each processor it can find, and the
    # container has a limit on threads (a programme, a background, a picture and a transition at once).
    pace = ([] if still or to_file else ["-re", "-readrate_initial_burst", "2"]) + ["-threads", "2"]
    # Few threads: Starboard's containers have a limit on processes and threads, and the plug-in has 2 cores.
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-filter_threads", "2", "-filter_complex_threads", "2"]
    audio_from = None
    audio_gain = 0.0
    programme = None
    sub = None
    rel = 0.0
    layout = ctx.get("layout") if kind == "card" else None
    # A drawn design for the whole picture (phase 7): the trailer card, the waiting screen, a short title clip or a break bumper.
    design = full_design(piece, opts, kind, into, left)
    if design:
        layout = None
    most = max(0.5, left) + 1.0  # every looped or made-up input stops a second after the piece
    if kind == "programme":
        e = localise(piece["airing"]["entry"])
        rel = float(piece.get("offset") or 0) + into  # a part after a break inside the programme starts part way in (0.4.0)
        if ctx.get("stand_in"):
            args += pace + ctx["stand_in"]
        else:
            args += pace + ["-ss", f"{rel:.3f}"] + jellyfin_input(ctx["jf_url"], ctx["jf_key"], e["id"])
        track, sub, _ = playback.pick(e, ctx.get("tracks"), lang)  # the channel's sound and subtitle rules (1.0.1)
        if e.get("has_audio", True):
            audio_from = f"0:a:{track}" if track is not None else sound_map(e, lang)
        label = ""
        if opts["label"] == "live":
            label = words.word("live", lang)
        elif opts["label"] == "new_repeat":
            label = words.word("new" if is_new(e, piece["start"]) else "repeat", lang)
        programme = {"title": e.get("title") or "", "episode": episode_words(e, lang), "channel": ctx["names"]["channel"], "lang": lang,
                     "next": ctx.get("next"), "later": ctx.get("later"), "duration": float(piece.get("length") or piece["airing"]["content_end"] - piece["start"]), "label": label,
                     "start_words": ctx.get("start_words") or f"{e.get('title')}" + (words.sep(lang) + episode_words(e, lang) if episode_words(e, lang) else ""),
                     "next_words": ctx.get("next_words")}
    elif kind == "clip":
        c = piece["clip"]
        src = c["src"]
        seek = ["-ss", f"{into:.3f}"] if into > 0.05 or still else []
        if design:  # drawn on a flat colour: no file, no sound
            args += pace + ["-f", "lavfi", "-t", f"{most:.3f}", "-i", f"color=c=0x{overlays.BASE_KIT['back'][0][1:]}:s={W}x{H}:r={FPS}"]
            if (opts.get("looks") or {}).get(design["area"], {}).get("sound") and not still:  # Play a short sound (sting.py)
                args += (["-re"] if not to_file else []) + ["-f", "lavfi", "-t", f"{most:.3f}", "-i", sting.source(design["recipe"]["id"], piece["end"] - piece["start"])]
                audio_from = "1:a"
        elif src.startswith("jf:"):
            args += pace + seek + jellyfin_input(ctx["jf_url"], ctx["jf_key"], src[3:])
        else:
            args += pace + seek + ["-i", ctx["clip_path"](src)]
        if c.get("sound") and os.path.isfile(c["sound"]) and not still:
            # 0.20.0: a part of a track chosen for this clip (trim.py), as long as the clip, in place of the sound inside the clip
            args += pace + (["-ss", f"{into:.3f}"] if into > 0.05 else []) + ["-i", c["sound"]]
            audio_from = "1:a:0"
            audio_gain = 0.0
        elif c.get("has_audio", True):
            audio_from = sound_map(c, lang)
            audio_gain = float(c.get("gain") or 0)
    elif kind == "holding":
        h = piece["holding"]
        args += _pack_input(h["file"], h.get("still"), pace, most)
        if h.get("has_audio") and not h.get("still"):
            audio_from = "0:a:0"
            audio_gain = float(h.get("gain") or 0)
    elif layout:
        args += _pack_input(layout["file"], layout.get("still"), pace, most, into=PREVIEW_INTO if still else 0.0)
    elif kind == "card" and ctx.get("art"):
        args += pace + ["-loop", "1", "-framerate", str(FPS), "-t", f"{most:.3f}", "-headers", f'Authorization: MediaBrowser Token="{ctx["jf_key"]}"\r\n',
                        "-i", ctx["art"]]
    else:
        args += pace + ["-f", "lavfi", "-t", f"{most:.3f}", "-i", f"color=c=0x14202e:s={W}x{H}:r={FPS}"]
    n_inputs = 2 if audio_from in ("1:a:0", "1:a") else 1
    if audio_from is None:
        args += ([] if still or to_file else ["-re"]) + ["-f", "lavfi", "-t", f"{most:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        audio_from = f"{n_inputs}:a"
        n_inputs += 1
    trans_in, trans_out = ctx.get("trans_in"), ctx.get("trans_out")
    if copies(piece, ctx):
        args += ["-map", "0:v:0", "-map", audio_from]
        return args + output_args(W, H, ctx["kbps"], ctx["ts_offset"], left, copy=True)
    pre = []
    layers = []  # animated things (0.3.0), each laid over the picture in turn
    # The card's words, and the holding slide's, animate on as the piece starts and off by its end.
    whole = (animate.fit(animate.spec(opts, "cards" if kind == "card" else "holding"), -into, left)
             if kind in ("card", "holding") and not design else None)
    if layout:
        base = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FPS},format=yuv420p"
        sx, sy = W / 1920, H / 1080
        x0, y0, x1, y1 = layout["clip"]
        cw, ch = int((x1 - x0) * sx) // 2 * 2, int((y1 - y0) * sy) // 2 * 2
        group = animate.canvas(W, H)
        if ctx.get("art"):
            args += pace + ["-loop", "1", "-framerate", str(FPS), "-t", f"{most:.3f}", "-headers",
                            f'Authorization: MediaBrowser Token="{ctx["jf_key"]}"\r\n', "-i", ctx["art"]]
            if whole:  # the programme's picture moves with the words while they move, and rests on the background between
                moves = len(animate.windows(whole))
                pre.append(f"[{n_inputs}:v]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},setsar=1,format=yuva420p,"
                           f"split={moves + 1}[artr]" + "".join(f"[art0_{j}]" for j in range(moves)))
                group += f"[cv@J@];[cv@J@][art@J@]overlay=x={int(x0 * sx)}:y={int(y0 * sy)}:eof_action=repeat:format=auto"
                base += (f"[bgc];[bgc][artr]overlay=x={int(x0 * sx)}:y={int(y0 * sy)}:eof_action=repeat:format=auto"
                         f":enable='{animate.at_rest(whole)}'")
            else:
                pre.append(f"[{n_inputs}:v]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},setsar=1,format=yuv420p[art]")
                base += f"[bgc];[bgc][art]overlay=x={int(x0 * sx)}:y={int(y0 * sy)}:eof_action=repeat"
            n_inputs += 1
        a = localise(piece["airing"]["entry"])
        said = {"Heading": words.heading(piece.get("card"), ctx["names"]["channel"], lang),
                "Title": a.get("title") or "Programme", "Episode": episode_words(a, lang), "Day and time": dog.when_words(piece["airing"]["start"], now, lang),
                "Synopsis": a.get("plot") or "", "Channel name": ctx["names"]["channel"]}
        chain = []
        for name, style in (layout.get("fields") or {}).items():
            if said.get(name):
                chain += dog.box_text(ctx["texts"], said[name], style, sx, sy)
        if whole:
            layers.append({"src": group, "draw": chain, "rest": chain, "static": True, "f": whole, "x": 0, "y": 0, "w": W, "h": H})
            chain = []
    elif kind == "card":
        base = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},format=yuv420p"
        a = localise(piece["airing"]["entry"])
        card = {"kicker": words.heading(piece.get("card"), ctx["names"]["channel"], lang),
                "title": a.get("title") or "Programme", "episode": episode_words(a, lang), "when": dog.when_words(piece["airing"]["start"], now, lang),
                "plot": a.get("plot") or "", "footer": f"{ctx['names']['station']}  ·  {ctx['names']['channel']}"}
        chain = [] if design else dog.card_chain(W, H, ctx["texts"], card, ctx.get("colour") or "0x1f5f99", layers, whole)
        if design:
            design["words"] = {"heading": card["kicker"], "title": card["title"], "episode": card["episode"], "when": card["when"], "name": ctx["names"]["channel"]}
    elif kind == "holding":
        # A holding slide (0.2.0): the picture or short video looped until the next programme, with Back soon or a
        # countdown to it, worked out from what is left of the piece, so it reaches 0:00 as the programme starts.
        base = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"setsar=1,fps={FPS},format=yuv420p")
        nxt = localise((piece.get("airing") or {}).get("entry") or {})
        title = (nxt.get("title") or "") + (words.sep(lang) + episode_words(nxt, lang) if episode_words(nxt, lang) else "")
        # 0.8.0: a break grid's holding countdown counts to the programme's start (piece["until"]) even when a promo or an
        # ident plays after it, so the clock runs through them; with no "until" it reaches 0:00 as the piece ends.
        chain = [] if design else dog.holding_chain(W, H, ctx["texts"], piece["holding"].get("words") or "countdown", title,
                                                    max(0.0, piece.get("until", piece["end"]) - now), layers, whole, lang=lang)
        if design:
            mode = piece["holding"].get("words") or "countdown"
            design["words"] = {"countdown": (dog.countdown_text(max(0.0, piece.get("until", piece["end"]) - now), lang) if mode == "countdown"
                                             else words.word("back_soon", lang) if mode == "back_soon" else ""),
                               "next": title, "name": ctx["names"]["channel"]}
    elif kind == "slate":
        base = "setsar=1,format=yuv420p"
        chain = dog.slate_chain(W, H, ctx["texts"], f"{ctx['names']['station']}  ·  {ctx['names']['channel']}")
    else:
        # An HDR programme (1.0.1) is tone mapped to normal colour after it is made smaller, so the work is on the output size.
        hdr = (piece["airing"]["entry"].get("hdr") if kind == "programme" else "") or ""
        base = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"setsar=1,fps={FPS}," + (tone_map(hdr) + "," if hdr in TONE_FROM else "") + "format=yuv420p")
        chain = []
    src_v = "[0:v]"
    if sub and not still:  # the programme's subtitles, burned in under everything drawn (1.0.1): only here, where it converts
        if ctx.get("sub_file"):
            base += "," + playback.subs_filter(ctx["sub_file"], rel, dog.FONT)
        elif not sub.get("text") and sub.get("n") is not None:
            pre.append(f"[0:v]{base}[pvb];[0:s:{int(sub['n'])}]scale={W}:{H}:force_original_aspect_ratio=decrease,format=yuva420p[pvs];"
                       f"[pvb][pvs]overlay=(W-w)/2:(H-h)/2:eof_action=pass:format=auto[pv]")
            src_v, base = "[pv]", "null"
    extra, logo_f = dog.overlay_chain(opts, W, H, kind, ctx["texts"], ctx["names"], logo=ctx.get("logo"), rel=rel, programme=programme,
                                      layers=layers)
    chain = chain + extra
    for ly in layers:
        if not ly.get("logo"):
            chain += [r + f":enable='{animate.at_rest(ly['f'])}'" for r in ly.get("rest") or []]
    graph = ";".join(pre + [f"{src_v}{base}" + ("," + ",".join(chain) if chain else "")])
    logo_anim = next((ly["f"] for ly in layers if ly.get("logo")), None)
    if design:
        design.setdefault("words", {"name": ctx["names"]["channel"], "backsoon": words.word("back_soon", lang)})
        layers.append(dog.recipe_layer(opts, design["area"], design["recipe"], -into, left, design["words"]))
    recipes = [ly for ly in layers if ly.get("recipe")]
    drawn = [ly for ly in layers if not ly.get("logo") and not ly.get("recipe")]
    # Designs the stream draws (overlays.py): the programme squeezed first, if one does that, then each layer over the picture.
    # The channel's logo, when a design has a mark, is its own looped input.
    rlogo = None
    if ctx.get("logo") and any(r["area"] != "during_show" or opts.get("kind") == "channel_logo" for r in recipes):
        args += ["-loop", "1", "-t", f"{most:.3f}", "-i", ctx["logo"]]
        rlogo, n_inputs = n_inputs, n_inputs + 1
    accent = "#" + str(ctx.get("colour"))[2:] if re.fullmatch(r"0x[0-9A-Fa-f]{6}", str(ctx.get("colour") or "")) else None
    for j, rl in enumerate(recipes):
        got = overlays.compile(rl["recipe"], W=W, H=H, s0=rl["s0"], s1=rl["s1"], words=rl["words"], k=overlays.kit(accent), texts=ctx["texts"],
                               font=dog.FONT, logo_index=rlogo if (rl["area"] != "during_show" or opts.get("kind") == "channel_logo") else None, tag=f"d{j}", looks=rl["looks"],
                               logo_at=rl.get("logo_at") or "top_right")
        graph += got.pre + "".join(got.stages)
    for k, ly in enumerate(drawn):
        # Each animated thing moves on a layer of its own, only while it moves: the layer is trimmed to each animation,
        # and between them the thing is drawn straight on the picture (its "rest" filters), as with None.
        for j, (a, b) in enumerate(animate.windows(ly["f"])):
            src = ly["src"].replace("@J@", f"{k}_{j}")
            if ly["static"]:  # drawn once, repeated, then only the frames of this animation
                steps = ly["draw"] + [animate.HOLD, animate.trim(a, b)]
            else:  # words that change, such as the clock: drawn only for the frames of this animation
                steps = [animate.trim(a, b)] + ly["draw"]
            steps += animate.layer_filters(ly["f"], ly["w"], ly["h"])
            graph += (f"[a{k}_{j}];{src}" + "".join("," + x for x in steps) + f"[l{k}_{j}];[a{k}_{j}][l{k}_{j}]"
                      + animate.moving_overlay(ly["f"], ly["x"], ly["y"], a, b))
    if logo_f:
        args += ["-loop", "1", "-t", f"{most:.3f}", "-i", ctx["logo"]]
        x, y = dog.logo_position(opts, W, H)
        if logo_anim:
            graph += f"[b];[{n_inputs}:v]{logo_f}[lg];[b][lg]" + animate.overlay(logo_anim, x, y).replace(":format=auto", ":shortest=1:format=auto") + "[v0]"
        else:
            graph += f"[b];[{n_inputs}:v]{logo_f}[lg];[b][lg]overlay=x={x}:y={y}:shortest=1:format=auto[v0]"
        n_inputs += 1
    else:
        graph += "[v0]"
    out = "v0"
    # Transitions: paced like the piece, so their few frames are never held waiting. The cut is at their middle.
    if trans_in and not still and into < trans_in["dur"] / 2:
        args += _transition_input(trans_in, trans_in["dur"] / 2 + into, pace)
        graph += (f";[{n_inputs}:v]scale={W}:{H},setsar=1,fps={FPS},format=yuva420p,setpts=PTS-STARTPTS[ti]"
                  f";[{out}][ti]overlay=eof_action=pass:format=auto[v1]")
        out, n_inputs = "v1", n_inputs + 1
    if trans_out and not still and piece.get("tail_from") is not None:
        half = trans_out["dur"] / 2
        late = max(0.0, now - piece["tail_from"])
        if late < half:
            args += _transition_input(trans_out, late, pace)
            graph += (f";[{n_inputs}:v]scale={W}:{H},setsar=1,fps={FPS},format=yuva420p,trim=duration={half - late:.3f},setpts=PTS-STARTPTS[to]"
                      f";[{out}][to]overlay=eof_action=pass:format=auto[v2]")
            out, n_inputs = "v2", n_inputs + 1
    if still:
        return args + ["-filter_complex", graph, "-map", f"[{out}]", "-frames:v", "1", "-c:v", "png", "-f", "image2", "pipe:1"]
    if to_file:
        return args + ["-filter_complex", graph, "-map", f"[{out}]", "-t", f"{max(0.5, left):.3f}", "-c:v", "libx264", "-preset", "veryfast",
                       "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2", "-movflags", "+faststart", "-an", "-y", to_file]
    args += ["-filter_complex", graph, "-map", f"[{out}]", "-map", audio_from]
    if kind == "programme" and audio_from.startswith("0:a"):
        # Even loudness (1.0.1, issue 346): a programme is levelled to -23 LUFS, as the trailers, clips and music already
        # are, only here, where it converts anyway. One pass, as it plays: loudnorm works at 192 kHz, so it is put back to 48 kHz.
        args += ["-af", LEVEL]
    elif audio_gain:
        args += ["-af", f"volume={audio_gain:+.1f}dB"]
    return args + output_args(W, H, ctx["kbps"], ctx["ts_offset"], left)


# Made stereo first: loudnorm on 5.1 sound reads the surround channels and barely moves (a 5.1 episode stayed at -30.6 LUFS).
LEVEL = "aresample=48000:ochl=stereo,loudnorm=I=-23:TP=-2:LRA=11,aresample=48000"
TONE_FROM = ("smpte2084", "arib-std-b67")
TONE_PEAK = 2.0  # Hable's curve reaches white at 200 nits: closest to FFmpeg's own tonemap on real HDR10 films
TONE_CHROMA = 1.8  # BT.2020 colour read as BT.709 looks washed out; this brings it back near FFmpeg's own result


def _tone_curve(transfer):
    """A lutyuv expression for the 10-bit luma: the HDR signal to light (1.0 is 100 nits), Hable's curve, then BT.709."""
    def hable(x):
        return f"(({x})*(0.15*({x})+0.05)+0.004)/(({x})*(0.15*({x})+0.5)+0.06)-0.0666667"
    top = (TONE_PEAK * (0.15 * TONE_PEAK + 0.05) + 0.004) / (TONE_PEAK * (0.15 * TONE_PEAK + 0.5) + 0.06) - 0.0666667
    e = "clip((val-64)/876,0,1)"
    if transfer == "arib-std-b67":  # HLG: scene light, then a 1000 nit screen (system gamma 1.2, on luma)
        scene = f"if(lte({e},0.5),{e}*{e}/3,(exp(({e}-0.55991073)/0.17883277)+0.28466892)/12)"
        light = f"st(0,10*pow({scene},1.2))"
    else:  # PQ: SMPTE ST 2084
        m1, m2, c1, c2, c3 = 2610 / 16384, 2523 / 4096 * 128, 3424 / 4096, 2413 / 4096 * 32, 2392 / 4096 * 32
        p = f"pow({e},{1 / m2:.8f})"
        light = f"st(0,pow(max({p}-{c1:.8f},0)/({c2:.8f}-{c3:.8f}*{p}),{1 / m1:.8f})*100)"
    mapped = f"st(1,({hable('ld(0)')})/{top:.8f})"
    return f"{light};{mapped};64+876*clip(if(lt(ld(1),0.018),4.5*ld(1),1.099*pow(ld(1),0.45)-0.099),0,1)"


def tone_map(transfer):
    """HDR to normal colour, only for a programme whose picture is HDR and only where the piece converts anyway. One table
    lookup for each pixel (lutyuv) on the 10-bit picture after it is made smaller: the luma through Hable's curve, the colour
    lifted. FFmpeg's exact route (zscale to 32-bit linear light, tonemap, back) ran a 1080p HDR10 film at 0.7 times real
    time on the plug-in's 2 cores, so the stream would stall; this keeps it in real time and looks close to it."""
    k = f"(val-512)*{TONE_CHROMA}+512"
    return f"format=yuv420p10le,lutyuv=y='{_tone_curve(transfer)}':u='{k}':v='{k}',setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def copies(piece, ctx):
    """Whether a piece is copied as it is, with no converting: a programme with nothing drawn on it, when the station
    allows it (copy_plain). Subtitles, tone mapping and levelling are only ever done where a piece converts anyway."""
    return bool(piece.get("kind") == "programme" and ctx.get("copy_ok") and dog.needs_encoding(ctx["opts"]) and not ctx.get("still")
                and not ctx.get("trans_in") and not ctx.get("trans_out") and not ctx.get("to_file"))


FULL_PARTS = {"card": "trailer_card", "holding": "waiting"}


def full_design(piece, opts, kind, into, left):
    """The drawn design of this piece when it has one (a trailer card, a waiting screen, or a short title clip or break bumper made by a
    design): {"recipe", "area"} or None. A design needs its least showing (min_shown) or the plain piece plays, as for the overlays."""
    rec = None
    if kind == "clip":
        src = str((piece.get("clip") or {}).get("src") or "")
        rec = overlays.load().get(src[7:]) if src.startswith("design:") else None
    elif kind in FULL_PARTS:
        rec = dog.design_recipe(opts, FULL_PARTS[kind])
    if not rec or rec["area"] not in overlays.AREAS[3:] or into + left < rec.get("min_shown", overlays.MIN_SHOWN):
        return None
    return {"recipe": rec, "area": rec["area"]}


class Busy(Exception):
    pass


class Hub:
    """One channel being watched: one FFmpeg at a time, its output shared by every viewer."""

    def __init__(self, cid, plan, grace, on_stop, on_piece=None):
        self.cid = cid
        self.on_piece = on_piece  # on_piece(piece, seconds streamed to a viewer) after each piece; (None, 0) as it stops
        self.watched = 0.0
        self.plan = plan  # plan(now) -> (piece, ctx) for what is on now
        self.grace = grace
        self.on_stop = on_stop
        self.viewers = set()
        self.lock = threading.Lock()
        self.alone_since = None
        self.started = time.time()
        self.proc = None
        self.stopping = False
        self.pieces_played = 0
        self.last_error = ""
        self.thread = threading.Thread(target=self._run, name=f"channel-{cid}", daemon=True)
        self.thread.start()

    def join(self):
        q = queue.Queue(VIEWER_QUEUE)
        with self.lock:
            self.viewers.add(q)
            self.alone_since = None
        return q

    def leave(self, q):
        with self.lock:
            self.viewers.discard(q)
            if not self.viewers:
                self.alone_since = time.monotonic()

    def idle_for(self):
        with self.lock:
            return 0.0 if self.viewers or self.alone_since is None else time.monotonic() - self.alone_since

    def stop(self):
        self.stopping = True
        p = self.proc
        if p and p.poll() is None:
            p.kill()

    def _broadcast(self, chunk):
        with self.lock:
            gone = []
            for q in self.viewers:
                try:
                    q.put_nowait(chunk)
                except queue.Full:
                    gone.append(q)
            for q in gone:  # a viewer too slow to keep up is let go, so it cannot hold the others back
                self.viewers.discard(q)
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
            if gone and not self.viewers:
                self.alone_since = time.monotonic()

    def _run(self):
        try:
            cursor = 0.0  # how far through the schedule the stream has been sent, which runs a little ahead of the clock
            while not self.stopping:
                now = time.time()
                if abs(cursor - now) < AHEAD:
                    # Carry on from the end of what was sent: nothing is sent twice (FFmpeg's first burst runs ahead) and
                    # nothing is passed over (a piece that takes a moment to start runs behind). Further out, the clock wins.
                    now = cursor
                piece, ctx, cleanup = self.plan(now, self.started)
                if piece is None:
                    break
                if piece["end"] - now < SHORTEST:
                    cursor = piece["end"]
                    if cleanup:
                        cleanup()
                    if cursor > time.time() + AHEAD:
                        time.sleep(0.2)
                    continue
                argv = piece_command(piece, now, ctx)
                began = time.monotonic()
                ok = self._play(argv)
                if cleanup:
                    cleanup()
                if self.on_piece and piece.get("kind") in ("programme", "clip"):
                    self._tell(piece, played.streamed(piece, now, ok, self.watched))
                self.pieces_played += 1
                cursor = piece["end"] if ok else time.time()
                if self.stopping:
                    break
                if not ok and time.monotonic() - began < 2 and piece["end"] - time.time() > 1:
                    # The piece would not play (a file gone, Jellyfin not answering): a slate instead, then try again.
                    slate = {"kind": "slate", "start": time.time(), "end": min(piece["end"], time.time() + FAIL_PAUSE)}
                    _, ctx2, cleanup2 = self.plan(time.time(), self.started, piece=slate)
                    self._play(piece_command(slate, time.time(), ctx2))
                    if cleanup2:
                        cleanup2()
        finally:
            if self.on_piece:
                self._tell(None, 0.0)
            with self.lock:
                for q in self.viewers:
                    try:
                        q.put_nowait(None)
                    except queue.Full:
                        pass
                self.viewers.clear()
            self.on_stop(self)

    def _tell(self, piece, seconds):
        try:
            self.on_piece(piece, seconds)
        except Exception:  # noqa: BLE001 - the record is never a reason for a channel to stop
            pass

    def _play(self, argv):
        self.watched = 0.0  # seconds of this piece sent while someone was watching
        try:
            self.proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
        except OSError:
            return False
        fd = self.proc.stdout.fileno()
        held = b""
        last = time.monotonic()
        try:
            while not self.stopping:
                got = os.read(fd, CHUNK)
                at = time.monotonic()
                if self.viewers:
                    self.watched += at - last
                last = at
                if not got:
                    break
                held += got
                whole = len(held) - len(held) % 188
                if whole >= CHUNK or (whole and len(got) < CHUNK):
                    self._broadcast(held[:whole])
                    held = held[whole:]
                if self.idle_for() > self.grace:
                    self.stopping = True
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
            err = self.proc.stderr.read(2000) if self.proc.stderr else b""
            rc = self.proc.wait()
            self.proc.stdout.close()
            if self.proc.stderr:
                self.proc.stderr.close()
        if rc not in (0, -9) and err:
            self.last_error = err.decode("utf-8", "replace").strip().splitlines()[-1][:200]
        return rc == 0


class Streams:
    """Every channel being watched, at most `most` at once, and a watcher that stops the ones nobody watches."""

    def __init__(self):
        self.hubs = {}
        self.lock = threading.Lock()
        self._watcher = None

    def get(self, cid, plan, most, grace, on_piece=None):
        with self.lock:
            hub = self.hubs.get(cid)
            if hub and not hub.stopping:
                return hub
            if len([h for h in self.hubs.values() if not h.stopping]) >= most:
                raise Busy(f"{most} channels are playing, the most at once")
            hub = Hub(cid, plan, grace, self._gone, on_piece)
            self.hubs[cid] = hub
            if not self._watcher or not self._watcher.is_alive():
                self._watcher = threading.Thread(target=self._watch, name="watcher", daemon=True)
                self._watcher.start()
            return hub

    def _gone(self, hub):
        with self.lock:
            if self.hubs.get(hub.cid) is hub:
                del self.hubs[hub.cid]

    def _watch(self):
        """Runs only while a channel plays: stops each channel `grace` seconds after its last viewer left."""
        while True:
            time.sleep(5)
            with self.lock:
                hubs = list(self.hubs.values())
            if not hubs:
                return
            for h in hubs:
                if h.idle_for() > h.grace:
                    h.stop()

    def stop_all(self):
        with self.lock:
            hubs = list(self.hubs.values())
        for h in hubs:
            h.stop()
        return len(hubs)

    def playing(self):
        with self.lock:
            return {cid: len(h.viewers) for cid, h in self.hubs.items() if not h.stopping}


def has_ffmpeg():
    return bool(shutil.which("ffmpeg"))
