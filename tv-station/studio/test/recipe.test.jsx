import assert from "node:assert/strict";
import { appendFileSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { RecipeFrame } from "../src/recipe.jsx";
import { SAMPLE, frameOf, layersOf, longEnough, minShown, mirror, ownSeconds, restAt, shortNote, valueAt } from "../src/recipe.js";

const keep = (html) => { if (process.env.STUDIO_OUT) appendFileSync(process.env.STUDIO_OUT, `${html}\n`); return html; };
const read = (id) => JSON.parse(readFileSync(new URL(`../../recipes/${id}.json`, import.meta.url), "utf8"));
const bar = read("sb-01"), show = read("ds-01"), long = read("ds-11"), next = read("un-04");

test("a tween runs from its start value to its end value, with the stream's easing, and counts back from the end when it starts below zero", () => {
  const ly = { anim: [{ prop: "opacity", from: 0, to: 1, at: 1, dur: 2, ease: "linear" }, { prop: "opacity", from: 1, to: 0, at: -1, dur: 1, ease: "linear" }] };
  assert.equal(valueAt(ly, "opacity", 0, 10), 0);
  assert.equal(valueAt(ly, "opacity", 2, 10), 0.5);
  assert.equal(valueAt(ly, "opacity", 5, 10), 1);
  assert.equal(valueAt(ly, "opacity", 9.5, 10), 0.5);
  assert.equal(valueAt(ly, "opacity", 10, 10), 0);
  assert.equal(valueAt(ly, "x", 3, 10), 0, "a property with no tween keeps its default");
  assert.equal(valueAt({ anim: [{ prop: "x", from: 100, to: 0, at: 0, dur: 1, ease: "out" }] }, "x", 0.5, 8), 12.5, "ease out: 1 - (1 - 0.5)^3 is 0.875 of the way");
  assert.equal(valueAt({ anim: [{ prop: "x", from: 0, to: 8, at: 0, dur: 1, ease: "inout" }] }, "x", 0.25, 8), 0.5);
});

test("a design that needs a longer showing keeps the plain movement for a shorter one, and says so", () => {
  assert.equal(minShown(bar), 4);
  assert.equal(minShown(long), 14);
  assert.equal(ownSeconds(long), 14, "drawn for its own length, never less than it needs");
  assert.equal(ownSeconds(bar), bar.shown);
  assert.equal(longEnough(long, 12), false);
  assert.equal(longEnough(long, 14), true);
  assert.equal(longEnough(bar, 4), true);
  assert.equal(longEnough(bar, 3), false);
  assert.match(shortNote(next, 8, "fade"), /This showing is 8 seconds and the design needs at least 29\. On air, a showing this short uses the plain movement instead \(fade\)/);
  assert.equal(restAt(8), 4);
});

test("the logo corner turns a During the show design about the middle of the picture, as the stream does", () => {
  const ly = show.layers[0];
  const left = mirror(ly, true, false);
  assert.equal(left.rect[0], 1920 - ly.rect[0] - ly.rect[2]);
  const x = { rect: [100, 10, 50, 20], anim: [{ prop: "x", from: -40, to: 0, at: 0, dur: 1 }, { prop: "clipL", from: 1, to: 0, at: 0, dur: 1 }] };
  const m = mirror(x, true, true);
  assert.deepEqual(m.rect, [1770, 1050, 50, 20]);
  assert.deepEqual(m.anim.map((a) => [a.prop, a.from]), [["x", 40], ["clipR", 1]]);
  assert.equal(x.anim[0].from, -40, "the recipe itself is left alone");
  const top = layersOf(show, { logoAt: "top_centre" })[0];
  assert.equal(top.rect[0], ly.rect[0] - 844);
  assert.equal(layersOf(show, { logoAt: "bottom_right" })[0].rect[1], 1080 - ly.rect[1] - ly.rect[3]);
});

test("layers with no words, or turned off in the part's look, are left out", () => {
  const ids = (r, o) => layersOf(r, o).map((l) => l.id);
  assert.ok(ids(show, {}).includes("clock"));
  assert.ok(!ids(show, { words: { ...SAMPLE, clock: "" } }).includes("clock"));
  assert.ok(!ids(show, { look: { logo: false } }).includes("mark"));
  const titled = bar.layers.find((l) => l.text === "{title}");
  assert.ok(titled && !ids(bar, { look: { title: false } }).includes(titled.id));
});

test("a frame is drawn from the recipe: its words filled in, scaled to the frame, at rest when still", () => {
  const html = keep(render(<RecipeFrame recipe={bar} shown={bar.shown} pic="light" look={{ logo: true, title: true, last: true }} play={false} />));
  assert.match(html, /class="rframe"/);
  assert.match(html, /data-pic="light"/);
  assert.match(html, /aria-hidden="true"/);
  assert.match(html, /Harbour lights/);
  assert.doesNotMatch(html, /\{title\}/);
  assert.equal((html.match(/class="lay lay-/g) || []).length, layersOf(bar).filter((l) => l.kind !== "picture").length);
  const rest = frameOf(bar.layers.find((l) => l.text), restAt(bar.shown), bar.shown);
  assert.equal(rest.opacity, 1, "at rest the words are fully in");
  assert.match(render(<RecipeFrame recipe={show} shown={12} pic="dark" time={0} />), /opacity:0/);
});
