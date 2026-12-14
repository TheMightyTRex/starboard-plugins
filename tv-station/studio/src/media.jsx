// Media library (phase 4): the buckets of files (idents, bumpers, coming-up trailers, your own short videos, public messages) with scope
// assignment, drag-and-drop and button upload and server folder mounting, and the music pool with its inline trim, credit and licence.
// Reads and writes go through the studio's JSON API, which calls the old File lists and Music pages' own functions.
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { Chip, Confirm, Heading, focusSoon } from "./common.jsx";
import { WebAdverts } from "./webads.jsx";
import { MEDIA_SORTS, bucketHref, clock, folderState, lastWords, playedWords, queryOf, secondsOf, sizeWords, trimSummary, windowOf } from "./packs-logic.js";

const BUCKET_IDS = ["idents", "bumpers", "clips", "extras", "psa", "folders", "music"];

export function MediaArea({ route, say, fail }) {
  const bucket = BUCKET_IDS.includes(route.bucket) ? route.bucket : "idents";
  const [data, setData] = useState(null);
  const load = useCallback(() => api.get(`media?kind=${bucket === "bumpers" || bucket === "music" ? "" : bucket}`).then((d) => { setData(d); return d; }).catch((e) => fail(e.message)), [bucket]);
  useEffect(() => { setData(null); load(); }, [load]);
  if (!data) return <div><Heading>Media library</Heading><p>Loading the media library.</p></div>;
  const b = data.buckets.find((x) => x.id === bucket);
  return (
    <div>
      <Heading>Media library</Heading>
      <nav aria-label="Media buckets" class="studio-buckets"><ul>{data.buckets.map((x) => (
        <li key={x.id}><a href={bucketHref(x.id)} class="studio-bucket" aria-current={x.id === bucket ? "page" : undefined}>{x.name}<span class="visually-hidden">, {x.count} file{x.count === 1 ? "" : "s"}</span> <span class="chip" aria-hidden="true">{x.count}</span></a></li>))}</ul></nav>
      <h2 class="studio-h2" id="bucket-h">{b.name}</h2>
      <p>{b.about}</p>
      {bucket === "bumpers" && <p><a class="studio-link" href="#/packs">Open Broadcast packs</a> to choose a pack with its own break bumpers. This station's pack has {b.count}.</p>}
      {bucket === "extras" && <WebAdverts channels={data.channels || []} say={say} fail={fail} reload={load} />}
      {bucket === "music" ? <MusicPool data={data} say={say} fail={fail} /> : bucket === "folders" ? <Folders say={say} fail={fail} reload={load} /> : bucket !== "bumpers" && <Files key={bucket} bucket={b} data={data} reload={load} say={say} fail={fail} />}
    </div>
  );
}

function Files({ bucket, data, reload, say, fail }) {
  const role = bucket.role;
  const [f, setF] = useState({ q: "", scope: "all", channel: data.cid, length: "any", sound: "any", sort: "name", order: "", page: 1 });
  const [list, setList] = useState(data);
  const [picked, setPicked] = useState({});
  const [to, setTo] = useState("station");
  const [target, setTarget] = useState("station");
  const [drop, setDrop] = useState(false);
  const [busy, setBusy] = useState("");
  const [mount, setMount] = useState({ label: "", path: "" });
  const first = useRef(true);
  const read = useCallback(() => api.get(`media?${queryOf({ ...f, kind: role })}`).then(setList).catch((e) => fail(e.message)), [f, role]);
  useEffect(() => { if (first.current) { first.current = false; return; } read(); }, [f]);
  const set = (part) => setF((x) => ({ ...x, page: 1, ...part }));
  const chosen = Object.keys(picked).filter((k) => picked[k]);
  const names = Object.fromEntries(list.channels.map((c) => [c.id, c.name]));
  const scopeName = (id) => (id === "station" ? "network-wide" : names[id] || "the channel");
  async function upload(files) {
    const all = [...files];
    for (let i = 0; i < all.length; i++) {
      setBusy(`Adding ${all[i].name}, ${i + 1} of ${all.length}`);
      try { const r = await api.upload("media", { role, to }, all[i]); say(r.said); fail(""); } catch (e) { fail(e.message); setBusy(""); await read(); return; }
    }
    setBusy(""); await Promise.all([read(), reload()]); focusSoon("#md-choose");
  }
  async function change(op) {
    try {
      const r = await api.op({ op: "files", args: { op, keys: chosen, to: target } });
      setPicked({}); say(r.said); fail(""); await read(); focusSoon("#md-assign");
    } catch (e) { fail(e.message); }
  }
  async function doMount(e) {
    e.preventDefault();
    try { const r = await api.op({ op: "mount", role, to, path: mount.path, label: mount.label }); say(r.said); fail(""); await Promise.all([read(), reload()]); focusSoon("#md-mount-path"); } catch (er) { fail(er.message); focusSoon("#md-mount-path"); }
  }
  const pages = list.pages || 1;
  return (
    <div>
      <div class="media-intake" role="group" aria-label={`Add to ${bucket.name}`}>
        <div class="media-intake__scope"><label for="md-to">Assign new files to</label>
          <select class="select" id="md-to" value={to} onChange={(e) => setTo(e.currentTarget.value)}><option value="station">Network-wide</option>{list.channels.map((c) => <option key={c.id} value={c.id}>{c.name} only</option>)}</select></div>
        <div class={`media-intake__dropzone${drop ? " is-dragover" : ""}`} onDragOver={(e) => { e.preventDefault(); setDrop(true); }} onDragLeave={() => setDrop(false)} onDrop={(e) => { e.preventDefault(); setDrop(false); upload(e.dataTransfer.files); }}>
          <p>Drop video files here</p>
          <input type="file" id="md-file" hidden multiple accept="video/*" onChange={(e) => { upload(e.currentTarget.files); e.currentTarget.value = ""; }} />
          <button type="button" class="btn" id="md-choose" onClick={() => document.getElementById("md-file").click()}>Choose files</button>
          <p class="hint" role="status">{busy}</p></div>
        <form class="media-intake__mount" onSubmit={doMount} noValidate>
          <div class="field"><label for="md-mount-label">Folder label</label><input class="input" id="md-mount-label" maxLength={40} value={mount.label} onInput={(e) => setMount({ ...mount, label: e.currentTarget.value })} /></div>
          <div class="field"><label for="md-mount-path">Server folder path</label><input class="input" id="md-mount-path" value={mount.path} aria-describedby="md-mount-hint" onInput={(e) => setMount({ ...mount, path: e.currentTarget.value })} />
            <p class="hint" id="md-mount-hint">{list.mount.ready ? `A folder inside ${list.mount.root}. Up to ${list.mount.most} video files are copied in, and the folder is not changed.` : "No server folder is shared with this plug-in yet. Share one in Starboard, in the settings for this plug-in."}</p></div>
          <button type="submit" class="btn" disabled={!list.mount.ready}>Mount folder</button>
        </form>
      </div>
      <section class="studio-block" aria-labelledby="md-list-h">
        <h3 id="md-list-h">Files in {bucket.name.toLowerCase()}</h3>
        <div class="studio-row">
          <div class="field studio-field"><label for="md-q">Search files</label><input class="input" id="md-q" type="search" value={f.q} onInput={(e) => set({ q: e.currentTarget.value })} /></div>
          <div class="field studio-field"><label for="md-ch">For the channel</label><select class="select" id="md-ch" value={f.channel} onChange={(e) => set({ channel: e.currentTarget.value })}>{list.channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          <div class="field studio-field"><label for="md-scope">Show</label><select class="select" id="md-scope" value={f.scope} onChange={(e) => set({ scope: e.currentTarget.value })}>{Object.entries(list.scopes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div class="field studio-field"><label for="md-length">Length</label><select class="select" id="md-length" value={f.length} onChange={(e) => set({ length: e.currentTarget.value })}>{Object.entries(list.lengths).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div class="field studio-field"><label for="md-sound">Sound</label><select class="select" id="md-sound" value={f.sound} onChange={(e) => set({ sound: e.currentTarget.value })}>{Object.entries(list.sounds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div class="field studio-field"><label class="studio-check"><input type="checkbox" checked={f.order === "desc"} onChange={(e) => set({ order: e.currentTarget.checked ? "desc" : "" })} /> Highest or latest first</label></div>
          <div class="field studio-field"><label for="md-sort">Sort by</label><select class="select" id="md-sort" value={f.sort} onChange={(e) => set({ sort: e.currentTarget.value })}>{MEDIA_SORTS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></div>
        </div>
        <p class="studio-pick" role="status">{list.total === 0 ? "No files match." : `${list.total} file${list.total === 1 ? "" : "s"}, page ${f.page} of ${pages}.`}</p>
        {list.rows.length > 0 && (
          <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">{bucket.name}</caption>
            <thead><tr><th scope="col">Choose</th><th scope="col">First frame</th><th scope="col">File</th><th scope="col">Length</th><th scope="col">Size</th><th scope="col">Sound</th><th scope="col">Played</th><th scope="col">Last played</th><th scope="col">Held by</th><th scope="col">Used by</th></tr></thead>
            <tbody>{list.rows.map((r) => (
              <tr key={r.key}><td><label class="check"><input type="checkbox" checked={Boolean(picked[r.key])} aria-label={`Choose ${r.title}`} onChange={(e) => setPicked({ ...picked, [r.key]: e.currentTarget.checked })} /></label></td>
                <td><img class="studio-frame" loading="lazy" width="160" height="90" src={`${api.rootUrl()}/studio/api/frame?key=${encodeURIComponent(r.key)}`} alt={`First frame of ${r.title}`} onError={(e) => { e.currentTarget.alt = `No picture yet for ${r.title}`; }} /></td>
                <th scope="row">{r.title}</th><td>{clock(r.dur)}</td><td>{sizeWords(r.size)}</td><td>{r.audio ? "With sound" : "No sound"}{r.gain ? `, levelled ${r.gain > 0 ? "up" : "down"} ${Math.abs(r.gain)} dB` : ""}</td><td>{playedWords(r.plays)}</td><td>{lastWords(r.last)}</td>
                <td>{r.held_names.join(", ")}</td><td>{r.used_names.length ? r.used_names.join(", ") : "No channel"}</td></tr>))}</tbody></table></div>
        )}
        <div class="studio-tools">
          <button type="button" class="btn" disabled={f.page <= 1} onClick={() => setF({ ...f, page: f.page - 1 })}>Earlier files</button>
          <button type="button" class="btn" disabled={f.page >= pages} onClick={() => setF({ ...f, page: f.page + 1 })}>Later files</button>
        </div>
        <div class="studio-row"><div class="field studio-field"><label for="md-assign">Assign the chosen files to</label>
          <select class="select" id="md-assign" value={target} onChange={(e) => setTarget(e.currentTarget.value)}><option value="station">Network-wide</option>{list.channels.map((c) => <option key={c.id} value={c.id}>{c.name} only</option>)}</select></div>
          <p class="studio-tools"><button type="button" class="btn btn--primary" disabled={chosen.length === 0} onClick={() => change("add")}>Add {chosen.length || ""} chosen to {scopeName(target)}</button>
            <button type="button" class="btn" disabled={chosen.length === 0} onClick={() => change("remove")}>Remove {chosen.length || ""} chosen from {scopeName(target)}</button></p></div>
        <p class="hint">Removing takes a file off that list only. The file stays in the plug-in's folder.</p>
      </section>
    </div>
  );
}

// The audio trimmer part: two plain-text times drive the sliders and the picture; either way of setting them works alone.
// The folder structure (DASH-551): choose the folder from the server's shared folder, then make what is missing. Nothing is moved or deleted.
function Folders({ say, fail, reload }) {
  const [info, setInfo] = useState(null);
  const [listing, setListing] = useState(null);
  const read = useCallback(() => api.get("folders").then(setInfo).catch((e) => fail(e.message)), []);
  const browse = (path) => api.get(`browse/${encodeURIComponent(path || "")}`).then(setListing).catch((e) => { fail(e.message); setListing(null); });
  useEffect(() => { read(); }, []);
  async function run(body, focus) {
    try { const r = await api.op(body); setInfo(r); say(r.said); fail(""); setListing(null); reload(); if (focus) focusSoon(focus); } catch (e) { fail(e.message); say(""); }
  }
  if (!info) return <p>Loading the folders.</p>;
  return (
    <div>
      <p>{info.root ? `The media folders are kept in ${info.root}.` : "No folder is chosen yet."} A Global folder holds what every channel can use. Each channel has its own folder with {info.sub.join(", ")} inside. Making the folders only adds what is missing: nothing is moved or deleted, and the plug-in never moves an existing folder by itself.</p>
      {!info.ready && <p class="hint">No server folder is shared with this plug-in yet. Share one in Starboard, in the settings for this plug-in.</p>}
      <p class="studio-tools"><button type="button" class="btn" id="fo-choose" disabled={!info.ready} aria-expanded={listing ? "true" : "false"} aria-controls="fo-browse" onClick={() => (listing ? setListing(null) : browse(info.root || info.media_root))}>{listing ? "Close the folder list" : "Choose the folder"}</button>
        <button type="button" class="btn btn--primary" disabled={!info.root} onClick={() => run({ op: "folders_create" }, "#fo-choose")}>Make the folders</button></p>
      {listing && (
        <section id="fo-browse" class="card" aria-labelledby="fo-browse-h"><h3 id="fo-browse-h">Folders in {listing.path}</h3>
          <ul>{listing.up && <li><button type="button" class="btn btn--quiet" onClick={() => browse(listing.up)}>Up one folder</button></li>}
            {listing.folders.map((f) => <li key={f.path}><button type="button" class="btn btn--quiet" onClick={() => browse(f.path)}>Open {f.name}</button></li>)}
            {listing.folders.length === 0 && <li>No folders inside this one.</li>}</ul>
          <p><button type="button" class="btn btn--primary" onClick={() => run({ op: "folders_set", path: listing.path }, "#fo-choose")}>Use {listing.path}</button></p></section>
      )}
      {info.rows.length > 0 && (
        <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">Media folders</caption>
          <thead><tr><th scope="col">For</th><th scope="col">Folder</th><th scope="col">State</th></tr></thead>
          <tbody>{info.rows.map((r) => <tr key={r.id}><th scope="row">{r.name}</th><td>{r.folder}</td><td>{folderState(r)}</td></tr>)}</tbody></table></div>
      )}
      {info.in_order && <p role="status">Every folder is in order.</p>}
    </div>
  );
}

export function Trimmer({ id, length, from, to, onFrom, onTo, errors }) {
  const w = windowOf(from, to, length);
  const a = secondsOf(from), b = secondsOf(to);
  return (
    <div class="waveform" data-audio-trimmer data-duration={length}>
      <div class="waveform__stage" aria-hidden="true"><div class="waveform__window" style={{ insetInlineStart: `${w.start}%`, inlineSize: `${w.size}%` }} /></div>
      <p class="small muted" role="status">{trimSummary(from, to, length)}</p>
      <div class="trim-times">
        <div class="field"><label for={`${id}-from`}>Trim from (minutes and seconds)</label>
          <input class="input" id={`${id}-from`} value={from} aria-invalid={errors.from ? "true" : undefined} aria-describedby={errors.from ? `${id}-from-err` : undefined} onInput={(e) => onFrom(e.currentTarget.value)} />
          <input class="range-input" type="range" min="0" max={Math.max(1, Math.floor(length) - 1)} value={a ?? 0} aria-label="Trim from, slider" onInput={(e) => onFrom(clock(e.currentTarget.value))} />
          {errors.from && <p class="field-error" id={`${id}-from-err`} role="alert">{errors.from}</p>}</div>
        <div class="field"><label for={`${id}-to`}>Trim to (minutes and seconds)</label>
          <input class="input" id={`${id}-to`} value={to} aria-invalid={errors.to ? "true" : undefined} aria-describedby={errors.to ? `${id}-to-err` : undefined} onInput={(e) => onTo(e.currentTarget.value)} />
          <input class="range-input" type="range" min="2" max={Math.max(2, Math.floor(length))} value={b ?? Math.floor(length)} aria-label="Trim to, slider" onInput={(e) => onTo(clock(e.currentTarget.value))} />
          {errors.to && <p class="field-error" id={`${id}-to-err`} role="alert">{errors.to}</p>}</div>
      </div>
    </div>
  );
}

function MusicPool({ data, say, fail }) {
  const [cid, setCid] = useState(data.cid);
  const [m, setM] = useState(null);
  const [trim, setTrim] = useState(null); // { ref, title, dur, licence, credit }
  const [form, setForm] = useState({ from: "0:00", to: "0:15", fit: "fade", pack_file: "*" });
  const [errors, setErrors] = useState({});
  const [heard, setHeard] = useState("");
  const [off, setOff] = useState(false);
  const audio = useRef(null);
  const read = useCallback((c) => api.get(`music?channel=${c || ""}`).then(setM).catch((e) => fail(e.message)), []);
  useEffect(() => { read(cid); return () => audio.current?.pause(); }, [cid]);
  async function act(body, words, focus) {
    try { const r = await api.op({ op: "music", args: { ...body, cid } }); setM(r); setErrors({}); say(r.said || words); fail(""); if (focus) focusSoon(focus); return r; } catch (e) { return Promise.reject(e); }
  }
  const run = (body, words, focus) => act(body, words, focus).catch((e) => { fail(e.message); say(""); });
  async function save(e) {
    e.preventDefault();
    try { await act({ action: "save_ident", pack_file: form.pack_file, track: trim.ref, from: form.from, to: form.to, fit: form.fit }, "Saved", "#mu-trim-h"); }
    catch (er) {
      const got = {};
      for (const x of er.fields || []) got[x.field] = x.message;
      const plain = Object.keys(got).length === 0;
      setErrors(got); if (plain) fail(er.message); else fail(""); say("");
      focusSoon(got.from ? "#mu-trim-from" : got.to ? "#mu-trim-to" : "#mu-trim-h");
    }
  }
  function listen(t) {
    if (heard === t.ref) { audio.current?.pause(); setHeard(""); say("Stopped."); return; }
    audio.current?.pause();
    audio.current = new Audio(`${api.rootUrl()}/${t.audio}`);
    audio.current.volume = 0.5;
    audio.current.onended = () => setHeard("");
    audio.current.play().then(() => { setHeard(t.ref); say(`Playing ${t.title}.`); }).catch(() => say("This browser could not play that track."));
  }
  if (!m) return <p>Loading the music pool.</p>;
  const tracks = [...m.pack_tracks.filter((t) => t.kind !== "missing"), ...m.mine, ...m.all_tracks];
  return (
    <div>
      <p>{m.pool.tracks} of {m.pool.most} tracks in the pool. {m.pack ? `The pack on this channel is ${m.pack.name}.` : "This channel has no pack."}</p>
      <div class="field studio-field"><label for="mu-ch">Music for the channel</label>
        <select class="select" id="mu-ch" value={cid} onChange={(e) => setCid(e.currentTarget.value)}>{m.channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
      {m.channels.length === 0 && <p>This station has no channels yet.</p>}
      <section class="studio-block" aria-labelledby="mu-tracks-h"><h3 id="mu-tracks-h">Tracks</h3>
        {tracks.length === 0 ? <p>No tracks yet. Add a music volume with Add music.</p> : (
          <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">Music tracks</caption>
            <thead><tr><th scope="col">Track</th><th scope="col">Length</th><th scope="col">Licence</th><th scope="col">Actions</th></tr></thead>
            <tbody>{tracks.map((t) => {
              const used = m.trailers.some((x) => x.ref === t.ref);
              return (
                <tr key={t.ref}><th scope="row">{t.title}<span class="hint"> {t.maker}{t.state ? `, ${t.state.toLowerCase()}` : ""}{t.mood.length ? `, ${t.mood.join(" and ")}` : ""}{t.tempo ? `, ${t.tempo}` : ""}</span></th><td>{clock(t.dur)}</td><td>{t.licence || "Not known"}</td>
                  <td class="studio-tools">
                    <button type="button" class="btn" aria-pressed={heard === t.ref ? "true" : "false"} onClick={() => listen(t)}>Listen<span class="visually-hidden"> to {t.title}</span></button>
                    <button type="button" class="btn" id={`mu-trim-${t.ref.replace(/[^a-z0-9]/gi, "_")}`} onClick={() => { setTrim(t); setErrors({}); setForm({ ...form, from: "0:00", to: clock(Math.min(Math.floor(t.dur), Math.floor(Math.min(15, ...m.idents.map((i) => i.dur))))) }); focusSoon("#mu-trim-h"); }}>Trim<span class="visually-hidden"> {t.title} for a short title clip</span></button>
                    {t.kind !== "own" && <button type="button" class="btn" onClick={() => run({ action: used ? "remove_trailer" : "add_trailer", track: t.ref }, used ? "Removed from the coming-up trailers" : "Used for the coming-up trailers")}>{used ? "Stop using" : "Use"}<span class="visually-hidden"> {t.title} for coming-up trailers</span></button>}</td></tr>);
            })}</tbody></table></div>)}
      </section>
      {trim && (
        <section class="studio-block card" aria-labelledby="mu-trim-h"><h3 id="mu-trim-h" tabIndex={-1}>Trim {trim.title}</h3>
          <form onSubmit={save} noValidate>
            <div class="field studio-field"><label for="mu-clip">Short title clip</label>
              <select class="select" id="mu-clip" value={form.pack_file} onChange={(e) => setForm({ ...form, pack_file: e.currentTarget.value })}><option value="*">Every short title clip</option>{m.idents.map((i) => <option key={i.file} value={i.file}>{i.file}, {Math.round(i.dur)} seconds</option>)}</select></div>
            <Trimmer id="mu-trim" length={trim.dur} from={form.from} to={form.to} errors={errors} onFrom={(v) => setForm({ ...form, from: v })} onTo={(v) => setForm({ ...form, to: v })} />
            <div class="field studio-field"><label for="mu-fit">If the part is shorter than the clip</label>
              <select class="select" id="mu-fit" value={form.fit} onChange={(e) => setForm({ ...form, fit: e.currentTarget.value })}><option value="fade">Fade out at the end</option><option value="repeat">Repeat the part</option></select></div>
            <div class="credit-box"><div class="field"><label for="mu-licence">Licence</label><input class="input" id="mu-licence" readOnly value={trim.licence || "Not known. For your own use only."} /></div>
              <div class="field"><label for="mu-credit">Credit</label><textarea class="textarea" id="mu-credit" readOnly rows={3} value={trim.credit || "Not known. For your own use only."} aria-describedby="mu-credit-hint" />
                <p class="hint" id="mu-credit-hint">The licence and credit come from the music pool. They go with the pack when you export it, with a line saying the track was cut.</p></div></div>
            <p class="studio-tools"><button type="submit" class="btn btn--primary" disabled={m.channels.length === 0 || !m.pack?.has_idents}>Save this trim</button> <button type="button" class="btn" onClick={() => { setTrim(null); focusSoon("#mu-tracks-h"); }}>Close the trim</button></p>
            {!m.pack?.has_idents && <p class="hint">This channel's pack has no short title clips to put music on.</p>}
          </form></section>
      )}
      <section class="studio-block" aria-labelledby="mu-uses-h"><h3 id="mu-uses-h">Music on short title clips</h3>
        {m.uses.length === 0 ? <p>No music is set on a short title clip. They play their own sound.</p> : (
          <ul>{m.uses.map((u) => (
            <li key={u.pack_file}>{u.pack_file === "*" ? "Every short title clip" : u.pack_file}: {u.title}, {u.from_words} to {u.to_words}. <button type="button" class="btn btn--quiet" onClick={() => run({ action: "clear_ident", pack_file: u.pack_file }, "The short title clips play their own sound again", "#mu-tracks-h")}>Use its own sound<span class="visually-hidden"> on {u.pack_file === "*" ? "every short title clip" : u.pack_file}</span></button></li>))}</ul>)}
      </section>
      <section class="studio-block" aria-labelledby="mu-add-h"><h3 id="mu-add-h">Add music</h3>
        <p class="hint">A music volume is a zip of up to 60 MB, checked for its licences when it is added.</p>
        <input type="file" id="mu-file" hidden accept=".zip,application/zip" onChange={async (e) => { const f = e.currentTarget.files[0]; e.currentTarget.value = ""; if (!f) return; try { const r = await api.upload("music", {}, f); say(r.said); fail(""); await read(cid); } catch (er) { fail(er.message); } focusSoon("#mu-add"); }} />
        <p class="studio-tools"><button type="button" class="btn" id="mu-add" onClick={() => document.getElementById("mu-file").click()}>Choose a music volume</button></p>
        {m.volumes.length > 0 && <ul>{m.volumes.map((v) => <li key={v.id}>{v.name}, {v.tracks.length} tracks <button type="button" class="btn btn--quiet" onClick={() => setOff(v.id)}>Remove<span class="visually-hidden"> {v.name}</span></button></li>)}</ul>}
        {off && <Confirm id="mu-off" words="Remove this volume and its track files? Tracks in use by a channel stop it being removed. This cannot be undone." yes="Remove the volume" no="Keep it" onNo={() => { setOff(false); focusSoon("#mu-add"); }} onYes={async () => { const v = off; setOff(false); await run({ action: "remove_volume", volume: v }, "Removed", "#mu-add"); }} />}
      </section>
      <section class="studio-block" aria-labelledby="mu-exp-h"><h3 id="mu-exp-h">Export with the music I use</h3>
        <p class="hint">A copy of the channel's pack that carries only the tracks you use, each with its credit word for word.</p>
        <p class="studio-tools"><button type="button" class="btn" id="mu-exp" disabled={!m.pack} onClick={() => run({ action: "export" }, "The pack with your music is ready", "#mu-exp-link")}>Make the pack with my music</button></p>
        {m.export && (
          <div><p><a class="btn" id="mu-exp-link" href={`${api.rootUrl()}/${m.export.link}`}>Download {m.export.name}</a></p>
            {m.export.left_out?.length > 0 && <ul>{m.export.left_out.map((l) => <li key={l}>{l}</li>)}</ul>}</div>
        )}
      </section>
      <section class="studio-block" aria-labelledby="mu-cred-h"><h3 id="mu-cred-h">Music credits</h3>
        {m.credits.length === 0 ? <p>No music is in use yet, so there is nothing to credit.</p> : <ul>{m.credits.map((c) => <li key={c.title}><strong>{c.title}</strong>{c.maker ? `, ${c.maker}` : ""}. {c.licence}. {c.credit}</li>)}</ul>}
        <p><a class="studio-link" href={`${api.rootUrl()}/music/credits.txt`}>Open the credits as plain text</a></p>
      </section>
    </div>
  );
}
