// Plain functions of Sound and subtitles (playback.jsx): no page, no network. Tested in test/playback.test.jsx.

// The rules after one moves from place `from` to place `to`.
export function movedRules(rules, from, to) {
  const out = rules.slice();
  const [r] = out.splice(from, 1);
  out.splice(Math.max(0, Math.min(out.length, to)), 0, r);
  return out;
}

const label = (list, value) => (list.find((o) => o.value === value) || { label: value }).label;

// One rule in words, for the status line: "Sound: Japanese, subtitles: Any in English".
export function ruleWords(rule, choices) {
  const sound = `sound: ${label(choices.audio, rule.audio)}`;
  if (rule.subs === "none") return `${sound}, no subtitles`;
  return `${sound}, subtitles: ${label(choices.subs, rule.subs)} in ${label(choices.sub_lang, rule.sub_lang).replace(/^Station language$/, "the station language")}`;
}
