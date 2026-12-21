// Animations and bumpers (phase 5): a design for each of the 7 parts of the broadcast, chosen in a picker (your own video first, then 30
// designs), the logo and words of each part, and today's plain movements, which the stream uses until it draws a design.
import { useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { Chip, focusSoon } from "./common.jsx";
import { originWords } from "./logic.js";
import { RecipeFrame, loadRecipes } from "./recipe.jsx";
import { ownSeconds } from "./recipe.js";
import { LOGO_AT, LOOK_PHRASE, VIDEO, byId, choiceName, countWords, findDesigns, moveOf, ownHere, tagsOf, wordsOf } from "./designs-logic.js";

let catalogueOnce = null;
const loadCatalogue = () => (catalogueOnce ||= api.get("catalogue").catch((e) => { catalogueOnce = null; throw e; }));

// A small 16:9 picture of a choice. It moves only when asked to play and the person has not asked for stillness.
export function Thumb({ move, video, play, look, big }) {
  const words = look ? wordsOf(look) : [{ kind: "title", text: "Harbour lights" }, { kind: "last", text: "Series 2, episode 4" }];
  return (
    <div class={`thumb${play ? " is-playing" : ""}${big ? " thumb--big" : ""}`} data-move={video ? undefined : move || "fade"} aria-hidden="true">
      {video && <div class="thumb__video"><span>Your video</span></div>}
      {(!video || look?.over_video !== false) && words.length > 0 && (
        <div class="thumb__bar">{words.map((w) => w.kind === "title" ? <b key={w.kind}>{w.text}</b> : <i key={w.kind}>{w.text}</i>)}</div>
      )}
      {look?.logo && <div class="thumb__logo" data-at={look.logo_at}>C</div>}
    </div>
  );
}

// The recipes of one part, once read (null until then, and when the part has none the stream draws).
function useRecipes(areaId, real) {
  const [got, setGot] = useState(null);
  useEffect(() => {
    let live = true;
    if (real) loadRecipes(areaId).then((r) => live && setGot(r)).catch(() => {});
    return () => { live = false; };
  }, [areaId, real]);
  return got;
}

// A choice's small picture: the design as the stream draws it (a still, or moving while asked) when it is drawn on air, else the plain movement.
function Pic({ recipes, id, move, video, play, look }) {
  const r = recipes && recipes[id];
  if (!r) return <Thumb move={move} video={video} play={play} look={look} />;
  return (
    <div class="thumb thumb--recipe" aria-hidden="true">
      <RecipeFrame recipe={r} shown={ownSeconds(r)} pic="dark" look={look} logoAt={look?.logo_at} play={play} />
    </div>
  );
}

function Tags({ tags, id }) {
  return <span class="area-card__tags" id={id}>{tags.map((t) => <span key={t.words} class={`tag${t.strong ? " tag--strong" : ""}`}>{t.words}</span>)}</span>;
}

// What the preview needs for one part: its movement, its look and a line about it for the preview's note.
function forPreview(cat, aid, value, look, trying) {
  const ids = byId(cat.designs);
  const area = cat.areas.find((a) => a.id === aid);
  const tags = tagsOf(value, ids, area, cat.real).map((t) => t.words.replace(/^On air: /, "on air: ")).join("; ");
  return { id: aid, value, look, move: moveOf(value, ids), video: value === VIDEO, real: cat.real.includes(value), area: aid,
    note: `${area.name}: ${choiceName(value, ids)}${trying ? ", not chosen yet" : ""}. ${tags}.` };
}

export function DesignsSection({ scope, tid, tier, rowsFor, say, fail, onParts, onTry, still }) {
  const [data, setData] = useState(null);
  const [cat, setCat] = useState(null);
  const [picking, setPicking] = useState("");
  const load = () => api.get(`designs/${scope}/${tid}`).then((d) => { setData(d); return d; }).catch((e) => fail(e.message));
  useEffect(() => { setData(null); load(); loadCatalogue().then(setCat).catch((e) => fail(e.message)); }, [scope, tid]);
  useEffect(() => { if (data && cat) onParts(data.parts.map((p) => forPreview(cat, p.id, p.design.value, p.look.value))); }, [data, cat]);
  useEffect(() => () => onParts(null), []);
  if (!data || !cat) return <p>Loading the designs.</p>;
  const ids = byId(cat.designs);
  async function run(body, focus) {
    try {
      const r = await api.op({ scope, id: tid, ...body });
      await load();
      say(r.said || "Saved");
      fail("");
      if (focus) focusSoon(focus);
      return true;
    } catch (e) {
      fail(e.message);
      return false;
    }
  }
  return (
    <div>
      <p>Choose a design for each part of the broadcast: 30 designs for each of 7 parts, or your own video.</p>
      <div class="notice studio-designs-note" role="note"><p><strong>{cat.real.length} of the {cat.designs.length} designs are drawn on air.</strong> The preview draws each of them from the same recipe the stream uses. The others play here only; on air each uses the closest plain movement, which is named on the design. Plain movements can be changed under each part.</p></div>
      <ul class="area-list">
        {cat.areas.map((a) => {
          const part = data.parts.find((p) => p.id === a.id);
          return <AreaCard key={a.id} area={a} part={part} ids={ids} real={cat.real} scope={scope} tier={tier} videos={data.videos} rowsFor={rowsFor} run={run} still={still}
            onChoose={() => setPicking(a.id)} onPlay={() => { onTry(forPreview(cat, a.id, part.design.value, part.look.value)); say(`Playing the ${a.name.toLowerCase()} in the preview`); }} />;
        })}
      </ul>
      {picking && <Picker cat={cat} area={cat.areas.find((a) => a.id === picking)} part={data.parts.find((p) => p.id === picking)} designs={cat.designs} ids={ids} real={cat.real} still={still}
        onTry={onTry} onClose={(chosen) => {
          const was = picking;
          setPicking("");
          onTry(null);
          if (chosen) run({ op: "design", area: was, design: chosen }, `#choose-${was}`);
          else focusSoon(`#choose-${was}`);
        }} />}
    </div>
  );
}

function AreaCard({ area, part, ids, real, scope, tier, videos, rowsFor, run, still, onChoose, onPlay }) {
  const own = ownHere(scope, part.design.origin);
  const value = part.design.value;
  const video = value === VIDEO;
  const plain = rowsFor(area.items);
  const recipes = useRecipes(area.id, real.includes(value));
  return (
    <li class="card area-card" aria-labelledby={`ar-${area.id}`}>
      <div class="area-card__head">
        <h3 class="card__title" id={`ar-${area.id}`}>{area.name}</h3>
        <div class="inherit-controls">
          <Chip id={`ar-${area.id}-origin`}>{originWords(scope, part.design.origin, tier)}</Chip>
          {own && <button type="button" class="btn btn--quiet" id={`reset-${area.id}`} aria-label={`Reset the design ${LOOK_PHRASE[area.id]}`} onClick={() => run({ op: "design_reset", area: area.id }, `#choose-${area.id}`)}>Reset</button>}
        </div>
      </div>
      <p class="card__meta area-card__what">{area.about}</p>
      <div class="area-card__choice">
        <Pic recipes={recipes} id={value} move={moveOf(value, ids)} video={video} play={false} look={part.look.value} />
        <div><p class="area-card__name" id={`ar-${area.id}-now`}>{choiceName(value, ids)}</p><Tags tags={tagsOf(value, ids, area, real)} /></div>
      </div>
      <div class="actions area-card__actions">
        <button type="button" class="btn" id={`choose-${area.id}`} aria-haspopup="dialog" aria-describedby={`ar-${area.id}-now`} onClick={onChoose}>Choose a design<span class="visually-hidden"> {LOOK_PHRASE[area.id]}</span></button>
        <button type="button" class="btn btn--quiet" onClick={onPlay}>Play in the preview<span class="visually-hidden">: {area.name.toLowerCase()}</span></button>
      </div>
      <details class="disclosure">
        <summary>Logo and words {LOOK_PHRASE[area.id]}</summary>
        <Look area={area} part={part} scope={scope} tier={tier} video={video} videos={videos} run={run} />
      </details>
      <details class="disclosure">
        <summary>Plain movement on air {LOOK_PHRASE[area.id]}</summary>
        <div class="disclosure__body">
          {plain ? <div>{plain}</div> : real.includes(value) ? <p>On air, this design is drawn from its recipe: {area.id === "trailer_card" ? "over the programme's picture on the trailer card" : area.id === "station_ident" ? "as a short title clip drawn live on a flat colour" : "as a break bumper drawn live on a flat colour"}.</p> : <p>On air, the {area.id === "trailer_card" ? "coming-up trailers play as they are made" : area.id === "station_ident" ? "short title clips play as they are" : "break bumpers play as they are"}. Choose them in Media library and Broadcast packs.</p>}
        </div>
      </details>
    </li>
  );
}

function Look({ area, part, scope, tier, video, videos, run }) {
  const look = part.look.value;
  const own = ownHere(scope, part.look.origin);
  const p = `lk-${area.id}`;
  const save = (change) => run({ op: "look", area: area.id, look: { ...look, ...change } });
  const check = (key, words) => (
    <label class="check"><input type="checkbox" checked={look[key]} onChange={(e) => save({ [key]: e.currentTarget.checked })} /><span class="check__text">{words}<span class="visually-hidden"> {LOOK_PHRASE[area.id]}</span></span></label>
  );
  return (
    <div class="disclosure__body">
      <div class="inherit-row"><span>These show in the preview. On air they apply to the designs drawn on air.</span>
        <div class="inherit-controls"><Chip>{originWords(scope, part.look.origin, tier)}</Chip>
          {own && <button type="button" class="btn btn--quiet" aria-label={`Reset the logo and words ${LOOK_PHRASE[area.id]}`} onClick={() => run({ op: "look_reset", area: area.id }, `#${p}-logo`)}>Reset</button>}</div></div>
      <label class="switch"><span class="check__text"><strong>Show the channel logo</strong><span class="visually-hidden"> {LOOK_PHRASE[area.id]}</span></span><input type="checkbox" role="switch" id={`${p}-logo`} checked={look.logo} onChange={(e) => save({ logo: e.currentTarget.checked })} /></label>
      <fieldset class="field"><legend>Where the logo goes</legend><div class="studio-row">
        {LOGO_AT.map(([v, w]) => <label class="radio" key={v}><input type="radio" name={`${p}-at`} value={v} checked={look.logo_at === v} disabled={!look.logo} onChange={() => save({ logo_at: v })} /><span>{w}</span></label>)}
      </div></fieldset>
      <fieldset class="field"><legend>Words to show</legend><div class="studio-row">
        {check("first", "First line, such as the day")}{check("title", "Programme title")}{check("last", "Last line, such as the episode")}
      </div></fieldset>
      {video && (
        <div class="field"><label for={`${p}-video`}>Your video<span class="visually-hidden"> {LOOK_PHRASE[area.id]}</span></label>
          {videos.length ? (
            <select class="select" id={`${p}-video`} value={look.video} onChange={(e) => save({ video: e.currentTarget.value })}>
              <option value="">Choose a video</option>{videos.map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          ) : <p id={`${p}-video`}>No videos in the Media library yet. Add them in Media library.</p>}
        </div>
      )}
      {video && check("over_video", "Show the words over my video")}
      {(area.id === "station_ident" || area.id === "break_bumper") && !video && <div class="field"><label class="switch"><span class="check__text"><strong>Play a short sound</strong><span class="visually-hidden"> {LOOK_PHRASE[area.id]}</span></span><input type="checkbox" role="switch" id={`${p}-sound`} checked={Boolean(look.sound)} onChange={(e) => save({ sound: e.currentTarget.checked })} /></label><p class="hint">Three soft notes made for the design, at the channel's usual loudness. The preview stays silent.</p></div>}
      <p><button type="button" class="btn" onClick={() => run({ op: "look_all", look }, `#${p}-logo`)}>Use these for all 7 parts<span class="visually-hidden">, from the {area.name.toLowerCase()}</span></button></p>
    </div>
  );
}

// The picker: a modal dialog with your own video first, then the part's 30 designs as radio cards. Moving to one plays it, here and in the
// preview; Use this design saves it; Escape, Cancel and Close leave the choice as it was. Focus starts on the choice in use.
function Picker({ cat, area, part, designs, ids, real, still, onTry, onClose }) {
  const ref = useRef(null);
  const [typed, setTyped] = useState("");
  const [pick, setPick] = useState(part.design.value || "");
  const [hover, setHover] = useState("");
  const recipes = useRecipes(area.id, true);
  const shown = findDesigns(designs, area.id, typed);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal?.();
    focusSoon(`#pk-${part.design.value || VIDEO}`);
    const onCancel = (e) => { e.preventDefault(); onClose(""); };
    d?.addEventListener("cancel", onCancel);
    return () => d?.removeEventListener("cancel", onCancel);
  }, []);
  const choose = (v) => { setPick(v); onTry(forPreview(cat, area.id, v, part.look.value, v !== part.design.value)); };
  const card = (v, name, about, n) => (
    <label class="design-card" key={v} onMouseEnter={() => setHover(v)} onMouseLeave={() => setHover("")}>
      <Pic recipes={recipes} id={v} move={moveOf(v, ids)} video={v === VIDEO} play={!still && (hover === v || pick === v)} />
      {n && <span class="design-card__num" aria-hidden="true">{n}</span>}
      <span class="design-card__words">
        <input type="radio" name={`pk-${area.id}`} id={`pk-${v}`} value={v} checked={pick === v} aria-describedby={`pk-${v}-tags`} onChange={() => choose(v)} />
        <strong>{name}</strong><small>{about}</small>
      </span>
      <span class="design-card__tags"><Tags id={`pk-${v}-tags`} tags={[...tagsOf(v, ids, area, real), ...(v === part.design.value ? [{ words: "In use now", strong: true }] : [])]} /></span>
    </label>
  );
  const name = area.name.toLowerCase();
  return (
    <dialog class="dialog dialog--scroll picker" ref={ref} aria-labelledby="pk-h">
      <div class="panel-header"><h2 id="pk-h" class="picker__title">Choose a design for the {name}</h2>
        <button type="button" class="btn btn--quiet" onClick={() => onClose("")}>Close</button></div>
      <div class="dialog__body">
        <p class="picker__about">{area.about} Moving to a design plays it here and in the preview.</p>
        <div class="picker__tools">
          <div class="field"><label for="pk-find">Find a design</label><input class="input" id="pk-find" type="search" value={typed} aria-describedby="pk-count" onInput={(e) => setTyped(e.currentTarget.value)} /></div>
          <p id="pk-count" role="status">{countWords(shown.length, typed)}</p>
        </div>
        <fieldset><legend class="visually-hidden">Designs for the {name}</legend>
          <div class="design-grid">
            {card(VIDEO, "Your own video", area.video_on_air ? "A clip from the Media library, played on air as it is." : "A clip from the Media library. The preview shows it; on air the plain movement is used.")}
            {shown.map((d) => card(d.id, d.name, d.about, d.n))}
          </div>
        </fieldset>
      </div>
      <div class="dialog__foot">
        <button type="button" class="btn" onClick={() => onClose("")}>Cancel</button>
        <button type="button" class="btn btn--primary" disabled={!pick || pick === part.design.value} onClick={() => onClose(pick)}>Use this design</button>
      </div>
    </dialog>
  );
}
