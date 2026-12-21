// Troubleshoot a channel (DASH-850, issue 347): one button runs the channel's FFmpeg once for a few seconds, on demand only, and shows how
// it went: a summary, the settings that made the command, what the programme's file holds, FFmpeg's log and the command itself.
import { Fragment } from "preact";
import { useState } from "preact/hooks";
import * as api from "./api.js";
import { focusSoon } from "./common.jsx";

export function TroubleshootSection({ cid, say, fail }) {
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState(null);
  async function go() {
    if (busy) return;
    setBusy(true); setReport(null);
    say("Running the channel for about 6 seconds");
    try {
      const r = await api.op({ op: "troubleshoot", id: cid });
      setReport(r.report); say(r.said); fail("");
      focusSoon("#ts-result-h");
    } catch (e) {
      fail(e.message); say("");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <p>If a channel will not play, or plays with a fault, run it here once. The channel's FFmpeg runs for about 6 seconds, as the stream would run it now, and its picture goes nowhere, so nobody watching is affected. Then this page shows what FFmpeg said, the settings that made its command and what the programme's file holds.</p>
      <p class="hint">It runs only when you select the button. It counts as one of the channels playing at once while it runs.</p>
      <p><button type="button" class="btn btn--primary" id="ts-run" aria-disabled={busy ? "true" : undefined} onClick={go}>{busy ? "Running the channel" : "Run the channel once"}</button></p>
      {busy && <p class="studio-pick" id="ts-busy">Running the channel for about 6 seconds.</p>}
      {report && <TroubleshootReport report={report} />}
    </div>
  );
}

// The report, drawn from what it is given, so the tests can render it.
export function TroubleshootReport({ report }) {
  const counts = { error: 0, warning: 0 };
  report.log.forEach((l) => { if (l.level in counts) counts[l.level] += 1; });
  return (
    <section class="studio-block" aria-labelledby="ts-result-h">
      <h3 id="ts-result-h" tabIndex={-1}>What the check found</h3>
      <div class="notice" data-tone={report.tone}><div class="notice__body"><span class="notice__title">{report.tone === "success" ? "It played" : "It did not play cleanly"}</span><p>{report.summary}</p></div></div>
      <h3 id="ts-settings-h">Settings</h3>
      <dl class="facts studio-kept">{report.settings.map((r) => <Fragment key={r.what}><dt>{r.what}</dt><dd>{r.value}</dd></Fragment>)}</dl>
      <h3 id="ts-media-h">Media details</h3>
      <table class="table table--list"><caption class="visually-hidden">What the programme's file holds</caption>
        <thead><tr><th scope="col">Part</th><th scope="col">Details</th></tr></thead>
        <tbody>{report.media.map((r, i) => <tr key={i}><th scope="row">{r.what}</th><td>{r.details}</td></tr>)}</tbody>
      </table>
      <section class="log-view" data-wrap aria-labelledby="ts-log-h">
        <h3 id="ts-log-h">FFmpeg's log</h3>
        <p class="log-view__count">{report.log.length} lines: {counts.error} errors and {counts.warning} warnings.</p>
        <div class="log-view__scroll" role="region" tabIndex={0} aria-label="FFmpeg's log lines">
          <ol class="log-view__lines">{report.log.length === 0 ? <li class="log-view__line"><span class="log-view__time" /><span class="log-view__level">info</span><span class="log-view__text">FFmpeg said nothing.</span></li>
            : report.log.map((l, i) => <li key={i} class="log-view__line" data-level={l.level}><span class="log-view__time">{i + 1}</span><span class="log-view__level">{l.level}</span><span class="log-view__text">{l.text}</span></li>)}</ol>
        </div>
      </section>
      <details class="disclosure">
        <summary>The command FFmpeg ran</summary>
        <p class="hint">The Jellyfin key is hidden.</p>
        <pre class="code-block"><code>{report.command}</code></pre>
      </details>
    </section>
  );
}
