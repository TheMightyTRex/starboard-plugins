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
const GROUPS = [["music", "Music", true], ["jingles", "Jingles", true], ["beds", "Beds", true], ["pips_file", "Pips file of your own (optional)", false]];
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
  try { const d = await api("api/station", patch); cfg = d.station; draw(d); say(said); } catch (e) { say(e.message); }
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
async function openPicker(key, many, title) {
  target = {key, many};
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
  const {key, many} = target;
  const value = many ? (cfg[key].includes(place) ? cfg[key] : cfg[key].concat([place])) : place;
  $("#picker").hidden = true;
  save({[key]: value}, place + " chosen.");
}
function draw(d) {
  $("#warn").hidden = !d.warning; $("#warn").textContent = d.warning || "";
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
$("#pickclose").onclick = () => { $("#picker").hidden = true; say("Closed."); };
$("#rescan").onclick = async () => { say("Scanning the music..."); try { const d = await api("api/scan", {}); say(d.said); load(); } catch (e) { say(e.message); } };
$("#addradio").onclick = async () => { try { say((await api("api/register", {})).said); } catch (e) { say(e.message); } };
load();
setInterval(poll, 10000);
poll();
</script>
</body>
</html>
"""
