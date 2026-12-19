// Plain functions of the studio: no page, no network. Tested in test/logic.test.jsx.

export const AREAS = [
  { id: "networks", label: "Networks and channels", href: "#/" },
  { id: "schedule", label: "Schedule", href: "#/schedule" },
  { id: "packs", label: "Broadcast packs", href: "#/packs" },
  { id: "media", label: "Media library", href: "#/media" },
  { id: "settings", label: "Station settings", href: "#/settings" },
];

export const CHANNEL_SECTIONS = [
  { id: "basics", label: "Basics" },
  { id: "shows", label: "What it shows" },
  { id: "lineup", label: "Line-up and timing" },
  { id: "branding", label: "Branding and overlays" },
  { id: "animations", label: "Animations and bumpers" },
  { id: "breaks", label: "Breaks" },
  { id: "playback", label: "Sound and subtitles" },
  { id: "troubleshoot", label: "Troubleshoot" },
];

export const NETWORK_SECTIONS = CHANNEL_SECTIONS.filter((s) => s.id === "branding" || s.id === "animations");

// Where a value comes from, in words. A station with one network calls the network "Station": its defaults are in Station settings.
export function originWords(scope, origin, networkShown) {
  if (origin === "channel") return "Channel override";
  if (origin === "network") return scope === "network" ? "Network setting" : networkShown ? "Network default" : "Station default";
  return "Pack default";
}

// The reset shows only where this level has its own value.
export function canReset(scope, origin) {
  return (scope === "channel" && origin === "channel") || (scope === "network" && origin === "network");
}

export function resetName(label) {
  return `Reset ${label.charAt(0).toLowerCase()}${label.slice(1)}`;
}

// The value of a field as the control holds it: switches true or false, the rest as text.
export function controlValue(field, value) {
  if (field.kind === "switch") return value === true || String(value).toLowerCase() === "true";
  return value === null || value === undefined ? "" : String(value);
}

// What the API takes for a control's value.
export function apiValue(field, raw) {
  if (field.kind === "switch") return Boolean(raw);
  if (field.kind === "number") return Number.parseInt(raw, 10);
  return String(raw);
}

export function numberProblem(field, raw) {
  const n = Number(raw);
  if (raw === "" || !Number.isInteger(n)) return `${field.label}: enter a whole number`;
  if (n < field.min || n > field.max) return `${field.label}: enter a number from ${field.min} to ${field.max}`;
  return "";
}

export function fieldsOf(fields, section) {
  return fields.filter((f) => f.section === section);
}

export function groupsOf(fields) {
  const out = [];
  for (const f of fields) {
    const name = f.group || "";
    let g = out.find((x) => x.name === name);
    if (!g) out.push((g = { name, fields: [] }));
    g.fields.push(f);
  }
  return out;
}

