"""Soulseek (slskd) helper: the small program beside slskd that turns the plug-in's settings into slskd's own settings.

Starboard can hand slskd only fixed text and secrets it made itself, not the Soulseek name and password you type, so
this helper does that part. Both containers run inside the VPN's network, so it reaches slskd at 127.0.0.1:5030.

What it does, about once a minute and when you press Apply settings now:
- makes the downloads folder (media/music/slskd), which slskd needs to exist;
- builds slskd's settings (YAML) from your settings: your Soulseek account, what you share (nothing unless you chose
  up to three folders), where it saves, its speed limits and upload slots (0.2.0), and the port it listens on;
- when they differ from the last ones it applied, signs in to slskd's web API as the user Starboard made for it
  (the password is a secret Starboard made for this install) and sends them with PUT /api/v0/options/yaml;
- reads slskd's state (GET /api/v0/application and the transfers) for the card;
- asks slskd to scan the shared folders again when you press Scan shared folders again (PUT /api/v0/shares).

slskd 0.26 keeps speed limits under transfers (transfers.upload.slots and speed_limit, transfers.download.speed_limit,
in KiB a second; checked on a slskd 0.26.2 test container). A limit of 0 is left out, so slskd has none.

Your Soulseek password is read from the settings each time. It goes only to slskd's own settings file in this plug-in's
data folder (slskd keeps it there) and is never written to /data here, to a card, to a screen, to the log or to an error
message. This helper never signs in to the Soulseek network itself and never makes an account: slskd signs in with the
name and password you typed, once you have ticked that you understand.
"""
import hashlib
import json
import os
import urllib.error

import sbplugin as sb
from sbplugin import band, serve, setting

SLSKD = os.environ.get("SLSKD_URL", "http://127.0.0.1:5030").rstrip("/")
WEB_USER = os.environ.get("SLSKD_WEB_USER", "starboard")
DEFAULT_DOWNLOADS = os.environ.get("DOWNLOADS_DIR", "/media/music/slskd")
MEDIA_TOP = "media/music"
LISTEN_PORT = 50300
TOKEN = {"value": ""}


def web_password():
    return os.environ.get("SLSKD_WEB_PASSWORD", "")


def clean(text):
    """An error with every secret taken out."""
    text = str(text)
    for secret in (str(setting("soulseek_password", "") or ""), web_password(), os.environ.get("SLSKD_API_KEY_VALUE", "")):
        if secret:
            text = text.replace(secret, "***")
    return text[:200]


def yaml_text(value):
    """A YAML double-quoted string: JSON's quoting is valid YAML."""
    return json.dumps(str(value), ensure_ascii=False)


def inside_music(folder):
    """A folder setting inside media/music, as slskd sees it (/media/music/...), or "" when it is anywhere else."""
    folder = str(folder or "").strip().rstrip("/")
    if not (folder == MEDIA_TOP or folder.startswith(MEDIA_TOP + "/")) or ".." in folder.split("/") or "\n" in folder:
        return ""
    return "/" + folder


def downloads():
    """Where slskd saves: the chosen folder inside media/music (0.2.0), or media/music/slskd. Never media/music itself,
    so what is downloaded stays apart from the library."""
    chosen = inside_music(setting("download_folder", ""))
    if not chosen or chosen in ("/" + MEDIA_TOP, "/" + MEDIA_TOP + "/slskd"):
        return DEFAULT_DOWNLOADS  # the plug-in's own (DOWNLOADS_DIR), which is media/music/slskd
    return chosen


def share_directories():
    """Absolute paths slskd shares: none unless the person chose folders inside media/music (up to three). The downloads
    folder is always left out."""
    if setting("share_mode", "none") != "folder":
        return []
    chosen = [inside_music(setting(k, "")) for k in ("share_folder", "share_folder_2", "share_folder_3")]
    chosen = [c for n, c in enumerate(chosen) if c and c not in chosen[:n]]
    return chosen + ["!" + downloads()] if chosen else []


