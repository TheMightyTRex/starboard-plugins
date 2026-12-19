// ------------------------------------------------------------------------------------------------ Set up a channel or network (DASH-854)
// The shared wizard (the design system's .wizard, docs/WIZARD.md), grown from Make a channel for me (DASH-843): one question a step,
// option cards, Continue then Back, the progress bar, an error summary, and Check your answers with Change on each row. The draft stays
// in the page (and in this tab's session storage, so a reload keeps it) and is sent in one go by Make the channel: nothing is saved
// before that, and when any part is wrong the plug-in names its step and keeps nothing.
import { useEffect, useState } from "preact/hooks";
import * as api from "./api.js";
import { Heading, focusSoon } from "./common.jsx";
import { PlainRow } from "./parts.jsx";
import { LibraryPicker } from "./channels.jsx";
import { BrandingStep, BreaksStep, SoundStep } from "./setup-steps.jsx";
import { OWN, STEP_TITLES, blankChannel, blankDraft, channelSteps, draftBody, dropDraft, fromSuggestion, keepDraft, netProblem, networkSteps, playOf, playWords, readDraft, stepProblem } from "./setup-logic.js";

const session = (() => {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
})();

export function SetupWizard({ route, model, loadModel, say, fail }) {
  const [spec, setSpec] = useState(null);
  const [d, setD] = useState(() => readDraft(session, route.start));
  const [toCheck, setToCheck] = useState(false); // came here by Change on Check your answers
  const [q, setQ] = useState("");
  const [items, setItems] = useState(null);
  const [preview, setPreview] = useState(null);
  const [picking, setPicking] = useState(false);
  const [problem, setProblem] = useState(null); // { at, words }
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const [ready, setReady] = useState(null); // the ready check: [{id, ok, title, text, fix}]
  const [gated, setGated] = useState(false); // something was missing when the wizard opened, so the ready check is its first step
  useEffect(() => { api.get("setup").then(setSpec).catch((e) => fail(e.message)); }, []);
  useEffect(() => { api.get("setup/ready").then((r) => { setReady(r.items); setGated(r.items.some((x) => !x.ok)); }).catch(() => setReady([])); }, []);
  async function checkAgain() {
    try {
      const r = await api.get("setup/ready");
      setReady(r.items);
      const left = r.items.filter((x) => !x.ok).length;
      say(left ? `Checked again: ${left} still to do` : "Checked again: everything is ready");
      setProblem(null);
    } catch (e) { fail(e.message); }
  }
  useEffect(() => { if (!done) keepDraft(session, d); }, [d, done]);
  const [fill, setFill] = useState(null); // Fill it for me: {items, ticked} | {items: null} while reading
  const net = d.kind === "network";
  const asked = d.start === "ask";
  const inLoop = Boolean(net && d.loop); // adding or changing one of the network's channels
  const pre = gated && !inLoop ? ["ready"] : [];
  const steps = inLoop ? channelSteps({ inNetwork: true }) : [...pre, ...(net ? networkSteps({ asked }) : channelSteps({ asked, networks: model.networks.length }))];
  const at0 = inLoop ? d.loop.step : d.step;
  const n = steps.length;
  const id = steps[Math.min(at0, n - 1)];
  const ci = inLoop ? d.loop.index : 0;
  const c = d.channels[ci] || blankChannel();
  const p = spec?.presets.find((x) => x.id === c.preset);
  const setC = (more) => setD((x) => ({ ...x, channels: x.channels.map((y, i) => (i === ci ? { ...y, ...more } : y)) }));
  useEffect(() => {
    if (id !== "choose" || !p) return undefined;
    if (p.choose === "before") { setItems(spec.before.map((b) => ({ ...b, detail: "" }))); return undefined; }
    if (p.choose === "person" && !q.trim()) { setItems([]); return undefined; }
    const t = setTimeout(() => {
      setItems(null);
      api.get(`make/${p.choose}?q=${encodeURIComponent(q.trim())}`).then((r) => setItems(r.items)).catch((e) => { setItems([]); setProblem({ at: "su-q", words: e.message }); });
    }, q ? 300 : 0);
    return () => clearTimeout(t);
  }, [id, c.preset, q, Boolean(spec)]);
  useEffect(() => {
    if (!p || !c.choice || steps.indexOf(id) <= steps.indexOf("choose")) return;
    api.get(`make/preview?preset=${c.preset}&choice=${encodeURIComponent(c.choice)}&choice_name=${encodeURIComponent(c.choiceName)}`)
      .then((r) => { setPreview(r); setD((x) => ({ ...x, channels: x.channels.map((y, i) => (i === ci && !y.name ? { ...y, name: r.name } : y)) })); }).catch((e) => fail(e.message));
  }, [id, ci, c.preset, c.choice]);
  const what = net ? "network" : "channel";
  if (!spec || !ready) return <div><Heading>{`Set up a ${what}`}</Heading><p>Loading the steps.</p></div>;

  const go = (i) => { setD((x) => (x.loop ? { ...x, loop: { ...x.loop, step: i } } : { ...x, step: i })); setProblem(null); focusSoon("#su-step-h"); };
  const toChannels = () => [...pre, ...networkSteps({ asked })].indexOf("channels");
  function leaveLoop(keep) {
    const name = c.name.trim();
    setD((x) => ({ ...x, loop: null, step: toChannels(), channels: !keep && x.loop.fresh ? x.channels.filter((_, i) => i !== x.loop.index) : x.channels }));
    setProblem(null); setPreview(null); setItems(null); setQ("");
    if (keep) say(`${name} is on the list`);
    focusSoon(keep ? "#su-add" : "#su-step-h");
  }
  function addChannel() {
    if (d.channels.length >= spec.most_channels) return;
    setD((x) => ({ ...x, channels: [...x.channels, blankChannel()], loop: { index: x.channels.length, step: 0, fresh: true } }));
    setProblem(null); setPreview(null); setItems(null); setQ("");
    focusSoon("#su-step-h");
  }
  const changeChannel = (i) => { setD((x) => ({ ...x, loop: { index: i, step: 0, fresh: false } })); setProblem(null); setPreview(null); focusSoon("#su-step-h"); };
  function removeChannel(i) {
    const name = d.channels[i].name;
    setD((x) => ({ ...x, channels: x.channels.filter((_, k) => k !== i) }));
    say(`${name} removed from the list`);
    focusSoon("#su-add");
  }
  async function fillIt() {
    setFill({ items: null });
    try {
      const r = await api.get("setup/fill");
      setFill({ items: r.items, ticked: Object.fromEntries(r.items.map((_, i) => [i, true])) });
      focusSoon("#su-fill-h");
    } catch (e) { setFill(null); stop("su-fill", e.message); }
  }
  function addFilled() {
    const chosen = fill.items.filter((_, i) => fill.ticked[i]).slice(0, Math.max(0, spec.most_channels - d.channels.length));
    setD((x) => ({ ...x, channels: [...x.channels, ...chosen.map(fromSuggestion)] }));
    setFill(null);
    say(`${chosen.length} channel${chosen.length === 1 ? "" : "s"} added to the list`);
    focusSoon("#su-list-h");
  }
  const stop = (at, words) => { setProblem({ at, words }); focusSoon("#su-errors"); };
  const play = playOf(c, c.preset === OWN ? null : preview);
  function next(e) {
    e?.preventDefault();
    if (id === "ready" && ready.some((x) => !x.ok)) return stop("su-ready-again", "Do what is not ready yet, then select Check again");
    const pr = net && !inLoop ? netProblem(id, d, spec, model.networks)
      : stepProblem(id, c, { question: p?.question, channels: model.channels, others: net ? d.channels.filter((_, i) => i !== ci) : [] });
    if (pr) return stop(pr.at, pr.words);
    if (inLoop && at0 === n - 1) return leaveLoop(true);
    const at = steps.indexOf("check");
    go(toCheck && at > at0 ? at : at0 + 1);
    if (toCheck) setToCheck(false);
  }
  function choosePreset(pid) {
    if (pid !== c.preset) { setC({ preset: pid, choice: "", choiceName: "", pick: [], pickNames: [], how: {}, name: "" }); setQ(""); setItems(null); setPreview(null); setToCheck(false); }
    setProblem(null);
  }
  const change = (step) => { setToCheck(true); go(steps.indexOf(step)); };
  async function make() {
    setBusy(true);
    try {
      const r = await api.op(draftBody(d));
      dropDraft(session);
      await loadModel();
      say(r.said);
      setDone(r);
      setBusy(false);
      focusSoon("#su-done-h");
    } catch (err) {
      setBusy(false);
      const loopSteps = channelSteps({ inNetwork: true });
      const step = net && err.index == null ? { network: "netname", branding: "netbranding" }[err.step] || err.step : err.step;
      if (net && err.index != null) setD((x) => ({ ...x, loop: { index: err.index, step: Math.max(0, loopSteps.indexOf(step)), fresh: false } }));
      else if (steps.indexOf(step) >= 0) setD((x) => ({ ...x, step: steps.indexOf(step) }));
      const at = { shows: "su-p-0", choose: "su-c-0", how: "su-how-order", branding: "su-brand-0", netbranding: "su-brand-0", breaks: "su-breaks-0", sound: "su-sound-0", name: "su-name", network: "su-net-0", netname: "su-net-name", channels: "su-add" }[step] || "su-next";
      stop(at, err.message);
    }
  }
  function again() {
    const fresh = blankDraft(d.start);
    setD(fresh); setDone(null); setPreview(null); setItems(null); setQ(""); setProblem(null); setFill(null);
    focusSoon("#su-step-h");
  }
  const err = (at) => (problem?.at === at ? problem.words : "");
  const title = STEP_TITLES[id] === "Your choice" && p ? p.title : STEP_TITLES[id];
  const question = {
    ready: "Is everything ready?", what: "What do you want to set up?", netname: "What is the network called?", netbranding: "Which branding do its channels share?", channels: "Which channels does it have?",
    network: "Which network does it join?", shows: "What does it show?", choose: c.preset === OWN ? "Choose from your library" : p?.question || "",
    how: "How does it play?", branding: "Which branding does it use?", breaks: "What plays in its breaks?", sound: "Which sound and subtitles?",
    name: "What should it be called?", check: "Check your answers",
  }[id];
  const errorSummary = problem && (
    <div class="error-summary" id="su-errors" role="alert" tabIndex={-1} aria-labelledby="su-errors-h">
      <h3 class="error-summary__title" id="su-errors-h">There is a problem</h3>
      <ul><li><a href={`#${problem.at}`} onClick={(e) => { e.preventDefault(); document.getElementById(problem.at)?.focus(); }}>{problem.words}</a></li></ul>
    </div>);

  if (done && net) {
    return (
      <div>
        <Heading>Set up a network</Heading>
        <div class="wizard-main">
          <section class="wizard__step">
            <h2 class="wizard__q" id="su-done-h" tabIndex={-1}>Your network is made</h2>
            <div class="notice" data-tone="success" role="status"><div class="notice__body"><span class="notice__title">{done.said}</span>
              <p>Its channels show in Jellyfin's Live TV once Jellyfin reads the guide again, usually within a few minutes. Everything you chose can be changed in the studio.</p></div></div>
            <p class="studio-tools">
              <a class="btn btn--primary" id="su-open" href={`#/network/${done.network}/branding`}>Open the network in the studio</a>
              <a class="btn" id="su-preview" href={`#/channel/${done.ids[0]}/basics`}>Open its first channel</a>
              <button type="button" class="btn" id="su-again" onClick={again}>Set up another network</button>
            </p>
          </section>
        </div>
      </div>
    );
  }
  if (done) {
    const cid = done.ids[0];
    return (
      <div>
        <Heading>Set up a channel</Heading>
        <div class="wizard-main">
          <section class="wizard__step">
            <h2 class="wizard__q" id="su-done-h" tabIndex={-1}>Your channel is made</h2>
            <div class="notice" data-tone="success" role="status"><div class="notice__body"><span class="notice__title">{done.said}</span>
              <p>It shows in Jellyfin's Live TV once Jellyfin reads the guide again, usually within a few minutes. Everything you chose can be changed in the studio.</p></div></div>
            <p class="studio-tools">
              <a class="btn btn--primary" id="su-open" href={`#/channel/${cid}/basics`}>Open the channel in the studio</a>
              <a class="btn" id="su-preview" href={`#/channel/${cid}/branding`}>Preview its branding</a>
              <button type="button" class="btn" id="su-again" onClick={again}>Set up another channel</button>
            </p>
          </section>
        </div>
      </div>
    );
  }

  const netRows = [
    ["netname", "Network name", d.net.name.trim()],
    ["netbranding", "Branding", `${spec.network_packs.find((x) => x.value === d.net.branding.pack)?.label || "No pack"}, ${d.net.branding.corner === "off" ? "no corner logo" : `corner logo ${spec.corners.find((x) => x.value === d.net.branding.corner)?.label.toLowerCase()}`}`],
    ["channels", "Channels", d.channels.map((x) => x.name).join(", ")],
  ];
  const checkRows = net && !inLoop ? netRows : [
    ...(steps.includes("network") ? [["network", "Network", model.networks.find((x) => x.id === (d.network || model.networks[0].id))?.name]] : []),
    ["shows", "What it shows", c.preset === OWN ? "Chosen from your library" : p?.label],
    ["choose", c.preset === OWN ? "From your library" : p?.title, c.preset === OWN ? c.pickNames.join(", ") : c.choiceName],
    ["how", "How it plays", playWords(play, spec)],
    ["branding", "Branding", `${spec.channel_packs.find((x) => x.value === c.branding.pack)?.label}, ${c.branding.corner === "off" ? "no corner logo" : c.branding.corner ? `corner logo ${spec.corners.find((x) => x.value === c.branding.corner)?.label.toLowerCase()}` : "corner logo where the network puts it"}` + (c.showMore.branding && Object.keys(c.branding.more).length ? ", with more settings" : "")],
    ["breaks", "Breaks", spec.breaks.find((x) => x.value === c.breaks.choice)?.label + (c.showMore.breaks && Object.keys(c.breaks.more).length ? ", with more settings" : "")],
    ["sound", "Sound and subtitles", spec.sound.find((x) => x.value === c.sound.choice)?.label + (c.showMore.sound && Object.keys(c.sound.more).length ? ", with more settings" : "")],
    ["name", "Name", c.name.trim()],
    ["name", "Number", String(c.number || "").trim() || "By its place in the list"],
  ];
  return (
    <div>
      <Heading>{`Set up a ${what}`}</Heading>
      <p>{net ? "Name the network, choose the branding its channels share, then add its channels or let the studio fill it from your library. " : "Answer a few questions and the studio makes a whole channel from your library. "}
        Every step has a recommended answer, so you can select Continue all the way through. Nothing is made until the last step, and you can change everything afterwards.</p>
      <div class="wizard-main">
        <div class="meter wizard-progress"><div class="meter__label"><span>{inLoop ? `Channel ${ci + 1}, step` : "Step"} {at0 + 1} of {n}: {title}</span><span class="numeric">{at0 + 1 === n ? "Last step" : `${n - at0 - 1} to go`}</span></div>
          <div class="progress" role="progressbar" aria-label={inLoop ? `Progress through channel ${ci + 1}` : `Progress through Set up a ${what}`} aria-valuemin="1" aria-valuemax={String(n)} aria-valuenow={String(at0 + 1)} aria-valuetext={`${inLoop ? `Channel ${ci + 1}, step` : "Step"} ${at0 + 1} of ${n}: ${title}`}>
            <span style={{ width: `${Math.round(((at0 + 1) / n) * 100)}%` }} /></div></div>
        <form class="wizard" onSubmit={id === "check" ? (e) => { e.preventDefault(); make(); } : next} noValidate>
          <section class="wizard__step">
            <h2 class="wizard__q" id="su-step-h" tabIndex={-1}>{question}</h2>
            {errorSummary}
            {id === "ready" && (
              <div class="stack-4">
                <p>A channel needs these before it can play in Jellyfin. Each one says what to do.</p>
                <ul class="rows" aria-label="Ready check">
                  {ready.map((x) => (
                    <li class="row" key={x.id} id={`su-ready-${x.id}`}>
                      <div><h3 class="row__title">{x.title}</h3>{!x.ok && <div class="row__meta">{x.text}</div>}
                        {!x.ok && x.fix && <p><a href={x.fix} target="_blank" rel="noopener">Open Starboard's settings<span class="visually-hidden"> for {x.title.toLowerCase()} (opens in a new tab)</span></a></p>}</div>
                      <div class="row__side"><span class="chip" data-tone={x.ok ? "success" : "warning"}>{x.ok ? "Ready" : "To do"}</span></div>
                    </li>))}
                </ul>
                <p class="studio-pick" role="status" id="su-ready-count">{`${ready.filter((x) => x.ok).length} of ${ready.length} ready`}</p>
                <p><button type="button" class="btn" id="su-ready-again" onClick={checkAgain}>Check again</button></p>
              </div>)}
            {id === "what" && (
              <fieldset class="option-cards"><legend class="visually-hidden">What to set up</legend>
                {[["channel", "A channel", "One channel from your library, with its own branding, breaks and sound. Recommended for a first channel."],
                  ["network", "A network with its channels", "A group of channels that share a name and branding, such as a set of film and comedy channels."]].map(([v, label, hint], i) => (
                  <label class="option-card" key={v}><input type="radio" name="su-what" id={`su-what-${i}`} value={v} checked={d.kind === v}
                    onChange={() => { setD((x) => ({ ...x, kind: v, loop: null, channels: v === "network" ? [] : [blankChannel()] })); setProblem(null); }} />
                    <strong>{label}</strong><small>{hint}</small></label>))}
              </fieldset>)}
            {id === "netname" && (
              <div class="stack-4">
                {spec.networks_left < 1 && <div class="notice" data-tone="warning"><div class="notice__body"><span class="notice__title">{`This station has ${spec.most_networks} networks, the most it holds`}</span><p>Remove one in Networks and channels first, or set up a channel in a network you have.</p></div></div>}
                <div class="field"><label for="su-net-name">Network name</label><p class="hint" id="su-net-name-h">Up to 40 characters, such as Kestrel TV. Its channels are listed under it in the studio.</p>
                  <input class="input" id="su-net-name" maxLength={40} autoComplete="off" value={d.net.name} aria-invalid={err("su-net-name") ? "true" : undefined} aria-describedby={`su-net-name-h${err("su-net-name") ? " su-net-name-e" : ""}`}
                    onInput={(e) => { const v = e.currentTarget.value; setD((x) => ({ ...x, net: { ...x.net, name: v } })); setProblem(null); }} />
                  {err("su-net-name") && <p class="field-error" id="su-net-name-e">{problem.words}</p>}</div>
              </div>)}
            {id === "netbranding" && <BrandingStep network spec={spec} value={d.net.branding} showMore={d.net.showMore} error={err("su-brand-0")} onChange={(v) => setD((x) => ({ ...x, net: { ...x.net, branding: v } }))} onMore={(on) => setD((x) => ({ ...x, net: { ...x.net, showMore: on } }))} />}
            {id === "channels" && (
              <div class="stack-4">
                <h3 id="su-list-h" tabIndex={-1}>{d.channels.length ? `${d.channels.length} channel${d.channels.length === 1 ? "" : "s"} on the list` : "No channels on the list yet"}</h3>
                {d.channels.length > 0 && (
                  <ul class="wizard-summary wizard-summary--check" aria-labelledby="su-list-h">
                    {d.channels.map((x, i) => (
                      <li key={i}><span><b>{x.name}</b><span>{x.preset === OWN ? `${x.pick.length} chosen from your library` : `${spec.presets.find((y) => y.id === x.preset)?.label}: ${x.choiceName}`}</span></span>
                        <span class="actions"><a href="#/setup" onClick={(e) => { e.preventDefault(); changeChannel(i); }}>Change<span class="visually-hidden"> {x.name}</span></a>
                          <button type="button" class="btn btn--quiet btn--compact" onClick={() => removeChannel(i)}>Remove<span class="visually-hidden"> {x.name}</span></button></span></li>))}
                  </ul>)}
                {err("su-add") && <p class="field-error" id="su-add-err">{problem.words}</p>}
                <p class="studio-tools">
                  <button type="button" class="btn btn--primary" id="su-add" disabled={d.channels.length >= spec.most_channels} aria-describedby={err("su-add") ? "su-add-err" : "su-add-h"} onClick={addChannel}>{d.channels.length ? "Add another channel" : "Add a channel"}</button>
                  <button type="button" class="btn" id="su-fill" disabled={d.channels.length >= spec.most_channels || Boolean(fill)} onClick={fillIt}>Fill it for me</button></p>
                <p class="hint" id="su-add-h">{d.channels.length >= spec.most_channels ? `A network made here has up to ${spec.most_channels} channels. Add more in the studio afterwards.` : "Fill it for me suggests channels from what your library has most of. Each is one of the presets, so you can change it."}</p>
                {fill && (
                  <section class="stack-4" aria-labelledby="su-fill-h">
                    <h3 id="su-fill-h" tabIndex={-1}>Suggested from your library</h3>
                    <p class="studio-pick" role="status">{fill.items === null ? "Reading your library." : fill.items.length ? `${fill.items.length} suggested. Untick any you do not want.` : "Your library has too little to suggest channels from. Add channels yourself."}</p>
                    {fill.items && fill.items.length > 0 && (
                      <ul class="rows" aria-label="Suggested channels">
                        {fill.items.map((x, i) => (
                          <li class="row row--select" key={i}><input type="checkbox" id={`su-fill-${i}`} checked={Boolean(fill.ticked[i])} aria-describedby={`su-fill-${i}-m`} onChange={(e) => { const on = e.currentTarget.checked; setFill((f) => ({ ...f, ticked: { ...f.ticked, [i]: on } })); }} />
                            <div><h4 class="row__title"><label for={`su-fill-${i}`}>{x.name}</label></h4><div class="row__meta" id={`su-fill-${i}-m`}>{x.hint}</div></div></li>))}
                      </ul>)}
                    {fill.items && (
                      <p class="studio-tools">{fill.items.length > 0 && <button type="button" class="btn btn--primary" id="su-fill-add" onClick={addFilled}>Add the ticked channels</button>}
                        <button type="button" class="btn btn--quiet" id="su-fill-cancel" onClick={() => { setFill(null); focusSoon("#su-fill"); }}>Cancel</button></p>)}
                  </section>)}
              </div>)}
            {id === "network" && (
              <fieldset class="option-cards"><legend class="visually-hidden">Network</legend>
                {model.networks.map((x, i) => (
                  <label class="option-card" key={x.id}><input type="radio" name="su-net" id={`su-net-${i}`} value={x.id} checked={(d.network || model.networks[0].id) === x.id}
                    onChange={() => { setD((y) => ({ ...y, network: x.id })); setProblem(null); }} />
                    <strong>{x.name}</strong><small>{i === 0 ? "The station's own network. Recommended." : "Its channels share its branding."}</small></label>))}
              </fieldset>)}
            {id === "shows" && (
              <fieldset class="option-cards" aria-describedby={err("su-p-0") ? "su-p-err" : undefined}><legend class="visually-hidden">What it shows</legend>
                {err("su-p-0") && <p class="field-error" id="su-p-err">{problem.words}</p>}
                {[...spec.presets, { id: OWN, label: "Choose it myself", hint: "Series, films, collections, playlists, genres and decades, ticked from your library." }].map((x, i) => (
                  <label class="option-card" key={x.id}><input type="radio" name="su-preset" id={`su-p-${i}`} value={x.id} checked={c.preset === x.id} onChange={() => choosePreset(x.id)} />
                    <strong>{x.label}</strong><small>{x.hint}</small></label>))}
              </fieldset>)}
            {id === "choose" && c.preset === OWN && (
              <div class="stack-4">
                <p class="studio-pick" role="status" id="su-pick-count">{c.pick.length ? `${c.pick.length} chosen: ${c.pickNames.join(", ")}` : "Nothing chosen yet."}</p>
                <p><button type="button" class={`btn${c.pick.length ? "" : " btn--primary"}`} id="su-pick" aria-describedby={err("su-pick") ? "su-pick-err" : undefined} onClick={() => setPicking(true)}>Choose from your library</button></p>
                {err("su-pick") && <p class="field-error" id="su-pick-err">{problem.words}</p>}
                {picking && (
                  <LibraryPicker detail={{ id: "new", name: "the new channel" }} data={{ kinds: spec.kinds }} picked={c.pick} pickedNames={c.pickNames} fail={fail}
                    onClose={() => { setPicking(false); focusSoon("#su-pick"); }}
                    onPick={(keys, names) => { setC({ pick: keys, pickNames: names, name: c.name || (names.length === 1 ? names[0].slice(0, 40) : "") }); setPicking(false); setProblem(null); say(`${keys.length} chosen`); focusSoon("#su-next"); }} />)}
              </div>)}
            {id === "choose" && c.preset !== OWN && p && (
              <div class="stack-4">
                {p.choose !== "before" && p.choose !== "decade" && (
                  <div class="field"><label for="su-q">{p.choose === "person" ? "Search by name" : "Search"}</label>
                    <p class="hint" id="su-q-h">{p.choose === "person" ? "Enter part of a name, such as Hanks. Jellyfin's own search finds actors and directors." : "Enter part of a name to narrow the list."}</p>
                    <input class="input" id="su-q" type="search" autoComplete="off" value={q} aria-describedby="su-q-h" onInput={(e) => setQ(e.currentTarget.value)} onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }} /></div>)}
                <p class="studio-pick" role="status" id="su-count">{items === null ? "Reading your library." : items.length ? `${items.length} to choose from.` : p.choose === "person" && !q.trim() ? "Enter a name to search." : "Nothing matches. Try fewer letters."}</p>
                {items && items.length > 0 && (
                  <fieldset class="option-cards"><legend class="visually-hidden">{p.title}</legend>
                    {err("su-c-0") && <p class="field-error" id="su-c-err">{problem.words}</p>}
                    {items.map((x, i) => (
                      <label class="option-card" key={x.id}><input type="radio" name="su-choice" id={`su-c-${i}`} value={x.id} checked={c.choice === x.id} aria-describedby={err("su-c-0") ? "su-c-err" : undefined}
                        onChange={() => { setC({ choice: x.id, choiceName: x.label, name: "", how: {} }); setPreview(null); setProblem(null); }} />
                        <strong>{x.label}</strong>{x.detail ? <small>{x.detail}</small> : null}</label>))}
                  </fieldset>)}
              </div>)}
            {id === "how" && (
              <div class="stack-4">
                <p class="hint">The recommended answers come from what you chose. Line-up and timing in the studio has the rest.</p>
                {[["order", "Order"], ["run", "Episodes of a series in a row"], ["start_on", "Programmes start"]].map(([k, label]) => (
                  <PlainRow key={k} id={`su-how-${k}`} label={label} value={play[k]} choices={spec.timing[k]} onChange={(v) => setC({ how: { ...c.how, [k]: v } })} />))}
                {steps.indexOf("name") > at0 + 1 && (
                  <p><a href="#/setup" id="su-rest" onClick={(e) => { e.preventDefault(); go(steps.indexOf("name")); }}>Use the recommended settings for the rest</a></p>)}
              </div>)}
            {id === "branding" && <BrandingStep spec={spec} value={c.branding} showMore={Boolean(c.showMore.branding)} error={err("su-brand-0")} onChange={(v) => setC({ branding: v })} onMore={(on) => setC({ showMore: { ...c.showMore, branding: on } })} />}
            {id === "breaks" && <BreaksStep spec={spec} value={c.breaks} showMore={Boolean(c.showMore.breaks)} error={err("su-breaks-0")} onChange={(v) => setC({ breaks: v })} onMore={(on) => setC({ showMore: { ...c.showMore, breaks: on } })} />}
            {id === "sound" && <SoundStep spec={spec} value={c.sound} showMore={Boolean(c.showMore.sound)} error={err("su-sound-0")} onChange={(v) => setC({ sound: v })} onMore={(on) => setC({ showMore: { ...c.showMore, sound: on } })} />}
            {id === "name" && (
              <div class="stack-4">
                <div class="field"><label for="su-name">Channel name</label><p class="hint" id="su-name-h">Up to 40 characters. The studio suggests one from your answers.</p>
                  <input class="input" id="su-name" maxLength={40} autoComplete="off" value={c.name} aria-invalid={err("su-name") ? "true" : undefined} aria-describedby={`su-name-h${err("su-name") ? " su-name-e" : ""}`}
                    onInput={(e) => { setC({ name: e.currentTarget.value }); setProblem(null); }} />
                  {err("su-name") && <p class="field-error" id="su-name-e">{problem.words}</p>}</div>
                <div class="field"><label for="su-num">Channel number (optional)</label><p class="hint" id="su-num-h">A whole number from 1 to 9999. Leave it empty to number the channel by its place in the list.</p>
                  <input class="input input--narrow" id="su-num" inputMode="numeric" autoComplete="off" value={c.number} aria-invalid={err("su-num") ? "true" : undefined} aria-describedby={`su-num-h${err("su-num") ? " su-num-e" : ""}`}
                    onInput={(e) => { setC({ number: e.currentTarget.value }); setProblem(null); }} />
                  {err("su-num") && <p class="field-error" id="su-num-e">{problem.words}</p>}</div>
              </div>)}
            {id === "check" && (
              <div class="stack-4">
                <ul class="wizard-summary wizard-summary--check">
                  {checkRows.map(([to, q2, ans]) => (
                    <li key={q2}><span><b>{q2}</b><span>{ans}</span></span>
                      <a href="#/setup" onClick={(e) => { e.preventDefault(); change(to); }}>Change<span class="visually-hidden"> {q2.toLowerCase()}</span></a></li>))}
                </ul>
                {preview && c.preset !== OWN && (<div><h3 id="su-what-h">What the channel will be</h3><ul aria-labelledby="su-what-h">{preview.words.map((w) => <li key={w}>{w}</li>)}</ul></div>)}
                <p class="hint">{`Nothing is made until you select Make the ${what}.`}</p>
              </div>)}
          </section>
          <div class="wizard__foot">
            <button type="submit" class="btn btn--primary" id="su-next" disabled={busy}>{id === "check" ? `Make the ${what}` : inLoop && at0 === n - 1 ? "Add to the network" : toCheck ? "Check your answers" : "Continue"}</button>
            {at0 > 0 || inLoop ? <button type="button" class="btn" id="su-back" onClick={() => (inLoop && at0 === 0 ? leaveLoop(false) : go(at0 - 1))}>Back</button> : <a class="btn" href="#/" onClick={() => dropDraft(session)}>Cancel</a>}
          </div>
        </form>
      </div>
    </div>
  );
}
