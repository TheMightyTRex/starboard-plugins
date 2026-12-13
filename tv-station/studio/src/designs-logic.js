// The catalogue of designs (phase 5): plain functions for the Animations and bumpers section, its picker and the preview.

export const VIDEO = "video";
export const MOVE_WORDS = { none: "no movement", fade: "fade", left: "slide from the left", right: "slide from the right", bottom: "slide up", wipe: "wipe", grow: "grow" };
export const LOGO_AT = [["top_left", "Top left"], ["top_centre", "Top centre"], ["top_right", "Top right"], ["bottom_right", "Bottom right"]];
// The older preview's moments, for the parts that had one.
export const LEGACY_MOMENT = { start_bar: "start", during_show: "during", up_next: "up-next", break_bumper: "bumper" };
// "Logo and words for the start bar": each part's own phrase, so every disclosure has a different name.
export const LOOK_PHRASE = { start_bar: "for the start bar", during_show: "during the show", up_next: "on the up next bar", trailer_card: "on the trailer card",
  waiting: "on the waiting screen", station_ident: "on the short title clip", break_bumper: "on the break bumper" };

// The designs of one part that match what was typed: by name or by what it does, in catalogue order.
export function findDesigns(designs, area, typed) {
  const words = String(typed || "").toLowerCase().trim().split(/\s+/).filter(Boolean);
  return designs.filter((d) => d.area === area && words.every((w) => `${d.name} ${d.about}`.toLowerCase().includes(w)));
}

export function countWords(shown, typed) {
  const all = shown + 1; // your own video is always there
  if (!String(typed || "").trim()) return `${all} choices`;
  return shown === 0 ? "No design matches. Your own video is still there." : `${shown} design${shown === 1 ? "" : "s"} match, and your own video`;
}

export function byId(designs) {
  const out = {};
  for (const d of designs) out[d.id] = d;
  return out;
}

// What a part uses, in words: a design's name, your own video, or the pack's plain movement.
export function choiceName(value, ids) {
  if (value === VIDEO) return "Your own video";
  if (ids[value]) return ids[value].name;
  return "Plain movement from the pack";
}

// The tags on a choice: whether it is drawn on air, and what the stream does until it is.
export function tagsOf(value, ids, area, real = []) {
  if (value === VIDEO) return area?.video_on_air ? [{ words: "Plays on air as it is", strong: true }] : [{ words: "Preview only" }, { words: "On air: the plain movement", strong: true }];
  const d = ids[value];
  if (!d) return [{ words: "On air now", strong: true }];
  if (real.includes(d.id)) return [{ words: "Drawn on air", strong: true }];
  return [{ words: "Preview only" }, { words: area?.items?.length ? `On air: ${MOVE_WORDS[d.move]}` : "On air: as today", strong: true }];
}

// The movement the preview plays for a choice: a design's own, a still for your own video and the pack's choice.
export function moveOf(value, ids) {
  return ids[value]?.move || (value === VIDEO ? "" : "fade");
}

// Whether the preview stays still: Keep still in Display preferences, or Match my device on a device that asks for less motion.
export function keepStill(prefs, deviceReduces) {
  return prefs.motion === "on" || (prefs.motion !== "off" && Boolean(deviceReduces));
}

// Which origin a person can reset here: a channel resets its own choices, a network its own.
export function ownHere(scope, origin) {
  return origin === scope;
}

// The words of a part shown in the preview, from its look.
export function wordsOf(look) {
  const w = [];
  if (look.first) w.push({ kind: "first", text: "Tonight at 20:00" });
  if (look.title) w.push({ kind: "title", text: "Harbour lights" });
  if (look.last) w.push({ kind: "last", text: "Series 2, episode 4" });
  return w;
}
