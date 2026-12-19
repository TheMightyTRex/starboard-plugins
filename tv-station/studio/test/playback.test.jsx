import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { RulesView } from "../src/playback.jsx";
import { movedRules, ruleWords } from "../src/playback-logic.js";
import { CHANNEL_SECTIONS, parseRoute } from "../src/logic.js";

const out = process.env.STUDIO_OUT;
const keep = (html) => { if (out) appendFileSync(out, `${html}\n`); return html; };
const noop = () => {};
const langs = [{ value: "station", label: "The station's language" }, { value: "any", label: "Any language" }, { value: "ja", label: "Japanese" }, { value: "en", label: "English" }];
const choices = { audio: langs, sub_lang: langs.filter((l) => l.value !== "ja"), most: 8,
  subs: [{ value: "none", label: "No subtitles" }, { value: "forced", label: "Forced only" }, { value: "default", label: "The file's default" }, { value: "any", label: "Any" }] };

test("Sound and subtitles is the last section of a channel and opens by its address", () => {
  assert.equal(CHANNEL_SECTIONS.at(-1).id, "playback");
  assert.equal(parseRoute("#/channel/0123abcd/playback").section, "playback");
});

test("a rule moves by one and says what it does in words", () => {
  const r = [{ audio: "ja" }, { audio: "en" }, { audio: "any" }];
  assert.deepEqual(movedRules(r, 0, 1).map((x) => x.audio), ["en", "ja", "any"]);
  assert.deepEqual(movedRules(r, 2, 0).map((x) => x.audio), ["any", "ja", "en"]);
  assert.equal(ruleWords({ audio: "ja", subs: "any", sub_lang: "en" }, choices), "sound: Japanese, subtitles: Any in English");
  assert.equal(ruleWords({ audio: "station", subs: "none", sub_lang: "station" }, choices), "sound: The station's language, no subtitles");
});

test("the rules table: a labelled select for each choice, moves and remove named for the rule, and the notice when nothing converts", () => {
  const rules = [{ audio: "ja", subs: "any", sub_lang: "en" }, { audio: "station", subs: "none", sub_lang: "station" }];
  const html = keep(render(<RulesView cid="0123abcd" rules={rules} choices={choices} converts={false} status="" change={noop} add={noop} remove={noop} move={noop} />));
  assert.match(html, /<label class="visually-hidden" for="rule-0-audio">Rule 1: sound<\/label>/);
  assert.match(html, /id="rule-0-sub_lang"/);
  assert.doesNotMatch(html, /id="rule-1-sub_lang"/); // no language to choose when a rule has no subtitles
  assert.match(html, /aria-label="Move rule 2 up"/);
  assert.match(html, /aria-label="Remove rule 1"/);
  assert.match(html, /Subtitles do not show on this channel yet/);
  assert.match(html, /href="#\/channel\/0123abcd\/branding"/);
  const none = render(<RulesView cid="0123abcd" rules={[]} choices={choices} converts status="" change={noop} add={noop} remove={noop} move={noop} />);
  assert.match(none, /no rules/);
  assert.doesNotMatch(none, /do not show/);
  const full = render(<RulesView cid="0123abcd" rules={Array(8).fill(rules[0])} choices={choices} converts status="" change={noop} add={noop} remove={noop} move={noop} />);
  assert.match(full, /id="rule-add" disabled/);
});
