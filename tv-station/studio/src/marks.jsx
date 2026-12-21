// Break marks on the programme grid (DASH-539, phase 4b): where the breaks start inside one programme, made by hand. They are added,
// moved and removed from the keyboard with a typed time, or with a pointer on the programme bar (click to add, drag a break to move it).
// The bar is only for looking at and pointing; the table under it says and does all of it. Marks win over the automatic places.
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { focusSoon } from "./common.jsx";
import { markClock, markParts, markProblem, markSpoken, marksSummary, secondsAt, secondsIn } from "./marks-logic.js";

export function BreakMarks({ cid, item, label, onClose, say }) {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState("");
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");
  const [editing, setEditing] = useState(null); // { at, text, problem }
  const [drag, setDrag] = useState(null); // { from, to }
  const bar = useRef(null);
  const load = useCallback(() => api.get(`marks/${cid}/${encodeURIComponent(item)}`).then((d) => { setInfo(d); setError(""); return d; }).catch((e) => setError(e.message)), [cid, item]);
  useEffect(() => { load(); focusSoon("#mk-h"); }, [load]);

  async function change(body, focus) {
    try {
      const d = await api.op({ op: "marks", cid, item, ...body });
      setInfo(d); setError(""); setProblem(""); setEditing(null); say(d.said);
      if (focus) focusSoon(typeof focus === "function" ? focus(d) : focus);
      return true;
    } catch (e) {
      say("");
      return e.message;
    }
  }
  if (error && !info) return <section class="studio-block card" aria-labelledby="mk-h"><h3 id="mk-h" tabIndex={-1}>Breaks in {label}</h3><p class="field-error" role="alert">{error}</p><p><button type="button" class="btn" onClick={onClose}>Close</button></p></section>;
  if (!info) return <section class="studio-block card" aria-labelledby="mk-h"><h3 id="mk-h" tabIndex={-1}>Breaks in {label}</h3><p>Loading the breaks.</p></section>;

  const rowId = (at) => `mk-row-${Math.round(at)}`;
  async function add(e) {
    e.preventDefault();
    const at = secondsIn(typed);
    const wrong = markProblem(at, info.manual, info);
    if (wrong) { setProblem(wrong); focusSoon("#mk-at"); return; }
    const r = await change({ what: "add", at }, `#${rowId(at)} .mk-move`);
    if (r === true) setTyped(""); else { setProblem(r); focusSoon("#mk-at"); }
  }
  async function saveMove(at) {
    const to = secondsIn(editing.text);
    const wrong = markProblem(to, info.manual.filter((m) => m !== at), info);
    if (wrong) { setEditing({ ...editing, problem: wrong }); focusSoon("#mk-edit"); return; }
    const r = await change({ what: "move", from: at, at: to }, `#${rowId(to)} .mk-move`);
    if (r !== true) { setEditing({ ...editing, problem: r }); focusSoon("#mk-edit"); }
  }
  async function remove(at, i) {
    const next = info.manual[i + 1] ?? info.manual[i - 1];
    const r = await change({ what: "remove", at }, next !== undefined ? `#${rowId(next)} .mk-move` : "#mk-at");
    if (r !== true) setError(r);
  }
  // The pointer: a click on the bar adds a break there; a break can be dragged along it. Both go through the same checks as a typed time.
  const pointAt = (ev) => { const box = bar.current.getBoundingClientRect(); return secondsAt(ev.clientX - box.left, box.width, info.length); };
  async function barClick(ev) {
    if (drag || ev.target.closest?.(".mk-pin")) return;
    const at = pointAt(ev);
    const wrong = markProblem(at, info.manual, info);
    if (wrong) { setProblem(wrong); say(""); return; }
    const r = await change({ what: "add", at });
    if (r !== true) setProblem(r);
  }
  function pinDown(ev, at) {
    ev.preventDefault();
    ev.currentTarget.setPointerCapture?.(ev.pointerId);
    setDrag({ from: at, to: at });
  }
  const pinMove = (ev) => { if (drag) setDrag({ ...drag, to: pointAt(ev) }); };
  async function pinUp() {
    if (!drag) return;
    const { from, to } = drag;
    setDrag(null);
    if (Math.abs(to - from) < 5) return;
    const wrong = markProblem(to, info.manual.filter((m) => m !== from), info);
    if (wrong) { setProblem(wrong); return; }
    const r = await change({ what: "move", from, at: to });
    if (r !== true) setProblem(r);
  }

  const shown = info.manual.length ? info.manual.map((m) => (drag && m === drag.from ? drag.to : m)) : info.auto;
  const parts = markParts(info.length, shown);
  return (
    <section class="studio-block card mk-panel" aria-labelledby="mk-h" id="mk-panel" onKeyDown={(e) => { if (e.key === "Escape" && editing) { e.preventDefault(); const at = editing.at; setEditing(null); focusSoon(`#${rowId(at)} .mk-move`); } }}>
      <h3 id="mk-h" tabIndex={-1}>Breaks in {label}</h3>
      <p>{marksSummary(info)} {info.inside_on ? "" : "Breaks inside programmes are off for this channel, so these marks are kept and used when they are on, in Breaks."}</p>
      <p class="hint">The programme is {markClock(info.length)} long. Select a place on the bar to add a break there, or drag a break to move it. The table does the same from the keyboard.</p>
      <div class="break-timeline mk-bar" ref={bar} aria-hidden="true" onClick={barClick} onPointerMove={pinMove} onPointerUp={pinUp} data-auto={info.manual.length ? undefined : ""}>
        {parts.map((p, i) => (p.kind === "part"
          ? <span key={i} class="break-timeline__segment" style={{ width: `${p.share}%` }}><span class="break-timeline__num">{p.n}</span></span>
          : <span key={i} class="break-timeline__segment mk-pin" data-kind={info.manual.length ? "bumper" : "promo"} onPointerDown={info.manual.length ? (ev) => pinDown(ev, info.manual[p.n - 1]) : undefined} title={markClock(p.at)} />))}
      </div>
      {drag && <p class="hint" aria-hidden="true">Moving to {markClock(drag.to)}</p>}
      <form class="mk-add" onSubmit={add} noValidate>
        <div class="field studio-field"><label for="mk-at">Add a break at</label>
          <div class="input-group"><input class="input" id="mk-at" inputMode="numeric" autoComplete="off" value={typed} aria-describedby={`mk-at-hint${problem ? " mk-at-err" : ""}`} aria-invalid={problem ? "true" : undefined} onInput={(e) => { setTyped(e.currentTarget.value); setProblem(""); }} />
            <button type="submit" class="btn btn--primary">Add the break</button></div>
          <p class="hint" id="mk-at-hint">Minutes and seconds into the programme, such as 12:30, or hours, minutes and seconds, such as 1:05:00.</p>
          {problem && <p class="field-error" id="mk-at-err" role="alert">{problem}</p>}</div>
      </form>
      {info.manual.length > 0 ? (
        <table class="table table--list"><caption class="visually-hidden">Breaks marked by hand in {label}</caption>
          <thead><tr><th scope="col">Break</th><th scope="col">Starts at</th><th scope="col">Change</th></tr></thead>
          <tbody>{info.manual.map((at, i) => (
            <tr key={at} id={rowId(at)}><th scope="row">Break {i + 1}</th>
              <td>{editing?.at === at ? (
                <div class="field"><label for="mk-edit">New time for break {i + 1}</label>
                  <input class="input" id="mk-edit" inputMode="numeric" value={editing.text} aria-invalid={editing.problem ? "true" : undefined} aria-describedby={editing.problem ? "mk-edit-err" : undefined}
                    onInput={(e) => setEditing({ ...editing, text: e.currentTarget.value, problem: "" })} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); saveMove(at); } }} />
                  {editing.problem && <p class="field-error" id="mk-edit-err" role="alert">{editing.problem}</p>}</div>
              ) : <span>{markClock(at)}<span class="visually-hidden">, {markSpoken(at)}</span></span>}</td>
              <td>{editing?.at === at ? (
                <span class="studio-tools"><button type="button" class="btn btn--primary" onClick={() => saveMove(at)}>Save the time</button>
                  <button type="button" class="btn" onClick={() => { setEditing(null); focusSoon(`#${rowId(at)} .mk-move`); }}>Cancel</button></span>
              ) : (
                <span class="studio-tools"><button type="button" class="btn btn--quiet mk-move" aria-label={`Move break ${i + 1} at ${markClock(at)}`} onClick={() => { setEditing({ at, text: markClock(at), problem: "" }); focusSoon("#mk-edit"); }}>Move</button>
                  <button type="button" class="btn btn--quiet" aria-label={`Remove break ${i + 1} at ${markClock(at)}`} onClick={() => remove(at, i)}>Remove</button></span>
              )}</td></tr>))}</tbody></table>
      ) : info.auto.length > 0 && (
        <p>Automatic places: {info.auto.map(markClock).join(", ")}.</p>
      )}
      {error && <p class="field-error" role="alert">{error}</p>}
      <p class="studio-tools">
        {info.manual.length > 0 && <button type="button" class="btn" onClick={() => change({ what: "clear" }, "#mk-at")}>Use the automatic places</button>}
        <button type="button" class="btn" onClick={onClose}>Close</button>
      </p>
    </section>
  );
}
