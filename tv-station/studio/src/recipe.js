// Drawing a design's recipe in the preview (DASH-699, phase 6 follow-up). The stream compiles the same recipe JSON (overlays.py) into
// FFmpeg stages; this file works out the same values for a browser: what every layer looks like at a moment of the showing. Plain
// functions, no page, so the front end tests can check them against the stream's rules.

export const EASE = { linear: (t) => t, out: (t) => 1 - (1 - t) ** 3, inout: (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2) };
export const DEFAULTS = { x: 0, y: 0, opacity: 1, clipL: 0, clipR: 0, scaleX: 1, scaleY: 1 };
export const MIN_SHOWN = 4; // the least any recipe asks for; overlays.MIN_SHOWN
// The colour names a recipe may use (overlays.BASE_KIT) with the default accent: the preview does not know a pack's accent.
export const KIT = { ink: "#ffffff", panel: "rgba(12,16,28,.9)", panel2: "rgba(12,16,28,.78)", back: "#0c101c", light: "rgba(244,241,232,.96)",
  onLight: "#11151f", sheen: "rgba(255,255,255,.2)", accent: "#ffc83d", onAccent: "#000000", muted: "#c9d2e4",
  scrim: "linear-gradient(to top, rgba(8,10,18,.92) 0%, rgba(8,10,18,.8) 55%, rgba(8,10,18,0) 100%)" };
// Made-up words for every placeholder of a recipe.
export const SAMPLE = { title: "Harbour lights", episode: "Series 2, episode 4", clock: "20:04", label: "New", next: "A quiet harbour", nexttime: "21:00",
  later: "The long ferry", latertime: "22:00", name: "Channel", heading: "Coming up next", when: "Tonight at 21:00", countdown: "Next programme in 4:32", backsoon: "Back soon" };
// The showings a person can try: how long the part stays on the picture.
export const SHOWINGS = [4, 6, 8, 12, 20, 30, 60, 120];

export function colour(name) { return KIT[name] || (/^#[0-9a-f]{6}$/i.test(name || "") ? name : "transparent"); }

const at = (a, shown) => (a.at < 0 ? shown + a.at : a.at);

// One property of one layer, seconds from the start of the showing; the end of the showing is `shown`.
export function valueAt(layer, prop, t, shown) {
  const tw = (layer.anim || []).filter((a) => a.prop === prop).sort((a, b) => at(a, shown) - at(b, shown));
  let v = tw.length ? tw[0].from : DEFAULTS[prop];
  for (const a of tw) {
    const s = at(a, shown);
    if (t >= s + a.dur) v = a.to;
    else if (t > s) v = a.from + (a.to - a.from) * EASE[a.ease || "out"]((t - s) / a.dur);
  }
  return v;
}

// The shortest showing a recipe may be drawn for, and whether a showing of `seconds` is long enough. A shorter one keeps the plain movement.
export function minShown(recipe) { return recipe.min_shown || MIN_SHOWN; }
// How long the design is drawn for when a person has not chosen a showing: its own length, never less than it needs.
export function ownSeconds(recipe) { return Math.max(recipe.shown, minShown(recipe)); }
export function longEnough(recipe, seconds) { return seconds >= minShown(recipe); }
// What the stream draws when motion is off: the part at rest, the middle of the showing (dog.recipe_layer).
export function restAt(shown) { return shown / 2; }

const origin = (o) => {
  const [a, b] = String(o || "50% 50%").replace(/%/g, "").split(/\s+/).map(Number);
  return [Number.isFinite(a) ? a : 50, Number.isFinite(b) ? b : 50];
};

// A layer turned about the middle of the canvas for another logo corner (overlays.mirror).
export function mirror(layer, flipX, flipY, W = 1920, H = 1080) {
  const ly = JSON.parse(JSON.stringify(layer));
  const [x, y, w, h] = ly.rect;
  if (flipX) {
    ly.rect[0] = W - x - w;
    for (const a of ly.anim || []) {
      if (a.prop === "x") [a.from, a.to] = [-a.from, -a.to];
      if (a.prop === "clipL") a.prop = "clipR"; else if (a.prop === "clipR") a.prop = "clipL";
    }
    if (ly.origin) { const [ox, oy] = origin(ly.origin); ly.origin = `${100 - ox}% ${oy}%`; }
  }
  if (flipY) {
    ly.rect[1] = H - y - h;
    for (const a of ly.anim || []) if (a.prop === "y") [a.from, a.to] = [-a.from, -a.to];
    if (ly.origin) { const [ox, oy] = origin(ly.origin); ly.origin = `${ox}% ${100 - oy}%`; }
  }
  return ly;
}

// The layers to draw: the logo corner applied for During the show, layers with no words left out, and the logo, title and episode
// left out when the part's look says so (overlays.compile).
export function layersOf(recipe, { look = {}, logoAt = "top_right", words = SAMPLE } = {}) {
  let layers = recipe.layers;
  if (recipe.area === "during_show") {
    const fx = logoAt.endsWith("left"), fy = logoAt.startsWith("bottom");
    if (fx || fy) layers = layers.map((l) => mirror(l, fx, fy));
    if (logoAt === "top_centre") layers = layers.map((l) => ({ ...l, rect: [l.rect[0] - 844, ...l.rect.slice(1)] }));
  }
  const hasPicture = layers.some((l) => l.kind === "picture");
  return layers.filter((l) => {
    if (l.kind === "back" && hasPicture) return true; // it stays behind the squeezed picture
    if ((l.needs || []).some((w) => !words[w])) return false;
    if (l.kind === "mark" && look.logo === false) return false;
    if (l.kind === "text" && l.text === "{title}" && look.title === false) return false;
    if (l.kind === "text" && l.text === "{episode}" && look.last === false) return false;
    return true;
  });
}

export function fill(text, words) { return String(text || "").replace(/\{(\w+)\}/g, (_, k) => words[k] ?? ""); }

// The look of one layer at time t: a plain object the page turns into style.
export function frameOf(layer, t, shown) {
  const g = (p) => valueAt(layer, p, t, shown);
  const cl = g("clipL") * 100, cr = g("clipR") * 100;
  return { x: g("x"), y: g("y"), opacity: g("opacity"), scaleX: g("scaleX"), scaleY: g("scaleY"), clip: cl || cr ? `inset(0 ${cr}% 0 ${cl}%)` : "none" };
}

// The note under the preview when the showing is too short for the design: what is drawn instead and why.
export function shortNote(recipe, seconds, plainMove) {
  return `This showing is ${seconds} seconds and the design needs at least ${minShown(recipe)}. On air, a showing this short uses the plain movement instead (${plainMove}), and the preview shows that.`;
}
