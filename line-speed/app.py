"""Line speed: Tests your internet download speed once a night, at 04:00 unless you choose another hour, and keeps a week of results."""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from sbplugin import AGENT, API, API_SOCKET, _SocketConnection, _key, band, every, fetch, keep, last_error, remember, serve, setting

TEST_FILE = "https://speed.cloudflare.com/__down?bytes={}"
CHUNK = 256 * 1024


def report(task, body):
    """One report on a task to Starboard (plug-in API 1.32), through its socket when there is one. Progress is a courtesy:
    a report that does not reach Starboard never stops the test."""
    path = urllib.parse.urlsplit(urllib.parse.urljoin(API, f"plugin/tasks/{task}")).path
    headers = {"Authorization": f"Bearer {_key()}", "Content-Type": "application/json", "User-Agent": AGENT}
    try:
        if API_SOCKET and os.path.exists(API_SOCKET):
            c = _SocketConnection(API_SOCKET, 15)
            try:
                c.request("POST", path, body=json.dumps(body), headers=headers)
                c.getresponse().read()
            finally:
                c.close()
        else:
            fetch(urllib.parse.urljoin(API, f"plugin/tasks/{task}"), headers, data=body, method="POST")
    except Exception:  # noqa: BLE001 - see above
        pass


def steps(download, keep_it):
    return [{"id": "download", "label": "Download the test file", "state": download},
            {"id": "keep", "label": "Keep the result", "state": keep_it}]


def run(task=None):
    """Downloads the test file in pieces, reporting how much has come every 2 seconds when it is a task."""
    megabytes = int(setting("megabytes", 25))
    size = megabytes * 1_000_000
    started = last = time.monotonic()
    got = 0
    try:
        req = urllib.request.Request(TEST_FILE.format(size), headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=120) as r:  # one fixed https address  # nosec B310
            while got <= size:
                piece = r.read(CHUNK)
                if not piece:
                    break
                got += len(piece)
                if task and time.monotonic() - last >= 2:
                    last = time.monotonic()
                    report(task, {"steps": steps("running", "waiting"), "now": f"Downloaded {got // 1_000_000} of {megabytes} MB",
                                  "done": min(got // 1_000_000, megabytes), "total": megabytes})
    except Exception as e:  # noqa: BLE001 - said on the task and the card
        if task:
            report(task, {"steps": steps("failed", "skipped"), "log": [f"The test file did not download: {e}"[:300]],
                          "finished": True, "ok": False, "said": "The test did not finish. The line may be down"})
        raise
    mbps = round(got * 8 / (time.monotonic() - started) / 1_000_000, 1)
    runs = (remember("runs", []) + [{"at": time.time(), "mbps": mbps}])[-14:]
    keep("runs", runs)
    if task:
        report(task, {"steps": steps("done", "done"), "done": megabytes, "total": megabytes,
                      "log": [f"{got // 1_000_000} MB in {time.monotonic() - started:.1f} seconds"],
                      "finished": True, "ok": True, "said": f"{mbps} Mbps"})
    return mbps


def test(body=None):
    """Test now. From Starboard with plug-in API 1.32 the body holds a task id: the test runs on its own and reports its
    progress, and the answer names the task at once. An older Starboard sends no id and waits for the result."""
    task = (body or {}).get("task") if isinstance(body, dict) else None
    if isinstance(task, str) and task.isalnum() and len(task) <= 64:
        threading.Thread(target=lambda: _quiet(run, task), daemon=True).start()
        return {"task": task, "said": "Testing the line speed"}
    return {"said": f"{run()} Mbps"}


def _quiet(fn, *a):
    try:
        fn(*a)
    except Exception:  # noqa: BLE001 - the task already said so
        pass


def nightly():
    runs = remember("runs", [])
    today = time.strftime("%Y-%m-%d")
    if time.localtime().tm_hour == int(setting("hour", 4)) and not any(time.strftime("%Y-%m-%d", time.localtime(r["at"])) == today for r in runs):
        run()


def next_test():
    return f"Next test at {int(setting('hour', 4)):02d}:00"


def card():
    runs = remember("runs", [])
    if not runs:
        err = last_error()
        return band({"value": 0, "label": "Mbps", "note": err or f"Not tested yet. {next_test()}"}, "problem" if err else "scheduled")
    r = runs[-1]
    return band({"value": r["mbps"], "label": "Mbps", "note": time.strftime("%a %H:%M", time.localtime(r["at"]))}, "ok", r["at"])


def week():
    runs = remember("runs", [])
    items = [{"title": f"{r['mbps']} Mbps", "detail": time.strftime("%A %d %b, %H:%M", time.localtime(r["at"]))} for r in reversed(runs[-7:])]
    if not items:
        return band({"items": [{"title": "Not tested yet", "detail": next_test()}]}, "scheduled")
    return band({"items": items}, "ok", runs[-1]["at"])


every(600, nightly)
serve({"/card": card, "/week": week, ("POST", "/test"): test})
