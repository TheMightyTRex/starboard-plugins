// Set up a channel or network (DASH-854): Branding, Breaks, and Sound and subtitles. Each shows its few choices as option cards, and the
// design system's More rows part (Show more settings) adds that step's fuller
// settings: the studio's own fields and choices (PlainRow), so nothing here is a second version of a setting. A value only counts
// while the switch is on.
import { PlainRow } from "./parts.jsx";

function Cards({ name, legend, rows, value, onChange, error }) {
  return (
    <fieldset class="option-cards" aria-describedby={error ? `${name}-err` : undefined}><legend class="visually-hidden">{legend}</legend>
      {error && <p class="field-error" id={`${name}-err`}>{error}</p>}
      {rows.map((x, i) => (
        <label class="option-card" key={x.value}><input type="radio" name={name} id={`${name}-${i}`} value={x.value} checked={value === x.value} onChange={() => onChange(x.value)} />
          <strong>{x.label}</strong>{x.hint ? <small>{x.hint}</small> : null}</label>))}
    </fieldset>
  );
}

// The design system's More rows part: the switch stays in place, so focus never moves, and the change is said in a status.
export function MoreRows({ id, on, onToggle, hint, count, children }) {
  return (
    <div class="more">
      <div class="more__switch"><label class="switch"><span class="check__text"><strong>Show more settings</strong><span class="check__hint" id={`${id}-h`}>{hint}</span></span>
        <input type="checkbox" role="switch" id={id} checked={on} aria-describedby={`${id}-h`} onChange={(e) => onToggle(e.currentTarget.checked)} /></label></div>
      <p class="visually-hidden" role="status">{on ? `More settings shown: ${count}` : ""}</p>
      {on && <div class="stack-4" data-more>{children}</div>}
    </div>
  );
}

// A field of the studio's own (studiopage.FIELDS) for the more settings: a choice, a switch or a whole number.
function MoreField({ f, value, onChange }) {
  const id = `su-more-${f.key}`;
  if (f.kind === "choice") return <PlainRow id={id} label={f.label} hint={f.hint} value={value ?? ""} choices={[{ value: "", label: "As the network sets it" }, ...f.choices]} onChange={(v) => onChange(v || undefined)} />;
  if (f.kind === "switch") {
    return <PlainRow id={id} label={f.label} hint={f.hint} value={value === undefined ? "" : value ? "on" : "off"} choices={[{ value: "", label: "As the network sets it" }, { value: "on", label: "On" }, { value: "off", label: "Off" }]}
      onChange={(v) => onChange(v === "" ? undefined : v === "on")} />;
  }
  return (
    <div class="field studio-field"><label for={id}>{f.label}</label>
      <div class="input-group"><input class="input" id={id} type="number" min={f.min} max={f.max} step="1" value={value ?? ""} placeholder="As the network sets it" aria-describedby={f.hint ? `${id}-h` : undefined}
        onInput={(e) => onChange(e.currentTarget.value === "" ? undefined : Number.parseInt(e.currentTarget.value, 10))} />{f.unit && <span class="input-unit" aria-hidden="true">{f.unit}</span>}</div>
      {f.hint && <p class="hint" id={`${id}-h`}>{f.hint}</p>}
    </div>
  );
}

const without = (o, k, v) => { const c = { ...o }; if (v === undefined) delete c[k]; else c[k] = v; return c; };

export function BrandingStep({ spec, value, showMore, onChange, onMore, network, error }) {
  const packs = network ? spec.network_packs : spec.channel_packs;
  const fields = spec.branding_fields.filter((f) => f.section === "branding" && f.key !== "dog_kind" && f.key !== "dog_corner");
  return (
    <div class="stack-4">
      <Cards name="su-brand" legend="Branding" rows={packs} value={value.pack} error={error} onChange={(v) => onChange({ ...value, pack: v })} />
      <div class="studio-row">
        <PlainRow id="su-corner" label="Corner logo" value={value.corner} choices={network ? spec.corners.filter((c) => c.value) : spec.corners} onChange={(v) => onChange({ ...value, corner: v })} />
        {!network && <PlainRow id="su-colour" label="Channel colour" value={value.colour} choices={[{ value: "", label: "Chosen for you" }, ...spec.colours]} onChange={(v) => onChange({ ...value, colour: v })} />}
      </div>
      <MoreRows id="su-brand-adv" on={showMore} onToggle={onMore} count={fields.length} hint="The size, place, opacity and overlays of the corner logo, as in Branding and overlays.">
        {fields.map((f) => <MoreField key={f.key} f={f} value={value.more[f.key]} onChange={(v) => onChange({ ...value, more: without(value.more, f.key, v) })} />)}
      </MoreRows>
    </div>
  );
}

export function BreaksStep({ spec, value, showMore, onChange, onMore, error }) {
  const chosen = spec.breaks.find((b) => b.value === value.choice) || spec.breaks[0];
  return (
    <div class="stack-4">
      <Cards name="su-breaks" legend="Breaks" rows={spec.breaks} value={value.choice} error={error} onChange={(v) => onChange({ choice: v, more: {} })} />
      <MoreRows id="su-breaks-adv" on={showMore} onToggle={onMore} count={2} hint="How long breaks are between programmes and inside them. What plays in each break is in Breaks in the studio.">
        <div class="studio-row">
          {[["break_seconds", "Break between programmes"], ["mid_break_seconds", "Breaks inside programmes"]].map(([k, label]) => (
            <PlainRow key={k} id={`su-more-${k}`} label={label} value={value.more[k] ?? chosen.set[k]} choices={spec.timing[k]} onChange={(v) => onChange({ ...value, more: { ...value.more, [k]: v } })} />))}
        </div>
      </MoreRows>
    </div>
  );
}

export function SoundStep({ spec, value, showMore, onChange, onMore, error }) {
  const chosen = spec.sound.find((b) => b.value === value.choice) || spec.sound[0];
  return (
    <div class="stack-4">
      <Cards name="su-sound" legend="Sound and subtitles" rows={spec.sound} value={value.choice} error={error} onChange={(v) => onChange({ choice: v, more: {} })} />
      <MoreRows id="su-sound-adv" on={showMore} onToggle={onMore} count={3} hint="The sound track, the subtitles and their language, as one rule in Sound and subtitles.">
        <div class="studio-row">
          {[["audio", "Sound track"], ["subs", "Subtitles"], ["sub_lang", "Subtitle language"]].map(([k, label]) => (
            <PlainRow key={k} id={`su-more-${k}`} label={label} value={value.more[k] ?? chosen.rule[k]} choices={spec.playback[k]} onChange={(v) => onChange({ ...value, more: { ...value.more, [k]: v } })} />))}
        </div>
      </MoreRows>
    </div>
  );
}
