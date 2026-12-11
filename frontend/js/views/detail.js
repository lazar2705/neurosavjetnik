import { h, fmtDate, pill } from '../util.js';
import { api } from '../api.js';
import { invalidate } from '../store.js';
import { openModal, confirmDialog } from '../ui/modal.js';
import { ok, fail } from '../ui/toast.js';
import { skeletonCards } from '../ui/skeleton.js';
import { LABELS, NUMBERS, ENUMS, enumLabel } from '../data.js';
import { renderAnalysis } from './result.js';
import { go } from '../router.js';

const changed = () => { invalidate(); window.dispatchEvent(new Event('episodes:changed')); };

/** Modal sa detaljima epizode: ponovna analiza, uređivanje (vodi na formu) i brisanje uz potvrdu. */
export async function openDetail(id) {
  let data;
  const m = openModal({ title: 'Detalji epizode', content: skeletonCards(1), footer: () => [] });
  try { data = await api.get('/episodes/' + id); } catch (e) { m.close(); fail(e); return; }
  const d = data.data;
  const rows = [['Datum', fmtDate(data.when)], ['Hitnost', pill(data.urgency)]];
  for (const [k, spec] of Object.entries(NUMBERS)) if (d[k] != null) rows.push([spec.label, String(d[k])]);
  for (const k of Object.keys(ENUMS)) if (d[k] && d[k] !== 'nema') rows.push([ENUMS[k].label, enumLabel(k, d[k])]);
  const flags = Object.keys(LABELS).filter((k) => d[k]);
  if (flags.length) rows.push(['Označeno', h('ul', { style: 'margin:0;padding-left:1.1rem' }, flags.map((k) => h('li', null, LABELS[k])))]);
  if (d.meds_taken?.length) rows.push(['Uzeti lijekovi', d.meds_taken.map((x) => x.name).join(', ')]);
  if (d.text) rows.push(['Opis', d.text]);
  if (data.rule_ids.length) rows.push(['Pravila upozorenja', data.rule_ids.join(', ')]);
  const out = h('div', { class: 'stack' });
  m.body.replaceChildren(h('dl', { class: 'kv' }, rows.flatMap(([k, v]) => [h('dt', null, k), h('dd', null, v)])), out);
  const foot = m.el.querySelector('footer') || m.el.appendChild(h('footer'));
  const reBtn = h('button', { class: 'btn', onclick: async () => {
    reBtn.disabled = true;
    try { const r = await api.put('/episodes/' + id, { episode: d }); changed(); out.replaceChildren(h('hr'), renderAnalysis(r.analysis)); ok('Epizoda je ponovo analizirana.'); }
    catch (e) { fail(e); } finally { reBtn.disabled = false; }
  } }, 'Ponovo analiziraj');
  foot.replaceChildren(
    h('button', { class: 'btn danger', onclick: async () => {
      if (!(await confirmDialog({ title: 'Obrisati epizodu?', message: `Epizoda od ${fmtDate(data.when)} biće trajno obrisana.`, confirmText: 'Obriši', danger: true }))) return;
      try { await api.del('/episodes/' + id); changed(); m.close(); ok('Epizoda je obrisana.'); } catch (e) { fail(e); }
    } }, 'Obriši'),
    reBtn, h('button', { class: 'btn primary', onclick: () => { m.close(); go('#/unos/' + id); } }, 'Uredi'));
}
