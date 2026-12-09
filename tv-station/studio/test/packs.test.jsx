import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { MOODS, STINGS, TEMPOS, lengthOf, scoreOf, stingScore } from "../src/audio.js";
import { AA, TARGET, contrast, fixColour, inkFor, normHex, ratioInfo, ratioWords } from "../src/colour.js";
import { Trimmer } from "../src/media.jsx";
import { Audition, ColourField } from "../src/packs.jsx";
import { channelOptions, clock, filterPacks, guardTone, guardWords, networkOptions, secondsOf, sizeWords, trimSummary, usedWords, windowOf, queryOf } from "../src/packs-logic.js";
import { parseRoute } from "../src/logic.js";

const out = process.env.STUDIO_OUT;
const keep = (html) => { appendFileSync(out, `${html}\n`); return html; };
const ids = (html) => [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);

test("contrast is worked out as WCAG does, and the fix reaches the plug-in's own 7 to 1 with the smallest change", () => {
  assert.equal(Math.round(contrast("#000000", "#FFFFFF")), 21);
  assert.equal(inkFor("#FFFFFF"), "#000000");
  assert.equal(inkFor("#10202C"), "#FFFFFF");
  assert.equal(ratioInfo("#777777").passes, false);
  assert.match(ratioWords(ratioInfo("#777777")), /^4\.7:1 Passes AA, not AAA$/);
  assert.match(ratioWords(ratioInfo("#10202C")), /Passes AAA$/);
  for (const hex of ["#777777", "#1B8A7F", "#CC4400", "#808080", "#E0A030", "#2060C0"]) {
    const fixed = fixColour(hex);
    assert.ok(ratioInfo(fixed).ratio >= TARGET, `${hex} -> ${fixed}`);
    assert.equal(inkFor(fixed), inkFor(hex), "the words keep their colour");
  }
  assert.ok(ratioInfo(fixColour("#10202C")).passes, "a colour that already passes still passes");
  assert.ok(AA < TARGET);
});

test("hex text is read in the ways people type it", () => {
  assert.equal(normHex("1b8a7f"), "#1B8A7F");
  assert.equal(normHex("#abc"), "#AABBCC");
  assert.equal(normHex("#12345"), "");
  assert.equal(normHex("blue"), "");
});

test("the colour field says the ratio in words and offers the fix only when it is needed", () => {
  const bad = keep(render(<ColourField id="c1" label="Main colour" value="#777777" onCommit={() => {}} />));
  assert.match(bad, /role="status"[^>]*>4\.7:1 Passes AA, not AAA</);
  assert.match(bad, /Adjust main colour for contrast/);
  assert.match(bad, /<label for="c1-hex">Main colour<\/label>/);
  assert.match(bad, /aria-label="Main colour picker"/);
  const good = render(<ColourField id="c2" label="Second colour" value="#10202C" onCommit={() => {}} />);
  assert.doesNotMatch(good, /Adjust/);
});

test("the audition makes notes in the page, quietly, from the words the music pool uses", () => {
  assert.deepEqual(Object.keys(MOODS), ["calm", "warm", "playful", "serious", "night", "tech", "energetic", "retro"]);
  for (const mood of Object.keys(MOODS)) for (const tempo of Object.keys(TEMPOS)) {
    const s = scoreOf(mood, tempo);
    assert.equal(s.length, 8);
    assert.ok(s.every((n) => n.gain <= 0.1 && n.freq > 50 && n.freq < 2000), `${mood} ${tempo}`);
    assert.ok(lengthOf(s) < 8);
  }
  assert.ok(lengthOf(scoreOf("calm", "slow")) > lengthOf(scoreOf("calm", "fast")), "slow takes longer");
  for (const id of Object.keys(STINGS)) assert.ok(stingScore(id).every((n) => n.gain <= 0.08));
  const html = keep(render(<Audition id="a1" />));
  assert.match(html, /Play the music profile/);
  assert.match(html, /Play the rise sting/);
  assert.match(html, /<label for="a1-mood">Mood<\/label>/);
});

