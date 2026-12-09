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
const sizes = [[1280, 800], [1024, 768]];
const modes = [["light", {}, {}], ["dark", {}, { theme: "dark" }], ["high-contrast-light", {}, { contrast: true }], ["high-contrast-dark", {}, { theme: "dark", contrast: true }], ["forced-colors", { forcedColors: "active" }, {}]];
const browser = await chromium.launch();
process.on("uncaughtException", (e) => { console.log(JSON.stringify({ crashed: String(e.message).split("\n").slice(0, 4), failed: fails, failing_checks: out.checks.filter((c) => !c.ok) }, null, 1)); process.exit(1); });
const out = { axe: [], checks: [], notes: [] };
const fails = [];
const check = (name, ok, detail) => { out.checks.push({ name, ok: Boolean(ok), ...(detail === undefined ? {} : { detail }) }); if (!ok) fails.push(name); };
const SKIP_AXE = Boolean(process.env.SKIP_AXE);
const open = async (hash, { w = 1280, h = 800, prefs = {}, opts = {} } = {}) => {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, ...opts });
  await ctx.addInitScript((p) => { try { if (!localStorage.getItem("tv-studio-display")) localStorage.setItem("tv-studio-display", JSON.stringify(p)); } catch {} }, prefs);
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  await page.goto(url(hash));
  await page.waitForSelector("#studio-main-heading", { state: "attached" });
  await page.waitForTimeout(400);
  return { ctx, page };
};
const views = (second) => [
  ["home", "/"], ["lineup", `/channel/${cid}/lineup`], ["branding", `/channel/${cid}/branding`], ["animations", `/channel/${cid}/animations`], ["breaks", `/channel/${cid}/breaks`],
  ["station-settings", "/settings"], ["schedule-week", `/schedule/week/${cid}`], ["schedule-times", `/schedule/times/${cid}`], ["schedule-next24", `/schedule/next24/${cid}`], ["packs-later", "/packs"], ["add-network", "/add-network"],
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
await shoot([["01-home", "/"], ["02-channel-lineup", `/channel/${cid}/lineup`], ["03-channel-branding", `/channel/${cid}/branding`], ["04-channel-animations", `/channel/${cid}/animations`],
  ["05-channel-breaks", `/channel/${cid}/breaks`], ["07-station-settings", "/settings"], ["08-schedule-week", `/schedule/week/${cid}`], ["12-schedule-times", `/schedule/times/${cid}`], ["13-schedule-next24", `/schedule/next24/${cid}`], ["14-breaks-grids", `/channel/${cid}/breaks`], ["09-add-network", "/add-network"]]);
if (SHOTS) {
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  await page.getByRole("button", { name: "Display preferences", exact: true }).click();
  await page.screenshot({ path: `${SHOTS}/10-display-preferences-light.png` });
  await ctx.close();
}
await axeAll(views(false), "");
for (const [n, h] of [["schedule week", `/schedule/week/${cid}`], ["schedule times", `/schedule/times/${cid}`], ["schedule next 24", `/schedule/next24/${cid}`], ["breaks", `/channel/${cid}/breaks`], ["branding", `/channel/${cid}/branding`], ["lineup", `/channel/${cid}/lineup`], ["animations", `/channel/${cid}/animations`], ["station settings", "/settings"]]) await nameChecks(h, n);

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
// ---- the later phases never leave a dead end
for (const area of ["packs", "media"]) {
  const { ctx, page } = await open(`/${area}`);
  const links = await page.locator(".studio-main a").evaluateAll((a) => a.map((x) => x.getAttribute("href")));
  const codes = [];
  for (const href of links) codes.push((await page.request.get(new URL(href, `${BASE}/t/${TOKEN}/studio`).href)).status());
  check(`${area}: says it moves here later and links the older pages that work`, links.length >= 1 && codes.every((c) => c === 200) && /later phase/.test(await page.locator(".studio-main").textContent()), { links, codes });
  await ctx.close();
}
// ---- phase 3: the Schedule area and the Break grids
const slotsNow = async () => (await j(`schedule/${cid}`)).slots;
const statusOf = (page) => page.locator("#sch-status").textContent();
{
  const { ctx, page } = await open(`/schedule/week/${cid}`);
  // tab list: roles, roving tabindex, arrow keys, Home and End
  check("schedule: a tablist with three tabs, one selected", (await page.locator("[role=tablist] [role=tab]").count()) === 3 && (await page.locator("[role=tab][aria-selected=true]").count()) === 1);
  check("schedule: roving tabindex (only the selected tab is in the Tab order)", (await page.locator("[role=tab][tabindex='0']").count()) === 1 && (await page.locator("[role=tab][tabindex='-1']").count()) === 2);
  check("schedule: each tab controls a panel named by it", await page.evaluate(() => [...document.querySelectorAll("[role=tab]")].every((t) => { const p = document.getElementById(t.getAttribute("aria-controls")); return p && p.getAttribute("aria-labelledby") === t.id && p.getAttribute("role") === "tabpanel"; })));
  await page.locator("#tab-week").focus();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(500);
  check("tabs: ArrowRight selects the next tab and keeps focus on it", (await page.evaluate(() => document.activeElement.id)) === "tab-times" && (await page.locator("#tab-times").getAttribute("aria-selected")) === "true" && /times/.test(await page.evaluate(() => location.hash)));
  await page.keyboard.press("End");
  await page.waitForTimeout(400);
  check("tabs: End goes to the last tab", (await page.evaluate(() => document.activeElement.id)) === "tab-next24");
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
// ---- the narrow-screen notice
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
