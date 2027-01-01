"""The station page: set up, choose folders and files, the rules for jingles and the top of the hour, and what is on now.
One page, no framework, on the design system's tokens. A status line says what happened, nothing plays by itself, and
every control is a real button or field, so the keyboard reaches all of it."""

PAGE = """<!doctype html>
<html lang="en-GB" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Your own radio station</title>
<link rel="stylesheet" href="ds-tokens.css">
<link rel="stylesheet" href="ds-components.css">
<script src="theme.js"></script>
<style>
body { margin: 0; background: var(--color-bg); color: var(--color-text, CanvasText); font: 1rem/1.5 system-ui, sans-serif; }
main { max-width: 56rem; margin: 0 auto; padding: 1rem 1rem 5rem; }
h1, h2 { margin: 1.25rem 0 .5rem; }
form, .row { display: flex; flex-wrap: wrap; gap: .5rem 1rem; align-items: end; margin: .5rem 0 1rem; }
label { display: grid; gap: .25rem; }
label.check { display: flex; gap: .5rem; align-items: center; min-height: 2.75rem; }
input, select, button { min-height: 2.75rem; font: inherit; }
input[type=checkbox] { min-height: 1.5rem; width: 1.5rem; }
ul { list-style: none; margin: 0; padding: 0; }
li { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; padding: .5rem 0; border-top: 1px solid var(--color-border); }
li .name { flex: 1 1 14rem; overflow-wrap: anywhere; }
.notice { padding: .5rem .75rem; border: 1px solid var(--color-border); border-radius: .5rem; }
#status { position: fixed; left: 0; right: 0; bottom: 0; background: var(--color-bg); border-top: 2px solid var(--color-border); padding: .75rem 1rem; margin: 0; }
#picker { border: 2px solid var(--color-border); border-radius: .5rem; padding: .75rem 1rem; margin: 1rem 0; }
fieldset { border: 1px solid var(--color-border); border-radius: .5rem; margin: 1rem 0; }
</style>
</head>
<body>
<main>
<h1>Your own radio station</h1>
<p id="warn" class="notice" hidden></p>

<section id="setup" aria-labelledby="sh" hidden>
<h2 id="sh">Set up your station</h2>
<p>Choose a name. This makes a folder for it in the radio folder, with a folder each for jingles, beds, pips and time checks, ready for your files.</p>
<form id="setupform">
<label>Station name<input name="name" required maxlength="60" autocomplete="off"></label>
<label>Slogan<input name="slogan" maxlength="120" autocomplete="off"></label>
<button type="submit">Set up station</button>
</form>
</section>

<div id="station" hidden>
<section aria-labelledby="listenh">
<h2 id="listenh">Listen</h2>
<p id="name"></p>
<p>Station address: <code id="streamurl"></code></p>
<div class="row">
<button id="addradio" type="button">Add to Radio</button>
<button id="rescan" type="button">Scan the music</button>
</div>
<p id="library"></p>
<p id="nowplaying" role="status" aria-live="off">Nothing is playing. The station plays while someone listens.</p>
<p id="nextup"></p>
</section>

<section aria-labelledby="placesh">
<h2 id="placesh">Folders and files</h2>
<p>Choose from the music folder and the radio folder. Nothing outside them can be chosen.</p>
<div id="places"></div>
<div id="picker" role="region" aria-labelledby="pickh" hidden>
<h3 id="pickh" tabindex="-1">Choose</h3>
<p id="where"></p>
<div class="row"><button id="pickup" type="button">Up one folder</button><button id="pickhere" type="button">Choose this folder</button><button id="pickclose" type="button">Close</button></div>
<ul id="pickfolders" aria-label="Folders"></ul>
<ul id="pickfiles" aria-label="Files"></ul>
</div>
</section>

<section aria-labelledby="blocksh">
<h2 id="blocksh">Time blocks and shows</h2>
<p>A block is a day or days and a time, with up to 5 jingles and a bed of its own. A show is a block that picks its songs from the tags in your music, such as the years 1990 to 1999. A block never cuts a song off: a change waits for the song to end.</p>
<p id="blockwarn" class="notice" hidden></p>
<ul id="blocklist" aria-label="Your blocks and shows"></ul>
<form id="blockform" aria-labelledby="bfh">
<fieldset><legend id="bfh">Add a block or show</legend>
<label>Name<input name="name" required maxlength="60" autocomplete="off"></label>
<fieldset><legend>Days</legend><div id="days" class="row"></div></fieldset>
<div class="row"><label>Starts<input name="start" type="time" required value="20:00"></label><label>Ends<input name="end" type="time" required value="21:00"></label></div>
<p>Ends before it starts runs over midnight, such as 23:00 to 01:00.</p>
<div id="bjingles"></div>
<label>The block's jingles<select name="jingle_mode"><option value="replace">Play instead of the station's jingles</option><option value="add">Play as well as the station's jingles</option></select></label>
<div id="bbed"></div>
<label class="check"><input type="checkbox" id="isshow">This block is a show that picks songs from their tags</label>
<fieldset id="rules2" hidden><legend>Show rules</legend>
<div class="row"><label>Year from<input name="year_from" type="number" min="1900" max="2100"></label><label>Year to<input name="year_to" type="number" min="1900" max="2100"></label></div>
<label>Genres to play (separate with commas)<input name="genres" autocomplete="off"></label>
<label>Genres to leave out<input name="not_genres" autocomplete="off"></label>
<label>Artists to play<input name="artists" autocomplete="off"></label>
<label>Artists to leave out<input name="not_artists" autocomplete="off"></label>
<label>Albums to play<input name="albums" autocomplete="off"></label>
<label>Albums to leave out<input name="not_albums" autocomplete="off"></label>
<div class="row"><label>Lowest rating<select name="min_rating"><option value="">Any</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>
<label>Songs before a song repeats<input name="gap_songs" type="number" min="0" max="200" value="30"></label>
<label>Songs before the same artist<input name="gap_artists" type="number" min="0" max="20" value="3"></label></div>
<div class="row"><button id="checkshow" type="button">Check how many songs match</button></div>
<p id="showcount" role="status"></p>
<ul id="noyear" aria-label="Songs with no year"></ul>
</fieldset>
<div class="row"><button type="submit">Save block</button><button id="cancelblock" type="button">Start again</button></div>
</fieldset>
</form>
</section>
<section aria-labelledby="voiceh">
<h2 id="voiceh">Voice and announcements</h2>
<form id="voiceform">
<fieldset><legend>Voice</legend>
<label>Voice<select name="voice"><option value="espeak">eSpeak NG (built in)</option><option value="piper">Piper (needs its program and a voice file)</option></select></label>
<p id="piperstate"></p>
</fieldset>
<fieldset><legend>Announcements</legend>
<label>Say the station name every this many minutes (0 is never)<input name="id_every_minutes" type="number" min="0" max="240"></label>
<label>Say what is coming up before every this many songs (0 is never)<input name="coming_up_every" type="number" min="0" max="20"></label>
<label class="check"><input type="checkbox" name="public">A public stream: say the artist, never the song, in what is coming up</label>
</fieldset>
<fieldset><legend>Spoken over the bed at the hour</legend>
<label class="check"><input type="checkbox" name="weather">The local weather, from Open-Meteo</label>
<label>Place for the weather<input name="weather_place" maxlength="80" autocomplete="off" placeholder="London"></label>
<label class="check"><input type="checkbox" name="transport">London transport status, from Transport for London (only lines with a problem)</label>
</fieldset>
<p>Outside services this uses, only when you turn them on: Open-Meteo (the place name, to find the weather) and Transport for London (the status of the tube, DLR, Overground and Elizabeth line). A failure says nothing on air.</p>
<button type="submit">Save voice and announcements</button>
</form>
<div class="row"><button id="examplepack" type="button">Make an example pack of jingles and beds</button></div>
</section>
<section aria-labelledby="rulesh">
<h2 id="rulesh">Rules</h2>
<form id="rules">
<fieldset><legend>Jingles</legend>
<label>Jingle every this many songs<input name="jingle_every" type="number" min="0" max="50"></label>
<label>At least this many minutes apart<input name="jingle_gap_minutes" type="number" min="0" max="120"></label>
</fieldset>
<fieldset><legend>The top of the hour</legend>
<label class="check"><input type="checkbox" name="bed_to_hour">A bed plays up to the top of the hour</label>
<label class="check"><input type="checkbox" name="end_on_hour">End on the hour: pick the bed that fits the gap best</label>
<label class="check"><input type="checkbox" name="pips">Pips on the hour</label>
<label>Spoken at the hour<select name="speech"><option value="none">Nothing</option><option value="song">The song name</option><option value="time">The time</option><option value="both">The song name and the time</option></select></label>
<label>Longest bed, in seconds<input name="bed_max_seconds" type="number" min="30" max="600"></label>
</fieldset>
<button type="submit">Save the rules</button>
</form>
</section>
</div>
</main>
<p id="status" role="status" aria-live="polite">Ready.</p>
<script>
"use strict";
const $ = (s) => document.querySelector(s);
const say = (t) => { $("#status").textContent = t; };
let cfg = null, target = null, here = "";
const GROUPS = [["music", "Music", true], ["jingles", "Jingles", true], ["beds", "Beds", true], ["pips_file", "Pips file of your own (optional)", false], ["piper_model", "Piper voice file (optional)", false]];
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}
function btn(text, label, fn) {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = text; b.setAttribute("aria-label", label); b.onclick = fn;
  return b;
}
async function save(patch, said) {
  try { const d = await api("api/station", patch); cfg = d.station; draw(d); say(said); setTimeout(load, 3000); } catch (e) { say(e.message); }
}
function drawPlaces() {
  const box = $("#places");
  box.replaceChildren();
  for (const [key, title, many] of GROUPS) {
    const h = document.createElement("h3"); h.textContent = title; box.append(h);
    const list = many ? cfg[key] : (cfg[key] ? [cfg[key]] : []);
    const ul = document.createElement("ul"); ul.setAttribute("aria-label", title);
    for (const p of list) {
      const li = document.createElement("li"), n = document.createElement("span");
      n.className = "name"; n.textContent = p;
      li.append(n, btn("Remove", "Remove " + p + " from " + title, () => save({[key]: many ? list.filter((x) => x !== p) : ""}, p + " removed.")));
      ul.append(li);
    }
    if (!list.length) { const li = document.createElement("li"); li.textContent = "None chosen."; ul.append(li); }
    box.append(ul, btn("Choose a folder or file", "Choose a folder or file for " + title, () => openPicker(key, many, title)));
  }
}
async function openPicker(key, many, title, onpick) {
  target = {key, many, onpick};
  $("#pickh").textContent = "Choose for " + title;
  $("#picker").hidden = false;
  await browse("");
  $("#pickh").focus();
}
async function browse(place) {
  try {
    const d = await api("api/browse?place=" + encodeURIComponent(place));
    here = d.place;
    $("#where").textContent = d.place ? "In " + d.place : "Choose a place to start from.";
    $("#pickup").disabled = d.up === null; $("#pickup").onclick = () => browse(d.up);
    $("#pickhere").disabled = !d.place; $("#pickhere").onclick = () => choose(d.place);
    $("#pickfolders").replaceChildren(...d.folders.map((f) => { const li = document.createElement("li"), n = document.createElement("span"); n.className = "name"; n.textContent = f.name; li.append(n, btn("Open", "Open " + f.name, () => browse(f.place)), btn("Choose", "Choose the folder " + f.name, () => choose(f.place))); return li; }));
    $("#pickfiles").replaceChildren(...d.files.map((f) => { const li = document.createElement("li"), n = document.createElement("span"); n.className = "name"; n.textContent = f.name; li.append(n, btn("Choose", "Choose the file " + f.name, () => choose(f.place))); return li; }));
    say(d.folders.length + " folders and " + d.files.length + " files here.");
  } catch (e) { say(e.message); }
}
function choose(place) {
  const {key, many, onpick} = target;
  if (onpick) { $("#picker").hidden = true; onpick(place); return; }
  const value = many ? (cfg[key].includes(place) ? cfg[key] : cfg[key].concat([place])) : place;
  $("#picker").hidden = true;
  save({[key]: value}, place + " chosen.");
}
function draw(d) {
  $("#setup").hidden = !!d.station.folder; $("#station").hidden = !d.station.folder;
  if (!d.station.folder) return;
  const c = d.station;
  $("#name").textContent = c.name + (c.slogan ? ": " + c.slogan : "");
  $("#streamurl").textContent = d.stream_url;
  $("#library").textContent = d.library.tracks + " songs in the music" + (d.library.no_year ? ", " + d.library.no_year + " with no year" : "") + ". Jingles: " + d.library.jingles + ". Beds: " + d.library.beds + ".";
  const f = $("#rules");
  for (const k of ["jingle_every", "jingle_gap_minutes", "bed_max_seconds"]) f.elements[k].value = c[k];
  for (const k of ["bed_to_hour", "end_on_hour", "pips"]) f.elements[k].checked = !!c[k];
  f.elements.speech.value = c.speech;
  const v = $("#voiceform").elements;
  v.voice.value = c.voice; v.id_every_minutes.value = c.id_every_minutes; v.coming_up_every.value = c.coming_up_every;
  v.public.checked = !!c.public; v.weather.checked = !!c.weather; v.transport.checked = !!c.transport; v.weather_place.value = c.weather_place;
  $("#piperstate").textContent = c.voice === "piper" ? (d.piper_ready ? "Piper is ready." : "Piper is not ready: its program or the voice file is missing, so eSpeak NG speaks.") : "";
  const bad = [d.warning, ...(d.outside_errors || [])].filter(Boolean);
  $("#warn").hidden = !bad.length; $("#warn").textContent = bad.join(" ");
  drawPlaces();
}
async function load() { try { const d = await api("api/station"); cfg = d.station; draw(d); } catch (e) { say(e.message); } }
async function poll() {
  try {
    const d = await api("api/now");
    $("#nowplaying").textContent = d.now ? "Now: " + d.now.title + (d.now.artist ? " by " + d.now.artist : "") + " (" + d.listeners + " listening)" : "Nothing is playing. The station plays while someone listens.";
    $("#nextup").textContent = d.next ? "Next: " + d.next.title + (d.next.artist ? " by " + d.next.artist : "") : "";
  } catch (e) { /* the page is closing */ }
}
$("#setupform").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  try { const d = await api("api/setup", {name: f.get("name"), slogan: f.get("slogan")}); cfg = d.station; draw(d); say(d.said); } catch (e) { say(e.message); }
};
$("#rules").onsubmit = (ev) => {
  ev.preventDefault();
  const f = ev.target.elements;
  save({jingle_every: f.jingle_every.value, jingle_gap_minutes: f.jingle_gap_minutes.value, bed_max_seconds: f.bed_max_seconds.value,
        bed_to_hour: f.bed_to_hour.checked, end_on_hour: f.end_on_hour.checked, pips: f.pips.checked, speech: f.speech.value}, "Rules saved.");
};
$("#voiceform").onsubmit = (ev) => {
  ev.preventDefault();
  const f = ev.target.elements;
  save({voice: f.voice.value, id_every_minutes: f.id_every_minutes.value, coming_up_every: f.coming_up_every.value, public: f.public.checked,
        weather: f.weather.checked, weather_place: f.weather_place.value, transport: f.transport.checked}, "Voice and announcements saved.");
};
$("#examplepack").onclick = async () => { say("Making the example pack..."); try { const d = await api("api/example-pack", {}); say(d.said + "."); load(); } catch (e) { say(e.message); } };
$("#pickclose").onclick = () => { $("#picker").hidden = true; say("Closed."); };
$("#rescan").onclick = async () => { say("Scanning the music..."); try { const d = await api("api/scan", {}); say(d.said); load(); } catch (e) { say(e.message); } };
$("#addradio").onclick = async () => { try { say((await api("api/register", {})).said); } catch (e) { say(e.message); } };

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
let blocks = [], draft = {jingles: [], bed: ""}, editing = "";
function drawDays(chosen) {
  $("#days").replaceChildren(...DAYS.map((n, i) => { const l = document.createElement("label"), c = document.createElement("input"); l.className = "check"; c.type = "checkbox"; c.value = i; c.checked = chosen.includes(i); l.append(c, document.createTextNode(n)); return l; }));
}
function drawDraft() {
  const j = $("#bjingles"); j.replaceChildren();
  const h = document.createElement("p"); h.textContent = "Block jingles (up to 5 files): " + (draft.jingles.length ? "" : "none chosen."); j.append(h);
  const ul = document.createElement("ul"); ul.setAttribute("aria-label", "Block jingles");
  for (const p of draft.jingles) { const li = document.createElement("li"), n = document.createElement("span"); n.className = "name"; n.textContent = p; li.append(n, btn("Remove", "Remove " + p + " from the block jingles", () => { draft.jingles = draft.jingles.filter((x) => x !== p); drawDraft(); })); ul.append(li); }
  j.append(ul, btn("Choose jingles", "Choose jingles for the block", () => openPicker("", true, "the block's jingles", (p) => { if (!draft.jingles.includes(p)) draft.jingles.push(p); drawDraft(); say(p + " chosen.");})));
  const b = $("#bbed"); b.replaceChildren();
  const p = document.createElement("p"); p.textContent = "Block bed: " + (draft.bed || "the station's beds"); b.append(p, btn("Choose a bed", "Choose a bed for the block", () => openPicker("", false, "the block's bed", (x) => { draft.bed = x; drawDraft(); say(x + " chosen."); })));
  if (draft.bed) b.append(btn("Use the station's beds", "Use the station's beds in this block", () => { draft.bed = ""; drawDraft(); }));
}
function rulesOf() {
  const f = $("#blockform").elements;
  if (!$("#isshow").checked) return null;
  const o = {};
  for (const k of ["year_from", "year_to", "genres", "not_genres", "artists", "not_artists", "albums", "not_albums", "min_rating", "gap_songs", "gap_artists"]) o[k] = f[k].value;
  return o;
}
function blockOf() {
  const f = $("#blockform").elements;
  return {id: editing, name: f.name.value, days: [...document.querySelectorAll("#days input:checked")].map((c) => +c.value), start: f.start.value, end: f.end.value,
          jingles: draft.jingles, jingle_mode: f.jingle_mode.value, bed: draft.bed, rules: rulesOf()};
}
function fillForm(b) {
  const f = $("#blockform").elements;
  editing = b ? b.id : "";
  draft = {jingles: b ? [...b.jingles] : [], bed: b ? b.bed : ""};
  f.name.value = b ? b.name : ""; f.start.value = b ? b.start : "20:00"; f.end.value = b ? b.end : "21:00"; f.jingle_mode.value = b ? b.jingle_mode : "replace";
  drawDays(b ? b.days : []);
  const r = b && b.rules; $("#isshow").checked = !!r; $("#rules2").hidden = !r;
  for (const k of ["year_from", "year_to", "min_rating", "gap_songs", "gap_artists"]) f[k].value = r && r[k] != null ? r[k] : (k === "gap_songs" ? 30 : k === "gap_artists" ? 3 : "");
  for (const k of ["genres", "not_genres", "artists", "not_artists", "albums", "not_albums"]) f[k].value = r ? r[k].join(", ") : "";
  $("#bfh").textContent = b ? "Change " + b.name : "Add a block or show";
  $("#showcount").textContent = ""; $("#noyear").replaceChildren();
  drawDraft();
}
function drawBlocks() {
  const ul = $("#blocklist"); ul.replaceChildren();
  for (const b of blocks) {
    const li = document.createElement("li"), n = document.createElement("span"); n.className = "name";
    const r = b.rules ? " Show: " + [b.rules.year_from || b.rules.year_to ? (b.rules.year_from || "") + " to " + (b.rules.year_to || "") : "", ...["genres", "artists", "albums"].filter((k) => b.rules[k].length).map((k) => k + " " + b.rules[k].join(", "))].filter(Boolean).join("; ") + "." : "";
    n.textContent = b.name + ": " + b.days.map((d) => DAYS[d].slice(0, 3)).join(", ") + " " + b.start + " to " + b.end + ". " + b.jingles.length + " jingles." + r;
    li.append(n, btn("Change", "Change " + b.name, () => { fillForm(b); $("#bfh").scrollIntoView(); $("#blockform").elements.name.focus(); }), btn("Remove", "Remove " + b.name, async () => { try { const d = await api("api/blocks", {action: "remove", id: b.id}); blocks = d.blocks; drawBlocks(); say(b.name + " removed."); } catch (e) { say(e.message); } }));
    ul.append(li);
  }
  if (!blocks.length) { const li = document.createElement("li"); li.textContent = "No blocks yet. The station's own jingles and music play all day."; ul.append(li); }
}
async function loadBlocks() {
  try { const d = await api("api/blocks"); blocks = d.blocks; drawBlocks(); $("#blockwarn").hidden = !d.warnings.length; $("#blockwarn").textContent = d.warnings.join(" "); } catch (e) { say(e.message); }
}
$("#isshow").onchange = (ev) => { $("#rules2").hidden = !ev.target.checked; };
$("#checkshow").onclick = async () => {
  try {
    const d = await api("api/blocks/preview", {rules: rulesOf()});
    $("#showcount").textContent = d.matching + " of " + d.total + " songs match." + (d.enough ? "" : " The show needs at least " + d.minimum + ", so the station's own music would play instead.") + (d.no_year_count ? " " + d.no_year_count + " songs have no year, so a year range leaves them out." : "");
    $("#noyear").replaceChildren(...d.no_year.map((t) => { const li = document.createElement("li"); li.textContent = t; return li; }));
    say($("#showcount").textContent);
  } catch (e) { say(e.message); }
};
$("#blockform").onsubmit = async (ev) => {
  ev.preventDefault();
  try { const d = await api("api/blocks", {action: "save", block: blockOf()}); blocks = d.blocks; drawBlocks(); fillForm(null); say("Saved."); } catch (e) { say(e.message); }
};
$("#cancelblock").onclick = () => { fillForm(null); say("Form cleared."); };
fillForm(null);
loadBlocks();
load();
setInterval(poll, 10000);
poll();
</script>
</body>
</html>
"""
