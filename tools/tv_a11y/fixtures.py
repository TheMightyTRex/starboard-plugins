"""Made-up things for the TV channel plug-in's checks and tests: a tiny broadcast pack (one 5 second short title clip with sound, music of its own,
a kit.json with suggestions) and a made-up music volume. FFmpeg draws them; nothing is downloaded. Used by serve.py and the unit tests."""
import hashlib
import json
import os
import subprocess
import sys
import zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import pool  # noqa: E402

CREDIT = "{title} Kevin MacLeod (incompetech.com)\nLicensed under Creative Commons: By Attribution 4.0\nhttps://creativecommons.org/licenses/by/4.0/"


def ff(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "1", *args], check=True)


def tiny_pack(folder, name="Tiny pack", suggested=()):
    """A pack folder that passes pack.check: a logo, a 5 second short title clip with a tune, and a bed of its own for trailers."""
    for d in ("logo", "idents", "promo/music"):
        os.makedirs(os.path.join(folder, d), exist_ok=True)
    ff("-f", "lavfi", "-i", "color=c=0x6a3d9a:s=320x320", "-vf", "format=rgba,geq=r=r(X\\,Y):g=g(X\\,Y):b=b(X\\,Y):a=if(lt(hypot(X-160\\,Y-160)\\,150)\\,255\\,0)", "-frames:v", "1", os.path.join(folder, "logo", "dog.png"))
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=5", "-f", "lavfi", "-i", "sine=frequency=330:duration=5", "-shortest", "-c:v", "libx264", "-preset", "ultrafast",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", os.path.join(folder, "idents", "ident01.mp4"))
    ff("-f", "lavfi", "-i", "sine=frequency=220:duration=32", "-af", "volume=1.0", "-c:a", "aac", "-b:a", "128k", os.path.join(folder, "promo", "music", "music01.m4a"))
    ff("-f", "lavfi", "-i", "color=c=0x1f5f99:s=640x360", "-frames:v", "1", os.path.join(folder, "promo", "background.jpg"))
    lay = {"background": "promo/background.jpg", "clip": [980, 210, 1780, 660], "music": ["promo/music/music01.m4a"], "seconds": 15,
           "fields": {"Heading": [140, 200, 940, 280], "Title": [140, 330, 940, 470], "Day and time": [140, 500, 940, 640], "Channel name": [140, 680, 940, 740]}}
    json.dump({"pack": 1, "name": name, "made": "28 November 2026", "author": "Test", "size": [1920, 1080], "fps": 25, "colours": {"text": "#FFFFFF", "accent": "#19E3FF"},
               "logo": {"dog": "logo/dog.png"}, "idents": ["ident01.mp4"], "promo": lay}, open(os.path.join(folder, "pack.json"), "w"), indent=1)
    with open(os.path.join(folder, "LICENCE.txt"), "w") as f:
        f.write(f"{name}: where each file came from\n\nMade for tests. Licence: MIT.\n")
    kit = {"kit": 2, "name": name, "colours": ["#0a0714", "#ff2d95"], "files": {},
           "music": {"own": "promo/music/music01.m4a", "own_credit": f"{name} music, made for tests. Licence: MIT.",
                     "suggested": [{"pool": t["id"], "sha256": t["sha256"], "title": t["title"], "licence": t["licence"], "credit": t["credit"]} for t in suggested]}}
    json.dump(kit, open(os.path.join(folder, "kit.json"), "w"), indent=1)
    return folder


def volume(folder, vid="calm-and-warm", tracks=(("one", "Morning", 261), ("two", "Evening", 392), ("three", "Fresh Air", 523)), seconds=40, licence="CC-BY-4.0", volume_gain=1.0):
    """A made-up volume folder (not zipped): each track a sine of its own pitch."""
    os.makedirs(os.path.join(folder, "tracks"), exist_ok=True)
    out = []
    for tid, title, freq in tracks:
        tmp = os.path.join(folder, "t.m4a")
        ff("-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}", "-af", f"volume={volume_gain}", "-c:a", "aac", "-b:a", "128k", tmp)
        sha = pool.sha256_of(tmp)
        os.replace(tmp, os.path.join(folder, f"tracks/{sha[:16]}.m4a"))
        out.append({"id": tid, "file": f"tracks/{sha[:16]}.m4a", "sha256": sha, "title": title, "maker": "Kevin MacLeod", "dur": seconds, "bitrate": 128,
                    "tags": {"mood": ["calm", "warm"][: 1 + (freq > 300)], "tempo": "slow" if freq < 300 else "medium", "loop": freq == 261},
                    "licence": licence, "licence_url": pool.LICENCE_URLS[licence], "credit": CREDIT.format(title=title),
                    "source": f"https://incompetech.com/music/{tid}", "changes": "re-encoded", "from_pack": "tiny-pack"})
    json.dump({"pool": 1, "id": vid, "name": vid.replace("-", " ").capitalize(), "made": "28 November 2026", "tracks": out}, open(os.path.join(folder, "pool.json"), "w"))
    with open(os.path.join(folder, "LICENCE.txt"), "w") as f:
        f.write("Credits\n\n" + "\n\n".join(t["credit"] for t in out) + "\n")
    return out


def zip_folder(folder, path):
    with zipfile.ZipFile(path, "w") as z:
        for base, _d, files in os.walk(folder):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.relpath(full, folder).replace(os.sep, "/"))
    return path
