// The studio's parts, written with the design system's classes (ds-components.css). No Tailwind.
import { AREAS, CHANNEL_SECTIONS, NETWORK_SECTIONS, CORNER_KEYS, FLAG_CHOICES, canReset, channelHref, controlValue, cornerAttr, cornerWords, networkHref, originWords, previewOf, resetName } from "./logic.js";
import { useEffect, useState } from "preact/hooks";
import { Thumb } from "./designs.jsx";
import { LEGACY_MOMENT, MOVE_WORDS } from "./designs-logic.js";
import { RecipeFrame, loadRecipes } from "./recipe.jsx";
import { SHOWINGS, longEnough, ownSeconds, shortNote } from "./recipe.js";

export function Chevron() {
  return (
    <svg class="i side-tree__chev" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
      <path d="m9 6 6 6-6 6" />
    </svg>
  );
}

export function Areas({ area }) {
  return (
    <nav class="studio-areas" aria-label="Studio areas">
      <ul>
        {AREAS.map((a) => (
          <li key={a.id}>
            <a href={a.href} class="studio-area" aria-current={a.id === area ? "page" : undefined}>{a.label}</a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

// The collapsible workspace tree: a nav of buttons and links, never a menu.
export function Tree({ model, route, open, onToggle }) {
  const shown = model.network_tier_shown;
  const here = (kind, id, section) => route.kind === kind && route.id === id && route.section === section;
  return (
    <nav class="side-tree side-tree--workspace" aria-label="Networks and channels">
      {shown && <p class="side-tree__group-heading">Networks</p>}
      {shown && model.networks.map((n) => {
        const id = `tree-n-${n.id}`;
        return (
          <div key={n.id}>
            <button type="button" class="side-tree__branch-btn" aria-expanded={open[`n:${n.id}`] ? "true" : "false"} aria-controls={id} onClick={() => onToggle(`n:${n.id}`)}>
              {n.name}<Chevron />
            </button>
            <ul id={id} class="side-tree__children" hidden={!open[`n:${n.id}`]}>
              {NETWORK_SECTIONS.map((s) => (
                <li key={s.id}><a class="side-tree__leaf" href={networkHref(n.id, s.id)} aria-label={`${s.label}, ${n.name}`} aria-current={here("network", n.id, s.id) ? "page" : undefined}>{s.label}</a></li>
              ))}
            </ul>
          </div>
        );
      })}
      <p class="side-tree__group-heading">Channels</p>
      {model.channels.length === 0 && <p class="hint studio-tree-empty">No channels yet.</p>}
      {model.channels.map((c) => {
        const id = `tree-c-${c.id}`;
        return (
          <div key={c.id}>
            <button type="button" class="side-tree__branch-btn" aria-expanded={open[`c:${c.id}`] ? "true" : "false"} aria-controls={id} onClick={() => onToggle(`c:${c.id}`)}>
              {c.name}<Chevron />
            </button>
            <ul id={id} class="side-tree__children" hidden={!open[`c:${c.id}`]}>
              {CHANNEL_SECTIONS.map((s) => (
                <li key={s.id}><a class="side-tree__leaf" href={channelHref(c.id, s.id)} aria-label={`${s.label}, ${c.name}`} aria-current={here("channel", c.id, s.id) ? "page" : undefined}>{s.label}</a></li>
              ))}
            </ul>
          </div>
        );
      })}
      <p class="studio-tree-action"><a class="btn" href="#/add-network">Add a network</a></p>
    </nav>
  );
}

function Origin({ scope, entry, tier, label, id, onReset }) {
  const words = originWords(scope, entry.origin, tier);
  return (
    <div class="inherit-controls">
      <span class="chip" id={`${id}-origin`} data-tone={entry.origin === "pack" ? undefined : "info"}>{words}</span>
      {canReset(scope, entry.origin) && (
        <button type="button" class="btn btn--compact inherit-reset" onClick={onReset}>
          Reset<span class="visually-hidden"> {resetName(label).slice(6)}</span>
        </button>
      )}
    </div>
  );
}

// One setting with where it comes from: the label, the origin on a chip, Reset on an override, then the control.
export function FieldRow({ field, entry, scope, tier, onSet, onReset, problem, onProblem }) {
  const id = `f-${field.key}`;
  const value = controlValue(field, entry.value);
  const hint = field.hint ? <p class="hint" id={`${id}-hint`}>{field.hint}</p> : null;
  const described = [`${id}-origin`, field.hint ? `${id}-hint` : "", problem ? `${id}-problem` : ""].filter(Boolean).join(" ");
  const origin = <Origin scope={scope} entry={entry} tier={tier} label={field.label} id={id} onReset={() => onReset(field)} />;
  if (field.kind === "switch") {
    return (
      <div class="field studio-field">
        <div class="inherit-row">
          <label class="switch">
            <span class="check__text"><strong>{field.label}</strong>{field.hint && <span class="check__hint">{field.hint}</span>}</span>
            <input type="checkbox" role="switch" id={id} checked={value} aria-describedby={`${id}-origin`} onChange={(e) => onSet(field, e.currentTarget.checked)} />
          </label>
          {origin}
        </div>
      </div>
    );
  }
  return (
    <div class="field studio-field">
      <div class="inherit-row"><label for={id}>{field.label}</label>{origin}</div>
      {field.kind === "choice" ? (
        <select class="select" id={id} value={value} aria-describedby={described} onChange={(e) => onSet(field, e.currentTarget.value)}>
          {field.choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
        </select>
      ) : (
        <div class="input-group">
          <input class="input" id={id} type="number" min={field.min} max={field.max} step="1" defaultValue={value} key={`${id}-${value}`} aria-describedby={described} aria-invalid={problem ? "true" : undefined}
            onChange={(e) => onSet(field, e.currentTarget.value, e.currentTarget)} onInput={() => onProblem && problem && onProblem("")} />
          {field.unit && <span class="input-unit" aria-hidden="true">{field.unit}</span>}
        </div>
      )}
      {problem && <p class="field-error" id={`${id}-problem`} role="alert">{problem}</p>}
      {hint}
    </div>
  );
}

// A plain setting that nothing above it sets (a channel's order, start time or breaks).
export function PlainRow({ id, label, value, choices, onChange, hint }) {
  return (
    <div class="field studio-field">
      <label for={id}>{label}</label>
      <select class="select" id={id} value={value} aria-describedby={hint ? `${id}-hint` : undefined} onChange={(e) => onChange(e.currentTarget.value)}>
        {choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
      </select>
      {hint && <p class="hint" id={`${id}-hint`}>{hint}</p>}
    </div>
  );
}

// The New, Repeat or Auto flag of one programme or series. The visible name of each is the title, so each is unique.
// In a row (DASH-853): a series' own number of episodes in a row, or the channel's setting. A film has none.
export function FlagRow({ programme, onFlag, runChoices, channelRun, onRun }) {
  const id = `flag-${programme.id}`;
  const rid = `run-${programme.id}`;
  return (
    <tr>
      <th scope="row"><label for={id}>{programme.title}</label></th>
      <td>{programme.kind}</td>
      <td>
        <select class="select" id={id} value={programme.flag} onChange={(e) => onFlag(programme, e.currentTarget.value)}>
          {FLAG_CHOICES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
        </select>
      </td>
      <td>
        {programme.kind === "Series" && runChoices && onRun ? (
          <select class="select" id={rid} aria-label={`Episodes in a row for ${programme.title}`} value={programme.run || ""} onChange={(e) => onRun(e.currentTarget.value)}>
            <option value="">Channel setting ({channelRun})</option>
            {runChoices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
        ) : <span class="hint">Not a series</span>}
      </td>
    </tr>
  );
}

// The 7 parts of the broadcast (as the catalogue names them), each a moment of the preview.
export const MOMENTS = [
  { id: "start_bar", label: "Start bar" },
  { id: "during_show", label: "During the show" },
  { id: "up_next", label: "Up next bar" },
  { id: "trailer_card", label: "Trailer card" },
  { id: "waiting", label: "Waiting screen" },
  { id: "station_ident", label: "Short title clip" },
  { id: "break_bumper", label: "Break bumper" },
];
const ARROWS = { top_left: "↖", top_right: "↗", bottom_left: "↙", bottom_right: "↘" };

// The design system's preview stage: the picture with the corner logo, and on Animations and bumpers the design chosen (or being tried) for
// the part shown, which plays until paused, and stays still when the person asked for less motion (phase 5).
export function PreviewStage({ title, values, names, moment, paused, replaying, status, onCorner, onMoment, onPause, onReplay, show, note, still }) {
  const p = previewOf(values, names, LEGACY_MOMENT[moment] || moment);
  // A design the stream draws exactly is drawn here from the same recipe (phase 6 follow-up); the rest play their closest plain movement.
  const [recipe, setRecipe] = useState(null);
  const [pic, setPic] = useState("dark");
  const [showing, setShowing] = useState("");
  const [run, setRun] = useState(0);
  const want = show?.real ? show.value : "";
  useEffect(() => {
    setRecipe(null);
    if (!want) return undefined;
    let live = true;
    loadRecipes(show.area).then((all) => live && setRecipe(all[want] || null)).catch(() => {});
    return () => { live = false; };
  }, [want]);
  const seconds = recipe ? (Number(showing) || ownSeconds(recipe)) : 0;
  const tooShort = Boolean(recipe) && !longEnough(recipe, seconds);
  const drawn = recipe && !tooShort;
  const cls = ["preview-stage", paused ? "is-paused" : "", replaying ? "is-replaying" : ""].filter(Boolean).join(" ");
  return (
    <article class={cls} aria-label="Broadcast preview" data-logo-corner={cornerAttr(p.corner)}>
      <div class="preview-stage__head"><h2 class="preview-stage__title">{title}</h2><span class="chip">16:9 safe area shown</span></div>
      <div class="preview-stage__frame">
        <div class="preview-stage__safe-area" aria-hidden="true" />
        {p.logo && !(drawn && recipe.area === "during_show") && (
          <div class="preview-stage__logo" aria-hidden="true" style={{ opacity: p.opacity, fontSize: `${p.size * 0.45}cqw`, background: p.plate ? "rgb(0 0 0 / 0.55)" : "transparent" }}>
            {p.logo}{p.label && <span class="studio-logo-label"> {p.label}</span>}{p.clock && <span class="studio-logo-label"> 20:04</span>}
          </div>
        )}
        {drawn ? <RecipeFrame recipe={recipe} shown={seconds} pic={pic} look={show.look} logoAt={show.look.logo_at} play={!paused && !still} run={run} />
          : show ? <Thumb move={show.move} video={show.video} look={show.look} play={!paused && !still} big />
          : p.caption && <div class="preview-stage__caption" aria-hidden="true">{p.caption}</div>}
        <div class="preview-stage__corners" role="group" aria-label="Logo corner">
          {CORNER_KEYS.map((c) => (
            <button type="button" key={c} class="preview-stage__corner" data-corner={cornerAttr(c)} aria-pressed={p.corner === c ? "true" : "false"} aria-label={`Place logo ${cornerWords(c)}`} onClick={() => onCorner(c)}>
              <span aria-hidden="true">{ARROWS[c]}</span>
            </button>
          ))}
        </div>
      </div>
      <div class="preview-stage__moments" role="group" aria-label="Preview moment">
        {MOMENTS.map((m) => (
          <button type="button" key={m.id} class="filter-chip" aria-pressed={moment === m.id ? "true" : "false"} onClick={() => onMoment(m)}>{m.label}</button>
        ))}
      </div>
      {show?.real && (
        <div class="preview-stage__drawn">
          <div class="preview-stage__pic" role="group" aria-label="Programme picture">
            {[["dark", "Dark picture"], ["light", "Light picture"]].map(([v, w]) => (
              <button type="button" key={v} class="filter-chip" aria-pressed={pic === v ? "true" : "false"} onClick={() => setPic(v)}>{w}</button>
            ))}
          </div>
          <div class="field preview-stage__showing">
            <label for="pv-showing">Showing</label>
            <select class="select" id="pv-showing" value={showing} disabled={!recipe} onChange={(e) => { setShowing(e.currentTarget.value); setRun((n) => n + 1); }}>
              <option value="">{recipe ? `As drawn, ${ownSeconds(recipe)} seconds` : "As drawn"}</option>
              {SHOWINGS.map((n) => <option key={n} value={n}>{n} seconds</option>)}
            </select>
          </div>
        </div>
      )}
      {show?.real && <div class="preview-stage__short" role="status">{tooShort && <p>{shortNote(recipe, seconds, MOVE_WORDS[show.move] || "movement")}</p>}</div>}
      {note && <p class="preview-stage__note">{note}</p>}
      <div class="preview-stage__bar">
        <div class="preview-stage__controls">
          <button type="button" class="btn" aria-pressed={paused ? "true" : "false"} onClick={onPause}>Pause motion</button>
          <button type="button" class="btn" onClick={() => { setRun((n) => n + 1); onReplay(); }}>Replay preview</button>
        </div>
        <p class="preview-stage__status" role="status">{status}</p>
      </div>
    </article>
  );
}

const TEXT_SIZES = ["100", "125", "150", "175"];

// Display preferences: the design system's four looks (light, dark, and each with high contrast), text size, spacing, motion and shadows.
export function DisplayMenu({ prefs, open, onToggle, onChange, onReset, buttonRef }) {
  const radio = (name, value, label, checked) => (
    <label class="radio"><input type="radio" name={`pref-${name}`} value={value} checked={checked} onChange={() => onChange({ [name]: value })} /><span>{label}</span></label>
  );
  return (
    <div class="popover-wrap studio-display">
      <button type="button" class="btn" ref={buttonRef} aria-expanded={open ? "true" : "false"} aria-controls="display-panel" onClick={onToggle}>Display preferences</button>
      <div id="display-panel" class="popover" hidden={!open} role="group" aria-label="Display preferences" onKeyDown={(e) => e.key === "Escape" && onToggle(true)}>
        <div class="popover__body stack-3">
        <fieldset class="field"><legend>Theme</legend>
          {radio("theme", "light", "Light", prefs.theme === "light")}
          {radio("theme", "dark", "Dark", prefs.theme === "dark")}
          {radio("theme", "system", "Match my device", prefs.theme === "system")}
        </fieldset>
        <label class="switch"><span class="check__text"><strong>High contrast</strong></span><input type="checkbox" role="switch" checked={prefs.contrast} onChange={(e) => onChange({ contrast: e.currentTarget.checked })} /></label>
        <fieldset class="field"><legend>Text size</legend>
          {TEXT_SIZES.map((s) => radio("text", s, `${s}%`, prefs.text === s))}
        </fieldset>
        <label class="switch"><span class="check__text"><strong>Wider spacing</strong></span><input type="checkbox" role="switch" checked={prefs.spacing} onChange={(e) => onChange({ spacing: e.currentTarget.checked })} /></label>
        <fieldset class="field"><legend>Motion</legend>
          {radio("motion", "device", "Match my device", prefs.motion === "device")}
          {radio("motion", "on", "Keep still", prefs.motion === "on")}
          {radio("motion", "off", "Allow movement", prefs.motion === "off")}
        </fieldset>
        <label class="switch"><span class="check__text"><strong>Drop shadows</strong></span><input type="checkbox" role="switch" checked={prefs.shadows} onChange={(e) => onChange({ shadows: e.currentTarget.checked })} /></label>
        </div>
        <div class="popover__foot"><button type="button" class="btn btn--quiet" onClick={onReset}>Reset display preferences</button></div>
      </div>
    </div>
  );
}
