// Broadcast packs (phase 4): the gallery of the plug-in's real packs, choosing a pack for a network or channel with where each choice comes
// from, and the pack customiser (a kit in progress) with its four tabs. Everything is read and written through the studio's JSON API, which
// uses the old Style and Branding pages' own functions, so both read and write the same files.
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { MOODS, STINGS, TEMPOS, audioSupported, play, scoreOf, stingScore, stop } from "./audio.js";
import { TARGET, fixColour, normHex, ratioInfo, ratioWords } from "./colour.js";
import { Chip, Confirm, Dialog, Heading, TabList, focusSoon } from "./common.jsx";
import { DOWNLOADS, FLASH_WARNING, KIND_WORDS, ZIP_LIMITS, zipRows, PACK_FILTERS, PACK_TABS, channelOptions, filterPacks, guardTone, guardWords, networkOptions, usedWords } from "./packs-logic.js";
import { originWords } from "./logic.js";

export function PacksArea({ route, model, say, fail }) {
  return route.kit ? <KitEditor key={route.kit} kid={route.kit} tab={route.tab} say={say} fail={fail} /> : <Gallery model={model} say={say} fail={fail} />;
}

// Audition: a music profile (mood and tempo) and the short logo sounds, made in the browser with Web Audio. Nothing is sent to the server.
export function Audition({ id = "aud" }) {
  const [mood, setMood] = useState("calm");
  const [tempo, setTempo] = useState("medium");
  const [now, setNow] = useState("");
  const [said, setSaid] = useState("");
  useEffect(() => stop, []);
  const start = (what, score) => {
    if (now === what) { stop(); setNow(""); setSaid("Stopped."); return; }
    if (!audioSupported()) { setSaid("This browser cannot play the audition."); return; }
    setNow(what);
    setSaid(`Playing ${what}.`);
    play(score, () => { setNow((n) => (n === what ? "" : n)); setSaid("Finished."); });
  };
  return (
    <section class="studio-block" aria-labelledby={`${id}-h`}>
      <h2 class="studio-h2" id={`${id}-h`}>Audition music and logo sounds</h2>
      <p class="hint">Played in this browser only, quietly, and made from notes, so nothing is sent to the server. The music for your channels is chosen in the Media library.</p>
      <div class="studio-row">
        <div class="field studio-field"><label for={`${id}-mood`}>Mood</label>
          <select class="select" id={`${id}-mood`} value={mood} onChange={(e) => setMood(e.currentTarget.value)}>{Object.entries(MOODS).map(([k, m]) => <option key={k} value={k}>{m.name}</option>)}</select></div>
        <div class="field studio-field"><label for={`${id}-tempo`}>Tempo</label>
          <select class="select" id={`${id}-tempo`} value={tempo} onChange={(e) => setTempo(e.currentTarget.value)}>{Object.keys(TEMPOS).map((k) => <option key={k} value={k}>{k.charAt(0).toUpperCase() + k.slice(1)}</option>)}</select></div>
      </div>
      <p class="studio-tools">
        <button type="button" class="btn" aria-pressed={now === "the music profile" ? "true" : "false"} onClick={() => start("the music profile", scoreOf(mood, tempo))}>Play the music profile</button>
        {Object.entries(STINGS).map(([k, s]) => (
          <button type="button" class="btn" key={k} aria-pressed={now === `the ${s.name.toLowerCase()} sting` ? "true" : "false"} onClick={() => start(`the ${s.name.toLowerCase()} sting`, stingScore(k))}>Play the {s.name.toLowerCase()} sting</button>
        ))}
      </p>
      <p class="visually-hidden" role="status">{said}</p>
    </section>
  );
}