def whole(key, low, high, default=None):
    """A whole number setting kept inside its limits; not set is the manifest's default, anything else the lowest."""
    default = low if default is None else default
    try:
        n = int(setting(key, default))
    except (TypeError, ValueError):
        return low
    return min(max(n, low), high)


def wanted_yaml():
    """slskd's settings, from the plug-in's settings. Empty when there is no Soulseek account yet or the person has not
    ticked that they understand."""
    name, password = str(setting("soulseek_username", "") or "").strip(), str(setting("soulseek_password", "") or "")
    if not (name and password and setting("acknowledged", False) is True):
        return ""
    shares = share_directories()
    lines = ["soulseek:", f"  username: {yaml_text(name)}", f"  password: {yaml_text(password)}", f"  listen_port: {LISTEN_PORT}", "shares:"]
    if shares:
        lines += ["  directories:"] + [f"    - {yaml_text(s)}" for s in shares]
    else:
        lines += ["  directories: []"]
    lines += ["directories:", f"  downloads: {yaml_text(downloads())}", '  incomplete: "/app/incomplete"']
    up, down = whole("upload_limit", 0, 1_000_000), whole("download_limit", 0, 1_000_000)
    lines += ["transfers:", "  upload:", f"    slots: {whole('upload_slots', 1, 100, 10)}"] + ([f"    speed_limit: {up}"] if up else [])
    if down:
        lines += ["  download:", f"    speed_limit: {down}"]
    return "\n".join(lines) + "\n"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def login():
    out = sb.fetch(f"{SLSKD}/api/v0/session", data={"username": WEB_USER, "password": web_password()}, method="POST")
    TOKEN["value"] = str((out or {}).get("token") or "")
    if not TOKEN["value"]:
        raise ValueError("slskd gave no sign-in token")
    return TOKEN["value"]


def call(path, data=None, method=None, again=True):
    """slskd's API as the user Starboard made for it; signs in once more when the token has run out."""
    if not TOKEN["value"]:
        login()
    h = {"Authorization": f"Bearer {TOKEN['value']}"}
    try:
        if isinstance(data, str):  # slskd takes its YAML settings as one JSON string
            return sb.fetch(f"{SLSKD}{path}", headers={**h, "Content-Type": "application/json"}, data=json.dumps(data).encode(), method=method)
        return sb.fetch(f"{SLSKD}{path}", headers=h, data=data, method=method)
    except urllib.error.HTTPError as e:
        if e.code == 401 and again:
            TOKEN["value"] = ""
            return call(path, data, method, again=False)
        raise


def sync(force=False):
    """Makes the downloads folder and sends slskd its settings when they changed. Returns a sentence."""
    text = wanted_yaml()
    if not text:
        return "Not applied: add your Soulseek name and password and tick that you understand"
    os.makedirs(downloads(), exist_ok=True)
    now = digest(text)
    if not force and sb.remember("applied", {}).get("digest") == now:
        return "Already applied"
    call("/api/v0/options/yaml", data=text, method="PUT")
    sb.keep("applied", {"digest": now})  # a digest only: never the account itself
    return "Settings sent to slskd"


def job():
    sync()


def reachable():
    try:
        sb.fetch(f"{SLSKD}/health", timeout=4, raw=True)
        return True
    except (OSError, urllib.error.URLError, ValueError):
        return False


def health():
    if not reachable():
        raise RuntimeError("slskd is not answering yet")
    return {"ok": True}


def count(kind):
    try:
        users = call(f"/api/v0/transfers/{kind}") or []
    except (OSError, urllib.error.URLError, ValueError):
        return 0
    n = 0
    for u in users if isinstance(users, list) else []:
        for d in u.get("directories") or []:
            n += sum(1 for f in d.get("files") or [] if not str(f.get("state", "")).startswith("Completed"))
    return n


