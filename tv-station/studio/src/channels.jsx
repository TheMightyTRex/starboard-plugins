// Managing channels (DASH-772): the list of channels with their order, numbers and On air switch, Add a channel, a channel's Basics (name,
// number, on air, colour, its own logo, remove) and What it shows (its sources, and the library picker). Every change is one operation of
// the studio's JSON API and is saved at once.
import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { Dialog, Grip, Heading, Moves, SlideOut, Trash, focusSoon, movedIds, useDragSort } from "./common.jsx";
import { FILTER_FROM, KIND_ICON, countWords, endWords, filterChannels, moveWords, nameProblem, numberProblem, numbersFor, pickerCount, ruleProblem, rulesLine, sourceLabel, sourcesLine, sourcesWords, tickedWords } from "./channels-logic.js";

let flash = ""; // a plain notice carried to the list after a channel is removed

const KindIcon = ({ kind }) => {
  const d = { tv: "M3 7h18v12H3zM8 3l4 4 4-4", film: "M4 4h16v16H4zM4 9h16M4 15h16M9 4v16M15 4v16", library: "M4 5h4v14H4zM10 5h4v14h-4zM17 6l3 13", list: "M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1", tags: "M3 12 12 3h9v9l-9 9zM16 8h1", calendar: "M4 6h16v14H4zM4 11h16M8 3v4M16 3v4" }[KIND_ICON[kind] || "tv"];
  return <svg class="i" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d={d} /></svg>;
};

// ------------------------------------------------------------------------------------------------ the list
export function ChannelsHome({ model, refresh, say, fail }) {
  const first = model.first_number || 1;
  const [order, setOrder] = useState(() => model.channels.map((c) => c.id));
  const [status, setStatus] = useState("Order is saved as soon as you move a channel.");
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("all");
  const [adding, setAdding] = useState(false);
  const [note, setNote] = useState(flash);
  const list = useRef(null);
  const wasKey = useRef("");
  useEffect(() => { flash = ""; }, []);
  useEffect(() => { setOrder(model.channels.map((c) => c.id)); }, [model.channels.map((c) => `${c.id}${c.on}${c.number_set}`).join(",")]);
  const byId = Object.fromEntries(model.channels.map((c) => [c.id, c]));
  const rows = numbersFor(order.map((id) => byId[id]).filter(Boolean), first);
  const filtering = model.channels.length >= FILTER_FROM;
  const shown = filtering ? filterChannels(rows, q, kind) : rows;
  const locked = shown.length !== rows.length;
  const on = rows.filter((c) => c.on).length;

  const commit = useCallback(async (ids, words) => {
    try {
      await api.op({ op: "channel_order", order: ids });
      await refresh();
      fail("");
    } catch (e) {
      fail(e.message);
      setOrder(model.channels.map((c) => c.id));
    }
  }, [model]);
  const place = (id, to, final) => {
    const ids = movedIds(order, id, to);
    setOrder(ids);
    return ids;
  };
  const finish = (id, ids) => {
    const r = numbersFor(ids.map((i) => byId[i]), first);
    const c = r.find((x) => x.id === id);
    const w = moveWords(c.name, ids.indexOf(id) + 1, ids.length, c.number, Boolean(c.number_set));
    setStatus(w); say(w);
    commit(ids);
  };
  const press = (id, dir) => {
    const i = order.indexOf(id);
    const to = dir === "up" ? i - 1 : i + 1;
    const name = byId[id].name;
    if (to < 0 || to >= order.length) { const w = endWords(name, dir); setStatus(w); say(w); return; }
    const ids = place(id, to);
    wasKey.current = `${id}:${dir}`;
    finish(id, ids);
  };
  useEffect(() => {
    if (wasKey.current) { const [id, dir] = wasKey.current.split(":"); wasKey.current = ""; focusSoon(`[data-value="${id}"] [data-move="${dir}"]`); }
  });
  useDragSort(list, (id, to) => place(id, to), (id) => finish(id, order));

  async function setOn(c, value) {
    try {
      const r = await api.op({ op: "channel_set", id: c.id, key: "on", value });
      await refresh();
      setStatus(r.said); say(r.said);
      fail("");
    } catch (e) { fail(e.message); }
  }

  return (
    <div>
      <Heading>Networks and channels</Heading>
      {note && <div class="notice" data-tone="success" role="status"><div class="notice__body"><span class="notice__title">{note}</span></div></div>}
      <p>Add channels, put them in order and turn them on or off here. Open a channel to change what it shows, its look, its programmes and its breaks.{model.network_tier_shown ? "" : " Every channel follows the station's defaults in Station settings until you add a network."}</p>
      {model.network_tier_shown && (
        <section aria-labelledby="home-networks"><h2 id="home-networks" class="studio-h2">Networks</h2>
          <ul>{model.networks.map((n) => <li key={n.id}><a href={`#/network/${n.id}/branding`}>{n.name}</a></li>)}</ul>
        </section>
      )}
      {rows.length === 0 ? (
        <div class="empty"><h3>No channels yet</h3>
          <p>A channel is a stream of programmes that shows in Jellyfin's Live TV. Add your first one, then choose what it shows from your library.</p>
          <p class="studio-tools"><button type="button" class="btn btn--primary" id="add-open" onClick={() => setAdding(true)}>Add a channel</button>
            <a class="btn" id="make-open" href="#/make">Make a channel for me</a></p>
          <p class="hint">Make a channel for me builds a whole channel from your library in a few steps, such as a 24/7 shuffle of one series or a channel of one decade.</p></div>
      ) : (
        <section class="studio-block" aria-labelledby="home-channels"><h2 id="home-channels" class="studio-h2">Channels</h2>
          <p class="studio-tools"><button type="button" class="btn btn--primary" id="add-open" onClick={() => setAdding(true)}>Add a channel</button>
            <a class="btn" id="make-open" href="#/make">Make a channel for me</a></p>
          {filtering && (
            <div class="studio-row" id="ch-filter">
              <div class="field studio-field"><label for="ch-q">Search channels</label><input class="input" id="ch-q" type="search" autoComplete="off" value={q} onInput={(e) => setQ(e.currentTarget.value)} /></div>
              <div class="field studio-field"><span class="studio-label" id="ch-show-l">Show</span>
                <div class="filter-chips" role="group" aria-labelledby="ch-show-l">
                  {[["all", "All"], ["on", "On air"], ["off", "Off air"]].map(([k, l]) => (
                    <button type="button" key={k} class="filter-chip" aria-pressed={kind === k ? "true" : "false"} onClick={() => setKind(k)}>{l}</button>
                  ))}
                </div></div>
            </div>
          )}
          <p class="studio-pick" role="status">{locked ? `${shown.length} of ${rows.length} channels shown.` : countWords(rows.length, on)}</p>
          <p class="studio-pick" id="ch-status">{status}</p>
          <p class="hint" id="ch-hint">Use Move up and Move down on any row, or drag its handle. A channel without a number of its own takes its number from its place, starting at {first}. Setting a number keeps it where it is.</p>
          <ol class="sortable" id="ch-list" ref={list} data-locked={locked ? "1" : undefined} aria-label="Channels in order" aria-describedby="ch-hint">
            {shown.map((c) => (
              <li key={c.id} class={`sortable__row${c.on ? "" : " sortable__row--off"}`} data-value={c.id}>
                <span class="sortable__handle" aria-hidden="true"><Grip /></span>
                <span class="sortable__label"><strong class="ch-num">{c.number}</strong> <a class="studio-link" href={`#/channel/${c.id}/basics`}>{c.name}</a>
                  <span class="visually-hidden">, {sourcesWords(c.sources)}{c.on ? "" : ", off air"}</span></span>
                <span class="sortable__meta ch-meta"><span aria-hidden="true">{sourcesWords(c.sources)}</span>
                  <label class="switch"><span class="visually-hidden">{c.name}: </span><span>On air</span>
                    <input type="checkbox" role="switch" checked={c.on} onChange={(e) => setOn(c, e.currentTarget.checked)} /></label></span>
                <Moves name={c.name} disabled={locked} onUp={() => press(c.id, "up")} onDown={() => press(c.id, "down")} />
              </li>
            ))}
          </ol>
          {locked && <p class="hint">Clear the search and the filter to change the order.</p>}
        </section>
      )}
      {adding && <AddChannel channels={rows} onClose={() => { setAdding(false); focusSoon("#add-open"); }} refresh={refresh} />}
    </div>
  );
}

