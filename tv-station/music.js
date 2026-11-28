/* Music for your channel (0.20.0): the chooser, the part of a track for a short title clip, Export with the music I use, and the Music credits
   page. A wizard in the design system's classes (docs/WIZARD.md): a step count, a heading that takes focus on each step, GOV.UK style errors
   (a summary that takes focus, the same words under the field), and Check your answers before anything is kept. For a computer screen. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const app = $("app"), said = $("said"), themeSel = $("theme");
  const base = location.pathname.replace(/\/music(\/credits)?\/?$/, "");
  const page = document.body.dataset.page;
  const paint = (v) => { document.documentElement.dataset.theme = v === "dark" ? "dark" : "light"; document.documentElement.classList.toggle("pref-contrast", v === "contrast"); };
  let theme = "";
  try { theme = localStorage.getItem("tvbreaks-theme") || ""; } catch { /* a private window */ }
  if (!theme) theme = matchMedia("(prefers-contrast: more)").matches ? "contrast" : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  themeSel.value = theme; paint(theme);
  themeSel.addEventListener("change", () => { paint(themeSel.value); try { localStorage.setItem("tvbreaks-theme", themeSel.value); } catch { /* private */ } });

  const h = (tag, attrs, ...kids) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v == null) continue;
      if (k === "on") for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
      else if (k === "text") el.textContent = v;
      else if (k in el && k !== "list" && k !== "style") el[k] = v;
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(kid));
    return el;
  };
  const say = (t) => { said.textContent = ""; setTimeout(() => { said.textContent = t; }, 30); };
  const mmss = (s) => { s = Math.round(s); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const parse = (t) => { const m = /^\s*(\d{1,3}):([0-5]\d)\s*$/.exec(String(t)); return m ? (+m[1]) * 60 + (+m[2]) : null; };
  const secs = (s) => `${Math.round(s)} second${Math.round(s) === 1 ? "" : "s"}`;
  const notice = (tone, title, lines) => h("div", { class: "notice", "data-tone": tone, role: tone === "danger" ? "alert" : null }, h("span", { "aria-hidden": "true" }),
    h("div", { class: "notice__body" }, title ? h("p", { class: "notice__title" }, title) : null, lines.map((l) => (typeof l === "string" ? h("p", {}, l) : l))));
  async function api(path, opts) {
    const r = await fetch(`${base}/${path}`, opts);
    let body = {};
    try { body = await r.json(); } catch { /* not JSON */ }
    if (!r.ok) { const e = new Error(body.error || `The plug-in answered ${r.status}`); e.fields = body.fields; throw e; }
    return body;
  }
  const op = (body) => api("music/api/op", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

  // One player for the whole page: a track, or the chosen part of it with the fades the cut will have.
  const audio = new Audio();
  let playing = { ref: "", timer: 0 };
  function stop(note) {
    audio.pause(); clearInterval(playing.timer);
    audio.volume = 1;
    if (playing.ref) { playing.ref = ""; if (note) say(note); render(false, true); }
  }
  audio.addEventListener("ended", () => stop("Finished"));
  function play(card, from, to) {
    if (playing.ref === card.ref) return stop("Stopped");
    stop();
    audio.src = `${base}/${card.audio}&channel=${encodeURIComponent(S.data.cid)}`;
    playing.ref = card.ref;
    audio.addEventListener("loadedmetadata", () => { if (from) audio.currentTime = from; }, { once: true });
    audio.play().then(() => say(`Playing ${card.title}${to ? `, from ${mmss(from)} to ${mmss(to)}` : ""}`)).catch(() => stop("This browser could not play that track"));
    if (to) {
      playing.timer = setInterval(() => {
        const t = audio.currentTime;
        audio.volume = Math.max(0, Math.min(1, (t - from) / 0.25, (to - t) / 0.5));
        if (t >= to) stop("Finished");
      }, 40);
    }
    render(false, true);
  }

  const S = { data: null, partKey: "", step: "purpose", purpose: "ident", track: "", clip: "*", from: "0:00", to: "", fit: "fade", errors: [], browse: false,
    filter: { mood: "", tempo: "", loop: false }, error: "", note: "", exported: null, peaks: null };
  const order = () => (S.purpose === "ident" ? ["purpose", "track", "part", "check"] : ["purpose", "track", "check"]);
  const titles = { purpose: "What is the music for?", track: "Choose a track", part: "Choose the part of the track", check: "Check your answers" };
  const cardOf = (ref) => [...S.data.pack_tracks, ...S.data.all_tracks, ...S.data.mine].find((c) => c.ref === ref);
  const clipLen = () => { const d = S.data.idents; const list = S.clip === "*" ? d : d.filter((i) => i.file === S.clip); return list.length ? Math.min(...list.map((i) => i.dur)) : 0; };

  async function load(cid) {
    S.data = await api(`music/api/state${cid ? `?channel=${encodeURIComponent(cid)}` : ""}`);
    if (!S.data.pack || !S.data.pack.has_idents) S.purpose = "trailer";
  }
  const take = (o) => { S.data = o; if (o.said) { S.note = o.said; say(o.said); } if (o.export) S.exported = o.export; };

  function go(step, focusError) { stop(); S.step = step; S.errors = []; S.error = ""; render(true); if (focusError) focusErrors(); }
  function move(by) { const list = order(); go(list[Math.max(0, Math.min(list.length - 1, list.indexOf(S.step) + by))]); }
  function focusErrors() { const el = $("error-summary"); if (el) el.focus(); }
  const errFor = (field) => S.errors.find((e) => e.field === field);

  function summary() {
    if (!S.errors.length && !S.error) return null;
    return h("div", { class: "error-summary", id: "error-summary", tabindex: "-1", role: "alert", "aria-labelledby": "error-h" },
      h("h3", { id: "error-h" }, S.error ? "That did not work" : "There is a problem"),
      S.error ? h("p", {}, S.error) : h("ul", {}, S.errors.map((e) => h("li", {}, h("a", { href: `#${e.field}`, on: { click: (ev) => { ev.preventDefault(); const f = $(e.field); if (f) f.focus(); } } }, e.message)))));
  }
  function fieldError(field) {
    const e = errFor(field);
    return e ? h("p", { class: "field-error", id: `${field}-err` }, h("span", { class: "visually-hidden" }, "Error: "), e.message) : null;
  }

  function frame(body, foot) {
    const list = order(), i = list.indexOf(S.step), n = list.length, title = titles[S.step];
    return h("div", { class: "wizard-main" },
      h("div", { class: "meter wizard-progress" }, h("div", { class: "meter__label" }, h("span", {}, `Choose music · step ${i + 1} of ${n} · ${title}`), h("span", { class: "numeric" }, i + 1 === n ? "Last step" : `${n - i - 1} to go`)),
        h("div", { class: "progress", role: "progressbar", "aria-label": "Progress through choosing music", "aria-valuemin": "1", "aria-valuemax": String(n), "aria-valuenow": String(i + 1),
          "aria-valuetext": `Step ${i + 1} of ${n}: ${title}` }, h("span", { style: `width:${Math.round(((i + 1) / n) * 100)}%` }))),
      h("div", { class: "wizard" }, h("div", { class: "stack-4" }, summary(), h("h2", { tabindex: "-1", id: "step-h" }, title), body), foot));
  }
  function foot(next, label, canNext = true) {
    const first = order().indexOf(S.step) === 0;
    return h("div", { class: "wizard__foot" }, next ? h("button", { class: "btn btn--primary", type: "button", disabled: !canNext, on: { click: next } }, label || "Continue") : null,
      first ? null : h("button", { class: "btn", type: "button", on: { click: () => move(-1) } }, "Back"));
  }

  // 1 What is the music for
  function purposeStep() {
    const idents = S.data.pack && S.data.pack.has_idents;
    const opts = [["ident", "A short title clip", idents ? "Replace the sound of the short title clips in this channel's branding with a part of a track." : "This channel's branding has no short title clips."],
      ["trailer", "Coming-up trailers", "Add a track the trailers may play under the programme. The whole track plays, over and over."]];
    const body = [h("fieldset", { class: "option-cards" }, h("legend", { class: "visually-hidden" }, "What the music is for"),
      opts.map(([v, t, d]) => h("label", { class: "option-card" }, h("input", { type: "radio", name: "purpose", value: v, checked: v === S.purpose, disabled: v === "ident" && !idents,
        on: { change: () => { S.purpose = v; } } }), h("strong", {}, t), h("small", {}, d))))];
    return frame(body, foot(() => move(1), "Continue"));
  }

  // 2 Choose a track
  function chips(c) {
    return h("span", { class: "chips" }, c.state ? h("span", { class: "chip" }, c.state) : null, (c.mood || []).map((m) => h("span", { class: "chip" }, m[0].toUpperCase() + m.slice(1))),
      c.tempo ? h("span", { class: "chip" }, `${c.tempo[0].toUpperCase()}${c.tempo.slice(1)} tempo`) : null, c.dur ? h("span", { class: "chip" }, `${secs(c.dur)}`) : null,
      c.loop ? h("span", { class: "chip" }, "Loops") : null, c.own_use ? h("span", { class: "chip" }, "For your own use only") : null);
  }
  function trackCard(c) {
    const missing = c.kind === "missing";
    const id = `t-${c.ref.replace(/[^a-z0-9]+/gi, "-")}`;
    const on = playing.ref === c.ref;
    return h("div", { class: "track" + (missing ? " track--missing" : "") },
      h("label", { class: "option-card", for: id }, h("input", { type: "radio", name: "track", id, value: c.ref, checked: c.ref === S.track, disabled: missing, on: { change: () => { S.track = c.ref; S.peaks = null; S.partKey = ""; } } }),
        h("strong", {}, c.title), h("small", {}, c.maker ? `${c.maker}${c.from_pack ? ", made for " + c.from_pack.replace(/-/g, " ") : ""}` : (c.from_pack ? `Made for ${c.from_pack.replace(/-/g, " ")}` : "")),
        chips(c), h("small", { class: "credit" }, c.credit ? `Credit: ${c.credit.replace(/\n/g, " ")}` : "")),
      missing ? null : h("button", { class: "btn btn--compact", type: "button", "aria-pressed": on ? "true" : "false", on: { click: () => play(c) } }, on ? "Stop" : "Play", h("span", { class: "visually-hidden" }, ` ${c.title}`)));
  }
  function filtered() {
    const f = S.filter, ok = (c) => (!f.mood || (c.mood || []).includes(f.mood)) && (!f.tempo || c.tempo === f.tempo) && (!f.loop || c.loop);
    return [...S.data.all_tracks, ...S.data.mine].filter(ok);
  }
  function trackStep() {
    const d = S.data, own = d.pack_tracks.length;
    const f = S.filter;
    const sel = (key, label, options) => h("div", { class: "field" }, h("label", { for: `f-${key}` }, label),
      h("select", { class: "select", id: `f-${key}`, on: { change: (e) => { f[key] = e.target.value; render(false, true, `f-${key}`); say(`${filtered().length} tracks match.`); } } },
        h("option", { value: "" }, "Any"), options.map(([v, t]) => h("option", { value: v, selected: f[key] === v }, t))));
    const list = filtered();
    const browse = S.browse ? h("div", { id: "browse", class: "stack-3" },
      h("div", { class: "filters" }, sel("mood", "Mood", d.moods.map((m) => [m, m[0].toUpperCase() + m.slice(1)])), sel("tempo", "Tempo", d.tempos.map((m) => [m, m[0].toUpperCase() + m.slice(1)])),
        h("label", { class: "check" }, h("input", { type: "checkbox", id: "f-loop", checked: f.loop, on: { change: (e) => { f.loop = e.target.checked; render(false, true, "f-loop"); say(`${filtered().length} tracks match.`); } } }), "Only tracks that loop")),
      h("p", { id: "count" }, `${list.length} track${list.length === 1 ? "" : "s"} match${list.length === 1 ? "es" : ""}.`),
      h("fieldset", { class: "tracks" }, h("legend", {}, "All tracks"), list.length ? list.map(trackCard) : h("p", { class: "muted" }, "No track matches. Turn off a filter."))) : null;
    const body = [
      d.pack ? null : notice("info", "This channel has no branding", ["You can still choose music for the coming-up trailers, from the pool or your own."]),
      h("fieldset", { class: "tracks" }, h("legend", {}, d.pack ? `${d.pack.name}: this pack's tracks` : "Tracks"),
        own ? d.pack_tracks.map(trackCard) : h("p", { class: "muted" }, "This pack suggests no tracks. Browse all tracks.")),
      h("div", { class: "row" }, h("button", { class: "btn", type: "button", id: "browse-btn", "aria-expanded": S.browse ? "true" : "false", "aria-controls": "browse",
        on: { click: () => { S.browse = !S.browse; render(false, true, "browse-btn"); } } }, "Browse all tracks")),
      browse,
      d.pool.tracks === 0 ? notice("info", "No music pool yet", ["Add a pool volume below. Until then only the pack's own music is here."]) : null];
    return frame(body, foot(() => {
      if (!S.track || !cardOf(S.track)) {
        const first = app.querySelector("input[name=track]:not([disabled])");
        S.errors = [{ field: first ? first.id : "step-h", message: S.track ? "Choose a track that is installed" : "Choose a track" }];
        render(false, false); return focusErrors();
      }
      move(1);
    }, "Continue"));
  }

  // 3 The part of the track
  function partStep() {
    const c = cardOf(S.track), d = S.data, clip = clipLen(), track = c ? c.dur : 0;
    const key = `${S.track}|${S.clip}`;
    if (S.partKey !== key) {  // the first time here for this track and clip: what was saved before (Run again), else the whole clip length
      const saved = d.uses.find((u) => u.pack_file === S.clip && u.track === S.track);
      if (saved) { S.from = saved.from_words; S.to = saved.to_words; S.fit = saved.fit || "fade"; }
      else { const end = Math.min(Math.floor(track), Math.round(clip)); S.from = mmss(Math.max(0, end - Math.round(clip))); S.to = mmss(end); S.fit = "fade"; }
      S.partKey = key;
    }
    const fe = errFor("from"), te = errFor("to"), ge = errFor("fit");
    const part = (() => { const a = parse(S.from), b = parse(S.to); return a != null && b != null && b > a ? b - a : null; })();
    const fitNeeded = part != null && part < clip - 0.05;
    const slider = (id, label, val, on) => h("input", { type: "range", id: `${id}-range`, min: "0", max: String(Math.floor(track)), step: "1", value: String(val ?? 0), "aria-label": label, class: "range", on: { input: on } });
    const fromSec = parse(S.from), toSec = parse(S.to);
    const wave = h("canvas", { id: "wave", width: "960", height: "120", role: "img", "aria-label": waveWords(c, fromSec, toSec) });
    const body = [
      h("p", { class: "muted" }, `${c ? c.title : "The track"} is ${secs(track)} long. The clip it goes with is ${secs(clip)} long. Enter the part as minutes and seconds, for example 0:12.`),
      d.idents.length > 1 ? h("div", { class: "field" }, h("label", { for: "clip" }, "Which short title clips"), h("select", { class: "select", id: "clip", on: { change: (e) => { S.clip = e.target.value; S.partKey = ""; render(false, true, "clip"); } } },
        h("option", { value: "*", selected: S.clip === "*" }, "Every short title clip in the pack"), d.idents.map((i) => h("option", { value: i.file, selected: S.clip === i.file }, i.file)))) : null,
      wave,
      h("div", { class: "times" },
        h("div", { class: "field" + (fe ? " field--error" : "") }, h("label", { for: "from" }, "From"), h("p", { class: "hint", id: "from-hint" }, "Minutes and seconds, for example 0:12"), fieldError("from"),
          h("input", { class: "input", id: "from", type: "text", inputMode: "numeric", autocomplete: "off", value: S.from, "aria-describedby": "from-hint" + (fe ? " from-err" : ""), "aria-invalid": fe ? "true" : null,
            on: { change: (e) => { S.from = e.target.value; render(false, true, "from"); } } }),
          slider("from", "From, slider in seconds", fromSec, (e) => { S.from = mmss(+e.target.value); $("from").value = S.from; redraw(); })),
        h("div", { class: "field" + (te ? " field--error" : "") }, h("label", { for: "to" }, "To"), h("p", { class: "hint", id: "to-hint" }, "Minutes and seconds, for example 0:17"), fieldError("to"),
          h("input", { class: "input", id: "to", type: "text", inputMode: "numeric", autocomplete: "off", value: S.to, "aria-describedby": "to-hint" + (te ? " to-err" : ""), "aria-invalid": te ? "true" : null,
            on: { change: (e) => { S.to = e.target.value; render(false, true, "to"); } } }),
          slider("to", "To, slider in seconds", toSec, (e) => { S.to = mmss(+e.target.value); $("to").value = S.to; redraw(); }))),
      h("p", { id: "part-words", class: "muted" }, part != null ? `The part is ${secs(part)} long. The clip is ${secs(clip)}.` : "Enter From and To to see how long the part is."),
      h("div", { class: "row" },
        h("button", { class: "btn", type: "button", id: "play-part", on: { click: playPart } }, playing.ref === `part:${S.track}` ? "Stop" : "Play the chosen part"),
        h("button", { class: "btn", type: "button", id: "whole", on: { click: wholeClip } }, "Use the whole clip length")),
      fitNeeded ? h("fieldset", { class: "field" + (ge ? " field--error" : "") }, h("legend", {}, "The part is shorter than the clip. What should happen then?"), fieldError("fit"),
        [["fade", "Fade out and stay quiet", "The part fades out and the clip finishes in silence."], ["repeat", "Repeat the part", "The part plays again until the clip ends."]].map(([v, t, desc]) =>
          h("label", { class: "option-card" }, h("input", { type: "radio", name: "fit", value: v, checked: S.fit === v, on: { change: () => { S.fit = v; } } }), h("strong", {}, t), h("small", {}, desc)))) : null];
    queueMicrotask(() => { redraw(); loadPeaks(c); });
    return frame(body, foot(continuePart, "Continue"));
  }
  function waveWords(c, a, b) { return `Waveform of ${c ? c.title : "the track"}.` + (a != null && b != null && b > a ? ` The chosen part is from ${a} seconds to ${b} seconds.` : " No part is chosen yet."); }
  function wholeClip() {
    const c = cardOf(S.track), clip = clipLen(), last = Math.floor(c.dur);
    const end = Math.min(last, Math.round(clip));
    S.from = mmss(Math.max(0, end - Math.round(clip))); S.to = mmss(end); S.errors = [];
    render(false, true, "whole"); say(`From ${S.from} to ${S.to}`);
  }
  async function loadPeaks(c) {
    if (!c || S.peaks || !window.AudioContext) return;
    try {
      const r = await fetch(`${base}/${c.audio}&channel=${encodeURIComponent(S.data.cid)}`);
      const ctx = new AudioContext();
      const buf = await ctx.decodeAudioData(await r.arrayBuffer());
      const ch0 = buf.getChannelData(0), n = 480, step = Math.floor(ch0.length / n), out = [];
      for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step; j < (i + 1) * step; j += 16) m = Math.max(m, Math.abs(ch0[j])); out.push(m); }
      S.peaks = out; ctx.close(); redraw();
    } catch { /* the picture is a help only: the times work without it */ }
  }
  function redraw() {
    const cv = $("wave"); if (!cv) return;
    const c = cardOf(S.track), g = cv.getContext("2d"), w = cv.width, hgt = cv.height, st = getComputedStyle(document.documentElement);
    const ink = st.getPropertyValue("--color-text-muted").trim() || "#667", hi = st.getPropertyValue("--color-accent").trim() || "#36c";
    g.clearRect(0, 0, w, hgt);
    const a = parse(S.from), b = parse(S.to), dur = c ? c.dur : 0;
    if (a != null && b != null && b > a && dur) { g.globalAlpha = 0.18; g.fillStyle = hi; g.fillRect(a / dur * w, 0, (b - a) / dur * w, hgt); g.globalAlpha = 1; g.strokeStyle = hi; g.lineWidth = 3; g.strokeRect(a / dur * w, 1, (b - a) / dur * w, hgt - 2); }
    g.fillStyle = ink;
    const p = S.peaks || new Array(480).fill(0.02);
    p.forEach((v, i) => { const x = i / p.length * w, hh = Math.max(2, v * hgt * 0.9); g.fillRect(x, (hgt - hh) / 2, w / p.length - 1, hh); });
    cv.setAttribute("aria-label", waveWords(c, a, b));
  }
  function playPart() {
    const a = parse(S.from), b = parse(S.to), c = cardOf(S.track);
    S.errors = []; const bad = check(a, b, c);
    if (bad.length) { S.errors = bad; render(false, true); focusErrors(); return; }
    const ref = `part:${S.track}`;
    if (playing.ref === ref) return stop("Stopped");
    play({ ...c, ref }, a, b); playing.ref = ref;
  }
  // The same checks as the plug-in's (trim.py), so a mistake is told before the trip; the plug-in checks again on Save.
  function check(a, b, c) {
    const e = [], last = Math.floor(c.dur), clip = Math.round(clipLen());
    if (!S.from.trim()) e.push({ field: "from", message: "Enter a From time" }); else if (a == null) e.push({ field: "from", message: "Enter From as minutes and seconds, for example 0:12" });
    if (!S.to.trim()) e.push({ field: "to", message: "Enter a To time" }); else if (b == null) e.push({ field: "to", message: "Enter To as minutes and seconds, for example 0:12" });
    if (a != null && a >= last) { e.push({ field: "from", message: `From must be before the end of the track, ${mmss(last)}` }); a = null; }
    if (b != null && b > last) { e.push({ field: "to", message: `To must be ${mmss(last)} or earlier, the end of the track` }); b = null; }
    if (a != null && b != null) {
      if (b <= a) e.push({ field: "to", message: `To must be after From, which is ${mmss(a)}` });
      else if (b - a < 2) e.push({ field: "to", message: `The part must be at least 2 seconds long. Make To ${mmss(a + 2)} or later` });
      else if (b - a > clip) e.push({ field: "to", message: `The part must be no longer than the ${clip} second clip. Make To ${mmss(a + clip)} or earlier` });
    }
    return e;
  }
  function continuePart() {
    const a = parse(S.from), b = parse(S.to), c = cardOf(S.track);
    S.errors = check(a, b, c);
    if (S.errors.length) { render(false, true); return focusErrors(); }
    if (b - a < clipLen() - 0.05 && S.fit === "repeat" && clipLen() > (b - a) * 5 + 1e-6) {
      S.errors = [{ field: "fit", message: "Choose a longer part, or fade out: the clip is more than 5 times as long as the part" }]; render(false, true); return focusErrors();
    }
    move(1);
  }

  // 4 Check your answers
  function checkStep() {
    const c = cardOf(S.track), ident = S.purpose === "ident";
    const a = parse(S.from), b = parse(S.to), part = ident ? b - a : 0;
    const change = ident ? `Changes: part from ${mmss(a)} to ${mmss(b)}, ${part < clipLen() - 0.05 && S.fit === "repeat" ? "repeated to fill the clip, " : ""}fades added.` : "";
    const rows = [["What it is for", ident ? "A short title clip" : "Coming-up trailers", "purpose"], ["Track", c ? c.title : "", "track"]];
    if (ident) rows.push(["Which clips", S.clip === "*" ? "Every short title clip in the pack" : S.clip, "part"], ["The part", `From ${mmss(a)} to ${mmss(b)}, ${secs(part)}`, "part"]);
    if (ident && part < clipLen() - 0.05) rows.push(["When the part is shorter", S.fit === "repeat" ? "Repeat the part" : "Fade out and stay quiet", "part"]);
    const body = [h("dl", { class: "answers" }, rows.map(([t, v, step]) => h("div", { class: "answers__row" }, h("dt", {}, t), h("dd", {}, h("span", {}, v),
      h("button", { class: "btn btn--quiet btn--compact", type: "button", on: { click: () => go(step) } }, "Change", h("span", { class: "visually-hidden" }, ` ${t.toLowerCase()}`)))))),
      h("div", { class: "credit-box" }, h("h3", {}, "The credit this track needs"),
        c && c.credit ? h("p", { class: "credit-lines" }, c.credit.split("\n").join("\n"), change ? "\n" + change : "") : h("p", {}, "This track has no credit line.")),
      c && c.own_use ? notice("warning", "Your own upload", ["This is for your own use only. It is left out when you export the pack with your music."]) : null];
    return frame(body, foot(save, ident ? "Save the changes" : "Use for the trailers"));
  }
  async function save() {
    try {
      take(await (S.purpose === "ident"
        ? op({ action: "save_ident", cid: S.data.cid, pack_file: S.clip, track: S.track, from: S.from, to: S.to, fit: S.fit })
        : op({ action: "add_trailer", cid: S.data.cid, track: S.track })));
      S.step = "purpose"; S.track = ""; S.errors = []; S.error = ""; render(true, false, "saved");
    } catch (e) {
      if (e.fields) { S.errors = e.fields; S.step = "part"; S.error = ""; } else { S.error = e.message; }
      render(true); focusErrors();
    }
  }

  // After the steps: what is used, export, volumes
  function usesSection() {
    const d = S.data;
    const rows = [];
    for (const u of d.uses) rows.push(h("li", {}, h("span", {}, `${u.pack_file === "*" ? "Every short title clip" : u.pack_file}: ${u.title}, from ${u.from_words} to ${u.to_words}${u.missing ? " (not installed)" : ""}`),
      h("button", { class: "btn btn--compact", type: "button", on: { click: () => change({ action: "clear_ident", cid: d.cid, pack_file: u.pack_file }) } }, "Clear", h("span", { class: "visually-hidden" }, ` ${u.pack_file === "*" ? "the music for every short title clip" : u.pack_file}`))));
    for (const t of d.trailers) rows.push(h("li", {}, h("span", {}, `Coming-up trailers: ${t.title}${t.missing ? " (not installed)" : ""}`),
      h("button", { class: "btn btn--compact", type: "button", on: { click: () => change({ action: "remove_trailer", cid: d.cid, track: t.ref }) } }, "Remove", h("span", { class: "visually-hidden" }, ` ${t.title} from the trailers`))));
    return h("section", { "aria-labelledby": "uses-h", class: "card" }, h("h2", { id: "uses-h", tabindex: "-1" }, "Music in use on this channel"),
      rows.length ? h("ul", { class: "plain" }, rows) : h("p", { class: "muted" }, "No music chosen yet. The short title clips play their own sound."),
      h("p", {}, h("a", { href: `${base}/music/credits` }, "Open the Music credits")));
  }
  async function change(body) {
    try { take(await op(body)); render(false); const t = $("uses-h"); if (t) t.focus(); } catch (e) { S.error = e.message; render(false); }
  }
  function exportSection() {
    const d = S.data, ex = S.exported;
    return h("section", { "aria-labelledby": "export-h", class: "card" }, h("h2", { id: "export-h" }, "Export with the music I use"),
      h("p", { class: "muted" }, "Makes a copy of this channel's branding that carries only the tracks you use, with the part you chose baked into each short title clip, and every credit written into its LICENCE.txt. Your own uploads are left out."),
      h("div", { class: "row" }, h("button", { class: "btn", type: "button", id: "export-btn", disabled: !d.pack, on: { click: async () => {
        try { S.exported = null; take(await op({ action: "export", cid: d.cid })); render(false); const l = $("export-result"); if (l) l.focus(); } catch (e) { S.error = e.message; render(false); } } } }, "Export with the music I use")),
      ex ? h("div", { id: "export-result", tabindex: "-1" }, h("p", {}, h("a", { href: `${base}/${ex.link}` }, `Download ${ex.name}`)),
        ex.left_out.length ? notice("warning", "Left out", [h("ul", { class: "notes" }, ex.left_out.map((t) => h("li", {}, t)))]) : null) : null);
  }
  function volumesSection() {
    const d = S.data;
    const pick = h("input", { type: "file", id: "volume", class: "input", accept: ".zip" });
    return h("section", { "aria-labelledby": "vol-h", class: "card" }, h("h2", { id: "vol-h" }, "Music volumes"),
      h("p", { class: "muted" }, `${d.pool.tracks} track${d.pool.tracks === 1 ? "" : "s"} in the pool, ${(d.pool.bytes / 1048576).toFixed(1)} MB. The pool holds up to ${d.pool.most} tracks. Each track is kept once.`),
      d.volumes.length ? h("ul", { class: "plain" }, d.volumes.map((v) => h("li", {}, h("span", {}, `${v.name}, ${v.tracks.length} track${v.tracks.length === 1 ? "" : "s"}`),
        h("button", { class: "btn btn--compact", type: "button", on: { click: () => change({ action: "remove_volume", cid: d.cid, volume: v.id }) } }, "Remove", h("span", { class: "visually-hidden" }, ` ${v.name}`))))) : null,
      h("div", { class: "field" }, h("label", { for: "volume" }, "Add a music volume"), h("p", { class: "hint", id: "volume-hint" }, "A zip made for this page, up to 60 MB. It is checked before anything is kept."), pick),
      h("div", { class: "row" }, h("button", { class: "btn", type: "button", on: { click: async () => {
        if (!pick.files.length) { S.error = "Choose a zip first."; return render(false); }
        try { take(await api("music/api/upload", { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: pick.files[0] })); await load(d.cid); render(false); } catch (e) { S.error = e.message; render(false); } } } }, "Add the volume")));
  }

  function render(focusHeading, keepFocus, focusId, errorsOnly) {
    if (!S.data) return;
    const had = keepFocus && document.activeElement && document.activeElement.id;
    const d = S.data;
    const steps = { purpose: purposeStep, track: trackStep, part: partStep, check: checkStep }[S.step]();
    const saved = focusId === "saved";
    app.replaceChildren(
      h("div", { class: "card" }, h("div", { class: "field" }, h("label", { for: "channel" }, "Channel"),
        h("select", { class: "select", id: "channel", on: { change: async (e) => { await load(e.target.value); S.step = "purpose"; S.track = ""; render(false, true, "channel"); } } },
          d.channels.map((c) => h("option", { value: c.id, selected: c.id === d.cid }, `${c.number ? c.number + " " : ""}${c.name}`)))),
        d.pack ? h("p", { class: "muted" }, `Branding: ${d.pack.name}`) : h("p", { class: "muted" }, "This channel uses plain branding.")),
      ...(d.channels.length ? [saved && S.note ? notice("success", "Saved", [S.note.replace(/^Saved\.\s*/, "")]) : null, steps, usesSection(), exportSection(), volumesSection()]
        : [notice("info", "No channels yet", ["Add a channel in Starboard first."])]).filter(Boolean));
    if (focusHeading && !errorsOnly) { const hd = $("step-h"); if (hd) hd.focus(); }
    if (saved) { const hd = $("uses-h"); if (hd) hd.focus(); }
    const want = focusId || had;
    if (want && !focusHeading) { const el = $(want); if (el) el.focus(); }
  }

  // The Music credits page
  async function creditsPage() {
    const o = await api("music/api/credits");
    const copy = async (text, label) => {
      try { await navigator.clipboard.writeText(text); say(`${label} copied`); } catch { const t = h("textarea", { readOnly: true }, text); document.body.append(t); t.select(); try { document.execCommand("copy"); say(`${label} copied`); } catch { say("Copy did not work. Select the text and copy it"); } t.remove(); }
    };
    if (!o.rows.length) return app.replaceChildren(h("div", { class: "card" }, h("p", {}, "No music is in use yet. Choose music on "), h("a", { href: `${base}/music` }, "Music for your channel")));
    app.replaceChildren(
      h("div", { class: "row" }, h("button", { class: "btn btn--primary", type: "button", on: { click: () => copy(o.text, "All the credits") } }, "Copy all the credits"),
        h("a", { class: "btn", href: `${base}/music/credits.txt` }, "Open as plain text")),
      h("ul", { class: "plain credit-list" }, o.rows.map((r, i) => h("li", { class: "card" }, h("h2", { class: "h3" }, r.title), h("p", { class: "muted" }, `Used in: ${r.where.join("; ")}`),
        r.own_use ? h("p", {}, r.credit) : h("p", { class: "credit-lines", id: `c${i}` }, [r.credit, ...r.changes].join("\n")),
        r.own_use ? null : h("button", { class: "btn btn--compact", type: "button", on: { click: () => copy([r.credit, ...r.changes].join("\n"), `The credit for ${r.title}`) } }, "Copy", h("span", { class: "visually-hidden" }, ` the credit for ${r.title}`))))));
  }

  (async () => {
    try {
      if (page === "credits") return await creditsPage();
      await load(new URLSearchParams(location.search).get("channel") || "");
      render(false);
    } catch (e) { app.replaceChildren(notice("danger", "The page could not load", [e.message])); }
  })();
})();
