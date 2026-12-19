// Sound and subtitles (DASH-842, issue 339): a channel's rules, in order. The first rule a programme matches picks its sound track and its
// subtitles. Each change is saved at once, as the channels list does. The rules are checked again by the plug-in (playback.py).
import { useEffect, useState } from "preact/hooks";
import * as api from "./api.js";
import { Moves, Trash, focusSoon } from "./common.jsx";
import { movedRules, ruleWords } from "./playback-logic.js";

export function PlaybackSection({ cid, say, fail }) {
  const [got, setGot] = useState(null);
  const [rules, setRules] = useState([]);
  const [status, setStatus] = useState("");
  useEffect(() => {
    api.get(`playback/${cid}`).then((g) => { setGot(g); setRules(g.rules); }).catch((e) => fail(e.message));
  }, [cid]);
  if (!got) return <p>Loading the rules.</p>;
  const ch = got.choices;

  async function save(next, words, focus) {
    const before = rules;
    setRules(next);
    try {
      await api.op({ op: "tracks", id: cid, rules: next });
      setStatus(words); say(words); fail("");
      if (focus) focusSoon(focus);
    } catch (e) {
      setRules(before);
      fail(e.message);
    }
  }
  const change = (i, key, value) => save(rules.map((r, j) => (j === i ? { ...r, [key]: value } : r)), `Rule ${i + 1} saved: ${ruleWords({ ...rules[i], [key]: value }, ch)}`);
  const add = () => save([...rules, { audio: "station", subs: "any", sub_lang: "station" }], `Rule ${rules.length + 1} added`, `#rule-${rules.length}-audio`);
  const remove = (i) => save(rules.filter((_, j) => j !== i), `Rule ${i + 1} removed`, rules.length > 1 ? `#rule-${Math.min(i, rules.length - 2)}-audio` : "#rule-add");
  const move = (i, dir) => {
    const to = dir === "up" ? i - 1 : i + 1;
    if (to < 0 || to >= rules.length) { const w = `Rule ${i + 1} is already ${dir === "up" ? "first" : "last"}`; setStatus(w); say(w); return; }
    save(movedRules(rules, i, to), `Rule ${i + 1} is now rule ${to + 1}`, `#rule-${to} [data-move="${dir}"]`);
  };
  return <RulesView cid={cid} rules={rules} choices={ch} converts={got.converts} status={status} change={change} add={add} remove={remove} move={move} />;
}

// The rules as a table: drawn from what it is given, so the tests can render it.
export function RulesView({ cid, rules, choices: ch, converts, status, change, add, remove, move }) {
  const pick = (i, key, label, options) => (
    <td><label class="visually-hidden" for={`rule-${i}-${key}`}>Rule {i + 1}: {label}</label>
      <select class="select" id={`rule-${i}-${key}`} value={rules[i][key]} onChange={(e) => change(i, key, e.currentTarget.value)}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select></td>
  );

  return (
    <div>
      <p>Choose which sound track and which subtitles each programme plays with. The rules are tried in order, and the first one a programme matches is used. A programme no rule matches plays its sound track in the station's language, with no subtitles.</p>
      {!converts && (
        <div class="notice" role="note"><div class="notice__body"><span class="notice__title">Subtitles do not show on this channel yet</span>
          <p>This channel plays its programmes as they are, with no converting, so nothing is drawn on them, subtitles included. Subtitles show once the channel draws something: turn on a corner logo, the clock, a label or title bars in <a href={`#/channel/${cid}/branding`}>Branding and overlays</a>. The sound track rules work either way.</p></div></div>
      )}
      {rules.length === 0 ? <p id="rules-none">This channel has no rules, so every programme plays as it always has.</p> : (
        <table class="table table--list studio-rules"><caption class="visually-hidden">Sound and subtitle rules, in the order they are tried</caption>
          <thead><tr><th scope="col">Rule</th><th scope="col">Sound</th><th scope="col">Subtitles</th><th scope="col">Subtitle language</th><th scope="col"><span class="visually-hidden">Order and remove</span></th></tr></thead>
          <tbody>{rules.map((r, i) => (
            <tr key={i} id={`rule-${i}`}>
              <th scope="row">{i + 1}</th>
              {pick(i, "audio", "sound", ch.audio)}
              {pick(i, "subs", "subtitles", ch.subs)}
              {r.subs === "none" ? <td><span class="hint">Not used</span></td> : pick(i, "sub_lang", "subtitle language", ch.sub_lang)}
              <td><Moves name={`rule ${i + 1}`} onUp={() => move(i, "up")} onDown={() => move(i, "down")}>
                <button type="button" class="icon-btn" aria-label={`Remove rule ${i + 1}`} onClick={() => remove(i)}><Trash /></button></Moves></td>
            </tr>
          ))}</tbody>
        </table>
      )}
      <p class="studio-pick" role="status">{status}</p>
      <p><button type="button" class="btn" id="rule-add" disabled={rules.length >= ch.most} onClick={add}>Add a rule</button></p>
      <p class="hint">{rules.length >= ch.most ? `A channel has at most ${ch.most} rules.` : `Up to ${ch.most} rules.`} Forced subtitles are the few lines a film shows for speech in another language. The file's default is the subtitle track marked to show first. A programme with one sound track matches any sound language.</p>
    </div>
  );
}
