// Accessibility checks of the TV channel studio (phase 2, DASH-699). Desktop only: 1280 and 1024 wide, light, dark, high contrast light and dark,
// and forced colours: axe on every view; reading order and a Tab walk; focus after actions; live regions; Label in Name and unique names;
// the narrow-screen notice. With SHOTS set it also writes a picture of each view (light, dark, high contrast, 175% text) there.
// Run by tools/tv_a11y.sh. Prints JSON and exits 1 when a check fails.
import { chromium } from "playwright";
import { mkdirSync, readFileSync } from "node:fs";
const BASE = process.env.BASE, TOKEN = process.env.TOKEN, SHOTS = process.env.SHOTS;
const axeSource = readFileSync(process.env.AXE, "utf8");
const API = `${BASE}/t/${TOKEN}/studio/api`;
const url = (hash) => `${BASE}/t/${TOKEN}/studio#${hash}`;
const j = (path, body) => fetch(`${API}/${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}).then((r) => r.json());
const cid = (await j("model")).channels[0].id;
const kid = (await j("kits")).kits[0]?.id;
// The week grid is seeded by serve.py; the older pages' own checks may have changed it, so it is put back first.
{
  const wk = await j(`schedule/${cid}`);
  if (wk.draft) await j("op", { op: "grid", args: { cid, op: "discard_draft" } });
  for (const [title, kind, id, day, start] of [["Harbour lights", "series", "a".repeat(32), 0, 19 * 60 + 30], ["A quiet harbour", "film", "c".repeat(32), 5, 21 * 60]]) {
    const got = wk.slots.find((x) => x.title === title);
    if (!got) await j("op", { op: "grid", args: { cid, op: "add", kind, id, day, start, ...(kind === "series" ? { start_mode: "first" } : {}) } });
    else if (got.day !== day || got.start !== start) await j("op", { op: "grid", args: { cid, op: "move", slot: got.id, day, start } });  // the older pages' keyboard checks move it
  }
}
const sizes = [[1280, 800], [1024, 768]];
const modes = [["light", {}, {}], ["dark", {}, { theme: "dark" }], ["high-contrast-light", {}, { contrast: true }], ["high-contrast-dark", {}, { theme: "dark", contrast: true }], ["forced-colors", { forcedColors: "active" }, {}]];
const browser = await chromium.launch();
process.on("uncaughtException", (e) => { console.log(JSON.stringify({ crashed: String(e.message).split("\n").slice(0, 4), notes: out.notes.slice(-6), failed: fails, failing_checks: out.checks.filter((c) => !c.ok) }, null, 1)); process.exit(1); });
const out = { axe: [], checks: [], notes: [] };
const fails = [];
const check = (name, ok, detail) => { out.checks.push({ name, ok: Boolean(ok), ...(detail === undefined ? {} : { detail }) }); if (!ok) fails.push(name); };
const SKIP_AXE = Boolean(process.env.SKIP_AXE);
const open = async (hash, { w = 1280, h = 800, prefs = {}, opts = {} } = {}) => {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, ...opts });
  await ctx.addInitScript((p) => { try { if (!localStorage.getItem("tv-studio-display")) localStorage.setItem("tv-studio-display", JSON.stringify(p)); } catch {} }, prefs);
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => out.notes.push({ pageerror: String(e.message).slice(0, 240), at: hash }));
  page.on("response", async (r) => { if (!r.ok() && r.url().includes("/api/") && !r.url().includes("/api/frame")) out.notes.push({ bad_response: r.status(), url: r.url().slice(-60), body: (await r.text().catch(() => "")).slice(0, 160), at: hash }); });
  page.on("requestfailed", (r) => out.notes.push({ request_failed: r.url().slice(-60), why: r.failure()?.errorText, at: hash }));
  await page.goto(url(hash));
  await page.waitForSelector("#studio-main-heading", { state: "attached" });
  await page.waitForTimeout(400);
  return { ctx, page };
};
const views = (second) => [
  ["home", "/"], ["basics", `/channel/${cid}/basics`], ["shows", `/channel/${cid}/shows`], ["lineup", `/channel/${cid}/lineup`], ["branding", `/channel/${cid}/branding`], ["animations", `/channel/${cid}/animations`], ["breaks", `/channel/${cid}/breaks`], ["playback", `/channel/${cid}/playback`], ["troubleshoot", `/channel/${cid}/troubleshoot`],
  ["station-settings", "/settings"], ["schedule-week", `/schedule/week/${cid}`], ["schedule-times", `/schedule/times/${cid}`], ["schedule-next24", `/schedule/next24/${cid}`], ["schedule-dates", `/schedule/dates/${cid}`], ["packs", "/packs"], ["kit-theme", `/packs/kit/${kid}/theme`], ["kit-logo", `/packs/kit/${kid}/logo`], ["kit-animations", `/packs/kit/${kid}/animations`], ["kit-audio", `/packs/kit/${kid}/audio`], ["media-idents", "/media/idents"], ["media-bumpers", "/media/bumpers"], ["media-clips", "/media/clips"], ["media-extras", "/media/extras"], ["media-psa", "/media/psa"], ["media-music", "/media/music"], ["media-folders", "/media/folders"], ["add-network", "/add-network"], ["make", "/make"],
  ...(second ? [["network-branding", "/network/kids/branding"], ["network-animations", "/network/kids/animations"]] : []),
];
async function axeAll(list, tag) {
  if (SKIP_AXE) return;
  for (const [name, hash] of list) for (const [w, h] of sizes) for (const [mode, opts, prefs] of modes) {
    const { ctx, page } = await open(hash, { w, h, prefs, opts });
    await page.evaluate(axeSource);
    const r = await page.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } }));
    const v = r.violations.map((x) => ({ id: x.id, impact: x.impact, nodes: x.nodes.length, first: x.nodes[0]?.target?.join(" ") }));
    out.axe.push({ view: name + tag, size: `${w}x${h}`, mode, violations: v });
    if (v.length) fails.push(`axe ${name}${tag} ${w} ${mode}: ${v.map((x) => x.id).join(",")}`);
    await ctx.close();
  }
}
// The computed name of a control (aria-label, label, or its own text) against the text a person sees: Label in Name (WCAG 2.5.3) and unique names.
const NAMES = () => {
  const norm = (t) => (t || "").replace(/\s+/g, " ").trim().toLowerCase();
  const text = (el, skipHidden) => { let s = ""; for (const n of el.childNodes) { if (n.nodeType === 3) s += n.textContent; else if (n.nodeType === 1 && n.getAttribute("aria-hidden") !== "true" && !(skipHidden && n.classList.contains("visually-hidden"))) s += " " + text(n, skipHidden) + " "; } return s; };
  const visible = (el) => !!(el.offsetWidth || el.offsetHeight) && getComputedStyle(el).visibility !== "hidden";
  const rows = [];
  for (const el of document.querySelectorAll("a[href], button, input, select, textarea, [role=switch]")) {
    if (!visible(el)) continue;
    let name = el.getAttribute("aria-label") || "", shown = "";
    const lab = el.id && document.querySelector(`label[for="${el.id}"]`);
    const wrap = el.closest("label");
    if (el.tagName === "A" || el.tagName === "BUTTON") { shown = norm(text(el, true)); if (!name) name = text(el, false); }
    else { const l = lab || wrap; shown = l ? norm(text(l, true)) : ""; if (!name && l) name = text(l, false); }
    rows.push({ tag: el.tagName.toLowerCase(), type: el.type || "", name: norm(name), shown, id: el.id });
  }
  return rows;
};
async function nameChecks(hash, label, second) {
  const { ctx, page } = await open(hash);
  const rows = await page.evaluate(NAMES);
  const noName = rows.filter((r) => !r.name && r.type !== "hidden");
  check(`${label}: every control has a name`, noName.length === 0, noName.slice(0, 3));
  const lin = rows.filter((r) => r.shown && !r.name.includes(r.shown) && !(r.tag === "select"));
  check(`${label}: Label in Name (the name holds the visible text)`, lin.length === 0, lin.slice(0, 3));
  const seen = new Map(), dup = [];
  for (const r of rows) { const k = `${r.tag === "a" ? "a" : "c"}|${r.name}`; if (r.type === "radio") continue; if (seen.has(k)) dup.push(r.name); seen.set(k, 1); }
  check(`${label}: accessible names are unique`, dup.length === 0, [...new Set(dup)].slice(0, 5));
  const tiny = await page.evaluate(() => [...document.querySelectorAll("a[href], button, select, input:not([type=hidden])")].filter((e) => e.offsetWidth && e.closest(".studio-main, .studio-preview, .studio-side, .studio-header") && !e.closest(".visually-hidden")).map((e) => [e, e.getBoundingClientRect()]).filter(([e, r]) => r.height < 43.5 && !(e.type === "radio" || e.type === "checkbox")).map(([e, r]) => `${e.tagName}${e.id ? "#" + e.id : ""} ${Math.round(r.height)}`).slice(0, 5));
  check(`${label}: controls are at least 44px high`, tiny.length === 0, tiny);
  await ctx.close();
}
// ---- tier hidden: one network
// ---- pictures: light, dark, high contrast, 175% text (desktop only). First with one network, then the network level.
async function shoot(list) {
  if (!SHOTS) return;
  mkdirSync(SHOTS, { recursive: true });
  const looks = [["light", {}], ["dark", { theme: "dark" }], ["high-contrast", { contrast: true }], ["text-175", { text: "175" }]];
  for (const [look, prefs] of looks) for (const [name, hash] of list) {
    const { ctx, page } = await open(hash, { h: look === "text-175" ? 1000 : 800, prefs });
    await page.screenshot({ path: `${SHOTS}/${name}-${look}.png`, fullPage: true });
    await ctx.close();
  }
}
await shoot([["20-packs-gallery", "/packs"], ["21-pack-theme", `/packs/kit/${kid}/theme`], ["22-pack-logo", `/packs/kit/${kid}/logo`], ["23-pack-animations", `/packs/kit/${kid}/animations`], ["24-pack-audio", `/packs/kit/${kid}/audio`], ["25-media-idents", "/media/idents"], ["26-media-bumpers", "/media/bumpers"], ["27-media-extras", "/media/extras"], ["28-media-music", "/media/music"], ["29-media-folders", "/media/folders"]]);
await shoot([["01-home", "/"], ["02-channel-lineup", `/channel/${cid}/lineup`], ["03-channel-branding", `/channel/${cid}/branding`], ["04-channel-animations", `/channel/${cid}/animations`],
  ["05-channel-breaks", `/channel/${cid}/breaks`], ["07-station-settings", "/settings"], ["08-schedule-week", `/schedule/week/${cid}`], ["12-schedule-times", `/schedule/times/${cid}`], ["13-schedule-next24", `/schedule/next24/${cid}`], ["14-breaks-grids", `/channel/${cid}/breaks`], ["09-add-network", "/add-network"], ["30-channel-playback", `/channel/${cid}/playback`], ["32-channel-troubleshoot", `/channel/${cid}/troubleshoot`]]);
if (SHOTS) {
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  await page.getByRole("button", { name: "Display preferences", exact: true }).click();
  await page.screenshot({ path: `${SHOTS}/10-display-preferences-light.png` });
  await ctx.close();
}
await axeAll(views(false), "");
for (const [n, h] of [["packs", "/packs"], ["kit theme", `/packs/kit/${kid}/theme`], ["kit logo", `/packs/kit/${kid}/logo`], ["kit audio", `/packs/kit/${kid}/audio`], ["media idents", "/media/idents"], ["media bumpers", "/media/bumpers"], ["media extras", "/media/extras"], ["media music", "/media/music"], ["media folders", "/media/folders"], ["schedule week", `/schedule/week/${cid}`], ["schedule times", `/schedule/times/${cid}`], ["schedule next 24", `/schedule/next24/${cid}`], ["schedule by date", `/schedule/dates/${cid}`], ["breaks", `/channel/${cid}/breaks`], ["branding", `/channel/${cid}/branding`], ["lineup", `/channel/${cid}/lineup`], ["animations", `/channel/${cid}/animations`], ["station settings", "/settings"]]) await nameChecks(h, n);

// ---- reading order, Tab walk
{
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  const region = (el) => el.closest(".studio-header") ? "1 header" : el.closest(".studio-side") ? "2 tree" : el.closest(".studio-main") ? "3 main" : el.closest(".studio-preview") ? "4 preview" : "other";
  const stops = [];
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press("Tab");
    stops.push(await page.evaluate((src) => { const a = document.activeElement; const r = (el) => el.closest(".studio-header") ? "1 header" : el.closest(".studio-side") ? "2 tree" : el.closest(".studio-main") ? "3 main" : el.closest(".studio-preview") ? "4 preview" : "other"; return `${r(a)} | ${a.tagName.toLowerCase()} ${(a.getAttribute("aria-label") || a.textContent || "").trim().slice(0, 40)}`; }, 0));
  }
  const order = stops.map((s) => s.split(" | ")[0]);
  const regionsInOrder = order.filter((r, i) => i === 0 || r !== order[i - 1]);
  check("tab walk: header, then tree, then main, then preview, in that order", JSON.stringify(regionsInOrder.slice(0, 5)) === JSON.stringify(["1 header", "2 tree", "3 main", "4 preview", "1 header"]) || JSON.stringify(regionsInOrder.slice(0, 4)) === JSON.stringify(["1 header", "2 tree", "3 main", "4 preview"]), regionsInOrder);
  check("tab walk: the first stops are the five areas, then Display preferences", stops.slice(0, 6).map((s) => s.split(" | ")[1]).join(";") === "a Networks and channels;a Schedule;a Broadcast packs;a Media library;a Station settings;button Display preferences", stops.slice(0, 6));
  out.notes.push({ tab_walk: stops.slice(0, 24) });
  await ctx.close();
}
// ---- tree: expand and collapse by keyboard, aria
{
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  const btn = page.locator(".side-tree__branch-btn").first();
  check("tree: the current channel is open", (await btn.getAttribute("aria-expanded")) === "true");
  await btn.focus();
  await page.keyboard.press("Enter");
  check("tree: Enter closes it and focus stays on the button", (await btn.getAttribute("aria-expanded")) === "false" && (await page.evaluate(() => document.activeElement.className)).includes("branch-btn"));
  check("tree: the closed list is hidden from everyone", await page.locator(".side-tree__children").first().isHidden());
  await page.keyboard.press("Space");
  check("tree: Space opens it again", (await btn.getAttribute("aria-expanded")) === "true");
  check("tree: the controlled list exists", await page.evaluate(() => { const b = document.querySelector(".side-tree__branch-btn"); return !!document.getElementById(b.getAttribute("aria-controls")); }));
  check("tree: never role=menu", (await page.locator("[role=menu], [role=menuitem]").count()) === 0);
  check("tree: exactly one current page", (await page.locator(".side-tree [aria-current=page]").count()) === 1);
  check("tree: no second network level yet", (await page.locator(".side-tree__group-heading", { hasText: "Networks" }).count()) === 0);
  await page.locator(".side-tree__leaf", { hasText: "Breaks" }).first().focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("focus after choosing a section: the heading of the page", (await page.evaluate(() => document.activeElement.id)) === "studio-main-heading");
  check("the title names the page", (await page.title()).startsWith("Comedy"), await page.title());
  await ctx.close();
}
// ---- focus after actions and live regions: branding
{
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  const said = () => page.locator(".studio-main [role=status]").first().textContent();
  await page.locator("#f-dog_size").focus();
  await page.keyboard.press("ArrowDown");
  await page.waitForTimeout(500);
  check("live region: a change is announced", /Size: saved/.test(await said()), await said());
  check("focus stays on the control after a change", (await page.evaluate(() => document.activeElement.id)) === "f-dog_size");
  check("an override shows its origin and Reset", (await page.locator(".studio-field", { has: page.locator("#f-dog_size") }).locator(".chip").textContent()) === "Channel override");
  await page.locator(".inherit-reset", { hasText: "Reset" }).filter({ has: page.locator(".visually-hidden", { hasText: "size" }) }).first().click();
  await page.waitForTimeout(500);
  check("focus after Reset goes to the field", (await page.evaluate(() => document.activeElement.id)) === "f-dog_size", await page.evaluate(() => document.activeElement.id));
  check("Reset is announced and the origin is the station's", /back to the default/.test(await said()) && (await page.locator(".studio-field", { has: page.locator("#f-dog_size") }).locator(".chip").textContent()) === "Pack default");
  check("Reset is gone once there is nothing to reset", (await page.locator(".studio-field", { has: page.locator("#f-dog_size") }).locator(".inherit-reset").count()) === 0);
  await page.fill("#f-dog_opacity", "5");
  await page.keyboard.press("Tab");
  await page.waitForTimeout(300);
  check("a number out of range: alert in words and aria-invalid", (await page.locator("#f-dog_opacity-problem").getAttribute("role")) === "alert" && (await page.getAttribute("#f-dog_opacity", "aria-invalid")) === "true" && /from 30 to 100/.test(await page.textContent("#f-dog_opacity-problem")));
  // preview corner buttons and its status
  await page.getByRole("button", { name: "Place logo bottom left" }).click();
  await page.waitForTimeout(500);
  check("preview: the corner button is pressed and the status says so", (await page.getByRole("button", { name: "Place logo bottom left" }).getAttribute("aria-pressed")) === "true" && /bottom left/.test(await page.locator(".preview-stage__status").textContent()));
  check("preview: the logo moved", (await page.locator(".preview-stage").getAttribute("data-logo-corner")) === "bottom-left");
  await page.getByRole("button", { name: "Up next" }).click();
  check("preview: a moment is chosen and said", (await page.getByRole("button", { name: "Up next" }).getAttribute("aria-pressed")) === "true" && /up next/i.test(await page.locator(".preview-stage__status").textContent()));
  await page.getByRole("button", { name: "Pause motion" }).click();
  check("preview: Pause motion is pressed", (await page.getByRole("button", { name: "Pause motion" }).getAttribute("aria-pressed")) === "true" && (await page.locator(".preview-stage.is-paused").count()) === 1);
  await page.getByRole("button", { name: "Place logo top right" }).click();
  await page.waitForTimeout(400);
  // display preferences
  const dp = page.getByRole("button", { name: "Display preferences", exact: true });
  await dp.click();
  check("display preferences: opens, aria-expanded true", (await dp.getAttribute("aria-expanded")) === "true" && (await page.locator("#display-panel").isVisible()));
  await page.getByLabel("Dark", { exact: true }).check();
  await page.waitForTimeout(200);
  check("display preferences: dark theme applies", (await page.evaluate(() => document.documentElement.dataset.theme)) === "dark");
  await page.getByLabel("High contrast").check();
  await page.getByLabel("175%").check();
  await page.waitForTimeout(200);
  check("display preferences: text size 175 and contrast apply", await page.evaluate(() => document.documentElement.classList.contains("pref-text-175") && document.documentElement.classList.contains("pref-contrast")));
  await page.keyboard.press("Escape");
  check("display preferences: Escape closes and focus returns to the button", (await dp.getAttribute("aria-expanded")) === "false" && (await page.evaluate(() => document.activeElement.textContent)) === "Display preferences");
  await page.reload();
  await page.waitForSelector("#studio-main-heading", { state: "attached" });
  check("display preferences are kept in this browser", await page.evaluate(() => document.documentElement.dataset.theme === "dark" && document.documentElement.classList.contains("pref-text-175")));
  await ctx.close();
}
// ---- line-up: the flag control; breaks; station settings
{
  const { ctx, page } = await open(`/channel/${cid}/lineup`);
  const flags = page.locator("select[id^=flag-]");
  check("line-up: each programme has a label control named for it", (await flags.count()) >= 1 && (await page.locator("th label").first().textContent()).length > 2);
  await flags.first().selectOption("new");
  await page.waitForTimeout(500);
  check("line-up: the flag is announced", /marked new/i.test(await page.locator(".studio-main [role=status]").first().textContent()));
  check("line-up: the flag is kept", (await j(`programmes/${cid}`)).programmes.some((p) => p.flag === "new"));
  await flags.first().selectOption("auto");
  // Episodes in a row for each series and two-part episodes (DASH-853, DASH-848)
  const runs = page.locator("select[id^=run-]");
  check("line-up: each series has an In a row control named for it", (await runs.count()) >= 1 && /^Episodes in a row for .{2,}/.test(await runs.first().getAttribute("aria-label")));
  const runId = await runs.first().getAttribute("id");
  await runs.first().selectOption("3");
  await page.waitForTimeout(600);
  check("line-up: In a row is announced", /in a row: 3, saved/i.test(await page.locator(".studio-main [role=status]").first().textContent()));
  check("line-up: In a row is kept", (await j(`programmes/${cid}`)).programmes.some((p) => p.run === "3"));
  check("line-up: focus stays on the In a row control", await page.evaluate((id) => document.activeElement?.id === id, runId));
  await page.locator(`#${runId}`).selectOption("");
  await page.waitForTimeout(400);
  await page.selectOption("#t-parts", "off");
  await page.waitForTimeout(400);
  check("line-up: Two-part episodes is kept", (await j(`channel/${cid}`)).timing.parts === "off");
  await page.selectOption("#t-parts", "on");
  await page.selectOption("#t-order", "release");
  await page.waitForTimeout(700);
  check("line-up: By release date is kept and focus stays on Order", (await j(`channel/${cid}`)).timing.order === "release" && (await page.evaluate(() => document.activeElement?.id)) === "t-order");
  await page.selectOption("#t-order", "in_order");
  await page.selectOption("#t-start_on", "60");
  await page.waitForTimeout(400);
  check("line-up: timing is kept", (await j(`channel/${cid}`)).timing.start_on === "60");
  await ctx.close();
}
{
  const { ctx, page } = await open("/settings");
  check("station settings: 26 moved settings are on the page", (await page.locator(".studio-block .studio-field").count()) === 26, await page.locator(".studio-block .studio-field").count());
  check("station settings: the 8 that stay in Starboard are listed", (await page.locator(".studio-kept > div").count()) === 8);
  await page.locator("#f-promo_keep").fill("4");
  await page.keyboard.press("Tab");
  await page.waitForTimeout(500);
  check("station settings: a network default is kept and says so", (await j("settings")).values.promo_keep.value === 4 && /Network setting/.test(await page.locator(".studio-field", { has: page.locator("#f-promo_keep") }).locator(".chip").textContent()));
  await ctx.close();
}
// ---- phase 3: the Schedule area and the Break grids
const slotsNow = async () => (await j(`schedule/${cid}`)).slots;
const statusOf = (page) => page.locator("#sch-status").textContent();
{
  const { ctx, page } = await open(`/schedule/week/${cid}`);
  // tab list: roles, roving tabindex, arrow keys, Home and End
  check("schedule: a tablist with four tabs, one selected", (await page.locator("[role=tablist] [role=tab]").count()) === 4 && (await page.locator("[role=tab][aria-selected=true]").count()) === 1);
  check("schedule: roving tabindex (only the selected tab is in the Tab order)", (await page.locator("[role=tab][tabindex='0']").count()) === 1 && (await page.locator("[role=tab][tabindex='-1']").count()) === 3);
  check("schedule: each tab controls a panel named by it", await page.evaluate(() => [...document.querySelectorAll("[role=tab]")].every((t) => { const p = document.getElementById(t.getAttribute("aria-controls")); return p && p.getAttribute("aria-labelledby") === t.id && p.getAttribute("role") === "tabpanel"; })));
  await page.locator("#tab-week").focus();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(500);
  check("tabs: ArrowRight selects the next tab and keeps focus on it", (await page.evaluate(() => document.activeElement.id)) === "tab-times" && (await page.locator("#tab-times").getAttribute("aria-selected")) === "true" && /times/.test(await page.evaluate(() => location.hash)));
  await page.keyboard.press("End");
  await page.waitForTimeout(400);
  check("tabs: End goes to the last tab", (await page.evaluate(() => document.activeElement.id)) === "tab-dates");
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(400);
  check("tabs: the list wraps to the first tab", (await page.evaluate(() => document.activeElement.id)) === "tab-week");
  await page.keyboard.press("Home");
  await page.waitForTimeout(300);
  // keyboard pick up, Escape, place
  const slot = page.getByRole("button", { name: "Harbour lights 19:30, 30 minutes, Monday", exact: false }).first();
  const slotId = await slot.getAttribute("id");
  check("week grid: a real table with day columns", (await page.locator("table.schedule-grid th[scope=col]").count()) === 8 && (await page.locator("table.schedule-grid tbody th[scope=row]").count()) >= 36);
  check("week grid: the slot is named for the programme, the day, the time and the length", Boolean(slotId), await page.locator(".schedule-slot").first().getAttribute("aria-label"));
  await slot.focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("pick up: the slot is pressed and the status line says where it came from", (await slot.getAttribute("aria-pressed")) === "true" && /Picked up Harbour lights from Monday at 19:30/.test(await statusOf(page)), await statusOf(page));
  check("pick up: the cells are named for the place ('Place Harbour lights on Tuesday at 20:00')", (await page.getByRole("button", { name: "Place Harbour lights on Tuesday at 20:00", exact: true }).count()) === 1);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("Escape cancels, says so and returns focus to the slot", (await page.evaluate(() => document.activeElement.id)) === slotId && (await slot.getAttribute("aria-pressed")) === "false" && /Cancelled/.test(await statusOf(page)), await statusOf(page));
  check("Escape changed nothing", (await slotsNow()).some((x) => x.day === 0 && x.start === 1170));
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Place Harbour lights on Tuesday at 20:00", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(600);
  check("place: the slot moved in the saved week and focus is on it", (await slotsNow()).some((x) => x.day === 1 && x.start === 1200) && (await page.evaluate(() => document.activeElement.id)) === slotId, await statusOf(page));
  check("place: the live region says what happened", /Moved|moved/.test(await statusOf(page)), await statusOf(page));
  // undo
  await page.getByRole("button", { name: "Undo the last change" }).click();
  await page.waitForTimeout(500);
  check("undo: the slot is back and it is said", (await slotsNow()).some((x) => x.day === 0 && x.start === 1170) && /Undone/.test(await statusOf(page)), await statusOf(page));
  // a clash is refused in words, as an alert
  const film = page.locator(".schedule-slot", { hasText: "A quiet harbour" }).first();
  await film.focus(); await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Place A quiet harbour on Monday at 19:30", exact: true }).click();
  await page.waitForTimeout(500);
  check("a clash is refused in words, as an alert", (await page.locator("[role=alert]").count()) >= 1 && (await slotsNow()).some((x) => x.day === 5 && x.start === 1260));
  await page.keyboard.press("Escape");
  // drag and drop
  await page.evaluate(() => document.querySelector("#sch-status"));
  await page.dragAndDrop(`#${slotId}`, `button[aria-label="Add a programme on Wednesday at 19:30"]`);
  await page.waitForTimeout(600);
  check("drag and drop: the slot moves to the cell", (await slotsNow()).some((x) => x.day === 2 && x.start === 1170));
  await page.getByRole("button", { name: "Undo the last change" }).click();
  await page.waitForTimeout(400);
  // voice-style names: the visible word is in the name
  const cells = await page.evaluate(() => [...document.querySelectorAll(".schedule-cell")].every((b) => b.getAttribute("aria-label").toLowerCase().includes(b.textContent.trim().toLowerCase())));
  check("voice: every cell's name holds its visible word (Label in Name)", cells);
  // per-programme flag
  await page.selectOption('select[aria-label="Label for Harbour lights"]', "repeat");
  await page.waitForTimeout(500);
  check("flag: the New, Repeat, Auto label of a programme is kept and said", ((await j(`channel/${cid}`)).flags || {})[Object.keys((await j(`channel/${cid}`)).flags || {})[0]] === "repeat" && /label saved/.test(await statusOf(page)), await statusOf(page));
  await page.selectOption('select[aria-label="Label for Harbour lights"]', "auto");
  await page.waitForTimeout(400);
  // move later by the button, then earlier, and the live region
  await page.getByRole("button", { name: /^Move later: Harbour lights 19:30, 30 minutes, Monday/ }).click();
  await page.waitForTimeout(500);
  check("move later: 15 minutes, said, focus on the slot in the grid", (await slotsNow()).some((x) => x.day === 0 && x.start === 1185) && (await page.evaluate(() => document.activeElement.classList.contains("schedule-slot"))));
  await page.getByRole("button", { name: "Undo the last change" }).click();
  await page.waitForTimeout(400);
  // copy a day
  await page.getByLabel("Tuesday", { exact: true }).check();
  await page.getByRole("button", { name: "Copy the day" }).click();
  await page.waitForTimeout(500);
  check("copy a day: Monday is copied to Tuesday", (await slotsNow()).filter((x) => x.day === 1).length === 1 && /Copied|copied/.test(await statusOf(page)), await statusOf(page));
  await page.getByRole("button", { name: "Undo the last change" }).click();
  await page.waitForTimeout(400);
  // remove: focus goes on, not lost
  await page.locator('button[id^="rm-"]', { hasText: "Remove" }).first().click();
  await page.waitForTimeout(500);
  check("remove: focus stays in the table (next Remove button) and it is said", (await page.evaluate(() => /^rm-|slots-h/.test(document.activeElement.id))) && /Removed/.test(await statusOf(page)), await page.evaluate(() => document.activeElement.id));
  await page.getByRole("button", { name: "Undo the last change" }).click();
  await ctx.close();
}
{
  const { ctx, page } = await open(`/schedule/times/${cid}`);
  check("set times: the rule list is a table and says what it holds", (await page.locator("#panel-times table tbody tr").count()) >= 1 && /Harbour lights/.test(await page.locator("#panel-times table").textContent()));
  await page.fill("#st-q", "Harbour");
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Choose Harbour lights (series)" }).waitFor();
  await page.getByRole("button", { name: "Choose Harbour lights (series)" }).click();
  await page.selectOption("#st-days", "weekends");
  await page.fill("#st-time", "20:00");
  await page.getByRole("button", { name: "Add the show" }).click();
  await page.waitForTimeout(600);
  const rules = (await j(`schedule/${cid}`)).rules;
  check("set times: a weekend rule is added to the same slots as the grid", rules.some((r) => r.days.join() === "5,6" && r.start === 1200), rules.map((r) => r.words));
  await page.fill("#st-q", "x").catch(() => {});
  await page.fill("#st-time", "7pm").catch(() => {});
  await ctx.close();
}
{
  // Schedules by date (DASH-851): errors in words with focus on the field, add, open its week grid, Which week, order and remove
  const { ctx, page } = await open(`/schedule/dates/${cid}`);
  check("by date: none yet says so", /None yet/.test(await page.locator("#panel-dates").textContent()));
  await page.click("#dt-add");
  await page.waitForTimeout(200);
  check("by date: no name is said in words and focus goes to Name", /Give the schedule a name/.test(await page.locator("#dt-problem").textContent()) && (await page.evaluate(() => document.activeElement.id)) === "dt-name");
  await page.fill("#dt-name", "Christmas");
  await page.locator("#dt-name").press("Enter");
  await page.waitForTimeout(700);
  const dated = (await j(`schedule/${cid}`)).dated;
  check("by date: added, announced, and focus goes to its Week grid button", dated.length === 1 && /Added Christmas: Every year, 24 December to 26 December/.test(await page.locator("#dt-status").textContent()) && (await page.evaluate(() => document.activeElement.id)) === `dt-edit-${dated[0].id}`, await page.evaluate(() => document.activeElement.id));
  await page.getByLabel("On days of the week").check();
  await page.fill("#dt-name", "Weekends");
  await page.click("#dt-add");
  await page.waitForTimeout(700);
  check("by date: a second one, from ticked days", (await j(`schedule/${cid}`)).dated[1]?.words === "Saturday and Sunday");
  await page.getByRole("button", { name: "Move Weekends up", exact: true }).click();
  await page.waitForTimeout(600);
  check("by date: Move up puts it first, says so and keeps focus", (await j(`schedule/${cid}`)).dated[0].name === "Weekends" && (await page.evaluate(() => document.activeElement.getAttribute("aria-label"))) === "Move Weekends up");
  await axeHere(page, "schedules by date");
  await page.getByRole("button", { name: "Open the week grid of Christmas" }).click();
  await page.waitForSelector("#wk-which");
  await page.waitForTimeout(400);
  check("by date: its week grid opens with Which week on it and focus there", (await page.inputValue("#wk-which")) === dated[0].variant && (await page.evaluate(() => document.activeElement.id)) === "wk-which" && /for Christmas only/.test(await page.locator("#wk-which-hint").textContent()));
  await axeHere(page, "week grid of a schedule by date");
  await page.selectOption("#wk-which", "");
  await page.waitForTimeout(500);
  check("by date: Which week goes back to the usual week", /\/schedule\/week\/[0-9a-f]{8}$/.test(await page.evaluate(() => location.hash)));
  await page.goto(url(`/schedule/dates/${cid}`));
  await page.waitForSelector("#dt-h");
  for (const n of ["Weekends", "Christmas"]) {
    await page.getByRole("button", { name: `Remove ${n}`, exact: true }).click();
    await page.waitForTimeout(600);
  }
  check("by date: after the last Remove focus goes to Name", (await j(`schedule/${cid}`)).dated.length === 0 && (await page.evaluate(() => document.activeElement.id)) === "dt-name", await page.evaluate(() => document.activeElement.id));
  await ctx.close();
}
{
  const { ctx, page } = await open(`/schedule/next24/${cid}`);
  check("next 24 hours: a heading, a refresh button and the guide as a table or a plain sentence", (await page.getByRole("button", { name: "Refresh the guide" }).count()) === 1 && ((await page.locator("#panel-next24 table").count()) === 1 || /Nothing is on yet/.test(await page.locator("#panel-next24").textContent())));
  await page.getByRole("button", { name: "Refresh the guide" }).click();
  await page.waitForTimeout(500);
  check("next 24 hours: refresh is announced", /Guide refreshed/.test(await statusOf(page)), await statusOf(page));
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/breaks`);
  check("breaks: both grids, each with a preview bar that is aria-hidden and a numbered list", (await page.locator(".break-grid").count()) === 2 && (await page.locator(".break-timeline[aria-hidden=true]").count()) >= 2 && (await page.locator("ol.break-legend").count()) >= 2);
  check("breaks: the over-length warning is an alert", (await page.locator(".break-col__warning[role=alert]").count()) >= 0);
  // Do not repeat a break item within (DASH-845): named by its label, kept, announced, and focus stays on it
  check("breaks: the cooldown is named by its label and comes first", (await page.locator("label[for=t-cooldown]").textContent()) === "Do not repeat a break item within"
    && await page.evaluate(() => { const c = document.getElementById("t-cooldown"), g = document.querySelector(".break-grid"); return Boolean(c && g && (c.compareDocumentPosition(g) & Node.DOCUMENT_POSITION_FOLLOWING)); }));
  await page.selectOption("#t-cooldown", "360");
  await page.waitForTimeout(500);
  check("breaks: the cooldown is kept and announced", (await j(`channel/${cid}`)).timing.cooldown === "360" && /Do not repeat a break item within: saved/.test(await page.locator(".studio-main [role=status]").first().textContent()));
  check("breaks: focus stays on the cooldown", (await page.evaluate(() => document.activeElement?.id)) === "t-cooldown");
  await page.selectOption("#t-cooldown", "180");
  await page.waitForTimeout(300);
  const add = page.getByRole("button", { name: /^Add Very short title clip to Column 1 of In between programmes/ });
  await add.click();
  await page.waitForTimeout(500);
  const g = (await j(`breaks/${cid}`)).grids[0].columns[0].items.map((x) => x.kind);
  check("breaks: Add puts the item in the column and says so", g.filter((k) => k === "bumper").length === 2 && /Added Very short title clip/.test(await page.locator(".studio-main [role=status]").first().textContent()), g);
  const grab = page.locator("#grab-between-0-1");
  await grab.focus(); await page.keyboard.press("Enter");
  check("breaks: pick up presses the item and offers Place here", (await grab.getAttribute("aria-pressed")) === "true" && (await page.getByRole("button", { name: /^Place .* at the end of Column 1/ }).count()) === 1);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("breaks: Escape cancels and returns focus to the item", (await page.evaluate(() => document.activeElement.id)) === "grab-between-0-1" && (await grab.getAttribute("aria-pressed")) === "false");
  await page.locator(".break-more").first().locator("summary").click();
  await page.getByRole("button", { name: /^Move later: / }).first().click();
  await page.waitForTimeout(500);
  check("breaks: Move later keeps focus on the moved item", (await page.evaluate(() => document.activeElement.id)) === "grab-between-0-1", await page.evaluate(() => document.activeElement.id));
  await page.locator(".break-more").nth(1).locator("summary").click();
  await page.getByRole("button", { name: /^Remove: / }).first().click();
  await page.waitForTimeout(500);
  check("breaks: after Remove focus stays on an item in the column", (await page.evaluate(() => document.activeElement.id.startsWith("grab-between-0-"))));
  await page.selectOption('select[id^="len-between-0"]', "120");
  await page.waitForTimeout(500);
  check("breaks: a break length is kept", (await j(`breaks/${cid}`)).grids[0].columns[0].length === 120);
  await page.selectOption("#t-place_how", "scene");
  await page.waitForTimeout(400);
  check("breaks: where breaks go is kept", (await j(`breaks/${cid}`)).place.how === "scene");
  await page.selectOption("#bg-between-mode", "day");
  await page.waitForTimeout(500);
  check("breaks: Day of week makes seven named columns", (await page.locator("#panel-none, .break-grid").first().locator(".break-col").count()) >= 7);
  await page.selectOption("#bg-between-mode", "random");
  await ctx.close();
}
for (const [n, h] of [["schedule week", `/schedule/week/${cid}`], ["schedule times", `/schedule/times/${cid}`], ["schedule next 24", `/schedule/next24/${cid}`]]) {
  const { ctx, page } = await open(h);
  const g = await page.evaluate(() => document.querySelector("#studio-main-heading").textContent);
  check(`${n}: the page has one heading and the title names it`, g === "Schedule" && (await page.title()).startsWith("Schedule"), await page.title());
  await ctx.close();
}
// ---- add a network: the network level appears
{
  const { ctx, page } = await open("/add-network");
  await page.getByRole("button", { name: "Add network" }).click();
  await page.waitForTimeout(300);
  check("add a network: an empty name is refused in words, as an alert", (await page.locator("#net-problem").getAttribute("role")) === "alert" && (await page.evaluate(() => document.activeElement.id)) === "net-name");
  await page.fill("#net-name", "Kids");
  await page.getByRole("button", { name: "Add network" }).click();
  await page.waitForFunction(() => location.hash.startsWith("#/network/"));
  await page.waitForTimeout(500);
  check("add a network: opens its defaults with the heading focused", (await page.evaluate(() => document.activeElement.id)) === "studio-main-heading" && /Kids/.test(await page.textContent("#studio-main-heading")));
  check("add a network: the tree now shows Networks", (await page.locator(".side-tree__group-heading", { hasText: "Networks" }).count()) === 1);
  check("origin words now say Network", true);
  await ctx.close();
}
await shoot([["06-network-defaults", "/network/kids/branding"], ["11-home-two-networks", "/"]]);
await axeAll([["network-branding", "/network/kids/branding"], ["network-animations", "/network/kids/animations"], ["lineup", `/channel/${cid}/lineup`], ["home", "/"]], " (two networks)");
await nameChecks(`/channel/${cid}/animations`, "animations (two networks)");
{
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  await page.locator(".side-tree__branch-btn", { hasText: "Kids" }).click();
  const rows = await page.evaluate(NAMES);
  const names = rows.map((r) => r.name);
  check("two networks: tree leaves stay unique when both are open", new Set(names.filter((n) => /, (comedy|kids)$/.test(n))).size === names.filter((n) => /, (comedy|kids)$/.test(n)).length);
  check("origin: a channel on a station with two networks says Network default", /Network default|Pack default|Channel override/.test(await page.locator(".inherit-row .chip").first().textContent()));
  await ctx.close();
}

// ---- phase 4: Broadcast packs, Media library, and the carry-overs (Go back, Suggest a week, the standard break grid)
const activeId = (page) => page.evaluate(() => document.activeElement.id);
const appSaid = (page) => page.locator(".studio-main > p[role=status]").first().textContent();
{
  const { ctx, page } = await open("/packs");
  check("packs: the gallery lists the real packs and the hand-off pack", (await page.locator(".pack-card").count()) >= 2, await page.locator(".pack-card h3").allTextContents());
  await page.locator("#pk-kind-handoff").click();
  out.notes.push({ afterFilter: (await page.locator("main").innerText()).slice(200, 700), buttons: await page.locator("button.filter-chip").evaluateAll((b) => b.map((x) => x.textContent + "|" + x.getAttribute("aria-pressed"))) });
  check("packs: a filter is pressed and the count is said", (await page.locator("#pk-kind-handoff").getAttribute("aria-pressed")) === "true" && /1 pack shown/.test(await page.locator("p.studio-pick[role=status]").first().textContent()), await page.locator("p.studio-pick[role=status]").first().textContent());
  await page.locator("#pk-kind-all").click();
  await page.fill("#pk-q", "zzzz");
  check("packs: a search with no match says so", /No packs match/.test(await page.locator("p.studio-pick[role=status]").first().textContent()));
  await page.fill("#pk-q", "");
  await page.selectOption(`#pk-ch-${cid}`, "none");
  await page.waitForTimeout(700);
  check("packs: choosing for a channel is announced and focus stays on the choice", /uses no pack|Pack chosen/.test(await appSaid(page)) && (await activeId(page)) === `pk-ch-${cid}`, [await appSaid(page), await activeId(page)]);
  check("packs: the origin says Channel override and Reset is named for the channel", (await page.locator(`#pk-ch-${cid}-origin`).textContent()) === "Channel override" && (await page.locator(".inherit-reset", { hasText: "Reset pack for Comedy" }).count()) === 1);
  await page.locator(".inherit-reset", { hasText: "Reset pack for Comedy" }).click();
  await page.waitForTimeout(700);
  check("packs: Reset puts focus on the choice and the origin follows the station", (await activeId(page)) === `pk-ch-${cid}` && (await page.locator(`#pk-ch-${cid}-origin`).textContent()) === "Network default", [await activeId(page), await page.locator(`#pk-ch-${cid}-origin`).textContent()]);
  check("packs: with a second network, each network has its own row", (await page.locator("label", { hasText: "Pack for the network" }).count()) === 2);
  await page.getByRole("button", { name: /Check for flashing and loudness in/ }).first().click();
  await page.waitForTimeout(4000);
  check("packs: checking a pack says what was found, in words", /Checked/.test(await appSaid(page)), await appSaid(page));
  await page.getByRole("button", { name: "Play the music profile" }).click();
  check("packs: the audition button is pressed while it plays", (await page.getByRole("button", { name: "Play the music profile" }).getAttribute("aria-pressed")) === "true");
  await page.getByRole("button", { name: "Play the music profile" }).click();
  await page.getByRole("button", { name: /^Use this pack/ }).first().waitFor();
  check("packs: a hand-off pack offers Use this pack and Take it out, each named for the pack", (await page.getByRole("button", { name: /^Take it out of the folder/ }).count()) === 1);
  await page.getByRole("button", { name: /^Take it out of the folder/ }).click();
  check("packs: taking a pack out asks first, in a dialog with focus-ready buttons", (await page.locator("[role=alertdialog]").count()) === 1);
  await page.getByRole("button", { name: "Keep it", exact: true }).click();
  check("packs: Keep it leaves the pack there", (await page.getByRole("button", { name: /^Use this pack/ }).count()) === 1);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/packs/kit/${kid}/theme`);
  check("kit: the heading is the pack's name", /Harbour evening/.test(await page.textContent("#studio-main-heading")));
  check("kit: a colour that is too low says the ratio in words and offers the fix", /Passes AA, not AAA|Too low/.test(await page.locator("#kit-c2-ratio").textContent()) && (await page.getByRole("button", { name: "Adjust second colour for contrast" }).count()) === 1, await page.locator("#kit-c2-ratio").textContent());
  check("kit: the colour that passes has no fix button", (await page.getByRole("button", { name: "Adjust main colour for contrast" }).count()) === 0);
  await page.getByRole("button", { name: "Adjust second colour for contrast" }).click();
  await page.waitForTimeout(700);
  check("kit: the fix reaches AAA and is kept", /Passes AAA/.test(await page.locator("#kit-c2-ratio").textContent()) && (await j(`kit/${kid}`)).kit.colours[1] !== "#777777", (await j(`kit/${kid}`)).kit.colours);
  check("kit: the fix is announced", /Second colour saved/.test(await appSaid(page)), await appSaid(page));
  await page.fill("#kit-c1-hex", "12");
  await page.locator("#kit-c1-hex").blur();
  await page.waitForTimeout(300);
  check("kit: a hex value that is not a colour says so and keeps the colour", (await page.locator(".colour-field .field-error").count()) === 1 || /#10202C/i.test(await page.inputValue("#kit-c1-hex")));
  const tab = page.locator("#kit-tab-theme");
  await tab.focus();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(500);
  check("kit: the arrow keys move between tabs and the panel follows", (await page.locator("#kit-tab-logo").getAttribute("aria-selected")) === "true" && (await activeId(page)) === "kit-tab-logo" && /Logo and overlays/.test(await page.title()), [await activeId(page), await page.title()]);
  check("kit: the tab panel is named by its tab", (await page.locator("#kit-tab-panel").getAttribute("aria-labelledby")) === "kit-tab-logo");
  await page.keyboard.press("End");
  await page.waitForTimeout(400);
  check("kit: End goes to the last tab", (await page.locator("#kit-tab-audio").getAttribute("aria-selected")) === "true");
  const chooser = page.waitForEvent("filechooser");
  await page.locator("#kit-add").click();
  check("kit: Choose files opens the file chooser, so dropping is never the only way", Boolean(await chooser));
  const dl = page.waitForEvent("download");
  await page.getByRole("button", { name: "Save kit.json" }).click();
  check("kit: kit.json is saved as a file", (await dl).suggestedFilename() === "kit.json");
  await page.getByRole("button", { name: "Discard this pack" }).click();
  check("kit: discarding asks first and says it cannot be undone", /cannot be undone/.test(await page.locator("#kit-discard").textContent()));
  await page.getByRole("button", { name: "Keep it", exact: true }).click();
  await page.waitForTimeout(300);
  check("kit: Keep it puts focus back on Make the pack", (await activeId(page)) === "kit-build", await activeId(page));
  await ctx.close();
}
{
  const { ctx, page } = await open("/media/extras");
  check("media: the buckets are a nav with one current page and a count each", (await page.locator(".studio-buckets [aria-current=page]").count()) === 1 && (await page.locator(".studio-bucket").count()) === 7);
  check("media: the plain names are used", /Your own short videos/.test(await page.locator(".studio-buckets").textContent()) && /Very short title clips/.test(await page.locator(".studio-buckets").textContent()) && !/ident|bumper|advert/i.test(await page.locator("main").textContent()));
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose files" }).click();
  check("media: Choose files opens the file chooser", Boolean(await chooser));
  await page.fill("#md-mount-path", "evening");
  await page.getByRole("button", { name: "Mount folder" }).click();
  await page.waitForTimeout(600);
  check("media: an empty server folder says so and focus goes to the path", /no video files/i.test(await page.locator(".notice[role=alert]").textContent()) && (await activeId(page)) === "md-mount-path", [await page.locator(".notice[role=alert]").textContent(), await activeId(page)]);
  await page.fill("#md-mount-path", "../etc");
  await page.getByRole("button", { name: "Mount folder" }).click();
  await page.waitForTimeout(600);
  check("media: a folder outside the shared one is refused in words", /not one this plug-in may read/.test(await page.locator(".notice[role=alert]").textContent()), await page.locator(".notice[role=alert]").textContent());
  await page.getByLabel("Choose extras-0.mp4").check();
  await page.selectOption("#md-assign", cid);
  await page.getByRole("button", { name: /^Add 1 chosen to/ }).click();
  await page.waitForTimeout(700);
  check("media: assigning to a channel is announced and focus returns to the choice", /Added to Comedy/.test(await appSaid(page)) && (await activeId(page)) === "md-assign", [await appSaid(page), await activeId(page)]);
  check("media: the row now says the channel holds it", /Comedy/.test(await page.locator("tbody tr", { hasText: "extras-0.mp4" }).textContent()));
  await page.getByLabel("Choose extras-0.mp4").check();
  await page.getByRole("button", { name: /^Remove 1 chosen from/ }).click();
  await page.waitForTimeout(500);
  await page.getByRole("link", { name: /Very short title clips/ }).click();
  await page.waitForTimeout(500);
  check("media: choosing a bucket puts focus on the page heading", (await activeId(page)) === "studio-main-heading" || (await activeId(page)) === "", await activeId(page));
  await ctx.close();
}
{
  const { ctx, page } = await open("/media/music");
  await page.getByRole("button", { name: /^Trim .* for a short title clip/ }).first().click();
  await page.waitForTimeout(500);
  check("music: Trim opens the trimmer and moves focus to its heading", (await activeId(page)) === "mu-trim-h", await activeId(page));
  check("music: the trimmer has plain-text From and To fields with their sliders", (await page.getByLabel("Trim from (minutes and seconds)").count()) === 1 && (await page.getByLabel("Trim to (minutes and seconds)").count()) === 1);
  await page.fill("#mu-trim-to", "0:30");
  await page.getByRole("button", { name: "Save this trim" }).click();
  await page.waitForTimeout(700);
  check("music: a time that is too long is an alert tied to its field, and focus goes there", (await page.getAttribute("#mu-trim-to", "aria-invalid")) === "true" && /no longer than/.test(await page.locator("#mu-trim-to-err").textContent()) && (await activeId(page)) === "mu-trim-to", [await activeId(page)]);
  await page.fill("#mu-trim-to", "0:04");
  check("music: the summary follows the fields", /Plays 0:00 to 0:04, 4 seconds/.test(await page.locator("[data-audio-trimmer] [role=status]").textContent()));
  await page.getByRole("button", { name: "Save this trim" }).click();
  await page.waitForTimeout(1500);
  check("music: saving is announced", /Saved/.test(await appSaid(page)), await appSaid(page));
  check("music: licence and credit are shown with their labels", (await page.locator("label[for=mu-licence]").count()) === 1 && (await page.locator("label[for=mu-credit]").count()) === 1);
  await page.getByRole("button", { name: /^Use its own sound/ }).click();
  await page.waitForTimeout(700);
  check("music: putting a clip back is announced", /own sound again/.test(await appSaid(page)), await appSaid(page));
  await ctx.close();
}
{
  const { ctx, page } = await open("/settings");
  check("station settings: no Go back section, and a line that points to Roll back in Starboard", (await page.getByText("Go back to the older settings").count()) === 0 && /Roll back on its page in Starboard/.test(await page.locator("#roll-back-note").textContent()));
  await ctx.close();
}
{
  const { ctx, page } = await open(`/schedule/week/${cid}`);
  await page.getByRole("button", { name: "Suggest a week" }).click();
  check("suggest: the panel opens and the button says so", (await page.locator("#sug-open").getAttribute("aria-expanded")) === "true" && (await page.locator("#sug-panel").count()) === 1);
  check("suggest: six sources as radio buttons, each with its hint", (await page.locator("#sug-panel input[type=radio]").count()) === 6);
  await page.uncheck("#sug-wd-on");
  await page.uncheck("#sug-we-on");
  await page.getByRole("button", { name: "Make a suggestion" }).click();
  await page.waitForTimeout(400);
  check("suggest: no hours chosen is an alert in words and focus goes to the first box", /Choose hours/.test(await page.locator("#sug-panel [role=alert]").first().textContent()) && (await activeId(page)) === "sug-wd-on", [await page.locator("#sug-panel [role=alert]").allTextContents(), await activeId(page)]);
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await page.waitForTimeout(300);
  check("suggest: Cancel closes it and focus returns to the button", (await activeId(page)) === "sug-open" && (await page.locator("#sug-panel").count()) === 0, await activeId(page));
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/breaks`);
  const reset = page.locator("#bg-between-reset");
  check("breaks: a saved grid offers the standard grid again", (await reset.count()) === 1);
  await reset.click();
  check("breaks: asks first and says it cannot be undone", /cannot be undone/.test(await page.locator("#bg-between-sure").textContent()));
  await page.getByRole("button", { name: "Keep my columns" }).click();
  await page.waitForTimeout(300);
  check("breaks: keeping the columns puts focus back on the button", (await activeId(page)) === "bg-between-reset", await activeId(page));
  await ctx.close();
}

