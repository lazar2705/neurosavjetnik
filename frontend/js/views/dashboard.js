import { h, fmtDate, pill, daysAgo, URG_RANK } from '../util.js';
import { icon } from '../icons.js';
import { state, loadEpisodes, loadProfile } from '../store.js';
import { skeletonCards, empty } from '../ui/skeleton.js';
import { barChart } from '../ui/chart.js';
import { openDetail } from './detail.js';

function monthStats(eps) {
  const groups = {};
  for (const e of eps) {
    const key = e.when.slice(0, 7);
    if (!groups[key]) groups[key] = [];
    groups[key].push(e);
  }
  return Object.keys(groups).sort().reverse().slice(0, 6).map((key) => {
    const list = groups[key];
    const pains = list.filter((e) => e.has_headache && e.intensity).map((e) => e.intensity);
    const medDays = new Set(list.filter((e) => e.meds_taken && e.meds_taken.length).map((e) => e.when.slice(0, 10))).size;
    const avg = pains.length ? (pains.reduce((a, b) => a + b, 0) / pains.length).toFixed(1) : '—';
    return { label: key.slice(5) + '.' + key.slice(0, 4) + '.', count: list.length, avg, medDays };
  });
}

export default async function mount(root) {
  root.append(h('div', { class: 'page-head' }, h('div', null, h('h1', null, `Dobrodošli, ${state.user || ''}`), h('p', null, 'Pregled poslednjih 30 dana.')),
    h('a', { class: 'btn primary', href: '#/unos' }, icon('plus', 18), 'Novi unos')));
  const body = h('div', null, skeletonCards(2)); root.append(body);
  const [eps] = await Promise.all([loadEpisodes(), loadProfile().catch(() => null)]);
  body.replaceChildren();
  if (!eps.length) {
    body.append(empty({ icon: 'book', title: 'Dnevnik je prazan', text: 'Unesite prvu epizodu da biste dobili procjenu hitnosti, a poslije nekoliko unosa i obrasce i okidače.',
      actions: [{ label: 'Napravi prvi unos', href: '#/unos', primary: true }, { label: 'Pogledaj pravila', href: '#/pravila' }] }));
    return;
  }
  const last30 = eps.filter((e) => daysAgo(e.when) <= 30);
  const hl = last30.filter((e) => e.has_headache && e.intensity);
  const avg = hl.length ? (hl.reduce((s, e) => s + e.intensity, 0) / hl.length).toFixed(1) : '—';
  const max = hl.length ? Math.max(...hl.map((e) => e.intensity)) : '—';
  const medDays = new Set(last30.filter((e) => e.meds_taken?.length).map((e) => e.when.slice(0, 10))).size;
  const worst = eps.reduce((w, e) => (URG_RANK[e.urgency] > URG_RANK[w] ? e.urgency : w), 'rutinski');
  const medClass = medDays >= 15 ? 'bad' : medDays >= 10 ? 'warn' : 'good';
  const medText = { good: 'U granicama. Pazite da lijekove protiv bola ne uzimate prečesto.', warn: 'Približavate se granici od 10 dana mjesečno za triptane i kombinovane lijekove.', bad: 'Previše dana sa lijekom. Učestala upotreba može sama održavati glavobolju. Razgovarajte sa ljekarom.' }[medClass];
  const months = monthStats(eps);
  const stat = (v, l) => h('div', { class: 'card stat', style: 'margin:0' }, h('span', { class: 'v' }, v), h('span', { class: 'l' }, l));
  body.append(
    h('div', { class: 'grid cols-4', style: 'margin-bottom:1rem' }, stat(last30.length, 'epizoda (30 dana)'), stat(avg, 'prosječna jačina'), stat(max, 'najjači bol'), stat(medDays, 'dana sa lijekom')),
    worst !== 'rutinski' ? h('div', { class: `banner ${worst}`, role: 'status' }, h('strong', null, `U dnevniku postoji epizoda označena kao ${worst === 'hitno' ? 'hitna' : 'ubrzana'}.`), ' Ako je stanje aktuelno, javite se ljekaru (hitno: 112).') : '',
    h('section', { class: `card med-card ${medClass}`, 'aria-labelledby': 'med-h' }, h('h2', { id: 'med-h' }, 'Dani sa lijekom'),
      h('p', { class: 'med-num' }, h('strong', null, medDays), ' od posljednjih 30 dana'),
      h('div', { class: 'meter', role: 'img', 'aria-label': `${medDays} od 15 dana` }, h('i', { style: `width:${Math.min(100, Math.round(medDays / 15 * 100))}%` })),
      h('p', { class: 'hint' }, medText)),
    h('section', { class: 'card', 'aria-labelledby': 'chart-h' }, h('h2', { id: 'chart-h' }, 'Jačina bola'),
      barChart([...eps].slice(0, 30).reverse().map((e) => ({ label: fmtDate(e.when), short: e.when.slice(8, 10) + '.' + e.when.slice(5, 7), value: e.intensity || 0, urgency: e.urgency }))),
      h('p', { class: 'hint' }, 'Boja stubića označava hitnost epizode.')),
    h('section', { class: 'card', 'aria-labelledby': 'month-h' }, h('h2', { id: 'month-h' }, 'Po mjesecima'),
      h('table', { class: 'tbl' }, h('thead', null, h('tr', null, ['Mjesec', 'Epizoda', 'Prosječna jačina', 'Dana sa lijekom'].map((t) => h('th', null, t)))),
        h('tbody', null, months.map((m) => h('tr', null, h('td', null, m.label), h('td', null, m.count), h('td', null, m.avg), h('td', null, m.medDays)))))),
    h('section', { class: 'card', 'aria-labelledby': 'recent-h' }, h('div', { class: 'row between' }, h('h2', { id: 'recent-h' }, 'Posljednje epizode'), h('a', { href: '#/dnevnik' }, 'Cijeli dnevnik')),
      h('div', { class: 'list' }, eps.slice(0, 5).map((e) => h('button', { class: 'item', onclick: () => openDetail(e.id) },
        h('span', { class: 'd' }, fmtDate(e.when)), h('span', { class: 'score' }, e.has_headache ? e.intensity : '—'), h('span', { class: 'u' }, pill(e.urgency)),
        h('span', { class: 'desc' }, e.text || (e.meds_taken || []).map((m) => m.name).join(', ') || 'Bez opisa'), h('span', { class: 'go' }, icon('chevron', 18)))))));
}
