// Style eras gallery, full fidelity tier: behaviour only. Every movement checks reduced motion first.
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const b = document.body, mq = matchMedia("(prefers-reduced-motion: reduce)");
  const still = () => mq.matches;
  const cv = (n) => getComputedStyle(b).getPropertyValue(n).trim();
  const setStill = () => { document.documentElement.classList.toggle("still", still()); const m = $("#mstate"); if (m) m.textContent = still() ? "Motion: off (your device asks for less movement)" : "Motion: on"; };
  if (mq.addEventListener) mq.addEventListener("change", setStill);
  setStill();
  const play = (el, cls) => { if (still() || !el) return; el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); el.addEventListener("animationend", () => el.classList.remove(cls), { once: true }); };
  // light and dark, and the accessible fixes
  const q = new URLSearchParams(location.search);
  const setMode = (m) => { b.dataset.mode = m; $$("[data-setmode]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.setmode === m))); measure(); };
  $$("[data-setmode]").forEach((x) => x.addEventListener("click", () => setMode(x.dataset.setmode)));
  const fix = $("#fix");
  const setFix = (on) => { b.dataset.fix = on ? "on" : "off"; if (fix) fix.setAttribute("aria-pressed", String(on)); measure(); };
  if (fix) fix.addEventListener("click", () => setFix(b.dataset.fix !== "on"));
  // window open, minimise and restore
  const w1 = $("#w1");
  const replay = $("#replay"); if (replay) replay.addEventListener("click", () => play(w1, "opening"));
  const mini = $("#mini"); if (mini) mini.addEventListener("click", () => { if (still()) return; w1.classList.add("minimising"); w1.addEventListener("animationend", () => { w1.classList.remove("minimising"); play(w1, "opening"); }, { once: true }); });
  // menus
  const closeMenus = (focus) => $$(".menu:not(.static)").forEach((m) => { if (!m.hidden) { m.hidden = true; const t = m.previousElementSibling; t.setAttribute("aria-expanded", "false"); if (focus) t.focus(); } });
  $$(".mi>button").forEach((t) => { t.addEventListener("click", (e) => { e.stopPropagation(); const m = t.nextElementSibling, open = m.hidden; closeMenus(); if (open) { m.hidden = false; t.setAttribute("aria-expanded", "true"); play(m, "opening"); m.querySelector("button").focus(); } }); });
  $$(".menu:not(.static)").forEach((m) => m.addEventListener("keydown", (e) => { const it = $$("button", m), i = it.indexOf(document.activeElement); if (e.key === "ArrowDown") { it[(i + 1) % it.length].focus(); e.preventDefault(); } if (e.key === "ArrowUp") { it[(i - 1 + it.length) % it.length].focus(); e.preventDefault(); } if (e.key === "Escape") { closeMenus(true); e.stopPropagation(); } }));
  document.addEventListener("click", () => closeMenus());
  // tabs with the era's page transition
  const tabs = $$("[role=tab]"), panes = $$(".pane");
  const pick = (i, focus) => { const old = tabs.findIndex((t) => t.getAttribute("aria-selected") === "true"); tabs.forEach((t, k) => { t.setAttribute("aria-selected", String(k === i)); t.tabIndex = k === i ? 0 : -1; }); panes.forEach((p, k) => { p.hidden = k !== i; }); b.style.setProperty("--dir", i >= old ? 1 : -1); const p = panes[i]; p.style.animation = "none"; void p.offsetWidth; p.style.animation = ""; if (focus) tabs[i].focus(); };
  tabs.forEach((t, i) => { t.addEventListener("click", () => pick(i)); t.addEventListener("keydown", (e) => { if (e.key === "ArrowRight") pick((i + 1) % tabs.length, true); if (e.key === "ArrowLeft") pick((i - 1 + tabs.length) % tabs.length, true); }); });
  // dialog
  const scrim = $("#scrim"), dlg = $("#dlg"); let opener = null;
  const openD = (from) => { opener = from; scrim.hidden = false; scrim.classList.remove("closing"); scrim.classList.add("open"); $("button", dlg).focus(); };
  const closeD = () => { const done = () => { scrim.hidden = true; scrim.classList.remove("open", "closing"); if (opener) opener.focus(); }; if (still()) return done(); scrim.classList.add("closing"); let ended = false; const f = () => { if (!ended) { ended = true; done(); } }; dlg.addEventListener("animationend", f, { once: true }); setTimeout(f, 700); };
  $$("[data-open-dlg]").forEach((x) => x.addEventListener("click", () => openD(x)));
  $$("[data-close-dlg]").forEach((x) => x.addEventListener("click", closeD));
  document.addEventListener("keydown", (e) => { if (scrim.hidden) return; if (e.key === "Escape") closeD(); if (e.key === "Tab") { const f = $$("button", dlg), i = f.indexOf(document.activeElement); if (e.shiftKey && i <= 0) { f[f.length - 1].focus(); e.preventDefault(); } else if (!e.shiftKey && i === f.length - 1) { f[0].focus(); e.preventDefault(); } } });
  // ripple and reveal, only where the era has them
  const hot = ".btn,.tabs [role=tab],.side a,.menu button,.list li";
  document.addEventListener("pointerdown", (e) => { const t = e.target.closest(hot); if (!t || t.disabled || cv("--ripple") !== "1" || still()) return; const r = t.getBoundingClientRect(), s = Math.max(r.width, r.height) * 2.2, x = document.createElement("span"); x.className = "rip"; x.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX - r.left - s / 2}px;top:${e.clientY - r.top - s / 2}px`; if (getComputedStyle(t).position === "static") t.style.position = "relative"; t.appendChild(x); x.addEventListener("animationend", () => x.remove()); });
  document.addEventListener("pointermove", (e) => { if (cv("--reveal") !== "1" || still()) return; const t = e.target.closest(hot); if (!t) return; const r = t.getBoundingClientRect(); t.style.setProperty("--mx", e.clientX - r.left + "px"); t.style.setProperty("--my", e.clientY - r.top + "px"); });
  // contrast and size figures, measured on the page as it is now
  const P = (c) => { const m = (c.match(/-?[\d.]+(?:e-?\d+)?/g) || []).map(Number); const k = /^color\(srgb/.test(c) ? 255 : 1; return [m[0] * k, m[1] * k, m[2] * k, m.length > 3 ? m[3] : 1]; };
  const L = (c) => { const f = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]; };
  const CR = (a, c) => { const x = L(a), y = L(c); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const effBg = (el) => { const layers = []; for (let e = el; e; e = e.parentElement) { const c = P(getComputedStyle(e).backgroundColor); if (c[3] > 0) { layers.push(c); if (c[3] >= 0.99) break; } } let col = [255, 255, 255]; layers.reverse().forEach((c) => { col = col.map((v, i) => c[3] * c[i] + (1 - c[3]) * v); }); return col; };
  const probe = (v) => { const p = document.createElement("i"); p.style.color = `var(${v})`; b.appendChild(p); const c = P(getComputedStyle(p).color); p.parentNode.removeChild(p); return c; };
  function measure() {
    const out = $("#fig tbody"); if (!out) return;
    const rows = []; const add = (name, a, c, need) => { const r = CR(a, c); rows.push(`<tr><th scope="row">${name}</th><td>${r.toFixed(2)}:1</td><td>${need}:1</td><td>${r >= need ? "meets" : "below"}</td></tr>`); };
    const txt = $(".card p"), mut = $(".muted"), pri = $(".btn.primary"), inp = $(".input"), tb = $(".tabs [role=tab]:not([aria-selected=true])");
    if (txt) add("Body text on card", P(getComputedStyle(txt).color), effBg(txt), 4.5);
    if (mut) add("Muted text on page", P(getComputedStyle(mut).color), effBg(mut), 4.5);
    if (tb) add("Idle tab text", P(getComputedStyle(tb).color), effBg(tb), 4.5);
    if (pri) { const cs = getComputedStyle(pri), fg = P(cs.color), stops = (cs.backgroundImage.match(/rgba?\([^)]*\)/g) || []).map(P).filter((c) => c[3] > 0.5); if (stops.length) { stops.sort((a, c) => CR(fg, a) - CR(fg, c)); add("Main button text (worst colour of its gradient)", fg, stops[0], 4.5); } else add("Main button text", fg, P(cs.backgroundColor)[3] > 0.5 ? P(cs.backgroundColor) : effBg(pri), 4.5); }
    if (inp) { const cs = getComputedStyle(inp); add("Field edge on its surroundings", P(cs.borderTopColor), effBg(inp.parentElement), 3); }
    add("Focus ring on the card", probe("--focus"), effBg(txt || b), 3);
    const sizes = $$(".btn:not([disabled]),.input,.select,.tabs [role=tab],.side a,.chk,.rad,.sw").map((e) => e.getBoundingClientRect().height).filter((h) => h > 0); const mn = Math.round(Math.min(...sizes));
    rows.push(`<tr><th scope="row">Smallest control height</th><td>${mn}px</td><td>44px</td><td>${mn >= 43.5 ? "meets" : "below"}</td></tr>`);
    out.innerHTML = rows.join("");
  }
  addEventListener("load", () => { setMode(q.get("mode") || b.dataset.mode || "light"); play(w1, "opening"); measure(); });
})();
