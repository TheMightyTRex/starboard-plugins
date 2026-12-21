// Takes the TV channel studio's help pictures (help/images/tv-station/<topic>-<n>.png) from the made-up example server
// (tools/tv_a11y/serve.py), marked up with Starboard's annotate.js: a red outline round each control (at most three), a curved arrow
// and a step badge whose number is the step in the topic. Run by tools/tv_help_pictures/shoot.sh. ONLY="media-library,break-grids-4" takes just those topics or pictures.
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

// ---- The new screens since 1.0.1 (1.1.0). These change the example server too, so they come last.
const cids = (await j("model")).channels.map((c) => c.id);
const nonConv = await (async () => { for (const id of cids) { const g = await j(`playback/${id}`); if (!g.converts) return id; } return ""; })();
// Sound and subtitles: the two rules from the help page's example, added once.
const twoRules = async (p) => {
  if (await p.locator("#rule-1-audio").count()) return;
  for (let i = 0; i < 2; i++) { await R(p, "button", "Add a rule").click(); await p.waitForTimeout(400); }
  await p.selectOption("#rule-0-audio", "ja"); await p.waitForTimeout(300);
  await p.selectOption("#rule-0-subs", "any"); await p.waitForTimeout(300);
  await p.selectOption("#rule-0-sub_lang", "en"); await p.waitForTimeout(300);
  await p.selectOption("#rule-1-subs", "none"); await p.waitForTimeout(500);
  await p.evaluate(() => document.activeElement?.blur());
};
S("sound-and-subtitles-1.png", `${ch}/playback`, { prep: async (p) => { await twoRules(p); await p.reload(); await p.waitForSelector("#rule-0-audio"); await p.waitForTimeout(500); }, steps: [3, 4, 5], marks: [{ t: (p) => p.locator("#rule-0-audio"), step: 3, side: "bottom" }, { t: (p) => p.locator("#rule-0-subs"), step: 4, side: "bottom" }, { t: (p) => p.locator("#rule-0-sub_lang"), step: 5, side: "bottom" }] });
S("sound-and-subtitles-2.png", `${ch}/playback`, { marks: [{ t: (p) => R(p, "button", "Add a rule") }, { t: (p) => p.locator("#rule-1 td").last(), side: "left" }] });
// A channel that copies its programmes as they are: the made-up channels all draw a corner logo, so Late night is shown as one that draws nothing.
const copying = nonConv || cids[2];
S("sound-and-subtitles-3.png", `/channel/${copying}/playback`, { prep: async (p) => { if (!nonConv) { await p.route(`**/api/playback/${copying}`, async (route) => { const real = await (await route.fetch()).json(); await route.fulfill({ json: { ...real, converts: false } }); }); await p.reload(); await p.waitForSelector("#rule-add"); await p.waitForTimeout(500); } }, marks: [{ t: (p) => p.locator(".notice").filter({ hasText: "Subtitles do not show on this channel yet" }) }] });
// Troubleshoot: before and after Run the channel once. The run is real: FFmpeg on the made-up server, against a made-up Jellyfin.
const runOnce = async (p) => { await R(p, "button", "Run the channel once").click(); await p.waitForSelector("#ts-result-h", { timeout: 40000 }); await p.waitForTimeout(500); };
S("troubleshoot-a-channel-1.png", `${ch}/troubleshoot`, { steps: [2], marks: [{ t: (p) => R(p, "button", "Run the channel once"), step: 2 }] });
S("troubleshoot-a-channel-2.png", `${ch}/troubleshoot`, { h: 1100, prep: async (p) => { await runOnce(p); await p.locator("#ts-log-h").scrollIntoViewIfNeeded(); }, marks: [{ t: (p) => p.locator("#ts-result-h + .notice") }, { t: (p) => p.locator(".log-view__count"), side: "bottom" }] });
S("hdr-to-normal-colour-2.png", `${ch}/troubleshoot`, { h: 1100, prep: async (p) => { await runOnce(p); await p.locator("#ts-settings-h").scrollIntoViewIfNeeded(); }, marks: [{ t: (p) => p.locator(".studio-kept > div").filter({ hasText: /^HDR/ }) }, { t: (p) => p.locator(".studio-kept > div").filter({ hasText: /^Converting/ }) }] });
S("even-loudness-1.png", `${ch}/troubleshoot`, { h: 1400,
  prep: async (p) => { await runOnce(p); await p.locator("summary", { hasText: "The command FFmpeg ran" }).click(); await p.waitForTimeout(300);
    await p.locator("pre.code-block code").evaluate((c) => { const t = c.textContent; const m = t.match(/loudnorm=[^,\s]*/); if (!m) return; c.innerHTML = ""; c.append(t.slice(0, m.index)); const s = document.createElement("span"); s.id = "shot-loudnorm"; s.textContent = m[0]; c.append(s, t.slice(m.index + m[0].length)); for (const e of [c, c.parentElement]) { e.style.whiteSpace = "pre-wrap"; e.style.overflowWrap = "anywhere"; } }); await p.locator("#shot-loudnorm").evaluate((e) => e.scrollIntoView({ block: "center" })); },
  steps: [1], marks: [{ t: (p) => p.locator("pre.code-block").first(), step: 1 }] });
