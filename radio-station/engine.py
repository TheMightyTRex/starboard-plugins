"""The live stream. While anyone listens, items from the planner are decoded one after another into one steady stream of
sound, kept to the clock, and encoded to MP3 for the listeners. When nobody listens it stops and costs nothing.

The planner is asked for each item when the one before has ended, with the exact time that point is on the station's
clock, so the top of the hour is planned from where the sound really is."""
import os
import shutil
import subprocess
import tempfile
import threading
import time

import render

RATE, BYTES = render.RATE, render.RATE * 4  # 16 bit stereo: bytes in a second
CHUNK = 16384
LEAD = 1.5  # seconds the sound may run ahead of the clock


class Hub:
    """The listeners: each has a small queue of chunks; one that falls too far behind is dropped."""

    def __init__(self, most=16):
        self.lock, self.queues, self.most = threading.Lock(), {}, most
        self.changed = threading.Event()

    def join(self):
        with self.lock:
            if len(self.queues) >= self.most:
                return None
            q, key = [], object()
            self.queues[key] = (q, threading.Event())
        self.changed.set()
        return key

    def leave(self, key):
        with self.lock:
            self.queues.pop(key, None)

    def count(self):
        with self.lock:
            return len(self.queues)

    def push(self, data):
        with self.lock:
            for key, (q, ev) in list(self.queues.items()):
                q.append(data)
                if len(q) > 400:  # about 25 seconds behind: let it go
                    del self.queues[key]
                ev.set()

    def get(self, key, timeout=5):
        with self.lock:
            entry = self.queues.get(key)
        if not entry:
            return None
        q, ev = entry
        if not q:
            ev.wait(timeout)
            ev.clear()
        with self.lock:
            return q.pop(0) if q else b""


def decode_command(path):
    return ["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vn", "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-"]


def encode_command(kbps=128):
    return ["ffmpeg", "-nostdin", "-v", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3", "-"]


class Engine:
    def __init__(self, make_planner, speak_fn, hub=None, clock=time.time, sleep=time.sleep, realtime=True, workdir=None):
        """make_planner() -> Planner (built from the settings when the stream starts). speak_fn(text, out) -> seconds."""
        self.make_planner, self.speak, self.hub = make_planner, speak_fn, hub or Hub()
        self.clock, self.sleep, self.realtime = clock, sleep, realtime
        self.work = workdir or tempfile.mkdtemp(prefix="station-")
        self.lock = threading.Lock()
        self.current, self.upcoming, self.history, self.error = None, None, [], ""
        self.playhead = 0.0
        self.stop_flag = threading.Event()
        self.thread = None

    # The state the page shows.
    def now(self):
        with self.lock:
            return self.current

    def preview(self):
        with self.lock:
            return self.upcoming

    # Playing.
    def source(self, item):
        if item["kind"] == "hour":
            return render.render_hour(item, os.path.join(self.work, "hour"), self.speak)
        if item["kind"] == "liner":
            return render.render_liner(item, os.path.join(self.work, "liner"), self.speak)
        return item.get("path")

    def pcm(self, item):
        """Yields the item's sound in chunks, or silence of its length when it cannot be read."""
        path = None
        try:
            path = self.source(item)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            self.error = str(e)[:200]
        if path:
            try:
                p = subprocess.Popen(decode_command(path), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            except OSError as e:
                self.error = str(e)[:200]
                p = None
            if p:
                try:
                    got = 0
                    while True:
                        data = p.stdout.read(CHUNK)
                        if not data:
                            break
                        got += len(data)
                        yield data
                finally:
                    p.stdout.close()
                    p.kill()
                    p.wait()
                if got:
                    return
        if item["kind"] == "liner":
            return  # nothing could be spoken: no announcement, and no silence in its place
        n = int(item["len"] * BYTES) // 4 * 4  # silence for a file that would not play, so the clock holds
        while n > 0:
            yield bytes(min(CHUNK, n))
            n -= min(CHUNK, n)

    def run_items(self, planner, sink, until=None):
        """Plays items into sink(bytes) until stopped, until the playhead reaches `until`, or nobody listens."""
        t0_wall, played = None, 0.0
        while not self.stop_flag.is_set() and (until is None or self.playhead < until) and (until is not None or self.hub.count()):
            item = planner.next(self.playhead)
            with self.lock:
                self.current = {**item, "playhead": self.playhead}
                self.upcoming = None
            self.upcoming_plan = planner.fork().next(item["end"])
            with self.lock:
                self.upcoming = self.upcoming_plan
            sent = 0
            if t0_wall is None:
                t0_wall, played = self.clock(), 0.0
            for data in self.pcm(item):
                sink(data)
                sent += len(data)
                if self.realtime:
                    ahead = (played + sent / BYTES) - (self.clock() - t0_wall)
                    if ahead > LEAD:
                        self.sleep(ahead - LEAD)
                if self.stop_flag.is_set():
                    break
            secs = sent / BYTES
            played += secs
            self.playhead += secs
            self.history = (self.history + [{k: item.get(k) for k in ("kind", "title", "artist", "start")} | {"playhead": self.playhead - secs}])[-30:]

    def serve(self):
        """The thread's loop: wait for a listener, start the encoder, play, stop the encoder."""
        while not self.stop_flag.is_set():
            if not self.hub.count():
                self.hub.changed.wait(5)
                self.hub.changed.clear()
                continue
            enc = subprocess.Popen(encode_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=self.pump, args=(enc,), daemon=True).start()
            try:
                self.playhead = self.clock()
                planner = self.make_planner()
                self.run_items(planner, lambda d: (enc.stdin.write(d), enc.stdin.flush()))
            except (BrokenPipeError, OSError):
                pass
            except Exception as e:  # noqa: BLE001
                self.error = str(e)[:200]
                self.sleep(5)
            finally:
                for f in (enc.stdin, enc.stdout):
                    try:
                        f.close()
                    except OSError:
                        pass
                enc.kill()
                enc.wait()
                with self.lock:
                    self.current = self.upcoming = None

    def pump(self, enc):
        while True:
            try:
                data = enc.stdout.read(4096)
            except (ValueError, OSError):  # the encoder was closed under us
                return
            if not data:
                return
            self.hub.push(data)

    def start(self):
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_flag.set()
        self.hub.changed.set()
        shutil.rmtree(self.work, ignore_errors=True)
