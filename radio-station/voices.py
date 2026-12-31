"""Which voice speaks. eSpeak NG is in the image. Piper, a better voice, is used when its program and a voice file you chose are
there; when it is not, or fails, eSpeak NG speaks, so a line is never lost. Speech is made ahead of when it is needed and kept."""
import hashlib
import os
import shutil
import subprocess

import roots
import speak

ENGINES = ("espeak", "piper")
PIPER = "piper"


def piper_ready(model_place):
    try:
        return bool(shutil.which(PIPER)) and os.path.isfile(roots.resolve(model_place)) if model_place else False
    except roots.PlaceError:
        return False


def make(text, cfg, out):
    """Speaks text into the WAV file out. Returns seconds, or 0 when nothing could be made."""
    if cfg.get("voice") == "piper" and piper_ready(cfg.get("piper_model")):
        try:
            done = subprocess.run([PIPER, "--model", roots.resolve(cfg["piper_model"]), "--output_file", out], input=speak.clean(text).encode(),
                                  capture_output=True, timeout=60, check=False)
            if done.returncode == 0 and speak.seconds_of(out) > 0:
                return speak.seconds_of(out)
        except (OSError, subprocess.TimeoutExpired, roots.PlaceError):
            pass
    return speak.make(text, cfg.get("language", "en"), out)


def kept(text, cfg, folder):
    """Speech for text, made once and kept in folder under a name from the words and the voice. Returns (path, seconds)."""
    os.makedirs(folder, exist_ok=True)
    key = hashlib.sha256(f"{cfg.get('voice')}|{cfg.get('piper_model')}|{cfg.get('language')}|{text}".encode()).hexdigest()[:24]
    out = os.path.join(folder, key + ".wav")
    secs = speak.seconds_of(out) if os.path.isfile(out) else make(text, cfg, out)
    return (out, secs) if secs > 0 else (None, 0.0)