S("even-loudness-2.png", `${ch}/troubleshoot`, { h: 1100, prep: async (p) => { await runOnce(p); }, steps: [2], marks: [{ t: (p) => p.locator(".studio-kept > div").filter({ hasText: /^Converting/ }), step: 2 }] });
S("even-loudness-3.png", `${ch}/troubleshoot`, { steps: [1], marks: [{ t: (p) => R(p, "button", "Run the channel once"), step: 1 }] });
// HDR before and after: two frames of a made-up test pattern (tools/tv_help_pictures/hdr_frames.py), as it is and through the plug-in's tone map.
S("hdr-to-normal-colour-1.png", "/", { h: 520,
  prep: async (p) => {
    const img = (f) => `data:image/png;base64,${readFileSync(`/work/hdr/${f}`).toString("base64")}`;
    await p.goto("about:blank");  // away from the studio, whose content rules would stop the page's own styles
    await p.setContent(`<!doctype html><html lang="en"><head><style>body{margin:0;padding:32px;font:16px/1.4 system-ui,sans-serif;background:#fff;color:#1a1a1a}h1{font-size:22px;margin:0 0 20px}.two{display:grid;grid-template-columns:1fr 1fr;gap:32px}figure{margin:0}img{display:block;width:100%;height:auto}figcaption{margin-top:10px;font-weight:600}</style></head><body>
      <h1>An HDR programme on a normal television</h1><div class="two"><figure id="before"><img alt="" src="${img("hdr-before.png")}"><figcaption>Played as it is: grey and washed out</figcaption></figure>
      <figure id="after"><img alt="" src="${img("hdr-after.png")}"><figcaption>Turned into normal colour as the channel plays it</figcaption></figure></div></body></html>`);
    await p.waitForTimeout(300); },
  marks: [{ t: (p) => p.locator("#after"), side: "bottom" }] });
// Rules for what a channel shows: the form, then two rules in the list with Every rule or Any rule.
S("what-it-shows-rules-1.png", `${ch}/shows`, { prep: async (p) => { await p.locator("#rl-h").scrollIntoViewIfNeeded(); await p.selectOption("#rl-field", { label: "Running time" }); await p.waitForTimeout(300); await p.fill("#rl-value", "120"); },
  steps: [1, 2], marks: [{ t: (p) => [p.locator("#rl-field"), p.locator("#rl-op"), p.locator("#rl-value")], step: 1, side: "bottom" }, { t: (p) => p.locator("#rl-add"), step: 2 }] });
S("what-it-shows-rules-2.png", `${ch}/shows`, { h: 1000,
  prep: async (p) => {
    if (!(await p.locator("[id^=rl-rm-]").count())) {
      for (const [about, v] of [["Running time", "120"], ["Actor", "Tom Hanks"]]) { await p.selectOption("#rl-field", { label: about }); await p.waitForTimeout(300); await p.fill("#rl-value", v); await p.click("#rl-add"); await p.waitForTimeout(800); }
    }
    await p.locator("#rl-h").scrollIntoViewIfNeeded(); },
  steps: [2, 3], marks: [{ t: (p) => p.getByRole("list", { name: /^Rules for / }), step: 2 }, { t: (p) => p.getByRole("group", { name: "Show programmes that match" }), step: 3 }] });
// Do not repeat a break item within, at the top of Breaks.
S("break-grids-4.png", `${ch}/breaks`, { marks: [{ t: (p) => p.getByLabel("Do not repeat a break item within") }] });
// Schedules by date: the form, the list with Christmas, then Which week on the week grid.
const christmas = async (p) => {
  await R(p, "tab", "By date").click(); await p.waitForTimeout(500);
  if (await p.getByRole("list", { name: /^Schedules by date/ }).count()) return;
  await p.fill("#dt-name", "Christmas"); await p.check("input[name=dt-kind][value=yearly]");
  await p.selectOption("#dt-from-d", "20"); await p.selectOption("#dt-from-m", { index: 11 }); await p.selectOption("#dt-to-d", "2"); await p.selectOption("#dt-to-m", { index: 0 });
  await p.click("#dt-add"); await p.waitForTimeout(800);
};
S("schedule-three-views-5.png", `/schedule/dates/${cid}`, { h: 1000, prep: async (p) => { await p.fill("#dt-name", "Christmas"); await p.selectOption("#dt-from-d", "20"); await p.selectOption("#dt-from-m", { index: 11 }); await p.selectOption("#dt-to-d", "2"); await p.selectOption("#dt-to-m", { index: 0 }); },
  steps: [1, 2, 3], marks: [{ t: (p) => p.locator("#dt-name"), step: 1 }, { t: (p) => p.getByRole("group", { name: "When it plays" }), step: 2 }, { t: (p) => p.locator("#dt-add"), step: 3 }] });
