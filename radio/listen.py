"""The listen page: every station in your list on one page, with Play and a Cast button. Read only, so it is safe to share
on your home network. Casting is a setting (casting, on by default). Google's Cast script is not loaded until someone selects
Cast, and never when casting is off.
"""

LISTEN = """<!doctype html>
<html lang="en-GB" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Radio stations</title>
<link rel="stylesheet" href="ds-tokens.css">
<link rel="stylesheet" href="ds-components.css">
<script src="theme.js"></script>
<style>
body { margin: 0; background: var(--color-bg); color: var(--color-text, CanvasText); font: 1rem/1.5 system-ui, sans-serif; }
main { max-width: 48rem; margin: 0 auto; padding: 1rem 1rem 8rem; }
h1, h2 { margin: 1rem 0 .5rem; }
ul { list-style: none; margin: 0; padding: 0; }
li { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; padding: .5rem 0; border-top: 1px solid var(--color-border); }
li .name { flex: 1 1 12rem; }
li small { display: block; opacity: .8; }
button { min-height: 2.75rem; font: inherit; }
#bar { position: sticky; bottom: 0; background: var(--color-bg); border-top: 2px solid var(--color-border); padding: .75rem 1rem; }
#bar audio { width: 100%; }
#bar .row { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; }
.notice { padding: .5rem .75rem; border: 1px solid var(--color-border); border-radius: .5rem; }
</style>
</head>
<body>
<main>
<h1>Radio stations</h1>
<p id="warn" class="notice" hidden></p>
<div id="groups"></div>
<p id="empty" hidden>No stations yet. Add some in the <a href="./">player</a>.</p>
<p><a href="./">Find and manage stations</a></p>
</main>
<div id="bar">
<p id="now" role="status" aria-live="polite">Choose a station to listen.</p>
<div class="row">
<button id="cast" type="button" hidden>Cast to a speaker</button>
<button id="stopcast" type="button" hidden>Stop casting</button>
</div>
<audio id="audio" controls preload="none"></audio>
</div>
<script>
"use strict";
const $ = (s) => document.querySelector(s);
const say = (t) => { $("#now").textContent = t; };
const SDK = "https://www.gstatic.com/cv/js/sender/v1/cast_sender.js?loadCastFramework=1";
let current = null, base = "", castOn = false, ready = null;
function absolute(s) { return (base || new URL(".", location.href).href.replace(/\\/$/, "")) + "/stream/" + s.id; }
function mime(s) { return /aac/i.test(s.codec || "") ? "audio/aac" : "audio/mpeg"; }
function session() { return castOn && window.cast && cast.framework ? cast.framework.CastContext.getInstance().getCurrentSession() : null; }
function loadCast() {
  if (ready) return ready;
  ready = new Promise((ok, no) => {
    if (!window.isSecureContext) { no(new Error("Casting needs this page to be opened at an https:// address.")); return; }
    const timer = setTimeout(() => no(new Error("Cast did not start. Casting needs Google Chrome or Microsoft Edge.")), 10000);
    window.__onGCastApiAvailable = (yes) => {
      clearTimeout(timer);
      if (!yes) { no(new Error("This browser cannot cast. Use Google Chrome or Microsoft Edge.")); return; }
      cast.framework.CastContext.getInstance().setOptions({
        receiverApplicationId: chrome.cast.media.DEFAULT_MEDIA_RECEIVER_APP_ID,
        autoJoinPolicy: chrome.cast.AutoJoinPolicy.ORIGIN_SCOPED});
      ok();
    };
    const s = document.createElement("script");
    s.src = SDK;
    s.onerror = () => { clearTimeout(timer); no(new Error("Could not reach Google Cast. Check your internet connection.")); };
    document.head.append(s);
  });
  ready.catch(() => { ready = null; });
  return ready;
}
async function send(s) {
  const sess = session();
  const info = new chrome.cast.media.MediaInfo(absolute(s), mime(s));
  info.streamType = chrome.cast.media.StreamType.LIVE;
  info.metadata = new chrome.cast.media.GenericMediaMetadata();
  info.metadata.title = s.name;
  await sess.loadMedia(new chrome.cast.media.LoadRequest(info));
  say("Casting " + s.name + " to " + sess.getCastDevice().friendlyName + ".");
}
function play(s) {
  current = s;
  if (session()) { $("#audio").pause(); send(s).catch((e) => say("Could not cast " + s.name + ". " + (e && e.message ? e.message : ""))); return; }
  const a = $("#audio");
  a.src = "stream/" + s.id;
  say("Starting " + s.name + "...");
  a.play().then(() => say("Playing " + s.name + "."), (e) => say("Could not play " + s.name + ". " + (e && e.message ? e.message : "")));
  if ("mediaSession" in navigator) navigator.mediaSession.metadata = new MediaMetadata({title: s.name, artist: "Radio"});
}
$("#cast").onclick = async () => {
  say("Looking for speakers...");
  try {
    await loadCast();
    const ctx = cast.framework.CastContext.getInstance();
    await ctx.requestSession();
    castOn = true;
    $("#stopcast").hidden = false;
    if (current) { $("#audio").pause(); await send(current); } else say("Connected. Choose a station to cast.");
  } catch (e) {
    const m = typeof e === "string" ? (e === "cancel" ? "No speaker chosen." : (e === "session_error" || e === "receiver_unavailable") ? "No speaker could be reached. Check that it is on the same network as this device." : "Could not cast: " + e + ".") : e.message;
    say(m);
  }
};
$("#stopcast").onclick = () => {
  const sess = session();
  if (sess) sess.endSession(true);
  castOn = false;
  $("#stopcast").hidden = true;
  say("Stopped casting.");
};
function row(s) {
  const li = document.createElement("li");
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = s.name;
  const sub = document.createElement("small");
  sub.textContent = [s.country, s.codec, s.bitrate ? s.bitrate + " kbps" : "", s.tags].filter(Boolean).join(", ");
  name.append(sub);
  const b = document.createElement("button");
  b.textContent = "Play";
  b.setAttribute("aria-label", "Play " + s.name);
  b.onclick = () => play(s);
  li.append(name, b);
  return li;
}
async function load() {
  const r = await fetch("api/stations");
  const d = await r.json();
  base = d.stream_base || "";
  if (d.warning && d.casting) { $("#warn").textContent = d.warning; $("#warn").hidden = false; }
  $("#cast").hidden = !d.casting;
  const by = {};
  for (const s of d.stations) (by[s.group || "Stations"] = by[s.group || "Stations"] || []).push(s);
  const box = $("#groups");
  box.replaceChildren();
  for (const g of Object.keys(by)) {
    const h = document.createElement("h2");
    h.textContent = g;
    const ul = document.createElement("ul");
    ul.setAttribute("aria-label", g);
    ul.append(...by[g].map(row));
    box.append(h, ul);
  }
  $("#empty").hidden = d.stations.length > 0;
}
load().catch(() => say("Could not load the stations."));
</script>
</body>
</html>
"""
