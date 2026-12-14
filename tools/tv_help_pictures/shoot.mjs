// Takes the TV channel studio's help pictures (help/images/tv-station/<topic>-<n>.png) from the made-up example server
// (tools/tv_a11y/serve.py), marked up with Starboard's annotate.js: a red outline round each control (at most three), a curved arrow
// and a step badge whose number is the step in the topic. Run by tools/tv_help_pictures/shoot.sh. ONLY="media-library,break-grids" takes just those topics.
// A picture whose mark-up check fails is not written, is listed at the end and the run fails. Light by default; a "-dark" picture uses the dark display preference.
import { chromium } from "playwright";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
const BASE = process.env.BASE, TOKEN = process.env.TOKEN, OUT = process.env.OUT || "/out";
const ONLY = (process.env.ONLY || "").split(",").filter(Boolean);
const annotate = readFileSync(new URL("./annotate.js", import.meta.url), "utf8");
const API = `${BASE}/t/${TOKEN}/studio/api`;
const j = (path, body) => fetch(`${API}/${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}).then((r) => r.json());
const cid = (await j("model")).channels[0].id;
const kid = (await j("kits")).kits[0]?.id;
const R = (p, role, name, o = {}) => p.getByRole(role, { name, ...o });
const DARK = { theme: "dark" };
const shots = [];
// S(file, hash, { prefs, h, prep(page), marks: [{ t: (page) => locator | [locators], step, side }], steps })
const S = (file, hash, spec) => shots.push({ file, hash, steps: [], marks: [], ...spec });
const ch = `/channel/${cid}`;

S("studio-overview-1.png", "/", { steps: [3], marks: [{ t: (p) => ["Networks and channels", "Schedule", "Broadcast packs", "Media library", "Station settings"].map((n) => R(p, "link", n, { exact: true }).first()), step: 3, side: "bottom" }] });
S("studio-overview-1-dark.png", "/", { prefs: DARK, steps: [3], marks: [{ t: (p) => ["Networks and channels", "Schedule", "Broadcast packs", "Media library", "Station settings"].map((n) => R(p, "link", n, { exact: true }).first()), step: 3, side: "bottom" }] });
S("studio-overview-2.png", "/", { prep: (p) => R(p, "button", "Display preferences", { exact: true }).click(), marks: [{ t: (p) => R(p, "button", "Display preferences", { exact: true }), side: "left" }] });
S("studio-overview-3.png", `/schedule/week/${cid}`, { prep: async (p) => { await R(p, "tab", "Week grid").focus(); await p.keyboard.press("ArrowRight"); await p.waitForTimeout(500); }, marks: [{ t: (p) => p.getByRole("tablist").first(), side: "bottom" }] });

S("schedule-three-views-1.png", `/schedule/week/${cid}`, { h: 1000,
  prep: async (p) => { await p.getByLabel("Film or series").fill("Harbour"); await R(p, "button", "Search", { exact: true }).click(); await p.waitForTimeout(600); await R(p, "button", /Choose Harbour lights/).click(); await p.waitForTimeout(500); },
  steps: [1, 2, 3], marks: [{ t: (p) => p.getByText(/^Chosen:/).first(), step: 1 }, { t: (p) => p.getByLabel("Start the series"), step: 2 }, { t: (p) => R(p, "button", /Place Harbour lights on Tuesday at 06:00/), step: 3, side: "bottom" }] });
S("schedule-three-views-2.png", `/schedule/times/${cid}`, { marks: [{ t: (p) => p.getByLabel("Days").first() }, { t: (p) => p.getByLabel("Time", { exact: true }) }, { t: (p) => R(p, "button", "Add the show") }] });
S("schedule-three-views-3.png", `/schedule/next24/${cid}`, { marks: [{ t: (p) => R(p, "button", "Refresh the guide") }, { t: (p) => R(p, "button", /^Breaks: Harbour lights/).first(), side: "left" }] });
S("schedule-three-views-4.png", `/schedule/next24/${cid}`, {
  prep: async (p) => { await R(p, "button", /^Breaks: Harbour lights/).first().click(); await p.waitForTimeout(500); for (const t of ["8:00", "16:00"]) { await p.getByLabel(/Add a break at/).fill(t); await R(p, "button", "Add the break").click(); await p.waitForTimeout(500); } },
  steps: [1], marks: [{ t: (p) => [p.getByLabel(/Add a break at/), R(p, "button", "Add the break")], step: 1, side: "left" }] });

S("new-repeat-auto-flag-1.png", `${ch}/lineup`, { steps: [1], marks: [{ t: (p) => p.getByRole("heading", { name: "Label on each programme" }).locator("xpath=following::*[self::select or self::table][1]"), step: 1 }] });
S("new-repeat-auto-flag-2.png", `/schedule/week/${cid}`, { steps: [2], marks: [{ t: (p) => p.getByText("Label and start of each programme").first(), step: 2 }] });
S("new-repeat-auto-flag-3.png", `/schedule/next24/${cid}`, { marks: [{ t: (p) => p.getByText(/^(New|Repeat|Auto)/).first() }] });

S("break-grids-1.png", `${ch}/breaks`, { h: 1000, still: true, marks: [{ t: (p) => [p.getByLabel("Break between programmes"), p.getByLabel("Breaks inside programmes", { exact: true }), p.getByLabel("Where breaks inside programmes go")], side: "bottom" }, { t: (p) => p.getByLabel("How the columns are used").first() }] });
S("break-grids-2.png", `${ch}/breaks`, { steps: [1, 2, 3], marks: [{ t: (p) => p.getByLabel("Add to").first(), step: 1 }, { t: (p) => p.locator("summary").nth(1), step: 2 }, { t: (p) => p.getByLabel("Break length").first(), step: 3 }] });
S("break-grids-3.png", `${ch}/breaks`, { marks: [{ t: (p) => p.getByRole("heading", { name: "Preview of in between programmes" }) }, { t: (p) => p.getByRole("list", { name: /^Column 1: \d+ pieces/ }).first() }] });

S("media-library-1.png", "/media/idents", { steps: [1, 2], marks: [{ t: (p) => p.getByLabel("Assign new files to"), step: 1 }, { t: (p) => R(p, "button", "Choose files"), step: 2 }] });
S("media-library-2.png", "/media/idents", { prep: async (p) => { await p.getByLabel("Folder label").fill("Evening films"); await p.getByLabel("Server folder path").fill("evening"); }, marks: [{ t: (p) => p.getByLabel("Folder label") }, { t: (p) => p.getByLabel("Server folder path") }, { t: (p) => R(p, "button", "Mount folder") }] });
S("media-library-3.png", "/media/idents", { h: 1000, prep: async (p) => { const c = p.getByRole("checkbox", { name: /^Choose idents-/ }); for (let i = 0; i < 2; i++) await c.nth(i).check({ force: true }); }, marks: [{ t: (p) => p.getByRole("row").filter({ hasText: "idents-0.mp4" }).first() }, { t: (p) => R(p, "button", /^Add \d+ chosen to network-wide/) }] });
S("media-library-4.png", "/media/extras", { h: 1100, steps: [3, 4], marks: [{ t: (p) => [p.getByLabel("YouTube address"), R(p, "button", "Add the address")], step: 3 }, { t: (p) => p.getByRole("table").filter({ hasText: "Take off the list" }).first(), step: 4 }] });

S("trim-music-in-the-studio-1.png", "/media/music", { marks: [{ t: (p) => [R(p, "button", "Listen to Morning"), R(p, "button", "Trim Morning for a short title clip"), R(p, "button", "Use Morning for coming-up trailers")] }] });
S("trim-music-in-the-studio-2.png", "/media/music", { h: 1100, prep: async (p) => { await R(p, "button", "Trim Morning for a short title clip").click(); await p.waitForTimeout(600); }, steps: [3, 5], marks: [{ t: (p) => [p.getByLabel(/Trim from/), p.getByLabel(/Trim to/)], step: 3 }, { t: (p) => R(p, "button", "Save this trim"), step: 5 }] });
S("trim-music-in-the-studio-3.png", "/media/music", { marks: [{ t: (p) => p.getByRole("heading", { name: "Music on short title clips" }) }, { t: (p) => R(p, "link", "Open the credits as plain text") }] });

S("station-settings-1.png", "/settings", { h: 2400, marks: ["Corner logo and overlays", "Playing programmes", "Coming-up trailers"].map((n) => ({ t: (p) => p.getByRole("heading", { name: n }) })) });
S("station-settings-2.png", "/settings", { prep: (p) => p.getByRole("heading", { name: "Kept in Starboard" }).scrollIntoViewIfNeeded(), marks: [{ t: (p) => p.getByRole("heading", { name: "Kept in Starboard" }) }] });
S("station-settings-3.png", `${ch}/branding`, { prep: async (p) => { await p.goto(`${BASE}/t/${TOKEN}/studio#/settings`); await p.reload(); await p.waitForSelector("#studio-main-heading", { state: "attached" }); await p.waitForTimeout(900); const el = p.getByRole("combobox", { name: /^Size/ }).first(); await el.selectOption({ index: 1 }); await p.waitForTimeout(800); await p.goto(`${BASE}/t/${TOKEN}/studio#${ch}/branding`); await p.reload(); await p.waitForSelector("#studio-main-heading", { state: "attached" }); await p.waitForTimeout(900); }, marks: [{ t: (p) => p.getByText("Station default").first() }] });
S("back-up-and-go-back-1.png", "/settings", { marks: [{ t: (p) => R(p, "link", "Station settings", { exact: true }).first() }, { t: (p) => p.getByRole("heading", { name: "Station settings" }) }] });
S("back-up-and-go-back-2.png", "/", { marks: [{ t: (p) => p.getByRole("heading", { name: "Channels" }) }] });
S("back-up-and-go-back-3.png", `${ch}/lineup`, { marks: [{ t: (p) => p.getByLabel("Order") }, { t: (p) => p.getByLabel("Programmes start") }] });

S("broadcast-packs-2.png", "/packs", { marks: [{ t: (p) => ["All packs", "My own", "Example", "For one channel", "Waiting in the hand-off folder"].map((n) => R(p, "button", new RegExp(n + "$"))) }, { t: (p) => p.getByLabel("Search packs") }] });
S("broadcast-packs-3.png", "/packs", { h: 1100, prep: async (p) => { await R(p, "button", /Waiting in the hand-off folder$/).click(); await p.waitForTimeout(600); }, marks: [{ t: (p) => p.locator("button", { hasText: /^Use this pack/ }) }, { t: (p) => p.locator("button", { hasText: /^Take it out of the folder/ }) }] });
S("customise-a-broadcast-pack-1.png", `/packs/kit/${kid}/theme`, { prep: (p) => p.getByLabel("Second colour").first().fill("#808080"), marks: [{ t: (p) => p.getByText(/Passes AA, not AAA/) }, { t: (p) => R(p, "button", "Adjust second colour for contrast") }] });
S("customise-a-broadcast-pack-2.png", `/packs/kit/${kid}/audio`, { h: 1500, marks: [{ t: (p) => R(p, "button", "Choose files").first() }, { t: (p) => R(p, "button", "Save kit.json") }, { t: (p) => R(p, "button", "Play the music profile") }] });
S("customise-a-broadcast-pack-3.png", `/packs/kit/${kid}/audio`, { marks: [{ t: (p) => R(p, "button", /Make the pack|Use this pack/).first() }] });

S("networks-and-channels-3.png", "/add-network", { prep: (p) => p.getByLabel("Network name").fill("Kids"), steps: [2], marks: [{ t: (p) => [p.getByLabel("Network name"), R(p, "button", "Add network")], step: 2 }] });
S("networks-and-channels-4.png", "/", { marks: [{ t: (p) => [p.getByLabel("Films: On air"), R(p, "button", "Move Films up"), R(p, "button", "Move Films down")], side: "bottom" }] });
S("networks-and-channels-4-dark.png", "/", { prefs: DARK, marks: [{ t: (p) => [p.getByLabel("Films: On air"), R(p, "button", "Move Films up"), R(p, "button", "Move Films down")], side: "bottom" }] });
S("networks-and-channels-5.png", `${ch}/basics`, { h: 1500, steps: [1, 3, 5], marks: [{ t: (p) => p.getByLabel("Name", { exact: true }), step: 1 }, { t: (p) => p.getByRole("group", { name: /^Colour/ }), step: 3 }, { t: (p) => R(p, "button", "Remove Comedy"), step: 5 }] });
S("networks-and-channels-6.png", `${ch}/shows`, { prep: async (p) => { await R(p, "button", "Choose from your library").click(); await p.waitForTimeout(800); const c = p.getByRole("checkbox", { name: /^Series number/ }); await c.nth(0).check({ force: true }); await c.nth(1).check({ force: true }); }, steps: [2, 3], marks: [{ t: (p) => p.getByText("Series number 1", { exact: true }), step: 2 }, { t: (p) => R(p, "button", /^Add the \d+ ticked/), step: 3 }] });
S("networks-and-channels-2.png", `${ch}/lineup`, { steps: [1], marks: [{ t: (p) => p.getByRole("navigation", { name: "Networks and channels" }).locator("ul").first(), step: 1, side: "right" }] });
// These change the example server, so they come last.
S("networks-and-channels-1.png", `${ch}/branding`, { prep: async (p) => { const el = p.getByLabel("Size", { exact: true }); const tag = await el.evaluate((e) => e.tagName); if (tag === "SELECT") await el.selectOption({ index: 1 }); else { await el.fill("20"); await el.blur(); } await p.waitForTimeout(800); }, marks: [{ t: (p) => [p.getByText("Channel override").first(), R(p, "button", /^Reset size/i)] }] });
S("broadcast-packs-1.png", "/packs", { prep: async (p) => { await p.getByLabel(/Pack for the channel Comedy/).selectOption({ index: 1 }); await p.waitForTimeout(800); }, steps: [3], marks: [{ t: (p) => [p.getByLabel(/Pack for the channel Comedy/), R(p, "button", /^Reset/).first()], step: 3 }] });

const browser = await chromium.launch();
const problems = [];
// Youtarr connected and two addresses added, one marked ready, for the YouTube picture.
if (!ONLY.length || ONLY.includes("media-library")) {
  const r = await j("op", { op: "youtarr_set", url: "http://youtarr.invalid:3087", folder: "evening", key: "example-download-key" });
  for (const u of ["https://www.youtube.com/watch?v=aaaaaaaaaaa", "https://www.youtube.com/watch?v=bbbbbbbbbbb"]) await j("op", { op: "web_advert_add", url: u, keep: 30, to: "station" });
  const dir = "/work/data/data";
  for (const f of readdirSync(dir).filter((x) => x.endsWith(".json"))) {
    try { const s = JSON.parse(readFileSync(`${dir}/${f}`, "utf8")); if (s.web_adverts?.length) { Object.assign(s.web_adverts[0], { status: "ready", title: "Harbour at dusk" }); writeFileSync(`${dir}/${f}`, JSON.stringify(s)); console.log("youtarr rows edited in", f); } } catch {}
  }
  void r;
}
const topicOf = (f) => f.replace(/-\d(-dark)?\.png$/, "");
for (const s of shots) {
  if (ONLY.length && !ONLY.includes(topicOf(s.file))) continue;
  const ctx = await browser.newContext({ viewport: { width: 1280, height: s.h || 800 } });
  await ctx.addInitScript((pr) => { try { if (!localStorage.getItem("tv-studio-display")) localStorage.setItem("tv-studio-display", JSON.stringify(pr)); } catch {} }, s.prefs || {});
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  try {
    await page.goto(`${BASE}/t/${TOKEN}/studio#${s.hash}`);
    await page.waitForSelector("#studio-main-heading", { state: "attached" });
    await page.waitForTimeout(700);
    if (s.prep) await s.prep(page);
    await page.waitForTimeout(400);
    const sels = [];
    for (let i = 0; i < s.marks.length; i++) {
      const t = s.marks[i].t(page); const list = Array.isArray(t) ? t : [t];
      const q = [];
      for (let k = 0; k < list.length; k++) { const l = list[k].first(); await l.evaluate((e, [id, tall]) => { e.setAttribute("data-shot", id); e.scrollIntoView({ block: tall ? "nearest" : "center" }); }, [`m${i}_${k}`, s.still || (s.h || 800) > 1500]); q.push(`[data-shot=m${i}_${k}]`); }
      sels.push(q);
    }
    await page.evaluate(annotate);
    const result = await page.evaluate(({ marks, sels, steps }) => {
      let v;
      for (const alt of [null, "bottom", "top", "left", "right"]) for (const tail of [90, 60]) {
        window.Annotate.clear();
        marks.forEach((m, i) => { const els = sels[i].map((q) => document.querySelector(q)); window.Annotate.mark(els.length > 1 ? els : els[0], { step: m.step ?? null, side: alt || m.side || "right", tail }); });
        v = window.Annotate.verify({ steps });
        if (v.pass) {
          // A window open in the top layer would hide the marks, so they go inside it.
          const top = document.querySelector(sels[0][0])?.closest("dialog, [role=dialog], [aria-modal=true]");
          const layer = window.Annotate.marks[0]?.node?.ownerSVGElement; if (top && layer) { top.append(layer); const r = layer.getBoundingClientRect(); layer.style.inset = "auto"; layer.style.left = `${-r.left}px`; layer.style.top = `${-r.top}px`; }
          return v;
        }
      }
      return v;
    }, { marks: s.marks.map((m) => ({ step: m.step, side: m.side })), sels, steps: s.steps });
    await page.waitForTimeout(300);
    if (!result.pass) { problems.push(`${s.file}: ${result.problems.join("; ")}`); console.log(s.file, "NOT TAKEN"); }
    else { await page.screenshot({ path: `${OUT}/${s.file}` }); console.log(s.file, "ok"); }
  } catch (e) { if (process.env.DEBUG_FAIL) await page.screenshot({ path: `${OUT}/_fail-${s.file}` }).catch(() => {}); problems.push(`${s.file}: ${String(e.message).split("\n")[0]}`); console.log(s.file, "NOT TAKEN"); }
  await ctx.close();
}
console.log(problems.length ? `Problems:\n${problems.join("\n")}` : "No problems");
await browser.close();
process.exit(problems.length ? 1 : 0);