S("schedule-three-views-6.png", `/schedule/dates/${cid}`, { h: 1000, prep: christmas, steps: [3, 4], marks: [{ t: (p) => p.getByRole("list", { name: /^Schedules by date/ }).locator(".sortable__label").first(), step: 3, side: "bottom" }, { t: (p) => R(p, "button", "Open the week grid of Christmas"), step: 4, side: "bottom" }] });
S("schedule-three-views-7.png", `/schedule/dates/${cid}`, { prep: async (p) => { await christmas(p); await R(p, "button", "Open the week grid of Christmas").click(); await p.waitForSelector("#wk-which"); await p.waitForTimeout(600); },
  steps: [4], marks: [{ t: (p) => p.locator("#wk-which"), step: 4 }] });
// Set up a channel or network: the ready check (Jellyfin shown as missing), each step, Check your answers and Done.
const Q = { what: "What do you want to set up?", shows: "What does it show?", choose: "Which decade?", how: "How does it play?", branding: "Which branding does it use?", breaks: "What plays in its breaks?",
  sound: "Which sound and subtitles?", name: "What should it be called?", check: "Check your answers", netname: "What is the network called?", netbranding: "Which branding do its channels share?", channels: "Which channels does it have?" };
const walk = (start, to) => async (p) => {
  await p.evaluate(() => sessionStorage.clear());
  await p.goto(`${BASE}/t/${TOKEN}/studio#/setup/${start}`); await p.reload(); await p.waitForSelector("#su-step-h"); await p.waitForTimeout(500);
  for (let i = 0; i < 14; i++) {
    const h = (await p.textContent("#su-step-h")).trim();
    if (h === Q[to]) break;
    if (h === Q.shows) await p.check("input[name=su-preset][value=decade]");
    if (h === Q.choose) await p.check("#su-c-2");
    if (h === Q.name && !(await p.inputValue("#su-name"))) await p.fill("#su-name", "The 1990s");
    if (h === Q.netname) await p.fill("#su-net-name", "Evenings");
    await p.click("#su-next"); await p.waitForTimeout(500);
  }
  if ((await p.textContent("#su-step-h")).trim() !== Q[to]) throw new Error(`the wizard did not reach ${to}`);
  if (to === "channels") { await R(p, "button", "Fill it for me").click(); await p.waitForTimeout(800); }
  await p.evaluate(() => window.scrollTo(0, 0));
};
const choicesOf = (p) => p.locator(".wizard__step fieldset").first();
const next = (p) => p.locator("#su-next");
// Watch in Kodi and TiviMate: only this plug-in's own pages (no other app is shown). The apps' own screens are described in words.
S("watch-in-kodi-and-tivimate-1.png", "/settings", { h: 1100, prep: (p) => p.getByRole("heading", { name: "Kept in Starboard" }).scrollIntoViewIfNeeded(), steps: [1], marks: [{ t: (p) => p.getByText("Channels playing at once", { exact: true }), step: 1 }] });
S("watch-in-kodi-and-tivimate-2.png", "/settings", { h: 1100, prep: (p) => p.getByRole("heading", { name: "Kept in Starboard" }).scrollIntoViewIfNeeded(), steps: [2], marks: [{ t: (p) => p.getByText("Days in Jellyfin's guide", { exact: true }), step: 2 }] });
S("watch-in-kodi-and-tivimate-3.png", "/", { steps: [3], marks: [{ t: (p) => [p.getByLabel("Films: On air"), R(p, "button", "Move Films up"), R(p, "button", "Move Films down")], side: "bottom", step: 3 }] });
S("set-up-a-channel-or-network-1.png", "/", { prep: async (p) => {
    await p.route("**/api/setup/ready", async (route) => { const real = await (await route.fetch()).json(); await route.fulfill({ json: { items: real.items.map((x) => (x.id === "jellyfin" ? { ...x, ok: false, fix: "https://starboard.invalid/settings/apps" } : x)) } }); });
    await p.goto(`${BASE}/t/${TOKEN}/studio#/setup`); await p.reload(); await p.waitForSelector("#su-step-h"); await p.waitForTimeout(500); },
  marks: [{ t: (p) => p.locator("#su-ready-jellyfin") }, { t: (p) => p.locator("#su-ready-again") }] });
