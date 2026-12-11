import { h, $, debounce, norm, fmtDate, pill, daysAgo, URG_RANK } from '../util.js';
import { icon } from '../icons.js';
import { api, auth } from '../api.js';
import { pref, loadEpisodes, invalidate } from '../store.js';
import { skeletonList, empty } from '../ui/skeleton.js';
import { ok, fail } from '../ui/toast.js';
import { confirmDialog } from '../ui/modal.js';
import { openDetail } from './detail.js';
import { renderAnalysis } from './result.js';

const PAGE = 20;
const SORTS = { new: 'Najnovije', old: 'Najstarije', pain: 'Najjači bol', urg: 'Najveća hitnost' };

/** Pretraga, filteri i sortiranje liste epizoda. */
export function applyFilters(eps, { q, urg, range, sort, from, to }) {
  const nq = norm(q).trim();
  let r = eps.filter((e) => (!urg || e.urgency === urg) && (!range || daysAgo(e.when) <= Number(range)));
  if (from) r = r.filter((e) => e.when.slice(0, 10) >= from);
  if (to) r = r.filter((e) => e.when.slice(0, 10) <= to);
  if (nq) r = r.filter((e) => norm([e.text, (e.meds_taken || []).map((m) => m.name).join(' '), e.when, fmtDate(e.when), e.urgency, e.side, e.vertigo_type].join(' ')).includes(nq));
  const cmp = { new: (a, b) => b.when.localeCompare(a.when), old: (a, b) => a.when.localeCompare(b.when), pain: (a, b) => (b.intensity || 0) - (a.intensity || 0), urg: (a, b) => URG_RANK[b.urgency] - URG_RANK[a.urgency] || b.when.localeCompare(a.when) }[sort] || (() => 0);
  return r.sort(cmp);
}

