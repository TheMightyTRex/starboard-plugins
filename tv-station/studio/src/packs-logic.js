// Plain functions of the Broadcast packs and Media library views. No page, no network. Tested in test/packs.test.jsx.
export const PACK_FILTERS = [
  { id: "all", label: "All packs" },
  { id: "own", label: "My own" },
  { id: "example", label: "Example" },
  { id: "channel", label: "For one channel" },
  { id: "handoff", label: "Waiting in the hand-off folder" },
];
export const KIND_WORDS = { own: "My own", example: "Example", channel: "For one channel", handoff: "Hand-off" };

export const PACK_TABS = [
  { id: "theme", label: "Theme and background" },
  { id: "logo", label: "Logo and overlays" },
  { id: "animations", label: "Animations" },
  { id: "audio", label: "Audio and files" },
];

export function filterPacks(packs, handoff, { q = "", kind = "all" } = {}) {
  const all = [...packs, ...handoff];
  const text = q.trim().toLowerCase();
  return all.filter((p) => (kind === "all" || p.kind === kind) && (!text || `${p.name} ${p.summary}`.toLowerCase().includes(text)));
}

export function guardWords(g) {
  if (!g) return "Not checked yet";
  if (g.ok) return "Checked: no flashing, sound at -23 LUFS";
  if (g.loudness?.length) return "Checked: a sound is too far from -23 LUFS";
  return "Checked: a flashing warning";
}

export function guardTone(g) {
  return !g ? "muted" : g.ok ? "success" : "warning";
}

export function usedWords(used) {
  if (!used || used.length === 0) return "Not used by a network or channel yet";
  return `Used by ${used.map((u) => u.name).join(", ")}`;
}

// The choices for one network or channel. A network picks a pack or none; a channel follows its network, uses none, or has its own.
export function networkOptions(packs) {
  return [{ value: "", label: "None: the channel name in the corner" }, ...packs.map((p) => ({ value: p.id, label: p.name }))];
}

export function channelOptions(ch, net, tierShown) {
  const follow = tierShown ? `Follow ${net?.name || "its network"}` : "Follow the station";
  const out = [{ value: "", label: `${follow}: ${net?.pack_name || "None chosen"}` }, { value: "none", label: "No pack: the channel name in the corner" }];
  if (ch.own_pack) out.push({ value: "own", label: "Its own pack" });
  return out;
}

export const FLASH_WARNING = /^This design has a flashing warning/;

export function secondsOf(text) {
  const m = /^\s*(\d{1,3}):([0-5]\d)\s*$/.exec(String(text ?? ""));
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

export function clock(seconds) {
  const s = Math.max(0, Math.round(Number(seconds) || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

// The sentence under the trimmer: what plays, in words.
export function trimSummary(from, to, length) {
  const a = secondsOf(from), b = secondsOf(to);
  if (a === null || b === null) return "Enter both times as minutes and seconds, for example 0:12.";
  if (b <= a) return "To must be after From.";
  return `Plays ${clock(a)} to ${clock(b)}, ${b - a} seconds, of a track that is ${clock(length)} long.`;
}

export function windowOf(from, to, length) {
  const a = secondsOf(from), b = secondsOf(to);
  if (a === null || b === null || !length || b <= a) return { start: 0, size: 0 };
  return { start: Math.min(100, (a / length) * 100), size: Math.min(100 - (a / length) * 100, ((b - a) / length) * 100) };
}

export const MEDIA_SORTS = [{ value: "name", label: "Name" }, { value: "length", label: "Length" }, { value: "added", label: "Date added" }, { value: "plays", label: "Times played" }, { value: "last", label: "Last played" }, { value: "size", label: "Size" }];

export function sizeWords(bytes) {
  if (bytes === null || bytes === undefined) return "Not on disk";
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export function playedWords(plays, last) {
  if (!plays) return "Not played yet";
  return `${plays} time${plays === 1 ? "" : "s"}`;
}

export function lastWords(last) {
  if (!last) return "Never";
  return new Date(last * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function folderState(row) {
  if (row.renamed) return `The channel was renamed. Make the folders copies ${row.recorded} to ${row.folder}`;
  if (row.missing.length) return `Missing: ${row.missing.join(", ")}`;
  return "In order";
}

export const bucketHref = (id) => `#/media/${id}`;

export function queryOf(o) {
  return Object.entries(o).filter(([, v]) => v !== "" && v !== undefined && v !== null).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join("&");
}
