import { useCallback, useEffect, useState } from "preact/hooks";
import * as api from "./api.js";
import { Confirm } from "./common.jsx";
import { PlainRow } from "./parts.jsx";
import { KIND_TONE, TIMELINE_KIND, legend, previewSummary, secondsWords, shares } from "./schedule-logic.js";

const focusSoon = (sel) => requestAnimationFrame(() => document.querySelector(sel)?.focus());
const choices = (map) => Object.entries(map).map(([value, label]) => ({ value, label }));
const gridName = (g) => (g.which === "inside" ? "Breaks inside programmes" : g.name);
const itemName = (it) => (it.fit ? `${it.name}, fill the time exactly` : it.counts && it.times > 1 ? `${it.name}, ${it.times} times` : it.name);
const TIMES = ["1", "2", "3", "4", "5", "6"];

// The proportional bar of one break and its numbered text legend. The bar is for looking at; the list says all of it.
export function Timeline({ col }) {
  const p = col.preview;
  const total = p.gap || p.budget;
  const w = shares(p.pieces, total);
  return (
    <div class="break-preview">
      <p id={`pv-${col.key}`}>{previewSummary(col)}</p>
      <div class="break-timeline" aria-hidden="true">
        {p.pieces.map((x, i) => <span key={i} class="break-timeline__segment" data-kind={TIMELINE_KIND[x.elastic ? 6 : KIND_TONE[x.kind] || 3]} style={{ width: `${w[i]}%` }}><span class="break-timeline__num">{i + 1}</span></span>)}
      </div>
      {p.pieces.length ? <ol class="break-timeline__legend" aria-labelledby={`pv-${col.key}`}>{legend(p.pieces).map((t) => <li key={t}>{t.replace(/^\d+\.\s/, "")}</li>)}</ol> : <p>Nothing plays in this break.</p>}
    </div>
  );
}

// Where and how many breaks go inside programmes, and the break lengths, then the two grids.
export function BreaksEditor({ cid, say, fail }) {
  const [data, setData] = useState(null);
  const [held, setHeld] = useState(null); // { which, col, index, name }
  const load = useCallback(() => api.get(`breaks/${cid}`).then((d) => { setData(d); return d; }).catch((e) => fail(e.message)), [cid]);
  useEffect(() => { setData(null); load(); }, [load]);
  if (!data) return <p>Loading the breaks.</p>;

  async function timing(key, label, value) {
    try { await api.op({ op: "channel", id: cid, key, value }); await load(); say(`${label}: saved`); fail(""); } catch (e) { fail(e.message); }
  }
  async function act(which, op, words, after) {
    try {
      await api.op({ op: "breakgrid", args: { cid, grid: which, op } });
      setHeld(null);
      await load();
      say(words); fail("");
      if (after) after();
    } catch (e) { fail(e.message); say(""); }
  }
  const cancel = () => {
    if (!held) return;
    say(`Cancelled. ${held.name} stays where it was.`);
    focusSoon(`#grab-${held.which}-${held.col}-${held.index}`);
    setHeld(null);
  };
  const t = data.timing;
  return (
    <div onKeyDown={(e) => { if (e.key === "Escape" && held) { e.preventDefault(); cancel(); } }}>
      <section class="studio-block" aria-labelledby="bk-timing-h">
        <h3 id="bk-timing-h">When breaks happen</h3>
        <PlainRow id="t-break_seconds" label="Break between programmes" value={t.break_seconds} choices={choices(t.break_choices)} hint="The longest a break between programmes lasts. Each column of the grid can set its own length." onChange={(v) => timing("break_seconds", "Break between programmes", v)} />
        <PlainRow id="t-mid_break_seconds" label="Breaks inside programmes" value={t.mid_break_seconds} choices={choices(t.mid_choices)} hint="The longest a break inside a programme lasts. Off plays programmes without a break." onChange={(v) => timing("mid_break_seconds", "Breaks inside programmes", v)} />
        <PlainRow id="t-place_how" label="Where breaks inside programmes go" value={data.place.how} choices={choices(data.place.how_choices)} hint="At silence listens for quiet moments. At set times spaces them evenly. At the end of a scene finds a cut." onChange={(v) => timing("place_how", "Where breaks go", v)} />
        <PlainRow id="t-breaks_per_30" label="Breaks in each 30 minutes" value={data.place.per_30} choices={choices(data.place.per_30_choices)} hint="Automatic gives each programme the number its length suggests." onChange={(v) => timing("breaks_per_30", "Breaks in each 30 minutes", v)} />
        <PlainRow id="t-breaks_per_film" label="Breaks in a film" value={data.place.per_film} choices={choices(data.place.per_film_choices)} hint="Automatic gives a film 1, 2 or 3 breaks by its length." onChange={(v) => timing("breaks_per_film", "Breaks in a film", v)} />
      </section>
      {data.grids.map((g) => <GridEditor key={g.which} g={g} data={data} held={held} setHeld={setHeld} act={act} say={say} cancel={cancel} />)}
    </div>
  );
}

