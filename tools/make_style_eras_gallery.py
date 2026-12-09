#!/usr/bin/env python3
"""Builds the Style eras gallery: one page per style (a sample app screen drawn with Starboard's own stylesheets and the CSS Starboard
writes for each style) and an index with era notes and a motion table. Needs a Starboard checkout; writes only to the folder given.

    python3 tools/make_style_eras_gallery.py <starboard checkout> <output folder>
"""
import html
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sb, out = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
sys.path[:0] = [str(sb), str(sb / "tools")]
from apply_shell import shell  # noqa: E402
from starboard import plugin_styles  # noqa: E402

man = json.load(open(ROOT / "style-eras" / "starboard-plugin.json"))
eras = json.load(open(ROOT / "style-eras" / "eras.json"))["eras"]
PID = man["id"]
out.mkdir(parents=True, exist_ok=True)
for d in ("css", "fonts"):
    shutil.copytree(sb / "web" / d, out / "app" / d, dirs_exist_ok=True)
css = plugin_styles.css(PID, man["styles"])
(out / "styles.css").write_text(css)

MAIN = """<main id="main" tabindex="-1" class="page dash-page">
<div class="page-head"><div class="page-head__text"><h1>Dashboard</h1><p class="page-head__summary">Your server at a glance, with made-up sample figures.</p></div>
<div class="actions"><button class="btn btn--primary" type="button">Add an app</button><button class="btn" type="button">Check for updates</button></div></div>
<div class="dash-grid" style="display:grid;gap:var(--space-4);grid-template-columns:repeat(auto-fit,minmax(15rem,1fr))">
<section class="dash-card" aria-labelledby="c1"><h2 class="dash-card__title" id="c1">Disk space</h2><p>2.1 TB free of 8 TB</p>
<div class="progress" role="img" aria-label="74 percent used"><span style="width:74%"></span></div><p><span class="chip">Healthy</span> <span class="chip">3 disks</span></p></section>
<section class="dash-card" aria-labelledby="c2"><h2 class="dash-card__title" id="c2">Downloads</h2><p>4 running, 2 waiting</p>
<p class="small">Next check in 5 minutes.</p><button class="btn" type="button">Pause all</button></section>
<section class="dash-card" aria-labelledby="c3"><h2 class="dash-card__title" id="c3">Add a note</h2>
<label class="field__label" for="n">Name</label><input class="input" id="n" value="Family films"><button class="btn btn--primary" type="button">Save</button> <button class="btn btn--danger" type="button">Remove</button></section>
</div>
<div class="notice" role="status" style="margin-top:var(--space-4)"><p>Backup finished at 02:10. Nothing needs your attention.</p></div>
</main>"""
SCRIPT = """<script>
const q = new URLSearchParams(location.search), id = q.get("style") || "", dark = q.get("mode") === "dark";
const r = document.documentElement;
if (id) r.setAttribute("data-style", "%s." + id);
r.classList.toggle("is-dark", dark); r.setAttribute("data-theme", dark ? "dark" : "light");
document.querySelectorAll("[data-version-short]").forEach((n) => { n.textContent = "0.42.0"; });  // Starboard fills this in
document.querySelectorAll("a").forEach((a) => a.addEventListener("click", (e) => e.preventDefault()));
</script>""" % PID
head = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Style eras preview</title>' + "".join(
    f'<link rel="stylesheet" href="app/css/{n}.css">' for n in ("tokens", "palettes", "components", "app", "designs", "apps", "dashboard")) + '<link rel="stylesheet" href="styles.css"></head>'
(out / "preview.html").write_text(head + '<body class="page-apps with-rail">' + shell("dashboard.html") + MAIN + SCRIPT + "</body></html>")