function Gallery({ model, say, fail }) {
  const [data, setData] = useState(null);
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("all");
  const [pending, setPending] = useState(null);
  const load = useCallback(() => api.get("packs").then(setData).catch((e) => fail(e.message)), []);
  useEffect(() => { load(); }, []);
  async function run(body, words, focus) {
    try {
      const r = await api.op(body);
      await load();
      setPending(null);
      say(r.said || words || "Saved");
      fail("");
      if (focus) focusSoon(focus);
      return r;
    } catch (e) {
      if (FLASH_WARNING.test(e.message) && !body.confirm) { setPending({ body, words: e.message, focus }); say(""); fail(""); focusSoon("#pk-flash-yes"); } else { fail(e.message); say(""); }
      return null;
    }
  }
  async function startKit() {
    try {
      const r = await api.op({ op: "style", args: { op: "new" } });
      const id = (await api.get("kits")).kits[0]?.id;
      if (id) location.hash = `#/packs/kit/${id}/theme`;
      say(r ? "A new pack is started" : "");
    } catch (e) { fail(e.message); }
  }
  if (!data) return <div><Heading>Broadcast packs</Heading><p>Loading the packs.</p></div>;
  const shown = filterPacks(data.packs, data.handoff, { q, kind });
  const tier = data.network_tier_shown;
  const netRows = tier ? data.networks : data.networks.slice(0, 1);
  return (
    <div>
      <Heading>Broadcast packs</Heading>
      <p>A pack is the style and sound of a channel: its logo, short title clips, Coming up next card and coming-up trailers. Choose one for {tier ? "each network or channel" : "the station or a channel"}, or make a new one.</p>
      {pending && <Confirm id="pk-flash" words={pending.words.replace(/\. Choose it again to use it anyway$/, "")} yes="Choose it anyway" no="Keep what is chosen now"
        onYes={() => run({ ...pending.body, confirm: true }, "", pending.focus)} onNo={() => { setPending(null); say("Nothing was changed."); focusSoon(pending.focus || "#studio-main-heading"); }} />}
      <section class="studio-block" aria-labelledby="pk-choose-h">
        <h2 class="studio-h2" id="pk-choose-h">Choose a pack</h2>
        <p class="hint">Each pack is read for fast flashing and for loudness before it can be chosen. Sound is always played at -23 LUFS.</p>
        {netRows.map((n) => (
          <ChoiceRow key={n.id} id={`pk-net-${n.id}`} label={tier ? `Pack for the network ${n.name}` : "Pack for the station"} value={n.pack} options={networkOptions(data.packs)}
            chip={n.pack ? originWords("network", "network", tier) : "Pack default"} reset={null}
            onChange={(v) => run({ op: "pack_choose", scope: "network", id: n.id, pack: v }, v ? "Pack chosen" : "No pack chosen", `#pk-net-${n.id}`)} />
        ))}
        {data.channels.map((c) => {
          const net = data.networks.find((x) => x.id === c.network) || data.networks[0];
          return (
            <ChoiceRow key={c.id} id={`pk-ch-${c.id}`} label={`Pack for the channel ${c.name}`} value={c.mode} options={channelOptions(c, net, tier)}
              chip={originWords("channel", c.origin, tier)} reset={c.origin === "channel" ? `pack for ${c.name}` : null}
              onChange={(v) => run({ op: "pack_choose", scope: "channel", id: c.id, pack: v }, "Pack chosen", `#pk-ch-${c.id}`)}
              onReset={() => run({ op: "pack_choose", scope: "channel", id: c.id, pack: "" }, `${c.name} follows ${tier ? "its network" : "the station"} again`, `#pk-ch-${c.id}`)} />
          );
        })}
        {data.channels.length === 0 && <p>This station has no channels yet. Add one in <a href="#/">Networks and channels</a>.</p>}
      </section>
      <section class="studio-block" aria-labelledby="pk-all-h">
        <h2 class="studio-h2" id="pk-all-h">Your packs</h2>
        <div class="studio-row">
          <div class="field studio-field"><label for="pk-q">Search packs</label><input class="input" id="pk-q" type="search" value={q} onInput={(e) => setQ(e.currentTarget.value)} /></div>
          <div class="field studio-field"><span class="field__label" id="pk-kind-l">Show</span>
            <div class="filter-chips" role="group" aria-labelledby="pk-kind-l">{PACK_FILTERS.map((f) => <button type="button" key={f.id} id={`pk-kind-${f.id}`} class="filter-chip" aria-pressed={kind === f.id ? "true" : "false"} onClick={() => setKind(f.id)}>{f.label}</button>)}</div></div>
        </div>
        <p class="studio-pick" role="status">{shown.length === 0 ? "No packs match." : `${shown.length} pack${shown.length === 1 ? "" : "s"} shown.`}</p>
        <ul class="cards pack-gallery" style={{ "--card-rows": 7 }}>{shown.map((p) => <PackCard key={p.id} p={p} run={run} />)}</ul>
        {data.packs.length === 0 && data.handoff.length === 0 && <p>No packs yet. Start a new pack in Make a pack, or make the example pack.</p>}
      </section>
      <section class="studio-block" aria-labelledby="pk-new-h">
        <h2 class="studio-h2" id="pk-new-h">Make a pack</h2>
        <p><button type="button" class="btn btn--primary" id="pk-start" onClick={startKit}>Start a new pack</button>
          {!data.example.made && !data.example.making && <> <button type="button" class="btn" onClick={() => run({ op: "example_make" }, "", "#pk-start")}>Make the example pack</button></>}</p>
        {data.example.making && <p class="hint">The example pack is being made, which takes a minute or two. Open this view again then.</p>}
        {data.example.error && <p class="field-error">{data.example.error}</p>}
        {data.kits.length > 0 && (
          <div><h3>Packs you are making</h3>
            <ul>{data.kits.map((k) => <li key={k.id}><a class="studio-link" href={`#/packs/kit/${k.id}/theme`}>{k.name}<span class="visually-hidden">, {k.made ? "made" : "not made yet"}</span></a> <Chip tone={k.made ? "success" : "muted"}>{k.made ? "Made" : "Not made yet"}</Chip></li>)}</ul></div>
        )}
        {data.last_check?.file && <p class="hint">The last pack checked: {data.last_check.file}, {data.last_check.ok ? "checked and in use" : "not used"}.</p>}
      </section>
      <ZipSection data={data} run={run} reload={load} say={say} fail={fail} />
      <Audition />
    </div>
  );
}

