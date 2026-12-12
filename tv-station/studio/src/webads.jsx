// Videos from a YouTube address as short videos for the breaks (DASH-544, phase 4b). Youtarr, a separate app, fetches each one in the
// quiet hours; the plug-in then trims it, levels its sound and keeps it as one of its own files. Nothing plays from the site.
import { useCallback, useEffect, useState } from "preact/hooks";
import * as api from "./api.js";
import { focusSoon } from "./common.jsx";
import { clock } from "./packs-logic.js";
import { videoProblem } from "./marks-logic.js";

const when = (t) => (t ? new Date(t * 1000).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "");

export function WebAdverts({ channels, say, fail, reload }) {
  const [d, setD] = useState(null);
  const [form, setForm] = useState({ url: "", keep: "30", to: "station" });
  const [problem, setProblem] = useState("");
  const [conn, setConn] = useState(null); // the Connect Youtarr form, open: { url, key, folder, problem, field }
  const read = useCallback(() => api.get("adverts_web").then(setD).catch((e) => fail(e.message)), []);
  useEffect(() => { read(); }, []);
  if (!d) return <p>Loading the video addresses.</p>;

  async function connect(e) {
    e.preventDefault();
    try {
      const r = await api.op({ op: "youtarr_set", url: conn.url, key: conn.key, folder: conn.folder });
      setD(r); setConn(null); say(r.said); fail(""); focusSoon(r.connected ? "#wa-url" : "#wa-connect");
    } catch (er) {
      const m = er.message;
      const field = /key/i.test(m) ? "wa-key" : /folder/i.test(m) ? "wa-folder" : "wa-base";
      setConn({ ...conn, problem: m, field }); say(""); focusSoon(`#${field}`);
    }
  }
  async function add(e) {
    e.preventDefault();
    const wrong = videoProblem(form.url);
    if (wrong) { setProblem(wrong); focusSoon("#wa-url"); return; }
    try {
      const r = await api.op({ op: "web_advert_add", url: form.url, keep: Number(form.keep), to: form.to });
      setD(r); setProblem(""); setForm({ ...form, url: "" }); say(r.said); fail(""); focusSoon(`#wa-row-${r.focus}`);
    } catch (er) { setProblem(er.message); say(""); focusSoon("#wa-url"); }
  }
  async function act(op, row, i) {
    try {
      const r = await api.op({ op, id: row.id });
      setD(r); say(r.said); fail("");
      if (op === "web_advert_remove") { const next = r.rows[i] || r.rows[i - 1]; focusSoon(next ? `#wa-row-${next.id}` : "#wa-url"); reload(); }
      else focusSoon(`#wa-row-${row.id}`);
    } catch (er) { fail(er.message); }
  }
  const err = (id) => (conn?.field === id && conn.problem ? <p class="field-error" id={`${id}-err`} role="alert">{conn.problem}</p> : null);
  const desc = (id, hint) => [hint, conn?.field === id && conn.problem ? `${id}-err` : ""].filter(Boolean).join(" ") || undefined;
  return (
    <section class="studio-block" aria-labelledby="wa-h">
      <h3 id="wa-h">Add a video from YouTube</h3>
      <p>Youtarr, a separate app on your server, fetches the video in the quiet hours. The plug-in keeps the first part you choose, levels its sound and plays it from its own copy, never from YouTube. Use only videos you have the right to show. YouTube's terms allow a download only where YouTube offers one or the owner gives permission.</p>
      {!d.connected && !conn && (
        <div class="notice" role="note"><p>Youtarr is not connected. Install Youtarr, make a download key in its Settings, API Keys, and share its video folder with this plug-in in Starboard. Then connect it here.</p>
          <p><button type="button" class="btn btn--primary" id="wa-connect" onClick={() => { setConn({ url: d.url, key: "", folder: d.folder || "", problem: "", field: "" }); focusSoon("#wa-base"); }}>Connect Youtarr</button></p></div>
      )}
      {d.connected && !conn && <p>Connected to Youtarr at {d.url}. Its videos are read from {d.folder}.{d.folder_ready ? "" : " That folder cannot be read now."} <button type="button" class="btn btn--quiet" id="wa-connect" onClick={() => { setConn({ url: d.url, key: "", folder: d.folder, problem: "", field: "" }); focusSoon("#wa-base"); }}>Change the connection</button></p>}
      {conn && (
        <form class="card studio-block" onSubmit={connect} noValidate aria-labelledby="wa-conn-h">
          <h4 id="wa-conn-h">Connect Youtarr</h4>
          <div class="field studio-field"><label for="wa-base">Youtarr's address</label><input class="input" id="wa-base" value={conn.url} autoComplete="off" aria-describedby={desc("wa-base", "wa-base-hint")} aria-invalid={conn.field === "wa-base" ? "true" : undefined} onInput={(e) => setConn({ ...conn, url: e.currentTarget.value })} />
            <p class="hint" id="wa-base-hint">Such as http://192.168.1.20:3087.</p>{err("wa-base")}</div>
          <div class="field studio-field"><label for="wa-key">Download key</label><input class="input" id="wa-key" type="password" autoComplete="off" value={conn.key} aria-describedby={desc("wa-key", "wa-key-hint")} aria-invalid={conn.field === "wa-key" ? "true" : undefined} onInput={(e) => setConn({ ...conn, key: e.currentTarget.value })} />
            <p class="hint" id="wa-key-hint">{d.has_key ? "A key is kept. Leave this empty to keep it." : "Made in Youtarr, in Settings, API Keys. It is kept in the plug-in's folder and never shown again."}</p>{err("wa-key")}</div>
          <div class="field studio-field"><label for="wa-folder">Youtarr's video folder</label><input class="input" id="wa-folder" value={conn.folder} autoComplete="off" aria-describedby={desc("wa-folder", "wa-folder-hint")} aria-invalid={conn.field === "wa-folder" ? "true" : undefined} onInput={(e) => setConn({ ...conn, folder: e.currentTarget.value })} />
            <p class="hint" id="wa-folder-hint">The folder Youtarr saves videos in, as this plug-in reads it: a folder inside {d.media_root}.</p>{err("wa-folder")}</div>
          <p class="studio-tools"><button type="submit" class="btn btn--primary">Save the connection</button> <button type="button" class="btn" onClick={() => { setConn(null); focusSoon("#wa-connect"); }}>Cancel</button></p>
        </form>
      )}
      {d.connected && (
        <form class="studio-row" onSubmit={add} noValidate>
          <div class="field studio-field"><label for="wa-keep">Keep the first</label><select class="select" id="wa-keep" value={form.keep} onChange={(e) => setForm({ ...form, keep: e.currentTarget.value })}>{d.keep_choices.map((k) => <option key={k} value={String(k)}>{k} seconds</option>)}</select></div>
          <div class="field studio-field"><label for="wa-to">For</label><select class="select" id="wa-to" value={form.to} onChange={(e) => setForm({ ...form, to: e.currentTarget.value })}><option value="station">Network-wide</option>{channels.map((c) => <option key={c.id} value={c.id}>{c.name} only</option>)}</select></div>
          <div class="field studio-field"><label for="wa-url">YouTube address</label><div class="input-group"><input class="input" id="wa-url" type="url" autoComplete="off" value={form.url} aria-describedby={`wa-url-hint${problem ? " wa-url-err" : ""}`} aria-invalid={problem ? "true" : undefined} onInput={(e) => { setForm({ ...form, url: e.currentTarget.value }); setProblem(""); }} />
            <button type="submit" class="btn btn--primary">Add the address</button></div>
            <p class="hint" id="wa-url-hint">The address of one video. Vimeo addresses cannot be added, because Youtarr fetches YouTube only.</p>
            {problem && <p class="field-error" id="wa-url-err" role="alert">{problem}</p>}</div>
        </form>
      )}
      {d.rows.length > 0 && (
        <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">Videos from YouTube addresses</caption>
          <thead><tr><th scope="col">Video</th><th scope="col">Keep</th><th scope="col">For</th><th scope="col">State</th><th scope="col">Fetched</th><th scope="col">Change</th></tr></thead>
          <tbody>{d.rows.map((r, i) => (
            <tr key={r.id}><th scope="row" id={`wa-row-${r.id}`} tabIndex={-1}>{r.title || r.url}{r.title && <span class="hint"> {r.url}</span>}</th><td>{r.dur ? clock(r.dur) : `${r.keep} seconds`}</td><td>{r.for}</td>
              <td>{r.words}</td><td>{when(r.fetched) || "Not yet"}</td>
              <td><span class="studio-tools">{r.status === "failed" && <button type="button" class="btn btn--quiet" aria-label={`Ask again: ${r.title || r.url}`} onClick={() => act("web_advert_again", r, i)}>Ask again</button>}
                <button type="button" class="btn btn--quiet" aria-label={`Take off the list: ${r.title || r.url}`} onClick={() => act("web_advert_remove", r, i)}>Take off the list</button></span></td></tr>))}</tbody></table></div>
      )}
      {d.rows.length > 0 && <p class="hint">Taking an address off the list keeps the short video made from it. Remove that in the list of files that follows.</p>}
    </section>
  );
}
