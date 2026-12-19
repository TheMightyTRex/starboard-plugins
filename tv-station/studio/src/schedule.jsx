import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { BreakMarks } from "./marks.jsx";
import { FLAG_CHOICES } from "./logic.js";
import { DAYS, MONTHS, RULE_DAYS, SCHEDULE_TABS, START_MODES, addCellName, datedProblem, gridRows, hm, lengthWords, minutesOf, monthDay, pickedWords, placeCellName, programmeOf, rowOf, ruleDays, slotName, tabKey, unique, weekWords } from "./schedule-logic.js";
import { Moves, Trash } from "./common.jsx";

const focusSoon = (sel) => requestAnimationFrame(() => document.querySelector(sel)?.focus());

function H1({ children }) {
  return <h1 id="studio-main-heading" tabIndex={-1} class="studio-h1">{children}</h1>;
}

// The Schedule area: a channel, then three views of its schedule in a WAI-ARIA tab list with roving focus.
export function ScheduleArea({ route, model }) {
  const channels = model.channels;
  const cid = channels.some((c) => c.id === route.id) ? route.id : channels[0]?.id;
  const tab = SCHEDULE_TABS.some((t) => t.id === route.tab) ? route.tab : "week";
  const [said, setSaid] = useState("");
  const [error, setError] = useState("");
  const variant = route.variant || "";
  const href = (t, c, v) => `#/schedule/${t}/${c}${v ? `/${v}` : ""}`;
  const go = (t) => { location.hash = href(t, cid, t === "week" || t === "times" ? variant : ""); focusSoon(`#tab-${t}`); };
  const onKey = (e, i) => {
    const to = tabKey(e.key, i, SCHEDULE_TABS.length);
    if (to === null) return;
    e.preventDefault();
    go(SCHEDULE_TABS[to].id);
  };
  if (!channels.length) {
    return <div><H1>Schedule</H1><p>This station has no channels yet. Add one in <a href="#/">Networks and channels</a>.</p></div>;
  }
  const props = { cid, variant, setSaid, setError, channel: channels.find((c) => c.id === cid), onWeek: (v, t) => { location.hash = href(t || tab, cid, v); } };
  return (
    <div class="studio-schedule">
      <H1>Schedule</H1>
      <div class="field studio-field">
        <label for="sch-channel">Channel</label>
        <select class="select" id="sch-channel" value={cid} onChange={(e) => { location.hash = href(tab, e.currentTarget.value); }}>
          {channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </div>
      <div class="tabs" data-ready="">
        <div class="tabs__list" role="tablist" aria-label="Schedule views">
          {SCHEDULE_TABS.map((t, i) => (
            <button key={t.id} type="button" role="tab" class="tabs__tab" id={`tab-${t.id}`} aria-selected={t.id === tab ? "true" : "false"} aria-controls={`panel-${t.id}`}
              tabIndex={t.id === tab ? 0 : -1} onClick={() => go(t.id)} onKeyDown={(e) => onKey(e, i)}>{t.label}</button>
          ))}
        </div>
        {SCHEDULE_TABS.map((t) => (
          <div key={t.id} role="tabpanel" class="tabs__panel" id={`panel-${t.id}`} aria-labelledby={`tab-${t.id}`} tabIndex={0} hidden={t.id !== tab}>
            {t.id === tab && (t.id === "week" ? <WeekGrid key={`${cid}${variant}`} {...props} /> : t.id === "times" ? <SetTimes key={`${cid}${variant}`} {...props} />
              : t.id === "dates" ? <DatedSchedules key={cid} {...props} /> : <Next24 key={cid} {...props} />)}
          </div>
        ))}
      </div>
      <p class="visually-hidden" role="status" id="sch-status">{said}</p>
      {error && <div class="notice notice--danger" role="alert"><p>{error}</p></div>}
    </div>
  );
}

// What the schedule says, loaded for a channel and changed through the grid's own operations (so the older pages read the same files).
function useSchedule(cid, setError, variant = "") {
  const [data, setData] = useState(null);
  const load = useCallback(() => api.get(`schedule/${cid}${variant ? `?variant=${variant}` : ""}`).then((d) => { setData(d); setError(""); return d; }).catch((e) => setError(e.message)), [cid, variant]);
  useEffect(() => { load(); }, [load]);
  return [data, load];
}

async function grid(cid, args, variant = "") {
  return api.op({ op: "grid", args: { cid, ...args, ...(variant ? { variant } : {}) } });
}

// Which week the grid and the set times change (DASH-851): the usual week, or a schedule by date's own.
let focusWhich = ""; // the Which week control to focus once its week has loaded, after Week grid on a schedule by date

function WeekChoice({ data, variant, onWeek, id }) {
  useEffect(() => { if (focusWhich === id) { focusWhich = ""; focusSoon(`#${id}`); } }, [id, data.variant]);
  if (!data.dated?.length) return null;
  return (
    <div class="field studio-field"><label for={id}>Which week</label>
      <select class="select" id={id} value={variant} aria-describedby={`${id}-hint`} onChange={(e) => onWeek(e.currentTarget.value)}>
        <option value="">Usual week</option>
        {data.dated.map((d) => <option key={d.variant} value={d.variant}>{d.name}: {d.words}</option>)}
      </select>
      <p class="hint" id={`${id}-hint`}>{variant ? `Changes here are for ${weekWords(data.dated, variant)} only. The usual week plays on every other day.` : "The week that plays on every day no schedule by date covers."}</p></div>
  );
}

// A search of the library and its results, as buttons. The chosen one is read out and can be changed.
function Finder({ id, chosen, onChoose, onClear }) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState(null);
  const [msg, setMsg] = useState("");
  async function search(e) {
    e.preventDefault();
    if (!q.trim()) { setMsg("Enter part of a title to search"); return; }
    try {
      setResults((await api.get(`search/${encodeURIComponent(q.trim())}`)).results);
      setMsg("");
    } catch (er) { setMsg(er.message); }
  }
  if (chosen) {
    return <p id={`${id}-chosen`}>Chosen: <strong>{chosen.name}</strong> ({chosen.kind}). <button type="button" class="btn btn--quiet" onClick={onClear}>Choose another</button></p>;
  }
  return (
    <div>
      <form onSubmit={search} role="search" aria-label="Search the library" noValidate>
        <div class="field studio-field"><label for={`${id}-q`}>Film or series</label>
          <div class="input-group"><input class="input" id={`${id}-q`} value={q} onInput={(e) => setQ(e.currentTarget.value)} /><button type="submit" class="btn">Search</button></div>
        </div>
      </form>
      {msg && <p class="field-error" role="alert">{msg}</p>}
      {results && (results.length === 0 ? <p>Nothing found. Try another word.</p> : (
        <ul class="plain-list" aria-label="Search results">{results.map((r) => <li key={r.id}><button type="button" class="btn btn--quiet" onClick={() => onChoose(r)}>Choose {r.name} ({r.kind})</button></li>)}</ul>))}
    </div>
  );
}

