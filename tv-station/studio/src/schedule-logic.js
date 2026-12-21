// Plain functions of the Schedule and Breaks views (DASH-699 phase 3): words, times, tab keys, rule days, the timeline. No page, no network.
export const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
export const SCHEDULE_TABS = [
  { id: "week", label: "Week grid" },
  { id: "times", label: "Shows at set times" },
  { id: "next24", label: "Next 24 hours" },
  { id: "dates", label: "By date" },
];

// Schedules by date (DASH-851): the months, a "MM-DD" from a month and a day, and what is wrong with a new one, in words.
export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const monthDay = (m, d) => `${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
export function datedProblem(name, when, taken) {
  if (!String(name || "").trim()) return { at: "dt-name", words: "Give the schedule a name, such as Christmas" };
  if (taken.some((n) => n.toLowerCase() === String(name).trim().toLowerCase())) return { at: "dt-name", words: `This channel has a schedule called ${String(name).trim()} already` };
  if (when.kind === "days" && !when.days.length) return { at: "dt-day-0", words: "Tick at least one day" };
  if (when.kind === "days" && when.days.length === 7) return { at: "dt-day-0", words: "Every day is the usual week. Tick fewer days" };
  if (when.kind === "once" && (!/^\d{4}-\d{2}-\d{2}$/.test(when.from) || !/^\d{4}-\d{2}-\d{2}$/.test(when.to))) return { at: "dt-once-from", words: "Enter the first and last dates" };
  if (when.kind === "once" && when.to < when.from) return { at: "dt-once-to", words: "The last date is before the first" };
  return null;
}
export const weekWords = (dated, variant) => (variant ? dated.find((d) => d.variant === variant)?.name || "Usual week" : "Usual week");

export const hm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
export const minutesOf = (t) => {
  const m = /^(\d{1,2}):(\d{2})$/.exec(String(t || ""));
  return m && Number(m[1]) < 24 && Number(m[2]) < 60 ? Number(m[1]) * 60 + Number(m[2]) : null;
};

// The rows of the week grid: every half hour. By default 06:00 to midnight, widened to hold any slot, or the whole day on request.
export function gridRows(slots, whole) {
  let from = whole ? 0 : 6 * 60;
  let to = 24 * 60;
  for (const s of slots) from = Math.min(from, Math.floor(s.start / 30) * 30);
  const rows = [];
  for (let m = from; m < to; m += 30) rows.push(m);
  return rows;
}

export const rowOf = (start) => Math.floor(start / 30) * 30;
export const lengthWords = (min) => (min >= 60 && min % 60 === 0 ? `${min / 60} hour${min === 60 ? "" : "s"}` : `${min} minutes`);
// The name starts with what is drawn on the slot (the title, the time and the length), then says the day.
export const slotName = (s) => `${s.title} ${hm(s.start)}, ${lengthWords(s.length)}, ${DAYS[s.day]}`;
// Voice control says the visible word: Add, or Place. The name holds it and says where.
export const addCellName = (day, m) => `Add a programme on ${DAYS[day]} at ${hm(m)}`;
export const placeCellName = (title, day, m) => `Place ${title} on ${DAYS[day]} at ${hm(m)}`;

export function pickedWords(title, s) {
  return s ? `Picked up ${title} from ${DAYS[s.day]} at ${hm(s.start)}. Choose a cell and press Enter, or Escape to cancel.`
    : `Placing ${title}. Choose a cell and press Enter, or Escape to cancel.`;
}

// Roving focus for a tab list: the key and the index it asks for, or null when the key is not one the list uses.
export function tabKey(key, index, count) {
  if (key === "ArrowRight") return (index + 1) % count;
  if (key === "ArrowLeft") return (index + count - 1) % count;
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return null;
}

export const RULE_DAYS = [
  { id: "weekdays", label: "Weekdays" },
  { id: "weekends", label: "Weekends" },
  { id: "every", label: "Every day" },
  { id: "one", label: "A specific day" },
];
export function ruleDays(choice, one) {
  if (choice === "weekdays") return [0, 1, 2, 3, 4];
  if (choice === "weekends") return [5, 6];
  if (choice === "every") return [0, 1, 2, 3, 4, 5, 6];
  return [Number(one) || 0];
}
// A slot's programme: the film or series the flag is kept for.
export const programmeOf = (s) => String(s.ref || "").replace(/^[sf]:/, "");
export const unique = (list, key) => [...new Map(list.map((x) => [key(x), x])).values()];

export const START_MODES = [
  { value: "first", label: "From the first episode" },
  { value: "unwatched", label: "From the next not watched" },
  { value: "episode", label: "From a chosen episode" },
];

// The break timeline: each piece as a share of the break, in whole percentages that add to 100 (the last takes what rounding leaves).
export function shares(pieces, total) {
  if (!pieces.length || !total) return [];
  const out = pieces.map((p) => Math.max(1, Math.round((p.seconds / total) * 100)));
  const drift = out.reduce((a, b) => a + b, 0) - 100;
  const big = out.indexOf(Math.max(...out));
  out[big] = Math.max(1, out[big] - drift);
  return out;
}
export const secondsWords = (s) => {
  const n = Math.round(s);
  const m = Math.floor(n / 60);
  const r = n % 60;
  return m && r ? `${m} minute${m === 1 ? "" : "s"} ${r} seconds` : m ? `${m} minute${m === 1 ? "" : "s"}` : `${r} seconds`;
};
const clock = (s) => `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, "0")}`;
// The numbered text legend: it says everything the bar shows.
export function legend(pieces) {
  return pieces.map((p, i) => {
    const count = p.counts_to ? `, the clock counts down to ${clock(p.counts_to)} after the end of this piece` : "";
    return `${i + 1}. ${p.label}, ${clock(p.start)} to ${clock(p.start + p.seconds)} (${secondsWords(p.seconds)})${p.elastic ? ", takes the time that is left" : ""}${count}`;
  });
}
export function previewSummary(col, grid) {
  const p = col.preview;
  const out = `${col.name}: ${p.pieces.length} piece${p.pieces.length === 1 ? "" : "s"} in a break of ${secondsWords(p.budget)}`;
  return p.left_out.length ? `${out}. Left out so the programme starts on time: ${p.left_out.join(", ")}.` : `${out}.`;
}
export const KIND_TONE = { bumper: 1, ident: 2, promo: 3, other_promo: 3, coming_promo: 3, adverts: 4, psa: 5, holding: 6, back_soon: 6, fill: 6 };
// Each tone's kind in the design system's break timeline (its colour and its edge).
export const TIMELINE_KIND = ["promo", "bumper", "ident", "promo", "advert", "announcement", "filler"];
