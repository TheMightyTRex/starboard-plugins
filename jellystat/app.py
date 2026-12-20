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


<<<<<<< HEAD
# Restore ------------------------------------------------------------------------------------------------------------

def found():
    """The files in the restore folder, newest first: [{name, size, when}]."""
    os.makedirs(RESTORE_DIR, exist_ok=True)
    out = []
    for n in os.listdir(RESTORE_DIR):
        p = os.path.join(RESTORE_DIR, n)
        if os.path.isfile(p) and not n.startswith("."):
            st = os.stat(p)
            out.append({"name": n, "size": st.st_size, "when": st.st_mtime})
    return sorted(out, key=lambda f: -f["when"])


def check_dump(path):
    """True when the file is a PostgreSQL custom-format dump pg_restore can read; else the reason, in words."""
    with open(path, "rb") as f:
        if f.read(5) != b"PGDMP":
            return "It is not a PostgreSQL backup made with pg_dump -Fc (Jellystat's own JSON backups are restored in Jellystat itself)"
    r = subprocess.run(["pg_restore", "-l", path], capture_output=True, text=True, timeout=120)
    return True if r.returncode == 0 else f"pg_restore cannot read it: {r.stderr.strip()[-200:]}"


def restore(name, stamp=None):
    """Restores one dump into a new database and swaps it in. Returns what happened, in words; raises on a problem."""
    if not NAME.match(name or "") or "/" in name or name in (".", ".."):
        raise ValueError("Give the file's name only, such as jfstat.pgdump")
    path = os.path.join(RESTORE_DIR, name)
    if not os.path.isfile(path):
        raise ValueError(f"There is no {name} in the restore folder")
    ok = check_dump(path)
    if ok is not True:
        raise ValueError(ok)
    stamp = stamp or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    work, before = f"{DB}_restore_{stamp}", f"{DB}_before_{stamp}"
    psql(f'CREATE DATABASE "{work}"')
    r = subprocess.run(["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", "-d", work, path],
                       capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        # The half-made copy is kept, renamed so it is plain what it is; the person's database was not touched.
        psql(f'ALTER DATABASE "{work}" RENAME TO "{DB}_failed_{stamp}"')
        raise RuntimeError(f"The backup did not restore, so nothing was changed: {r.stderr.strip()[-200:]}")
    tables = psql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'", db=work)
    # Swap: Jellystat holds connections, so they are closed just before each rename; it connects again by itself.
    for _ in range(10):
        try:
            psql(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('{DB}', '{work}') AND pid <> pg_backend_pid();"
                 f' ALTER DATABASE "{DB}" RENAME TO "{before}";')
            break
        except RuntimeError:
            time.sleep(1)
    else:
        raise RuntimeError(f"Jellystat kept its database busy. The backup is ready in {work}; turn off the plug-in and try again")
    psql(f'ALTER DATABASE "{work}" RENAME TO "{DB}"')
    return (f"Restored {name} ({tables} tables). Your database before it is kept as {before}. "
            "Turn off and turn on Jellystat if its pages still show the old figures.")


def restore_in_background():
    name = str(sb.setting("restore_file", "") or "").strip()
    if not name:
        return {"said": "Enter the file's name in 'Backup file to restore' first"}
    if not _lock.acquire(blocking=False):
        return {"said": "A restore is already running"}

    def run():
        try:
            with sb.working("restoring a backup"):  # an update waits for it, or is refused (plug-in API 1.14)
                sb.keep("restore", {"state": "running", "said": f"Restoring {name}…", "at": _now()})
                sb.keep("restore", {"state": "ok", "said": restore(name), "at": _now()})
        except Exception as e:  # noqa: BLE001 - said on the restore screen
            sb.keep("restore", {"state": "problem", "said": str(e)[:300], "at": _now()})
        finally:
            _lock.release()
    threading.Thread(target=run, daemon=True).start()
    return {"said": f"Restoring {name}. The Restore page says when it is done."}


# The backup made before the move to version 2 (1.1.7) -------------------------------------------------------------
# Jellystat 1 is no longer developed. The next version of this plug-in (2.0.0) brings Jellystat 2 with a new database
# and restores the watch history from the backup made here, with Jellystat 1's own backup feature. Jellystat 1 takes
# a key in its settings table: one is added for the minute the backup takes and the settings table is put back after.

MOVE_WORDS = ("The next update moves Jellystat to the maintained version 2, with a new database. Your watch history "
              "comes across from a backup made now, and your old database folder is kept as it is. Jellystat accounts, "
              "settings and API keys do not come across.")


def _keys_json():
    out = psql('SELECT api_keys FROM app_config WHERE "ID"=1', db=DB)
    return out or "[]"


def _set_keys(text):
    r = subprocess.run(["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-v", f"k={text}", "-d", DB, "-f", "-"],
                       input='UPDATE app_config SET api_keys=:\'k\' WHERE "ID"=1;', capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or "psql failed")


def make_backup(stamp=None):
    """Asks Jellystat 1 for its own backup and keeps a copy in BACKUP_DIR. Returns {file, size, at}; raises RuntimeError
    in words. Jellystat's key list is put back exactly as it was."""
    if psql('SELECT count(*) FROM app_config WHERE "ID"=1', db=DB) == "0":  # never set up: no history to keep
        return {"file": None, "size": 0, "at": _now()}
    before = _keys_json()
    try:
        keys = json.loads(before) if before.strip() not in ("", "null") else []
    except ValueError:
        raise RuntimeError("Jellystat's key list could not be read, so no backup was made") from None
    key = secrets.token_hex(16)
    head = {"x-api-token": key}
    _set_keys(json.dumps((keys if isinstance(keys, list) else []) + [{"name": KEY_NAME, "key": key}]))
    try:
        sb.fetch(APP + "/backup/beginBackup", headers=head, raw=True, timeout=300)
        files = [f for f in (sb.fetch(APP + "/backup/files", headers=head) or []) if isinstance(f, dict)
                 and re.match(r"^[\w.\- ]+\.jsonl?$", str(f.get("name", "")))]
        if not files:
            raise RuntimeError("Jellystat made no backup file")
        newest = max(files, key=lambda f: str(f.get("datecreated") or ""))["name"]
        body = sb.fetch(APP + "/backup/files/" + urllib.parse.quote(newest), headers=head, raw=True, timeout=300, limit=2 ** 31)
    except RuntimeError:
        raise
    except Exception as e:  # noqa: BLE001 - said in words
        raise RuntimeError(f"Jellystat did not make a backup: {e}"[:300]) from None
    finally:
        _set_keys(before if before.strip() not in ("", "null") else "[]")
    if not body:
        raise RuntimeError("Jellystat's backup is empty")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = stamp or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"jellystat-1-{stamp}{os.path.splitext(newest)[1]}"  # .jsonl for Jellystat 1.1.12, as it made it
    path = os.path.join(BACKUP_DIR, name)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(body)
    info = {"file": name, "size": len(body), "at": _now()}
    sb.keep("v1_backup", info)
    return info


def before_update(body=None):
    """POST /update/before: as every plug-in does, and, for the update to version 2, the backup first. No backup, no update."""
    ready = sb.before_update(body)
    if not ready.get("ok") or not str((body or {}).get("to", "")).startswith("2."):
        return ready
    try:
        info = make_backup()
    except Exception as e:  # noqa: BLE001
        sb._work["hold"] = 0.0
        return {"ok": False, "said": f"The update to Jellystat 2 needs a backup of your watch history first, and it could not be made: {e}. "
                                     "Nothing was changed. Start Jellystat, check it answers, and update again."[:400]}
    if not info["file"]:
        return {"ok": True, "said": f"Your Jellystat was never set up, so there is no history to back up. {MOVE_WORDS}"}
    return {"ok": True, "said": f"Backed up your watch history ({info['size'] / 1e6:,.1f} MB, {info['file']}). {MOVE_WORDS}"}


# What Starboard shows -----------------------------------------------------------------------------------------------

||||||| parent of e2b21c7 (Jellystat 2.0.0: the maintained Jellystat with a new PostgreSQL 18 database, and the old history from the 1.1.7 backup (DASH-870))
# Restore ------------------------------------------------------------------------------------------------------------

def found():
    """The files in the restore folder, newest first: [{name, size, when}]."""
    os.makedirs(RESTORE_DIR, exist_ok=True)
    out = []
    for n in os.listdir(RESTORE_DIR):
        p = os.path.join(RESTORE_DIR, n)
        if os.path.isfile(p) and not n.startswith("."):
            st = os.stat(p)
            out.append({"name": n, "size": st.st_size, "when": st.st_mtime})
    return sorted(out, key=lambda f: -f["when"])


def check_dump(path):
    """True when the file is a PostgreSQL custom-format dump pg_restore can read; else the reason, in words."""
    with open(path, "rb") as f:
        if f.read(5) != b"PGDMP":
            return "It is not a PostgreSQL backup made with pg_dump -Fc (Jellystat's own JSON backups are restored in Jellystat itself)"
    r = subprocess.run(["pg_restore", "-l", path], capture_output=True, text=True, timeout=120)
    return True if r.returncode == 0 else f"pg_restore cannot read it: {r.stderr.strip()[-200:]}"


def restore(name, stamp=None):
    """Restores one dump into a new database and swaps it in. Returns what happened, in words; raises on a problem."""
    if not NAME.match(name or "") or "/" in name or name in (".", ".."):
        raise ValueError("Give the file's name only, such as jfstat.pgdump")
    path = os.path.join(RESTORE_DIR, name)
    if not os.path.isfile(path):
        raise ValueError(f"There is no {name} in the restore folder")
    ok = check_dump(path)
    if ok is not True:
        raise ValueError(ok)
    stamp = stamp or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    work, before = f"{DB}_restore_{stamp}", f"{DB}_before_{stamp}"
    psql(f'CREATE DATABASE "{work}"')
    r = subprocess.run(["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", "-d", work, path],
                       capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        # The half-made copy is kept, renamed so it is plain what it is; the person's database was not touched.
        psql(f'ALTER DATABASE "{work}" RENAME TO "{DB}_failed_{stamp}"')
        raise RuntimeError(f"The backup did not restore, so nothing was changed: {r.stderr.strip()[-200:]}")
    tables = psql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'", db=work)
    # Swap: Jellystat holds connections, so they are closed just before each rename; it connects again by itself.
    for _ in range(10):
        try:
            psql(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('{DB}', '{work}') AND pid <> pg_backend_pid();"
                 f' ALTER DATABASE "{DB}" RENAME TO "{before}";')
            break
        except RuntimeError:
            time.sleep(1)
    else:
        raise RuntimeError(f"Jellystat kept its database busy. The backup is ready in {work}; turn off the plug-in and try again")
    psql(f'ALTER DATABASE "{work}" RENAME TO "{DB}"')
    return (f"Restored {name} ({tables} tables). Your database before it is kept as {before}. "
            "Turn off and turn on Jellystat if its pages still show the old figures.")


def restore_in_background():
    name = str(sb.setting("restore_file", "") or "").strip()
    if not name:
        return {"said": "Enter the file's name in 'Backup file to restore' first"}
    if not _lock.acquire(blocking=False):
        return {"said": "A restore is already running"}

    def run():
        try:
            with sb.working("restoring a backup"):  # an update waits for it, or is refused (plug-in API 1.14)
                sb.keep("restore", {"state": "running", "said": f"Restoring {name}…", "at": _now()})
                sb.keep("restore", {"state": "ok", "said": restore(name), "at": _now()})
        except Exception as e:  # noqa: BLE001 - said on the restore screen
            sb.keep("restore", {"state": "problem", "said": str(e)[:300], "at": _now()})
        finally:
            _lock.release()
    threading.Thread(target=run, daemon=True).start()
    return {"said": f"Restoring {name}. The Restore page says when it is done."}


# The backup made before the move to version 2 (1.1.7) -------------------------------------------------------------
# Jellystat 1 is no longer developed. The next version of this plug-in (2.0.0) brings Jellystat 2 with a new database
# and restores the watch history from the backup made here, with Jellystat 1's own backup feature. Jellystat 1 takes
# a key in its settings table: one is added for the minute the backup takes and the settings table is put back after.

MOVE_WORDS = ("The next update moves Jellystat to the maintained version 2, with a new database. Your watch history "
              "comes across from a backup made now, and your old database folder is kept as it is. Jellystat accounts, "
              "settings and API keys do not come across.")


def _keys_json():
    out = psql('SELECT api_keys FROM app_config WHERE "ID"=1', db=DB)
    return out or "[]"


def _set_keys(text):
    r = subprocess.run(["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-v", f"k={text}", "-d", DB, "-f", "-"],
                       input='UPDATE app_config SET api_keys=:\'k\' WHERE "ID"=1;', capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or "psql failed")


def make_backup(stamp=None):
    """Asks Jellystat 1 for its own backup and keeps a copy in BACKUP_DIR. Returns {file, size, at}; raises RuntimeError
    in words. Jellystat's key list is put back exactly as it was."""
    if psql('SELECT count(*) FROM app_config WHERE "ID"=1', db=DB) == "0":  # never set up: no history to keep
        return {"file": None, "size": 0, "at": _now()}
    before = _keys_json()
    try:
        keys = json.loads(before) if before.strip() not in ("", "null") else []
    except ValueError:
        raise RuntimeError("Jellystat's key list could not be read, so no backup was made") from None
    key = secrets.token_hex(16)
    head = {"x-api-token": key}
    _set_keys(json.dumps((keys if isinstance(keys, list) else []) + [{"name": KEY_NAME, "key": key}]))
    try:
        sb.fetch(APP + "/backup/beginBackup", headers=head, raw=True, timeout=300)
        files = [f for f in (sb.fetch(APP + "/backup/files", headers=head) or []) if isinstance(f, dict)
                 and re.match(r"^[\w.\- ]+\.jsonl?$", str(f.get("name", "")))]
        if not files:
            raise RuntimeError("Jellystat made no backup file")
        newest = max(files, key=lambda f: str(f.get("datecreated") or ""))["name"]
        body = sb.fetch(APP + "/backup/files/" + urllib.parse.quote(newest), headers=head, raw=True, timeout=300, limit=2 ** 31)
    except RuntimeError:
        raise
    except Exception as e:  # noqa: BLE001 - said in words
        raise RuntimeError(f"Jellystat did not make a backup: {e}"[:300]) from None
    finally:
        _set_keys(before if before.strip() not in ("", "null") else "[]")
    if not body:
        raise RuntimeError("Jellystat's backup is empty")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = stamp or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"jellystat-1-{stamp}.json"
    path = os.path.join(BACKUP_DIR, name)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(body)
    info = {"file": name, "size": len(body), "at": _now()}
    sb.keep("v1_backup", info)
    return info


def before_update(body=None):
    """POST /update/before: as every plug-in does, and, for the update to version 2, the backup first. No backup, no update."""
    ready = sb.before_update(body)
    if not ready.get("ok") or not str((body or {}).get("to", "")).startswith("2."):
        return ready
    try:
        info = make_backup()
    except Exception as e:  # noqa: BLE001
        sb._work["hold"] = 0.0
        return {"ok": False, "said": f"The update to Jellystat 2 needs a backup of your watch history first, and it could not be made: {e}. "
                                     "Nothing was changed. Start Jellystat, check it answers, and update again."[:400]}
    if not info["file"]:
        return {"ok": True, "said": f"Your Jellystat was never set up, so there is no history to back up. {MOVE_WORDS}"}
    return {"ok": True, "said": f"Backed up your watch history ({info['size'] / 1e6:,.1f} MB, {info['file']}). {MOVE_WORDS}"}


# What Starboard shows -----------------------------------------------------------------------------------------------

=======
>>>>>>> e2b21c7 (Jellystat 2.0.0: the maintained Jellystat with a new PostgreSQL 18 database, and the old history from the 1.1.7 backup (DASH-870))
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
