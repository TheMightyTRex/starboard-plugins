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
import { OWN, STEP_TITLES, blankDraft, channelSteps, draftBody, dropDraft, keepDraft, playOf, playWords, readDraft, stepProblem } from "./setup-logic.js";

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
  useEffect(() => { api.get("setup").then(setSpec).catch((e) => fail(e.message)); }, []);
  useEffect(() => { if (!done) keepDraft(session, d); }, [d, done]);
  const c = d.channels[d.cur] || d.channels[0];
  const steps = channelSteps({ asked: false, networks: model.networks.length });
  const n = steps.length;
  const id = steps[Math.min(d.step, n - 1)];
  const p = spec?.presets.find((x) => x.id === c.preset);
  const setC = (more) => setD((x) => ({ ...x, channels: x.channels.map((y, i) => (i === x.cur ? { ...y, ...more } : y)) }));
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
      .then((r) => { setPreview(r); setD((x) => ({ ...x, channels: x.channels.map((y, i) => (i === x.cur && !y.name ? { ...y, name: r.name } : y)) })); }).catch((e) => fail(e.message));
  }, [id, c.preset, c.choice]);
  if (!spec) return <div><Heading>Set up a channel</Heading><p>Loading the steps.</p></div>;

  const go = (i) => { setD((x) => ({ ...x, step: i })); setProblem(null); focusSoon("#su-step-h"); };
  const stop = (at, words) => { setProblem({ at, words }); focusSoon("#su-errors"); };
  const play = playOf(c, c.preset === OWN ? null : preview);
  function next(e) {
    e?.preventDefault();
    const pr = stepProblem(id, c, { question: p?.question, channels: model.channels });
    if (pr) return stop(pr.at, pr.words);
    const at = steps.indexOf("check");
    go(toCheck && at > d.step ? at : d.step + 1);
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
      const to = steps.indexOf(err.step);
      if (to >= 0 && to !== d.step) setD((x) => ({ ...x, step: to }));
      const at = { shows: "su-p-0", choose: "su-c-0", how: "su-how-order", branding: "su-brand-0", breaks: "su-breaks-0", sound: "su-sound-0", name: "su-name", network: "su-net-0" }[err.step] || "su-next";
      stop(at, err.message);
    }
  }
  function again() {
    const fresh = blankDraft(d.start);
    setD(fresh); setDone(null); setPreview(null); setItems(null); setQ(""); setProblem(null);
    focusSoon("#su-step-h");
  }
  const err = (at) => (problem?.at === at ? problem.words : "");
  const title = STEP_TITLES[id] === "Your choice" && p ? p.title : STEP_TITLES[id];
  const question = {
    network: "Which network does it join?", shows: "What does it show?", choose: c.preset === OWN ? "Choose from your library" : p?.question || "",
    how: "How does it play?", branding: "How does it look?", breaks: "What plays in its breaks?", sound: "Which sound and subtitles?",
    name: "What should it be called?", check: "Check your answers",
  }[id];
  const errorSummary = problem && (
    <div class="error-summary" id="su-errors" role="alert" tabIndex={-1} aria-labelledby="su-errors-h">
      <h3 class="error-summary__title" id="su-errors-h">There is a problem</h3>
      <ul><li><a href={`#${problem.at}`} onClick={(e) => { e.preventDefault(); document.getElementById(problem.at)?.focus(); }}>{problem.words}</a></li></ul>
    </div>);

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

  const checkRows = [
    ...(steps.includes("network") ? [["network", "Network", model.networks.find((x) => x.id === (d.network || model.networks[0].id))?.name]] : []),
    ["shows", "What it shows", c.preset === OWN ? "Chosen from your library" : p?.label],
    ["choose", c.preset === OWN ? "From your library" : p?.title, c.preset === OWN ? c.pickNames.join(", ") : c.choiceName],
    ["how", "How it plays", playWords(play, spec)],
    ["branding", "Branding", `${spec.channel_packs.find((x) => x.value === c.branding.pack)?.label}, ${c.branding.corner === "off" ? "no corner logo" : c.branding.corner ? `corner logo ${spec.corners.find((x) => x.value === c.branding.corner)?.label.toLowerCase()}` : "corner logo where the network puts it"}` + (c.advanced.branding && Object.keys(c.branding.more).length ? ", with advanced settings" : "")],
    ["breaks", "Breaks", spec.breaks.find((x) => x.value === c.breaks.choice)?.label + (c.advanced.breaks && Object.keys(c.breaks.more).length ? ", with advanced settings" : "")],
    ["sound", "Sound and subtitles", spec.sound.find((x) => x.value === c.sound.choice)?.label + (c.advanced.sound && Object.keys(c.sound.more).length ? ", with advanced settings" : "")],
    ["name", "Name", c.name.trim()],
    ["name", "Number", String(c.number || "").trim() || "By its place in the list"],
  ];
  return (
    <div>
      <Heading>Set up a channel</Heading>
      <p>Answer a few questions and the studio makes a whole channel from your library. Every step has a recommended answer, so you can select Continue all the way through. Nothing is made until the last step, and you can change everything afterwards.</p>
      <div class="wizard-main">
        <div class="meter wizard-progress"><div class="meter__label"><span>Step {d.step + 1} of {n}: {title}</span><span class="numeric">{d.step + 1 === n ? "Last step" : `${n - d.step - 1} to go`}</span></div>
          <div class="progress" role="progressbar" aria-label="Progress through Set up a channel" aria-valuemin="1" aria-valuemax={String(n)} aria-valuenow={String(d.step + 1)} aria-valuetext={`Step ${d.step + 1} of ${n}: ${title}`}>
            <span style={{ width: `${Math.round(((d.step + 1) / n) * 100)}%` }} /></div></div>
        <form class="wizard" onSubmit={id === "check" ? (e) => { e.preventDefault(); make(); } : next} noValidate>
          <section class="wizard__step">
            <h2 class="wizard__q" id="su-step-h" tabIndex={-1}>{question}</h2>
            {errorSummary}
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
                {steps.indexOf("name") > d.step + 1 && (
                  <p><a href="#/setup" id="su-rest" onClick={(e) => { e.preventDefault(); go(steps.indexOf("name")); }}>Use the recommended settings for the rest</a></p>)}
              </div>)}
            {id === "branding" && <BrandingStep spec={spec} value={c.branding} advanced={Boolean(c.advanced.branding)} error={err("su-brand-0")} onChange={(v) => setC({ branding: v })} onAdvanced={(on) => setC({ advanced: { ...c.advanced, branding: on } })} />}
            {id === "breaks" && <BreaksStep spec={spec} value={c.breaks} advanced={Boolean(c.advanced.breaks)} error={err("su-breaks-0")} onChange={(v) => setC({ breaks: v })} onAdvanced={(on) => setC({ advanced: { ...c.advanced, breaks: on } })} />}
            {id === "sound" && <SoundStep spec={spec} value={c.sound} advanced={Boolean(c.advanced.sound)} error={err("su-sound-0")} onChange={(v) => setC({ sound: v })} onAdvanced={(on) => setC({ advanced: { ...c.advanced, sound: on } })} />}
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
                <p class="hint">Nothing is made until you select Make the channel.</p>
              </div>)}
          </section>
          <div class="wizard__foot">
            <button type="submit" class="btn btn--primary" id="su-next" disabled={busy}>{id === "check" ? "Make the channel" : toCheck ? "Check your answers" : "Continue"}</button>
            {d.step > 0 ? <button type="button" class="btn" id="su-back" onClick={() => go(d.step - 1)}>Back</button> : <a class="btn" href="#/" onClick={() => dropDraft(session)}>Cancel</a>}
          </div>
        </form>
      </div>
    </div>
  );
}
