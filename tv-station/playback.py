"""Sound and subtitles on air (DASH-842, issue 339): each channel's own rules, an ordered list where the first rule a
programme matches picks its sound track and its subtitles. The model is Tunarr's stream selection profiles.

A rule: {"audio": sound language, "subs": "none", "forced", "default" or "any", "sub_lang": subtitle language}.
A language is "station" (the station's Language), "any", or one of LANGUAGES. A rule matches a programme when the file
has a sound track in its language (always, for "any", and for a file with one sound track: there is nothing to choose) and, unless subs is "none", a subtitle track that fits. A
programme no rule matches plays as before: the sound track in the station's language, no subtitles.

Subtitles are drawn into the picture (burned in) only while the channel already converts: a corner logo, a clock, a
label or title bars. A programme that is copied as it is stays copied, with no subtitles, so nothing costs more.
Text subtitles (SubRip, ASS, WebVTT, and files beside the video) are read from Jellyfin as SubRip for that programme
only, into the piece's own folder, and drawn with the channel's font. Picture subtitles (PGS, DVD) are drawn from the
file itself, so only those inside the file can be used.
"""
import os
import urllib.error
import urllib.request

import sbplugin
import tv_words

MOST_RULES = 8
SUB_MODES = {"none": "No subtitles", "forced": "Forced only", "default": "The file's default", "any": "Any"}
# Languages a rule may name, beyond the station's own. Subtitles are drawn with the bundled font (Latin letters), so the
# ten station languages are offered for subtitles; any of these for the sound.
EXTRA_CODES = {"ja": {"jpn", "ja"}, "ko": {"kor", "ko"}, "zh": {"chi", "zho", "zh"}, "ru": {"rus", "ru"}, "pl": {"pol", "pl"},
               "fi": {"fin", "fi"}, "hi": {"hin", "hi"}}
NAMES = {"en": "English", "fr": "French", "de": "German", "es": "Spanish", "it": "Italian", "pt": "Portuguese", "nl": "Dutch",
         "sv": "Swedish", "da": "Danish", "nb": "Norwegian", "ja": "Japanese", "ko": "Korean", "zh": "Chinese", "ru": "Russian",
         "pl": "Polish", "fi": "Finnish", "hi": "Hindi"}
SOUND_LANGS = list(NAMES)
SUB_LANGS = list(tv_words.SOUND_CODES)
SUB_TIMEOUT = 8  # seconds to read a programme's text subtitles from Jellyfin before it plays without them
SUB_MOST = 4 * 1024 * 1024  # bytes: a subtitle file larger than this is not used


def codes(lang, station):
    """The ISO 639 codes a rule's language stands for; None for any."""
    if lang == "any":
        return None
    if lang in ("station", "", None):
        return tv_words.sound_codes(station)
    return tv_words.SOUND_CODES.get(lang) or EXTRA_CODES.get(lang) or set()


def clean(rules):
    """The rules as they are kept: known values only, at most MOST_RULES. Raises ValueError on a bad one."""
    if not isinstance(rules, list) or len(rules) > MOST_RULES:
        raise ValueError(f"A channel has at most {MOST_RULES} rules")
    out = []
    for r in rules:
        r = r if isinstance(r, dict) else {}
        audio, subs, sub_lang = str(r.get("audio") or "station"), str(r.get("subs") or "none"), str(r.get("sub_lang") or "station")
        if audio not in ("station", "any", *SOUND_LANGS) or subs not in SUB_MODES or sub_lang not in ("station", "any", *SUB_LANGS):
            raise ValueError("That is not one of the choices")
        out.append({"audio": audio, "subs": subs, "sub_lang": sub_lang})
    return out


def _subs_that_fit(subs, mode, want):
    """The usable subtitle tracks of a programme that fit a rule, best first: text ones and those inside the file."""
    got = []
    for s in subs or []:
        if not s.get("text") and s.get("n") is None:  # a picture file beside the video: FFmpeg cannot read it from here
            continue
        if want is not None and str(s.get("lang") or "") not in want:
            continue
        if mode == "forced" and not s.get("forced"):
            continue
        if mode == "default" and not s.get("default"):
            continue
        got.append(s)
    # For "any": a full track before a forced one, the file's default first.
    return sorted(got, key=lambda s: (bool(s.get("forced")) and mode == "any", not s.get("default")))


def pick(entry, rules, station="en"):
    """(sound track place 0:a:N or None, subtitle track or None, rule number or None) for a programme.
    None for the sound means the usual choice (library.sound_for)."""
    langs = entry.get("audio_langs") or []
    for k, r in enumerate(rules or []):
        want = codes(r.get("audio"), station)
        if want is None or len(langs) < 2:  # any language, or one sound track: nothing to choose, so it fits
            audio = None
        else:
            audio = next((n for n, code in enumerate(langs) if code in want), None)
            if audio is None:
                continue
        sub = None
        if r.get("subs", "none") != "none":
            fits = _subs_that_fit(entry.get("subs"), r["subs"], codes(r.get("sub_lang"), station))
            if not fits:
                continue
            sub = fits[0]
        return audio, sub, k
    return None, None, None


def subs_url(base, item_id, index):
    """Jellyfin's address for one subtitle track as SubRip: a track inside the file or a file beside it."""
    return f"{base.rstrip('/')}/Videos/{item_id}/{item_id}/Subtitles/{int(index)}/0/Stream.srt"


def fetch_subs(base, key, item_id, index, folder):
    """Reads a programme's text subtitles from Jellyfin into the piece's folder: the file's path, or None."""
    if not base:
        return None
    try:
        req = urllib.request.Request(subs_url(base, item_id, index), headers=sbplugin.jellyfin_headers(key))
        with urllib.request.urlopen(req, timeout=SUB_TIMEOUT) as r:  # Jellyfin, from Starboard's settings  # nosec B310
            body = r.read(SUB_MOST + 1)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not body or len(body) > SUB_MOST:
        return None
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "subs.srt")
    with open(path, "wb") as f:
        f.write(body)
    return path


def choices():
    """The choices of each field of a rule, for the studio."""
    langs = [{"value": "station", "label": "The station's language"}, {"value": "any", "label": "Any language"}]
    return {"audio": langs + [{"value": k, "label": NAMES[k]} for k in SOUND_LANGS],
            "subs": [{"value": k, "label": v} for k, v in SUB_MODES.items()],
            "sub_lang": langs + [{"value": k, "label": NAMES[k]} for k in SUB_LANGS], "most": MOST_RULES}


def subs_filter(path, rel, font):
    """Text subtitles drawn on the picture at its output size. The picture's clock is moved to the programme's own for the
    subtitles (a programme that starts part way in), then back. Sizes are in libass's 288 line units, so they scale."""
    def esc(x):
        return x.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    style = "FontName=Atkinson Hyperlegible Next,FontSize=17,Outline=1.6,Shadow=0,BorderStyle=1,MarginV=16"
    return (f"setpts=PTS+{rel:.3f}/TB,subtitles=filename='{esc(path)}':fontsdir='{esc(os.path.dirname(font))}':force_style='{style}',"
            f"setpts=PTS-{rel:.3f}/TB")
