// Set up a channel or network (DASH-854): the wizard's plain functions, no page and no network. Tested in test/setup.test.jsx.
import { nameProblem, numberProblem } from "./channels-logic.js";

export const STEP_TITLES = {
  ready: "Ready check", what: "What to set up", network: "Network", shows: "What it shows", choose: "Your choice", how: "How it plays", branding: "Branding",
  breaks: "Breaks", sound: "Sound and subtitles", name: "Name and number", check: "Check your answers", netname: "Network name",
  netbranding: "Branding", channels: "Its channels",
};
export const OWN = "own"; // Choose it myself: the library picker in place of a preset
export const EXTRA = ["branding", "breaks", "sound"]; // the steps between How it plays and Name and number (a few choices, each with Show more settings)
export const DRAFT_KEY = "tv-setup-draft";

// The steps of a channel: on its own, or inside a network (where branding comes from the network).
export function channelSteps({ asked = false, networks = 1, inNetwork = false, extra = EXTRA } = {}) {
  const out = [];
  if (!inNetwork && asked) out.push("what");
  if (!inNetwork && networks > 1) out.push("network");
  out.push("shows", "choose", "how", ...extra.filter((s) => !(inNetwork && s === "branding")), "name");
  if (!inNetwork) out.push("check");
  return out;
}

export const blankChannel = () => ({
  preset: "", choice: "", choiceName: "", pick: [], pickNames: [], how: {}, name: "", number: "",
  branding: { pack: "", corner: "", colour: "", more: {} }, breaks: { choice: "short", more: {} }, sound: { choice: "forced", more: {} }, showMore: {},
});

// start: "channel" or "network" (from their own buttons), or "ask" (What do you want to set up? first).
export const blankDraft = (start = "channel") => ({
  start, kind: start === "network" ? "network" : "channel", step: 0, cur: 0, loop: null, network: "",
  net: { name: "", branding: { pack: "", corner: "top_right", more: {} }, showMore: false }, channels: start === "network" ? [] : [blankChannel()],
});

// The steps of a network: its name, its branding (which its channels inherit), its channels (each through the channel steps), then
// Check your answers.
export function networkSteps({ asked = false } = {}) {
  return [...(asked ? ["what"] : []), "netname", "netbranding", "channels", "check"];
}

// What a network step needs before Continue: the limits are checked here, not at the end.
export function netProblem(id, d, spec, networks) {
  if (id === "netname") {
    const name = d.net.name.trim();
    if (spec.networks_left < 1) return { at: "su-net-name", words: `A station holds up to ${spec.most_networks} networks. Remove one in Networks and channels first` };
    if (!name) return { at: "su-net-name", words: "Give the network a name" };
    if (networks.some((n) => n.name.toLowerCase() === name.toLowerCase())) return { at: "su-net-name", words: `There is a network called ${name} already. Choose another name` };
  }
  if (id === "channels" && !d.channels.length) return { at: "su-add", words: "Add at least one channel, or select Fill it for me" };
  return null;
}

// Fill it for me: the suggestions as draft channels, each a preset with its choice and name.
export const fromSuggestion = (s) => ({ ...blankChannel(), preset: s.preset, choice: s.choice, choiceName: s.choice_name, name: s.name });

// What a channel's how it plays is: its own answers, else what its preset (or Choose it myself) fills in.
export const PICK_PLAY = { order: "shuffle", run: "1", start_on: "30" };
export function playOf(c, preview) {
  const base = c.preset === OWN || !preview ? PICK_PLAY : { order: preview.order, run: String(preview.run), start_on: String(preview.start_on) };
  return { ...base, ...c.how };
}

// Branding, breaks and sound as sent: the more settings count only while that step's Show more settings is on.
export function moreOnly(c) {
  const a = c.showMore || {};
  return { branding: { ...c.branding, more: a.branding ? c.branding.more : {} }, breaks: { ...c.breaks, more: a.breaks ? c.breaks.more : {} }, sound: { ...c.sound, more: a.sound ? c.sound.more : {} } };
}

// The draft as the one call takes it (op "setup").
export function draftBody(d) {
  const one = (c) => ({
    ...(c.preset === OWN ? { pick: c.pick } : { preset: c.preset, choice: c.choice, choice_name: c.choiceName }),
    how: c.how, name: c.name.trim(), number: String(c.number || "").trim(), ...moreOnly(c),
  });
  return d.kind === "network"
    ? { op: "setup", kind: "network", network: { name: d.net.name.trim(), branding: { ...d.net.branding, more: d.net.showMore ? d.net.branding.more : {} } }, channels: d.channels.map(one) }
    : { op: "setup", kind: "channel", network: d.network, channels: [one(d.channels[0])] };
}

// The answer a step needs before Continue, in words, with the id of the control to go to; or null.
export function stepProblem(id, c, ctx = {}) {
  if (id === "shows" && !c.preset) return { at: "su-p-0", words: "Choose what the channel shows" };
  if (id === "choose" && c.preset === OWN && !c.pick.length) return { at: "su-pick", words: "Choose at least one series, film or more from your library" };
  if (id === "choose" && c.preset !== OWN && !c.choice) return { at: "su-c-0", words: `Choose one: ${String(ctx.question || "").replace(/\?$/, "").toLowerCase()}` };
  if (id === "name") {
    const pn = nameProblem(c.name);
    if (pn) return { at: "su-name", words: pn };
    const taken = [...(ctx.channels || []), ...(ctx.others || []).filter((o) => String(o.number || "").trim()).map((o, k) => ({ id: `draft-${k}`, name: o.name, number: Number(o.number), number_set: Number(o.number) }))];
    const pr = numberProblem(c.number, taken, "");
    if (pr) return { at: "su-num", words: pr };
  }
  return null;
}

// The draft is kept in this tab while it is made, so a reload does not lose it. Nothing is saved on the server until the last step.
export function readDraft(store, start) {
  try {
    const d = JSON.parse(store?.getItem(DRAFT_KEY) || "null");
    if (d && d.start === start && Array.isArray(d.channels)) return d;
  } catch {
    // A draft that cannot be read is started again.
  }
  return blankDraft(start);
}
export function keepDraft(store, d) {
  try { store?.setItem(DRAFT_KEY, JSON.stringify(d)); } catch { /* storage may be off: the draft stays in the page */ }
}
export function dropDraft(store) {
  try { store?.removeItem(DRAFT_KEY); } catch { /* nothing to drop */ }
}

export const playWords = (play, spec) => {
  const word = (k) => spec.timing[k]?.find((c) => c.value === String(play[k]))?.label || String(play[k]);
  return `${word("order")}, ${word("run").toLowerCase()}, ${word("start_on").toLowerCase()}`;
};