// Add a pack from a zip (DASH-773) for the station or for one channel: the downloads to start from, then the file, then the check.
export function ZipSection({ data, run, reload, say, fail }) {
  const [to, setTo] = useState("station");
  const [file, setFile] = useState(null);
  const [state, setState] = useState("none"); // none, checking, done
  const [res, setRes] = useState(null);
  const [asking, setAsking] = useState(false);
  const root = api.rootUrl();
  const having = to === "station" ? data.packs.find((p) => p.id === "station") : data.packs.find((p) => p.id === `ch-${to}`);
  const targetName = to === "station" ? "the station" : data.channels.find((c) => c.id === to)?.name || "the channel";
  async function send() {
    setAsking(false);
    setState("checking"); setRes(null);
    say(`Checking ${file.name}.`);
    try {
      const r = await api.upload("packzip", { to }, file);
      setRes(r); setState("done"); setFile(null);
      say(r.said); fail("");
      if (r.ok) reload();
    } catch (e) {
      setState("none");
      fail(e.message); say("");
    }
    focusSoon("#z-res-h");
  }
  const rows = res ? zipRows(res) : null;
  const mine = data.example;
  return (
    <section class="studio-block" aria-labelledby="zip-h"><h2 class="studio-h2" id="zip-h">Add a pack from a zip</h2>
      <p>Made a pack somewhere else, or been sent one? Add it here. It is checked before anything changes: for the right files and sizes, for flashing and for loudness.</p>
      <h3>1. Start from the files</h3>
      <p class="hint">Not made a pack yet? These are the usual starting points.</p>
      <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">Files to start a pack from</caption>
        <thead><tr><th scope="col">File</th><th scope="col"><span class="visually-hidden">Download</span></th></tr></thead>
        <tbody>
          {DOWNLOADS.map((d) => (
            <tr key={d.file}><th scope="row">{d.name}<br /><span class="hint">{d.about}</span></th>
              <td><a class="btn" href={`${root}/download/${d.file}`} download>Download<span class="visually-hidden"> {d.name} ({d.file})</span></a></td></tr>
          ))}
          <tr><th scope="row">The example pack<br /><span class="hint" role="status">{mine.made ? "Example TV: a made-up channel with every part filled in. Made in code, free to use and change." : mine.making ? "Being made. Open this view again in a minute or two." : "Example TV: a made-up channel with every part filled in. Select Make the example pack, under Make a pack, to make it. The first time, it takes a minute or two."}</span></th>
            <td>{mine.made ? <a class="btn" href={`${root}/download/example-pack.zip`} download>Download<span class="visually-hidden"> the example pack (example-tv-broadcast-pack.zip)</span></a>
              : <span class="hint">Not made yet</span>}</td></tr>
        </tbody></table></div>
      <h3>2. Choose your zip</h3>
      <div class="field studio-field"><label for="z-to">Add it for</label>
        <select class="select" id="z-to" value={to} onChange={(e) => { setTo(e.currentTarget.value); setState("none"); setRes(null); }}>
          <option value="station">The station</option>
          {data.channels.map((c) => <option key={c.id} value={c.id}>The channel {c.name}</option>)}
        </select></div>
      <div class="field"><label for="z-file">The pack's zip file</label><p class="hint" id="z-hint">{ZIP_LIMITS}</p>
        <div class="file-field"><span class="btn file-field__button">Choose a file<input type="file" id="z-file" accept=".zip" aria-describedby="z-hint z-name" onChange={(e) => setFile(e.currentTarget.files[0] || null)} /></span>
          <span class={`file-field__name${file ? " is-chosen" : ""}`} id="z-name">{file ? `${file.name}, ${file.size > 1048576 ? (file.size / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(file.size / 1024)) + " KB"}` : "No file chosen"}</span></div></div>
      {having && <p class="hint">{`${targetName[0].toUpperCase()}${targetName.slice(1)} already has a pack, ${having.name}. Adding replaces it, and the old files cannot be brought back.`}</p>}
      <p class="studio-tools"><button type="button" class="btn btn--primary" id="z-go" disabled={!file || state === "checking"} onClick={() => (!/\.zip$/i.test(file.name) ? (fail(`Choose a file ending .zip, not ${file.name}`), say("")) : having ? setAsking(true) : send())}>Upload and check</button></p>
      <h3 id="z-res-h" tabIndex={-1}>3. The check</h3>
      {state === "none" && !res && <p class="hint">Choose a zip first. The check and its result show here.</p>}
      {state === "checking" && <div><p class="studio-pick" role="status">Checking {file?.name}. This takes a few seconds for a small pack and up to a minute for a large one.</p><div class="progress progress--busy" aria-hidden="true"><span /></div></div>}
      {rows && <ZipResult rows={rows} ok={res.ok} />}
      {asking && (
        <Dialog id="zip-replace" title={`Replace ${having.name}?`} onClose={() => { setAsking(false); focusSoon("#z-go"); }}
          foot={<><button type="button" class="btn btn--danger btn--primary" id="zip-replace-go" onClick={send}>Replace {having.name}</button><button type="button" class="btn btn--quiet" onClick={() => { setAsking(false); focusSoon("#z-go"); }}>Keep the old one</button></>}>
          <p>{targetName[0].toUpperCase() + targetName.slice(1)} uses the new files at once, if the zip passes its check. If it does not, nothing changes. The old files are deleted when it passes, and cannot be brought back.</p>
        </Dialog>
      )}
    </section>
  );
}

