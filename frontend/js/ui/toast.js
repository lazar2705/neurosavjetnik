import { h, $ } from '../util.js';

/** Obavještenja: success/error/info; error ima role=alert, ostalo ide kroz aria-live region. */
export function toast(message, type = 'info', ms = 4200) {
  const root = $('#toasts');
  if (!root) return;
  const el = h('div', { class: `toast ${type}`, role: type === 'error' ? 'alert' : 'status' }, h('span', null, message),
    h('button', { 'aria-label': 'Zatvori obavještenje', onclick: () => el.remove() }, '×'));
  root.append(el);
  while (root.children.length > 4) root.firstElementChild.remove();
  if (ms) setTimeout(() => el.remove(), type === 'error' ? ms + 2500 : ms);
}
export const ok = (m) => toast(m, 'success');
export const fail = (e) => toast(e instanceof Error ? e.message : String(e), 'error');
