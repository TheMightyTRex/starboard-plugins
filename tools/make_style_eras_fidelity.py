#!/usr/bin/env python3
"""Builds the full fidelity tier of the Style eras gallery: one page per era (20 with Mica and Liquid glass), a landing page, the shared
CSS and script. These pages are NOT limited by Starboard's styles API; they show what the API would need to carry (see the design note).

    python3 tools/make_style_eras_fidelity.py <output folder>      (the folder also holds the API tier, api-tier.html)
"""
import html
import json
import math
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "style_eras_fidelity"
out = pathlib.Path(sys.argv[1]).resolve()
(out / "eras").mkdir(parents=True, exist_ok=True)
(out / "assets").mkdir(exist_ok=True)
man = json.load(open(ROOT / "style-eras" / "starboard-plugin.json"))
meta = json.load(open(ROOT / "style-eras" / "eras.json"))["eras"]
extra = json.load(open(SRC / "extra.json"))  # Mica and Liquid glass notes, and the per-era full fidelity notes
meta.update(extra["extra_eras"])
NOTES = extra["notes"]
FAMS = ["Apple", "Google", "Microsoft", "Home computers", "Phones", "Game consoles"]
ORDER = {f: [] for f in FAMS}
names = {s["id"]: s["name"] for s in man["styles"]}
names.update({k: v["name"] for k, v in extra["extra_eras"].items()})
for i, e in meta.items():
    ORDER[e["family"]].append(i)
for f in ORDER:
    ORDER[f].sort(key=lambda i: meta[i]["sort"] if "sort" in meta[i] else int(i.split("-")[-1]) * 10 + (5 if i.startswith("era-liquid") or i.startswith("era-mica") else 0))


def spring(zeta, cycles, n=30):
    w = 2 * math.pi * cycles
    wd = w * math.sqrt(1 - zeta * zeta)
    pts = []
    for k in range(n + 1):
        t = k / n
        x = 1 - math.exp(-zeta * w * t) * (math.cos(wd * t) + zeta * w / wd * math.sin(wd * t))
        pts.append(f"{x:.3f}".rstrip("0").rstrip("."))
    pts[-1] = "1"
    return "linear(" + ", ".join(pts) + ")"


ROOT_VARS = (":root{--spring-soft:%s;--spring-bouncy:%s;--spring-fast:%s;--e-std:cubic-bezier(.4,0,.2,1);--e-m3:cubic-bezier(.2,0,0,1);--e-m3d:cubic-bezier(.05,.7,.1,1);--e-fluent:cubic-bezier(0,0,0,1);--e-metro:cubic-bezier(.1,.9,.2,1);--e-ios:cubic-bezier(.25,.1,.25,1)}"
             % (spring(0.85, 1.1), spring(0.55, 1.5), spring(0.9, 1.6)))

# every era CSS file
fam_css = {"Apple": "eras-apple.css", "Google": "eras-google.css", "Microsoft": "eras-microsoft.css"}
MORE = (SRC / "eras-more.css").read_text()
NEW = [i for i in meta if f".{i}{{" in MORE]  # eras drawn in eras-more.css; their palettes come from the manifest
PAL = {"text": "text", "muted": "text_muted", "surface": "surface", "bg": "bg", "raised": "surface_raised", "sunken": "surface_sunken", "border": "border", "divider": "divider",
       "accent": "accent", "accent-text": "accent_text", "soft": "accent_soft", "focus": "focus"}
pal_css = ""
for s in man["styles"]:
    if s["id"] in NEW:
        for mode in ("light", "dark"):
            sel = f".{s['id']}" if mode == "light" else f".{s['id']}[data-mode=dark]"
            pal_css += sel + "{" + ";".join(f"--{k}:{s[mode][v]}" for k, v in PAL.items()) + ";--desk-fallback:" + s[mode]["bg"] + "}\n"