def state():
    """What slskd says: signed in or not, and how many transfers are going."""
    app = call("/api/v0/application") or {}
    server = app.get("server") or {}
    return {"logged_in": bool(server.get("isLoggedIn")), "state": str(server.get("state") or ""),
            "username": str((app.get("user") or {}).get("username") or ""), "downloads": count("downloads"), "uploads": count("uploads")}


def status():
    """The card: one sentence and a band status."""
    if not wanted_yaml():
        return band({"state": "warning", "text": "Add your Soulseek name and password, and tick that you understand, in Settings, Plug-ins, Soulseek."},
                    "needs_setup", label="Needs setting up")
    try:
        if not reachable():
            return band({"state": "warning", "text": "slskd is starting or not answering. It can take a minute after a start."}, "waiting", label="Starting")
        s = state()
    except Exception as e:  # noqa: BLE001 - said plainly on the card
        return band({"state": "warning", "text": f"slskd did not answer: {clean(e)}"}, "problem", label="Problem")
    if not s["logged_in"]:
        why = "Soulseek is not signed in yet" if s["state"] in ("", "None", "Disconnected") else f"Soulseek says {s['state'].lower()}"
        return band({"state": "warning", "text": f"{why}. If it stays like this, check the name and password in Settings, Plug-ins, Soulseek."},
                    "warning", label="Not signed in")
    who = s["username"] or str(setting("soulseek_username", ""))
    return band({"state": "ok", "text": f"Signed in as {who}. {sb.plural(s['downloads'], 'download')}, {sb.plural(s['uploads'], 'upload')}."},
                "working" if s["downloads"] else "ok", label="Downloading" if s["downloads"] else "Signed in")


def apply(body=None):
    try:
        return {"said": sync(force=True)}
    except urllib.error.HTTPError as e:
        raise ValueError(f"slskd refused the settings (error {e.code})") from None
    except (OSError, urllib.error.URLError):
        raise ValueError("slskd is not answering yet. Try again in a minute") from None


def reelix_screen():
    """What to give Reelix. Starboard changes nothing in Reelix: the person adds the download app there with these."""
    key = os.environ.get("SLSKD_API_KEY_VALUE", "")
    rows = [
        ("address", "Address", "this server's address, as you open Starboard"),
        ("port", "Port", "5030"),
        ("key", "API key", key or "not made yet: turn the plug-in on first"),
        ("folder", "Downloads folder as slskd names it", downloads()),
        ("map", "Remote path mapping", f"remote {downloads()}, local the folder Reelix uses for {downloads().lstrip('/')}"),
    ]
    return {"type": "list", "title": "Use it in Reelix",
            "intro": "In Reelix, go to Settings, Download clients, Add, then choose slskd (Soulseek). Give it these values and leave Also add the slskd indexer on. "
                     "Starboard changes nothing in Reelix for you. Keep the API key private.",
            "items": [{"id": k, "title": f"{t}: {v}", "on": True, "actions": []} for k, t, v in rows]}


def rescan(body=None):
    """Scan shared folders again: slskd reads the shared folders anew, so files added since show to other people."""
    if not share_directories():
        return {"said": "Nothing is shared, so there is nothing to scan. Choose folders under Sharing first"}
    try:
        call("/api/v0/shares", method="PUT")
    except urllib.error.HTTPError as e:
        raise ValueError(f"slskd refused the scan (error {e.code})") from None
    except (OSError, urllib.error.URLError):
        raise ValueError("slskd is not answering yet. Try again in a minute") from None
    return {"said": "slskd is scanning the shared folders. New files show to other people when it finishes"}


ROUTES = {"/health": health, "/status": status, "/screen/reelix": reelix_screen, ("POST", "/apply"): apply, ("POST", "/rescan"): rescan}

if __name__ == "__main__":
    sb.every(60, job)
    serve(ROUTES, port=int(os.environ.get("PORT", 5039)))
