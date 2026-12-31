"""The local weather for the top of the hour, from Open-Meteo (no key). One forecast request is kept for 30 minutes, and the
place is looked up once and kept. The place name goes to Open-Meteo's lookup and its forecast, and nowhere else.
A failure says nothing on air: text() gives "" and error says why, for the page."""
import time
import urllib.parse

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&format=json&name="
FORECAST = ("https://api.open-meteo.com/v1/forecast?current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max&timezone=auto&forecast_days=1&latitude={lat}&longitude={lon}")
KEEP = 30 * 60
WORDS = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy", 51: "drizzly", 53: "drizzly", 55: "drizzly",
         56: "drizzly", 57: "drizzly", 61: "rainy", 63: "rainy", 65: "rainy with heavy rain", 66: "rainy", 67: "rainy", 71: "snowy", 73: "snowy",
         75: "snowy with heavy snow", 77: "snowy", 80: "showery", 81: "showery", 82: "showery with heavy showers", 85: "snowy", 86: "snowy",
         95: "stormy", 96: "stormy", 99: "stormy"}


def degrees(n):
    n = round(n)
    return "zero" if n == 0 else (f"minus {abs(n)}" if n < 0 else str(n))


class Weather:
    def __init__(self, fetch, now=time.time):
        self.fetch, self.now = fetch, now
        self.places, self.forecast = {}, {}
        self.error = ""

    def place(self, name):
        key = str(name).strip().lower()
        if key not in self.places:
            got = self.fetch(GEOCODE + urllib.parse.quote(str(name).strip()[:80]), timeout=6)
            r = (got or {}).get("results") or []
            if not r:
                raise LookupError(f"Open-Meteo does not know a place called {str(name).strip()[:40]}")
            self.places[key] = (r[0]["latitude"], r[0]["longitude"], r[0].get("name") or str(name).strip())
        return self.places[key]

    def refresh(self, name):
        """Fetches when the kept forecast is older than 30 minutes. Call from a background thread, never while planning."""
        key = str(name).strip().lower()
        at, _ = self.forecast.get(key, (None, None))
        if at is not None and self.now() - at < KEEP:
            return
        try:
            lat, lon, shown = self.place(name)
            got = self.fetch(FORECAST.format(lat=lat, lon=lon), timeout=6)
            cur, day = got["current"], got["daily"]
            self.forecast[key] = (self.now(), {"place": shown, "now": cur["temperature_2m"], "code": cur["weather_code"], "high": day["temperature_2m_max"][0],
                                               "low": day["temperature_2m_min"][0], "rain": (day.get("precipitation_probability_max") or [0])[0] or 0})
            self.error = ""
        except Exception as e:  # noqa: BLE001
            self.error = "The weather could not be read: " + str(e)[:100]

    def text(self, name):
        """What is said, from what is kept (never from the network), or ""."""
        at, f = self.forecast.get(str(name).strip().lower(), (0, None))
        if not f or self.now() - at > 2 * KEEP:
            return ""
        out = f"The weather in {f['place']}: {WORDS.get(f['code'], 'unsettled')}, {degrees(f['now'])} degrees. Today, a high of {degrees(f['high'])} and a low of {degrees(f['low'])}"
        if f["rain"] >= 30:
            out += f", with a {round(f['rain'])} percent chance of rain"
        return out + "."