(out / "assets" / "palettes.css").write_text("/* generated from the plug-in manifest */\n" + pal_css)
shutil.copy(SRC / "eras-more.css", out / "assets" / "eras-more.css")
shutil.copy(SRC / "eras-bold.css", out / "assets" / "eras-bold.css")
(out / "assets" / "base.css").write_text(ROOT_VARS + "\n" + (SRC / "base.css").read_text())
(out / "assets" / "engine.js").write_text((SRC / "engine.js").read_text())
for f in fam_css.values():
    shutil.copy(SRC / f, out / "assets" / f)

SVG = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
       '<symbol id="i-home" viewBox="0 0 24 24"><path d="M4 11l8-7 8 7v9H4z"/><path d="M10 20v-6h4v6"/></symbol>'
       '<symbol id="i-disk" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="6" rx="1"/><rect x="3" y="13" width="18" height="6" rx="1"/><path d="M7 8h.01M7 16h.01"/></symbol>'
       '<symbol id="i-down" viewBox="0 0 24 24"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></symbol>'
       '<symbol id="i-chart" viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-8M22 20H2"/></symbol>'
       '<symbol id="i-gear" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/></symbol>'
       '</defs></svg>')


def ic(n):
    return f'<svg class="ic" aria-hidden="true" focusable="false"><use href="#i-{n}"/></svg>'


E = html.escape


def css_links(i, m):
    if i in NEW:
        return '<link rel="stylesheet" href="../assets/palettes.css"><link rel="stylesheet" href="../assets/eras-more.css">'
    return f'<link rel="stylesheet" href="../assets/{fam_css[m["family"]]}"><link rel="stylesheet" href="../assets/eras-bold.css">'


DEFAULT_DARK = {"era-c64-1982", "era-dos-1985", "era-snes-1991", "era-mega-1988", "era-workbench-1987"}  # the look the system is remembered for is the dark set