function AddChannel({ channels, onClose, refresh }) {
  const [name, setName] = useState("");
  const [num, setNum] = useState("");
  const [bad, setBad] = useState({ name: "", num: "" });
  const nameEl = useRef(null);
  useEffect(() => { requestAnimationFrame(() => nameEl.current?.focus()); }, []);
  async function submit(e) {
    e.preventDefault();
    const p = { name: nameProblem(name), num: numberProblem(num, channels, "") };
    setBad(p);
    if (p.name) return document.getElementById("add-name")?.focus();
    if (p.num) return document.getElementById("add-num")?.focus();
    try {
      const r = await api.op({ op: "channel_add", name, number: num });
      await refresh();
      location.hash = `#/channel/${r.id}/shows`;
    } catch (err) {
      setBad({ name: "", num: err.message });
      document.getElementById("add-num")?.focus();
    }
  }
  return (
    <Dialog id="add-dialog" title="Add a channel" onClose={onClose} form={{ id: "add-form", onSubmit: submit }}
      foot={<><button type="submit" form="add-form" class="btn btn--primary" id="add-go">Add channel</button><button type="button" class="btn btn--quiet" onClick={onClose}>Cancel</button></>}>
      <p>A channel is a stream of programmes that shows in Jellyfin's Live TV. You choose what it shows next.</p>
      <div class="field"><label for="add-name">Channel name</label><p class="hint" id="add-name-h">Up to 40 characters.</p>
        <input class="input" id="add-name" ref={nameEl} maxLength={40} autoComplete="off" value={name} aria-invalid={bad.name ? "true" : undefined} aria-describedby={`add-name-h${bad.name ? " add-name-e" : ""}`} onInput={(e) => { setName(e.currentTarget.value); setBad({ ...bad, name: "" }); }} />
        {bad.name && <p class="field-error" id="add-name-e" role="alert">{bad.name}</p>}</div>
      <div class="field"><label for="add-num">Channel number (optional)</label><p class="hint" id="add-num-h">A whole number from 1 to 9999. Leave it empty to number the channel by its place in the list.</p>
        <input class="input input--narrow" id="add-num" inputMode="numeric" autoComplete="off" value={num} aria-invalid={bad.num ? "true" : undefined} aria-describedby={`add-num-h${bad.num ? " add-num-e" : ""}`} onInput={(e) => { setNum(e.currentTarget.value); setBad({ ...bad, num: "" }); }} />
        {bad.num && <p class="field-error" id="add-num-e" role="alert">{bad.num}</p>}</div>
    </Dialog>
  );
}

