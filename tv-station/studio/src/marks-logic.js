// Plain functions of the break marks panel (DASH-539, phase 4b) and the video address adverts (DASH-544). No page, no network.
// The same rules as marks.py, so the page can say what is wrong before anything is sent; the plug-in checks again.

// A typed time as seconds: "12:30" (minutes and seconds), "1:05:00" (hours, minutes and seconds) or "750" (seconds). null if unreadable.
export function secondsIn(text) {
  const t = String(text ?? "").trim().replace(/\./g, ":");
  if (!/^\d{1,5}(:\d{1,2}){0,2}$/.test(t)) return null;
  const parts = t.split(":").map(Number);
  if (parts.slice(1).some((p) => p > 59)) return null;
  return parts.reduce((a, p) => a * 60 + p, 0);
}

// Seconds as a clock: 750 is 12:30, 3900 is 1:05:00.
export function markClock(seconds) {
  const s = Math.round(Number(seconds) || 0);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  const two = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(x)}` : `${m}:${two(x)}`;
}

// Seconds as words for the status line: "12 minutes 30 seconds in".
export function markSpoken(seconds) {
  const s = Math.round(Number(seconds) || 0);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  const bits = [];
  const n = (v, w) => `${v} ${w}${v === 1 ? "" : "s"}`;
  if (h) bits.push(n(h, "hour"));
  if (m) bits.push(n(m, "minute"));
  if (x || !bits.length) bits.push(n(x, "second"));
  return `${bits.join(" ")} in`;
}

// What is wrong with a new or moved mark, in the plug-in's words, or "" when it can be kept. `others` are the marks it must keep clear of.
export function markProblem(at, others, info) {
  if (at === null) return "Enter the time as minutes and seconds, such as 12:30, or hours, minutes and seconds, such as 1:05:00";
  if (at < info.edge) return `A break cannot start in the first minute. Enter a time after ${markClock(info.edge)}`;
  if (at > info.length - info.edge) return `A break cannot start in the last minute. Enter a time before ${markClock(info.length - info.edge)}`;
  const near = others.find((o) => Math.abs(o - at) < info.apart);
  if (near !== undefined) return `That is less than 2 minutes from the break at ${markClock(near)}. Choose another time`;
  if (others.length >= info.most) return `A programme can have up to ${info.most} breaks`;
  return "";
}

// The programme cut at its breaks, as shares of 100 for the picture.
export function markParts(length, places) {
  if (!(length > 0)) return [];
  const out = [];
  let last = 0;
  [...places].sort((a, b) => a - b).forEach((p, i) => {
    out.push({ kind: "part", share: (100 * (p - last)) / length, n: i + 1 });
    out.push({ kind: "break", at: p, n: i + 1 });
    last = p;
  });
  out.push({ kind: "part", share: (100 * (length - last)) / length, n: places.length + 1 });
  return out;
}

// A pointer position on the programme bar as seconds, to the nearest 5.
export function secondsAt(x, width, length) {
  if (!(width > 0)) return 0;
  const share = Math.min(1, Math.max(0, x / width));
  return Math.round((share * length) / 5) * 5;
}

// What the marks panel says about where the breaks come from.
export function marksSummary(info) {
  const n = info.manual.length;
  if (n) return `${n} break${n === 1 ? "" : "s"} marked by hand. They replace the automatic places.`;
  if (info.auto.length) return `No marks yet. The channel puts ${info.auto.length} break${info.auto.length === 1 ? "" : "s"} here automatically (${info.how.toLowerCase()}).`;
  return info.searched || info.how === "At set times" ? "No marks yet, and no automatic place is found for this programme." : "No marks yet. The automatic places are found in the next quiet hours.";
}

// A YouTube address as its video id, or the plug-in's words for what is wrong (Vimeo and other sites by name).
export function videoProblem(url) {
  const u = String(url || "").trim();
  if (!u) return "Enter a YouTube address, such as https://www.youtube.com/watch?v=...";
  if (/^https?:\/\/(www\.|player\.)?vimeo\.com\//i.test(u)) return "Youtarr fetches YouTube videos only, so a Vimeo address cannot be added. Download the video yourself and add it as a file";
  if (/^https?:\/\/(www\.|m\.|music\.)?(youtube\.com\/(watch\?(.*&)?v=|shorts\/|embed\/|live\/)|youtu\.be\/)[A-Za-z0-9_-]{11}([?&#/].*)?$/.test(u)) return "";
  if (/youtube\.com\/(playlist|channel\/|@)|[?&]list=/.test(u)) return "That is a playlist or a channel. Enter the address of one video";
  return "That is not a YouTube video address. Enter one such as https://www.youtube.com/watch?v=...";
}
