"""The player page: find stations, keep your own list, and play them. One page, no framework, on the design system's
tokens and its own buttons, with a spoken status and no sound until you choose a station.

It plays a station only through this plug-in's /stream/<id>, so a plain http:// station works inside an https:// page.
The Media Session API gives the lock screen and media keys a title, and Pause and Play.
"""

PAGE = """<!doctype html>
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
body { margin: 0; background: var(--color-bg); color: var(--color-text, CanvasText); font: 1rem/1.5 system-ui, sans-serif; }
main { max-width: 56rem; margin: 0 auto; padding: 1rem; }
h1, h2 { margin: 1rem 0 .5rem; }
form { display: flex; flex-wrap: wrap; gap: .5rem; align-items: end; margin: .5rem 0 1rem; }
label { display: grid; gap: .25rem; }
input, select, button { min-height: 2.75rem; font: inherit; }
ul { list-style: none; margin: 0; padding: 0; }
li { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; padding: .5rem 0; border-top: 1px solid var(--color-border); }
li .name { flex: 1 1 14rem; }
li small { display: block; opacity: .8; }
#player { position: sticky; bottom: 0; background: var(--color-bg); border-top: 2px solid var(--color-border); padding: .75rem 1rem; }
#player audio { width: 100%; }
.notice { padding: .5rem .75rem; border: 1px solid var(--color-border); border-radius: .5rem; }
</style>
</head>
<body>
<main>
<h1>Radio</h1>
<p id="warn" class="notice" hidden></p>
<section aria-labelledby="find">
<h2 id="find">Find stations</h2>
<form id="search">
<label>Name<input name="name" autocomplete="off"></label>
<label>Country<input name="country" autocomplete="off"></label>
<label>Tag<input name="tag" autocomplete="off" placeholder="jazz, news, 80s"></label>
<button type="submit">Search</button>
</form>
<ul id="found" aria-label="Stations found"></ul>
</section>
<section aria-labelledby="mine">
<h2 id="mine">Your stations</h2>
<form id="add">
<label>Name<input name="name" autocomplete="off"></label>
<label>Station address<input name="url" type="url" required placeholder="https://" autocomplete="off"></label>
<label>Group<input name="group" autocomplete="off"></label>
<button type="submit">Add station</button>
</form>
<ul id="list" aria-label="Your stations"></ul>
<p><a href="listen">Open the listen page</a>, with every station and a Cast button.</p>
<p id="speakers" hidden><a id="speakers-link" href="#" target="_blank" rel="noopener">Play a station on a speaker</a> (Chromecast, Sonos or DLNA), with Radio speakers.</p>
<h3>Lists for other players</h3>
<p><a href="stations.m3u">Download your list as M3U</a> or <a href="stations.pls">as PLS</a>. A Subsonic app can use this plug-in's address as its server and read the list under internet radio.</p>
<form id="import">
<label>Import an M3U or PLS file<input name="file" type="file" accept=".m3u,.m3u8,.pls,text/plain"></label>
<button type="submit">Import</button>
</form>
</section>
</main>
<div id="player">
<p id="now" role="status" aria-live="polite">Choose a station to listen.</p>
<audio id="audio" controls preload="none"></audio>
</div>
<script>
"use strict";
const $ = (s) => document.querySelector(s);
const say = (t) => { $("#now").textContent = t; };
let current = null, titleTimer = null;
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}
function row(s, mine) {
  const li = document.createElement("li");
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = s.name;
  const sub = document.createElement("small");
  sub.textContent = [s.group, s.country, s.codec, s.bitrate ? s.bitrate + " kbps" : "", s.tags].filter(Boolean).join(", ");
  name.append(sub);
  const play = document.createElement("button");
  play.textContent = "Play";
  play.setAttribute("aria-label", "Play " + s.name);
  play.onclick = () => start(s);
  li.append(name, play);
  const other = document.createElement("button");
  if (mine) {
    other.textContent = "Remove";
    other.setAttribute("aria-label", "Remove " + s.name);
    other.onclick = async () => { await api("api/stations/remove", {id: s.id}); load(); say(s.name + " removed."); };
  } else {
    other.textContent = "Add to my list";
    other.setAttribute("aria-label", "Add " + s.name + " to my list");
    other.onclick = async () => { try { await api("api/stations/add", {id: s.id}); load(); say(s.name + " added."); } catch (e) { say(e.message); } };
  }
  li.append(other);
  return li;
}
async function load() {
  const d = await api("api/stations");
  $("#list").replaceChildren(...d.stations.map((s) => row(s, true)));
  if (!d.stations.length) { const li = document.createElement("li"); li.textContent = "No stations yet. Search above, or add an address."; $("#list").append(li); }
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
$("#search").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  say("Searching...");
  try {
    const d = await api("api/search?" + new URLSearchParams({name: f.get("name"), country: f.get("country"), tag: f.get("tag")}));
    $("#found").replaceChildren(...d.stations.map((s) => row(s, false)));
    say(d.stations.length + (d.stations.length === 1 ? " station found." : " stations found."));
  } catch (e) { say(e.message); }
};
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
load();
</script>
</body>
</html>
"""
