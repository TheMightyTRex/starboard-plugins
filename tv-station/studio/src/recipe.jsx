// The preview draws a design's own recipe, read from the same JSON the stream uses (phase 6 follow-up). One 1920 by 1080 stage is scaled to
// the frame; the programme picture is a made-up scene, light or dark; the layers move by the recipe's tweens, or stay at rest.
import { useEffect, useRef, useState } from "preact/hooks";
import * as api from "./api.js";
import { SAMPLE, colour, fill, frameOf, layersOf, restAt } from "./recipe.js";

const byArea = {};
// The recipes of one part (about 30), read once and kept.
export function loadRecipes(area) { return (byArea[area] ||= api.get(`recipes/${area}`).catch((e) => { delete byArea[area]; throw e; })); }

const HOLD_END = 1.5; // seconds the finished showing stays before the loop starts again

const MARK = <svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="30" fill="none" stroke="#ffc83d" stroke-width="10" /><path d="M36 54 L48 66 L68 38" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" /></svg>;

function Layer({ L, t, shown, words }) {
  const f = frameOf(L, t, shown);
  const [x, y, w, h] = L.rect;
  const style = { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px`, opacity: f.opacity, clipPath: f.clip };
  const textual = L.kind === "text" || L.text;
  if (L.kind === "box" || L.kind === "back" || L.kind === "mark") {
    style.background = colour(L.fill || (L.kind === "mark" ? "panel" : ""));
    const radius = L.radius || (L.kind === "mark" ? 14 : 0);
    if (radius) style.borderRadius = `${radius}px`;
    if (/^panel/.test(L.fill || "") || L.kind === "mark") style.boxShadow = "inset 0 0 0 2px rgba(255,255,255,.16), 0 6px 24px rgba(0,0,0,.35)";
  }
  if (L.origin) style.transformOrigin = L.origin;
  let inner = null;
  if (textual) {
    Object.assign(style, { fontSize: `${L.size || 40}px`, fontWeight: L.weight || 600, color: colour(L.ink || "ink"), textAlign: L.align || "left",
      lineHeight: `${h}px`, paddingLeft: `${L.padX || 0}px`, paddingRight: `${L.padX || 0}px` });
    const text = fill(L.text, words);
    if (L.mask) { // words rising out of a line you cannot see: the box clips, the words move inside it
      style.overflow = "hidden";
      inner = <span style={{ display: "block", transform: `translateY(${f.y}px)` }}>{text}</span>;
      style.transform = "none";
    } else inner = <span>{text}</span>;
  }
  if (!L.mask) style.transform = `translate(${f.x}px, ${f.y}px) scale(${f.scaleX}, ${f.scaleY})`;
  return <div class={`lay lay-${L.kind}`} style={style}>{L.kind === "mark" ? MARK : inner}</div>;
}

// A recipe at one moment, or playing. `time` is a fixed moment (a still); with `play` it runs from the start, loops, and `run` restarts it.
export function RecipeFrame({ recipe, shown, pic, look, logoAt, words = SAMPLE, time, play, run }) {
  const host = useRef(null);
  const [scale, setScale] = useState(0.2);
  const [t, setT] = useState(0);
  useEffect(() => {
    const el = host.current;
    if (!el) return undefined;
    const fit = () => setScale(el.clientWidth / 1920);
    fit();
    if (typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    if (!play || typeof requestAnimationFrame === "undefined") return undefined;
    let id = 0;
    const start = performance.now();
    const step = (now) => {
      setT(((now - start) / 1000) % (shown + HOLD_END));
      id = requestAnimationFrame(step);
    };
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  }, [play, shown, run, recipe]);
  const now = play ? Math.min(t, shown) : time ?? restAt(shown);
  const layers = layersOf(recipe, { look, logoAt, words });
  const picture = layers.find((l) => l.kind === "picture");
  const pf = picture ? frameOf(picture, now, shown) : null;
  return (
    <div class="rframe" ref={host} data-pic={pic} aria-hidden="true">
      <div class="rstage" style={{ transform: `scale(${scale})` }}>
        <div class="rscene" style={pf ? { transform: `translate(${pf.x}px, ${pf.y}px) scale(${pf.scaleX}, ${pf.scaleY})` } : undefined}>
          <div class="rsky" /><div class="rsun" /><div class="rland" /><div class="rwater" />
        </div>
        {layers.filter((l) => l.kind !== "picture").map((L) => <Layer key={L.id} L={L} t={now} shown={shown} words={words} />)}
      </div>
    </div>
  );
}