function StartMode({ id, value, onChange }) {
  return (
    <div class="studio-start">
      <div class="field studio-field"><label for={`${id}-mode`}>Start the series</label>
        <select class="select" id={`${id}-mode`} value={value.mode} onChange={(e) => onChange({ ...value, mode: e.currentTarget.value })}>
          {START_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </select></div>
      {value.mode === "episode" && (
        <div class="studio-start__ep">
          <div class="field studio-field"><label for={`${id}-s`}>Series number</label><input class="input" id={`${id}-s`} inputMode="numeric" value={value.s} onInput={(e) => onChange({ ...value, s: e.currentTarget.value })} /></div>
          <div class="field studio-field"><label for={`${id}-e`}>Episode number</label><input class="input" id={`${id}-e`} inputMode="numeric" value={value.e} onInput={(e) => onChange({ ...value, e: e.currentTarget.value })} /></div>
        </div>
      )}
    </div>
  );
}
const startArgs = (v) => (v.mode === "episode" ? { start_mode: "episode", s: v.s, e: v.e } : { start_mode: v.mode });

function WeekGrid({ cid, variant, onWeek, setSaid, setError }) {
  const [data, load] = useSchedule(cid, setError, variant);
  const [pick, setPick] = useState(null); // { slot } an existing slot picked up, or { item } a chosen film or series
  const [suggest, setSuggest] = useState(false);
  const [target, setTarget] = useState(null); // { day, start } a cell chosen before the programme
  const [over, setOver] = useState("");
  const [whole, setWhole] = useState(false);
  const [start, setStart] = useState({ mode: "first", s: "1", e: "1" });
  const [copy, setCopy] = useState({ from: "0", to: [] });
  const [marking, setMarking] = useState(null); // { item, label, opener } the programme whose breaks are being marked
  const drag = useRef("");

  async function act(args, words, after) {
    try {
      const r = await grid(cid, args, variant);
      setPick(null); setTarget(null);
      await load();
      setSaid(r.said || words || "Saved");
      setError("");
      if (after) after(r);
      else if (r.focus) focusSoon(`#slot-${r.focus}`);
    } catch (e) {
      setError(e.message);
      setSaid("");
    }
  }
  if (!data) return <p>Loading the week.</p>;
  const slots = data.slots;
  const rows = gridRows(slots, whole);
  const picked = pick?.slot ? slots.find((s) => s.id === pick.slot) : null;
  const title = pick?.slot ? picked?.title : pick?.item?.name;

  function cancel() {
    const was = pick;
    setPick(null); setTarget(null);
    setSaid(was ? `Cancelled. ${was.slot ? "The programme stays where it was" : "Nothing was placed"}.` : "");
    if (was?.slot) focusSoon(`#slot-${was.slot}`); else focusSoon("#wk-q");
  }
  function place(day, m) {
    if (pick?.slot) return act({ op: "move", slot: pick.slot, day, start: m });
    if (pick?.item) return act({ op: "add", kind: pick.item.kind, id: pick.item.id, day, start: m, ...startArgs(start) });
    setTarget({ day, start: m });
    setSaid(`Chosen ${DAYS[day]} at ${hm(m)}. Search for a programme to put there.`);
    focusSoon("#wk-q, #wk-chosen button");
  }
  function choose(item) {
    if (target) return act({ op: "add", kind: item.kind, id: item.id, day: target.day, start: target.start, ...startArgs(start) });
    setPick({ item });
    setSaid(pickedWords(item.name, null));
    focusSoon(".schedule-grid .schedule-cell");
  }
  function onKeyDown(e) {
    if (e.key === "Escape" && (pick || target)) { e.preventDefault(); cancel(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && data.can_undo) { e.preventDefault(); act({ op: "undo" }); }
  }
  const flags = data.flags || {};
  const programmes = unique(slots, (s) => s.ref);
  const today = data.today;
  const removeAt = (i) => async () => {
    const next = slots[i + 1] || slots[i - 1];
    await act({ op: "remove", slot: slots[i].id }, `Removed ${slots[i].title} on ${DAYS[slots[i].day]} at ${hm(slots[i].start)}`, () => (next ? focusSoon(`#rm-${next.id}`) : focusSoon("#slots-h")));
  };

  return (
    <div onKeyDown={onKeyDown}>
      <WeekChoice data={data} variant={variant} onWeek={(v) => { focusWhich = "wk-which"; onWeek(v, "week"); }} id="wk-which" />
      <p>Each cell is half an hour. Choose a programme, then a cell, or pick up a programme in the grid and place it in another cell. You can also drag a programme to a cell. Every change is kept at once, and Undo goes back one step.</p>
      {data.draft && (
        <div class="notice" role="note"><p id="sug-draft" tabIndex={-1}>A suggestion is waiting. Check it, then save it or discard it.</p>
          <p><button type="button" class="btn btn--primary" onClick={() => act({ op: "save_draft" })}>Save the suggestion</button> <button type="button" class="btn" onClick={() => act({ op: "discard_draft" })}>Discard the suggestion</button></p></div>
      )}
      <section aria-labelledby="wk-add-h" class="studio-block">
        <h2 id="wk-add-h" class="studio-h2">Add a programme</h2>
        {target && <p id="wk-target">Putting it on {DAYS[target.day]} at {hm(target.start)}. <button type="button" class="btn btn--quiet" onClick={cancel}>Clear the cell</button></p>}
        <StartMode id="wk-start" value={start} onChange={setStart} />
        <Finder id="wk" chosen={pick?.item} onChoose={choose} onClear={() => setPick(null)} />
      </section>
      <p class="studio-pick" aria-live="off">{pick ? pickedWords(title || "the programme", picked) : " "}</p>
      <div class="studio-tools">
        <button type="button" class="btn" disabled={!data.can_undo} onClick={() => act({ op: "undo" })}>Undo the last change</button>
        <button type="button" class="btn" id="sug-open" aria-expanded={suggest ? "true" : "false"} aria-controls="sug-panel" onClick={() => setSuggest(!suggest)}>Suggest a week</button>
        <label class="studio-check"><input type="checkbox" checked={whole} onChange={(e) => setWhole(e.currentTarget.checked)} /> Show the whole day</label>
        {pick && <button type="button" class="btn" onClick={cancel}>Cancel placing</button>}
      </div>
      {suggest && <SuggestPanel data={data} onClose={() => { setSuggest(false); focusSoon("#sug-open"); }} onGo={(from, hours) => act({ op: "suggest", from, hours }, "A week is suggested. Check it, then save it or discard it", () => { setSuggest(false); focusSoon("#sug-draft"); })} />}
      <div class={`schedule-grid-wrap${pick ? " is-picking" : ""}`}>
        <table class="schedule-grid">
          <caption class="visually-hidden">The week by half hours. Each cell adds or places a programme.</caption>
          <thead><tr><th scope="col">Time</th>{DAYS.map((d, i) => <th key={d} scope="col" class={i === today ? "is-today" : ""}>{d}</th>)}</tr></thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m} class={m % 60 === 0 ? "is-hour" : ""}>
                <th scope="row">{hm(m)}</th>
                {DAYS.map((d, day) => {
                  const here = slots.filter((s) => s.day === day && rowOf(s.start) === m);
                  const key = `${day}-${m}`;
                  return (
                    <td key={key} class={day === today ? "is-today" : ""}>
                      {here.map((s) => (
                        <button key={s.id} type="button" id={`slot-${s.id}`} class={`schedule-slot${s.kind === "film" ? " schedule-slot--secondary" : ""}${pick?.slot === s.id ? " is-picked" : ""}`}
                          draggable aria-pressed={pick?.slot === s.id ? "true" : "false"} aria-label={slotName(s)}
                          onDragStart={(e) => { drag.current = s.id; e.dataTransfer.setData("text/plain", s.id); e.dataTransfer.effectAllowed = "move"; }}
                          onDragEnd={() => { drag.current = ""; setOver(""); }}
                          onClick={() => { if (pick?.slot === s.id) cancel(); else { setPick({ slot: s.id }); setSaid(pickedWords(s.title, s)); focusSoon(".schedule-grid .schedule-cell"); } }}>
                          <span class="schedule-slot__title">{s.title}</span>{" "}
                          <span class="schedule-slot__meta">{hm(s.start)}, {lengthWords(s.length)}</span>
                        </button>
                      ))}
                      <button type="button" class={`schedule-cell${over === key ? " is-over" : ""}`} aria-label={pick ? placeCellName(title, day, m) : addCellName(day, m)}
                        onClick={() => place(day, m)}
                        onDragOver={(e) => { if (drag.current) { e.preventDefault(); if (over !== key) setOver(key); } }}
                        onDragLeave={() => setOver("")}
                        onDrop={(e) => { e.preventDefault(); const id = drag.current || e.dataTransfer.getData("text/plain"); drag.current = ""; setOver(""); if (id) act({ op: "move", slot: id, day, start: m }); }}>
                        {pick ? "Place" : "Add"}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <section aria-labelledby="slots-h" class="studio-block">
        <h2 id="slots-h" class="studio-h2" tabIndex={-1}>Programmes this week</h2>
        <p class="hint">Breaks sets where the breaks inside a programme start, by a time you enter or on its bar. Marks made by hand replace the automatic places.</p>
        {slots.length === 0 ? <p>No programmes are fixed yet. Between them, the channel plays its automatic line-up.</p> : (
          <table class="table table--list"><caption class="visually-hidden">Each slot of the week, with the same changes as the grid</caption>
            <thead><tr><th scope="col">Programme</th><th scope="col">When</th><th scope="col">Change</th></tr></thead>
            <tbody>
              {slots.map((s, i) => (
                <tr key={s.id}>
                  <th scope="row">{s.title}{s.detail ? <span class="hint"> {s.detail}</span> : ""}</th>
                  <td>{DAYS[s.day]} at {hm(s.start)}, {lengthWords(s.length)}</td>
                  <td>
                    <button type="button" class="btn btn--quiet" aria-label={`Move earlier: ${slotName(s)}`} onClick={() => act({ op: "nudge", slot: s.id, minutes: -15 }, undefined, () => focusSoon(`#slot-${s.id}`))}>Move earlier</button>{" "}
                    <button type="button" class="btn btn--quiet" aria-label={`Move later: ${slotName(s)}`} onClick={() => act({ op: "nudge", slot: s.id, minutes: 15 }, undefined, () => focusSoon(`#slot-${s.id}`))}>Move later</button>{" "}
                    <button type="button" class="btn btn--quiet" id={`rm-${s.id}`} aria-label={`Remove: ${slotName(s)}`} onClick={removeAt(i)}>Remove</button>{" "}
                    {s.item && <button type="button" class="btn btn--quiet" id={`mk-open-${s.id}`} aria-label={`Breaks: ${slotName(s)}`} aria-expanded={marking?.opener === `mk-open-${s.id}` ? "true" : "false"} aria-controls="mk-panel"
                      onClick={() => setMarking({ item: s.item, label: `${s.title}${s.detail ? `, ${s.detail}` : ""}`, opener: `mk-open-${s.id}` })}>Breaks</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>)}
        {marking && <BreakMarks key={marking.item} cid={cid} item={marking.item} label={marking.label} say={setSaid} onClose={() => { const o = marking.opener; setMarking(null); focusSoon(`#${o}`); }} />}
      </section>

      {programmes.length > 0 && (
        <section aria-labelledby="prog-h" class="studio-block">
          <h2 id="prog-h" class="studio-h2">Label and start of each programme</h2>
          <p class="hint">Auto marks a programme New for its first weeks after its premiere date, then Repeat. A series carries on from where it left off, whichever slot plays it.</p>
          <table class="table table--list"><caption class="visually-hidden">Label and start of each programme in the week</caption>
            <thead><tr><th scope="col">Programme</th><th scope="col">Label on screen</th><th scope="col">Start</th></tr></thead>
            <tbody>
              {programmes.map((s) => {
                const pid = programmeOf(s);
                const series = data.series[pid];
                return (
                  <tr key={s.ref}>
                    <th scope="row">{s.title}</th>
                    <td><select class="select" aria-label={`Label for ${s.title}`} value={flags[pid] || "auto"} onChange={(e) => api.op({ op: "flag", id: cid, programme: pid, flag: e.currentTarget.value }).then(() => { setSaid(`${s.title}: label saved`); return load(); }).catch((er) => setError(er.message))}>
                      {FLAG_CHOICES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}</select></td>
                    <td>{series ? <SeriesStart sid={pid} title={s.title} words={series.start} onSet={(a) => act({ op: "set_start", series: pid, ...a }, `${s.title}: start saved`, () => focusSoon(`#ss-${pid}`))} /> : "Plays once"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      )}

      <section aria-labelledby="copy-h" class="studio-block">
        <h2 id="copy-h" class="studio-h2">Copy a day</h2>
        <div class="field studio-field"><label for="copy-from">Copy from</label>
          <select class="select" id="copy-from" value={copy.from} onChange={(e) => setCopy({ ...copy, from: e.currentTarget.value })}>{DAYS.map((d, i) => <option key={d} value={String(i)}>{d}</option>)}</select></div>
        <fieldset class="field-group"><legend>Copy to</legend>
          {DAYS.map((d, i) => String(i) !== copy.from && (
            <label key={d} class="studio-check"><input type="checkbox" checked={copy.to.includes(i)} onChange={(e) => setCopy({ ...copy, to: e.currentTarget.checked ? [...copy.to, i] : copy.to.filter((x) => x !== i) })} /> {d}</label>))}
        </fieldset>
        <p><button type="button" class="btn" disabled={!copy.to.length} onClick={() => act({ op: "copy_day", from: Number(copy.from), to: copy.to }, undefined, () => focusSoon("#copy-from"))}>Copy the day</button>
          <span class="hint"> The days copied to are replaced.</span></p>
      </section>
    </div>
  );
}

function SeriesStart({ sid, title, words, onSet }) {
  const [v, setV] = useState({ mode: "first", s: "1", e: "1" });
  return (
    <div>
      <p id={`ss-${sid}`} tabIndex={-1} class="studio-start-words">{words}</p>
      <select class="select" aria-label={`Start for ${title}`} value={v.mode} onChange={(e) => { const n = { ...v, mode: e.currentTarget.value }; setV(n); if (n.mode !== "episode") onSet({ mode: n.mode }); }}>
        {START_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}</select>
      {v.mode === "episode" && (
        <span class="studio-start__ep">
          <input class="input" aria-label={`Series number for ${title}`} inputMode="numeric" value={v.s} onInput={(e) => setV({ ...v, s: e.currentTarget.value })} />
          <input class="input" aria-label={`Episode number for ${title}`} inputMode="numeric" value={v.e} onInput={(e) => setV({ ...v, e: e.currentTarget.value })} />
          <button type="button" class="btn" aria-label={`Set the start of ${title}`} onClick={() => onSet({ mode: "episode", s: v.s, e: v.e })}>Set the start</button>
        </span>)}
    </div>
  );
}

function SetTimes({ cid, variant, onWeek, setSaid, setError }) {
  const [data, load] = useSchedule(cid, setError, variant);
  const [item, setItem] = useState(null);
  const [days, setDays] = useState("weekdays");
  const [one, setOne] = useState("0");
  const [time, setTime] = useState("19:00");
  const [n, setN] = useState("1");
  const [start, setStart] = useState({ mode: "first", s: "1", e: "1" });
  const [problem, setProblem] = useState("");
  if (!data) return <p>Loading the set times.</p>;
  async function add(e) {
    e.preventDefault();
    const m = minutesOf(time);
    if (!item) { setProblem("Choose a film or series first"); focusSoon("#st-q"); return; }
    if (m === null) { setProblem("Enter the time as hours and minutes, such as 19:00"); focusSoon("#st-time"); return; }
    try {
      const r = await grid(cid, { op: "rule_add", kind: item.kind, id: item.id, days: ruleDays(days, one), start: m, n: Number(n), ...startArgs(start) }, variant);
      setItem(null); setProblem(""); await load(); setSaid(r.said || "Added"); setError("");
      focusSoon("#st-q");
    } catch (er) { setProblem(er.message); }
  }
  async function remove(r, i) {
    try {
      const res = await grid(cid, { op: "rule_remove", rule: r.id }, variant);
      const next = data.rules[i + 1] || data.rules[i - 1];
      await load(); setSaid(res.said || `Removed ${r.words}`);
      focusSoon(next ? `#rule-${next.id}` : "#st-h");
    } catch (er) { setError(er.message); }
  }
  return (
    <div>
      <WeekChoice data={data} variant={variant} onWeek={(v) => { focusWhich = "st-which"; onWeek(v, "times"); }} id="st-which" />
      <p>Say what plays when, such as a show at 19:00 on weekdays. These are the same slots as the week grid: a change here shows there, and the other way round. The time between shows keeps the automatic line-up.</p>
      <section aria-labelledby="st-h" class="studio-block">
        <h2 id="st-h" class="studio-h2" tabIndex={-1}>Shows at set times</h2>
        {data.rules.length === 0 ? <p>Nothing is set. The channel plays its automatic line-up all day.</p> : (
          <table class="table table--list"><caption class="visually-hidden">The shows at set times</caption>
            <thead><tr><th scope="col">Show</th><th scope="col">Days</th><th scope="col">Time</th><th scope="col">Change</th></tr></thead>
            <tbody>{data.rules.map((r, i) => (
              <tr key={r.id}><th scope="row">{r.name}</th><td>{r.words.split(`${r.name}, `)[1]?.split(" at ")[0]}</td><td>{hm(r.start)}{r.n > 1 ? `, ${r.n} episodes` : ""}</td>
                <td><button type="button" class="btn btn--quiet" id={`rule-${r.id}`} aria-label={`Remove: ${r.words}`} onClick={() => remove(r, i)}>Remove</button></td></tr>))}
            </tbody></table>)}
      </section>
      <section aria-labelledby="st-add-h" class="studio-block">
        <h2 id="st-add-h" class="studio-h2">Add a show at a set time</h2>
        <form onSubmit={add} noValidate>
          <Finder id="st" chosen={item} onChoose={setItem} onClear={() => setItem(null)} />
          <div class="field studio-field"><label for="st-days">Days</label>
            <select class="select" id="st-days" value={days} onChange={(e) => setDays(e.currentTarget.value)}>{RULE_DAYS.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</select></div>
          {days === "one" && <div class="field studio-field"><label for="st-one">Day</label>
            <select class="select" id="st-one" value={one} onChange={(e) => setOne(e.currentTarget.value)}>{DAYS.map((d, i) => <option key={d} value={String(i)}>{d}</option>)}</select></div>}
          <div class="field studio-field"><label for="st-time">Time</label><input class="input" id="st-time" value={time} inputMode="numeric" onInput={(e) => setTime(e.currentTarget.value)} aria-describedby="st-time-hint" />
            <p class="hint" id="st-time-hint">Hours and minutes in 24 hours, in steps of 15 minutes, such as 19:00.</p></div>
          {item?.kind === "series" && <div class="field studio-field"><label for="st-n">Episodes in a row</label>
            <select class="select" id="st-n" value={n} onChange={(e) => setN(e.currentTarget.value)}>{[1, 2, 3, 4, 5, 6].map((x) => <option key={x} value={String(x)}>{x}</option>)}</select></div>}
          {item?.kind === "series" && <StartMode id="st-start" value={start} onChange={setStart} />}
          {problem && <p class="field-error" role="alert">{problem}</p>}
          <p><button type="submit" class="btn btn--primary">Add the show</button></p>
        </form>
      </section>
    </div>
  );
}

// Schedules by date (DASH-851): a list in order (the first that matches a day plays), each with its days, a link to its own week grid,
// Move up, Move down and Remove; then Add a schedule by date. Each change is one operation, saved at once.
function DatedSchedules({ cid, onWeek, setSaid, setError }) {
  const [data, setData] = useState(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState("yearly");
  const [from, setFrom] = useState({ m: 12, d: 24 });
  const [to, setTo] = useState({ m: 12, d: 26 });
  const [days, setDays] = useState([5, 6]);
  const [once, setOnce] = useState({ from: "", to: "" });
  const [problem, setProblem] = useState(null);
  const [status, setStatus] = useState("");
  const load = useCallback(() => api.get(`schedule/${cid}`).then((d) => { setData(d); setError(""); return d; }).catch((e) => setError(e.message)), [cid]);
  useEffect(() => { load(); }, [load]);
  if (!data) return <p>Loading the schedules by date.</p>;
  const list = data.dated || [];
  const say = (w) => { setStatus(w); setSaid(w); };
  const when = kind === "yearly" ? { kind, from: monthDay(from.m, from.d), to: monthDay(to.m, to.d) } : kind === "days" ? { kind, days } : { kind, from: once.from, to: once.to };
  async function add(e) {
    e.preventDefault();
    const p = datedProblem(name, when, list.map((d) => d.name));
    setProblem(p);
    if (p) { focusSoon(`#${p.at}`); return; }
    try {
      const r = await api.op({ op: "dated_add", id: cid, name: name.trim(), when });
      setName(""); await load(); say(r.said); setError("");
      focusSoon(`#dt-edit-${r.dated[r.dated.length - 1].id}`);
    } catch (er) { setProblem({ at: "dt-name", words: er.message }); focusSoon("#dt-name"); }
  }
  async function remove(d, i) {
    try {
      const r = await api.op({ op: "dated_remove", id: cid, dated: d.id });
      await load(); say(r.said);
      const next = r.dated[Math.min(i, r.dated.length - 1)];
      focusSoon(next ? `#dt-rm-${next.id}` : "#dt-name");
    } catch (er) { setError(er.message); }
  }
  async function move(d, dir) {
    const i = list.indexOf(d), j = dir === "up" ? i - 1 : i + 1;
    if (j < 0 || j >= list.length) { say(`${d.name} is already ${dir === "up" ? "first" : "last"}.`); return; }
    const ids = list.map((x) => x.id);
    [ids[i], ids[j]] = [ids[j], ids[i]];
    try {
      await api.op({ op: "dated_order", id: cid, order: ids });
      await load(); say(`${d.name} is now number ${j + 1} of ${list.length}. When two match a day, the first plays. Saved.`);
      focusSoon(`[data-value="${d.id}"] [data-move="${dir}"]`);
    } catch (er) { setError(er.message); }
  }
  const dayField = (id, label, v, setV) => (
    <fieldset class="field-group studio-date"><legend>{label}</legend>
      <div class="studio-row">
        <div class="field studio-field"><label for={`${id}-d`}>{label} day</label>
          <select class="select" id={`${id}-d`} value={String(v.d)} onChange={(e) => setV({ ...v, d: Number(e.currentTarget.value) })}>{Array.from({ length: 31 }, (_, k) => <option key={k} value={String(k + 1)}>{k + 1}</option>)}</select></div>
        <div class="field studio-field"><label for={`${id}-m`}>{label} month</label>
          <select class="select" id={`${id}-m`} value={String(v.m)} onChange={(e) => setV({ ...v, m: Number(e.currentTarget.value) })}>{MONTHS.map((m, k) => <option key={m} value={String(k + 1)}>{m}</option>)}</select></div>
      </div></fieldset>
  );
  return (
    <div>
      <p>A schedule by date has its own week grid and set times, and plays on the days you choose, such as Christmas or weekends. On every other day the usual week plays. Between them, the programme on air at midnight plays to its end.</p>
      <section aria-labelledby="dt-h" class="studio-block">
        <h2 id="dt-h" class="studio-h2" tabIndex={-1}>Schedules by date</h2>
        <p class="studio-pick" role="status" id="dt-status">{status}</p>
        {list.length === 0 ? <p>None yet. The usual week plays every day.</p> : (
          <ol class="sortable" aria-label="Schedules by date, the first that matches a day plays">
            {list.map((d, i) => (
              <li class="sortable__row" key={d.id} data-value={d.id}>
                <span class="sortable__label"><strong>{d.name}</strong></span>
                <span class="sortable__meta">{d.words}</span>
                <Moves name={d.name} onUp={() => move(d, "up")} onDown={() => move(d, "down")}>
                  <button type="button" class="btn btn--quiet" id={`dt-edit-${d.id}`} aria-label={`Open the week grid of ${d.name}`} onClick={() => { focusWhich = "wk-which"; onWeek(d.variant, "week"); }}>Week grid</button>
                  <button type="button" class="icon-btn" id={`dt-rm-${d.id}`} aria-label={`Remove ${d.name}`} onClick={() => remove(d, i)}><Trash /></button>
                </Moves>
              </li>
            ))}
          </ol>)}
      </section>
      {list.length >= data.most_dated ? <p class="hint">This channel has {data.most_dated} schedules by date, the most it can have.</p> : (
        <section aria-labelledby="dt-add-h" class="studio-block">
          <h2 id="dt-add-h" class="studio-h2">Add a schedule by date</h2>
          <form onSubmit={add} noValidate>
            <div class="field studio-field"><label for="dt-name">Name</label><p class="hint" id="dt-name-h">Up to 40 characters, such as Christmas or Weekends. It starts as a copy of the usual week.</p>
              <input class="input" id="dt-name" maxLength={40} autoComplete="off" value={name} aria-invalid={problem?.at === "dt-name" ? "true" : undefined} aria-describedby={`dt-name-h${problem?.at === "dt-name" ? " dt-problem" : ""}`} onInput={(e) => { setName(e.currentTarget.value); setProblem(null); }} /></div>
            <fieldset class="field-group"><legend>When it plays</legend>
              {[["yearly", "Every year, between two dates"], ["days", "On days of the week"], ["once", "Once, between two dates"]].map(([v, l]) => (
                <label class="radio" key={v}><input type="radio" name="dt-kind" value={v} checked={kind === v} onChange={() => { setKind(v); setProblem(null); }} /><span>{l}</span></label>))}
            </fieldset>
            {kind === "yearly" && <div class="studio-row">{dayField("dt-from", "Start", from, setFrom)}{dayField("dt-to", "End", to, setTo)}</div>}
            {kind === "days" && (
              <fieldset class="field-group"><legend>Days</legend>
                {DAYS.map((d, k) => <label class="studio-check" key={d}><input type="checkbox" id={`dt-day-${k}`} checked={days.includes(k)} onChange={(e) => { setDays(e.currentTarget.checked ? [...days, k].sort() : days.filter((x) => x !== k)); setProblem(null); }} /> {d}</label>)}
              </fieldset>)}
            {kind === "once" && (
              <div class="studio-row">
                <div class="field studio-field"><label for="dt-once-from">First date</label><input class="input" type="date" id="dt-once-from" value={once.from} onInput={(e) => { setOnce({ ...once, from: e.currentTarget.value }); setProblem(null); }} /></div>
                <div class="field studio-field"><label for="dt-once-to">Last date</label><input class="input" type="date" id="dt-once-to" value={once.to} onInput={(e) => { setOnce({ ...once, to: e.currentTarget.value }); setProblem(null); }} /></div>
              </div>)}
            {problem && <p class="field-error" id="dt-problem" role="alert">{problem.words}</p>}
            <p><button type="submit" class="btn btn--primary" id="dt-add">Add the schedule</button></p>
          </form>
        </section>)}
    </div>
  );
}

function Next24({ cid, setSaid, setError }) {
  const [data, setData] = useState(null);
  const [marking, setMarking] = useState(null);
  const load = useCallback(() => api.get(`guide/${cid}`).then((d) => { setData(d); setError(""); return d; }).catch((e) => setError(e.message)), [cid]);
  useEffect(() => { load(); }, [load]);
  if (!data) return <p>Loading the guide.</p>;
  return (
    <div>
      <p>What is on {data.name} in the next 24 hours, as the channel will play it, with the label each programme shows. {data.status}</p>
      <p><button type="button" class="btn" onClick={() => load().then((d) => d && setSaid(`Guide refreshed: ${d.rows.length} programme${d.rows.length === 1 ? "" : "s"} in the next 24 hours`))}>Refresh the guide</button></p>
      {data.rows.length === 0 ? <p>Nothing is on yet. Add a series or film to the channel, or fix a slot in the week grid.</p> : (
        <table class="table table--list"><caption class="visually-hidden">The next 24 hours on {data.name}</caption>
          <thead><tr><th scope="col">Programme</th><th scope="col">When</th><th scope="col">Label</th><th scope="col">Breaks</th></tr></thead>
          <tbody>{data.rows.map((r) => (
            <tr key={r.start}><th scope="row">{r.title}{r.detail ? <span class="hint"> {r.detail}</span> : ""}</th><td>{r.when} to {r.until}</td><td>{r.label}</td>
              <td>{r.item && r.dur >= 15 * 60 ? <button type="button" class="btn btn--quiet" id={`mk24-${r.start}`} aria-label={`Breaks: ${r.title}, ${r.when}`} aria-expanded={marking?.opener === `mk24-${r.start}` ? "true" : "false"} aria-controls="mk-panel"
                onClick={() => setMarking({ item: r.item, label: `${r.title}${r.detail ? `, ${r.detail}` : ""}`, opener: `mk24-${r.start}` })}>Breaks</button> : "Too short"}</td></tr>))}</tbody></table>)}
      {marking && <BreakMarks key={marking.item} cid={cid} item={marking.item} label={marking.label} say={setSaid} onClose={() => { const o = marking.opener; setMarking(null); focusSoon(`#${o}`); }} />}
    </div>
  );
}

const SOURCES = [
  { id: "channel", label: "This channel's line-up", hint: "Every series and film this channel shows, in its order, watched or not." },
  { id: "history", label: "Watch history", hint: "What has been watched of this channel's own series and films, as its settings say." },
  { id: "everyone", label: "General watch history", hint: "Everything anyone has watched, whatever this channel shows." },
  { id: "tv", label: "All TV", hint: "Series from the whole library, every day, the most watched first." },
  { id: "films", label: "All films", hint: "Films from the whole library, the most watched first." },
  { id: "both", label: "TV and Films", hint: "Series on weekdays and films at the weekend, from the whole library." },
];
const HALF_HOURS = Array.from({ length: 49 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);

// Suggest a week: what to make it from and which hours to fill, as the old grid page asks. It only proposes; nothing is saved until Save the suggestion.
function SuggestPanel({ data, onClose, onGo }) {
  const h = data.suggest_hours || {};
  const [from, setFrom] = useState(data.suggest_from || "history");
  const [wd, setWd] = useState(h.weekdays ? { on: true, a: h.weekdays[0], b: h.weekdays[1] } : { on: !h.weekends, a: "18:00", b: "23:00" });
  const [we, setWe] = useState(h.weekends ? { on: true, a: h.weekends[0], b: h.weekends[1] } : { on: !h.weekdays, a: "12:00", b: "23:00" });
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const part = (name, v, setV, id) => (
    <div class="studio-row"><label class="studio-check"><input type="checkbox" id={`${id}-on`} checked={v.on} onChange={(e) => setV({ ...v, on: e.currentTarget.checked })} /> {name}</label>
      <div class="field studio-field"><label for={`${id}-from`}>From, {name.toLowerCase()}</label><select class="select" id={`${id}-from`} disabled={!v.on} value={v.a} onChange={(e) => setV({ ...v, a: e.currentTarget.value })}>{HALF_HOURS.slice(0, 48).map((t) => <option key={t}>{t}</option>)}</select></div>
      <div class="field studio-field"><label for={`${id}-to`}>To, {name.toLowerCase()}</label><select class="select" id={`${id}-to`} disabled={!v.on} value={v.b} onChange={(e) => setV({ ...v, b: e.currentTarget.value })}>{HALF_HOURS.slice(1).map((t) => <option key={t}>{t}</option>)}</select></div></div>
  );
  async function go(e) {
    e.preventDefault();
    if (!wd.on && !we.on) { setProblem("Choose hours for weekdays, the weekend or both"); focusSoon("#sug-wd-on"); return; }
    for (const [v, name, id] of [[wd, "weekdays", "sug-wd-to"], [we, "the weekend", "sug-we-to"]]) {
      if (v.on && v.b <= v.a) { setProblem(`Choose an end time after the start time for ${name}`); focusSoon(`#${id}`); return; }
    }
    setProblem(""); setBusy(true);
    await onGo(from, { weekdays: wd.on ? [wd.a, wd.b] : null, weekends: we.on ? [we.a, we.b] : null });
    setBusy(false);
  }
  return (
    <form id="sug-panel" class="studio-block card" onSubmit={go} noValidate aria-labelledby="sug-h">
      <h2 class="studio-h2" id="sug-h">Suggest a week</h2>
      <p>A week for this channel, to change, then save or discard. Nothing is saved until you choose Save the suggestion.</p>
      <fieldset class="field-group"><legend>Make it from</legend>
        {SOURCES.map((x) => <div class="choice" key={x.id}><label class="radio"><input type="radio" name="sug-from" value={x.id} checked={from === x.id} aria-describedby={`sug-${x.id}-h`} onChange={() => setFrom(x.id)} /><span>{x.label}</span></label><p class="hint" id={`sug-${x.id}-h`}>{x.hint}</p></div>)}
      </fieldset>
      <fieldset class="field-group"><legend>Hours to fill</legend>
        <p class="hint">Programmes go one after another from the start time. One that would run past the end time is left out.</p>
        {part("Fill weekdays", wd, setWd, "sug-wd")}
        {part("Fill Saturday and Sunday", we, setWe, "sug-we")}
      </fieldset>
      {problem && <p class="field-error" role="alert">{problem}</p>}
      <p class="studio-tools"><button type="submit" class="btn btn--primary" disabled={busy}>Make a suggestion</button> <button type="button" class="btn" onClick={onClose}>Cancel</button></p>
    </form>
  );
}
