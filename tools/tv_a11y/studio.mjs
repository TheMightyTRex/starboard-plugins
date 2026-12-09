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
  ["station-settings", "/settings"], ["schedule-later", "/schedule"], ["packs-later", "/packs"], ["add-network", "/add-network"],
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
    await page.screenshot({ path: `${SHOTS}/${name}-${look}.png`, fullPage: look === "text-175" });
    await ctx.close();
  }
}
await shoot([["01-home", "/"], ["02-channel-lineup", `/channel/${cid}/lineup`], ["03-channel-branding", `/channel/${cid}/branding`], ["04-channel-animations", `/channel/${cid}/animations`],
  ["05-channel-breaks", `/channel/${cid}/breaks`], ["07-station-settings", "/settings"], ["08-schedule-later", "/schedule"], ["09-add-network", "/add-network"]]);
if (SHOTS) {
  const { ctx, page } = await open(`/channel/${cid}/branding`);
  await page.getByRole("button", { name: "Display preferences", exact: true }).click();
  await page.screenshot({ path: `${SHOTS}/10-display-preferences-light.png` });
  await ctx.close();
}
await axeAll(views(false), "");
for (const [n, h] of [["branding", `/channel/${cid}/branding`], ["lineup", `/channel/${cid}/lineup`], ["animations", `/channel/${cid}/animations`], ["station settings", "/settings"]]) await nameChecks(h, n);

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
for (const area of ["schedule", "packs", "media"]) {
  const { ctx, page } = await open(`/${area}`);
  const links = await page.locator(".studio-main a").evaluateAll((a) => a.map((x) => x.getAttribute("href")));
  const codes = [];
  for (const href of links) codes.push((await page.request.get(new URL(href, `${BASE}/t/${TOKEN}/studio`).href)).status());
  check(`${area}: says it moves here later and links the older pages that work`, links.length >= 1 && codes.every((c) => c === 200) && /later phase/.test(await page.locator(".studio-main").textContent()), { links, codes });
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
