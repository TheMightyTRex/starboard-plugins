import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { PickerRows, SourceRows } from "../src/channels.jsx";
import { ChannelsHome, Basics } from "../src/channels.jsx";
import { Dialog, SlideOut, movedIds } from "../src/common.jsx";
import { FILTER_FROM, countWords, endWords, filterChannels, moveWords, nameProblem, numberProblem, numbersFor, pickerCount, sourcesLine, sourcesWords, tickedWords } from "../src/channels-logic.js";
import { CHANNEL_SECTIONS, parseRoute } from "../src/logic.js";
import { ZipResult } from "../src/packs.jsx";
import { zipRows } from "../src/packs-logic.js";

const out = process.env.STUDIO_OUT;
const keep = (html) => { appendFileSync(out, `${html}\n`); return html; };
const noop = () => {};
const chans = (n, o = {}) => Array.from({ length: n }, (_, i) => ({ id: `0000000${i}`.slice(-8), name: `Channel ${i + 1}`, on: i % 5 !== 4, number: i + 1, number_set: 0, sources: i, colour: "0x1f5f99", colour_name: "Blue", own_logo: false, ...o }));
const colours = [{ value: "0x1f5f99", label: "Blue" }, { value: "0x2e7d32", label: "Green" }];

test("the channel sections start with Basics and What it shows, and a channel opens on Basics", () => {
  assert.deepEqual(CHANNEL_SECTIONS.slice(0, 2).map((s) => s.id), ["basics", "shows"]);
  assert.equal(parseRoute("#/channel/0123abcd").section, "basics");
  assert.equal(parseRoute("#/channel/0123abcd/shows").section, "shows");
});

test("numbers follow places from the first number, and a number you set stays", () => {
  const rows = numbersFor([{ id: "a" }, { id: "b", number_set: 50 }, { id: "c" }], 101);
  assert.deepEqual(rows.map((r) => r.number), [101, 50, 103]);
  assert.equal(moveWords("Kids", 2, 14, 102, false), "Kids is now in place 2 of 14. Its number is 102. Saved.");
  assert.equal(moveWords("Sport", 13, 14, 5, true), "Sport is now in place 13 of 14. Its number stays 5. Saved.");
  assert.equal(endWords("Kids", "up"), "Kids is already first.");
  assert.equal(endWords("Kids", "down"), "Kids is already last.");
  assert.deepEqual(movedIds(["a", "b", "c"], "c", 0), ["c", "a", "b"]);
  assert.deepEqual(movedIds(["a", "b", "c"], "a", 9), ["b", "c", "a"]);
  assert.deepEqual(movedIds(["a", "b"], "z", 0), ["a", "b"]);
});

test("the checks on a name and a number say what to do", () => {
  assert.equal(nameProblem("  "), "Give the channel a name");
  assert.equal(nameProblem("Drama"), "");
  const others = [{ id: "a", name: "Drama", number: 101 }];
  assert.equal(numberProblem("", others, ""), "");
  assert.match(numberProblem("0", others, ""), /whole number from 1 to 9999/);
  assert.match(numberProblem("10000", others, ""), /whole number from 1 to 9999/);
  assert.equal(numberProblem("101", others, ""), "101 is already used by Drama. Choose another number, or leave it empty.");
  assert.equal(numberProblem("101", others, "a"), "", "its own number is not a clash");
});

test("a long list gets a search and a filter, and they narrow it", () => {
  assert.equal(FILTER_FROM, 9);
  const list = chans(14);
  assert.equal(filterChannels(list, "channel 1", "all").length, 6);
  assert.equal(filterChannels(list, "", "off").length, list.filter((c) => !c.on).length);
  assert.equal(countWords(14, 12), "14 channels, 12 on air.");
  assert.equal(countWords(1, 1), "1 channel, 1 on air.");
  assert.equal(sourcesWords(1), "1 source");
  assert.equal(sourcesLine([{ missing: false }, { missing: true }]), "2 sources, 1 not found in the library. Remove it, or check Jellyfin.");
  assert.equal(pickerCount(12, 12, "Series", ""), "12 series in the library.");
  assert.equal(pickerCount(3, 3, "Films", "iron"), "3 films match.");
  assert.equal(tickedWords(1), "1 ticked");
  assert.equal(tickedWords(3), "3 ticked");
});

test("the list: a sortable with Move up and Move down named for each row, the On air switch, and a filter from nine channels", () => {
  const few = keep(render(<ChannelsHome model={{ channels: chans(4), networks: [], network_tier_shown: false, first_number: 1 }} refresh={noop} say={noop} fail={noop} />));
  assert.match(few, /class="sortable"/);
  assert.match(few, /aria-label="Move Channel 1 up"/);
  assert.match(few, /aria-label="Move Channel 4 down"/);
  assert.match(few, /role="switch"/);
  assert.doesNotMatch(few, /id="ch-q"/);
  const many = keep(render(<ChannelsHome model={{ channels: chans(14), networks: [], network_tier_shown: false, first_number: 101 }} refresh={noop} say={noop} fail={noop} />));
  assert.match(many, /id="ch-q"/);
  assert.match(many, /starting at 101/);
  assert.match(many, /, off air/, "an off channel says so in words");
  const none = keep(render(<ChannelsHome model={{ channels: [], networks: [], network_tier_shown: false, first_number: 1 }} refresh={noop} say={noop} fail={noop} />));
  assert.match(none, /No channels yet/);
  assert.match(none, /Set up your first channel/);
  assert.match(none, /Add an empty channel/);
  assert.doesNotMatch(none, /in Starboard/, "the empty state no longer sends anyone to the old pages");
});

