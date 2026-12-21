import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";
import { render } from "preact-render-to-string";
import { Timeline } from "../src/breaks.jsx";
import { parseRoute } from "../src/logic.js";
import { DAYS, RULE_DAYS, SCHEDULE_TABS, datedProblem, monthDay, weekWords, addCellName, gridRows, hm, legend, minutesOf, pickedWords, placeCellName, ruleDays, shares, slotName, tabKey } from "../src/schedule-logic.js";
import fixtures from "./fixtures/break_preview.json";

const out = process.env.STUDIO_OUT;
const keep = (html) => { appendFileSync(out, `${html}\n`); return html; };

test("times are written and read in 24 hours, in steps the grid takes", () => {
  assert.equal(hm(19 * 60 + 30), "19:30");
  assert.equal(minutesOf("07:05"), 425);
  assert.equal(minutesOf("24:00"), null);
  assert.equal(minutesOf("7pm"), null);
});

test("cells and slots are named for what they do, so voice control and a screen reader say the same thing", () => {
  assert.equal(placeCellName("Harbour lights", 0, 19 * 60 + 30), "Place Harbour lights on Monday at 19:30");
  assert.ok(placeCellName("X", 3, 0).startsWith("Place"), "the name holds the visible word");
  assert.ok(addCellName(6, 60).startsWith("Add"));
  assert.equal(slotName({ title: "Harbour lights", day: 1, start: 1200, length: 30 }), "Harbour lights 20:00, 30 minutes, Tuesday");
  assert.match(pickedWords("Harbour lights", { day: 0, start: 1170 }), /Escape to cancel/);
  assert.equal(DAYS.length, 7);
});

test("the week shows 06:00 to midnight, wider when a slot is earlier, and the whole day on request", () => {
  assert.deepEqual([gridRows([], false)[0], gridRows([], false).length], [360, 36]);
  assert.equal(gridRows([{ start: 5 * 60 + 15 }], false)[0], 300);
  assert.equal(gridRows([], true).length, 48);
});

test("the tab list uses the arrow keys, Home and End and wraps round", () => {
  assert.equal(SCHEDULE_TABS.length, 4);
  assert.equal(tabKey("ArrowRight", 2, 3), 0);
  assert.equal(tabKey("ArrowLeft", 0, 3), 2);
  assert.equal(tabKey("Home", 2, 3), 0);
  assert.equal(tabKey("End", 0, 3), 2);
  assert.equal(tabKey("a", 0, 3), null);
});

test("rules take weekdays, weekends, every day or one day", () => {
  assert.deepEqual(RULE_DAYS.map((d) => d.id), ["weekdays", "weekends", "every", "one"]);
  assert.deepEqual(ruleDays("weekdays"), [0, 1, 2, 3, 4]);
  assert.deepEqual(ruleDays("weekends"), [5, 6]);
  assert.equal(ruleDays("every").length, 7);
  assert.deepEqual(ruleDays("one", "3"), [3]);
});

test("the schedule routes keep the tab and the channel", () => {
  assert.deepEqual(parseRoute("#/schedule"), { area: "schedule", kind: "area", tab: "week", id: "", variant: "" });
  assert.deepEqual(parseRoute("#/schedule/times/aaaaaaaa"), { area: "schedule", kind: "area", tab: "times", id: "aaaaaaaa", variant: "" });
  assert.equal(parseRoute("#/schedule/week/aaaaaaaa/d-abc123").variant, "d-abc123");
  assert.equal(parseRoute("#/schedule/week/aaaaaaaa/nonsense").variant, "");
});

// The same cases the Python tests check against the stream's own rules (tests/test_tv_station_p3.py).
for (const c of fixtures) {
  test(`the break timeline for "${c.name}" draws what the stream rules give`, () => {
    const col = { key: "b-0", name: "Column 1", preview: c.expect };
    const html = keep(render(<Timeline col={col} />));
    assert.match(html, /<div class="break-timeline" aria-hidden="true">/);
    const segs = [...html.matchAll(/class="break-timeline__segment"[^>]*style="width:\s*(\d+)%/g)].map((m) => Number(m[1]));
    assert.equal(segs.length, c.expect.pieces.length);
    if (segs.length) assert.equal(segs.reduce((a, b) => a + b, 0), 100, "the bar adds up to the whole break");
    assert.equal((html.match(/<li>/g) || []).length, c.expect.pieces.length, "the list has a line for each piece");
    assert.deepEqual(legend(c.expect.pieces).length, c.expect.pieces.length);
    for (const p of c.expect.pieces) assert.ok(html.includes(p.label), p.label);
    if (c.expect.left_out.length) assert.match(html, /Left out so the programme starts on time/);
  });
}

test("the shares add up to 100 and none is empty", () => {
  const w = shares([{ seconds: 4 }, { seconds: 25 }, { seconds: 91 }], 120);
  assert.equal(w.reduce((a, b) => a + b, 0), 100);
  assert.ok(w.every((x) => x >= 1));
  assert.deepEqual(shares([], 120), []);
});

test("the legend says where each piece starts and ends and what the clock counts to", () => {
  const l = legend([{ label: "Waiting screen countdown", start: 164, seconds: 66, elastic: true, counts_to: 10 }]);
  assert.match(l[0], /^1\. Waiting screen countdown, 2:44 to 3:50 \(1 minute 6 seconds\), takes the time that is left, the clock counts down to 0:10/);
});

test("schedules by date: the words for a problem, the month and day, and which week (DASH-851)", () => {
  assert.equal(monthDay(12, 4), "12-04");
  assert.equal(datedProblem(" ", { kind: "days", days: [5] }, []).at, "dt-name");
  assert.equal(datedProblem("Weekends", { kind: "days", days: [5] }, ["weekends"]).words, "This channel has a schedule called Weekends already");
  assert.equal(datedProblem("Weekends", { kind: "days", days: [] }, []).at, "dt-day-0");
  assert.equal(datedProblem("All", { kind: "days", days: [0, 1, 2, 3, 4, 5, 6] }, []).words, "Every day is the usual week. Tick fewer days");
  assert.equal(datedProblem("Trip", { kind: "once", from: "2026-12-24", to: "2026-12-20" }, []).at, "dt-once-to");
  assert.equal(datedProblem("Christmas", { kind: "yearly", from: "12-24", to: "12-26" }, []), null);
  assert.equal(weekWords([{ variant: "d-abc123", name: "Christmas" }], "d-abc123"), "Christmas");
  assert.equal(weekWords([], ""), "Usual week");
});
