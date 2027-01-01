"""Makes the top of the hour as one sound file that ends exactly where the planner said, and the station's own pips.

The pips are made here, from a sine wave at 1000 Hz: five short ones a second apart and a long one on the hour. Nothing
is copied from a recording of a time signal. Everything else is FFmpeg's work: the bed is trimmed or played again to fill the
gap, fades in and out, goes quieter under each spoken line, and the pips go over its end."""
import math
import os
import struct
import subprocess
import wave

import planner

RATE = 44100
PIP_HZ = 1000
PIP_LEVEL = 0.5
DUCK = 0.35  # the bed's volume under a spoken line
MARGIN = 0.3  # seconds of the bed's volume change before and after a line


def pips_clip(path, beeps=None):
    """Writes the generated pips (mono, 16 bit) starting at the first short pip. beeps: [{"at", "len"}] from that moment."""
    beeps = beeps or [{"at": float(i), "len": planner.PIP_SHORT} for i in range(planner.PIP_COUNT)] + [{"at": float(planner.PIP_COUNT), "len": planner.PIP_LONG}]
    total = beeps[-1]["at"] + beeps[-1]["len"]
    n = int(RATE * total)
    data = [0] * n
    ramp = int(RATE * 0.005)
    for b in beeps:
        s, k = int(round(b["at"] * RATE)), int(round(b["len"] * RATE))
        for i in range(k):
            edge = min(1.0, i / ramp, (k - 1 - i) / ramp) if ramp else 1.0
            data[s + i] = int(32767 * PIP_LEVEL * edge * math.sin(2 * math.pi * PIP_HZ * i / RATE))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{n}h", *data))
    return path


def duck_expr(voice):
    """A volume factor for the bed that drops under each spoken line, as an FFmpeg expression of time t."""
    if not voice:
        return None
    parts = [f"between(t,{v['at'] - MARGIN:.3f},{v['at'] + v['len'] + MARGIN:.3f})" for v in voice]
    return f"if(gt({'+'.join(parts)},0),{DUCK},1)"


def hour_command(item, out, voice_files, pips_path):
    """The FFmpeg command that renders an hour item. voice_files: a WAV path for each line of item["voice"]."""
    room, total = item["room"], item["len"]
    cmd, chains, mix, n = ["ffmpeg", "-nostdin", "-y", "-v", "error"], [], [], 0
    bed = item.get("bed")
    if bed:
        if bed["loop"]:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", bed["path"]]
        fo = max(0.0, room - planner.FADE_OUT)
        chain = f"[{n}:a]aformat=sample_rates={RATE}:channel_layouts=stereo,atrim=0:{room:.3f},asetpts=PTS-STARTPTS"
        chain += f",afade=t=in:st=0:d={bed['fade_in']},afade=t=out:st={fo:.3f}:d={min(planner.FADE_OUT, room):.3f}"
        d = duck_expr(item["voice"])
        chain += f",volume='{d}':eval=frame" if d else ""
        chains.append(chain + "[bed]")
        mix.append("[bed]")
        n += 1
    for v, f in zip(item["voice"], voice_files):
        cmd += ["-i", f]
        ms = int(round(v["at"] * 1000))
        chains.append(f"[{n}:a]aformat=sample_rates={RATE}:channel_layouts=stereo,adelay={ms}|{ms}[v{n}]")
        mix.append(f"[v{n}]")
        n += 1
    pips = item.get("pips")
    if pips:
        cmd += ["-i", pips_path]
        ms = int(round(pips["at"] * 1000))
        chains.append(f"[{n}:a]aformat=sample_rates={RATE}:channel_layouts=stereo,adelay={ms}|{ms}[p]")
        mix.append("[p]")
        n += 1
    cmd += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={RATE}:cl=stereo"]  # silence under everything: the file is always the full length
    mix.append(f"[{n}:a]")
    chains.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{total:.3f},asetpts=PTS-STARTPTS[o]")
    return cmd + ["-filter_complex", ";".join(chains), "-map", "[o]", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s16le", out]


def render_hour(item, folder, speak_fn):
    """Renders an hour item to <folder>/hour.wav and returns its path. speak_fn(text, out_path) -> seconds spoken (0: not made)."""
    os.makedirs(folder, exist_ok=True)
    made = []
    for i, v in enumerate(item["voice"]):
        f = os.path.join(folder, f"line{i}.wav")
        dur = speak_fn(v["text"], f)
        if dur > 0:
            made.append({**v, "len": dur, "file": f})
    placed, _ = planner.layout(made, item["room"], bool(item.get("pips")))  # placed again with the time each line really takes
    files = [w["file"] for w in placed]
    item = {**item, "voice": placed}
    pips = item.get("pips")
    pips_path = None
    if pips:
        pips_path = pips["file"] or pips_clip(os.path.join(folder, "pips.wav"), [{"at": b["at"] - pips["at"], "len": b["len"]} for b in pips["beeps"]])
        if pips["file"]:
            pips_path = pips["file"]
    out = os.path.join(folder, "hour.wav")
    done = subprocess.run(hour_command(item, out, files, pips_path), capture_output=True, timeout=300, check=False)
    if done.returncode != 0:
        raise RuntimeError("The top of the hour could not be made: " + done.stderr.decode(errors="replace")[:200])
    return out


def render_liner(item, folder, speak_fn, bed_gain=0.3):
    """A spoken announcement as one file: the words, with a bed under them (quiet, fading out) when the station has one.
    Returns the file's path, or None when nothing could be spoken."""
    os.makedirs(folder, exist_ok=True)
    say = os.path.join(folder, "liner-say.wav")
    n = speak_fn(item["text"], say)
    if n <= 0:
        return None
    out = os.path.join(folder, "liner.wav")
    lead, total = 0.4, n + 0.4 + 0.6
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
    chains, mix, k = [], [], 0
    bed = item.get("bed")
    if bed:
        cmd += ["-stream_loop", "-1", "-i", bed["path"]]
        chains.append(f"[0:a]aformat=sample_rates={RATE}:channel_layouts=stereo,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                      f"afade=t=in:st=0:d=0.3,afade=t=out:st={max(0.0, total - 1.0):.3f}:d=1.0,volume={bed_gain}[bed]")
        mix.append("[bed]")
        k = 1
    cmd += ["-i", say, "-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={RATE}:cl=stereo"]
    ms = int(lead * 1000)
    chains.append(f"[{k}:a]aformat=sample_rates={RATE}:channel_layouts=stereo,adelay={ms}|{ms}[v]")
    mix += ["[v]", f"[{k + 1}:a]"]
    chains.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{total:.3f},asetpts=PTS-STARTPTS[o]")
    cmd += ["-filter_complex", ";".join(chains), "-map", "[o]", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s16le", out]
    done = subprocess.run(cmd, capture_output=True, timeout=120, check=False)
    if done.returncode != 0:
        raise RuntimeError("An announcement could not be made: " + done.stderr.decode(errors="replace")[:200])
    return out
