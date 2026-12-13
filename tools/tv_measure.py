#!/usr/bin/env python3
"""Measures the TV channel plug-in before and after a change (lightweight rule): idle memory (resident set) of the real
app.py with a made-up Jellyfin, the time to answer its pages, and the size of what the browser loads.
Usage: python3 tools/tv_measure.py [PORT]  (prints one JSON line). Run it through /mnt/pool/build-cache/heavy-run-wt2."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 18799
HERE = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(prefix="tvm-")
log = open(os.path.join(work, "server.log"), "w")
proc = subprocess.Popen([sys.executable, os.path.join(HERE, "tv_a11y", "serve.py"), str(PORT), os.path.join(work, "data")], stdout=log, stderr=subprocess.STDOUT)
try:
    token = ""
    for _ in range(60):
        time.sleep(0.5)
        text = open(os.path.join(work, "server.log")).read()
        if "READY" in text:
            token = [ln.split()[1] for ln in text.splitlines() if ln.startswith("token ")][0]
            break
    base = f"http://127.0.0.1:{PORT}/t/{token}"

    def rss():
        for ln in open(f"/proc/{proc.pid}/status"):
            if ln.startswith("VmRSS"):
                return int(ln.split()[1]) // 1024

    def get(path):
        t = time.perf_counter()
        try:
            with urllib.request.urlopen(base + path, timeout=20) as r:
                body = r.read()
                return len(body), round((time.perf_counter() - t) * 1000, 1)
        except Exception:  # noqa: BLE001 - a missing page is simply not measured
            return None
    idle = rss()
    out = {"rss_idle_mb": idle, "pages": {}}
    for name, parts in {"schedule page (old)": ["grid", "grid/grid.js", "grid/grid.css", "grid/tokens.css", "grid/components.css"],
                        "studio (new)": ["studio", "studio/assets/studio.js", "studio/assets/studio.css", "studio/assets/tokens.css", "studio/assets/components.css"]}.items():
        sizes, times = [], []
        for p in parts:
            got = get("/" + p)
            if got:
                sizes.append(got[0]); times.append(got[1])
        if sizes:
            out["pages"][name] = {"files": len(sizes), "bytes": sum(sizes), "ms_total": round(sum(times), 1)}
    for _ in range(50):
        get("/studio/api/model")
    out["rss_after_50_api_calls_mb"] = rss()
    print(json.dumps(out))
finally:
    proc.terminate()
