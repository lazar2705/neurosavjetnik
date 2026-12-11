import { h } from '../util.js';
import { icon } from '../icons.js';
import { api, auth } from '../api.js';
import { skeletonCards } from '../ui/skeleton.js';
import { fail } from '../ui/toast.js';

export default async function mount(root) {
  root.append(h('div', { class: 'page-head' }, h('div', null, h('h1', null, 'Pravila i izvori'), h('p', null, 'Transparentnost: svaki zaključak možete pratiti do pravila i izvora.')), auth.token ? null : h('a', { class: 'btn', href: '#/prijava' }, 'Prijava')));
  const body = h('div', null, skeletonCards(2)); root.append(body);
  let r; try { r = await api.get('/rules'); } catch (e) { body.replaceChildren(); fail(e); return; }
  const status = h('div', { class: 'stack', 'aria-live': 'polite' });
  const btn = h('button', { class: 'btn', onclick: async () => {
    btn.disabled = true; status.replaceChildren(h('p', { class: 'muted' }, 'Provjera…'));
    try { const j = await api.get('/sources-status'); status.replaceChildren(...j.sources.map((x) => h('div', { class: 'row' }, h('strong', null, x.name), h('span', { class: 'pill ' + (x.status === 'ok' ? 'rutinski' : 'hitno') }, x.status === 'ok' ? 'dostupno' : x.status), h('span', { class: 'muted small' }, `${x.ms} ms`)))); }
    catch (e) { status.replaceChildren(); fail(e); } finally { btn.disabled = false; }
  } }, icon('refresh', 16), 'Provjeri dostupnost izvora');
  body.replaceChildren(
    h('div', { class: 'notice' }, r.disclaimer),
    h('section', { class: 'card', style: 'margin-top:1rem' }, h('h2', null, 'Kako radi'), h('p', null, 'Ekspertski sistem zasnovan na pravilima (IF–THEN, unaprijedno zaključivanje). Pravila su probna i traže pregled ljekara. Podaci o lijekovima dolaze uživo iz javnih API-ja RxNorm (U.S. National Library of Medicine) i openFDA (zvanična uputstva i prijave FAERS).'), h('div', { class: 'row' }, btn), status),
    ...r.levels.map((l) => h('section', { class: 'card' }, h('h2', null, `Nivo ${l.level}: ${l.title}`), h('ul', null, l.rules.map((x) => h('li', null, x))))),
    h('section', { class: 'card' }, h('h2', null, 'Izvori'), h('ul', null, Object.entries(r.sources).map(([k, s]) => h('li', null, h('strong', null, k), ': ', s.title, ' ', s.url ? h('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer' }, '(link)') : null, ' ', h('span', { class: 'pill neutral' }, s.verified ? 'provjereno' : 'nije nezavisno provjereno'))))));
}
