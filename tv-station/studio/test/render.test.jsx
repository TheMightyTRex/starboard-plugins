import assert from "node:assert/strict";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { Areas, DisplayMenu, FieldRow, FlagRow, PreviewStage, Tree } from "../src/parts.jsx";
import { DEFAULT_PREFS } from "../src/logic.js";
import { fields, model, programmes, two, values } from "./fixtures.js";

const out = process.env.STUDIO_OUT;
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, "<!doctype html><html lang=\"en\"><body>\n");
const keep = (html) => { appendFileSync(out, `${html}\n`); return html; };
const noop = () => {};
const ids = (html) => [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);

test("the tree is a nav with buttons and links, never a menu", () => {
  const html = keep(render(<Tree model={model} route={{ kind: "channel", id: "aaaaaaaa", section: "branding" }} open={{ "c:aaaaaaaa": true }} onToggle={noop} />));
  assert.match(html, /<nav[^>]*aria-label="Networks and channels"/);
  assert.doesNotMatch(html, /role="menu/);
  assert.equal((html.match(/aria-expanded="true"/g) || []).length, 1);
  assert.equal((html.match(/aria-expanded="false"/g) || []).length, 1);
  assert.equal((html.match(/aria-current="page"/g) || []).length, 1);
  // Every branch button names the list it opens, and that list is there; the closed one is hidden.
  for (const m of html.matchAll(/aria-controls="([^"]+)"/g)) assert.ok(html.includes(`id="${m[1]}"`), m[1]);
  assert.match(html, /<ul id="tree-c-bbbbbbbb"[^>]*hidden/);
  assert.match(html, /Add a network/);
  assert.doesNotMatch(html, />Networks</, "the network level is hidden until a second network exists");
});

test("a second network shows the network level", () => {
  const html = keep(render(<Tree model={two} route={{ kind: "network", id: "kids", section: "branding" }} open={{ "n:kids": true }} onToggle={noop} />));
  assert.match(html, />Networks</);
  assert.match(html, /Kids/);
});

test("every field row has a label, an origin and, on an override, a Reset named for the field", () => {
  const rows = fields.map((f) => render(<FieldRow key={f.key} field={f} entry={values[f.key]} scope="channel" tier={false} onSet={noop} onReset={noop} />));
  const html = keep(rows.join("\n"));
  assert.match(rows[0], /Channel override/);
  assert.match(rows[0], /Reset<span class="visually-hidden"> corner<\/span>/);
  assert.match(rows[1], /Station default/);
  assert.doesNotMatch(rows[1], /Reset/);
  assert.match(rows[2], /role="switch"/);
  assert.equal(new Set(ids(html)).size, ids(html).length, "ids are unique");
  assert.match(rows[0], /<label for="f-dog_corner">Corner<\/label>/);
});

test("the flag rows name each programme by its title", () => {
  const html = keep(`<table>${render(<tbody>{programmes.map((p) => <FlagRow key={p.id} programme={p} onFlag={noop} />)}</tbody>)}</table>`);
  assert.match(html, /<label for="flag-g1">Harbour lights<\/label>/);
  assert.match(html, /<option selected value="new"/);
});

test("each series has its own In a row choice, named for it; a film has none (DASH-853)", () => {
  const choices = [{ value: "1", label: "1 in a row" }, { value: "3", label: "3 in a row" }];
  const rows = [{ ...programmes[0], run: "3" }, { id: "f9", title: "A quiet harbour", kind: "Film", flag: "auto", run: null }];
  const html = keep(`<table>${render(<tbody>{rows.map((p) => <FlagRow key={p.id} programme={p} onFlag={noop} runChoices={choices} channelRun="1" onRun={noop} />)}</tbody>)}</table>`);
  assert.match(html, /aria-label="Episodes in a row for Harbour lights"/);
  assert.match(html, /<option value(="")?>Channel setting \(1\)<\/option>/);
  assert.match(html, /<option selected value="3"/);
  assert.match(html, /Not a series/);
});

test("the preview stage uses the design system's markup and names each corner", () => {
  const html = keep(render(<PreviewStage title="Comedy preview" values={values} names={{ station: "Home TV", channel: "Comedy" }} moment="start_bar" paused={false} replaying={false} status="Logo placed at top left." onCorner={noop} onMoment={noop} onPause={noop} onReplay={noop} />));
  assert.match(html, /class="preview-stage"[^>]*data-logo-corner="top-left"/);
  for (const w of ["top left", "top right", "bottom left", "bottom right"]) assert.match(html, new RegExp(`aria-label="Place logo ${w}"`));
  assert.equal((html.match(/aria-pressed="true"/g) || []).length, 2, "one corner and one moment");
  assert.match(html, /role="status"[^>]*>Logo placed at top left\./);
});

test("the display menu has the five preferences and a button named for what it opens", () => {
  const html = keep(render(<DisplayMenu prefs={DEFAULT_PREFS} open onToggle={noop} onChange={noop} onReset={noop} />));
  for (const w of ["Theme", "High contrast", "Text size", "Wider spacing", "Motion", "Drop shadows", "Reset display preferences"]) assert.ok(html.includes(w), w);
  assert.match(html, /aria-expanded="true" aria-controls="display-panel"/);
});

test("the top areas are the five of the plan, the current one marked", () => {
  const html = keep(render(<Areas area="settings" />));
  for (const w of ["Networks and channels", "Schedule", "Broadcast packs", "Media library", "Station settings"]) assert.ok(html.includes(w), w);
  assert.equal((html.match(/aria-current="page"/g) || []).length, 1);
});