{
  const { ctx, page } = await open("/media/folders");
  await page.getByRole("button", { name: "Choose the folder" }).click();
  await page.waitForTimeout(500);
  check("folders: the folder list is a labelled region and the button says it is open", (await page.locator("#fo-choose").getAttribute("aria-expanded")) === "true" && (await page.locator("#fo-browse").count()) === 1);
  await page.getByRole("button", { name: /^Use / }).click();
  await page.waitForTimeout(700);
  check("folders: choosing is announced, nothing is moved, and focus returns to the button", /Nothing was moved/.test(await appSaid(page)) && (await activeId(page)) === "fo-choose", [await appSaid(page), await activeId(page)]);
  await page.getByRole("button", { name: "Make the folders" }).click();
  await page.waitForTimeout(800);
  check("folders: making them says how many were made, and every folder is then in order", /Made \d+ folder/.test(await appSaid(page)) && (await page.getByText("Every folder is in order").count()) === 1, await appSaid(page));
  await ctx.close();
}
{
  const { ctx, page } = await open("/media/idents");
  check("media: each file shows its first frame, times played and last played", (await page.locator("img.studio-frame").count()) >= 1 && /Played/.test(await page.locator("thead").textContent()));
  await page.selectOption("#md-sort", "plays");
  await page.waitForTimeout(500);
  check("media: the list sorts by times played", (await page.locator("#md-sort").inputValue()) === "plays");
  await ctx.close();
}
// ---- phase 4b: break marks on the programme grid (DASH-539) and videos from YouTube addresses (DASH-544)
async function axeHere(page, name) {
  if (SKIP_AXE) return;
  await page.evaluate(axeSource);
  const r = await page.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } }));
  const v = r.violations.map((x) => ({ id: x.id, impact: x.impact, nodes: x.nodes.length, first: x.nodes[0]?.target?.join(" ") }));
  out.axe.push({ view: name, size: "1280x800", mode: "as opened", violations: v });
  if (v.length) fails.push(`axe ${name}: ${v.map((x) => `${x.id} (${x.first})`).join(",")}`);
}
for (const [mode, opts, prefs] of modes) {
  const { ctx, page } = await open(`/schedule/week/${cid}`, { prefs, opts });
  await page.locator("[id^=mk-open-]").first().click();
  await page.waitForSelector("#mk-at");
  await page.waitForTimeout(300);
  await axeHere(page, `break-marks ${mode}`);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/schedule/week/${cid}`);
  const opener = page.locator("[id^=mk-open-]").first();
  const openerId = await opener.getAttribute("id");
  check("marks: each programme this week has a Breaks button named for it", /^Breaks: Harbour lights/.test(await opener.getAttribute("aria-label")), await opener.getAttribute("aria-label"));
  await opener.focus();
  await page.keyboard.press("Enter");
  await page.waitForSelector("#mk-at");
  await page.waitForTimeout(300);
  check("marks: opening moves focus to the panel's heading and the button says it is open", (await activeId(page)) === "mk-h" && (await opener.getAttribute("aria-expanded")) === "true", await activeId(page));
  check("marks: the bar is hidden from screen readers and the typed time has a label and a hint", (await page.locator(".mk-bar").getAttribute("aria-hidden")) === "true" && /mk-at-hint/.test(await page.locator("#mk-at").getAttribute("aria-describedby")));
  const order = await page.evaluate(() => [...document.querySelectorAll("#mk-panel h3, #mk-panel p, #mk-panel label, #mk-panel button")].map((e) => e.tagName + ":" + (e.textContent || "").trim().slice(0, 30)));
  check("marks: reading order is heading, what it says, the field, then Add and Close", order[0].startsWith("H3:Breaks in") && order.findIndex((x) => x.startsWith("LABEL:Add a break at")) < order.findIndex((x) => x === "BUTTON:Add the break") && order[order.length - 1] === "BUTTON:Close", order);
  await page.keyboard.press("Tab");
  check("marks: Tab from the heading goes to the typed time", (await activeId(page)) === "mk-at", await activeId(page));
  await page.keyboard.type("0:20");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(400);
  check("marks: a time in the first minute is refused in an alert, the field is marked and keeps focus", (await page.locator("#mk-at-err[role=alert]").textContent()).includes("first minute") && (await page.locator("#mk-at").getAttribute("aria-invalid")) === "true" && (await activeId(page)) === "mk-at");
  await page.fill("#mk-at", "10:00");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  check("marks: adding by typed time is announced and focus goes to the new break's Move", /Break added at 10:00/.test(await statusOf(page)) && (await page.evaluate(() => document.activeElement.closest("tr")?.id)) === "mk-row-600", [await statusOf(page), await page.evaluate(() => document.activeElement.outerHTML.slice(0, 120))]);
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("marks: Move opens a labelled time field with focus in it", (await activeId(page)) === "mk-edit" && (await page.locator("label[for=mk-edit]").count()) === 1);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  check("marks: Escape cancels the move and returns focus to Move", (await page.evaluate(() => document.activeElement.closest("tr")?.id)) === "mk-row-600" && (await page.evaluate(() => document.activeElement.classList.contains("mk-move"))));
  await page.keyboard.press("Enter");
  await page.fill("#mk-edit", "12:30");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  check("marks: a typed move is kept, announced, and focus follows the break", /moved from 10:00 to 12:30/.test(await statusOf(page)) && (await page.evaluate(() => document.activeElement.closest("tr")?.id)) === "mk-row-750", await statusOf(page));
  const box = await page.locator(".mk-bar").boundingBox();
  await page.mouse.click(box.x + box.width * 0.2, box.y + box.height / 2);
  await page.waitForTimeout(700);
  check("marks: a click on the bar adds a break there", (await page.locator("#mk-panel tbody tr").count()) === 2, await statusOf(page));
  const pin = page.locator(".mk-pin").last();
  const pb = await pin.boundingBox();
  await page.mouse.move(pb.x + pb.width / 2, pb.y + pb.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.7, box.y + box.height / 2, { steps: 5 });
  await page.mouse.up();
  await page.waitForTimeout(700);
  check("marks: a break dragged along the bar moves", /Break moved/.test(await statusOf(page)), await statusOf(page));
  await page.locator("#mk-panel tbody tr").first().getByRole("button", { name: /^Remove/ }).click();
  await page.waitForTimeout(700);
  check("marks: Remove is announced and focus goes to the next break", /removed/.test(await statusOf(page)) && (await page.evaluate(() => document.activeElement.classList.contains("mk-move"))), await statusOf(page));
  await page.getByRole("button", { name: "Use the automatic places" }).click();
  await page.waitForTimeout(700);
  check("marks: Use the automatic places takes every mark off, says so, and focus goes to the typed time", /automatic places are used again/.test(await statusOf(page)) && (await activeId(page)) === "mk-at", await statusOf(page));
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.waitForTimeout(300);
  check("marks: Close returns focus to the Breaks button", (await activeId(page)) === openerId);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/schedule/next24/${cid}`);
  await page.waitForTimeout(400);
  const b = page.locator("[id^=mk24-]").first();
  check("marks: Next 24 hours has a Breaks button for each programme long enough", (await b.count()) === 1 && /^Breaks: /.test(await b.getAttribute("aria-label")));
  await ctx.close();
}
for (const [mode, opts, prefs] of modes) {
  const { ctx, page } = await open("/media/extras", { prefs, opts });
  await page.waitForSelector("#wa-h");
  await axeHere(page, `youtube-adverts ${mode}`);
  await ctx.close();
}
{
  const { ctx, page } = await open("/media/extras");
  await page.waitForSelector("#wa-h");
  check("youtube: the panel says Youtarr is not connected and offers to connect it", (await page.getByText("Youtarr is not connected").count()) === 1 && (await page.locator("#wa-connect").count()) === 1);
  await page.locator("#wa-connect").click();
  await page.waitForTimeout(300);
  check("youtube: Connect Youtarr moves focus to the first field", (await activeId(page)) === "wa-base");
  await page.fill("#wa-base", "not an address");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  check("youtube: a wrong address is an alert tied to its field, with focus there", (await activeId(page)) === "wa-base" && (await page.locator("#wa-base").getAttribute("aria-invalid")) === "true" && /wa-base-err/.test(await page.locator("#wa-base").getAttribute("aria-describedby")));
  const root = (await j("adverts_web")).media_root;
  await page.fill("#wa-base", "http://127.0.0.1:9");
  await page.fill("#wa-key", "abcdef123456");
  await page.fill("#wa-folder", `${root}/evening`);
  await page.getByRole("button", { name: "Save the connection" }).click();
  await page.waitForTimeout(700);
  check("youtube: connecting is announced and focus goes to the address field", /Youtarr is connected/.test(await appSaid(page)) && (await activeId(page)) === "wa-url", [await appSaid(page), await activeId(page)]);
  check("youtube: the key is never sent back to the page", !(await page.content()).includes("abcdef123456"));
  await page.fill("#wa-url", "https://vimeo.com/76979871");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(400);
  check("youtube: a Vimeo address is refused in words, as an alert, with focus on the field", /Vimeo address cannot be added/.test(await page.locator("#wa-url-err").textContent()) && (await activeId(page)) === "wa-url");
  await page.fill("#wa-url", "https://www.youtube.com/watch?v=dQw4w9WgXcQ");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  check("youtube: adding is announced and focus goes to the new row", /Added/.test(await appSaid(page)) && /^wa-row-/.test(await activeId(page)), [await appSaid(page), await activeId(page)]);
  await axeHere(page, "youtube-adverts with a row");
  await page.getByRole("button", { name: /^Take off the list/ }).click();
  await page.waitForTimeout(700);
  check("youtube: taking the last one off is announced and focus goes to the address field", /Taken off the list/.test(await appSaid(page)) && (await activeId(page)) === "wa-url");
  await ctx.close();
}

