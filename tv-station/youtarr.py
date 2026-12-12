"""Adverts from a YouTube address (DASH-544, phase 4b), fetched by Youtarr, never by the TV channel itself.

The owner decided (23 November 2026) that the videos are downloaded by Youtarr (a separate app, ISC licence, built on yt-dlp),
not by a downloader inside this image, which keeps the image small. The TV channel asks Youtarr, in the quiet hours, to fetch
one address (POST /api/videos/download with a download key, into its own subfolder), then looks for the file in Youtarr's
video folder (shared with this plug-in, read only), trims it to the chosen length, levels its sound to -23 LUFS and keeps the
result as one of its own adverts. At play time the local file plays like any other advert: nothing is streamed from the site.

Youtarr takes YouTube addresses only (its download route refuses anything else as "Invalid YouTube URL format"), so a Vimeo
address is refused here in plain words. A Youtarr download key can only start downloads, so whether a video has since been
taken down from the site cannot be asked; the TV channel's own copy is kept either way.
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

SUBFOLDER = "tv-channel-adverts"
KEEP_CHOICES = (10, 15, 20, 30, 45, 60, 90, 120)
MOST = 60  # addresses in the list
WAIT_DAYS = 2  # an address Youtarr has not fetched after this long is marked as not fetched
MEDIA_EXT = {"mp4", "mkv", "webm", "mov", "m4v"}
_YT = re.compile(r"^https?://(?:www\.|m\.|music\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})(?:[?&#/].*)?$")
_VIMEO = re.compile(r"^https?://(?:www\.|player\.)?vimeo\.com/", re.I)


class AddressError(ValueError):
    pass


def video_id(url):
    """The YouTube video id in an address, or an AddressError in plain words: Vimeo and other sites are said by name."""
    url = str(url or "").strip()
    if not url:
        raise AddressError("Enter a YouTube address, such as https://www.youtube.com/watch?v=...")
    if len(url) > 300:
        raise AddressError("That address is too long. Copy the address of one video")
    if _VIMEO.match(url):
        raise AddressError("Youtarr fetches YouTube videos only, so a Vimeo address cannot be added. Download the video yourself and add it as a file")
    m = _YT.match(url)
    if not m:
        if re.search(r"youtube\.com/(playlist|channel/|@)|[?&]list=", url):
            raise AddressError("That is a playlist or a channel. Enter the address of one video")
        raise AddressError("That is not a YouTube video address. Enter one such as https://www.youtube.com/watch?v=...")
    return m.group(1)


def clean_base(url):
    """Youtarr's address as the plug-in reaches it, such as http://192.168.1.20:3087; an AddressError when it cannot be one."""
    u = str(url or "").strip().rstrip("/")
    p = urllib.parse.urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname or p.path not in ("",) or p.query or p.username:
        raise AddressError("Enter Youtarr's address as http:// then its name or IP address and port, such as http://192.168.1.20:3087")
    return u


def ask(base, key, url, timeout=20, opener=urllib.request.urlopen):
    """Asks Youtarr to fetch one video into SUBFOLDER. (True, words) when it is queued or already being fetched, else (False, why)
    in plain words. Nothing else is sent: the address, the subfolder and the key."""
    body = json.dumps({"url": url, "subfolder": SUBFOLDER}).encode()
    req = urllib.request.Request(f"{base}/api/videos/download", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "x-api-key": key})
    try:
        with opener(req, timeout=timeout) as r:
            got = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            said = str(json.load(e).get("error") or "")[:160]
        except (ValueError, OSError):
            said = ""
        return False, {400: f"Youtarr could not fetch that address{': ' + said if said else ''}",
                       401: "Youtarr did not accept the key. Make a new download key in Youtarr, in Settings, API Keys",
                       403: "That key cannot start downloads. Use a download key, not a read-only status key",
                       409: "Youtarr's downloads are paused, often because its storage limit is reached",
                       429: "Youtarr is busy. It is asked again in the next quiet hour"}.get(e.code, f"Youtarr answered with an error ({e.code})")
    except (urllib.error.URLError, OSError, ValueError):
        return False, f"Youtarr did not answer at {base}. Check that it is running and the address is right"
    if got.get("success") is False:
        return False, str(got.get("error") or "Youtarr did not queue it")[:160]
    return True, "Youtarr is fetching it" if got.get("queued") else "Youtarr was fetching it already"


def find_file(folder, vid, most=5000):
    """The finished file for a video id in Youtarr's folder (its names end "[id].ext"), or None. A file still being written
    (.part, .ytdl, .temp) is left alone. At most `most` files are looked at, three folders deep."""
    if not folder or not os.path.isdir(folder):
        return None
    tag, seen = f"[{vid}]", 0
    root_depth = folder.rstrip(os.sep).count(os.sep)
    for here, dirs, files in os.walk(folder):
        if here.count(os.sep) - root_depth >= 3:
            dirs[:] = []
        dirs.sort(key=lambda d: (SUBFOLDER not in d, d))  # its own subfolder first
        for f in files:
            seen += 1
            if seen > most:
                return None
            if tag in f and f.rsplit(".", 1)[-1].lower() in MEDIA_EXT:
                return os.path.join(here, f)
    return None


def title_from(path, vid):
    """A readable title from Youtarr's file name: "Channel - Title [id].mp4" gives "Channel - Title"."""
    base = os.path.basename(path).rsplit(".", 1)[0]
    return base.replace(f"[{vid}]", "").strip(" -_")[:80] or vid


def trim_args(src, out, keep):
    """One FFmpeg at the lowest priority with one thread: the first `keep` seconds, the picture at most 1080 lines, the sound
    levelled to -23 LUFS (as every other sound on the channel), with a short fade out so the advert never cuts off."""
    keep = max(5, min(600, int(keep)))
    fade = max(0.0, keep - 0.5)
    return ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-threads", "1", "-filter_threads", "1", "-i", src, "-t", str(keep),
            "-map", "0:v:0", "-map", "0:a:0?", "-vf", f"scale=-2:'min(1080,ih)',fade=t=out:st={fade:.2f}:d=0.5",
            "-af", f"loudnorm=I=-23:TP=-2:LRA=11,aresample=48000,afade=t=out:st={fade:.2f}:d=0.5",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
            "-movflags", "+faststart", "-f", "mp4", out]


STATUS_WORDS = {"waiting": "Waiting for the next quiet hour", "asked": "Youtarr is fetching it", "ready": "Ready", "failed": "Not fetched"}


def row_words(r):
    """A row's state in plain words."""
    w = STATUS_WORDS.get(r.get("status"), "")
    if r.get("status") == "failed" and r.get("why"):
        w = f"Not fetched: {r['why']}"
    return w