def page(i):
    m, n = meta[i], NOTES[i]
    dm = "dark" if i in DEFAULT_DARK else "light"
    modes = n["modes"]  # "both" (the era had both), "light" (dark is an extra), "dark" none
    name = E(names[i])
    modebtns = ""
    if True:
        extra_dark = "" if modes == "both" else " (extra: the era had no dark set)"
        modebtns = (f'<span role="group" aria-label="Theme"><button type="button" data-setmode="light" aria-pressed="{str(dm == 'light').lower()}">Light</button> '
                    f'<button type="button" data-setmode="dark" aria-pressed="{str(dm == 'dark').lower()}" title="Dark{E(extra_dark)}">Dark{"*" if modes != "both" else ""}</button></span>')
    mo = m["motion"]
    app_rows = "".join(f"<li>{E(x)}</li>" for x in n["full"])
    gap_rows = "".join(f"<li>{E(x)}</li>" for x in n["gaps"])
    today = E(n["today"])
    bar = (f'<div class="gbar"><a href="../index.html">All eras</a><strong>{name}</strong>{modebtns}'
           f'<button type="button" id="fix" aria-pressed="false" title="Applies the minimum fixes: muted text contrast, edge contrast, focus ring and 44px targets">Make it accessible</button>'
           f'<button type="button" id="replay">Replay window open</button><button type="button" id="mini">Minimise and restore</button>'
           f'<a href="#notes">Notes</a><span id="mstate" role="status"></span></div>')
    menu = ('<div class="mi" role="none"><button type="button" role="menuitem" aria-haspopup="true" aria-expanded="false">{0}</button><div class="menu" role="menu" hidden>{1}</div></div>')

    def mi(label, items):
        return menu.format(label, "".join(f'<button type="button" role="menuitem">{x}</button>' for x in items))
    menubar = '<div class="menubar" role="menubar">' + mi("File", ["New window", "Open", "Close"]) + mi("Edit", ["Copy", "Paste"]) + mi("View", ["Larger text", "Full page"]) + mi("Help", ["Help topics", "About"]) + "</div>"
    side = ('<nav class="side" aria-label="Side menu"><a href="#" aria-current="page">' + ic("home") + "Home</a><a href=\"#\">" + ic("disk") + "Library</a><a href=\"#\">" + ic("down") + "Downloads</a><a href=\"#\">" + ic("chart") + "Activity</a><a href=\"#\">" + ic("gear") + "Settings</a></nav>")
    titlebar = lambda tid, t: (f'<div class="titlebar"><span class="tb-icon" aria-hidden="true"></span><h2 class="tb-title" id="{tid}">{t}</h2><span class="tb-btns" aria-hidden="true"><span class="tb-b tb-min"></span><span class="tb-b tb-max"></span><span class="tb-b tb-close"></span></span></div>')
    form = ('<section class="card" aria-labelledby="c3"><h3 class="card-h" id="c3">Add a note</h3><div class="field"><label for="n1">Name</label><input class="input" id="n1" value="Family films"></div>'
            '<div class="field"><label for="s1">Folder</label><select class="select" id="s1"><option>Films</option><option>Series</option><option>Music</option></select></div>'
            '<label class="chk"><input type="checkbox" checked>Keep a copy</label><label class="sw"><input type="checkbox" role="switch" checked>Check every night</label>'
            '<div class="row" style="margin-top:8px"><button class="btn primary" type="button">Save</button><button class="btn" type="button">Cancel</button></div></section>')
    overview = ('<div class="grid"><section class="card" aria-labelledby="c1"><h3 class="card-h" id="c1">Disk space</h3><p>2.1 TB free of 8 TB</p><div class="progress" role="img" aria-label="74 percent used" style="--w:74%"><span></span></div>'
                '<p style="margin-top:10px"><span class="chip">Healthy</span><span class="chip">3 disks</span></p></section>'
                '<section class="card" aria-labelledby="c2"><h3 class="card-h" id="c2">Downloads</h3><ul class="list"><li>Holiday film <span class="muted">82%</span></li><li>Concert <span class="muted">waiting</span></li><li>Album <span class="muted">done</span></li></ul></section>'
                + form + '</div>'
                '<div class="tbl-wrap"><table class="tbl"><caption class="muted" style="text-align:left;padding:8px 12px">Recent activity</caption><thead><tr><th scope="col">When</th><th scope="col">What</th><th scope="col">Result</th></tr></thead><tbody>'
                '<tr><td>02:10</td><td>Backup</td><td>Finished</td></tr><tr><td>01:00</td><td>Library check</td><td>No problems</td></tr><tr><td>00:30</td><td>Update check</td><td>Up to date</td></tr><tr><td>Yesterday</td><td>New film added</td><td>Ready</td></tr></tbody></table></div>')
    pane2 = '<div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">Disk</th><th scope="col">Used</th><th scope="col">State</th></tr></thead><tbody><tr><td>Films</td><td>5.1 TB</td><td>Healthy</td></tr><tr><td>Series</td><td>3.2 TB</td><td>Healthy</td></tr><tr><td>Backups</td><td>0.9 TB</td><td>Healthy</td></tr></tbody></table></div>'
    pane3 = ('<div class="card"><h3 class="card-h">Running now</h3><div class="field"><span class="lbl">Holiday film</span><div class="progress" role="img" aria-label="82 percent" style="--w:82%"><span></span></div></div>'
             '<div class="field"><span class="lbl">Checking</span><div class="progress busy" role="img" aria-label="Working"><span></span></div></div></div>')
    main = (f'<main class="main"><div class="head"><div><h1>Dashboard</h1><p>Your server at a glance, with made-up sample figures.</p></div><div class="acts"><button class="btn primary" type="button">Add an app</button><button class="btn" type="button" data-open-dlg>Check for updates</button></div></div>'
            '<div class="tabs" role="tablist" aria-label="Sections"><button role="tab" type="button" aria-selected="true" id="tb1" aria-controls="p1">Overview</button><button role="tab" type="button" aria-selected="false" tabindex="-1" id="tb2" aria-controls="p2">Disks</button><button role="tab" type="button" aria-selected="false" tabindex="-1" id="tb3" aria-controls="p3">Downloads</button></div>'
            f'<div class="pane" role="tabpanel" id="p1" aria-labelledby="tb1">{overview}</div><div class="pane" role="tabpanel" id="p2" aria-labelledby="tb2" hidden>{pane2}</div><div class="pane" role="tabpanel" id="p3" aria-labelledby="tb3" hidden>{pane3}</div></main>')
    win1 = (f'<section class="win" id="w1" aria-labelledby="t1">{titlebar("t1", "Starboard")}{menubar}<div class="body">{side}{main}</div>'
            '<div class="status"><span>3 disks healthy</span><span>Last check 02:10</span><span>Sample data</span></div></section>')
    sheet = ('<section class="win" aria-labelledby="t2">' + titlebar("t2", "Controls") + '<div class="sheet">'
             '<div><h3>Buttons</h3><div class="row"><button class="btn primary" type="button">Main</button><button class="btn" type="button">Plain</button><button class="btn" type="button" disabled>Unavailable</button></div></div>'
             '<div><h3>Tick boxes and choices</h3><label class="chk"><input type="checkbox" checked>Ticked</label><label class="chk"><input type="checkbox">Not ticked</label><label class="rad"><input type="radio" name="r" checked>One</label><label class="rad"><input type="radio" name="r">Two</label></div>'
             '<div><h3>Switch and slider</h3><label class="sw"><input type="checkbox" role="switch">Off</label><label class="sw"><input type="checkbox" role="switch" checked>On</label><label class="lbl" for="rg">Volume</label><input type="range" id="rg" value="60"></div>'
             '<div><h3>Progress</h3><div class="progress" role="img" aria-label="40 percent" style="--w:40%"><span></span></div><br><div class="progress busy" role="img" aria-label="Working"><span></span></div></div>'
             '<div><h3>Fields</h3><div class="field"><label for="n2">Text</label><input class="input" id="n2" value="Sample"></div><div class="field"><label for="s2">Choice</label><select class="select" id="s2"><option>First</option><option>Second</option></select></div></div>'
             '<div><h3>Chips and a menu</h3><p><span class="chip">Healthy</span><span class="chip">Paused</span></p><div class="menu static" role="menu"><button type="button" role="menuitem">Open</button><button type="button" role="menuitem">Rename</button><button type="button" role="menuitem">Remove</button></div></div>'
             '<div><h3>List and scroll bar</h3><div class="scroller" tabindex="0" role="region" aria-label="A scrolling list"><ul class="list"><li>First</li><li>Second</li><li>Third</li><li>Fourth</li><li>Fifth</li><li>Sixth</li></ul></div></div>'
             '</div></section>')
    dlg = ('<div class="scrim" id="scrim" hidden><div class="win" id="dlg" role="dialog" aria-modal="true" aria-labelledby="t3">' + titlebar("t3", "Updates") +
           '<div class="dlg-body"><p>Two updates are ready: Starboard 0.42.1 and a plug-in.</p><div class="dlg-acts"><button class="btn" type="button" data-close-dlg>Not now</button><button class="btn primary" type="button" data-close-dlg>Update now</button></div></div></div></div>')
    notes = (f'<aside class="notes" id="notes"><h2>{name}: notes</h2><p><strong>{E(m["family"])}</strong>, {E(m["era"])}, {E(m["years"])}. Inspired by {E(m["inspired_by"])}. Not made, approved or endorsed by the makers of the system that inspired it; no logos, icons, artwork or proprietary fonts.</p>'
             '<div class="two"><div><h3>What the plug-in can do today</h3><p>' + today + '</p>' + (f'<p><a href="../api-tier.html#{i}">Open the API tier preview of this style</a>.</p>' if i in {s["id"] for s in man["styles"]} else "<p>This style is in the Styles plug-in and Starboard itself.</p>") + '</div>'
             f'<div><h3>Full fidelity, as shown here</h3><ul>{app_rows}</ul></div></div>'
             f'<h3>What is approximated here</h3><p>{E(n["approx"])}</p>'
             f'<h3>What the styles API would need</h3><ul>{gap_rows}</ul>'
             f'<h3>Motion in this page</h3><p>{E(mo["signature"])}. Easing <code>{E(mo["easing"])}</code>, about {mo["duration_ms"]} ms. Confidence: <strong>{E(mo["confidence"])}</strong>. {E(mo["note"])} All movement stops when your device asks for less movement.</p>'
             '<h3>Contrast and size, measured now</h3><table id="fig"><thead><tr><th scope="col">What</th><th scope="col">Figure</th><th scope="col">Needs</th><th scope="col">Result</th></tr></thead><tbody></tbody></table>'
             '<p class="muted" style="color:#444">Measured from the colours the page uses. Over a texture, gradient or glass the base colour stands in, so the true figure varies. The era look is kept as it was; use Make it accessible in the top bar to compare with the minimum fixes. The sample window controls in the title bar are decorative.</p></aside>')
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{name}, full fidelity</title><link rel=\"stylesheet\" href=\"../assets/base.css\">{css_links(i, m)}</head>"
            f"<body class=\"era {i}\" data-mode=\"{dm}\" data-fix=\"off\">{SVG}{bar}<div class=\"desk\">{win1}{sheet}</div>{dlg}{notes}<script src=\"../assets/engine.js\"></script></body></html>")


