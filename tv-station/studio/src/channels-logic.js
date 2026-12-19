// Plain functions for managing channels (DASH-772): the words, the checks and the filters. No page, no network. Tested in test/channels.test.jsx.

export const FILTER_FROM = 9; // a list of this many channels or more gets a search box and a filter

export const countWords = (n, on) => `${n} channel${n === 1 ? "" : "s"}, ${on} on air.`;
export const sourcesWords = (n) => `${n} source${n === 1 ? "" : "s"}`;

// A channel without a number of its own takes its place from the First channel number in Station settings.
export function numbersFor(channels, first) {
  return channels.map((c, i) => ({ ...c, number: c.number_set ? c.number_set : first + i }));
}

export function moveWords(name, place, total, number, set) {
  return `${name} is now in place ${place} of ${total}. ${set ? `Its number stays ${number}` : `Its number is ${number}`}. Saved.`;
}

// What to say when a move cannot go further.
export function endWords(name, dir) {
  return dir === "up" ? `${name} is already first.` : `${name} is already last.`;
}

export function filterChannels(channels, q, kind) {
  const text = String(q || "").trim().toLowerCase();
  return channels.filter((c) => (!text || c.name.toLowerCase().includes(text)) && (kind === "all" || (kind === "on") === c.on));
}

export function nameProblem(raw) {
  return String(raw || "").trim() ? "" : "Give the channel a name";
}

// The number a person typed: "" means by its place. Returns the problem in words, or "".
export function numberProblem(raw, channels, self) {
  const v = String(raw ?? "").trim();
  if (!v) return "";
  if (!/^[0-9]{1,4}$/.test(v) || Number(v) < 1) return "Use a whole number from 1 to 9999, or leave it empty";
  const other = channels.find((c) => c.id !== self && c.number === Number(v));
  return other ? `${v} is already used by ${other.name}. Choose another number, or leave it empty.` : "";
}

export const KIND_ICON = { series: "tv", film: "film", collection: "library", playlist: "list", genre: "tags", decade: "calendar" };

export function pickerCount(total, shown, kindWord, q) {
  const k = kindWord.toLowerCase();
  if (q) return `${total} ${k} match.`;
  return `${total} ${k} in the library${shown < total ? `, ${shown} shown` : ""}.`;
}

export function tickedWords(n) {
  return n === 1 ? "1 ticked" : `${n} ticked`;
}

// The line under What it shows.
export function sourcesLine(sources) {
  const gone = sources.filter((s) => s.missing).length;
  return `${sourcesWords(sources.length)}${gone ? `, ${gone} not found in the library. Remove ${gone === 1 ? "it" : "them"}, or check Jellyfin` : ""}.`;
}

export const sourceLabel = (s) => `${s.kind_word}: ${s.name}`;

// Rules (DASH-844): what is wrong with a rule's value before it is sent, in words, and how many rules a channel has.
export function ruleProblem(spec, value) {
  const v = String(value ?? "").trim();
  if (spec.kind === "choice") return "";
  if (spec.kind === "number") {
    if (!/^\d+$/.test(v) || Number(v) < spec.min || Number(v) > spec.max) return `Enter a whole number of ${spec.unit} from ${spec.min} to ${spec.max}`;
    return "";
  }
  return v.replace(/,/g, "").trim() ? "" : `Enter the ${spec.label.toLowerCase()}`;
}

export function rulesLine(n, match) {
  if (!n) return "No rules: the channel shows everything in its list.";
  if (n === 1) return "1 rule: the channel shows only what matches it.";
  return `${n} rules: the channel shows what matches ${match === "any" ? "any of them" : "every one"}.`;
}