E = html.escape
cards, rows = [], []
for s in man["styles"]:
    e, m = eras[s["id"]], eras[s["id"]]["motion"]
    lo, da = (f"preview.html?style={s['id']}&mode={k}" for k in ("light", "dark"))
    cards.append(f"""<article class="era" id="{s['id']}" data-fam="{e['family']}"><h3>{E(s['name'])}</h3>
<p class="meta"><strong>{E(e['family'])}</strong>: {E(e['era'])}, {E(e['years'])}</p>
<p>Inspired by {E(e['inspired_by'])}.</p>
<div class="pair"><figure><iframe loading="lazy" title="{E(s['name'])}, light" src="{lo}"></iframe><figcaption>Light (<a href="{lo}">open</a>)</figcaption></figure>
<figure><iframe loading="lazy" title="{E(s['name'])}, dark" src="{da}"></iframe><figcaption>Dark (<a href="{da}">open</a>)</figcaption></figure></div>
<p><strong>Approximated:</strong> {E(e['approximated'])}</p>
<p><strong>Motion in the era:</strong> {E(m['signature'])}. <button type="button" class="try" data-ease="{E(m['easing'])}" data-ms="{m['duration_ms']}" data-demo="{m['demo']}">Try the motion</button>
<span class="demo" aria-hidden="true"></span></p></article>""")
    rows.append(f"<tr><th scope=\"row\">{E(s['name'])}</th><td>{E(m['signature'])}</td><td><code>{E(m['easing'])}</code></td><td>{m['duration_ms']} ms</td><td>{E(m['confidence'])}</td><td>{E(m['note'])}</td></tr>")
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Style eras gallery</title>
<style>
:root{{--bg:#fff;--fg:#1a1a1a;--mut:#4a4a4a;--line:#767676;--acc:#0b5cad;--card:#f5f5f7}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151515;--fg:#f2f2f2;--mut:#c8c8c8;--line:#8e8e8e;--acc:#8cc6ff;--card:#202020}}}}
body{{margin:0;padding:0 16px 48px;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}}
main{{max-width:1200px;margin:0 auto}} h1{{font-size:1.8rem}} a{{color:var(--acc)}} .mut,.meta{{color:var(--mut)}}
.grid{{display:grid;gap:24px;grid-template-columns:repeat(auto-fit,minmax(min(100%,34rem),1fr))}}
.era{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px}} .pair{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}
iframe{{width:100%;height:340px;border:1px solid var(--line);border-radius:4px;background:#fff}} figure{{margin:0}} figcaption{{font-size:.85rem;color:var(--mut)}}
table{{border-collapse:collapse;width:100%;font-size:.9rem}} th,td{{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
.scroll{{overflow-x:auto}} button{{min-height:44px;min-width:44px;font:inherit;padding:0 14px;border:2px solid var(--fg);background:transparent;color:var(--fg);border-radius:6px;cursor:pointer}}
button:focus-visible,a:focus-visible{{outline:3px solid var(--acc);outline-offset:2px}} .demo{{display:inline-block;width:28px;height:28px;border-radius:6px;background:var(--acc);vertical-align:middle;margin-left:12px}}
.filter{{margin:12px 0}} @media (max-width:700px){{.pair{{grid-template-columns:1fr}}}}
</style></head><body><main><p><a href="index.html">Back to the full fidelity era pages</a></p><h1>Style eras gallery: the API tier</h1><p><a href="shots/index.html">Screenshots of every style</a>, and the check results.</p>
<p>{len(man['styles'])} styles from three design histories. Each preview is a made-up sample screen drawn with Starboard's own stylesheets and the CSS Starboard writes from the plug-in's styles, so it is what a person gets in Display. The existing styles Mica (Windows 11 era) and Liquid glass (2025 Apple era) in the Styles plug-in complete the families.</p>
<p><strong>Motion.</strong> Starboard's styles cannot set motion today (see the design note). The motion shown here is each era's own, drawn by this page only, for reference. It stops when you ask your device for less movement.</p>
<div class="filter" role="group" aria-label="Show"><button type="button" data-f="">All</button> <button type="button" data-f="Apple">Apple</button> <button type="button" data-f="Google">Google</button> <button type="button" data-f="Microsoft">Microsoft</button></div>
<div class="grid">{"".join(cards)}</div>
<h2>Motion table</h2><p class="mut">Confidence: published means the value comes from the design language's own guidelines; approximate and recalled mean a best estimate to check before relying on it.</p>
<div class="scroll"><table><thead><tr><th scope="col">Style</th><th scope="col">Signature motion</th><th scope="col">Easing</th><th scope="col">Typical duration</th><th scope="col">Confidence</th><th scope="col">Note</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<script>
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
document.querySelectorAll(".try").forEach((b) => b.addEventListener("click", () => {{
  const d = b.parentElement.querySelector(".demo");
  if (still()) {{ b.textContent = "Movement is off on this device"; return; }}
  const ms = +b.dataset.ms, ease = b.dataset.ease, kind = b.dataset.demo;
  const to = {{ steps: [{{ transform: "scale(.2)", opacity: .3 }}, {{ transform: "none", opacity: 1 }}], scale: [{{ transform: "scale(.85)", opacity: 0 }}, {{ transform: "none", opacity: 1 }}], fade: [{{ opacity: 0 }}, {{ opacity: 1 }}],
    slide: [{{ transform: "translateX(-40px)", opacity: 0 }}, {{ transform: "none", opacity: 1 }}], pulse: [{{ transform: "scale(1)" }}, {{ transform: "scale(1.25)" }}, {{ transform: "scale(1)" }}], ripple: [{{ boxShadow: "0 0 0 0 currentColor", opacity: 1 }}, {{ boxShadow: "0 0 0 24px transparent", opacity: .6 }}],
    axis: [{{ transform: "translateX(30px)", opacity: 0 }}, {{ transform: "none", opacity: 1 }}], turn: [{{ transform: "perspective(200px) rotateY(-70deg)", opacity: 0 }}, {{ transform: "none", opacity: 1 }}], emphasized: [{{ transform: "translateY(24px)", opacity: 0 }}, {{ transform: "none", opacity: 1 }}],
    spring: [{{ transform: "translateY(24px) scale(.9)" }}, {{ transform: "translateY(-5px) scale(1.04)", offset: .6 }}, {{ transform: "none" }}], none: [{{ opacity: 1 }}, {{ opacity: 1 }}] }}[kind];
  d.animate(to, {{ duration: Math.max(ms, 1), easing: kind === "steps" ? ease : kind === "spring" ? "cubic-bezier(.3,1.4,.5,1)" : ease }});
}}));
document.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => document.querySelectorAll(".era").forEach((a) => {{ a.hidden = b.dataset.f && a.dataset.fam !== b.dataset.f; }})));
</script></main></body></html>"""
(out / "api-tier.html").write_text(page)
sizes = {s["id"]: len(plugin_styles.css(PID, [s]).encode()) for s in man["styles"]}
print(json.dumps({"styles": len(sizes), "css_total_bytes": sum(sizes.values()), "per_style": sizes}))