function GridEditor({ g, data, held, setHeld, act, say, cancel }) {
  const [target, setTarget] = useState("0");
  const [drag, setDrag] = useState(null);
  const [over, setOver] = useState(-1);
  const [ask, setAsk] = useState(false);
  const name = gridName(g);
  const mine = held && held.which === g.which ? held : null;
  const cols = g.columns.map((c, i) => ({ ...c, key: `${g.which}-${i}`, name: c.name || `Column ${i + 1}` }));
  const op = (o, words, after) => act(g.which, o, words, after);
  const kindName = (k) => data.kinds.find((x) => x.kind === k)?.name || k;
  const target0 = Math.min(Number(target), cols.length - 1);
  const put = (toCol, toPos) => {
    if (!mine) return;
    const same = mine.col === toCol && toPos > mine.index ? toPos - 1 : toPos;
    return op({ op: "move", column: mine.col, index: mine.index, to_column: toCol, to_position: same }, `Moved ${mine.name} to ${cols[toCol].name}`, () => focusSoon(`#grab-${g.which}-${toCol}-${Math.min(same, cols[toCol].items.length)}`));
  };
  return (
    <section class="studio-block break-grid" aria-labelledby={`bg-${g.which}-h`}>
      <h3 id={`bg-${g.which}-h`}>{name}</h3>
      <div class="studio-row">
        <div class="field studio-field"><label for={`bg-${g.which}-mode`}>How the columns are used</label>
          <select class="select" id={`bg-${g.which}-mode`} aria-label={`How the columns are used in ${name}`} value={g.mode} aria-describedby={`bg-${g.which}-mode-hint`} onChange={(e) => op({ op: "mode", mode: e.currentTarget.value }, `${name}: columns used by ${data.modes.find((m) => m.mode === e.currentTarget.value).name.toLowerCase()}`)}>
            {data.modes.map((m) => <option key={m.mode} value={m.mode}>{m.name}</option>)}</select>
          <p class="hint" id={`bg-${g.which}-mode-hint`}>{data.modes.find((m) => m.mode === g.mode)?.help}</p></div>
        {!g.fixed_count && (
          <div class="field studio-field"><label for={`bg-${g.which}-count`}>Columns</label>
            <select class="select" id={`bg-${g.which}-count`} aria-label={`Columns in ${name}`} value={String(g.count)} onChange={(e) => op({ op: "count", count: e.currentTarget.value }, `${name}: ${e.currentTarget.value} column${e.currentTarget.value === "1" ? "" : "s"}`)}>
              {Array.from({ length: data.most_columns }, (_, i) => <option key={i} value={String(i + 1)}>{i + 1}</option>)}</select></div>)}
      </div>
      {g.saved && (
        <div class="studio-block">
          <p><button type="button" class="btn" id={`bg-${g.which}-reset`} onClick={() => setAsk(true)}>Use the standard {name.toLowerCase()} again</button></p>
          {ask && <Confirm id={`bg-${g.which}-sure`} words={`Use the standard ${name.toLowerCase()} again? The columns you made are replaced by the order the channel has always played. This cannot be undone.`} yes="Use the standard grid" no="Keep my columns"
            onYes={() => { setAsk(false); op({ op: "reset" }, `${name}: back to the standard grid`, () => focusSoon(`#bg-${g.which}-mode`)); }} onNo={() => { setAsk(false); focusSoon(`#bg-${g.which}-reset`); }} />}
        </div>)}
      {g.unused_items > 0 && <p class="hint">{g.unused_items} item{g.unused_items === 1 ? " is" : "s are"} kept in columns this mode does not use. They come back if you change the mode.</p>}
      <div class="break-layout">
        <div class="break-palette">
          <h4>Add to a column</h4>
          <div class="field studio-field"><label for={`bg-${g.which}-target`}>Add to</label>
            <select class="select" id={`bg-${g.which}-target`} aria-label={`Add to, in ${name}`} value={String(target0)} onChange={(e) => setTarget(e.currentTarget.value)}>{cols.map((c, i) => <option key={c.key} value={String(i)}>{c.name}</option>)}</select></div>
          <ul>{data.kinds.map((k) => (
            <li key={k.kind}><button type="button" class="btn btn--quiet" aria-label={`Add ${k.name} to ${cols[target0].name} of ${name}`} aria-describedby={`bg-${g.which}-${k.kind}-about`}
              onClick={() => op({ op: "add", kind: k.kind, column: target0 }, `Added ${k.name} to ${cols[target0].name}`)}>Add {k.name}</button>
              <span class="hint" id={`bg-${g.which}-${k.kind}-about`}>{k.about}</span></li>))}</ul>
        </div>
        <div class="break-columns">
          {cols.map((c, ci) => (
            <div key={c.key} class={`break-col${over === ci ? " is-over" : ""}`} role="group" aria-labelledby={`col-${c.key}-h`}
              onDragOver={(e) => { if (drag) { e.preventDefault(); setOver(ci); } }} onDragLeave={() => setOver(-1)}
              onDrop={(e) => { e.preventDefault(); setOver(-1); if (drag) { const d = drag; setDrag(null); op({ op: "move", column: d.col, index: d.index, to_column: ci, to_position: c.items.length }, `Moved ${d.name} to ${c.name}`); } }}>
              <h4 id={`col-${c.key}-h`} tabIndex={-1}>{c.name}</h4>
              <div class="field studio-field"><label for={`len-${c.key}`}>Break length</label>
                <select class="select" id={`len-${c.key}`} aria-label={`Break length for ${c.name} of ${name}`} value={String(c.length)} onChange={(e) => op({ op: "length", column: ci, seconds: e.currentTarget.value }, `${c.name}: break length ${data.lengths.find((l) => String(l.seconds) === e.currentTarget.value)?.name.toLowerCase()}`)}>
                  {data.lengths.map((l) => <option key={l.seconds} value={String(l.seconds)}>{l.name}</option>)}</select></div>
              {c.warning && <p class="break-col__warning" role="alert">{c.warning}</p>}
              {c.items.length === 0 ? <p class="hint">Empty. Add something from the list, or drop an item here.</p> : (
                <ol aria-label={`${c.name} of ${name}`}>
                  {c.items.map((it, i) => {
                    const nm = itemName(it);
                    const isHeld = mine && mine.col === ci && mine.index === i;
                    const id = `${g.which}-${ci}-${i}`;
                    return (
                      <li key={`${i}-${it.kind}`} class={`break-item${isHeld ? " is-held" : ""}`} draggable onDragStart={() => setDrag({ col: ci, index: i, name: nm })} onDragEnd={() => { setDrag(null); setOver(-1); }}>
                        <div class="break-item__head">
                          {mine && !isHeld && <button type="button" class="btn btn--quiet" aria-label={`Place ${mine.name} before ${nm}, item ${i + 1} in ${c.name}, ${name}`} onClick={() => put(ci, i)}>Place before</button>}
                          <button type="button" class="btn break-item__grab" id={`grab-${id}`} aria-pressed={isHeld ? "true" : "false"} aria-label={`${nm}, item ${i + 1} in ${c.name}, ${name}${isHeld ? ", picked up" : ""}`}
                            onClick={() => { if (isHeld) cancel(); else { setHeld({ which: g.which, col: ci, index: i, name: nm }); say(`Picked up ${nm} from ${c.name}. Choose a place and press Enter, or Escape to cancel.`); focusSoon(`#place-end-${c.key}`); } }}>{nm}</button>
                        </div>
                        <details class="break-more">
                          <summary aria-label={`More for ${nm}, item ${i + 1} in ${c.name}, ${name}`}>More</summary>
                          <div class="break-more__acts">
                            {it.counts && (
                              <select class="select" aria-label={`Times for ${nm}, item ${i + 1} in ${c.name}, ${name}`} value={it.fit ? "fit" : String(it.times)} onChange={(e) => op({ op: "times", column: ci, index: i, times: e.currentTarget.value }, `${it.name}: ${e.currentTarget.value === "fit" ? "fills the time exactly" : `${e.currentTarget.value} time${e.currentTarget.value === "1" ? "" : "s"}`}`)}>
                                {TIMES.map((x) => <option key={x} value={x}>{x} time{x === "1" ? "" : "s"}</option>)}
                                {it.kind === "adverts" && <option value="fit">Fill the time exactly</option>}</select>)}
                            <button type="button" class="btn btn--quiet" disabled={i === 0} aria-label={`Move earlier: ${nm}, item ${i + 1} in ${c.name}, ${name}`} onClick={() => op({ op: "move", column: ci, index: i, to_column: ci, to_position: i - 1 }, `Moved ${nm} earlier`, () => focusSoon(`#grab-${g.which}-${ci}-${i - 1}`))}>Move earlier</button>
                            <button type="button" class="btn btn--quiet" disabled={i === c.items.length - 1} aria-label={`Move later: ${nm}, item ${i + 1} in ${c.name}, ${name}`} onClick={() => op({ op: "move", column: ci, index: i, to_column: ci, to_position: i + 1 }, `Moved ${nm} later`, () => focusSoon(`#grab-${g.which}-${ci}-${i + 1}`))}>Move later</button>
                            <button type="button" class="btn btn--quiet" aria-label={`Remove: ${nm}, item ${i + 1} in ${c.name}, ${name}`} onClick={() => op({ op: "remove", column: ci, index: i }, `Removed ${nm} from ${c.name}`, () => focusSoon(c.items.length > 1 ? `#grab-${g.which}-${ci}-${Math.min(i, c.items.length - 2)}` : `#col-${c.key}-h`))}>Remove</button>
                          </div>
                        </details>
                      </li>);
                  })}
                </ol>)}
              {mine && <button type="button" class="btn" id={`place-end-${c.key}`} aria-label={`Place ${mine.name} at the end of ${c.name} of ${name}`} onClick={() => put(ci, c.items.length)}>Place here</button>}
            </div>))}
        </div>
      </div>
      <h4>Preview of {name.toLowerCase()}</h4>
      <p class="hint">Worked out with the rules the channel streams by, on sample clips of the length of your shortest clips. A break of {secondsWords(g.gap)} is used for the picture.</p>
      <div class="break-previews">{cols.map((c) => <Timeline key={c.key} col={c} />)}</div>
    </section>
  );
}
