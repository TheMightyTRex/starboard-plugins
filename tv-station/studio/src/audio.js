// Auditioning in the browser (Web Audio). Nothing here touches the server: the notes are made in the page and played quietly. Phase 4.
// A mood and a tempo are the words the music pool already uses (pool.py MOODS and TEMPOS); a sting is a short logo sound.
export const MOODS = {
  calm: { name: "Calm", wave: "sine", base: 220, steps: [0, 4, 7, 12, 7, 4, 0, 4], gain: 0.1 },
  warm: { name: "Warm", wave: "triangle", base: 196, steps: [0, 4, 7, 9, 7, 4, 2, 0], gain: 0.12 },
  playful: { name: "Playful", wave: "triangle", base: 262, steps: [0, 7, 4, 12, 9, 7, 4, 0], gain: 0.12 },
  serious: { name: "Serious", wave: "sawtooth", base: 110, steps: [0, 0, 7, 7, 3, 3, 5, 0], gain: 0.07 },
  night: { name: "Night", wave: "sine", base: 147, steps: [0, 3, 7, 10, 7, 3, 0, -2], gain: 0.1 },
  tech: { name: "Tech", wave: "square", base: 165, steps: [0, 12, 0, 7, 0, 12, 0, 5], gain: 0.05 },
  energetic: { name: "Energetic", wave: "sawtooth", base: 196, steps: [0, 4, 7, 4, 12, 7, 4, 7], gain: 0.07 },
  retro: { name: "Retro", wave: "square", base: 175, steps: [0, 4, 7, 11, 12, 11, 7, 4], gain: 0.05 },
};
export const TEMPOS = { slow: 70, medium: 100, fast: 130 };
export const STINGS = {
  rise: { name: "Rise", wave: "triangle", notes: [[262, 0, 0.5], [330, 0.2, 0.5], [392, 0.4, 0.5], [523, 0.6, 1.2]] },
  chime: { name: "Chime", wave: "sine", notes: [[523, 0, 1.4], [659, 0.35, 1.2], [784, 0.7, 1.2], [1047, 1.05, 1.6]] },
  pulse: { name: "Pulse", wave: "square", notes: [[440, 0, 0.12], [440, 0.4, 0.12], [440, 0.8, 0.12], [880, 1.2, 0.6]] },
};
const level = 0.6; // every audition is played quietly, well under what a channel plays at

// The notes of a music profile: [{ freq, at, dur, wave, gain }], about four seconds long.
export function scoreOf(mood, tempo) {
  const m = MOODS[mood] || MOODS.calm;
  const beat = 60 / (TEMPOS[tempo] || TEMPOS.medium);
  return m.steps.map((s, i) => ({ freq: Math.round(m.base * 2 ** (s / 12) * 100) / 100, at: Math.round(i * beat * 1000) / 1000, dur: Math.round(beat * 0.9 * 1000) / 1000, wave: m.wave, gain: m.gain * level }));
}

export function stingScore(id) {
  const s = STINGS[id] || STINGS.rise;
  return s.notes.map(([freq, at, dur]) => ({ freq, at, dur, wave: s.wave, gain: 0.12 * level }));
}

export const lengthOf = (score) => score.reduce((m, n) => Math.max(m, n.at + n.dur), 0);

export const audioSupported = () => typeof window !== "undefined" && Boolean(window.AudioContext || window.webkitAudioContext);

let ctx = null;
let timer = null;

export function stop() {
  if (timer) { clearTimeout(timer); timer = null; }
  if (ctx) { try { ctx.close(); } catch { /* already closed */ } ctx = null; }
}

// Plays a score once. Calls onDone when it ends or is stopped.
export function play(score, onDone) {
  stop();
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) { onDone?.(); return false; }
  ctx = new Ctx();
  const c = ctx;
  const t0 = c.currentTime + 0.05;
  for (const n of score) {
    const osc = c.createOscillator();
    const g = c.createGain();
    osc.type = n.wave;
    osc.frequency.value = n.freq;
    g.gain.setValueAtTime(0.0001, t0 + n.at);
    g.gain.exponentialRampToValueAtTime(n.gain, t0 + n.at + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + n.at + n.dur);
    osc.connect(g).connect(c.destination);
    osc.start(t0 + n.at);
    osc.stop(t0 + n.at + n.dur + 0.05);
  }
  timer = setTimeout(() => { stop(); onDone?.(); }, (lengthOf(score) + 0.3) * 1000);
  return true;
}
