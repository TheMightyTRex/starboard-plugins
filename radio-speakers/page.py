"""The speakers page: add a speaker by its IP address, then play a Radio station on it, stop it and set the volume. One
page, no framework, on the design system's tokens, with a spoken status and no sound until you choose Play."""

PAGE = """<!doctype html>
<html lang="en-GB" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Radio speakers</title>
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
.notice { padding: .5rem .75rem; border: 1px solid var(--color-border); border-radius: .5rem; }
#status { position: sticky; bottom: 0; background: var(--color-bg); border-top: 2px solid var(--color-border); padding: .75rem 1rem; margin: 1rem -1rem 0; }
</style>
</head>
<body>
<main>
<h1>Radio speakers</h1>
<p id="warn" class="notice" hidden></p>
<section aria-labelledby="mine">
<h2 id="mine">Your speakers</h2>
<label>Station to play<select id="station"></select></label>
<ul id="list" aria-label="Your speakers"></ul>
</section>
<section aria-labelledby="addh">
<h2 id="addh">Add a speaker</h2>
<form id="add">
<label>Name<input name="name" autocomplete="off"></label>
<label>Kind<select name="kind"><option value="cast">Chromecast or Google Cast</option><option value="sonos">Sonos</option><option value="dlna">Other DLNA speaker</option></select></label>
<label>IP address<input name="address" required autocomplete="off" placeholder="192.168.1.40"></label>
<button type="submit">Add speaker</button>
</form>
<p>Find a speaker's IP address in your router's list of devices. A DLNA speaker also needs the address of its description file, such as http://192.168.1.50:49152/description.xml.</p>
<p id="assistant" hidden>For AirPlay and rooms that play in step, use <a id="malink" href="#" target="_blank" rel="noopener">Music Assistant</a>.</p>
</section>
</main>
<p id="status" role="status" aria-live="polite">Choose a station and a speaker.</p>
<script>
"use strict";
const $ = (s) => document.querySelector(s);
const say = (t) => { $("#status").textContent = t; };
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}
function button(text, label, fn) {
  const b = document.createElement("button");
  b.textContent = text;
  b.setAttribute("aria-label", label);
  b.onclick = async () => { try { say((await fn()).said + "."); } catch (e) { say(e.message); } };
  return b;
}
function row(s, kinds) {
  const li = document.createElement("li");
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = s.name;
  const sub = document.createElement("small");
  sub.textContent = kinds[s.kind] + ", " + s.host;
  name.append(sub);
  const vol = document.createElement("input");
  vol.type = "number"; vol.min = 0; vol.max = 100; vol.value = 30; vol.setAttribute("aria-label", "Volume on " + s.name + ", 0 to 100");
  const set = button("Set volume", "Set the volume on " + s.name, () => api("api/volume", {id: s.id, level: vol.value}));
  li.append(name,
    button("Play", "Play on " + s.name, () => api("api/play", {id: s.id, station: $("#station").value})),
    button("Stop", "Stop " + s.name, () => api("api/stop", {id: s.id})),
    vol, set,
    button("Remove", "Remove " + s.name, async () => { const d = await api("api/speakers/remove", {id: s.id}); load(); return d; }));
  return li;
}
async function load() {
  const d = await api("api/speakers");
  $("#list").replaceChildren(...d.speakers.map((s) => row(s, d.kinds)));
  if (!d.speakers.length) { const li = document.createElement("li"); li.textContent = "No speakers yet. Add one below."; $("#list").append(li); }
  $("#warn").textContent = d.warning; $("#warn").hidden = !d.warning;
  if (d.assistant) { $("#malink").href = d.assistant; $("#assistant").hidden = false; }
  try {
    const st = await api("api/stations");
    $("#station").replaceChildren(...st.stations.map((s) => { const o = document.createElement("option"); o.value = s.id; o.textContent = s.name; return o; }));
  } catch (e) { $("#station").replaceChildren(); say(e.message); }
}
$("#add").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  try { const d = await api("api/speakers/add", {name: f.get("name"), kind: f.get("kind"), address: f.get("address")}); ev.target.reset(); load(); say(d.said + "."); }
  catch (e) { say(e.message); }
};
load();
</script>
</body>
</html>
"""
