"""The player page: find stations, keep favourites and your own list, see the last ten played, and play them. One page, no
framework, built on the design system's parts (its tokens and components, in _shared/), with a spoken status and no sound until
you choose a station.

It plays a station only through this plug-in's /stream/<id>, so a plain http:// station works inside an https:// page.
The Media Session API gives the lock screen and media keys a title, and Pause and Play.
"""

PAGE = r"""<!doctype html>
<html lang="en-GB" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Radio</title>
<link rel="stylesheet" href="ds-tokens.css">
<link rel="stylesheet" href="ds-components.css">
<script src="theme.js"></script>
<style>
/* Layout only: every part is the design system's. Tokens for space, nothing else of its own. */
body { margin: 0; background: var(--color-bg); color: var(--color-text); font: var(--text-base, 1rem)/1.5 var(--font-body, system-ui, sans-serif); }
.wrap { max-width: 56rem; margin: 0 auto; padding: var(--space-4, 1rem); padding-bottom: 9rem; display: grid; gap: var(--space-4, 1rem); }
.wrap section { display: grid; gap: var(--space-3, .75rem); }
h1 { font-size: var(--text-2xl); margin: 0; }
h2 { font-size: var(--text-xl); margin: 0; }
h3 { font-size: var(--text-lg); margin: 0; }
.bar { display: flex; flex-wrap: wrap; gap: var(--space-2, .5rem); align-items: end; }
.bar .field { flex: 1 1 11rem; }
.pick { max-height: 16rem; overflow: auto; padding: var(--space-2, .5rem); border: 1px solid var(--color-border); border-radius: var(--radius-md, 6px); }
.picks { display: grid; gap: var(--space-4, 1rem); grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); }
#player { position: fixed; inset: auto 0 0 0; background: var(--color-surface, var(--color-bg)); border-top: 2px solid var(--color-border); padding: var(--space-3, .75rem) var(--space-4, 1rem); }
#player audio { width: 100%; }
@media (max-width: 40rem) { #favs .sortable__row { grid-template-columns: auto minmax(0, 1fr); } #favs .sortable__moves { grid-row: 2; grid-column: 1 / -1; flex-wrap: wrap; } }
[hidden] { display: none !important; }
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><symbol id="i-arrow-up" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 7-7 7 7"/><path d="M12 19V5"/></symbol><symbol id="i-arrow-down" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14"/><path d="m19 12-7 7-7-7"/></symbol><symbol id="i-grip-vertical" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="12" r="1"/><circle cx="9" cy="5" r="1"/><circle cx="9" cy="19" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="15" cy="5" r="1"/><circle cx="15" cy="19" r="1"/></symbol></svg>
<a class="skip-link" href="#main">Skip to main content</a>
<main id="main" class="wrap">
<div class="page-head"><div class="page-head__text"><h1>Radio</h1>
<p class="page-head__summary">Find a station, keep your favourites and play them here. Nothing plays until you choose a station.</p></div></div>
<p id="warn" class="panel" data-tone="warning" hidden></p>

<section aria-labelledby="h-find">
<h2 id="h-find">Find stations</h2>
<form id="search" class="bar">
<div class="field"><label class="field__label" for="q-name">Name</label><input class="input" id="q-name" name="name" autocomplete="off"></div>
<div class="field"><label class="field__label" for="q-country">Country</label><input class="input" id="q-country" name="country" autocomplete="off"></div>
<div class="field"><label class="field__label" for="q-tag">Genre</label><input class="input" id="q-tag" name="tag" autocomplete="off" placeholder="jazz, news, 80s"></div>
<button class="btn btn--primary" type="submit">Search</button>
</form>
<p id="source" class="muted"></p>
<ul id="found" class="rows" aria-label="Stations found"></ul>
<p><button class="btn btn--quiet" id="live" type="button" hidden>Search the live directory instead</button></p>
</section>

<section aria-labelledby="h-fav">
<h2 id="h-fav">Favourites</h2>
<ol id="favs" class="sortable" aria-label="Favourite stations, in your order"></ol>
<div id="favs-empty" class="empty" hidden><h3>No favourites yet</h3><p>Choose Favourite on a station to keep it here.</p></div>
</section>

<section aria-labelledby="h-recent">
<h2 id="h-recent">Last 10 stations</h2>
<ol id="recent" class="rows" aria-label="Last 10 stations played, newest first"></ol>
<div id="recent-empty" class="empty" hidden><h3>Nothing played yet</h3><p>The last ten stations you play appear here, newest first.</p></div>
<p><button class="btn btn--quiet" id="clear" type="button" hidden>Clear the list</button></p>
</section>

<section aria-labelledby="h-mine">
<h2 id="h-mine">Your stations</h2>
<form id="add" class="bar">
<div class="field"><label class="field__label" for="a-name">Name</label><input class="input" id="a-name" name="name" autocomplete="off"></div>
<div class="field"><label class="field__label" for="a-url">Station address</label><input class="input" id="a-url" name="url" type="url" required placeholder="https://" autocomplete="off"></div>
<div class="field"><label class="field__label" for="a-group">Group</label><input class="input" id="a-group" name="group" autocomplete="off"></div>
<button class="btn" type="submit">Add station</button>
</form>
<ul id="list" class="rows" aria-label="Your stations"></ul>
<p><a href="listen">Open the listen page</a>, with every station and a Cast button.</p>
<p id="speakers" hidden><a id="speakers-link" href="#" target="_blank" rel="noopener">Play a station on a speaker<span class="visually-hidden"> (opens in a new tab)</span></a> (Chromecast, Sonos or DLNA), with Radio speakers.</p>
<h3>Lists for other players</h3>
<p><a href="stations.m3u">Download your list as M3U</a> or <a href="stations.pls">as PLS</a>. A Subsonic app can use this plug-in's address as its server and read the list under internet radio.</p>
<form id="import" class="bar">
<div class="field"><label class="field__label" for="i-file">Import an M3U or PLS file</label><input class="input" id="i-file" name="file" type="file" accept=".m3u,.m3u8,.pls,text/plain"></div>
<button class="btn" type="submit">Import</button>
</form>
</section>

<section aria-labelledby="h-dir">
<h2 id="h-dir">Station directory</h2>
<div class="panel">
<div class="panel__head"><h3 id="h-dir-status">Saved copy</h3><span id="dir-chip" class="chip" data-tone="muted">Not read yet</span></div>
<p id="dir-words"></p>
<p><button class="btn" id="dir-refresh" type="button">Read the directory now</button></p>
</div>
<form id="dir-form" aria-labelledby="h-dir-choose">
<h3 id="h-dir-choose">What to keep</h3>
<p class="hint">The saved copy holds only stations that match your choices. A station must match one of each kind you choose. Choose nothing in a kind to allow any.</p>
<div class="picks">
<fieldset><legend class="field__label">Languages</legend>
<div class="field"><label class="field__label" for="f-languages">Filter languages</label><input class="input" id="f-languages" type="search" autocomplete="off" data-filter="languages"></div>
<div class="pick" id="pick-languages"></div></fieldset>
<fieldset><legend class="field__label">Countries</legend>
<div class="field"><label class="field__label" for="f-countries">Filter countries</label><input class="input" id="f-countries" type="search" autocomplete="off" data-filter="countries"></div>
<div class="pick" id="pick-countries"></div></fieldset>
<fieldset><legend class="field__label">Genres</legend>
<div class="field"><label class="field__label" for="f-genres">Filter genres</label><input class="input" id="f-genres" type="search" autocomplete="off" data-filter="genres"></div>
<div class="pick" id="pick-genres"></div></fieldset>
</div>
<p><button class="btn btn--primary" type="submit">Save and read the directory</button></p>
</form>
</section>
</main>
<section id="player" aria-label="Player">
<p id="now" role="status" aria-live="polite">Choose a station to listen.</p>
<audio id="audio" controls preload="none"></audio>
</section>
<script>
"use strict";
const $ = (s) => document.querySelector(s);
const say = (t) => { $("#now").textContent = t; };
let current = null, titleTimer = null, favIds = new Set(), options = null, picked = null;
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function button(text, name, onclick, cls) {
  const b = el("button", "btn " + (cls || "btn--quiet"), text);
  b.type = "button";
  if (name) b.setAttribute("aria-label", name);
  b.onclick = onclick;
  return b;
}
function icon(id) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("class", "i"); s.setAttribute("aria-hidden", "true"); s.setAttribute("focusable", "false");
  const u = document.createElementNS("http://www.w3.org/2000/svg", "use");
  u.setAttribute("href", "#i-" + id); s.append(u);
  return s;
}
function facts(s) { return [s.group, s.country, s.codec, s.bitrate ? s.bitrate + " kbps" : "", s.tags].filter(Boolean).join(", "); }
function play(s) { return button("Play", "Play " + s.name, () => start(s), "btn--primary btn--compact"); }
function favourite(s) {
  const on = favIds.has(s.id);
  const b = button("Favourite", "Favourite " + s.name, async () => {
    try {
      await api(on ? "api/favourites/remove" : "api/favourites/add", {id: s.id});
      await loadLists(); say(s.name + (on ? " removed from your favourites." : " added to your favourites."));
      refreshStars();
    } catch (e) { say(e.message); }
  }, "btn--compact");
  b.setAttribute("aria-pressed", on ? "true" : "false");
  b.dataset.id = s.id;
  if (on) b.textContent = "Favourited";
  return b;
}
function refreshStars() { document.querySelectorAll("button[data-id]").forEach((b) => { const on = favIds.has(b.dataset.id); b.setAttribute("aria-pressed", on ? "true" : "false"); b.textContent = on ? "Favourited" : "Favourite"; }); }
function row(s, mine) {
  const li = el("li", "row row--no-lead");
  const text = el("div");
  text.append(el("div", "row__title", s.name), el("div", "row__meta", facts(s)));
  const side = el("div", "row__side");
  side.append(play(s), favourite(s));
  if (mine) {
    side.append(button("Remove", "Remove " + s.name + " from your stations", async () => { await api("api/stations/remove", {id: s.id}); load(); say(s.name + " removed."); }, "btn--compact"));
  } else {
    side.append(button("Add to my list", "Add " + s.name + " to my list", async () => { try { await api("api/stations/add", {id: s.id}); load(); say(s.name + " added."); } catch (e) { say(e.message); } }, "btn--compact"));
  }
  li.append(text, side);
  return li;
}
function favRow(s, i, n) {
  const li = el("li", "sortable__row");
  li.dataset.id = s.id;
  const handle = el("span", "sortable__handle"); handle.setAttribute("aria-hidden", "true"); handle.append(icon("grip-vertical"));
  const label = el("span", "sortable__label", s.name);
  const meta = el("span", "sortable__meta", facts(s)); meta.style.display = "block";
  label.append(meta);
  const moves = el("span", "sortable__moves");
  const mv = (dir) => {
    const b = el("button", "icon-btn"); b.type = "button"; b.dataset.move = dir; b.setAttribute("aria-label", "Move " + s.name + " " + dir);
    b.disabled = false; b.append(icon(dir === "up" ? "arrow-up" : "arrow-down"));
    b.onclick = async () => {
      try { const d = await api("api/favourites/move", {id: s.id, direction: dir}); await loadLists(); say(d.said + "."); const again = document.querySelector('#favs [data-id="' + s.id + '"] [data-move="' + dir + '"]'); if (again) again.focus(); }
      catch (e) { say(e.message); }
    };
    return b;
  };
  moves.append(play(s), button("Remove", "Remove " + s.name + " from your favourites", async () => {
    await api("api/favourites/remove", {id: s.id}); await loadLists(); say(s.name + " removed from your favourites."); refreshStars();
    ($("#favs .btn") || $("#search input")).focus();
  }, "btn--compact"), mv("up"), mv("down"));
  li.append(handle, label, moves);
  return li;
}
async function loadLists() {
  const d = await api("api/lists");
  favIds = new Set(d.favourite_ids);
  $("#favs").replaceChildren(...d.favourites.map((s, i) => favRow(s, i, d.favourites.length)));
  $("#favs-empty").hidden = d.favourites.length > 0;
  $("#recent").replaceChildren(...d.recent.map((s) => row(s, false)));
  $("#recent-empty").hidden = d.recent.length > 0;
  $("#clear").hidden = d.recent.length === 0;
  refreshStars();
}
async function load() {
  const d = await api("api/stations");
  $("#list").replaceChildren(...d.stations.map((s) => row(s, true)));
  if (!d.stations.length) { const li = el("li", "row row--no-lead", "No stations yet. Search above, or add an address."); $("#list").append(li); }
  if (d.speakers) { $("#speakers-link").href = d.speakers; $("#speakers").hidden = false; }
  if (d.warning) { $("#warn").textContent = d.warning; $("#warn").hidden = false; }
}
function start(s) {
  current = s;
  const a = $("#audio");
  a.src = "stream/" + s.id;
  say("Starting " + s.name + "...");
  a.play().then(() => say("Playing " + s.name + "."), (e) => say("Could not play " + s.name + ". " + (e && e.message ? e.message : "")));
  clearInterval(titleTimer);
  titleTimer = setInterval(title, 15000);
  title();
  api("api/recent", {id: s.id}).then(() => api("api/lists")).then((d) => {
    $("#recent").replaceChildren(...d.recent.map((r) => row(r, false)));
    $("#recent-empty").hidden = d.recent.length > 0; $("#clear").hidden = d.recent.length === 0; refreshStars();
  }).catch(() => {});
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({title: s.name, artist: "Radio", artwork: s.logo ? [{src: s.logo}] : []});
  }
}
async function title() {
  if (!current) return;
  try {
    const d = await api("now/" + current.id);
    if (d.title && !$("#audio").paused) {
      say("Playing " + current.name + ": " + d.title);
      if ("mediaSession" in navigator) navigator.mediaSession.metadata = new MediaMetadata({title: d.title, artist: current.name, artwork: current.logo ? [{src: current.logo}] : []});
    }
  } catch (e) { /* a station with no titles */ }
}
$("#audio").addEventListener("error", () => { if (current) say("The station stopped or could not be reached. Choose it again to retry."); });
if ("mediaSession" in navigator) {
  navigator.mediaSession.setActionHandler("play", () => $("#audio").play());
  navigator.mediaSession.setActionHandler("pause", () => $("#audio").pause());
}
let lastQuery = null;
async function find(live) {
  const q = lastQuery || {name: "", country: "", tag: ""};
  say("Searching...");
  try {
    const d = await api("api/search?" + new URLSearchParams({...q, live: live ? "1" : "0"}));
    $("#found").replaceChildren(...d.stations.map((s) => row(s, false)));
    const n = d.stations.length;
    $("#source").textContent = d.source === "saved" ? "From the saved copy of the directory." : "From the live directory.";
    $("#live").hidden = d.source !== "saved";
    say(n + (n === 1 ? " station found." : " stations found.") + (n === 0 && d.source === "saved" ? " Try the live directory." : ""));
  } catch (e) { say(e.message); }
}
$("#search").onsubmit = (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  lastQuery = {name: f.get("name"), country: f.get("country"), tag: f.get("tag")};
  find(false);
};
$("#live").onclick = () => { find(true); };
$("#clear").onclick = async () => { await api("api/recent/clear", {}); await loadLists(); say("The list of recent stations is clear."); $("#search input").focus(); };
$("#add").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  try { await api("api/stations/add", {name: f.get("name"), url: f.get("url"), group: f.get("group")}); ev.target.reset(); load(); say("Station added."); }
  catch (e) { say(e.message); }
};
$("#import").onsubmit = async (ev) => {
  ev.preventDefault();
  const file = new FormData(ev.target).get("file");
  if (!file || !file.size) { say("Choose a file first."); return; }
  try { const d = await api("api/import", {text: await file.text()}); ev.target.reset(); load(); say(d.said + "."); }
  catch (e) { say(e.message); }
};
/* The directory: when it was read, and what it keeps. */
const KINDS = ["languages", "countries", "genres"];
function when(t) { return t ? new Date(t * 1000).toLocaleString("en-GB", {dateStyle: "long", timeStyle: "short"}) : ""; }
function title_case(w) { return w.replace(/(^|\s)\S/g, (c) => c.toUpperCase()); }
function renderPicks(filter) {
  KINDS.forEach((kind) => {
    const box = $("#pick-" + kind), text = (filter && filter[kind] || "").toLowerCase();
    const items = (kind === "countries" ? options.countries.map((c) => ({value: c.code, label: c.name})) : options[kind].map((n) => ({value: n, label: title_case(n)})));
    const have = new Set(picked[kind]);
    const shown = items.filter((o) => have.has(o.value) || !text || o.label.toLowerCase().includes(text)).slice(0, 400);
    box.replaceChildren(...shown.map((o) => {
      const l = el("label", "check"), i = document.createElement("input");
      i.type = "checkbox"; i.value = o.value; i.checked = have.has(o.value);
      i.onchange = () => { const s = new Set(picked[kind]); if (i.checked) s.add(o.value); else s.delete(o.value); picked[kind] = [...s]; };
      l.append(i, el("span", "check__text", o.label));
      return l;
    }));
    if (!shown.length) box.textContent = "Nothing matches.";
  });
}
document.querySelectorAll("[data-filter]").forEach((i) => i.addEventListener("input", () => { const f = {}; f[i.dataset.filter] = i.value; renderPicks({...currentFilter(), ...f}); }));
function currentFilter() { const f = {}; document.querySelectorAll("[data-filter]").forEach((i) => { f[i.dataset.filter] = i.value; }); return f; }
function chip(state) {
  const c = $("#dir-chip");
  const t = {ok: ["success", "Up to date"], reading: ["info", "Reading now"], problem: ["warning", "Could not update"], waiting: ["muted", "Not read yet"]}[state] || ["muted", state];
  c.dataset.tone = t[0]; c.textContent = t[1];
}
async function directory(first) {
  const d = await api("api/directory");
  options = d.options;
  if (!picked) picked = JSON.parse(JSON.stringify(d.choice));
  if (first) renderPicks(currentFilter());
  chip(d.state);
  const bits = [];
  if (d.read_at) bits.push("Last read " + when(d.read_at) + ", with " + d.count + " stations. It is read again about once a week.");
  else bits.push("The directory has not been read yet. Search uses the live directory until it is.");
  if (d.error) bits.push("The last read failed, so the last good copy is still used.");
  if (d.state === "reading") bits.push("Reading now.");
  $("#dir-words").textContent = bits.join(" ");
  return d;
}
async function watch() {
  for (let n = 0; n < 40; n++) { await new Promise((r) => setTimeout(r, 3000)); const d = await directory(false); if (d.state !== "reading") { say(d.state === "ok" ? "The directory is read: " + d.count + " stations." : "The directory could not be read. The last copy is still used."); return; } }
}
$("#dir-refresh").onclick = async () => {
  try { const d = await api("api/directory/refresh", {}); say(d.said + "."); await directory(false); watch(); } catch (e) { say(e.message); }
};
$("#dir-form").onsubmit = async (ev) => {
  ev.preventDefault();
  try { const d = await api("api/directory/choice", picked); say(d.said + "."); await directory(false); watch(); } catch (e) { say(e.message); }
};
load(); loadLists(); directory(true);
</script>
</body>
</html>
"""
