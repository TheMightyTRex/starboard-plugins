import { render } from "preact";
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { BreaksEditor } from "./breaks.jsx";
import { ScheduleArea } from "./schedule.jsx";
import { Confirm, Heading } from "./common.jsx";
import { MediaArea } from "./media.jsx";
import { PacksArea } from "./packs.jsx";
import { DesignsSection } from "./designs.jsx";
import { keepStill } from "./designs-logic.js";
import { Areas, DisplayMenu, FieldRow, FlagRow, PlainRow, PreviewStage, Tree } from "./parts.jsx";
import { CHANNEL_SECTIONS, DEFAULT_PREFS, NETWORK_SECTIONS, applyPrefs, apiValue, fieldsOf, groupsOf, numberProblem, parseRoute, readPrefs, savePrefs } from "./logic.js";

const store = (() => {
  try {
    return window.localStorage;
  } catch {
    return { getItem: () => null, setItem: () => {} };
  }
})();

function useRoute() {
  const [route, setRoute] = useState(() => parseRoute(location.hash));
  useEffect(() => {
    const on = () => setRoute(parseRoute(location.hash));
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return route;
}

function App() {
  const route = useRoute();
  const [prefs, setPrefs] = useState(() => readPrefs(store));
  const [menu, setMenu] = useState(false);
  const [model, setModel] = useState(null);
  const [spec, setSpec] = useState(null);
  const [detail, setDetail] = useState(null);
  const [extra, setExtra] = useState(null); // programmes, or the settings that stay in Starboard
  const [error, setError] = useState("");
  const [detailKey, setDetailKey] = useState("");
  const [said, setSaid] = useState("");
  const [open, setOpen] = useState({});
  const [problems, setProblems] = useState({});
  const [stage, setStage] = useState({ moment: "start_bar", paused: false, replaying: false, status: "Logo placed at top right." });
  const [parts, setParts] = useState(null); // each part's design for the preview, while Animations and bumpers is open
  const [trial, setTrial] = useState(null); // a design being tried in the picker, or played from a part
  const reduce = useRef(window.matchMedia?.("(prefers-reduced-motion: reduce)"));
  const still = keepStill(prefs, reduce.current?.matches);
  const onTry = (t) => {
    setTrial(t);
    if (t) setStage((s) => ({ ...s, moment: t.id, status: still ? "Motion is off in Display preferences, so the last frame is shown." : "Playing. It repeats until you pause it." }));
  };
  const head = useRef(null);
  const menuButton = useRef(null);

  // Display preferences are on <html> before the first paint of the studio and kept in this browser.
  useEffect(() => {
    const dark = window.matchMedia?.("(prefers-color-scheme: dark)");
    applyPrefs(prefs, document.documentElement, dark?.matches);
    savePrefs(store, prefs);
  }, [prefs]);

  const loadModel = useCallback(() => api.get("model").then(setModel), []);
  useEffect(() => {
    Promise.all([api.get("model"), api.get("fields")]).then(([m, f]) => { setModel(m); setSpec(f); }).catch((e) => setError(e.message));
  }, []);

  const key = route.kind === "area" ? route.area : `${route.kind}:${route.id || ""}:${route.section || ""}`;
  const loadDetail = useCallback(async () => {
    try {
      if (route.kind === "channel") {
        const [d, x] = await Promise.all([api.get(`channel/${route.id}`), route.section === "lineup" ? api.get(`programmes/${route.id}`) : Promise.resolve(null)]);
        setDetail(d); setExtra(x);
      } else if (route.kind === "network") {
        setDetail(await api.get(`network/${route.id}`)); setExtra(null);
      } else if (route.area === "settings") {
        const s = await api.get("settings");
        setDetail({ values: s.values }); setExtra(s);
      } else {
        setDetail(null); setExtra(null);
      }
      setDetailKey(key);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }, [key]);
  useEffect(() => { setDetail(null); setProblems({}); loadDetail(); }, [key]);

  // After a change of page, focus goes to its heading and the title says where the person is.
  const lastKey = useRef(key);
  const pending = useRef(false);
  if (lastKey.current !== key) {
    lastKey.current = key;
    pending.current = true; // focus goes to the heading once the new page has its content
  }
  useEffect(() => {
    const h1 = document.getElementById("studio-main-heading");
    document.title = `${h1?.textContent || "Studio"} - Studio for your TV channels`;
    const loaded = detailKey === key || route.kind === "home" || route.kind === "add" || (route.kind === "area" && route.area !== "settings");
    if (loaded && pending.current) {
      pending.current = false;
      h1?.focus();
    }
  }, [key, detailKey, Boolean(model && spec)]);

  // Keep the tree open on the channel or network being edited.
  useEffect(() => {
    if (route.kind === "channel") setOpen((o) => ({ ...o, [`c:${route.id}`]: true }));
    if (route.kind === "network") setOpen((o) => ({ ...o, [`n:${route.id}`]: true }));
  }, [route.kind, route.id]);

  const scope = route.kind === "network" ? "network" : route.area === "settings" ? "network" : "channel";
  const targetId = route.kind === "channel" ? route.id : route.kind === "network" ? route.id : detail && extra?.network;

  const focusLater = (id) => requestAnimationFrame(() => document.getElementById(id)?.focus());
  async function run(body, words, focus) {
    try {
      const r = await api.op(body);
      await Promise.all([loadDetail(), loadModel()]);
      setSaid(words || r.said || "Saved");
      setError("");
      if (focus) focusLater(focus);
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    }
  }

  const onSet = (field, raw, el) => {
    if (field.kind === "number") {
      const p = numberProblem(field, raw);
      setProblems((x) => ({ ...x, [field.key]: p }));
      if (p) { setSaid(""); return; }
    }
    return run({ op: "set", scope, id: targetId, key: field.key, value: apiValue(field, raw) }, `${field.label}: saved`);
  };
  const onReset = (field) => run({ op: "reset", scope, id: targetId, key: field.key }, `${field.label}: back to the default`, `f-${field.key}`);
  const onCorner = (c) => {
    const field = spec.fields.find((f) => f.key === "dog_corner");
    setStage((s) => ({ ...s, status: `Logo placed at ${c.replace("_", " ")}.` }));
    return run({ op: "set", scope, id: targetId, key: field.key, value: c }, `Logo placed at ${c.replace("_", " ")}`);
  };
  const onFlag = (p, flag) => run({ op: "flag", id: route.id, programme: p.id, flag }, `${p.title}: marked ${flag === "auto" ? "by its premiere date" : flag}`);
  const setPrefsPart = (part) => setPrefs((p) => ({ ...p, ...part }));
  const toggleMenu = (close) => {
    setMenu((m) => (close === true ? false : !m));
    if (close === true) menuButton.current?.focus();
  };

  const ready = model && spec;
  const names = {
    station: model?.networks[0]?.name || "Station",
    channel: detail?.name || model?.channels.find((c) => c.id === route.id)?.name || "Channel",
  };

  return (
    <div class="studio">
      <header class="studio-header">
        <p class="studio-brand">Studio for your TV channels</p>
        <Areas area={route.area} />
        <DisplayMenu prefs={prefs} open={menu} onToggle={toggleMenu} onChange={setPrefsPart} onReset={() => setPrefs({ ...DEFAULT_PREFS })} buttonRef={menuButton} />
      </header>
      <div class="desktop-notice notice" role="note"><p>This studio is made for a computer screen. Open it on a wider screen to use it.</p></div>
      <div class={`studio-body ${route.area === "networks" ? "studio-body--editor" : ""}`}>
        {route.area === "networks" && ready && <aside class="studio-side"><Tree model={model} route={route} open={open} onToggle={(k) => setOpen((o) => ({ ...o, [k]: !o[k] }))} /></aside>}
        <main class="studio-main" id="main">
          <p class="visually-hidden" role="status">{said}</p>
          {error && <div class="notice notice--danger" role="alert"><p>{error}</p></div>}
          {!ready && !error && <p>Loading the studio.</p>}
          {ready && <View route={route} model={model} spec={spec} detail={detail} extra={extra} tier={model.network_tier_shown} onParts={setParts} onTry={onTry} still={still}
            onSet={onSet} onReset={onReset} onFlag={onFlag} say={setSaid} fail={setError} problems={problems} onProblem={(v) => setProblems({})} run={run} loadModel={loadModel} />}
        </main>
        {route.area === "networks" && ready && detail && (route.kind === "channel" || route.kind === "network") && (route.section === "branding" || route.section === "animations") && (
          <aside class="studio-preview" aria-label="Preview">
            <PreviewStage title={`${names.channel === "Channel" ? detail.name : detail.name || names.channel} preview`} values={detail.values} names={names} moment={stage.moment} paused={stage.paused} replaying={stage.replaying} status={stage.status}
              onCorner={onCorner} still={still} {...showOf(route.section === "animations" ? parts : null, trial, stage.moment)}
              onMoment={(m) => { setTrial(null); setStage((s) => ({ ...s, moment: m.id, status: `Showing the ${m.label.toLowerCase()}.` })); }}
              onPause={() => setStage((s) => ({ ...s, paused: !s.paused, status: s.paused ? "Motion plays." : "Motion paused." }))}
              onReplay={() => { setStage((s) => ({ ...s, replaying: true, status: "Replaying the preview once." })); setTimeout(() => setStage((s) => ({ ...s, replaying: false, status: "Replay finished." })), 1700); }} />
          </aside>
        )}
      </div>
    </div>
  );
}

// What the preview plays for the part shown: a design being tried, else the part's own choice.
function showOf(parts, trial, moment) {
  if (!parts) return {};
  const t = trial && trial.id === moment ? trial : parts.find((p) => p.id === moment);
  return t ? { show: t, note: t.note } : {};
}

function View(props) {
  const { route, model, spec, detail, extra } = props;
  if (route.kind === "home") return <Home model={model} />;
  if (route.kind === "add") return <AddNetwork model={model} run={props.run} />;
  if (route.kind === "area" && route.area === "schedule") return <ScheduleArea route={route} model={model} />;
  if (route.kind === "area" && route.area === "packs") return <PacksArea route={route} model={model} say={props.say} fail={props.fail} />;
  if (route.kind === "area" && route.area === "media") return <MediaArea route={route} say={props.say} fail={props.fail} />;
  if (route.area === "settings") return detail ? <StationSettings {...props} /> : <Heading>Station settings</Heading>;
  if (!detail) return <Heading>{route.kind === "channel" ? model.channels.find((c) => c.id === route.id)?.name || "Channel" : model.networks.find((n) => n.id === route.id)?.name || "Network"}</Heading>;
  if (route.kind === "network") return <Editor {...props} title={`${detail.name}: network defaults`} sections={NETWORK_SECTIONS} scope="network" />;
  return <Editor {...props} title={detail.name} sections={CHANNEL_SECTIONS} scope="channel" />;
}

function Home({ model }) {
  return (
    <div>
      <Heading>Networks and channels</Heading>
      <p>Choose a channel in the list to change its line-up, branding, animations and breaks.{model.network_tier_shown ? "" : " Every channel follows the station's defaults in Station settings until you add a network."}</p>
      {model.network_tier_shown && (
        <section aria-labelledby="home-networks"><h2 id="home-networks">Networks</h2>
          <ul>{model.networks.map((n) => <li key={n.id}><a href={`#/network/${n.id}/branding`}>{n.name}</a></li>)}</ul>
        </section>
      )}
      <section aria-labelledby="home-channels"><h2 id="home-channels">Channels</h2>
        {model.channels.length === 0 ? <p>This station has no channels yet. Add one in Starboard, in Settings, Plug-ins, Channels.</p>
          : <ul>{model.channels.map((c) => <li key={c.id}><a href={`#/channel/${c.id}/lineup`}>{c.name}</a></li>)}</ul>}
      </section>
    </div>
  );
}

function AddNetwork({ model, run }) {
  const [name, setName] = useState("");
  const [problem, setProblem] = useState("");
  async function submit(e) {
    e.preventDefault();
    if (!name.trim()) { setProblem("Give the network a name"); document.getElementById("net-name")?.focus(); return; }
    if (await run({ op: "add_network", name }, `Added ${name.trim()}`)) {
      const m = await api.get("model");
      const made = m.networks[m.networks.length - 1];
      location.hash = `#/network/${made.id}/branding`;
    }
  }
  return (
    <div>
      <Heading>Add a network</Heading>
      <p>A network holds the defaults for a group of channels. Each channel follows its network until it sets its own. A station holds up to 12 networks.</p>
      <form onSubmit={submit} noValidate>
        <div class="field"><label for="net-name">Network name</label>
          <input class="input" id="net-name" value={name} maxLength={40} aria-invalid={problem ? "true" : undefined} aria-describedby={problem ? "net-problem" : undefined} onInput={(e) => { setName(e.currentTarget.value); setProblem(""); }} />
          {problem && <p class="field-error" id="net-problem" role="alert">{problem}</p>}
        </div>
        <p><button type="submit" class="btn btn--primary">Add network</button> <a class="btn btn--quiet" href="#/">Cancel</a></p>
      </form>
      <p class="hint">{model.network_tier_shown ? "" : "Until a second network exists, the network level stays out of the way: its defaults are in Station settings."}</p>
    </div>
  );
}

function Rows({ fields, detail, scope, tier, onSet, onReset, problems, onProblem }) {
  return fields.map((f) => detail.values[f.key] && (
    <FieldRow key={f.key} field={f} entry={detail.values[f.key]} scope={scope} tier={tier} onSet={onSet} onReset={onReset} problem={problems[f.key]} onProblem={onProblem} />
  ));
}

function Editor(props) {
  const { route, spec, detail, extra, tier, scope, title, sections, onFlag, run } = props;
  const sec = sections.find((s) => s.id === route.section) || sections[0];
  const rows = (fields) => <Rows {...props} fields={fields} />;
  const timing = (k, label, hint) => (
    <PlainRow id={`t-${k}`} label={label} value={detail.timing[k]} choices={spec.timing[k]} hint={hint}
      onChange={(v) => run({ op: "channel", id: route.id, key: k, value: v }, `${label}: saved`)} />
  );
  return (
    <div>
      <Heading>{title}</Heading>
      <h2 class="studio-h2" id="section-heading">{sec.label}</h2>
      {sec.id === "lineup" && (
        <div>
          {timing("order", "Order", "How the channel plays its programmes.")}
          {timing("start_on", "Programmes start", "When each programme begins on the clock.")}
          <section aria-labelledby="flags-h"><h3 id="flags-h">Label on each programme</h3>
            <p class="hint">Auto marks a programme New for its first weeks after its premiere date, then Repeat. Choose New or Repeat to set it for every episode of a series. The label shows beside the corner logo when Label is on.</p>
            {extra && extra.programmes.length === 0 ? <p>No programmes on this channel yet. Add series or films in Starboard, in Settings, Plug-ins, Channels.</p> : (
              <table class="table table--list"><caption class="visually-hidden">Programmes and their label</caption>
                <thead><tr><th scope="col">Programme</th><th scope="col">Kind</th><th scope="col">Label on screen</th></tr></thead>
                <tbody>{(extra?.programmes || []).map((p) => <FlagRow key={p.id} programme={p} onFlag={onFlag} />)}</tbody>
              </table>)}
          </section>
        </div>
      )}
      {sec.id === "branding" && (
        <div>
          {scope === "network" && <p>Pack: {detail.pack_name || "None chosen"}. <a href="#/packs">Choose a pack in Broadcast packs</a>. Every channel on this network follows these choices unless it sets its own.</p>}
          {rows(fieldsOf(spec.fields, "branding"))}
        </div>
      )}
      {sec.id === "animations" && (
        <DesignsSection scope={scope} tid={scope === "network" ? detail.id : route.id} tier={tier} say={props.say} fail={props.fail} onParts={props.onParts} onTry={props.onTry} still={props.still}
          rowsFor={(items) => {
            const keys = new Set(items.flatMap((i) => ["in", "out", "speed"].map((p) => `dog_anim_${i}_${p}`)));
            const groups = groupsOf(fieldsOf(spec.fields, "animations").filter((f) => keys.has(f.key)));
            return groups.length ? groups.map((g) => <fieldset class="field-group" key={g.name}><legend>{g.name}</legend>{rows(g.fields)}</fieldset>) : null;
          }} />
      )}
      {sec.id === "breaks" && <BreaksEditor cid={route.id} say={props.say} fail={props.fail} />}
    </div>
  );
}

// Going back to the settings the plug-in had before the studio: the API's revert, made a button with a plain confirmation.
function GoBack({ say, fail }) {
  const [info, setInfo] = useState(null);
  const [ask, setAsk] = useState(false);
  const [state, setState] = useState("");
  useEffect(() => { api.get("migration").then(setInfo).catch(() => setInfo({})); }, []);
  const gone = state === "reverted" || info?.state === "reverted";
  const can = Boolean(info?.backup);
  async function go(op, words) {
    try {
      const r = await api.op({ op });
      setAsk(false); setState(op === "revert" ? "reverted" : "done"); say(r.said || words); fail("");
      requestAnimationFrame(() => document.getElementById("goback-done")?.focus());
    } catch (e) { fail(e.message); say(""); }
  }
  return (
    <section aria-labelledby="ss-back" class="studio-block"><h2 id="ss-back" class="studio-h2">Go back to the older settings</h2>
      {state === "reverted" || (gone && state !== "done") ? (
        <div><p id="goback-done" tabIndex={-1}>The older settings are back in use{state === "reverted" ? ". Open this studio again from Starboard to see them" : ""}. Your channels, files and packs are as they were.</p>
          <p><button type="button" class="btn" onClick={() => go("again", "The new settings are used again")}>Use the new settings again</button></p></div>
      ) : state === "done" ? <p id="goback-done" tabIndex={-1}>The new settings are in use again. Open this studio again from Starboard to carry on.</p> : (
        <div>
          <p>This puts back the settings the plug-in had before the studio, from the copy made when it moved over. Your channels, files and packs stay as they are. Changes made in the studio since then go into a backup, so nothing is lost, and you can use the new settings again later. The channels keep playing, but the older pages are gone, so nothing can be changed until you use the new settings again. To go back to an earlier version of the plug-in, use Roll back in Starboard.</p>
          {!can && <p class="hint">There is no copy to go back to on this station.</p>}
          <p><button type="button" class="btn" id="goback-ask" disabled={!can} aria-expanded={ask ? "true" : "false"} aria-controls="goback-confirm" onClick={() => setAsk(true)}>Go back to the older settings</button></p>
          {ask && <div id="goback-confirm"><Confirm id="goback" words="Go back to the older settings? The studio will stop working until you use the new settings again." yes="Go back" no="Stay with the new settings" onYes={() => go("revert", "The older settings are back")} onNo={() => { setAsk(false); requestAnimationFrame(() => document.getElementById("goback-ask")?.focus()); }} /></div>}
        </div>
      )}
    </section>
  );
}

function StationSettings(props) {
  const { spec, detail, extra, tier } = props;
  const sections = ["branding", "playing", "trailers"];
  return (
    <div>
      <Heading>Station settings</Heading>
      <p>The defaults every channel follows until it sets its own. They used to sit in Starboard's settings for this plug-in.</p>
      {sections.map((s) => (
        <section key={s} aria-labelledby={`ss-${s}`} class="studio-block"><h2 id={`ss-${s}`} class="studio-h2">{s === "branding" ? "Corner logo and overlays" : spec.sections[s]}</h2>
          <Rows {...props} scope="network" fields={fieldsOf(spec.fields, s)} />
        </section>
      ))}
      <GoBack say={props.say} fail={props.fail} />
      <section aria-labelledby="ss-kept" class="studio-block"><h2 id="ss-kept" class="studio-h2">Kept in Starboard</h2>
        <p>These {extra.kept.length} stay in Starboard because it shows them in its own Settings.{" "}
          {extra.starboard_url ? <a href={`${extra.starboard_url}/settings`}>Open Starboard's settings</a> : "Open Starboard, then Settings, Plug-ins, TV channel, to change them."}</p>
        <dl class="studio-kept">{extra.kept.map((k) => <div key={k.key}><dt>{k.label}</dt><dd>{k.value === "" ? "Not set" : k.value}</dd></div>)}</dl>
      </section>
    </div>
  );
}

const mount = document.getElementById("studio");
if (mount) {
  api.setBase(mount.dataset.base);
  render(<App />, mount);
}
