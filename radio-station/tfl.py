"""London transport status for the top of the hour, from Transport for London's open Unified API: the tube, the DLR, the
Overground and the Elizabeth line. Only lines with a problem are named; nothing is said when the service is good. One request is
kept for 3 minutes. A key is optional and is sent only to TfL. A failure says nothing on air: text() gives "" and error says why."""
import time
import urllib.parse

URL = "https://api.tfl.gov.uk/Line/Mode/tube,dlr,overground,elizabeth-line/Status"
KEEP = 3 * 60
GOOD = 10  # TfL's severity for "Good Service"
MOST_NAMED = 5


class Tfl:
    def __init__(self, fetch, key=lambda: "", now=time.time):
        self.fetch, self.key, self.now = fetch, key, now
        self.at, self.lines = 0, None
        self.error = ""

    def refresh(self):
        if self.lines is not None and self.now() - self.at < KEEP:
            return
        try:
            key = str(self.key() or "").strip()
            got = self.fetch(URL + ("?app_key=" + urllib.parse.quote(key, safe="") if key else ""), timeout=6)
            lines = []
            for line in got:
                worst = min((s.get("statusSeverity", GOOD) for s in line.get("lineStatuses") or []), default=GOOD)
                if worst < GOOD:
                    why = next(s["statusSeverityDescription"] for s in line["lineStatuses"] if s.get("statusSeverity") == worst)
                    lines.append((worst, line["name"].replace("&", "and"), why.lower()))
            self.lines, self.at, self.error = sorted(lines), self.now(), ""
        except Exception as e:  # noqa: BLE001
            self.error = "The transport status could not be read: " + str(e)[:100]

    def text(self):
        if not self.lines or self.now() - self.at > 3 * KEEP:
            return ""
        named = [f"the {n} line, {w}" for _, n, w in self.lines[:MOST_NAMED]]
        more = len(self.lines) - len(named)
        return "Transport update: " + "; ".join(named) + (f"; and {more} more {'line has' if more == 1 else 'lines have'} problems" if more else "") + "."
