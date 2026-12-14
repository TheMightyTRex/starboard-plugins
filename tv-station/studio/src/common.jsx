// Small parts the areas share.
import { useEffect, useRef } from "preact/hooks";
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

// A small cross for the close buttons (the studio draws its own icons: no sprite).
export function Cross() {
  return (
    <svg class="i" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
      <path d="M18 6 6 18M6 6l12 12" />
    </svg>
  );
}

// A dialog for a decision or a short task (design system: one or two fields). A native dialog, so focus stays inside, Escape closes it and focus
// goes back to what opened it. The caller renders it only while it is open. The foot starts with the main button, then Cancel.
export function Dialog({ id, title, onClose, children, foot, form }) {
  const ref = useRef(null);
  useEffect(() => {
    const d = ref.current;
    d?.showModal?.();
    const onCancel = (e) => { e.preventDefault(); onClose(); };
    d?.addEventListener("cancel", onCancel);
    return () => { d?.removeEventListener("cancel", onCancel); if (d?.open) d.close(); };
  }, []);
  return (
    <dialog class="dialog" id={id} ref={ref} aria-labelledby={`${id}-h`}>
      <div class="panel-header"><h2 class="panel-header__title" id={`${id}-h`}>{title}</h2>
        <button type="button" class="icon-btn" aria-label="Close" onClick={onClose}><Cross /></button></div>
      {form ? <form id={form.id} class="dialog__body" noValidate onSubmit={form.onSubmit}>{children}</form> : <div class="dialog__body">{children}</div>}
      <div class="dialog__foot">{foot}</div>
    </dialog>
  );
}

// A wide slide-out from the right for picking from a long list (design system: slide-out). A native dialog dressed as the design system's
// slide-out, for the same focus, Escape and return of focus as every other dialog here.
export function SlideOut({ id, title, onClose, children, foot }) {
  const ref = useRef(null);
  useEffect(() => {
    const d = ref.current;
    d?.showModal?.();
    const onCancel = (e) => { e.preventDefault(); onClose(); };
    const onClick = (e) => { if (e.target === d) onClose(); }; // a press on the dimmed page beside the panel
    d?.addEventListener("cancel", onCancel);
    d?.addEventListener("click", onClick);
    return () => { d?.removeEventListener("cancel", onCancel); d?.removeEventListener("click", onClick); if (d?.open) d.close(); };
  }, []);
  return (
    <dialog class="side-panel side-panel--wide studio-slide" id={id} ref={ref} aria-labelledby={`${id}-h`}>
      <div class="panel-header"><h2 class="panel-header__title" id={`${id}-h`}>{title}</h2>
        <button type="button" class="icon-btn" aria-label={`Close: ${title}`} onClick={onClose}><Cross /></button></div>
      <div class="side-panel__body">{children}</div>
      <div class="side-panel__foot">{foot}</div>
    </dialog>
  );
}

// The sortable list's drag: press the handle and move over another row. The buttons (Move up, Move down) are the keyboard and screen reader way.
export function useDragSort(ref, move, commit) {
  const latest = useRef({ move, commit });
  latest.current = { move, commit };
  useEffect(() => {
    const list = ref.current;
    if (!list) return undefined;
    let id = null;
    const down = (e) => {
      const h = e.target.closest?.(".sortable__handle");
      if (!h || e.button || list.dataset.locked) return;
      const row = h.closest(".sortable__row");
      id = row.dataset.value;
      row.classList.add("is-dragging");
      e.preventDefault();
    };
    const over = (e) => {
      if (!id) return;
      const row = document.elementFromPoint(e.clientX, e.clientY)?.closest?.(".sortable__row");
      if (row && row.dataset.value !== id && list.contains(row)) latest.current.move(id, [...list.children].indexOf(row));
    };
    const up = () => {
      if (!id) return;
      list.querySelector(".is-dragging")?.classList.remove("is-dragging");
      const done = id;
      id = null;
      latest.current.commit(done);
    };
    list.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", over);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => { list.removeEventListener("pointerdown", down); window.removeEventListener("pointermove", over); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); };
  }, [ref.current]);
}

const Arrow = ({ d }) => (
  <svg class="i" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d={d} /></svg>
);
export const Grip = () => (
  <svg class="i" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><circle cx="9" cy="6" r="1.5" /><circle cx="15" cy="6" r="1.5" /><circle cx="9" cy="12" r="1.5" /><circle cx="15" cy="12" r="1.5" /><circle cx="9" cy="18" r="1.5" /><circle cx="15" cy="18" r="1.5" /></svg>
);
export const Trash = () => <Arrow d="M3 6h18M8 6V4h8v2m-9 0 1 14h8l1-14M10 11v5m4-5v5" />;

// Move up and Move down for one row, named for the row. Never greyed: at an end the caller says so in the status line.
export function Moves({ name, onUp, onDown, disabled, children }) {
  return (
    <span class="sortable__moves">
      <button type="button" class="icon-btn" data-move="up" aria-label={`Move ${name} up`} disabled={disabled} onClick={onUp}><Arrow d="M12 19V5m-6 6 6-6 6 6" /></button>
      <button type="button" class="icon-btn" data-move="down" aria-label={`Move ${name} down`} disabled={disabled} onClick={onDown}><Arrow d="M12 5v14m-6-6 6 6 6-6" /></button>
      {children}
    </span>
  );
}

// An id's place after a move by one, kept inside the list.
export function movedIds(ids, id, to) {
  const from = ids.indexOf(id);
  if (from < 0) return ids;
  const out = ids.slice();
  out.splice(from, 1);
  out.splice(Math.max(0, Math.min(out.length, to)), 0, id);
  return out;
}