export default async function mount(root) {
  const flt = { q: '', urg: pref.get('f.urg', ''), range: pref.get('f.range', ''), sort: pref.get('f.sort', 'new'), from: '', to: '' };
  let all = [], shown = PAGE;
  const q = h('input', { class: 'input', id: 'q', type: 'search', placeholder: 'Pretraga: opis, lijek, datum…  ( / )', 'aria-label': 'Pretraga dnevnika', autocomplete: 'off' });
  const sel = (id, label, opts, key) => { const s = h('select', { class: 'input', id, 'aria-label': label, onchange: () => { flt[key] = s.value; pref.set('f.' + key, s.value); shown = PAGE; draw(); } }, opts.map(([v, l]) => h('option', { value: v, selected: flt[key] === v }, l))); return s; };
  const urg = sel('f-urg', 'Filter po hitnosti', [['', 'Sva hitnost'], ['hitno', 'Hitno'], ['ubrzano', 'Ubrzano'], ['rutinski', 'Rutinski']], 'urg');
  const range = sel('f-range', 'Period', [['', 'Cijeli period'], ['7', '7 dana'], ['30', '30 dana'], ['90', '90 dana']], 'range');
  const sort = sel('f-sort', 'Sortiranje', Object.entries(SORTS), 'sort');
  const dateIn = (id, label, key) => h('input', { class: 'input', id, type: 'date', 'aria-label': label, title: label, onchange: (e) => { flt[key] = e.target.value; shown = PAGE; draw(); } });
  const from = dateIn('f-from', 'Od datuma', 'from'), to = dateIn('f-to', 'Do datuma', 'to');
  const dateBox = (text, input) => h('label', { class: 'datef' }, h('span', { class: 'small muted' }, text), input);
  const count = h('p', { class: 'muted small', 'aria-live': 'polite' });
  const list = h('div', { class: 'list' }); const more = h('div', { class: 'row', style: 'justify-content:center;margin-top:1rem' });
  const analysis = h('div'); const menu = h('div', { class: 'row' });
  const reset = () => { Object.assign(flt, { q: '', urg: '', range: '', from: '', to: '' }); q.value = ''; urg.value = ''; range.value = ''; from.value = ''; to.value = ''; pref.set('f.urg', ''); pref.set('f.range', ''); shown = PAGE; draw(); };

  const exportData = async () => {
    try { const res = await api.raw('/export'); if (!res.ok) throw new Error('Izvoz nije uspio.'); const b = await res.blob(); const a = h('a', { href: URL.createObjectURL(b), download: 'neurosavjetnik.json' }); document.body.append(a); a.click(); a.remove(); ok('Podaci su izvezeni.'); } catch (e) { fail(e); }
  };
  const exportCsv = () => {
    const rows = applyFilters(all, flt);
    if (!rows.length) return fail(new Error('Nema epizoda za izvoz.'));
    const cell = (v) => '"' + String(v ?? '').replace(/"/g, '""') + '"';
    const lines = [['Datum', 'Jačina', 'Trajanje (min)', 'Hitnost', 'Lijekovi', 'Opis'].map(cell).join(';')];
    for (const e of rows) {
      lines.push([fmtDate(e.when), e.has_headache ? e.intensity : '', e.duration_min, e.urgency, (e.meds_taken || []).map((m) => m.name).join(', '), e.text].map(cell).join(';'));
    }
    const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const a = h('a', { href: URL.createObjectURL(blob), download: 'dnevnik.csv' });
    document.body.append(a); a.click(); a.remove();
    ok(`Preuzeto epizoda: ${rows.length}.`);
  };
  menu.append(
    h('button', { class: 'btn', onclick: async (e) => { const btn = e.currentTarget; btn.disabled = true; analysis.replaceChildren(skeletonList(2)); try { analysis.replaceChildren(renderAnalysis(await api.get('/diary-analysis'))); analysis.scrollIntoView({ behavior: 'smooth' }); } catch (er) { analysis.replaceChildren(); fail(er); } btn.disabled = false; } }, icon('pulse', 16), 'Analiza dnevnika'),
    h('button', { class: 'btn', onclick: exportCsv }, icon('download', 16), 'Preuzmi CSV'),
    h('button', { class: 'btn', onclick: exportData }, icon('download', 16), 'Izvezi sve (JSON)'),
    h('button', { class: 'btn', title: 'Dodaje 6 primjera epizoda označenih [DEMO]', onclick: async () => { try { await api.post('/demo-episodes'); await refresh(); ok('Dodato je 6 demo epizoda.'); } catch (e) { fail(e); } } }, 'Dodaj demo'),
    h('button', { class: 'btn danger', onclick: async () => { if (!(await confirmDialog({ title: 'Ukloniti demo epizode?', message: 'Biće obrisane samo epizode označene sa [DEMO].', confirmText: 'Ukloni', danger: true }))) return; try { const r = await api.del('/demo-episodes'); await refresh(); ok(`Uklonjeno: ${r.deleted}.`); } catch (e) { fail(e); } } }, 'Ukloni demo'));

  function draw() {
    const res = applyFilters(all, flt);
    count.textContent = all.length ? `Prikazano ${Math.min(shown, res.length)} od ${res.length} (ukupno ${all.length})` : '';
    list.replaceChildren(); more.replaceChildren();
    if (!all.length) { list.append(empty({ icon: 'book', title: 'Dnevnik je prazan', text: 'Dodajte prvu epizodu ili isprobajte demo epizode da vidite obrasce.', actions: [{ label: 'Novi unos', href: '#/unos', primary: true }] })); return; }
    if (!res.length) { list.append(empty({ icon: 'search', title: 'Nema rezultata', text: 'Nijedna epizoda ne odgovara pretrazi ili filterima.', actions: [{ label: 'Poništi filtere', onClick: reset, primary: true }] })); return; }
    list.append(...res.slice(0, shown).map((e) => h('button', { class: 'item', onclick: () => openDetail(e.id), 'aria-label': `Epizoda ${fmtDate(e.when)}, jačina ${e.intensity ?? 0}, ${e.urgency}. Otvori detalje.` },
      h('span', { class: 'd' }, fmtDate(e.when)), h('span', { class: 'score' }, e.has_headache ? e.intensity : '—'), h('span', { class: 'u' }, pill(e.urgency)),
      h('span', { class: 'desc' }, e.text || (e.meds_taken || []).map((m) => m.name).join(', ') || 'Bez opisa'), h('span', { class: 'go' }, icon('chevron', 18)))));
    if (res.length > shown) more.append(h('button', { class: 'btn', onclick: () => { shown += PAGE; draw(); } }, `Prikaži još (${res.length - shown})`));
  }
  async function refresh() { invalidate(); all = await loadEpisodes(true); draw(); }

  q.addEventListener('input', debounce(() => { flt.q = q.value; shown = PAGE; draw(); }, 200));
  q.addEventListener('keydown', (e) => { if (e.key === 'Escape' && q.value) { q.value = ''; flt.q = ''; draw(); e.stopPropagation(); } });
  const onChange = () => { loadEpisodes(true).then((e) => { all = e; draw(); }).catch(fail); };
  window.addEventListener('episodes:changed', onChange);

  root.append(h('div', { class: 'page-head' }, h('div', null, h('h1', null, 'Dnevnik'), h('p', null, 'Sve epizode na jednom mjestu.')), h('a', { class: 'btn primary', href: '#/unos' }, icon('plus', 18), 'Novi unos')),
    h('div', { class: 'toolbar', role: 'search' }, h('div', { class: 'search' }, icon('search', 18), q), urg, range, sort, dateBox('Od', from), dateBox('Do', to)), count, list, more, h('div', { class: 'no-print', style: 'margin-top:1.5rem' }, menu), analysis);
  list.append(skeletonList());
  try { all = await loadEpisodes(); } catch (e) { list.replaceChildren(); fail(e); return; }
  draw();
  return () => window.removeEventListener('episodes:changed', onChange);
}
