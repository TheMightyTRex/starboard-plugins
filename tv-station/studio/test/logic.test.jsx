import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_PREFS, apiValue, applyPrefs, canReset, controlValue, groupsOf, numberProblem, originWords, parseRoute, previewOf, readPrefs, resetName, savePrefs } from "../src/logic.js";
import { values } from "./fixtures.js";

const fake = () => { const cls = new Set(); return { dataset: {}, classList: { toggle: (c, on) => (on ? cls.add(c) : cls.delete(c)), has: (c) => cls.has(c) } }; };

test("origin words: a station with one network calls it the station", () => {
  assert.equal(originWords("channel", "pack", false), "Pack default");
  assert.equal(originWords("channel", "network", false), "Station default");
  assert.equal(originWords("channel", "network", true), "Network default");
  assert.equal(originWords("channel", "channel", true), "Channel override");
  assert.equal(originWords("network", "network", true), "Network setting");
});

test("reset shows only on this level's own value", () => {
  assert.equal(canReset("channel", "channel"), true);
  assert.equal(canReset("channel", "network"), false);
  assert.equal(canReset("network", "network"), true);
  assert.equal(canReset("network", "pack"), false);
  assert.equal(resetName("Corner logo"), "Reset corner logo");
});

test("values go to the controls and back", () => {
  assert.equal(controlValue({ kind: "switch" }, "True"), true);
  assert.equal(controlValue({ kind: "switch" }, false), false);
  assert.equal(controlValue({ kind: "choice" }, 0), "0");
  assert.equal(apiValue({ kind: "number" }, "55"), 55);
  assert.equal(apiValue({ kind: "switch" }, 1), true);
  assert.equal(apiValue({ kind: "choice" }, "30"), "30");
});

test("a number out of range or not whole is refused in words", () => {
  const f = { label: "Opacity", min: 30, max: 100 };
  assert.match(numberProblem(f, "5"), /from 30 to 100/);
  assert.match(numberProblem(f, ""), /whole number/);
  assert.match(numberProblem(f, "4.5"), /whole number/);
  assert.equal(numberProblem(f, "80"), "");
});

test("routes", () => {
  assert.deepEqual(parseRoute("#/channel/0123abcd/breaks"), { area: "networks", kind: "channel", id: "0123abcd", section: "breaks" });
  assert.equal(parseRoute("#/channel/0123abcd/nonsense").section, "lineup");
  assert.equal(parseRoute("#/network/kids").section, "branding");
  assert.equal(parseRoute("#/network/kids/breaks").section, "branding");
  assert.equal(parseRoute("#/settings").area, "settings");
  assert.equal(parseRoute("#/channel/<script>").kind, "home");
  assert.equal(parseRoute("").kind, "home");
  assert.equal(parseRoute("#/add-network").kind, "add");
});

test("groups keep the order of the fields", () => {
  const g = groupsOf([{ group: "Cards" }, { group: "Straps" }, { group: "Cards" }]);
  assert.deepEqual(g.map((x) => [x.name, x.fields.length]), [["Cards", 2], ["Straps", 1]]);
});

test("the preview follows the values", () => {
  const p = previewOf(values, { station: "Home TV", channel: "Comedy" }, "start");
  assert.equal(p.corner, "top_left");
  assert.equal(p.logo, "C");
  assert.equal(p.opacity, 0.8);
  assert.equal(p.label, "New");
  assert.equal(p.clock, false);
  assert.match(p.caption, /Harbour lights/);
  assert.equal(previewOf(values, { station: "S", channel: "Comedy" }, "bumper").logo, "");
  assert.match(previewOf(values, { station: "S", channel: "C" }, "up-next").caption, /^Up next/);
  const none = previewOf({ ...values, dog_kind: { value: "none" } }, { station: "S", channel: "C" }, "start");
  assert.equal(none.logo, "");
});

test("display preferences set the design system's classes", () => {
  const root = fake();
  applyPrefs({ ...DEFAULT_PREFS, theme: "dark", contrast: true, text: "175", spacing: true, motion: "on", shadows: false }, root, false);
  assert.equal(root.dataset.theme, "dark");
  for (const c of ["pref-contrast", "pref-text-175", "pref-spacing", "pref-motion"]) assert.ok(root.classList.has(c), c);
  assert.equal(root.classList.has("pref-text-125"), false);
  assert.equal(root.dataset.shadows, "off");
  applyPrefs({ ...DEFAULT_PREFS, theme: "system" }, root, true);
  assert.equal(root.dataset.theme, "dark");
  assert.equal(root.dataset.shadows, undefined);
  assert.equal(root.classList.has("pref-contrast"), false);
});

test("saved preferences survive a broken store", () => {
  const mem = new Map();
  const store = { getItem: (k) => mem.get(k) ?? null, setItem: (k, v) => mem.set(k, v) };
  savePrefs(store, { ...DEFAULT_PREFS, text: "150" });
  assert.equal(readPrefs(store).text, "150");
  assert.deepEqual(readPrefs({ getItem: () => "{not json" }), DEFAULT_PREFS);
  assert.doesNotThrow(() => savePrefs({ setItem: () => { throw new Error("full"); } }, DEFAULT_PREFS));
});
