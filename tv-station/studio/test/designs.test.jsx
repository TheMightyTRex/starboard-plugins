import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { Thumb } from "../src/designs.jsx";
import { LOOK_PHRASE, VIDEO, byId, choiceName, countWords, findDesigns, keepStill, moveOf, ownHere, tagsOf, wordsOf } from "../src/designs-logic.js";
import { MOMENTS, PreviewStage } from "../src/parts.jsx";
import { values } from "./fixtures.js";

const keep = (html) => { if (process.env.STUDIO_OUT) appendFileSync(process.env.STUDIO_OUT, `${html}\n`); return html; };
const designs = [
  { id: "sb-03", area: "start_bar", n: 3, name: "Classic news wipe", about: "A band of colour wipes from left to right.", move: "wipe" },
  { id: "sb-08", area: "start_bar", n: 8, name: "Soft focus", about: "The title comes in a little blurred and sharpens.", move: "fade" },
  { id: "bb-01", area: "break_bumper", n: 1, name: "End of part one", about: "A centre slate.", move: "fade" },
];
const ids = byId(designs);
const start = { id: "start_bar", name: "Start bar", items: ["straps"], video_on_air: false };
const bumper = { id: "break_bumper", name: "Break bumper", items: [], video_on_air: true };
const look = { logo: true, logo_at: "top_left", first: false, title: true, last: true, over_video: true, video: "" };

test("the picker finds designs of one part by name or what they do, every word typed", () => {
  assert.deepEqual(findDesigns(designs, "start_bar", "").map((d) => d.id), ["sb-03", "sb-08"]);
  assert.deepEqual(findDesigns(designs, "start_bar", "WIPE colour").map((d) => d.id), ["sb-03"]);
  assert.deepEqual(findDesigns(designs, "start_bar", "slate"), []);
  assert.equal(countWords(30, ""), "31 choices");
  assert.equal(countWords(1, "wipe"), "1 design match, and your own video");
  assert.match(countWords(0, "zzz"), /No design matches/);
});

test("each choice says honestly what plays on air", () => {
  assert.equal(choiceName("sb-03", ids), "Classic news wipe");
  assert.equal(choiceName(VIDEO, ids), "Your own video");
  assert.equal(choiceName("", ids), "Plain movement from the pack");
  assert.deepEqual(tagsOf("sb-03", ids, start).map((t) => t.words), ["Preview only", "On air: wipe"]);
  assert.deepEqual(tagsOf("sb-03", ids, start, ["sb-03"]).map((t) => t.words), ["Drawn on air"]);
  assert.deepEqual(tagsOf("bb-01", ids, bumper).map((t) => t.words), ["Preview only", "On air: as today"]);
  assert.deepEqual(tagsOf(VIDEO, ids, bumper).map((t) => t.words), ["Plays on air as it is"]);
  assert.deepEqual(tagsOf(VIDEO, ids, start).map((t) => t.words), ["Preview only", "On air: the plain movement"]);
  assert.equal(moveOf("sb-03", ids), "wipe");
  assert.equal(moveOf(VIDEO, ids), "");
});

test("the preview keeps still when asked, and a person resets only their own level", () => {
  assert.equal(keepStill({ motion: "on" }, false), true);
  assert.equal(keepStill({ motion: "device" }, true), true);
  assert.equal(keepStill({ motion: "off" }, true), false);
  assert.equal(keepStill({ motion: "device" }, false), false);
  assert.equal(ownHere("channel", "channel"), true);
  assert.equal(ownHere("channel", "network"), false);
  assert.deepEqual(wordsOf(look).map((w) => w.kind), ["title", "last"]);
  assert.equal(new Set(Object.values(LOOK_PHRASE)).size, 7, "each part has its own phrase");
});

test("a thumbnail is hidden from assistive technology and plays only when asked", () => {
  const still = keep(render(<Thumb move="wipe" play={false} look={look} />));
  assert.match(still, /aria-hidden="true"/);
  assert.doesNotMatch(still, /is-playing/);
  assert.match(still, /data-at="top_left"/);
  assert.match(render(<Thumb move="wipe" play />), /is-playing/);
  assert.match(render(<Thumb video play={false} look={{ ...look, over_video: false }} />), /Your video/);
  assert.doesNotMatch(render(<Thumb video look={{ ...look, over_video: false }} />), /Harbour lights/);
});

test("the preview has the 7 parts as moments and plays the design shown, still when asked", () => {
  assert.equal(MOMENTS.length, 7);
  const show = { id: "start_bar", move: "wipe", video: false, look, note: "Start bar: Classic news wipe. Preview only; on air: wipe." };
  const html = keep(render(<PreviewStage title="Comedy preview" values={values} names={{ station: "Home TV", channel: "Comedy" }} moment="start_bar" paused={false} replaying={false}
    status="" show={show} note={show.note} still={false} onCorner={() => {}} onMoment={() => {}} onPause={() => {}} onReplay={() => {}} />));
  assert.match(html, /class="thumb is-playing thumb--big"/);
  assert.match(html, /Start bar: Classic news wipe/);
  assert.equal((html.match(/class="filter-chip"/g) || []).length, 7);
  const still = render(<PreviewStage title="C" values={values} names={{ station: "S", channel: "C" }} moment="start_bar" paused={false} replaying={false} status="" show={show} still
    onCorner={() => {}} onMoment={() => {}} onPause={() => {}} onReplay={() => {}} />);
  assert.doesNotMatch(still, /is-playing/);
});

test("a design drawn on air gets the picture, showing and short-showing controls in the preview, and a plain thumbnail until its recipe is read", () => {
  const show = { id: "start_bar", area: "start_bar", value: "sb-01", real: true, move: "slide", video: false, look, note: "Start bar: Accent pillar slide. Drawn on air." };
  const html = keep(render(<PreviewStage title="Comedy preview" values={values} names={{ station: "Home TV", channel: "Comedy" }} moment="start_bar" paused={false} replaying={false}
    status="" show={show} note={show.note} still={false} onCorner={() => {}} onMoment={() => {}} onPause={() => {}} onReplay={() => {}} />));
  assert.match(html, /aria-label="Programme picture"/);
  assert.match(html, /<label for="pv-showing">Showing<\/label>/);
  assert.match(html, /role="status"/);
  assert.match(html, /aria-pressed="true">Dark picture/);
  assert.match(html, /disabled/, "the showing waits for the recipe");
  const plain = render(<PreviewStage title="C" values={values} names={{ station: "S", channel: "C" }} moment="start_bar" paused={false} replaying={false} status="" show={{ ...show, real: false }} still={false}
    onCorner={() => {}} onMoment={() => {}} onPause={() => {}} onReplay={() => {}} />);
  assert.doesNotMatch(plain, /Programme picture/, "a design that is not drawn has no picture or showing choice");
});
