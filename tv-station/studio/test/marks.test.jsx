import assert from "node:assert/strict";
import { test } from "node:test";
import { markClock, markParts, markProblem, markSpoken, marksSummary, secondsAt, secondsIn, videoProblem } from "../src/marks-logic.js";

const info = { length: 2700, edge: 60, apart: 120, most: 8, manual: [], auto: [900, 1800], how: "At silence", searched: true };

test("a typed time is read as minutes and seconds, or hours, minutes and seconds, as the plug-in reads it", () => {
  assert.equal(secondsIn("12:30"), 750);
  assert.equal(secondsIn("1:05:00"), 3900);
  assert.equal(secondsIn("750"), 750);
  assert.equal(secondsIn("12.30"), 750);
  assert.equal(secondsIn("12:75"), null);
  assert.equal(secondsIn("twelve"), null);
  assert.equal(secondsIn(""), null);
});

test("times are written as a clock and said as words", () => {
  assert.equal(markClock(750), "12:30");
  assert.equal(markClock(3900), "1:05:00");
  assert.equal(markSpoken(750), "12 minutes 30 seconds in");
  assert.equal(markSpoken(3600), "1 hour in");
});

test("a mark too near the start, the end or another mark says why, in words that name the fix", () => {
  assert.match(markProblem(30, [], info), /first minute/);
  assert.match(markProblem(2690, [], info), /last minute/);
  assert.match(markProblem(1000, [950], info), /less than 2 minutes from the break at 15:50/);
  assert.match(markProblem(null, [], info), /such as 12:30/);
  assert.equal(markProblem(1200, [900], info), "");
  assert.match(markProblem(2000, [100, 300, 500, 700, 900, 1100, 1300, 1500], info), /up to 8 breaks/);
});

test("the programme bar is cut at the breaks, and a pointer position is a time to the nearest 5 seconds", () => {
  const p = markParts(2700, [900, 1800]);
  assert.deepEqual(p.map((x) => x.kind), ["part", "break", "part", "break", "part"]);
  assert.equal(Math.round(p.filter((x) => x.kind === "part").reduce((a, x) => a + x.share, 0)), 100);
  assert.equal(secondsAt(250, 1000, 2700), 675);
  assert.equal(secondsAt(-5, 1000, 2700), 0);
});

test("the panel says where the breaks come from", () => {
  assert.match(marksSummary(info), /automatically \(at silence\)/);
  assert.match(marksSummary({ ...info, manual: [600] }), /1 break marked by hand/);
  assert.match(marksSummary({ ...info, auto: [], searched: false, how: "At silence" }), /next quiet hours/);
});

test("YouTube addresses are taken, Vimeo and playlists are refused by name", () => {
  assert.equal(videoProblem("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "");
  assert.equal(videoProblem("https://youtu.be/dQw4w9WgXcQ?t=3"), "");
  assert.equal(videoProblem("https://www.youtube.com/shorts/dQw4w9WgXcQ"), "");
  assert.match(videoProblem("https://vimeo.com/76979871"), /Vimeo address cannot be added/);
  assert.match(videoProblem("https://www.youtube.com/playlist?list=PL123"), /playlist or a channel/);
  assert.match(videoProblem("https://example.com/v.mp4"), /not a YouTube video address/);
});
