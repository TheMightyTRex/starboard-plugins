import assert from "node:assert/strict";
import { test } from "node:test";
import { OWN, moreOnly, blankChannel, fromSuggestion, netProblem, networkSteps, blankDraft, channelSteps, draftBody, playOf, readDraft, keepDraft, stepProblem } from "../src/setup-logic.js";

test("set up a channel: the steps, with Network only when there is more than one", () => {
  assert.deepEqual(channelSteps({ networks: 1 }), ["shows", "choose", "how", "branding", "breaks", "sound", "name", "check"]);
  assert.deepEqual(channelSteps({ networks: 2, extra: [] }), ["network", "shows", "choose", "how", "name", "check"]);
  assert.deepEqual(channelSteps({ networks: 3, inNetwork: true, extra: ["branding", "breaks"] }), ["shows", "choose", "how", "breaks", "name"]);
});

test("set up a channel: how it plays is the preset's, then the person's own answers", () => {
  const c = { ...blankChannel(), preset: "binge", how: { start_on: "30" } };
  assert.deepEqual(playOf(c, { order: "in_order", run: 4, start_on: 0 }), { order: "in_order", run: "4", start_on: "30" });
  assert.deepEqual(playOf({ ...blankChannel(), preset: OWN }, null), { order: "shuffle", run: "1", start_on: "30" });
});

test("set up a channel: each step says what it needs, and where", () => {
  const c = blankChannel();
  assert.equal(stepProblem("shows", c).at, "su-p-0");
  assert.equal(stepProblem("choose", { ...c, preset: OWN }).at, "su-pick");
  assert.equal(stepProblem("choose", { ...c, preset: "decade" }, { question: "Which decade?" }).words, "Choose one: which decade");
  assert.equal(stepProblem("name", { ...c, name: " " }).words, "Give the channel a name");
  const chans = [{ id: "aa", name: "News", number: 5 }];
  assert.match(stepProblem("name", { ...c, name: "Film", number: "5" }, { channels: chans }).words, /5 is already used by News/);
  assert.match(stepProblem("name", { ...c, name: "Film", number: "7" }, { channels: [], others: [{ name: "Comedy", number: "7" }] }).words, /used by Comedy/);
  assert.equal(stepProblem("name", { ...c, name: "Film", number: "" }, { channels: chans }), null);
});

test("set up a channel: the more settings count only while Show more settings is on", () => {
  const c = { ...blankChannel(), breaks: { choice: "none", more: { break_seconds: "180" } }, sound: { choice: "any", more: { audio: "any" } } };
  assert.deepEqual(moreOnly(c).breaks, { choice: "none", more: {} });
  assert.deepEqual(moreOnly({ ...c, showMore: { breaks: true } }).breaks.more, { break_seconds: "180" });
  assert.deepEqual(moreOnly({ ...c, showMore: { breaks: true } }).sound.more, {});
});

test("set up a channel: the draft goes in one call, and a reload keeps it in this tab", () => {
  const d = { ...blankDraft("channel"), channels: [{ ...blankChannel(), preset: OWN, pick: ["series:x"], name: " Mine ", number: 3 }] };
  const body = draftBody(d);
  assert.equal(body.op, "setup");
  assert.deepEqual(body.channels[0].pick, ["series:x"]);
  assert.equal(body.channels[0].name, "Mine");
  assert.equal(body.channels[0].number, "3");
  assert.equal("preset" in body.channels[0], false);
  const kept = {};
  const store = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } };
  keepDraft(store, { ...d, step: 3 });
  assert.equal(readDraft(store, "channel").step, 3);
  assert.equal(readDraft(store, "network").step, 0); // another start begins again
  assert.equal(readDraft({ getItem: () => "{bad" }, "channel").step, 0);
});

test("set up a network: its steps, its limits checked on the step, and Fill it for me's suggestions as draft channels", () => {
  assert.deepEqual(networkSteps(), ["netname", "netbranding", "channels", "check"]);
  assert.deepEqual(networkSteps({ asked: true })[0], "what");
  const spec = { networks_left: 1, most_networks: 12 };
  const d = { ...blankDraft("network"), net: { name: "Kids", branding: {} } };
  assert.equal(d.channels.length, 0);
  assert.match(netProblem("netname", d, spec, [{ name: "kids" }]).words, /There is a network called Kids already/);
  assert.match(netProblem("netname", d, { ...spec, networks_left: 0 }, []).words, /up to 12 networks/);
  assert.equal(netProblem("netname", d, spec, []), null);
  assert.equal(netProblem("channels", d, spec, []).at, "su-add");
  const c = fromSuggestion({ preset: "genre", choice: "Comedy", choice_name: "Comedy", name: "Comedy" });
  assert.deepEqual([c.preset, c.choice, c.choiceName, c.name, c.breaks.choice], ["genre", "Comedy", "Comedy", "Comedy", "short"]);
  const body = draftBody({ ...d, channels: [c], net: { ...d.net, branding: { pack: "", corner: "top_left", more: { dog_size: "large" } }, showMore: false } });
  assert.deepEqual([body.kind, body.network.name, body.network.branding.more, body.channels.length], ["network", "Kids", {}, 1]);
});