// ------------------------------------------------------------------------------------------------ Basics
export function Basics({ detail, model, refresh, loadModel, say, fail }) {
  const b = detail.basics;
  const id = detail.id;
  const [name, setName] = useState(detail.name);
  const [num, setNum] = useState(b.number_set ? String(b.number_set) : "");
  const [bad, setBad] = useState({ name: "", num: "", logo: "" });
  const [removing, setRemoving] = useState(false);
  const [logo, setLogo] = useState({ file: null, busy: false, v: 0 });
  useEffect(() => { setName(detail.name); setNum(b.number_set ? String(b.number_set) : ""); }, [id, detail.name, b.number_set]);
  const others = model.channels;

  async function save(key, value, words, onErr) {
    try {
      const r = await api.op({ op: "channel_set", id, key, value });
      await refresh();
      say(r.said || words);
      fail("");
      return true;
    } catch (e) { onErr ? onErr(e.message) : fail(e.message); return false; }
  }
  const saveName = () => {
    const p = nameProblem(name);
    setBad({ ...bad, name: p });
    if (!p && name.trim() !== detail.name) save("name", name.trim(), "Name: saved", (m) => setBad((x) => ({ ...x, name: m })));
  };
  const saveNum = () => {
    const p = numberProblem(num, others, id);
    setBad({ ...bad, num: p });
    if (!p && String(b.number_set || "") !== num.trim()) save("number", num.trim(), "Number: saved", (m) => setBad((x) => ({ ...x, num: m })));
  };
  async function sendLogo() {
    if (!logo.file) return;
    setLogo({ ...logo, busy: true });
    try {
      const r = await api.upload("logo", { channel: id }, logo.file);
      await refresh();
      setLogo({ file: null, busy: false, v: logo.v + 1 });
      setBad({ ...bad, logo: "" });
      say(r.said); fail("");
    } catch (e) {
      setLogo({ ...logo, busy: false });
      setBad({ ...bad, logo: `${logo.file.name} was not saved. ${e.message}` });
    }
  }
  async function dropLogo() {
    try { const r = await api.op({ op: "logo_remove", id }); await refresh(); setLogo({ ...logo, v: logo.v + 1 }); say(r.said); focusSoon("#b-file"); } catch (e) { fail(e.message); }
  }
  async function remove() {
    try {
      await api.op({ op: "channel_remove", id });
      flash = `${detail.name} was removed. The channels after it moved up one place.`;
      location.hash = "#/";
      loadModel();
    } catch (e) { setRemoving(false); fail(e.message); }
  }
  return (
    <div>
      <div class="field studio-field"><label for="b-name">Name</label><p class="hint" id="b-name-h">Up to 40 characters. It shows in Jellyfin's Live TV and on the channel's cards.</p>
        <input class="input" id="b-name" maxLength={40} value={name} aria-invalid={bad.name ? "true" : undefined} aria-describedby={`b-name-h${bad.name ? " b-name-e" : ""}`}
          onInput={(e) => { setName(e.currentTarget.value); setBad({ ...bad, name: "" }); }} onBlur={saveName} onKeyDown={(e) => e.key === "Enter" && saveName()} />
        {bad.name && <p class="field-error" id="b-name-e" role="alert">{bad.name}</p>}</div>
      <div class="field studio-field"><label for="b-num">Number</label><p class="hint" id="b-num-h">A whole number from 1 to 9999. Leave it empty to number the channel by its place in the list: it is {b.number_set ? "set by you now" : `${b.number} now`}.</p>
        <input class="input input--narrow" id="b-num" inputMode="numeric" value={num} aria-invalid={bad.num ? "true" : undefined} aria-describedby={`b-num-h${bad.num ? " b-num-e" : ""}`}
          onInput={(e) => { setNum(e.currentTarget.value); setBad({ ...bad, num: "" }); }} onBlur={saveNum} onKeyDown={(e) => e.key === "Enter" && saveNum()} />
        {bad.num && <p class="field-error" id="b-num-e" role="alert">{bad.num}</p>}</div>
      <label class="switch"><span class="check__text"><strong>On air</strong><span class="check__hint">On puts the channel in Jellyfin's Live TV. Off keeps everything and takes it out of the guide.</span></span>
        <input type="checkbox" role="switch" id="b-on" checked={b.on} onChange={(e) => save("on", e.currentTarget.checked, "")} /></label>

      <fieldset class="field-group"><legend>Colour</legend>
        <p class="hint">Used on the channel's cards, its made logo and its plain coming-up trailers. Every colour has its name, so colour is never the only sign.</p>
        <div class="colour-choices" id="b-colours">
          {b.colours.map((c) => (
            <label class="radio" key={c.value}><input type="radio" name="colour" value={c.value} checked={b.colour === c.value} onChange={() => save("colour", c.value, "")} />
              <span><span class="pack-swatch" aria-hidden="true" style={{ background: `#${c.value.replace(/^0x/, "")}` }} /> {c.label}</span></label>
          ))}
        </div></fieldset>

      <section class="studio-block" aria-labelledby="b-logo-h"><h2 class="studio-h2" id="b-logo-h">The channel's own logo</h2>
        <p class="hint" id="b-logo-hint">A PNG with a clear background, up to 2 MB. Without one, the channel uses its pack's logo.</p>
        {b.own_logo ? (
          <div>
            <div class="checker studio-logo-tile"><div class="logo-tile"><img alt={`The logo of ${detail.name}`} src={`${api.rootUrl()}/studio/api/logo/${id}?v=${logo.v}`} /></div></div>
            <p id="b-logo-now">In use: the channel's own logo.</p>
          </div>
        ) : <p id="b-logo-none">No logo of its own. The channel uses the logo from its pack.</p>}
        {bad.logo && <div class="notice" data-tone="danger" role="alert"><div class="notice__body"><span class="notice__title">The logo was not saved</span><p>{bad.logo}</p></div></div>}
        <div class="field"><label for="b-file">{b.own_logo ? "Choose another logo" : "Choose a logo"}</label>
          <div class="file-field"><span class="btn file-field__button">Choose a file<input type="file" id="b-file" accept=".png" aria-describedby="b-logo-hint b-file-name" onChange={(e) => setLogo({ ...logo, file: e.currentTarget.files[0] || null })} /></span>
            <span class={`file-field__name${logo.file ? " is-chosen" : ""}`} id="b-file-name">{logo.file ? `${logo.file.name}, ${Math.max(1, Math.round(logo.file.size / 1024))} KB` : "No file chosen"}</span></div></div>
        <p class="studio-tools"><button type="button" class="btn btn--primary" disabled={!logo.file || logo.busy} onClick={sendLogo}>Upload and use this logo</button>
          {b.own_logo && <button type="button" class="btn" onClick={dropLogo}>Remove the channel's own logo</button>}</p>
      </section>

      <section class="settings-section settings-section--danger studio-block" aria-labelledby="b-rm-h"><h2 class="studio-h2" id="b-rm-h">Remove this channel</h2>
        <p>Removing takes it out of Jellyfin's Live TV and deletes its list of what it shows, its set times, its breaks, logo and colour. To keep it for later, turn it off with the On air switch at the top of this page.</p>
        <p><button type="button" class="btn btn--danger" id="b-rm" onClick={() => setRemoving(true)}>Remove {detail.name}</button></p></section>
      {removing && (
        <Dialog id="remove-dialog" title={`Remove ${detail.name}?`} onClose={() => { setRemoving(false); focusSoon("#b-rm"); }}
          foot={<><button type="button" class="btn btn--danger btn--primary" id="remove-go" onClick={remove}>Remove {detail.name}</button><button type="button" class="btn btn--quiet" onClick={() => { setRemoving(false); focusSoon("#b-rm"); }}>Keep it</button></>}>
          <p>This takes the channel out of Jellyfin's Live TV and deletes its list of what it shows, its set times, its breaks and its own logo and colour. Your library, your packs and your other channels are not changed. It cannot be undone.</p>
          <p>To keep it for later, turn it off instead. An off channel keeps everything and stays out of the guide.</p>
        </Dialog>
      )}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ What it shows
export function Shows({ detail, refresh, say, fail }) {
  const id = detail.id;
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("Order and removals are saved as soon as you make them.");
  const [note, setNote] = useState(null); // {title, text, undo}
  const [picker, setPicker] = useState(false);
  const list = useRef(null);
  const want = useRef("");
  const load = useCallback(() => api.get(`sources/${id}`).then((r) => setData({ ...r, sources: r.sources.map((s, i) => ({ ...s, i0: i })) })).catch((e) => fail(e.message)), [id]);
  useEffect(() => { setData(null); const made = takeMadeNote(); setNote(made ? { title: made, text: "This is what it shows. Line-up and timing has its order and timing, and Breaks its breaks.", undo: null } : null); load(); }, [id]);
  useEffect(() => { if (want.current) { const w = want.current; want.current = ""; focusSoon(w); } });
  if (!data) return <p>Loading what the channel shows.</p>;
  const items = data.sources.map((s) => ({ ...s, key: `${s.kind}:${s.id}`, index: s.i0 }));

  async function order(next) {
    try { await api.op({ op: "source_order", id, order: next.map((s) => s.index) }); await load(); await refresh(); fail(""); } catch (e) { fail(e.message); load(); }
  }
  const place = (key, to) => setData({ ...data, sources: movedIds(items.map((s) => s.key), key, to).map((k) => items.find((s) => s.key === k)) });
  const finish = (key) => {
    const i = items.findIndex((s) => s.key === key);
    const w = `${sourceLabel(items[i])} is now number ${i + 1} of ${items.length}. Saved.`;
    setStatus(w); say(w);
    order(items);
  };
  const press = (s, dir) => {
    const at = items.findIndex((x) => x.key === s.key);
    const to = dir === "up" ? at - 1 : at + 1;
    if (to < 0 || to >= items.length) { const w = dir === "up" ? `${sourceLabel(s)} is already first.` : `${sourceLabel(s)} is already last.`; setStatus(w); say(w); return; }
    const ids = movedIds(items.map((x) => x.key), s.key, to);
    const next = ids.map((k) => items.find((x) => x.key === k));
    setData({ ...data, sources: next });
    want.current = `[data-value="${CSS.escape(s.key)}"] [data-move="${dir}"]`;
    const w = `${sourceLabel(s)} is now number ${to + 1} of ${items.length}. Saved.`;
    setStatus(w); say(w);
    order(next);
  };
  useDragSort(list, (key, to) => place(key, to), (key) => finish(key));
  async function remove(s) {
    try {
      await api.op({ op: "source_remove", id, index: s.index });
      await load(); await refresh();
      setNote({ title: `Removed ${sourceLabel(s)}`, text: "It no longer plays on this channel.", undo: s });
      const w = `${sourceLabel(s)} removed. Saved.`;
      setStatus(w); say(w);
      want.current = `[data-move="up"], #pk-open`;
      fail("");
    } catch (e) { fail(e.message); }
  }
  async function undo() {
    const s = note.undo;
    try {
      await api.op({ op: "source_add", id, restore: { kind: s.kind, id: s.id, name: s.name, index: s.index } });
      await load(); await refresh();
      setNote({ title: `Put back ${sourceLabel(s)}`, text: "", undo: null });
      say(`${sourceLabel(s)} put back. Saved.`);
      focusSoon("#pk-open");
    } catch (e) { fail(e.message); }
  }
  const added = async (words) => { setPicker(false); await load(); await refresh(); setNote({ title: words, text: "", undo: null }); setStatus(`${words}. Saved.`); say(`${words}. Saved.`); focusSoon("#pk-open"); };

  return (
    <div>
      {note && (
        <div class="notice" data-tone="success" role="status"><div class="notice__body"><span class="notice__title">{note.title}</span>{note.text && <p>{note.text}</p>}
          {note.undo && <p><button type="button" class="btn" id="sh-undo" onClick={undo}>Undo</button></p>}</div></div>
      )}
      <p>The channel plays everything on this list: series, films, collections, playlists, genres and decades. Put them in the order you want them considered. How the channel plays them (in order or shuffled, and how many episodes in a row) is in Line-up and timing.</p>
      {items.length === 0 ? (
        <div class="empty"><h3>Nothing shown yet</h3><p>Until you add something, this channel has nothing to play. Choose series, films and more from your library.</p>
          <button type="button" class="btn btn--primary" id="pk-open" onClick={() => setPicker(true)}>Choose from your library</button></div>
      ) : (
        <div>
          <p class="studio-tools"><button type="button" class="btn btn--primary" id="pk-open" onClick={() => setPicker(true)}>Choose from your library</button></p>
          <p class="studio-pick" role="status">{sourcesLine(items)}</p>
          <p class="studio-pick" id="sh-status">{status}</p>
          <SourceRows list={list} name={detail.name} items={items} press={press} remove={remove} />
        </div>
      )}
      <Rules id={id} name={detail.name} data={data} onChanged={(r) => { setData((d) => ({ ...d, rules: r.rules, match: r.match })); refresh(); }} say={say} fail={fail} />
      {picker && <LibraryPicker detail={detail} data={data} onClose={() => { setPicker(false); focusSoon("#pk-open"); }} onAdded={added} fail={fail} />}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ Rules (DASH-844)
// Rules narrow what a channel shows by what Jellyfin keeps for each film and episode. Each is one operation, saved at once.
export function Rules({ id, name, data, onChanged, say, fail }) {
  const fields = data.rule_fields;
  const [field, setField] = useState(fields[0].value);
  const spec = fields.find((f) => f.value === field) || fields[0];
  const [op, setOp] = useState(spec.ops[0].value);
  const [value, setValue] = useState(spec.kind === "choice" ? spec.choices[0].value : "");
  const [problem, setProblem] = useState("");
  const [status, setStatus] = useState("");
  const rules = data.rules || [];
  const full = rules.length >= data.most_rules;
  const choose = (v) => {
    const f = fields.find((x) => x.value === v);
    setField(v); setOp(f.ops[0].value); setValue(f.kind === "choice" ? f.choices[0].value : ""); setProblem("");
  };
  const done = (r, focus) => { onChanged(r); setStatus(r.said); say(r.said); fail(""); if (focus) focusSoon(focus); };
  async function add(e) {
    e.preventDefault();
    const p = ruleProblem(spec, value);
    setProblem(p);
    if (p) { focusSoon("#rl-value"); return; }
    try {
      const r = await api.op({ op: "rule_add", id, field, compare: op, value });
      if (spec.kind !== "choice") setValue("");
      done(r, "#rl-value");
    } catch (err) { setProblem(err.message); focusSoon("#rl-value"); }
  }
  async function remove(i) {
    try {
      const r = await api.op({ op: "rule_remove", id, index: i });
      const left = r.rules.length;
      done(r, left ? `#rl-rm-${Math.min(i, left - 1)}` : "#rl-field");
    } catch (err) { fail(err.message); }
  }
  async function match(v) {
    try { done(await api.op({ op: "rules_match", id, value: v })); } catch (err) { fail(err.message); }
  }
  const unit = spec.kind === "number" ? ` (${spec.unit})` : "";
  return (
    <section class="studio-block" aria-labelledby="rl-h">
      <h3 id="rl-h">Rules</h3>
      <p>Rules narrow what this channel shows by what Jellyfin keeps for each film and episode, such as its content rating, running time, studio or cast. With nothing ticked in the list, the rules choose from your whole library. A change starts after the programme on now.</p>
      <p class="studio-pick" role="status" id="rl-count">{rulesLine(rules.length, data.match)}</p>
      {rules.length > 0 && (
        <ul class="rows" aria-label={`Rules for ${name}`}>
          {rules.map((r, i) => (
            <li class="row" key={`${r.field}:${r.op}:${r.value}`}>
              <div><span class="row__title">{r.words}</span></div>
              <div class="row__side"><button type="button" class="icon-btn" id={`rl-rm-${i}`} aria-label={`Remove the rule: ${r.words}`} onClick={() => remove(i)}><Trash /></button></div>
            </li>
          ))}
        </ul>
      )}
      {rules.length > 1 && (
        <fieldset class="field-group"><legend>Show programmes that match</legend>
          {[["all", "Every rule"], ["any", "Any rule"]].map(([v, l]) => (
            <label class="radio" key={v}><input type="radio" name="rl-match" value={v} checked={data.match === v} onChange={() => match(v)} /><span>{l}</span></label>
          ))}
        </fieldset>
      )}
      {full ? <p class="hint">This channel has {data.most_rules} rules, the most it can have. Remove one to add another.</p> : (
        <form id="rl-form" onSubmit={add} noValidate aria-labelledby="rl-add-h">
          <h4 id="rl-add-h">Add a rule</h4>
          <div class="studio-row studio-row--end">
            <div class="field studio-field"><label for="rl-field">About</label>
              <select class="select" id="rl-field" value={field} onChange={(e) => choose(e.currentTarget.value)}>{fields.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}</select></div>
            <div class="field studio-field"><label for="rl-op">Compare</label>
              <select class="select" id="rl-op" value={op} onChange={(e) => setOp(e.currentTarget.value)}>{spec.ops.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></div>
            <div class="field studio-field"><label for="rl-value">{spec.label}{unit}</label>
              {spec.kind === "choice" ? (
                <select class="select" id="rl-value" value={value} onChange={(e) => setValue(e.currentTarget.value)}>{spec.choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}</select>
              ) : (
                <input class={`input${spec.kind === "number" ? " input--narrow" : ""}`} id="rl-value" inputMode={spec.kind === "number" ? "numeric" : undefined} autoComplete="off" value={value}
                  aria-invalid={problem ? "true" : undefined} aria-describedby={`rl-hint${problem ? " rl-problem" : ""}`} onInput={(e) => { setValue(e.currentTarget.value); setProblem(""); }} />
              )}</div>
            <div class="field studio-field"><button type="submit" class="btn btn--primary" id="rl-add">Add the rule</button></div>
          </div>
          <p class="hint" id="rl-hint">{spec.hint || (spec.kind === "number" ? `A whole number of ${spec.unit} from ${spec.min} to ${spec.max}.` : "Choose one.")}</p>
          {problem && <p class="field-error" id="rl-problem" role="alert">{problem}</p>}
        </form>
      )}
      <p class="studio-pick" id="rl-status">{status}</p>
    </section>
  );
}

export function SourceRows({ list, name, items, press, remove }) {
  return (
    <ol class="sortable" ref={list} aria-label={`What ${name} shows, in order`}>
      {items.map((s) => (
        <li class="sortable__row" key={s.key} data-value={s.key}>
          <span class="sortable__handle" aria-hidden="true"><Grip /></span>
          <span class="sortable__label">{sourceLabel(s)}</span>
          <span class="sortable__meta">{s.missing ? <span class="chip" data-tone="warning">Not found in the library</span> : s.detail}</span>
          <Moves name={sourceLabel(s)} onUp={() => press(s, "up")} onDown={() => press(s, "down")}>
            <button type="button" class="icon-btn" aria-label={`Remove ${sourceLabel(s)}`} onClick={() => remove(s)}><Trash /></button>
          </Moves>
        </li>
      ))}
    </ol>
  );
}

export function PickerRows({ items, kind, kindWord, ticked, onTick }) {
  return (
    <ul class="rows" aria-label={kindWord}>
      {items.map((x, i) => (
        <li class="row row--select" key={x.id}>
          <input type="checkbox" id={`pk-${i}`} disabled={x.on} checked={Boolean(ticked[x.id])} aria-describedby={`pk-${i}-m`} onChange={(e) => onTick(x.id, e.currentTarget.checked)} />
          <span aria-hidden="true"><KindIcon kind={kind} /></span>
          <div><h3 class="row__title"><label for={`pk-${i}`}>{x.title}</label></h3><div class="row__meta" id={`pk-${i}-m`}>{x.detail}</div></div>
          <div class="row__side">{x.on && <span class="chip">Already shown</span>}</div>
        </li>
      ))}
    </ul>
  );
}

// The library picker: Kind, search, tick several, add them at once. What the channel has already is shown and cannot be ticked again.
function LibraryPicker({ detail, data, onClose, onAdded, fail }) {
  const id = detail.id;
  const [kind, setKind] = useState("series");
  const [q, setQ] = useState("");
  const [got, setGot] = useState(null); // {items, total, more} | null while reading
  const [problem, setProblem] = useState("");
  const [ticked, setTicked] = useState({});
  const [busy, setBusy] = useState(false);
  const more = useRef(0);
  const kindWord = data.kinds.find((k) => k.value === kind)?.label || "Series";
  const read = useCallback((start) => {
    if (!start) setGot(null);
    setProblem("");
    return api.get(`library/${id}?kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(q)}&start=${start || 0}`)
      .then((r) => setGot((g) => ({ ...r, items: start && g ? [...g.items, ...r.items] : r.items })))
      .catch((e) => { setProblem(e.message); setGot({ items: [], total: 0, more: false }); });
  }, [id, kind, q]);
  useEffect(() => { const t = setTimeout(() => read(0), q ? 250 : 0); return () => clearTimeout(t); }, [kind, q]);
  const n = Object.keys(ticked).length;
  const keys = Object.keys(ticked);
  async function add() {
    setBusy(true);
    try {
      const r = await api.op({ op: "source_add", id, ids: keys });
      onAdded(r.said.replace(/ to .*?:/, " to " + detail.name + ":"));
    } catch (e) { setBusy(false); setProblem(e.message); }
  }
  return (
    <SlideOut id="picker" title={`Add to ${detail.name}`} onClose={onClose}
      foot={<><button type="button" class="btn btn--primary" id="pk-add" disabled={!n || busy} onClick={add}>{n ? `Add the ${n} ticked` : "Add the ticked ones"}</button><button type="button" class="btn btn--quiet" onClick={onClose}>Cancel</button></>}>
      <p class="hint">Everything in your library, by kind. Tick as many as you like, then add them at once.</p>
      <div class="field"><label for="pk-q">Search by name</label><input class="input" id="pk-q" type="search" autoComplete="off" value={q} onInput={(e) => setQ(e.currentTarget.value)} /></div>
      <div class="field"><span class="studio-label" id="pk-k-l">Kind</span>
        <div class="filter-chips" role="group" aria-labelledby="pk-k-l">
          {data.kinds.map((k) => <button type="button" key={k.value} class="filter-chip" aria-pressed={kind === k.value ? "true" : "false"} onClick={() => setKind(k.value)}>{k.label}</button>)}
        </div></div>
      <p class="studio-pick" role="status">{!got ? "Reading the library." : problem ? "" : pickerCount(got.total, got.items.length, kindWord, q.trim())}</p>
      {problem && (
        <div class="notice" data-tone="danger" role="alert"><div class="notice__body"><span class="notice__title">The library did not answer</span><p>{problem}</p>
          <p><button type="button" class="btn" onClick={() => read(0)}>Try again</button></p></div></div>
      )}
      {!got && <div class="cards" role="group" aria-busy="true" aria-label="Loading the library"><div class="card"><span class="skeleton" style={{ width: "60%" }} /><span class="skeleton" style={{ width: "90%" }} /></div></div>}
      {got && !problem && got.items.length === 0 && (
        <div class="empty"><h3>Nothing matches</h3><p>{q.trim() ? `No ${kindWord.toLowerCase()} match "${q.trim()}". Try fewer letters, or another kind.` : `There are no ${kindWord.toLowerCase()} in the library.`}</p></div>
      )}
      {got && got.items.length > 0 && (
        <PickerRows items={got.items} kind={kind} kindWord={kindWord} ticked={ticked} onTick={(k, on) => setTicked((t) => { const c = { ...t }; if (on) c[k] = 1; else delete c[k]; return c; })} />
      )}
      {got && got.more && <p><button type="button" class="btn" onClick={() => read(got.items.length)}>Show more</button></p>}
      {n > 0 && (
        <div class="selection-bar" role="region" aria-label="Ticked"><span class="selection-bar__text">{tickedWords(n)}</span>
          <div class="actions"><button type="button" class="btn btn--quiet btn--compact" onClick={() => { setTicked({}); focusSoon("#pk-q"); }}>Clear the ticks</button></div></div>
      )}
    </SlideOut>
  );
}

// ------------------------------------------------------------------------------------------------ Make a channel for me (DASH-843)
// The shared wizard (the design system's .wizard, docs/WIZARD.md): one question a step, option cards, Continue then Back, the progress
// bar, an error summary, and Check your answers with Change on each row. Nothing is written until Make the channel. A preset only fills
// in a new channel's line-up; everything can be changed afterwards.
let madeNote = "";
export const takeMadeNote = () => { const n = madeNote; madeNote = ""; return n; };

export function MakeChannel({ model, loadModel, say, fail }) {
  const [spec, setSpec] = useState(null);
  const [step, setStep] = useState(0);
  const [toCheck, setToCheck] = useState(false); // came here by Change on Check your answers
  const [a, setA] = useState({ preset: "", choice: "", choiceName: "", name: "", number: "" });
  const [q, setQ] = useState("");
  const [items, setItems] = useState(null);
  const [preview, setPreview] = useState(null);
  const [problem, setProblem] = useState(null); // { at, words }
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("make").then(setSpec).catch((e) => fail(e.message)); }, []);
  const p = spec?.presets.find((x) => x.id === a.preset);
  useEffect(() => {
    if (step !== 1 || !p) return undefined;
    if (p.choose === "before") { setItems(spec.before.map((b) => ({ ...b, detail: "" }))); return undefined; }
    if (p.choose === "person" && !q.trim()) { setItems([]); return undefined; }
    const t = setTimeout(() => {
      setItems(null);
      api.get(`make/${p.choose}?q=${encodeURIComponent(q.trim())}`).then((r) => setItems(r.items)).catch((e) => { setItems([]); setProblem({ at: "mk-q", words: e.message }); });
    }, q ? 300 : 0);
    return () => clearTimeout(t);
  }, [step, a.preset, q]);
  useEffect(() => {
    if (step < 2 || !p) return;
    api.get(`make/preview?preset=${a.preset}&choice=${encodeURIComponent(a.choice)}&choice_name=${encodeURIComponent(a.choiceName)}`)
      .then((r) => { setPreview(r); setA((x) => (x.name ? x : { ...x, name: r.name })); }).catch((e) => fail(e.message));
  }, [step, a.preset, a.choice]);
  if (!spec) return <div><Heading>Make a channel for me</Heading><p>Loading the kinds of channel.</p></div>;

  const steps = [["kind", "Kind of channel"], ["choose", p ? p.title : "Your choice"], ["name", "Name and number"], ["check", "Check your answers"]];
  const n = steps.length;
  const go = (i) => { setStep(i); setProblem(null); focusSoon("#mk-step-h"); };
  const stop = (at, words) => { setProblem({ at, words }); focusSoon("#mk-errors"); };
  function next(e) {
    e?.preventDefault();
    if (step === 0) {
      if (!a.preset) return stop("mk-p-0", "Choose a kind of channel");
    } else if (step === 1) {
      if (!a.choice) return stop("mk-c-0", `Choose one: ${p.question.replace(/\?$/, "").toLowerCase()}`);
    } else if (step === 2) {
      const pn = nameProblem(a.name);
      if (pn) return stop("mk-name", pn);
      const pr = numberProblem(a.number, model.channels, "");
      if (pr) return stop("mk-num", pr);
    }
    go(toCheck && step < 3 ? 3 : step + 1);
    if (toCheck) setToCheck(false);
  }
  function choosePreset(id) {
    if (id !== a.preset) { setA({ ...a, preset: id, choice: "", choiceName: "", name: "" }); setQ(""); setItems(null); setPreview(null); setToCheck(false); }
    setProblem(null);
  }
  const change = (i) => { setToCheck(true); go(i); };
  async function make() {
    setBusy(true);
    try {
      const r = await api.op({ op: "preset_make", preset: a.preset, choice: a.choice, choice_name: a.choiceName, name: a.name.trim(), number: a.number.trim() });
      madeNote = r.said;
      await loadModel();
      say(r.said);
      location.hash = `#/channel/${r.id}/shows`;
    } catch (err) { setBusy(false); stop("mk-name", err.message); }
  }
  const [id, title] = steps[step];
  const question = { kind: "What kind of channel do you want?", choose: p?.question || "", name: "What should it be called?", check: "Check your answers" }[id];
  const err = (at) => (problem?.at === at ? problem.words : "");
  return (
    <div>
      <Heading>Make a channel for me</Heading>
      <p>Answer {n - 1} questions and the studio makes a whole channel from your library. It only fills in what the channel shows and how it plays it. You can change everything afterwards, as on any other channel.</p>
      <div class="wizard-main">
        <div class="meter wizard-progress"><div class="meter__label"><span>Step {step + 1} of {n}: {title}</span><span class="numeric">{step + 1 === n ? "Last step" : `${n - step - 1} to go`}</span></div>
          <div class="progress" role="progressbar" aria-label="Progress through Make a channel for me" aria-valuemin="1" aria-valuemax={String(n)} aria-valuenow={String(step + 1)} aria-valuetext={`Step ${step + 1} of ${n}: ${title}`}>
            <span style={{ width: `${Math.round(((step + 1) / n) * 100)}%` }} /></div></div>
        <form class="wizard" onSubmit={id === "check" ? (e) => { e.preventDefault(); make(); } : next} noValidate>
          <section class="wizard__step">
            <h2 class="wizard__q" id="mk-step-h" tabIndex={-1}>{question}</h2>
            {problem && (
              <div class="error-summary" id="mk-errors" role="alert" tabIndex={-1} aria-labelledby="mk-errors-h">
                <h3 class="error-summary__title" id="mk-errors-h">There is a problem</h3>
                <ul><li><a href={`#${problem.at}`} onClick={(e) => { e.preventDefault(); document.getElementById(problem.at)?.focus(); }}>{problem.words}</a></li></ul>
              </div>)}
            {id === "kind" && (
              <fieldset class="option-cards" aria-describedby={err("mk-p-0") ? "mk-p-err" : undefined}><legend class="visually-hidden">Kind of channel</legend>
                {err("mk-p-0") && <p class="field-error" id="mk-p-err">{problem.words}</p>}
                {spec.presets.map((x, i) => (
                  <label class="option-card" key={x.id}><input type="radio" name="mk-preset" id={`mk-p-${i}`} value={x.id} checked={a.preset === x.id} onChange={() => choosePreset(x.id)} />
                    <strong>{x.label}</strong><small>{x.hint}</small></label>))}
              </fieldset>)}
            {id === "choose" && (
              <div class="stack-4">
                {p.choose !== "before" && p.choose !== "decade" && (
                  <div class="field"><label for="mk-q">{p.choose === "person" ? "Search by name" : "Search"}</label>
                    <p class="hint" id="mk-q-h">{p.choose === "person" ? "Enter part of a name, such as Hanks. Jellyfin's own search finds actors and directors." : "Enter part of a name to narrow the list."}</p>
                    <input class="input" id="mk-q" type="search" autoComplete="off" value={q} aria-describedby="mk-q-h" onInput={(e) => setQ(e.currentTarget.value)} onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }} /></div>)}
                <p class="studio-pick" role="status" id="mk-count">{items === null ? "Reading your library." : items.length ? `${items.length} to choose from.` : p.choose === "person" && !q.trim() ? "Enter a name to search." : "Nothing matches. Try fewer letters."}</p>
                {items && items.length > 0 && (
                  <fieldset class="option-cards"><legend class="visually-hidden">{p.title}</legend>
                    {err("mk-c-0") && <p class="field-error" id="mk-c-err">{problem.words}</p>}
                    {items.map((x, i) => (
                      <label class="option-card" key={x.id}><input type="radio" name="mk-choice" id={`mk-c-${i}`} value={x.id} checked={a.choice === x.id} aria-describedby={err("mk-c-0") ? "mk-c-err" : undefined}
                        onChange={() => { setA({ ...a, choice: x.id, choiceName: x.label, name: "" }); setProblem(null); }} />
                        <strong>{x.label}</strong>{x.detail ? <small>{x.detail}</small> : null}</label>))}
                  </fieldset>)}
              </div>)}
            {id === "name" && (
              <div class="stack-4">
                <div class="field"><label for="mk-name">Channel name</label><p class="hint" id="mk-name-h">Up to 40 characters. The studio suggests one from your answers.</p>
                  <input class="input" id="mk-name" maxLength={40} autoComplete="off" value={a.name} aria-invalid={err("mk-name") ? "true" : undefined} aria-describedby={`mk-name-h${err("mk-name") ? " mk-name-e" : ""}`}
                    onInput={(e) => { setA({ ...a, name: e.currentTarget.value }); setProblem(null); }} />
                  {err("mk-name") && <p class="field-error" id="mk-name-e">{problem.words}</p>}</div>
                <div class="field"><label for="mk-num">Channel number (optional)</label><p class="hint" id="mk-num-h">A whole number from 1 to 9999. Leave it empty to number the channel by its place in the list.</p>
                  <input class="input input--narrow" id="mk-num" inputMode="numeric" autoComplete="off" value={a.number} aria-invalid={err("mk-num") ? "true" : undefined} aria-describedby={`mk-num-h${err("mk-num") ? " mk-num-e" : ""}`}
                    onInput={(e) => { setA({ ...a, number: e.currentTarget.value }); setProblem(null); }} />
                  {err("mk-num") && <p class="field-error" id="mk-num-e">{problem.words}</p>}</div>
              </div>)}
            {id === "check" && (
              <div class="stack-4">
                <ul class="wizard-summary wizard-summary--check">
                  {[[0, "Kind of channel", p.label], [1, p.title, a.choiceName], [2, "Name", a.name.trim()], [2, "Number", a.number.trim() || "By its place in the list"]].map(([to, q2, ans]) => (
                    <li key={q2}><span><b>{q2}</b><span>{ans}</span></span>
                      <a href="#/make" onClick={(e) => { e.preventDefault(); change(to); }}>Change<span class="visually-hidden"> {q2.toLowerCase()}</span></a></li>))}
                </ul>
                {preview && (<div><h3 id="mk-what-h">What the channel will be</h3><ul aria-labelledby="mk-what-h">{preview.words.map((w) => <li key={w}>{w}</li>)}</ul>
                  <p class="hint">It starts with the station's breaks and branding. Nothing is made until you select Make the channel.</p></div>)}
              </div>)}
          </section>
          <div class="wizard__foot">
            <button type="submit" class="btn btn--primary" id="mk-next" disabled={busy}>{id === "check" ? "Make the channel" : toCheck ? "Check your answers" : "Continue"}</button>
            {step > 0 ? <button type="button" class="btn" id="mk-back" onClick={() => go(step - 1)}>Back</button> : <a class="btn" href="#/">Cancel</a>}
          </div>
        </form>
      </div>
    </div>
  );
}