// The hash of the page: #/, #/channel/<id>/<section>, #/network/<id>/<section>, #/add-network, #/settings and the others.
export function parseRoute(hash) {
  const parts = String(hash || "").replace(/^#\/?/, "").split("/").filter(Boolean);
  const [a, id, section, last] = parts;
  if (a === "channel" && /^[0-9a-f]{8}$/.test(id || "")) {
    return { area: "networks", kind: "channel", id, section: CHANNEL_SECTIONS.some((s) => s.id === section) ? section : "basics" };
  }
  if (a === "network" && /^[a-z0-9-]{1,24}$/.test(id || "")) {
    return { area: "networks", kind: "network", id, section: NETWORK_SECTIONS.some((s) => s.id === section) ? section : "branding" };
  }
  if (a === "add-network") return { area: "networks", kind: "add" };
  if (a === "make" || a === "setup") return { area: "networks", kind: "setup", start: id === "network" ? "network" : id === "channel" || a === "make" ? "channel" : "ask" }; // #/make: Make a channel for me's old link
  if (a === "schedule") return { area: a, kind: "area", tab: id || "week", id: /^[0-9a-f]{8}$/.test(section || "") ? section : "", variant: /^d-[0-9a-f]{6}$/.test(last || "") ? last : "" };
  if (a === "packs") {
    const kit = id === "kit" && /^[0-9a-f]{12}$/.test(section || "") ? section : "";
    return { area: a, kind: "area", kit, tab: ["theme", "logo", "animations", "audio"].includes(last) ? last : "theme" };
  }
  if (a === "media") return { area: a, kind: "area", bucket: ["idents", "bumpers", "clips", "extras", "psa", "folders", "music"].includes(id) ? id : "idents" };
  if (a === "settings") return { area: a, kind: "area" };
  return { area: "networks", kind: "home" };
}

export function channelHref(id, section) {
  return `#/channel/${id}/${section}`;
}

export function networkHref(id, section) {
  return `#/network/${id}/${section}`;
}


const CORNERS = { top_left: "top left", top_right: "top right", bottom_left: "bottom left", bottom_right: "bottom right" };
export const CORNER_KEYS = Object.keys(CORNERS);
export const cornerWords = (c) => CORNERS[c] || CORNERS.top_right;
export const cornerAttr = (c) => String(c || "top_right").replace("_", "-");

const SIZES = { small: 6, medium: 8.5, large: 12 };

// A still of the picture from the current values: where the logo sits and what is drawn with it (a simple preview; the full stage is phase 5).
export function previewOf(values, names, moment) {
  const v = (k, d) => (values[k] ? values[k].value : d);
  const kind = v("dog_kind", "channel_logo");
  const logo = kind === "none" ? "" : kind === "station_name" ? names.station : kind === "channel_name" ? names.channel : names.channel.slice(0, 1).toUpperCase() || "TV";
  const label = v("dog_label", "none");
  const shows = { start: true, during: true, "up-next": true, bumper: false };
  return {
    corner: String(v("dog_corner", "top_right")),
    logo: shows[moment] === false ? "" : logo,
    size: SIZES[v("dog_size", "medium")] || 8.5,
    opacity: Math.max(0.3, Math.min(1, Number(v("dog_opacity", 80)) / 100)),
    plate: controlValue({ kind: "switch" }, v("dog_plate", true)),
    clock: controlValue({ kind: "switch" }, v("dog_clock", false)) && moment !== "bumper",
    label: label === "new_repeat" ? "New" : label === "live" ? "Live" : "",
    caption: moment === "start" && controlValue({ kind: "switch" }, v("dog_strap_start", true)) ? "Harbour lights at 20:00"
      : moment === "up-next" && controlValue({ kind: "switch" }, v("dog_strap_end", true)) ? "Up next: A quiet harbour at 21:00"
      : moment === "bumper" && controlValue({ kind: "switch" }, v("dog_cards", true)) ? "Coming up next: A quiet harbour" : "",
  };
}

// Display preferences, kept in this browser. The design system's classes on <html>.
export const DEFAULT_PREFS = { theme: "light", contrast: false, text: "100", spacing: false, motion: "device", shadows: true };

export function applyPrefs(prefs, root, matchesDark) {
  const dark = prefs.theme === "dark" || (prefs.theme === "system" && matchesDark);
  root.dataset.theme = dark ? "dark" : "light";
  for (const size of ["125", "150", "175"]) root.classList.toggle(`pref-text-${size}`, prefs.text === size);
  root.classList.toggle("pref-contrast", Boolean(prefs.contrast));
  root.classList.toggle("pref-spacing", Boolean(prefs.spacing));
  root.classList.toggle("pref-motion", prefs.motion === "on");
  root.classList.toggle("pref-motion-off", prefs.motion === "off");
  if (prefs.shadows) delete root.dataset.shadows;
  else root.dataset.shadows = "off";
}

export function readPrefs(store) {
  try {
    const got = JSON.parse(store.getItem("tv-studio-display") || "{}");
    return { ...DEFAULT_PREFS, ...(got && typeof got === "object" ? got : {}) };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

export function savePrefs(store, prefs) {
  try {
    store.setItem("tv-studio-display", JSON.stringify(prefs));
  } catch {
    // The browser may not keep it (a private window): the choice still holds until the page closes.
  }
}

export const FLAG_CHOICES = [
  { value: "auto", label: "Auto" },
  { value: "new", label: "New" },
  { value: "repeat", label: "Repeat" },
];