for i in meta:
    (out / "eras" / f"{i}.html").write_text(page(i))

cards = {}
for f in ORDER:
    cards[f] = "".join(f'<li><a href="eras/{i}.html"><strong>{E(names[i])}</strong><br><span>{E(meta[i]["era"])}, {E(meta[i]["years"])}</span><br><span class="s">{E(NOTES[i]["one"])}</span></a></li>' for i in ORDER[f])
land = ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Style eras gallery</title><style>"
        ":root{--bg:#fff;--fg:#1a1a1a;--mut:#4a4a4a;--line:#767676;--acc:#0b57d0;--card:#f5f5f7}@media (prefers-color-scheme:dark){:root{--bg:#151515;--fg:#f2f2f2;--mut:#c8c8c8;--line:#8e8e8e;--acc:#8cc6ff;--card:#202020}}"
        "body{margin:0;padding:0 16px 48px;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}main{max-width:1200px;margin:0 auto}a{color:var(--acc)}"
        "ol{list-style:none;margin:0;padding:0;display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(min(100%,17rem),1fr))}ol a{display:block;height:100%;padding:12px 14px;background:var(--card);border:1px solid var(--line);border-radius:8px;color:var(--fg);text-decoration:none;min-height:44px}"
        "ol a:hover{border-color:var(--acc)}.s{color:var(--mut);font-size:.9rem}:focus-visible{outline:3px solid var(--acc);outline-offset:2px}h2{margin-top:32px}</style></head><body><main>"
        "<h1>Style eras gallery</h1><p>" + str(len(meta)) + " eras of Apple, Google, Microsoft, Amiga, Atari, Nokia, Nintendo and Sega design, each as a full page: a sample Starboard-like dashboard, a controls sheet, a dialog and the era's own motion. "
        "These full fidelity pages are <strong>not limited by Starboard's styles API</strong>: they show what the API would need to carry. Each page has a switch for light and dark, a <em>Make it accessible</em> button that applies the minimum fixes so you can compare, a note on what is approximated, and live contrast figures. "
        "Movement stops when your device asks for less. Inspired by, not made, approved or endorsed by the companies named; no logos, icons, artwork or proprietary fonts.</p>"
        "<p><a href=\"api-tier.html\">The API tier</a>: the 32 styles in the Style eras plug-in as Starboard can draw them today (the plug-in's manifest styles, colours and shapes only), with the motion table. <a href=\"shots/index.html\">Screenshots of the API tier</a>.</p>"
        + "".join(f"<h2>{f}</h2><ol>{cards[f]}</ol>" for f in ORDER) + "</main></body></html>")
(out / "index.html").write_text(land)
print(len(meta), "pages", sum(len((out / "eras" / f"{i}.html").read_bytes()) for i in meta) // len(meta), "bytes each")
