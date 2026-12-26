"""Jellystat plug-in helper (DASH-870): the small part Starboard talks to, beside Jellystat 2 and its PostgreSQL 18.

Jellystat 1 is no longer developed. From 2.0.0 this plug-in runs the maintained Jellystat 2, with a new database.
- Gives Jellystat 2 your Jellyfin's address and key, makes its first account (admin, with a password Starboard made
  for this install, shown on the plug-in's sign-in page) and brings in the watch history from the backup that
  1.1.7 made of Jellystat 1, using Jellystat 2's own Backups feature.
- Tells Starboard how Jellystat is: a status card and the sign-in and history screen.
Python's standard library only. It deletes nothing: the old database folder and the backup stay where they are.
"""
import datetime as dt
import glob
import os
import re
import threading
import uuid

import sbplugin as sb

APP = os.environ.get("JELLYSTAT_URL", "http://plugin-jellystat-app:8080").rstrip("/")
USER = "admin"
BACKUP_DIR = os.path.join(sb.DATA, "backup")  # made by 1.1.7 from Jellystat 1
_lock = threading.Lock()


def _now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def password():
    return os.environ.get("JELLYSTAT_ADMIN_PASSWORD", "")


def old_backups():
    """The backups of Jellystat 1, newest first: [{name, path, size}]."""
    out = []
    for p in glob.glob(os.path.join(BACKUP_DIR, "jellystat-1-*.json*")):
        out.append({"name": os.path.basename(p), "path": p, "size": os.path.getsize(p)})
    return sorted(out, key=lambda f: f["name"], reverse=True)


def _login():
    token = (sb.fetch(APP + "/auth/Login", data={"username": USER, "password": password()}, method="POST", timeout=30) or {}).get("token")
    if not token:
        raise RuntimeError("Jellystat did not give a sign-in")
    return {"Authorization": f"Bearer {token}"}


def _upload(headers, name, data):
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    body = head + data + f"\r\n--{boundary}--\r\n".encode()
    sb.fetch(APP + "/Tasks/UploadBackup", headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
             data=body, method="POST", timeout=600, raw=True)


def bring_in_history(headers=None):
    """Uploads the newest backup of Jellystat 1 to Jellystat 2's Backups and starts its restore, once. The backup stays."""
    done = sb.remember("history", {}) or {}
    found = old_backups()
    if not found or done.get("file") == found[0]["name"]:
        return
    top = found[0]
    with open(top["path"], "rb") as f:
        data = f.read()
    headers = headers or _login()
    _upload(headers, top["name"], data)
    sb.fetch(APP + "/Tasks/RestoreTask?FileName=" + top["name"], headers=headers, raw=True, timeout=60)
    sb.keep("history", {"file": top["name"], "at": _now(), "said": f"Started bringing in your old watch history from {top['name']}. "
                        "Jellystat shows it when its restore task ends, in Settings, Tasks."})


def connect():
    """Jellyfin's address and key, once, while Jellystat has none; then the first account; then the old history."""
    try:
        state = str((sb.fetch(APP + "/System/Info", timeout=10) or {}).get("state", "")).lower()
    except Exception as e:  # noqa: BLE001 - Jellystat still starting
        sb.keep("connect", {"ok": False, "said": f"Jellystat is not answering yet: {e}"[:200], "at": _now()})
        return
    try:
        headers = None
        if state == "unconfigured":
            jf = sb._json_file(os.path.join(sb.RUN, "jellyfin.json"), {}) or {}
            if not jf.get("url") or not jf.get("api_key"):
                sb.keep("connect", {"ok": False, "said": "Starboard has no Jellyfin key to give yet: add Jellyfin in Settings, Apps.", "at": _now()})
                return
            sb.fetch(APP + "/api/UpdateConfig", data={"URL": jf["url"], "APIKey": jf["api_key"]}, method="POST", timeout=60)
            made = sb.fetch(APP + "/auth/CreateUser", data={"username": USER, "password": password()}, method="POST", timeout=30) or {}
            headers = {"Authorization": f"Bearer {made.get('token')}"} if made.get("token") else None
            sb.keep("connect", {"ok": True, "said": "Gave Jellystat your Jellyfin's address and key, and made its first account.", "at": _now()})
        else:
            sb.keep("connect", {"ok": True, "said": "Jellystat is connected to Jellyfin.", "at": _now()})
        bring_in_history(headers)
    except Exception as e:  # noqa: BLE001
        sb.keep("connect", {"ok": False, "said": f"Jellystat is not set up yet: {e}"[:200], "at": _now()})


def status_card():
    c = sb.remember("connect", {}) or {}
    if not c:
        return sb.band({"state": "warning", "text": "Starting…"}, "waiting", label="Starting")
    return sb.band({"state": "ok" if c.get("ok") else "warning", "text": c.get("said") or "Starting…"},
                   "ok" if c.get("ok") else "warning", sb.changed("connect"))


def screen():
    h = sb.remember("history", {}) or {}
    found = old_backups()
    items = [{"id": "signin", "title": "Sign in to Jellystat",
              "detail": f"Sign in as {USER} with the password {password() or '(not made yet)'}. Change it in Jellystat, Settings.",
              "state": "ok", "actions": []}]
    if h:
        items.append({"id": "history", "title": "Your old watch history", "detail": f"{h.get('said', '')} ({h.get('at', '')})",
                      "state": "ok", "actions": []})
    elif found:
        items.append({"id": "history", "title": "Your old watch history", "detail": f"A backup of the old Jellystat is kept ({found[0]['name']}). "
                      "It is brought in once Jellystat answers.", "state": "warning", "actions": []})
    else:
        items.append({"id": "history", "title": "Your old watch history",
                      "detail": "No backup of the old Jellystat was found. If you had one, add its file in Jellystat, Settings, Backups. "
                                "Your old database folder is kept as it was.", "state": "unknown", "actions": []})
    return {"type": "list", "title": "Sign in and old watch history",
            "intro": "Jellystat is the maintained version 2, with a new database. Your old Jellystat's figures are kept in its old folder, never deleted.",
            "items": items}


def main():
    sb.every(120, connect, first=20)
    sb.serve({"/status": status_card, "/signin": screen, ("POST", "/signin"): lambda body=None: {**screen(), "said": ""}})


if __name__ == "__main__":
    main()