S("set-up-a-channel-or-network-2.png", "/", { prep: async (p) => { await p.goto(`${BASE}/t/${TOKEN}/studio#/setup`); await p.reload(); await p.waitForSelector("#su-step-h"); await p.waitForTimeout(500); }, marks: [{ t: choicesOf }, { t: next }] });
const wiz = [["3", "channel", "shows", 2], ["4", "channel", "choose", 3], ["5", "channel", "how", 4], ["6", "channel", "branding", 5], ["7", "channel", "breaks", 6], ["8", "channel", "sound", 7], ["9", "channel", "name", 8]];
for (const [n, start, to, step] of wiz) {
  const target = to === "how" ? (p) => [p.locator("#su-how-order"), p.locator("#su-how-run"), p.locator("#su-how-start_on")] : to === "name" ? (p) => p.locator("#su-name") : choicesOf;
  S(`set-up-a-channel-or-network-${n}.png`, "/", { h: to === "shows" ? 1000 : 800, prep: walk(start, to), steps: [step], marks: [{ t: target, step, side: to === "how" ? "bottom" : "right" }] });
}
S("check-your-answers-1.png", "/", { h: 1300, prep: walk("channel", "check"), steps: [1], marks: [{ t: (p) => R(p, "link", /^Change/).first(), step: 1 }] });
S("check-your-answers-2.png", "/", { h: 1300, prep: walk("channel", "check"), steps: [2], marks: [{ t: (p) => R(p, "button", "Make the channel"), step: 2 }] });
S("check-your-answers-3.png", "/", { h: 1300, prefs: DARK, prep: walk("channel", "check"), steps: [3], marks: [{ t: (p) => R(p, "link", /^Change/).last(), step: 3 }] });
S("set-up-a-channel-or-network-12.png", "/", { h: 1000, prep: walk("network", "channels"), steps: [4], marks: [{ t: (p) => R(p, "button", "Add the ticked channels"), step: 4 }] });
S("set-up-a-channel-or-network-11.png", "/", { prep: async (p) => { await walk("channel", "check")(p); await R(p, "button", "Make the channel").click(); await p.waitForSelector("#su-done-h"); await p.waitForTimeout(600); },
  marks: [{ t: (p) => p.locator(".wizard__step .notice") }, { t: (p) => p.locator(".wizard__step .studio-tools") }] });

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
// The made-up series as HDR10, for the HDR row of the troubleshoot report.
if (!ONLY.length || ONLY.some((x) => x.startsWith("hdr-") || x.startsWith("troubleshoot") || x.startsWith("even-"))) {
  const hdr = (o) => { if (Array.isArray(o)) { let h = false; for (const x of o) if (hdr(x)) h = true; return h; } if (!o || typeof o !== "object") return false; let hit = false; if (o.title === "Harbour lights" && o.kind === "Episode") { o.hdr = "smpte2084"; hit = true; } for (const v of Object.values(o)) if (v && typeof v === "object" && hdr(v)) hit = true; return hit; };
  const walkDir = (d) => { for (const f of readdirSync(d, { withFileTypes: true })) { const full = `${d}/${f.name}`; if (f.isDirectory()) walkDir(full); else if (f.name.endsWith(".json")) { try { const o = JSON.parse(readFileSync(full, "utf8")); if (hdr(o)) { writeFileSync(full, JSON.stringify(o)); console.log("hdr set in", f.name); } } catch {} } } };
  walkDir("/work/data/data");
}
const topicOf = (f) => f.replace(/-\d+(-dark)?\.png$/, "");
for (const s of shots) {
  if (ONLY.length && !ONLY.includes(topicOf(s.file)) && !ONLY.includes(s.file.replace(/\.png$/, ""))) continue;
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
    if (!result.pass) { if (process.env.DEBUG_FAIL) await page.screenshot({ path: `${OUT}/_fail-${s.file}` }).catch(() => {}); problems.push(`${s.file}: ${result.problems.join("; ")}`); console.log(s.file, "NOT TAKEN"); }
    else { await page.screenshot({ path: `${OUT}/${s.file}` }); console.log(s.file, "ok"); }
  } catch (e) { if (process.env.DEBUG_FAIL) await page.screenshot({ path: `${OUT}/_fail-${s.file}` }).catch(() => {}); problems.push(`${s.file}: ${String(e.message).split("\n")[0]}`); console.log(s.file, "NOT TAKEN"); }
  await ctx.close();
}
console.log(problems.length ? `Problems:\n${problems.join("\n")}` : "No problems");
await browser.close();
process.exit(problems.length ? 1 : 0);
