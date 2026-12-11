import { h, $, $$ } from './util.js';
import { icon } from './icons.js';
import { state } from './store.js';
import { pref } from './store.js';
import { openModal } from './ui/modal.js';

export const NAV = [
  ['#/', 'Pregled', 'home'], ['#/unos', 'Novi unos', 'plus'], ['#/dnevnik', 'Dnevnik', 'book'], ['#/terapija', 'Profil i terapija', 'pill'],
  ['#/izvjestaj', 'Izvještaj za ljekara', 'file'], ['#/pravila', 'Pravila i izvori', 'shield'], ['#/o-aplikaciji', 'O aplikaciji', 'info'], ['#/nalog', 'Nalog', 'user'],
];
const mq = window.matchMedia('(prefers-color-scheme: dark)');
const isDark = () => (document.documentElement.dataset.theme ? document.documentElement.dataset.theme === 'dark' : mq.matches);

export function toggleTheme() {
  const next = isDark() ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  pref.set('theme', next);
  paintTheme();
}
function paintTheme() {
  const b = $('#theme-btn'); if (!b) return;
  b.replaceChildren(icon(isDark() ? 'sun' : 'moon'));
  b.setAttribute('aria-label', isDark() ? 'Svijetli režim' : 'Tamni režim');
  b.title = b.getAttribute('aria-label');
}

export function setDrawer(open) {
  document.body.classList.toggle('drawer-open', open);
  $('#burger')?.setAttribute('aria-expanded', String(open));
}

export function showShortcuts() {
  const rows = [['N', 'Novi unos'], ['D', 'Dnevnik'], ['/', 'Pretraga u dnevniku'], ['Ctrl + Enter', 'Pošalji / analiziraj u formi'], ['Esc', 'Zatvori prozor ili meni'], ['?', 'Ova lista prečica']];
  openModal({ title: 'Tastaturne prečice', small: true, content: h('dl', { class: 'kv' }, rows.flatMap(([k, d]) => [h('dt', null, h('kbd', null, k)), h('dd', null, d)])) });
}

export function renderShell() {
  const app = $('#app');
  const nav = h('nav', { class: 'nav', 'aria-label': 'Glavna navigacija' }, NAV.map(([href, label, ic]) => h('a', { href, dataset: { route: href } }, icon(ic), label)));
  nav.addEventListener('click', () => setDrawer(false));
  const sidebar = h('aside', { class: 'sidebar', id: 'sidebar' },
    h('a', { class: 'brand', href: '#/' }, h('span', { class: 'logo' }, icon('pulse', 20)), 'NeuroSavjetnik'), nav,
    h('div', { class: 'foot' }, 'Edukativna podrška. Ne zamjenjuje ljekara. Hitno: 112.'));
  const top = h('header', { class: 'topbar' },
    h('button', { id: 'burger', class: 'btn ghost icon burger', 'aria-label': 'Otvori meni', 'aria-controls': 'sidebar', 'aria-expanded': 'false', onclick: () => setDrawer(true) }, icon('menu')),
    h('span', { class: 'brand-mobile small muted', id: 'crumb' }), h('span', { class: 'spacer' }),
    h('button', { class: 'btn ghost icon', id: 'kbd-btn', 'aria-label': 'Prečice na tastaturi', title: 'Prečice (?)', onclick: showShortcuts }, icon('keyboard')),
    h('button', { class: 'btn ghost icon', id: 'theme-btn', onclick: toggleTheme }),
    h('button', { class: 'btn ghost icon usermenu', id: 'logout-btn', 'aria-label': 'Odjavi se', title: 'Odjavi se', onclick: () => window.dispatchEvent(new Event('auth:logout')) }, icon('logout')));
  app.replaceChildren(h('div', { class: 'shell' }, sidebar, h('div', { class: 'main-col' }, top, h('main', { id: 'view', tabindex: '-1' }))), h('div', { class: 'backdrop', onclick: () => setDrawer(false) }));
  mq.addEventListener?.('change', paintTheme);
  paintTheme();
}

export function markAuth(loggedIn) { document.body.classList.toggle('noauth', !loggedIn); }
export function markRoute(path) {
  $$('.nav a').forEach((a) => { if (a.dataset.route === path) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
}
