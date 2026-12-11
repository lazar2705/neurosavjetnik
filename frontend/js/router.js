import { $, clear } from './util.js';
import { auth } from './api.js';
import { markRoute, setDrawer } from './shell.js';
import { skeletonCards } from './ui/skeleton.js';
import { fail } from './ui/toast.js';

/** Hash router sa lijenim učitavanjem ekrana (dynamic import). */
const ROUTES = {
  '': ['./views/dashboard.js', 'Pregled', true], unos: ['./views/entry.js', 'Novi unos', true], dnevnik: ['./views/diary.js', 'Dnevnik', true],
  terapija: ['./views/therapy.js', 'Profil i terapija', true], izvjestaj: ['./views/report.js', 'Izvještaj za ljekara', true],
  pravila: ['./views/rules.js', 'Pravila i izvori', false], 'o-aplikaciji': ['./views/about.js', 'O aplikaciji', false], nalog: ['./views/account.js', 'Nalog', true], prijava: ['./views/login.js', 'Prijava', false],
};
let cleanup = null, token = 0;

export const go = (hash) => { if (location.hash === hash) render(); else location.hash = hash; };

export async function render() {
  const [, seg = '', ...rest] = location.hash.replace(/^#/, '').split('/');
  let key = seg in ROUTES ? seg : '';
  if (ROUTES[key][2] && !auth.token) { go('#/prijava'); return; }
  if (key === 'prijava' && auth.token) { go('#/'); return; }
  const my = ++token;
  try { cleanup?.(); } catch { /* ignore */ }
  cleanup = null;
  const root = clear($('#view'));
  root.append(skeletonCards(2));
  markRoute(key ? '#/' + key : '#/');
  setDrawer(false);
  document.title = `${ROUTES[key][1]} · NeuroSavjetnik`;
  const crumb = $('#crumb'); if (crumb) crumb.textContent = ROUTES[key][1];
  try {
    const mod = await import(ROUTES[key][0]);
    if (my !== token) return;
    clear(root);
    cleanup = (await mod.default(root, { params: rest })) || null;
    if (my !== token) { cleanup?.(); cleanup = null; return; }
    root.querySelector('h1')?.setAttribute('tabindex', '-1');
    root.querySelector('h1')?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  } catch (e) {
    if (my !== token) return;
    clear(root); fail(e);
  }
}
export const start = () => { window.addEventListener('hashchange', render); render(); };
