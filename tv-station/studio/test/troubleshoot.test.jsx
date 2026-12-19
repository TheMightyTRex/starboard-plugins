import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { TroubleshootReport, TroubleshootSection } from "../src/troubleshoot.jsx";
import { CHANNEL_SECTIONS, parseRoute } from "../src/logic.js";

const out = process.env.STUDIO_OUT;
const keep = (html) => { if (out) appendFileSync(out, `${html}\n`); return html; };
const report = {
  tone: "danger", summary: "FFmpeg stopped after 0.4 seconds: Connection refused", ran_for: 0.4, exit: 1,
  log: [{ level: "info", text: "Input #0, matroska" }, { level: "warning", text: "Past duration too large" }, { level: "error", text: "Connection refused" }],
  command: 'ffmpeg -headers Authorization: MediaBrowser Token="(hidden)" -i http://jf/Videos/x/stream',
  settings: [{ what: "Playing now", value: "A programme: Film" }, { what: "Converting", value: "Yes" }],
  media: [{ what: "File", details: "Matroska, 1:30:00 long" }, { what: "Picture 0", details: "hevc, 1920 by 1080, HDR (smpte2084)" }],
};

test("Troubleshoot is the last section of a channel and opens by its address", () => {
  assert.equal(CHANNEL_SECTIONS.at(-1).id, "troubleshoot");
  assert.equal(parseRoute("#/channel/0123abcd/troubleshoot").section, "troubleshoot");
});

test("the section has one button and runs nothing until it is selected", () => {
  const html = keep(render(<TroubleshootSection cid="0123abcd" say={() => {}} fail={() => {}} />));
  assert.match(html, /id="ts-run"[^>]*>Run the channel once</);
  assert.doesNotMatch(html, /What the check found/);
});

test("the report: a summary, the settings, the media details, the log with its levels, and the command with the key hidden", () => {
  const html = keep(render(<TroubleshootReport report={report} />));
  assert.match(html, /<h3 id="ts-result-h" tabindex="-1">What the check found<\/h3>/);
  assert.match(html, /data-tone="danger"/);
  assert.match(html, /<dt>Converting<\/dt><dd>Yes<\/dd>/);
  assert.match(html, /<th scope="row">Picture 0<\/th><td>hevc, 1920 by 1080, HDR \(smpte2084\)<\/td>/);
  assert.match(html, /3 lines: 1 errors and 1 warnings/);
  assert.match(html, /data-level="error"/);
  assert.match(html, /role="region" tabindex="0" aria-label="FFmpeg&#39;s log lines"|role="region" tabindex="0" aria-label="FFmpeg's log lines"/);
  assert.match(html, /\(hidden\)/);
});
