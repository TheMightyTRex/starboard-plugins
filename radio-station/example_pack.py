"""An example imaging pack, made in code: three short jingles and two beds, all synthesised here from sine waves, so
there is nothing to license, copy or download. It fills the station's jingles and beds folders to try the station out, and
never overwrites a file that is already there."""
import os
import subprocess

# name: notes as (frequency in Hz, seconds)
JINGLES = {"example-jingle-1": [(523.25, .18), (659.25, .18), (783.99, .45)],
           "example-jingle-2": [(783.99, .15), (659.25, .15), (523.25, .15), (659.25, .15), (1046.5, .5)],
           "example-jingle-3": [(440.0, .25), (554.37, .25), (659.25, .25), (880.0, .6)]}
# name: (chord in Hz, seconds)
BEDS = {"example-bed-short": ([261.63, 329.63, 392.0], 60), "example-bed-long": ([220.0, 277.18, 329.63, 440.0], 150)}


def jingle_command(notes, out):
    parts = [f"sine=f={f}:d={d}:r=44100" for f, d in notes]
    total = sum(d for _, d in notes)
    graph = ";".join(f"{p}[n{i}]" for i, p in enumerate(parts)) + ";" + "".join(f"[n{i}]" for i in range(len(parts)))
    graph += f"concat=n={len(parts)}:v=0:a=1,afade=t=out:st={max(0.0, total - .25):.2f}:d=0.25,volume=0.5,aformat=channel_layouts=stereo"
    return ["ffmpeg", "-nostdin", "-y", "-v", "error", "-filter_complex", graph, "-c:a", "libmp3lame", "-b:a", "96k", out]


def bed_command(chord, secs, out):
    parts = [f"sine=f={f}:d={secs}:r=44100" for f in chord]
    graph = ";".join(f"{p}[c{i}]" for i, p in enumerate(parts)) + ";" + "".join(f"[c{i}]" for i in range(len(parts)))
    graph += (f"amix=inputs={len(parts)}:normalize=0,volume=0.12,tremolo=f=0.25:d=0.3,afade=t=in:st=0:d=3,"
              f"afade=t=out:st={secs - 4}:d=4,aformat=channel_layouts=stereo")
    return ["ffmpeg", "-nostdin", "-y", "-v", "error", "-filter_complex", graph, "-c:a", "libmp3lame", "-b:a", "64k", out]


def make(jingles_dir, beds_dir):
    """Writes the example files that are not there yet. Returns how many were made."""
    made = 0
    for name, notes in JINGLES.items():
        out = os.path.join(jingles_dir, name + ".mp3")
        if not os.path.exists(out):
            subprocess.run(jingle_command(notes, out), check=True, capture_output=True, timeout=60)
            made += 1
    for name, (chord, secs) in BEDS.items():
        out = os.path.join(beds_dir, name + ".mp3")
        if not os.path.exists(out):
            subprocess.run(bed_command(chord, secs, out), check=True, capture_output=True, timeout=120)
            made += 1
    return made
