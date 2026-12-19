#!/usr/bin/env python3
"""Measures one programme piece of the TV channel stream as the plug-in runs it: processor and peak memory of FFmpeg for a
number of seconds at real time, with the command the stream builds (stream.piece_command), from a local file in place of
Jellyfin. Run it inside the plug-in's image, with the media read only, through /mnt/pool/build-cache/heavy-run-wt2:

    docker run --rm --cpus 2 --memory 768m -v /mnt/pool/media:/media:ro -v "$PWD/tools:/m:ro" IMAGE \\
        python3 /m/tv_stream_measure.py SCENARIO FILE [SECONDS] [EXTRA_JSON]

SCENARIO: copy (nothing drawn, copied), logo (a corner logo, converting), or logo with one of: textsubs (EXTRA_JSON gives
{"srt": path}), picsubs ({"n": the 0:s:N place}), hdr ({"transfer": "smpte2084"}), level. Prints one JSON line:
processor as a share of one core, peak memory of FFmpeg in MiB, and the command's filters.
"""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, "/app")
import dog  # noqa: E402
import stream  # noqa: E402

scenario, path = sys.argv[1], sys.argv[2]
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 30.0
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
INTO = 600.0
now = time.time()
entry = {"id": "x", "title": "Programme", "dur": 7200, "has_audio": True, "audio_n": 0}
rules = []
if "textsubs" in scenario:
    entry["subs"] = [{"i": 0, "n": 0, "lang": "eng", "forced": False, "default": True, "text": True}]
    rules = [{"audio": "any", "subs": "any", "sub_lang": "any"}]
if "picsubs" in scenario:
    entry["subs"] = [{"i": 0, "n": int(extra.get("n", 0)), "lang": "eng", "forced": False, "default": True, "text": False}]
    rules = [{"audio": "any", "subs": "any", "sub_lang": "any"}]
if "hdr" in scenario:
    entry["hdr"] = extra.get("transfer", "smpte2084")
plain = {"dog_kind": "none", "dog_clock": False, "dog_label": "none", "dog_strap_start": False, "dog_strap_end": False}
opts = dog.resolve(plain if scenario == "copy" else {"dog_kind": "station_name"}, None)
airing = {"start": now - INTO, "end": now + 3600, "content_end": now + 3600, "entry": entry}
piece = {"kind": "programme", "start": now - INTO, "end": now + 3600, "airing": airing}
with tempfile.TemporaryDirectory() as d:
    ctx = {"W": 1280, "H": 720, "kbps": 3000, "opts": opts, "names": {"channel": "Measure", "station": "Home TV"}, "logo": None,
           "jf_url": "", "jf_key": "", "ts_offset": 1.0, "texts": dog.Texts(d), "copy_ok": True, "tracks": rules, "lang": "en",
           "stand_in": ["-ss", f"{INTO:.3f}", "-i", path], "level": "level" in scenario}
    if "textsubs" in scenario:
        ctx["sub_file"] = extra["srt"]
    argv = stream.piece_command(piece, now, ctx)
    argv[argv.index("-loglevel") + 1] = "error"
    began = time.monotonic()
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    sent = 0
    while time.monotonic() - began < seconds:
        got = p.stdout.read(65536)
        if not got:
            break
        sent += len(got)
    p.kill()
    err = p.stderr.read().decode("utf-8", "replace").strip().splitlines()[-3:]
    p.wait()
    wall = time.monotonic() - began
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
graph = argv[argv.index("-filter_complex") + 1] if "-filter_complex" in argv else "copy"
print(json.dumps({"scenario": scenario, "file": os.path.basename(path), "seconds": round(wall, 1),
                  "processor_pct_of_one_core": round(100 * (u.ru_utime + u.ru_stime) / wall, 1), "peak_mib": round(u.ru_maxrss / 1024, 1),
                  "kbit_s": round(sent * 8 / wall / 1000), "errors": err, "graph": graph[:400]}))
