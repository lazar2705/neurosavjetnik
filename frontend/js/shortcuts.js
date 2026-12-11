import { $ } from './util.js';
import { auth } from './api.js';
import { go } from './router.js';
import { showShortcuts, setDrawer } from './shell.js';

/** Globalne prečice; ne rade dok korisnik kuca u polju ni dok je otvoren modal. */
export function initShortcuts() {
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { if (document.body.classList.contains('drawer-open')) setDrawer(false); return; }
    const t = e.target;
    const typing = t instanceof HTMLElement && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName));
    if (typing || e.ctrlKey || e.metaKey || e.altKey || $('.modal-back')) return;
    if (e.key === '?') { e.preventDefault(); showShortcuts(); return; }
    if (!auth.token) return;
    if (e.key.toLowerCase() === 'n') { e.preventDefault(); go('#/unos'); }
    else if (e.key.toLowerCase() === 'd') { e.preventDefault(); go('#/dnevnik'); }
    else if (e.key === '/') { const s = $('#q'); if (s) { e.preventDefault(); s.focus(); } else { e.preventDefault(); go('#/dnevnik'); } }
  });
}
