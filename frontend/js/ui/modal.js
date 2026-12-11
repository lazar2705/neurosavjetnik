import { h, $, $$ } from '../util.js';
import { icon } from '../icons.js';

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
let stack = 0;

/**
 * Modal sa hvatanjem fokusa, Escape-om, klikom na pozadinu i vraćanjem fokusa.
 * content: Node | (close)=>Node. footer: (close)=>Node[] . Vraća {close, el, body}.
 */
export function openModal({ title, content, footer, small = false, onClose } = {}) {
  const opener = document.activeElement;
  const id = 'm' + (++stack);
  let closed = false;
  const body = h('div', { class: 'body' });
  const close = (result) => {
    if (closed) return; closed = true;
    document.removeEventListener('keydown', onKey, true);
    back.remove();
    if (!$('.modal-back')) document.body.style.overflow = '';
    opener?.focus?.();
    onClose?.(result);
  };
  const head = h('header', null, h('h2', { id: id + 't' }, title), h('button', { class: 'btn ghost icon', 'aria-label': 'Zatvori', onclick: () => close() }, icon('x')));
  const modal = h('div', { class: 'modal' + (small ? ' sm' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': id + 't' }, head, body);
  body.append(typeof content === 'function' ? content(close) : content);
  if (footer) modal.append(h('footer', null, footer(close)));
  const back = h('div', { class: 'modal-back', onmousedown: (e) => { if (e.target === back) close(); } }, modal);
  function onKey(e) {
    if (e.key === 'Escape') { e.stopPropagation(); close(); return; }
    if (e.key !== 'Tab') return;
    const f = $$(FOCUSABLE, modal).filter((x) => x.offsetParent !== null);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  document.addEventListener('keydown', onKey, true);
  document.body.style.overflow = 'hidden';
  $('#modal-root').append(back);
  (body.querySelector('[autofocus]') || $$(FOCUSABLE, body)[0] || head.querySelector('button')).focus();
  return { close, el: modal, body };
}

/** Potvrda opasne radnje; vraća Promise<boolean>. */
export function confirmDialog({ title, message, confirmText = 'Potvrdi', danger = false }) {
  return new Promise((resolve) => {
    let decided = false;
    const done = (v, close) => { decided = true; resolve(v); close(); };
    openModal({
      title, small: true, content: h('p', null, message),
      footer: (close) => [
        h('button', { class: 'btn', onclick: () => done(false, close) }, 'Odustani'),
        h('button', { class: 'btn ' + (danger ? 'danger solid' : 'primary'), autofocus: true, onclick: () => done(true, close) }, confirmText),
      ],
      onClose: () => { if (!decided) resolve(false); },
    });
  });
}