test("the trimmer's plain-text fields drive the picture and the summary", () => {
  assert.equal(secondsOf("0:12"), 12);
  assert.equal(secondsOf("12"), null);
  assert.equal(clock(75), "1:15");
  assert.equal(trimSummary("0:05", "0:17", 45), "Plays 0:05 to 0:17, 12 seconds, of a track that is 0:45 long.");
  assert.match(trimSummary("x", "0:17", 45), /Enter both times/);
  assert.match(trimSummary("0:17", "0:05", 45), /To must be after From/);
  const w = windowOf("0:09", "0:18", 45);
  assert.equal(Math.round(w.start), 20);
  assert.equal(Math.round(w.size), 20);
  const html = keep(render(<Trimmer id="t" length={45} from="0:05" to="0:17" errors={{ to: "To must be 0:45 or earlier, the end of the track" }} onFrom={() => {}} onTo={() => {}} />));
  assert.match(html, /<label for="t-from">Trim from \(minutes and seconds\)<\/label>/);
  assert.match(html, /<label for="t-to">Trim to \(minutes and seconds\)<\/label>/);
  assert.match(html, /aria-invalid="true" aria-describedby="t-to-err"/);
  assert.match(html, /role="alert">To must be/);
  assert.equal(new Set(ids(html)).size, ids(html).length);
});

test("the gallery filters by words and kind, and says where a pack is used", () => {
  const packs = [{ id: "station", kind: "own", name: "Harbour", summary: "The corner logo" }, { id: "example", kind: "example", name: "Example TV", summary: "Ready-made branding" }];
  const hand = [{ id: "handoff:Evening.zip", kind: "handoff", name: "Evening", summary: "Waiting" }];
  assert.equal(filterPacks(packs, hand).length, 3);
  assert.equal(filterPacks(packs, hand, { kind: "handoff" })[0].name, "Evening");
  assert.equal(filterPacks(packs, hand, { q: "harb" }).length, 1);
  assert.equal(filterPacks(packs, hand, { q: "nothing here" }).length, 0);
  assert.equal(usedWords([]), "Not used by a network or channel yet");
  assert.equal(usedWords([{ name: "Kids" }, { name: "Comedy" }]), "Used by Kids, Comedy");
  assert.equal(guardWords(null), "Not checked yet");
  assert.equal(guardTone({ ok: false, flash: [{}], loudness: [] }), "warning");
  assert.match(guardWords({ ok: false, flash: [{}], loudness: [] }), /flashing/);
  assert.match(guardWords({ ok: false, flash: [], loudness: [{}] }), /-23 LUFS/);
});

test("a channel may follow, use no pack, or use its own; a network picks a pack or none", () => {
  const net = { name: "Kids", pack_name: "Harbour" };
  assert.deepEqual(channelOptions({ own_pack: false }, net, true).map((o) => o.value), ["", "none"]);
  assert.deepEqual(channelOptions({ own_pack: true }, net, true).map((o) => o.value), ["", "none", "own"]);
  assert.match(channelOptions({}, net, true)[0].label, /^Follow Kids: Harbour$/);
  assert.match(channelOptions({}, net, false)[0].label, /^Follow the station/);
  assert.deepEqual(networkOptions([{ id: "station", name: "Harbour" }]).map((o) => o.value), ["", "station"]);
});

test("routes for the kit editor and the media buckets", () => {
  assert.deepEqual(parseRoute("#/packs"), { area: "packs", kind: "area", kit: "", tab: "theme" });
  assert.deepEqual(parseRoute("#/packs/kit/0123456789ab/audio"), { area: "packs", kind: "area", kit: "0123456789ab", tab: "audio" });
  assert.equal(parseRoute("#/packs/kit/nope/audio").kit, "");
  assert.equal(parseRoute("#/media").bucket, "idents");
  assert.equal(parseRoute("#/media/music").bucket, "music");
  assert.equal(parseRoute("#/media/other").bucket, "idents");
});

test("sizes and queries are plain", () => {
  assert.equal(sizeWords(null), "Not on disk");
  assert.equal(sizeWords(2097152), "2.0 MB");
  assert.equal(sizeWords(100), "1 KB");
  assert.equal(queryOf({ q: "a b", kind: "", page: 2 }), "q=a%20b&page=2");
});