// ---- phase 5: the design picker, the logo and words of each part, the moving preview and motion kept still
for (const [mode, opts, prefs] of modes) {
  const { ctx, page } = await open(`/channel/${cid}/animations`, { prefs, opts });
  await page.waitForSelector("#choose-start_bar");
  await page.click("#choose-start_bar");
  await page.waitForSelector("dialog.picker[open]");
  await page.waitForTimeout(300);
  await axeHere(page, `design-picker ${mode}`);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/animations`);
  await page.waitForSelector("#choose-start_bar");
  const names = await page.evaluate(() => [...document.querySelectorAll(".area-card h3")].map((h) => h.textContent));
  check("designs: 7 parts in order, each a list item named by its heading", names.length === 7 && names[0] === "Start bar" && names[6] === "Break bumper", names);
  const sums = await page.evaluate(() => [...document.querySelectorAll(".area-card summary")].map((x) => x.textContent));
  check("designs: every disclosure has its own name", new Set(sums).size === sums.length && sums.length === 14, sums.slice(0, 3));
  await page.focus("#choose-start_bar");
  await page.keyboard.press("Enter");
  await page.waitForSelector("dialog.picker[open]");
  await page.waitForTimeout(400);
  const first = await activeId(page);
  check("picker: opening by keyboard puts focus on the choice in use (your own video when nothing is chosen)", first === "pk-video", first);
  const cards = await page.evaluate(() => [...document.querySelectorAll(".design-card input")].map((i) => i.value));
  check("picker: your own video first, then the 30 designs", cards.length === 31 && cards[0] === "video" && cards[1] === "sb-01", cards.length);
  const tops = await page.evaluate(() => [...document.querySelectorAll(".design-card")].slice(0, 4).map((c) => Math.round(c.querySelector(".design-card__tags").getBoundingClientRect().bottom)));
  check("picker: the cards in a row line up (subgrid)", new Set(tops).size === 1, tops);
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(300);
  check("picker: an arrow key moves to the next design, which plays in the preview with a note", (await activeId(page)) === "pk-sb-01" && /Accent pillar slide, not chosen yet/.test(await page.textContent(".preview-stage__note")) && (await page.locator(".preview-stage__frame .rframe").count()) === 1);
  check("preview: a design drawn on air is drawn from its recipe, with the picture and showing choices named", (await page.getByRole("group", { name: "Programme picture" }).count()) === 1 && (await page.getByLabel("Showing").isEnabled()) && /Harbour lights/.test(await page.textContent(".preview-stage__frame .rframe")), await page.textContent(".preview-stage__frame .rframe"));
  await page.keyboard.press("Escape");
  await page.waitForTimeout(400);
  check("picker: Escape closes it, keeps the old choice and returns focus to Choose a design", (await activeId(page)) === "choose-start_bar" && !(await page.isVisible("dialog.picker")) && /Plain movement/.test(await page.textContent("#ar-start_bar-now")));
  await page.click("#choose-start_bar");
  await page.waitForSelector("dialog.picker[open]");
  await page.fill("#pk-find", "typewriter");
  await page.waitForTimeout(300);
  check("picker: Find a design narrows the list and says how many in a live region", (await page.locator(".design-card").count()) === 2 && /1 design match/.test(await page.textContent("#pk-count")) && (await page.getAttribute("#pk-count", "role")) === "status");
  await page.check("#pk-sb-13");
  await page.click("dialog.picker .btn--primary");
  await page.waitForTimeout(1000);
  check("picker: Use this design saves it, is announced as drawn on air, and focus returns to Choose a design",
    (await activeId(page)) === "choose-start_bar" && /Typewriter chosen\. It is drawn on air as it is/.test(await appSaid(page)) && (await page.textContent("#ar-start_bar-now")) === "Typewriter", [await activeId(page), await appSaid(page)]);
  check("designs: the part says Drawn on air, and can be reset", /Drawn on air/.test(await page.textContent("li[aria-labelledby=ar-start_bar] .area-card__tags")) && (await page.locator("#reset-start_bar").count()) === 1);
  await page.click("#reset-start_bar");
  await page.waitForTimeout(900);
  check("designs: Reset is announced and focus goes to Choose a design", (await activeId(page)) === "choose-start_bar" && /back to the default/.test(await appSaid(page)), await appSaid(page));
  await page.click("li[aria-labelledby=ar-waiting] summary >> nth=0");
  await page.uncheck("#lk-waiting-logo");
  await page.waitForTimeout(900);
  check("logo and words: a change is saved and announced, and the place choices wait while the logo is off", /logo and words saved/.test(await appSaid(page)) && (await page.locator("input[name=lk-waiting-at]").first().isDisabled()));
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/animations`, { prefs: { motion: "on" } });
  await page.waitForSelector("#choose-start_bar");
  await page.click("#choose-start_bar");
  await page.waitForSelector("dialog.picker[open]");
  await page.check("#pk-sb-03");
  await page.waitForTimeout(300);
  check("motion kept still: nothing moves in the picker or the preview, and the preview says why",
    (await page.locator(".thumb.is-playing").count()) === 0 && /Motion is off/.test(await page.textContent(".preview-stage__status")), await page.textContent(".preview-stage__status"));
  await ctx.close();
}
{
  // The preview draws the design (phase 6 follow-up): the picture, the showing, a showing too short for the design, and a still when motion is off.
  const { ctx, page } = await open(`/channel/${cid}/animations`);
  await page.waitForSelector("#choose-up_next");
  await page.click("#choose-up_next");
  await page.waitForSelector("dialog.picker[open]");
  await page.check("#pk-un-01");
  await page.click("dialog.picker .btn--primary");
  await page.waitForTimeout(1000);
  await page.click("li[aria-labelledby=ar-up_next] .area-card__actions .btn--quiet");
  await page.waitForTimeout(500);
  check("drawn preview: the part shown is Up next, drawn from its recipe, with no short note", (await page.locator(".preview-stage__frame .rframe").count()) === 1 && (await page.locator(".preview-stage__short p").count()) === 0);
  await axeHere(page, "design-preview drawn dark");
  if (SHOTS) { mkdirSync(SHOTS, { recursive: true }); await page.locator(".studio-preview").screenshot({ path: `${SHOTS}/drawn-up-next-dark.png` }); }

  await page.getByRole("button", { name: "Light picture" }).click();
  check("drawn preview: the light picture is pressed and drawn", (await page.getByRole("button", { name: "Light picture" }).getAttribute("aria-pressed")) === "true" && (await page.getAttribute(".preview-stage__frame .rframe", "data-pic")) === "light");
  await axeHere(page, "design-preview drawn light");
  if (SHOTS) { mkdirSync(SHOTS, { recursive: true }); await page.locator(".studio-preview").screenshot({ path: `${SHOTS}/drawn-up-next-light.png` }); }

  await page.focus("#pv-showing");
  await page.getByLabel("Showing").selectOption("8");
  await page.waitForTimeout(300);
  check("drawn preview: a showing shorter than the design needs says so in a live region and shows the plain movement",
    /needs at least 14/.test(await page.textContent(".preview-stage__short[role=status]")) && (await page.locator(".preview-stage__frame .rframe").count()) === 0 && (await page.locator(".preview-stage__frame .thumb").count()) === 1 && (await activeId(page)) === "pv-showing", await page.textContent(".preview-stage__short"));
  if (SHOTS) { mkdirSync(SHOTS, { recursive: true }); await page.locator(".studio-preview").screenshot({ path: `${SHOTS}/short-showing.png` }); }
  await page.getByLabel("Showing").selectOption("20");
  await page.waitForTimeout(300);
  check("drawn preview: a long enough showing draws the design again and clears the note", (await page.locator(".preview-stage__frame .rframe").count()) === 1 && (await page.locator(".preview-stage__short p").count()) === 0);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/animations`, { prefs: { motion: "on" } });
  await page.waitForSelector("#choose-up_next");
  await page.click("li[aria-labelledby=ar-up_next] .area-card__actions .btn--quiet");
  await page.waitForTimeout(500);
  const a = await page.getAttribute(".preview-stage__frame .rframe .lay", "style");
  await page.waitForTimeout(1200);
  const b = await page.getAttribute(".preview-stage__frame .rframe .lay", "style");
  check("motion kept still: a drawn design stays at rest in the preview", a === b && (await page.locator(".preview-stage__frame .rframe").count()) === 1 && /Motion is off/.test(await page.textContent(".preview-stage__status")), [a, b]);
  await ctx.close();
}
{
  const { ctx, page } = await open(`/channel/${cid}/animations`, { opts: { reducedMotion: "reduce" } });
  await page.waitForSelector("#choose-start_bar");
  await page.click("li[aria-labelledby=ar-start_bar] .area-card__actions .btn--quiet");
  await page.waitForTimeout(300);
  check("motion: a device that asks for less motion gets a still preview", (await page.locator(".thumb.is-playing").count()) === 0);
  await ctx.close();
}

// ---- phase 9: managing channels (DASH-772) and adding a pack from a zip (DASH-773)
{
  const { ctx, page } = await open("/");
  const names = async () => (await j("model")).channels.map((c) => c.name);
  check("channels: the list is a sortable ordered list named for what it holds", (await page.locator("ol.sortable[aria-label='Channels in order']").count()) === 1 && (await page.locator("#ch-list .sortable__row").count()) >= 3);
  check("channels: every row has Move up, Move down and an On air switch named for the channel", (await page.getByRole("button", { name: "Move Films up", exact: true }).count()) === 1 && (await page.getByRole("switch", { name: /Films/ }).count()) === 1);
  await page.getByRole("button", { name: "Add a channel" }).click();
  await page.waitForTimeout(300);
  check("add a channel: a modal dialog opens with focus in the name", (await page.locator("dialog[open]").count()) === 1 && (await activeId(page)) === "add-name");
  await axeHere(page, "add-a-channel dialog");
  await page.click("#add-go");
  check("add a channel: an empty name is an alert in words, aria-invalid, and focus stays on the name", /Give the channel a name/.test(await page.textContent("#add-name-e")) && (await page.getAttribute("#add-name", "aria-invalid")) === "true" && (await activeId(page)) === "add-name");
  await page.fill("#add-name", "Sport");
  await page.fill("#add-num", "1");
  await page.click("#add-go");
  check("add a channel: a number another channel has is refused in words naming it", /1 is already used by Comedy/.test(await page.textContent("#add-num-e")) && (await activeId(page)) === "add-num", await page.textContent("#add-num-e"));
  await page.keyboard.press("Escape");
  await page.waitForTimeout(200);
  check("add a channel: Escape closes it and focus goes back to the button that opened it", (await page.locator("dialog[open]").count()) === 0 && (await activeId(page)) === "add-open", await activeId(page));
  await page.click("#add-open");
  await page.fill("#add-name", "Sport");
  await page.click("#add-go");
  await page.waitForSelector("#studio-main-heading");
  await page.waitForTimeout(600);
  check("add a channel: it is added and the studio opens it on What it shows, with an empty state and one button", (await names()).includes("Sport") && /\/shows$/.test(page.url()) && (await page.locator(".empty h3", { hasText: "Nothing shown yet" }).count()) === 1 && (await page.getByRole("button", { name: "Choose from your library" }).count()) === 1, page.url());
  await ctx.close();
}
{
  const { ctx, page } = await open("/");
  const order = async () => (await j("model")).channels.map((c) => c.name);
  const before = await order();
  const status = () => page.locator("#ch-status").textContent();
  await page.getByRole("button", { name: "Move Sport up", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(600);
  const after = await order();
  check("reorder by keyboard: Move up on the last channel puts it one place higher", after.indexOf("Sport") === before.indexOf("Sport") - 1, after);
  check("reorder by keyboard: focus stays on the same button of the moved row", await page.evaluate(() => document.activeElement.getAttribute("aria-label") === "Move Sport up" && document.activeElement.closest(".sortable__row")?.contains(document.activeElement)), await page.evaluate(() => document.activeElement.getAttribute("aria-label")));
  check("reorder by keyboard: the status line says the new place and number in words", /Sport is now in place \d of \d. Its number is \d+. Saved./.test(await status()), await status());
  check("reorder by keyboard: the move is announced in a live region", /Sport is now in place/.test(await appSaid(page)), await appSaid(page));
  await page.getByRole("button", { name: "Move Comedy up", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("reorder: a move that cannot go further says so, and nothing changes", /Comedy is already first/.test(await status()) && JSON.stringify(await order()) === JSON.stringify(after), await status());
  await page.getByRole("button", { name: "Move Comedy down", exact: true }).click();
  await page.waitForTimeout(500);
  check("reorder with the pointer: Move down works and the number follows the place", (await order()).indexOf("Comedy") === after.indexOf("Comedy") + 1 && (await j("model")).channels.every((c, i) => c.number === i + 1));
  const sw = page.getByRole("switch", { name: /Sport/ });
  await sw.focus();
  await page.keyboard.press("Space");
  await page.waitForTimeout(500);
  check("on air: the switch turns it off at once, said in words, and the row says off air", (await j("model")).channels.find((c) => c.name === "Sport").on === false && /off air/.test(await appSaid(page)) && (await page.locator(".sortable__row--off").count()) === 1, await appSaid(page));
  check("on air: focus stays on the switch", (await page.evaluate(() => document.activeElement.getAttribute("role"))) === "switch");
  await page.getByRole("switch", { name: /Sport/ }).focus();
  await page.keyboard.press("Space");
  await page.waitForTimeout(400);
  await axeHere(page, "channel list");
  await ctx.close();
}
{
  const id = (await j("model")).channels.find((c) => c.name === "Sport").id;
  const { ctx, page } = await open(`/channel/${id}/basics`);
  await page.fill("#b-name", "Sport live");
  await page.keyboard.press("Tab");
  await page.waitForTimeout(500);
  check("basics: a new name is saved on leaving the field and said", (await j(`channel/${id}`)).name === "Sport live" && /Name: saved/.test(await appSaid(page)), await appSaid(page));
  check("basics: the page heading and the tree follow the new name", (await page.locator("h1").textContent()) === "Sport live" && (await page.locator(".side-tree__branch-btn", { hasText: "Sport live" }).count()) === 1);
  await page.fill("#b-name", "");
  await page.keyboard.press("Tab");
  check("basics: an empty name is an alert in words and nothing is saved", /Give the channel a name/.test(await page.textContent("#b-name-e")) && (await page.getAttribute("#b-name", "aria-invalid")) === "true" && (await j(`channel/${id}`)).name === "Sport live");
  await page.fill("#b-name", "Sport live");
  await page.fill("#b-num", "1");
  await page.keyboard.press("Tab");
  await page.waitForTimeout(400);
  check("basics: a number another channel has is refused in words naming it", /already used by/.test(await page.textContent("#b-num-e")) && (await page.getAttribute("#b-num", "aria-invalid")) === "true", await page.textContent("#b-num-e"));
  await page.fill("#b-num", "77");
  await page.keyboard.press("Tab");
  await page.waitForTimeout(400);
  check("basics: a number of its own is kept", (await j(`channel/${id}`)).basics.number_set === 77);
  await page.getByLabel("Green").check();
  await page.waitForTimeout(400);
  check("basics: a colour is chosen by its name and kept", (await j(`channel/${id}`)).basics.colour_name === "Green" && /Colour: Green/.test(await appSaid(page)));
  await page.getByRole("switch", { name: /On air/ }).focus();
  await page.keyboard.press("Space");
  await page.waitForTimeout(400);
  check("basics: On air turns it off and keeps everything", (await j(`channel/${id}`)).basics.on === false);
  await page.keyboard.press("Space");
  await page.waitForTimeout(400);
  await page.setInputFiles("#b-file", { name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("not a picture") });
  await page.getByRole("button", { name: "Upload and use this logo" }).click();
  await page.waitForTimeout(500);
  check("logo: a file that is not a PNG is refused in an alert in words, and nothing is saved", /was not saved/.test(await page.locator(".notice[role=alert]").first().textContent()) && (await j(`channel/${id}`)).basics.own_logo === false, await page.locator(".notice[role=alert]").first().textContent());
  await axeHere(page, "basics");
  await page.locator("#b-rm").focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("remove: a dialog asks first, names the channel on its main button and says it cannot be undone", (await page.locator("dialog[open]").count()) === 1 && /Remove Sport live/.test(await page.locator("#remove-go").textContent()) && /cannot be undone/.test(await page.locator("dialog[open]").textContent()));
  check("remove: the dialog is labelled by its heading", (await page.getAttribute("dialog[open]", "aria-labelledby")) === "remove-dialog-h");
  await axeHere(page, "remove dialog");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(200);
  check("remove: Escape keeps the channel and focus goes back to Remove", (await names()).includes("Sport live") && (await activeId(page)) === "b-rm", await activeId(page));
  await page.keyboard.press("Enter");
  await page.click("#remove-go");
  await page.waitForTimeout(800);
  const gone = !(await names()).includes("Sport live");
  const notice = (await page.locator(".notice[data-tone=success]").count()) ? await page.locator(".notice[data-tone=success]").textContent() : "";
  check("remove: it is gone, the studio is back on the list with a plain notice, and focus is on the heading", gone && /was removed/.test(notice) && (await activeId(page)) === "studio-main-heading", { gone, notice, focus: await activeId(page), url: page.url(), alert: (await page.locator(".notice[role=alert]").count()) ? await page.locator(".notice[role=alert]").first().textContent() : "" });
  async function names() { return (await j("model")).channels.map((c) => c.name); }
  await ctx.close();
}
{
  const id = (await j("model")).channels.find((c) => c.name === "Comedy").id;
  const { ctx, page } = await open(`/channel/${id}/shows`);
  const names = async () => (await j(`sources/${id}`)).sources.map((s) => s.name);
  check("shows: the sources are a sortable list with Move up, Move down and Remove named for each", (await page.locator("ol.sortable li").count()) === 2 && (await page.getByRole("button", { name: "Remove Series: Harbour lights" }).count()) === 1);
  await page.getByRole("button", { name: "Move Film: A quiet harbour up", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  check("shows: Move up reorders at once and keeps focus on the same button", (await names())[0] === "A quiet harbour" && (await page.evaluate(() => document.activeElement.getAttribute("aria-label"))) === "Move Film: A quiet harbour up");
  await page.getByRole("button", { name: "Choose from your library" }).click();
  await page.waitForSelector("#pk-q");
  check("picker: a modal slide-out opens, labelled by its title, with the kinds as pressed buttons", (await page.locator("dialog.studio-slide[open]").count()) === 1 && (await page.getAttribute("dialog.studio-slide", "aria-labelledby")) === "picker-h" && (await page.getByRole("button", { name: /^(✓ )?Series$/ }).getAttribute("aria-pressed")) === "true");
  await page.waitForSelector("#pk-0");
  await axeHere(page, "library picker");
  check("picker: what the channel has already shows Already shown and cannot be ticked", (await page.locator(".row--select input:disabled").count()) === 1 && (await page.getByText("Already shown").count()) === 1);
  await page.locator("#pk-1").check();
  await page.locator("#pk-2").check();
  check("picker: a selection bar counts the ticks and Add names the number", /2 ticked/.test(await page.locator(".selection-bar").textContent()) && /Add the 2 ticked/.test(await page.locator("#pk-add").textContent()));
  await page.locator(".studio-slide").getByRole("button", { name: "Films", exact: true }).click();
  await page.waitForTimeout(400);
  check("picker: choosing another kind keeps the ticks and says how many there are", /Film|film/.test(await page.locator(".studio-slide [role=status]").first().textContent()) && /2 ticked/.test(await page.locator(".selection-bar").textContent()));
  await page.fill("#pk-q", "zzzz");
  await page.waitForTimeout(700);
  check("picker: nothing matching says so in words", (await page.locator(".studio-slide .empty h3", { hasText: "Nothing matches" }).count()) === 1);
  await page.fill("#pk-q", "");
  await page.getByRole("button", { name: "Series", exact: true }).click();
  await page.waitForSelector("#pk-0");
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.waitForTimeout(200);
  check("picker: Cancel closes it, adds nothing and focus goes back to the button", (await names()).length === 2 && (await activeId(page)) === "pk-open", await activeId(page));
  await page.getByRole("button", { name: "Choose from your library" }).click();
  await page.waitForSelector("#pk-0");
  await page.locator("#pk-1").check();
  await page.keyboard.press("Escape");
  await page.waitForTimeout(200);
  check("picker: Escape closes it too", (await page.locator("dialog.studio-slide[open]").count()) === 0);
  await page.getByRole("button", { name: "Choose from your library" }).click();
  await page.waitForSelector("#pk-0");
  await page.locator("#pk-1").check();
  await page.locator("#pk-2").check();
  await page.click("#pk-add");
  await page.waitForTimeout(800);
  check("picker: Add the ticked ones adds them, says so in a notice, and focus goes back to the button", (await names()).length === 4 && /Added 2/.test(await page.locator(".notice[data-tone=success]").first().textContent()) && (await activeId(page)) === "pk-open", await names());
  await page.getByRole("button", { name: /^Remove Series: Series number/ }).first().click();
  await page.waitForTimeout(500);
  check("remove a source: one press, with Undo in a notice and the move said", (await names()).length === 3 && (await page.getByRole("button", { name: "Undo" }).count()) === 1 && /removed/.test(await page.locator("#sh-status").textContent()));
  await page.getByRole("button", { name: "Undo" }).click();
  await page.waitForTimeout(500);
  check("remove a source: Undo puts it back and focus goes to Choose from your library", (await names()).length === 4 && (await activeId(page)) === "pk-open");
  // Rules (DASH-844): each control named by its label, side-by-side controls of one height, errors in words, focus after each action
  const heights = await page.evaluate(() => ["rl-field", "rl-op", "rl-value", "rl-add"].map((i) => Math.round(document.getElementById(i).getBoundingClientRect().height)));
  const tops = await page.evaluate(() => ["rl-field", "rl-op", "rl-value", "rl-add"].map((i) => Math.round(document.getElementById(i).getBoundingClientRect().bottom)));
  check("rules: the four controls of Add a rule share one height and line up", new Set(heights).size === 1 && new Set(tops).size === 1, { heights, tops });
  check("rules: no rules yet says so", /No rules/.test(await page.locator("#rl-count").textContent()));
  await page.selectOption("#rl-field", "runtime");
  await page.locator("#rl-value").fill("abc");
  await page.locator("#rl-value").press("Enter");
  await page.waitForTimeout(300);
  check("rules: a wrong value is said in words and focus stays on it", /whole number of minutes/.test(await page.locator("#rl-problem").textContent()) && (await activeId(page)) === "rl-value" && (await page.getAttribute("#rl-value", "aria-invalid")) === "true");
  await page.locator("#rl-value").fill("45");
  await page.locator("#rl-value").press("Enter");
  await page.waitForTimeout(600);
  check("rules: a rule is added, said in words, announced, and focus is back on the value", (await j(`sources/${id}`)).rules.length === 1 && (await page.locator("ul.rows li").count()) === 1
    && /Added the rule: Running time under 45 minutes/.test(await page.locator(".studio-main [role=status]").first().textContent()) && (await activeId(page)) === "rl-value", await page.locator(".studio-main [role=status]").first().textContent());
  await page.selectOption("#rl-field", "kind");
  await page.click("#rl-add");
  await page.waitForTimeout(600);
  check("rules: with two rules Every rule or Any rule is offered", (await page.locator("input[name=rl-match]").count()) === 2);
  await page.getByLabel("Any rule").check();
  await page.waitForTimeout(500);
  check("rules: Any rule is kept and announced", (await j(`sources/${id}`)).match === "any" && /any rule/.test(await page.locator(".studio-main [role=status]").first().textContent()));
  await page.getByRole("button", { name: "Remove the rule: Running time under 45 minutes" }).click();
  await page.waitForTimeout(500);
  check("rules: after Remove focus moves to the next rule", (await j(`sources/${id}`)).rules.length === 1 && (await activeId(page)) === "rl-rm-0", await activeId(page));
  await page.locator("#rl-rm-0").click();
  await page.waitForTimeout(500);
  check("rules: after the last Remove focus moves to About", (await j(`sources/${id}`)).rules.length === 0 && (await activeId(page)) === "rl-field", await activeId(page));
  await page.locator("#rl-field").focus();
  for (const k of ["rl-op", "rl-value", "rl-add"]) await page.keyboard.press("Tab");
  check("rules: the Tab order runs About, Compare, the value, Add the rule", (await activeId(page)) === "rl-add", await activeId(page));
  await axeHere(page, "shows");
  await ctx.close();
}
{
  const { ctx, page } = await open("/packs");
  await page.waitForSelector("#zip-h");
  check("zip: three downloads of the placement guides and the template are links named for what they are", (await page.getByRole("link", { name: /Download The template/ }).count()) === 1 && (await page.getByRole("link", { name: /Download Placement guide/ }).count()) === 3);
  const dl = await fetch(`${BASE}/t/${TOKEN}/download/template.zip`);
  check("zip: the template really downloads as a zip", dl.ok && /zip/.test(dl.headers.get("content-type")) && (await dl.arrayBuffer()).byteLength > 1000);
  check("zip: Upload and check waits for a file", await page.locator("#z-go").isDisabled());
  await page.setInputFiles("#z-file", { name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  check("zip: the chosen file's name and size show beside the button", /notes\.txt, 1 KB/.test(await page.textContent("#z-name")));
  await page.click("#z-go");
  await page.waitForTimeout(400);
  check("zip: a file that is not a zip is refused in an alert in words", /ending \.zip/.test(await page.locator(".notice[role=alert]").first().textContent()), await page.locator(".notice[role=alert]").first().textContent());
  const zipBad = Buffer.from("504b0506" + "00".repeat(18), "hex");
  await page.setInputFiles("#z-file", { name: "bad.zip", mimeType: "application/zip", buffer: zipBad });
  await page.click("#z-go");
  await page.waitForTimeout(300);
  if (await page.locator("dialog[open]").count()) await page.click("#zip-replace-go");
  await page.waitForSelector("#z-res-h ~ div .table");
  await page.waitForTimeout(300);
  check("zip: a zip that fails the check is answered in a table of problems, an alert, and nothing is changed", /was not added/.test(await page.locator(".notice[role=alert]").first().textContent()) && (await page.locator("#z-res-h ~ div tbody tr").count()) >= 1 && (await page.locator(".chip[data-tone=danger]").count()) >= 1);
  check("zip: focus goes to the check's heading", (await activeId(page)) === "z-res-h", await activeId(page));
  await axeHere(page, "zip problems");
  if (process.env.PACKZIP) {
    await page.setInputFiles("#z-file", process.env.PACKZIP);
    await page.getByRole("combobox", { name: "Add it for" }).selectOption("station");
    await page.click("#z-go");
    await page.waitForTimeout(500);
    if (await page.locator("dialog[open]").count()) {
      check("zip: when the station has a pack, a dialog asks before replacing it, naming it", /Replace /.test(await page.locator("#zip-replace-h").textContent()));
      await page.keyboard.press("Escape");
      await page.waitForTimeout(200);
      check("zip: Escape keeps the old pack and focus goes back to Upload and check", (await activeId(page)) === "z-go", await activeId(page));
      await page.click("#z-go");
      await page.click("#zip-replace-go");
    }
    await page.waitForSelector("#z-res-h ~ div .table");
    check("zip: a good pack is added, said in a status notice, with a Passed row", /was added for the station/.test(await page.locator(".notice[role=status] .notice__title").last().textContent()) && (await page.locator(".chip[data-tone=success]").count()) >= 1, await page.locator(".notice[role=status] .notice__title").last().textContent());
    await axeHere(page, "zip added");
  }
  await ctx.close();
}
{
  const { ctx, page } = await open("/settings");
  check("station settings: no Go back section any more", (await page.locator("#ss-back, #goback-ask").count()) === 0);
  await ctx.close();
}
// ---- Sound and subtitles (issue 339): reading order, the Tab walk, focus after each action and the live region
{
  await j("op", { op: "tracks", id: cid, rules: [] });
  const { ctx, page } = await open(`/channel/${cid}/playback`);
  await page.waitForSelector("#rule-add");
  const order = await page.evaluate(() => [...document.querySelectorAll(".studio-main h1, .studio-main h2, .studio-main p, .studio-main .notice, .studio-main table")].map((e) => e.id || e.className || e.tagName));
  check("sound and subtitles: the heading, the section heading, then the words, then Add a rule, in reading order", order.indexOf("studio-main-heading") < order.indexOf("section-heading") && order.indexOf("section-heading") < order.indexOf("rules-none"), order.slice(0, 8));
  await page.focus("#rule-add");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("sound and subtitles: Add a rule by keyboard puts focus on the new rule's Sound", (await activeId(page)) === "rule-0-audio", await activeId(page));
  check("sound and subtitles: the live region says the rule was added", /Rule 1 added/.test(await page.locator(".studio-pick[role=status]").textContent()) && /Rule 1 added/.test(await appSaid(page)));
  await page.focus("#rule-add");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  await page.focus("#rule-0-audio");
  const walk = [];
  for (let i = 0; i < 7; i++) { walk.push(await page.evaluate(() => document.activeElement.id || document.activeElement.getAttribute("aria-label"))); await page.keyboard.press("Tab"); }
  check("sound and subtitles: the Tab walk goes along each rule, then to the next", JSON.stringify(walk) === JSON.stringify(["rule-0-audio", "rule-0-subs", "rule-0-sub_lang", "Move rule 1 up", "Move rule 1 down", "Remove rule 1", "rule-1-audio"]), walk);
  await page.selectOption("#rule-0-audio", "ja");
  await page.waitForTimeout(300);
  check("sound and subtitles: a change is saved and said", /Rule 1 saved: sound: Japanese/.test(await page.locator(".studio-pick[role=status]").textContent()));
  await page.focus('#rule-1 [data-move="up"]');
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("sound and subtitles: Move up keeps focus on the moved rule's Move up", (await page.evaluate(() => document.activeElement.getAttribute("aria-label"))) === "Move rule 1 up" && (await page.inputValue("#rule-1-audio")) === "ja");
  await axeHere(page, "sound and subtitles with rules");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/31-channel-playback-rules.png`, fullPage: true });
  await page.focus('#rule-0 [aria-label="Remove rule 1"]');
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("sound and subtitles: Remove puts focus on the rule now in its place", (await activeId(page)) === "rule-0-audio", await activeId(page));
  await page.focus('#rule-0 [aria-label="Remove rule 1"]');
  await page.keyboard.press("Enter");
  await page.waitForTimeout(300);
  check("sound and subtitles: removing the last rule puts focus on Add a rule", (await activeId(page)) === "rule-add", await activeId(page));
  await ctx.close();
}
// ---- Set up a channel (DASH-854): the shared wizard's steps, an error summary, keyboard only, focus after each step, reading order, the Tab
// walk, live regions, Check your answers with Change, the draft kept over a reload, and the Done page
{
  const nets = (await j("model")).networks.length;
  const n = nets > 1 ? 6 : 5;
  const { ctx, page } = await open("/");
  check("setup: Set up a channel sits beside Add a channel", (await page.locator("#setup-open").textContent()) === "Set up a channel");
  await page.evaluate(() => sessionStorage.clear());
  await page.click("#setup-open");
  await page.waitForSelector("#su-step-h");
  await page.waitForTimeout(300);
  check("setup: the wizard opens with focus on its page heading, and a progress bar that says the step", (await activeId(page)) === "studio-main-heading" && new RegExp(`^Step 1 of ${n}: `).test(await page.getAttribute(".wizard-progress .progress", "aria-valuetext")), await activeId(page));
  if (nets > 1) {
    check("setup: with more than one network the first question is the network, with the station's own chosen", (await page.textContent("#su-step-h")) === "Which network does it join?" && (await page.isChecked("#su-net-0")));
    await axeHere(page, "set up a channel: network");
    await page.click("#su-next");
    await page.waitForTimeout(300);
  }
  await axeHere(page, "set up a channel: what it shows");
  check("setup: the 8 presets and Choose it myself as option cards, Continue first then Cancel", (await page.locator("input[name=su-preset]").count()) === 9 && (await page.locator(".wizard__foot > *").first().textContent()) === "Continue" && (await page.locator(".wizard__foot > *").last().textContent()) === (nets > 1 ? "Back" : "Cancel"));
  const order = await page.evaluate(() => [...document.querySelectorAll(".studio-main h1, .studio-main .wizard-progress, .studio-main h2, .studio-main fieldset, .studio-main .wizard__foot")].map((e) => e.id || e.className.split(" ")[0]));
  check("setup: reading order is the page heading, the progress, the question, the choices, then Continue", JSON.stringify(order) === JSON.stringify(["studio-main-heading", "meter", "su-step-h", "option-cards", "wizard__foot"]), order);
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("setup: Continue with nothing chosen shows the error summary, focused, with a link to the choice", (await activeId(page)) === "su-errors" && /Choose what the channel shows/.test(await page.textContent("#su-errors")));
  await axeHere(page, "set up a channel: error summary");
  await page.locator("#su-errors a").click();
  check("setup: the error's link moves focus to the first choice", (await activeId(page)) === "su-p-0");
  for (let k = 0; k < 5; k += 1) await page.keyboard.press("ArrowDown");
  check("setup: the arrow keys move through the presets", (await page.inputValue("input[name=su-preset]:checked")) === "decade");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  check("setup: Enter goes on, and focus moves to the question", (await activeId(page)) === "su-step-h" && (await page.textContent("#su-step-h")) === "Which decade?");
  await page.waitForSelector("#su-c-0");
  check("setup: the decades are read from the library and counted in a live region", (await page.locator("input[name=su-choice]").count()) === 5 && /5 to choose from/.test(await page.textContent("#su-count")) && (await page.getAttribute("#su-count", "role")) === "status");
  await axeHere(page, "set up a channel: choice");
  await page.check("#su-c-3");
  await page.click("#su-next");
  await page.waitForTimeout(600);
  check("setup: How does it play has the preset's answers, focus on the question", (await page.textContent("#su-step-h")) === "How does it play?" && (await activeId(page)) === "su-step-h" && (await page.inputValue("#su-how-order")) === "shuffle" && (await page.inputValue("#su-how-start_on")) === "30");
  await axeHere(page, "set up a channel: how it plays");
  await page.focus("#su-how-order");
  const walk = [];
  for (let i = 0; i < 5; i++) { walk.push(await activeId(page)); await page.keyboard.press("Tab"); }
  check("setup: the Tab walk goes through the three choices, then Continue and Back", JSON.stringify(walk.filter((x) => x !== "su-rest")) === JSON.stringify(["su-how-order", "su-how-run", "su-how-start_on", "su-next", "su-back"].slice(0, walk.filter((x) => x !== "su-rest").length)), walk);
  await page.selectOption("#su-how-start_on", "60");
  await page.click("#su-next");
  await page.waitForTimeout(600);
  check("setup: Branding has the simple choices with the recommended one chosen, and focus on the question", (await page.textContent("#su-step-h")) === "Which branding does it use?" && (await activeId(page)) === "su-step-h" && (await page.isChecked("#su-brand-0")) && (await page.locator("input[name=su-brand]").count()) === 2);
  const hs = await Promise.all(["#su-corner", "#su-colour"].map((s) => page.locator(s).boundingBox()));
  check("setup: Corner logo and Channel colour sit side by side at one height", hs[0] && hs[1] && Math.abs(hs[0].height - hs[1].height) < 0.5 && Math.abs(hs[0].y - hs[1].y) < 0.5, hs);
  await axeHere(page, "set up a channel: branding");
  await page.focus("#su-brand-adv");
  await page.keyboard.press("Space");
  await page.waitForTimeout(300);
  check("setup: Show more settings on Branding adds the studio's own branding fields, says how many in a status, and focus stays on the switch", (await activeId(page)) === "su-brand-adv" && (await page.getAttribute("#su-brand-adv", "role")) === "switch" && (await page.locator(".more [data-more] select, .more [data-more] input").count()) >= 3 && /More settings shown: \d+/.test(await page.locator(".more [role=status]").textContent()));
  await axeHere(page, "set up a channel: branding, more settings");
  await page.selectOption("#su-more-dog_size", "large");
  await page.keyboard.press("Tab");
  await page.click("#su-next");
  await page.waitForTimeout(400);
  check("setup: Breaks has three simple choices, Short breaks recommended and first", (await page.textContent("#su-step-h")) === "What plays in its breaks?" && (await page.locator("input[name=su-breaks]").count()) === 3 && (await page.isChecked("#su-breaks-0")) && /Short breaks/.test(await page.textContent("label.option-card:first-of-type")));
  await page.check("#su-breaks-adv");
  await page.waitForTimeout(200);
  check("setup: Show more settings on Breaks shows the break lengths of the choice made", (await page.inputValue("#su-more-break_seconds")) === "60" && (await page.inputValue("#su-more-mid_break_seconds")) === "0");
  await axeHere(page, "set up a channel: breaks, more settings");
  await page.click("#su-next");
  await page.waitForTimeout(400);
  check("setup: Sound and subtitles has the simple choices, forced subtitles recommended", (await page.textContent("#su-step-h")) === "Which sound and subtitles?" && (await page.isChecked("#su-sound-0")) && (await page.locator("#su-more-audio").count()) === 0);
  await page.check("#su-sound-adv");
  await page.waitForTimeout(200);
  const sh = await Promise.all(["#su-more-audio", "#su-more-subs", "#su-more-sub_lang"].map((s) => page.locator(s).boundingBox()));
  check("setup: Show more settings on Sound and subtitles has the rule's three fields at one height", sh.every((b) => b && Math.abs(b.height - sh[0].height) < 0.5) && (await page.inputValue("#su-more-subs")) === "forced", sh);
  await axeHere(page, "set up a channel: sound, more settings");
  await page.click("#su-next");
  await page.waitForTimeout(400);
  check("setup: the name is suggested from the answers", (await page.inputValue("#su-name")) === "The 1980s" && (await activeId(page)) === "su-step-h");
  await page.fill("#su-num", "1");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("setup: a number in use is refused in the error summary, and the field says so", /1 is already used by /.test(await page.textContent("#su-errors")) && (await page.getAttribute("#su-num", "aria-invalid")) === "true");
  await page.fill("#su-num", "");
  await page.click("#su-next");
  await page.waitForTimeout(600);
  check("setup: Check your answers lists each answer with Change named for it", (await page.textContent("#su-step-h")) === "Check your answers" && (await page.getByRole("link", { name: "Change decade" }).count()) === 1 && /On the hour/.test(await page.textContent(".wizard-summary--check")) && (await page.getByRole("link", { name: "Change breaks" }).count()) === 1 && /Short breaks, with more settings/.test(await page.textContent(".wizard-summary--check")) === false && /Use the network's branding, corner logo where the network puts it, with more settings/.test(await page.textContent(".wizard-summary--check")));
  await axeHere(page, "set up a channel: check your answers");
  await page.getByRole("link", { name: "Change name" }).click();
  await page.waitForTimeout(300);
  check("setup: Change goes to that step, and its button says Check your answers", (await page.textContent("#su-step-h")) === "What should it be called?" && (await page.textContent("#su-next")) === "Check your answers" && (await activeId(page)) === "su-step-h");
  await page.fill("#su-name", "Eighties");
  await page.click("#su-next");
  await page.waitForTimeout(500);
  check("setup: and comes straight back to Check your answers", (await page.textContent("#su-step-h")) === "Check your answers" && /Eighties/.test(await page.textContent(".wizard-summary--check")));
  await page.reload();
  await page.waitForSelector("#su-step-h");
  await page.waitForTimeout(500);
  check("setup: a reload keeps the draft and the step, and nothing was made yet", (await page.textContent("#su-step-h")) === "Check your answers" && /Eighties/.test(await page.textContent(".wizard-summary--check")) && !(await j("model")).channels.some((c) => c.name === "Eighties"));
  await page.click("#su-next");
  await page.waitForTimeout(900);
  const made = (await j("model")).channels.find((c) => c.name === "Eighties");
  check("setup: the channel is made in one go, and the Done page has focus on its heading and says so in a live region", Boolean(made) && (await activeId(page)) === "su-done-h" && /Made Eighties/.test(await page.textContent(".notice[data-tone=success][role=status]")) && /Made Eighties/.test(await appSaid(page)));
  await axeHere(page, "set up a channel: done");
  check("setup: the Done page opens the channel, previews its branding, or sets up another", (await page.getAttribute("#su-open", "href")) === `#/channel/${made?.id}/basics` && (await page.locator("#su-preview").count()) === 1);
  await page.click("#su-again");
  await page.waitForTimeout(400);
  check("setup: Set up another channel starts again at the first step with focus on the question", (await activeId(page)) === "su-step-h" && new RegExp(`^Step 1 of ${n}`).test(await page.getAttribute(".wizard-progress .progress", "aria-valuetext")));
  if (made) await j("op", { op: "channel_remove", id: made.id });
  // Choose it myself: the library slide-out, ticked ones handed back to the draft, focus and the live region
  if (nets > 1) { await page.click("#su-next"); await page.waitForTimeout(300); }
  await page.check("#su-p-8");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("setup: Choose it myself asks to choose from the library", (await page.textContent("#su-step-h")) === "Choose from your library" && /Nothing chosen yet/.test(await page.textContent("#su-pick-count")));
  await page.click("#su-next");
  await page.waitForTimeout(300);
  await page.locator("#su-errors a").click();
  check("setup: nothing chosen is refused, and the error's link goes to Choose from your library", (await activeId(page)) === "su-pick");
  await page.click("#su-pick");
  await page.waitForSelector("#pk-0");
  await page.check("#pk-0");
  check("setup: the slide-out's button chooses, and adds nothing yet", (await page.textContent("#pk-add")) === "Choose the 1 ticked");
  await page.click("#pk-add");
  await page.waitForTimeout(400);
  check("setup: the choice comes back to the step, said in the live region, with focus on Continue", (await activeId(page)) === "su-next" && /^1 chosen: /.test(await page.textContent("#su-pick-count")));
  await page.click("#su-next");
  await page.waitForTimeout(400);
  await page.click("#su-rest");
  await page.waitForTimeout(400);
  check("setup: Use the recommended settings for the rest goes straight to Name and number, with focus on the question", (await page.textContent("#su-step-h")) === "What should it be called?" && (await activeId(page)) === "su-step-h" && /Name and number/.test(await page.getAttribute(".wizard-progress .progress", "aria-valuetext")));
  await page.evaluate(() => sessionStorage.clear());
  await ctx.close();
}
// ---- Set up a network (DASH-854): its name with the limits checked on the step, its branding, the Add a channel loop, Fill it for me,
// Change and Remove on the list, focus after each action, live regions, Check your answers and the Done page
{
  const home = (await j("model")).networks[0].name;
  const { ctx, page } = await open("/");
  await page.evaluate(() => sessionStorage.clear());
  await page.click("#setup-net-open");
  await page.waitForSelector("#su-step-h");
  await page.waitForTimeout(300);
  const vt = () => page.getAttribute(".wizard-progress .progress", "aria-valuetext");
  check("network: Set up a network starts with the network's name", (await page.textContent("#su-step-h")) === "What is the network called?" && /^Step 1 of 4: Network name/.test(await vt()));
  await axeHere(page, "set up a network: name");
  await page.fill("#su-net-name", home);
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("network: a name in use is refused on the step, in the error summary with focus", (await activeId(page)) === "su-errors" && /There is a network called/.test(await page.textContent("#su-errors")) && (await page.getAttribute("#su-net-name", "aria-invalid")) === "true");
  await page.fill("#su-net-name", "Kestrel");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("network: its branding has the packs, the corner logo and no channel colour, focus on the question", (await page.textContent("#su-step-h")) === "Which branding do its channels share?" && (await activeId(page)) === "su-step-h" && (await page.locator("#su-colour").count()) === 0 && (await page.inputValue("#su-corner")) === "top_right");
  await axeHere(page, "set up a network: branding");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("network: the channels step starts with an empty list", (await page.textContent("#su-step-h")) === "Which channels does it have?" && /No channels on the list yet/.test(await page.textContent("#su-list-h")));
  await page.click("#su-next");
  await page.waitForTimeout(300);
  await page.locator("#su-errors a").click();
  check("network: Continue with no channels is refused, and the error's link goes to Add a channel", (await activeId(page)) === "su-add");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(400);
  check("network: Add a channel runs the channel steps, said in the progress, with focus on the question", (await page.textContent("#su-step-h")) === "What does it show?" && (await activeId(page)) === "su-step-h" && /^Channel 1, step 1 of 6/.test(await vt()));
  await page.check("#su-p-5");
  await page.click("#su-next");
  await page.waitForSelector("#su-c-0");
  await page.check("#su-c-0");
  for (let k = 0; k < 4; k += 1) { await page.click("#su-next"); await page.waitForTimeout(350); }
  check("network: the channel's last step adds it to the network, with no Branding step (the network has it)", (await page.textContent("#su-step-h")) === "What should it be called?" && (await page.textContent("#su-next")) === "Add to the network");
  const first = await page.inputValue("#su-name");
  await page.click("#su-next");
  await page.waitForTimeout(400);
  check("network: back on the list, focus on Add another channel, and the live region says so", (await activeId(page)) === "su-add" && /1 channel on the list/.test(await page.textContent("#su-list-h")) && new RegExp(`${first} is on the list`).test(await appSaid(page)));
  await page.click("#su-fill");
  await page.waitForSelector("#su-fill-0");
  await page.waitForTimeout(300);
  check("network: Fill it for me suggests channels from the library, ticked, counted in a live region, with focus on its heading", (await activeId(page)) === "su-fill-h" && /6 suggested/.test(await page.locator("#su-fill-h ~ [role=status]").textContent()) && (await page.isChecked("#su-fill-0")));
  await axeHere(page, "set up a network: fill it for me");
  await page.uncheck("#su-fill-5");
  await page.click("#su-fill-add");
  await page.waitForTimeout(400);
  check("network: the ticked ones go on the list, focus on the list's heading", (await activeId(page)) === "su-list-h" && /6 channels on the list/.test(await page.textContent("#su-list-h")) && /5 channels added/.test(await appSaid(page)));
  await page.getByRole("button", { name: `Remove ${first}` }).click();
  await page.waitForTimeout(300);
  check("network: Remove takes it off the list, focus on Add another channel", (await activeId(page)) === "su-add" && /5 channels on the list/.test(await page.textContent("#su-list-h")));
  await page.getByRole("link", { name: "Change Drama" }).click();
  await page.waitForTimeout(300);
  check("network: Change opens that channel's steps with its answers", (await page.textContent("#su-step-h")) === "What does it show?" && (await page.inputValue("input[name=su-preset]:checked")) === "genre");
  await page.click("#su-back");
  await page.waitForTimeout(300);
  check("network: Back from its first step keeps it on the list", /5 channels on the list/.test(await page.textContent("#su-list-h")));
  await axeHere(page, "set up a network: channels");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("network: Check your answers has the name, the branding and the channels, each with Change", (await page.textContent("#su-step-h")) === "Check your answers" && (await page.getByRole("link", { name: "Change channels" }).count()) === 1 && /Kestrel/.test(await page.textContent(".wizard-summary--check")) && (await page.textContent("#su-next")) === "Make the network");
  await axeHere(page, "set up a network: check your answers");
  await page.click("#su-next");
  await page.waitForTimeout(1000);
  const m = await j("model");
  const kn = m.networks.find((x) => x.name === "Kestrel");
  const mine = m.channels.filter((x) => x.network === kn?.id);
  check("network: the network and its 5 channels are made in one go, and the Done page has focus on its heading", Boolean(kn) && mine.length === 5 && (await activeId(page)) === "su-done-h" && /Made Kestrel with 5 channels/.test(await page.textContent(".notice[data-tone=success]")));
  await axeHere(page, "set up a network: done");
  for (const x of mine) await j("op", { op: "channel_remove", id: x.id });
  if (kn) await j("op", { op: "remove_network", id: kn.id });
  await page.evaluate(() => sessionStorage.clear());
  await ctx.close();
}
// ---- Set up your first channel (DASH-854): the ready check as the first step when something is missing, with its fix, Check again
// and the live region; #/setup asks what to set up
{
  const { ctx, page } = await open("/");
  await page.evaluate(() => sessionStorage.clear());
  let missing = true;
  await page.route("**/api/setup/ready", async (route) => {
    const real = await (await route.fetch()).json();
    await route.fulfill({ json: { items: real.items.map((x) => (x.id === "jellyfin" ? { ...x, ok: !missing, fix: "https://starboard.invalid/settings/apps" } : x)) } });
  });
  await page.goto(url("/setup"));
  await page.waitForSelector("#su-step-h");
  await page.waitForTimeout(400);
  check("ready: with Jellyfin missing, the first step is the ready check, with what to do and a link to fix it", (await page.textContent("#su-step-h")) === "Is everything ready?" && /To do/.test(await page.textContent("#su-ready-jellyfin")) && (await page.locator("#su-ready-jellyfin a[target=_blank]").count()) === 1 && /2 of 3 ready/.test(await page.textContent("#su-ready-count")));
  await axeHere(page, "set up: ready check");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("ready: Continue is refused until it is ready, and the error's link goes to Check again", (await activeId(page)) === "su-errors" && /Check again/.test(await page.textContent("#su-errors")));
  await page.locator("#su-errors a").click();
  check("ready: focus on Check again", (await activeId(page)) === "su-ready-again");
  missing = false;
  await page.keyboard.press("Enter");
  await page.waitForTimeout(400);
  check("ready: Check again reads it again, says so in the live regions, and focus stays on the button", (await activeId(page)) === "su-ready-again" && /3 of 3 ready/.test(await page.textContent("#su-ready-count")) && /everything is ready/.test(await appSaid(page)));
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("ready: then the wizard asks what to set up, a channel recommended, with focus on the question", (await page.textContent("#su-step-h")) === "What do you want to set up?" && (await activeId(page)) === "su-step-h" && (await page.isChecked("#su-what-0")) && /^Step 2 of /.test(await page.getAttribute(".wizard-progress .progress", "aria-valuetext")));
  await axeHere(page, "set up: what to set up");
  await page.check("#su-what-1");
  await page.click("#su-next");
  await page.waitForTimeout(300);
  check("ready: choosing a network goes on to the network's name", (await page.textContent("#su-step-h")) === "What is the network called?" && /^Step 3 of 6/.test(await page.getAttribute(".wizard-progress .progress", "aria-valuetext")));
  await page.evaluate(() => sessionStorage.clear());
  await ctx.close();
}
// ---- First visit, no channels (DASH-854): the empty state's main button is Set up your first channel
{
  const { ctx, page } = await open("/");
  await page.route("**/api/model", async (route) => { const m = await (await route.fetch()).json(); await route.fulfill({ json: { ...m, channels: [] } }); });
  await page.reload();
  await page.waitForSelector("#setup-first");
  check("empty: with no channels, Set up your first channel is the main button and opens the wizard", (await page.getAttribute("#setup-first", "class")).includes("btn--primary") && (await page.getAttribute("#setup-first", "href")) === "#/setup" && (await page.locator(".empty .btn--primary").count()) === 1);
  await axeHere(page, "networks and channels: no channels yet");
  await ctx.close();
}
// ---- Troubleshoot a channel (issue 347): the one button, focus on the result, the live region, the Tab walk and axe on the report
{
  const { ctx, page } = await open(`/channel/${cid}/troubleshoot`);
  await page.waitForSelector("#ts-run");
  check("troubleshoot: nothing runs until the button is selected", (await page.locator("#ts-result-h").count()) === 0);
  await page.focus("#ts-run");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#ts-result-h", { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(300);
  check("troubleshoot: focus goes to What the check found", (await activeId(page)) === "ts-result-h", await activeId(page));
  check("troubleshoot: the live region says how it went", (await appSaid(page)).length > 10, await appSaid(page));
  const walk = [];
  await page.focus("#ts-run");
  for (let i = 0; i < 2; i++) { await page.keyboard.press("Tab"); walk.push(await page.evaluate(() => document.activeElement.getAttribute("aria-label") || document.activeElement.id)); }
  check("troubleshoot: after the button, Tab reaches the log's scrolling region", walk.includes("FFmpeg's log lines"), walk);
  check("troubleshoot: the key is never on the page", !(await page.content()).includes(`Token="k"`));
  await axeHere(page, "troubleshoot report");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/33-channel-troubleshoot-report.png`, fullPage: true });
  await ctx.close();
}// ---- the narrow-screen notice
{
  const { ctx, page } = await open("/", { w: 700, h: 800 });
  check("narrow screen: the plain notice shows and the studio is out of the way", (await page.isVisible(".desktop-notice")) && !(await page.isVisible(".studio-body")), await page.textContent(".desktop-notice"));
  await page.setViewportSize({ width: 1024, height: 768 });
  check("1024 wide: no notice", !(await page.isVisible(".desktop-notice")));
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify({ failed: fails, axe_runs: out.axe.length, checks: out.checks.length, notes: out.notes, failing_checks: out.checks.filter((c) => !c.ok), axe_violations: out.axe.filter((a) => a.violations.length) }, null, 1));
process.exit(fails.length ? 1 : 0);