export function ZipResult({ rows, ok }) {
  return (
    <div>
      <div class="notice" data-tone={rows.tone} role={rows.tone === "danger" ? "alert" : "status"}><div class="notice__body"><span class="notice__title">{rows.title}</span><p>{rows.text}</p></div></div>
      <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">What the check found in the zip</caption>
        <thead><tr><th scope="col">Check</th><th scope="col">Result</th><th scope="col">What it found</th></tr></thead>
        <tbody>{rows.rows.map((r, i) => (
          <tr key={i}><th scope="row">{r.check}</th><td><Chip tone={r.tone}>{{ success: "Passed", warning: "Warning", danger: "Problem" }[r.tone]}</Chip></td>
            <td>{r.found}{r.todo && <span><br /><strong>What to do:</strong> {r.todo}</span>}</td></tr>
        ))}</tbody></table></div>
      {ok && <p>Choose it for a network or a channel in <a href="#/packs">Choose a pack</a>, or leave it as the station's pack.</p>}
    </div>
  );
}

function ChoiceRow({ id, label, value, options, chip, reset, onChange, onReset }) {
  return (
    <div class="field studio-field">
      <div class="inherit-row"><label for={id}>{label}</label>
        <div class="inherit-controls"><span class="chip" id={`${id}-origin`} data-tone={reset ? "info" : undefined}>{chip}</span>
          {reset && <button type="button" class="btn btn--compact inherit-reset" onClick={onReset}>Reset<span class="visually-hidden"> {reset}</span></button>}</div></div>
      <select class="select" id={id} value={value} aria-describedby={`${id}-origin`} onChange={(e) => onChange(e.currentTarget.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
    </div>
  );
}

function PackCard({ p, run }) {
  const hand = p.kind === "handoff";
  const [gone, setGone] = useState(false);
  const info = p.accent;
  return (
    <li class="card pack-card" aria-labelledby={`pc-${p.id.replace(/[^a-z0-9-]/gi, "_")}`}>
      <h3 class="card__title" id={`pc-${p.id.replace(/[^a-z0-9-]/gi, "_")}`}>{p.name}</h3>
      <p><Chip>{KIND_WORDS[p.kind]}</Chip> {!hand && <Chip tone={guardTone(p.guard)}>{guardWords(p.guard)}</Chip>}</p>
      <p>{p.summary}</p>
      {!hand && (
        <p class="pack-colours"><span class="pack-swatch" aria-hidden="true" style={{ background: p.colours.accent }} />
          Accent {p.colours.accent}, {ratioWords(info)} under black or white words</p>
      )}
      {!hand && <p class="hint">{usedWords(p.used_by)}</p>}
      {p.guard && !p.guard.ok && <ul class="hint">{[...p.guard.flash, ...p.guard.loudness].map((g) => <li key={g.file}>{g.file}: {g.words}</li>)}</ul>}
      <p class="card__actions actions">
        {!hand && <button type="button" class="btn" onClick={() => run({ op: "guard", pack: p.id }, "", `#pc-${p.id.replace(/[^a-z0-9-]/gi, "_")}`)}>Check for flashing and loudness<span class="visually-hidden"> in {p.name}</span></button>}
        {hand && <button type="button" class="btn btn--primary" onClick={() => run({ op: "handoff_use", name: p.id.slice(8) }, "", "#pk-q")}>Use this pack<span class="visually-hidden">: {p.name}</span></button>}
        {hand && !gone && <button type="button" class="btn" onClick={() => setGone(true)}>Take it out of the folder<span class="visually-hidden">: {p.name}</span></button>}
      </p>
      {hand && gone && <Confirm id={`pc-rm-${p.id.length}`} words={`Take ${p.name} out of the hand-off folder? The plug-in that made it can send it again.`} yes="Take it out" no="Keep it"
        onYes={() => run({ op: "handoff_remove", name: p.id.slice(8) }, "", "#pk-q")} onNo={() => { setGone(false); }} />}
    </li>
  );
}

// The colour field of the design system: a colour, its hex text, the live ratio in words and a one-press fix.
export function ColourField({ id, label, value, onCommit, disabled }) {
  const [hex, setHex] = useState(value);
  useEffect(() => setHex(value), [value]);
  const good = normHex(hex);
  const info = ratioInfo(good || value);
  const commit = (v) => { const n = normHex(v); if (n && n !== value) onCommit(n); else setHex(value); };
  return (
    <div class="colour-field">
      <label for={`${id}-hex`}>{label}</label>
      <div class="colour-field__controls">
        <input type="color" id={`${id}-picker`} value={good || value} aria-label={`${label} picker`} disabled={disabled} onInput={(e) => setHex(e.currentTarget.value.toUpperCase())} onChange={(e) => commit(e.currentTarget.value)} />
        <input class="input colour-field__hex" id={`${id}-hex`} value={hex} inputMode="text" spellcheck={false} disabled={disabled} aria-invalid={hex && !good ? "true" : undefined} aria-describedby={`${id}-ratio`}
          onInput={(e) => setHex(e.currentTarget.value)} onBlur={(e) => commit(e.currentTarget.value)} onKeyDown={(e) => e.key === "Enter" && commit(e.currentTarget.value)} />
        <span class="chip" id={`${id}-ratio`} role="status" data-tone={info.passes ? "success" : "danger"}>{ratioWords(info)}</span>
        {!info.passes && <button type="button" class="btn colour-field__fix" disabled={disabled} onClick={() => { const n = fixColour(good || value, TARGET); setHex(n); onCommit(n); }}>Adjust {label.toLowerCase()} for contrast</button>}
      </div>
      {hex && !good && <p class="field-error" role="alert">Enter a colour as six hexadecimal digits, for example #1B8A7F</p>}
    </div>
  );
}

function KitEditor({ kid, tab, say, fail }) {
  const [data, setData] = useState(null);
  const [pending, setPending] = useState(null);
  const [drop, setDrop] = useState(false);
  const [discard, setDiscard] = useState(false);
  const [channel, setChannel] = useState("station");
  const [busy, setBusy] = useState("");
  const mounted = useRef(true);
  const load = useCallback(() => api.get(`kit/${kid}`).then((d) => { if (mounted.current) setData(d); return d; }).catch((e) => fail(e.message)), [kid]);
  useEffect(() => { mounted.current = true; load(); return () => { mounted.current = false; }; }, [load]);
  const kit = data?.kit;
  // While the branding is being made, the page asks now and then, and only while it is on screen.
  useEffect(() => {
    if (!kit?.job?.running) return undefined;
    const t = setInterval(() => { if (document.visibilityState === "visible") load(); }, 2500);
    return () => clearInterval(t);
  }, [kit?.job?.running, load]);
  useEffect(() => { if (kit && tab) document.title = `${PACK_TABS.find((x) => x.id === tab)?.label || "Pack"} - ${kit.name || "New pack"} - Studio for your TV channels`; }, [tab, kit?.name]);
  if (!kit) return <div><Heading>New pack</Heading><p>Loading the pack.</p></div>;
  const running = Boolean(kit.job?.running);
  const act = async (args, words, focus, extra = {}) => {
    try {
      const r = await api.op({ op: "style", args: { ...args, kit: kid }, ...extra });
      setData(r); setPending(null);
      say(r.said || words || "Saved"); fail("");
      if (focus) focusSoon(focus);
      return r;
    } catch (e) {
      if (FLASH_WARNING.test(e.message) && !extra.confirm) { setPending({ args, words, focus }); say(""); fail(""); focusSoon("#kit-flash-yes"); } else { fail(e.message); say(""); }
      return null;
    }
  };
  const addFiles = async (list) => {
    const files = [...list];
    for (let i = 0; i < files.length; i++) {
      setBusy(`Adding ${files[i].name}, ${i + 1} of ${files.length}`);
      try { const r = await api.upload("style", { kit: kid }, files[i]); setData(r); } catch (e) { fail(e.message); setBusy(""); return; }
    }
    setBusy(""); say(`Added ${files.length} file${files.length === 1 ? "" : "s"}`); fail("");
  };
  const roleSet = (f, role) => act({ op: "set", files: [{ name: f.name, role }] }, `${f.name}: used as ${kit.roles[role]}`, `#role-${f.name.replace(/[^a-z0-9]/gi, "_")}`);
  const fileRow = (f) => {
    const key = f.name.replace(/[^a-z0-9]/gi, "_");
    return (
      <tr key={f.name}>
        <th scope="row">{f.name}{f.flash && <span class="hint"> Flashing warning: {f.flash}</span>}</th>
        <td><select class="select" id={`role-${key}`} aria-label={`Use of ${f.name}`} value={f.role} disabled={running} onChange={(e) => roleSet(f, e.currentTarget.value)}>{(f.roles || ["skip"]).map((r) => <option key={r} value={r}>{kit.roles[r]}</option>)}</select></td>
        <td><select class="select" aria-label={`Where ${f.name} came from`} value={f.origin || ""} disabled={running} onChange={(e) => act({ op: "set", files: [{ name: f.name, origin: e.currentTarget.value }] }, `${f.name}: where it came from saved`)}>
          <option value="">Not said yet</option>{Object.entries(kit.origins).map(([o, w]) => <option key={o} value={o}>{w}</option>)}</select></td>
        <td><input class="input" aria-label={`Link for ${f.name}`} defaultValue={f.link || ""} disabled={running} onChange={(e) => act({ op: "set", files: [{ name: f.name, link: e.currentTarget.value }] }, `${f.name}: link saved`)} /></td>
        <td><button type="button" class="btn" disabled={running} onClick={() => act({ op: "remove", name: f.name }, `Removed ${f.name}`, "#kit-add")}>Remove<span class="visually-hidden"> {f.name}</span></button></td>
      </tr>
    );
  };
  const filesTable = (rows, empty) => rows.length === 0 ? <p>{empty}</p> : (
    <div class="table-wrap"><table class="table table--list"><caption class="visually-hidden">Files in this pack</caption>
      <thead><tr><th scope="col">File</th><th scope="col">Use</th><th scope="col">Where it came from</th><th scope="col">Link</th><th scope="col">Remove</th></tr></thead>
      <tbody>{rows.map(fileRow)}</tbody></table></div>
  );
  const dropzone = (hint, accept) => (
    <div class="media-intake"><div class={`media-intake__dropzone${drop ? " is-dragover" : ""}`} onDragOver={(e) => { e.preventDefault(); setDrop(true); }} onDragLeave={() => setDrop(false)} onDrop={(e) => { e.preventDefault(); setDrop(false); addFiles(e.dataTransfer.files); }}>
      <p>{hint}</p>
      <input type="file" id="kit-file" hidden multiple accept={accept} onChange={(e) => { addFiles(e.currentTarget.files); e.currentTarget.value = ""; }} />
      <button type="button" class="btn" id="kit-add" disabled={running} onClick={() => document.getElementById("kit-file").click()}>Choose files</button>
      <p class="hint" role="status">{busy}</p></div></div>
  );
  const name = kit.name || "New pack";
  return (
    <div>
      <Heading>{name}</Heading>
      <p><a class="studio-link" href="#/packs">Back to Broadcast packs</a>. Everything you change is kept at once. {kit.reminder}</p>
      {pending && <Confirm id="kit-flash" words={(pending.words || "").replace(/\. Choose it again to use it anyway$/, "") || "This design has a flashing warning."} yes="Use it anyway" no="Do not use it"
        onYes={() => act(pending.args, "", pending.focus, { confirm: true })} onNo={() => { setPending(null); say("Nothing was changed."); }} />}
      <div class="tabs" data-ready="">
        <TabList label="Customise this pack" tabs={PACK_TABS} tab={tab} onSelect={(t) => { location.hash = `#/packs/kit/${kid}/${t}`; }} prefix="kit-tab" />
        <div role="tabpanel" class="tabs__panel" id="kit-tab-panel" aria-labelledby={`kit-tab-${tab}`} tabIndex={0}>
          {tab === "theme" && (
            <div>
              <div class="field studio-field"><label for="kit-name">Name of the pack</label>
                <input class="input" id="kit-name" maxLength={40} defaultValue={kit.name} disabled={running} onChange={(e) => act({ op: "set", name: e.currentTarget.value }, "Name saved")} /></div>
              <fieldset class="field-group"><legend>How the pack is made</legend>
                <label class="radio"><input type="radio" name="kit-mode" checked={kit.mode === "make"} disabled={running} onChange={() => act({ op: "set", mode: "make" }, "Starter made from a name and two colours", "#kit-mode-make")} id="kit-mode-make" /><span>Make it for me from a name and two colours</span></label>
                <label class="radio"><input type="radio" name="kit-mode" checked={kit.mode !== "make"} disabled={running} onChange={() => act({ op: "set", mode: "import" }, "Using your own files", "#kit-mode-import")} id="kit-mode-import" /><span>Use my own files</span></label>
              </fieldset>
              <h2 class="studio-h2">Colours</h2>
              <p class="hint">The words drawn on a colour are black or white, whichever reads better. AAA needs {TARGET} to 1, the level the plug-in aims for when it makes a pack. The adjust button moves the colour as little as it can.</p>
              <div class="colour-fields">
                <ColourField id="kit-c1" label="Main colour" value={kit.colours[0]} disabled={running} onCommit={(c) => act({ op: "set", colours: [c, kit.colours[1]] }, "Main colour saved", "#kit-c1-hex")} />
                <ColourField id="kit-c2" label="Second colour" value={kit.colours[1]} disabled={running} onCommit={(c) => act({ op: "set", colours: [kit.colours[0], c] }, "Second colour saved", "#kit-c2-hex")} />
              </div>
              {kit.mode === "make" && (
                <div class="field studio-field"><label for="kit-style">Style</label>
                  <select class="select" id="kit-style" value={kit.style} aria-describedby="kit-style-hint" disabled={running} onChange={(e) => act({ op: "set", style: e.currentTarget.value }, "Style saved")}>
                    <option value="">Choose a style</option>{kit.styles.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
                  <p class="hint" id="kit-style-hint">{kit.styles.find((s) => s.id === kit.style)?.blurb || "Each style draws your name on your two colours in its own way."}</p>
                  <label class="switch"><span class="check__text"><strong>Still pictures, no movement</strong></span><input type="checkbox" role="switch" checked={kit.still} disabled={running} onChange={(e) => act({ op: "set", still: e.currentTarget.checked }, "Saved")} /></label></div>
              )}
              <h2 class="studio-h2">Background video</h2>
              <p class="hint">Your own looping background for the Coming up next card or the coming-up trailers. Add the video here, then choose what it is used for under Audio and files.</p>
              {dropzone("Drop a background video here", "video/*")}
              {kit.files.filter((f) => f.kind === "video").length > 0 && <p class="hint">Videos added: {kit.files.filter((f) => f.kind === "video").map((f) => f.name).join(", ")}</p>}
            </div>
          )}
          {tab === "logo" && (
            <div>
              <h2 class="studio-h2">Logo</h2>
              {kit.mode === "make" ? (
                <div><p>{kit.logo ? `Your logo: ${kit.logo}.` : "No logo yet. A logo is a PNG with a clear background. Without one, the name is drawn."}</p>
                  {dropzone("Drop a PNG logo here", "image/png")}
                  {kit.logo && <p><button type="button" class="btn" disabled={running} onClick={() => act({ op: "set", drop_logo: true }, "The logo was removed", "#kit-add")}>Remove the logo</button></p>}</div>
              ) : (
                <div><p>Mark a file as the logo, a short title clip or a very short title clip with Use.</p>
                  {dropzone("Drop logos and title clips here", "image/png,video/*")}
                  {filesTable(kit.files.filter((f) => ["logo", "ident", "bumper", "skip"].includes(f.role) || f.kind !== "audio"), "No files yet.")}</div>
              )}
              <h2 class="studio-h2">Overlays</h2>
              <p>The corner logo, clock, label and title bars are chosen for each network or channel, because a pack does not hold them. They sit in Networks and channels, under Branding and overlays.</p>
              <p><a class="studio-link" href="#/">Open Networks and channels</a></p>
            </div>
          )}
          {tab === "animations" && (
            <div>
              <h2 class="studio-h2">Animations</h2>
              <p>How each thing comes in and goes out is chosen for each network or channel, under Animations and bumpers. The catalogue of designs arrives in a later phase; until then these are today's choices.</p>
              <p><a class="studio-link" href="#/">Open Networks and channels</a></p>
            </div>
          )}
          {tab === "audio" && (
            <div>
              <h2 class="studio-h2">Files, credits and licences</h2>
              <p class="hint">Say where each file came from. It goes into the pack's LICENCE.txt and kit.json, so you can show you had the right to use it.</p>
              {dropzone("Drop pictures, clips and music here", "")}
              {filesTable(kit.files, "No files yet. Use Choose files.")}
              <section class="studio-block" aria-labelledby="kit-json-h"><h2 class="studio-h2" id="kit-json-h">kit.json</h2>
                <p class="hint">A small file with the name, the two colours and where each file came from. Save it to keep your answers, or read one back in.</p>
                <p class="studio-tools"><button type="button" class="btn" onClick={async () => { const r = await act({ op: "export_json" }, "kit.json is ready to save"); if (r?.kit_json) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([r.kit_json], { type: "application/json" })); a.download = "kit.json"; a.click(); URL.revokeObjectURL(a.href); } }}>Save kit.json</button>
                  <label class="btn" for="kit-json-in">Read in a kit.json</label><input type="file" id="kit-json-in" hidden accept="application/json,.json" onChange={async (e) => { const f = e.currentTarget.files[0]; e.currentTarget.value = ""; if (f) act({ op: "import_json", text: await f.text() }, "kit.json read"); }} /></p></section>
              <Audition id="kit-aud" />
            </div>
          )}
        </div>
      </div>
      <section class="studio-block" aria-labelledby="kit-make-h">
        <h2 class="studio-h2" id="kit-make-h">Make and use this pack</h2>
        {running && <p role="status">{kit.job.words || "Making the pack"}{kit.job.of ? `: step ${kit.job.step} of ${kit.job.of}` : ""}</p>}
        {kit.result && !kit.result.ok && <div class="notice" role="alert"><p>The check found things to change:</p><ul>{(kit.result.problems || []).map((p) => <li key={p}>{p}</li>)}</ul></div>}
        {kit.result?.ok && <p role="status">The pack is made and checked. {(kit.result.notes || []).length ? `${kit.result.notes.length} notes: ${kit.result.notes.slice(0, 3).join("; ")}` : ""}</p>}
        <p><button type="button" class="btn btn--primary" id="kit-build" disabled={running || data.playing} onClick={() => act({ op: "build" }, "Making the pack", "#kit-build")}>Make the pack</button></p>
        {data.playing && <p class="hint">A channel is being watched, so the pack is made later. Try again when nobody is watching.</p>}
        {kit.result?.ok && (
          <div class="studio-row"><div class="field studio-field"><label for="kit-use-for">Use it for</label>
            <select class="select" id="kit-use-for" value={channel} onChange={(e) => setChannel(e.currentTarget.value)}><option value="station">Every channel without a pack of its own</option>{data.channels.map((c) => <option key={c.id} value={c.id}>{c.name} only</option>)}</select></div>
            <p><button type="button" class="btn btn--primary" onClick={async () => { const r = await act({ op: "use", to: channel }, "", "#studio-main-heading"); if (r) location.hash = "#/packs"; }}>Use this pack</button></p></div>
        )}
        <p><button type="button" class="btn" onClick={() => setDiscard(true)}>Discard this pack</button></p>
        {discard && <Confirm id="kit-discard" words="Discard this pack? The files you added to it are deleted. This cannot be undone." yes="Discard it" no="Keep it" onNo={() => { setDiscard(false); focusSoon("#kit-build"); }}
          onYes={async () => { try { await api.op({ op: "style", args: { op: "discard", kit: kid } }); say("The pack was discarded"); location.hash = "#/packs"; } catch (e) { fail(e.message); } }} />}
      </section>
    </div>
  );
}
