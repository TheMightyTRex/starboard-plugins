// Small parts the areas share.
import { tabKey } from "./schedule-logic.js";

// Focus goes to an element once it is on the page: tried each frame for a short while, so it works after the page has drawn the change.
export function focusSoon(sel, tries = 15) {
  requestAnimationFrame(() => {
    const el = document.querySelector(sel);
    if (el) el.focus();
    else if (tries > 0) focusSoon(sel, tries - 1);
  });
}

export function Heading({ children, id = "studio-main-heading" }) {
  return <h1 id={id} tabIndex={-1} class="studio-h1">{children}</h1>;
}

// A tab list with the arrow keys, Home and End, as the design system's tabs do. The panel is the caller's.
export function TabList({ label, tabs, tab, onSelect, prefix = "tab" }) {
  const onKey = (e, i) => {
    const to = tabKey(e.key, i, tabs.length);
    if (to === null) return;
    e.preventDefault();
    onSelect(tabs[to].id);
    focusSoon(`#${prefix}-${tabs[to].id}`);
  };
  return (
    <div class="tabs__list" role="tablist" aria-label={label}>
      {tabs.map((t, i) => (
        <button key={t.id} type="button" role="tab" class="tabs__tab" id={`${prefix}-${t.id}`} aria-selected={t.id === tab ? "true" : "false"} aria-controls={`${prefix}-panel`}
          tabIndex={t.id === tab ? 0 : -1} onClick={() => onSelect(t.id)} onKeyDown={(e) => onKey(e, i)}>{t.label}</button>
      ))}
    </div>
  );
}

export function Chip({ tone, children, id }) {
  return <span class="chip" id={id} data-tone={tone}>{children}</span>;
}

// An answer that needs the person's yes before it goes on (a flashing warning, a thing that cannot be undone): a notice with two buttons.
export function Confirm({ id, words, yes, no, onYes, onNo }) {
  return (
    <div class="notice studio-confirm" role="alertdialog" aria-labelledby={`${id}-words`} id={id}>
      <p id={`${id}-words`}>{words}</p>
      <p><button type="button" class="btn btn--primary" id={`${id}-yes`} onClick={onYes}>{yes}</button> <button type="button" class="btn" id={`${id}-no`} onClick={onNo}>{no}</button></p>
    </div>
  );
}
