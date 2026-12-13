"""A short sound for a drawn short title clip or break bumper (phase 8, DASH-699), made by FFmpeg: three soft notes that fade away, picked from
the design's number so every design has its own. It is a sound source (no file, no download, nothing kept), switched on with Play a short sound
for each part and off by default. The loudness is set so a clip lands near -23 LUFS, like every other sound the channel plays."""
import re

PENTA = (392.0, 440.0, 494.0, 523.0, 587.0)  # G A B C D: soft and never sour together
SHAPES = ((0, 7, 12), (0, 4, 7), (12, 7, 0))  # semitones above the first note: a rising fifth, a major chord, a falling turn
GAIN = 0.13  # measured: a six second clip lands at -23.0 LUFS integrated, peak -14 dBFS


def notes(design_id):
    n = int(re.sub(r"\D", "", design_id or "") or 0)
    root = PENTA[n % len(PENTA)]
    return [root * 2 ** (s / 12) for s in SHAPES[(n // len(PENTA)) % len(SHAPES)]]


def source(design_id, seconds):
    """The lavfi source of the sting: stereo, 48 kHz, as long as the clip."""
    parts = []
    for i, f in enumerate(notes(design_id)):
        t0 = 0.3 * i + 0.1
        parts.append(f"gte(t,{t0:.2f})*sin(2*PI*{f:.2f}*(t-{t0:.2f}))*exp(-3.2*(t-{t0:.2f}))")
    e = f"{GAIN}*(" + "+".join(parts) + ")"
    return f"aevalsrc=exprs='{e}|{e}':s=48000:d={max(1.0, float(seconds)):.2f}"
