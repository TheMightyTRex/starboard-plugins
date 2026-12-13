// Colour and contrast, as WCAG 2.2 counts them (1.4.3: 4.5 to 1 for text). Plain functions; the same sums as draw.py.
export const AA = 4.5; // 1.4.3
export const TARGET = 7; // 1.4.6: the level the plug-in's own recipes bring every colour to, and what the fix aims for

export function normHex(raw) {
  let s = String(raw ?? "").trim();
  if (/^[0-9a-f]{3}$/i.test(s) || /^[0-9a-f]{6}$/i.test(s)) s = `#${s}`;
  if (/^#[0-9a-f]{3}$/i.test(s)) s = `#${[...s.slice(1)].map((c) => c + c).join("")}`;
  return /^#[0-9a-f]{6}$/i.test(s) ? s.toUpperCase() : "";
}

const channels = (hex) => [1, 3, 5].map((i) => Number.parseInt(hex.slice(i, i + 2), 16));
const linear = (v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };

export function luminance(hex) {
  const [r, g, b] = channels(hex).map(linear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// The words drawn on a colour are black or white, whichever reads better (as the plug-in draws them).
export function inkFor(hex) {
  return contrast(hex, "#FFFFFF") >= contrast(hex, "#000000") ? "#FFFFFF" : "#000000";
}

export function ratioInfo(hex) {
  const ink = inkFor(hex);
  const ratio = Math.round(contrast(hex, ink) * 100) / 100;
  return { ink, ratio, passes: ratio >= TARGET };
}

export function ratioWords(info) {
  return `${info.ratio.toFixed(1)}:1 ${info.ratio >= TARGET ? "Passes AAA" : info.ratio >= AA ? "Passes AA, not AAA" : "Too low"}`;
}

const mix = (hex, to, share) => `#${channels(hex).map((v, i) => Math.round(v + (channels(to)[i] - v) * share).toString(16).padStart(2, "0")).join("")}`.toUpperCase();

// The smallest change that reaches the ratio: the colour moves away from its words in 2% steps (darker under white words, lighter under black).
export function fixColour(hex, min = TARGET) {
  const ink = inkFor(hex);
  const toward = ink === "#FFFFFF" ? "#000000" : "#FFFFFF";
  for (let share = 0.02; share <= 1.0001; share += 0.02) {
    const next = mix(hex, toward, share);
    if (contrast(next, ink) >= min) return next;
  }
  return toward;
}