test("Basics: name, number, On air, ten colours by name, the logo and Remove in its own section", () => {
  const detail = { id: "00000001", name: "Drama", basics: { number: 101, number_set: 0, on: true, colour: "0x1f5f99", colour_name: "Blue", own_logo: false, colours }, values: {} };
  const html = keep(render(<Basics detail={detail} model={{ channels: chans(2), first_number: 101 }} refresh={noop} say={noop} fail={noop} />));
  for (const id of ["b-name", "b-num", "b-on", "b-colours", "b-file", "b-rm"]) assert.match(html, new RegExp(`id="${id}"`));
  assert.match(html, /No logo of its own/);
  assert.match(html, /Remove Drama/);
  assert.match(html, /Blue/);
  const own = render(<Basics detail={{ ...detail, basics: { ...detail.basics, own_logo: true } }} model={{ channels: chans(2) }} refresh={noop} say={noop} fail={noop} />);
  assert.match(own, /Remove the channel's own logo/);
  assert.match(own, /<img alt="The logo of Drama"/);
});

test("What it shows: a sortable of sources with Remove, and a warning chip for one Jellyfin no longer has", () => {
  const items = [{ key: "series:1", kind: "series", kind_word: "Series", name: "Harbour", detail: "", missing: false }, { key: "playlist:2", kind: "playlist", kind_word: "Playlist", name: "Picks", detail: "", missing: true }];
  const html = keep(render(<SourceRows list={{ current: null }} name="Drama" items={items} press={noop} remove={noop} />));
  assert.match(html, /aria-label="Remove Series: Harbour"/);
  assert.match(html, /aria-label="Move Playlist: Picks up"/);
  assert.match(html, /Not found in the library/);
});

test("the library picker rows: a tick for each, what is on the channel already cannot be ticked", () => {
  const html = keep(render(<PickerRows kind="series" kindWord="Series" ticked={{ b: 1 }} onTick={noop} items={[{ id: "a", title: "Harbour", detail: "5 seasons", on: true }, { id: "b", title: "Lamp", detail: "3 seasons", on: false }]} />));
  assert.match(html, /disabled/);
  assert.match(html, /Already shown/);
  assert.match(html, /<input type="checkbox" id="pk-1"[^>]*checked/);
});

test("the dialog and the slide-out are labelled, with a Close button named for them", () => {
  const d = keep(render(<Dialog id="x" title="Add a channel" onClose={noop} foot={<button type="button">Add channel</button>}><p>Words</p></Dialog>));
  assert.match(d, /<dialog class="dialog" id="x" aria-labelledby="x-h"/);
  const s = keep(render(<SlideOut id="y" title="Add to Drama" onClose={noop} foot={<button type="button">Add</button>}><p>Words</p></SlideOut>));
  assert.match(s, /side-panel side-panel--wide studio-slide/);
  assert.match(s, /aria-label="Close: Add to Drama"/);
});

test("the zip's check is a table: a problem in the zip stops it, a note or a flashing part is a warning, and nothing is only colour", () => {
  const bad = zipRows({ ok: false, file: "p.zip", problems: ["pack.json is missing from the top of the pack", "logo/dog.png is missing: every pack has the corner logo"] });
  assert.equal(bad.tone, "danger");
  assert.equal(bad.title, "p.zip was not added: 2 problems");
  assert.equal(zipRows({ ok: false, file: "p.zip", problems: ["x"] }).title, "p.zip was not added: 1 problem");
  const good = zipRows({ ok: true, file: "p.zip", name: "Example TV", target: "the station", replaced: "", summary: "A logo and 3 clips", notes: [], guard: { flash: [], loudness: [] } });
  assert.equal(good.tone, "success");
  assert.equal(good.title, "Example TV was added for the station");
  const warned = zipRows({ ok: true, file: "p.zip", name: "Example TV", target: "News", replaced: "Old", summary: "", notes: ["one note"], guard: { flash: [{ file: "a.mp4", words: "flashes" }], loudness: [{ file: "b.wav", words: "loud" }] } });
  assert.equal(warned.tone, "warning");
  assert.equal(warned.rows.filter((r) => r.tone === "warning").length, 3);
  assert.match(warned.text, /replaced Old/);
  const html = keep(render(<ZipResult rows={warned} ok />));
  assert.match(html, /Warning/);
  assert.match(html, /<caption class="visually-hidden">What the check found in the zip/);
  assert.match(keep(render(<ZipResult rows={bad} ok={false} />)), /Problem/);
});
