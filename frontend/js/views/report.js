import { h, fmtDate } from '../util.js';
import { icon } from '../icons.js';
import { api } from '../api.js';
import { pref } from '../store.js';
import { skeletonCards, empty } from '../ui/skeleton.js';
import { fail } from '../ui/toast.js';
import { renderRules } from './result.js';

export default async function mount(root) {
  let days = pref.get('report.days', 90);
  const sel = h('select', { class: 'input', 'aria-label': 'Period izvještaja', style: 'width:auto', onchange: () => { days = Number(sel.value); pref.set('report.days', days); load(); } },
    [30, 90, 180].map((d) => h('option', { value: d, selected: d === days }, `${d} dana`)));
  const out = h('div');
  root.append(h('div', { class: 'page-head no-print' }, h('div', null, h('h1', null, 'Izvještaj za ljekara'), h('p', null, 'Sažetak dnevnika koji možete odštampati ili sačuvati kao PDF.')),
    h('div', { class: 'row' }, sel, h('button', { class: 'btn primary', onclick: () => window.print() }, icon('printer', 16), 'Štampaj / PDF'))), out);
  const sec = (t, ...c) => h('section', { class: 'card flat', style: 'padding:var(--s4) 0;border-width:0 0 1px 0;border-radius:0' }, h('h2', null, t), ...c);
  async function load() {
    out.replaceChildren(skeletonCards(2));
    try {
      const r = await api.get('/report?days=' + days), p = r.profile;
      if (!r.episodes) { out.replaceChildren(empty({ icon: 'file', title: 'Nema podataka za izvještaj', text: 'U izabranom periodu nema epizoda. Dodajte unos ili probajte duži period.', actions: [{ label: 'Novi unos', href: '#/unos', primary: true }] })); return; }
      const list = (a, f) => a.length ? h('ul', null, a.map(f)) : h('p', { class: 'muted' }, 'Nema podataka.');
      out.replaceChildren(h('div', { class: 'card' }, h('h2', null, `Period: posljednjih ${r.period_days} dana`), h('p', { class: 'muted small' }, `Generisano: ${fmtDate(r.generated)}`),
        h('p', null, `Epizoda: `, h('strong', null, r.episodes), ', sa glavoboljom: ', h('strong', null, r.headache_episodes), r.avg_intensity != null ? [`. Prosječna jačina `, h('strong', null, r.avg_intensity), ', najveća ', h('strong', null, r.max_intensity), '/10.'] : '.'),
        h('p', null, `Starost: ${p.age ?? '—'}, pol: ${{ m: 'muški', z: 'ženski' }[p.sex] || '—'}${p.pregnant ? ', trudnoća' : ''}${p.immuno_cancer ? ', maligna bolest/oslabljen imunitet' : ''}.`),
        sec('Redovna terapija', list(r.regular_meds, (m) => h('li', null, `${m.name} ${m.dose || ''} ${m.started_on ? '(od ' + fmtDate(m.started_on, false) + ')' : ''}`))),
        sec('Lijekovi uzimani za epizode (broj dana)', list(Object.entries(r.meds_taken_days), ([k, v]) => h('li', null, `${k}: ${v}`))),
        r.warning_episodes.length ? sec('Epizode sa znacima upozorenja', list(r.warning_episodes, (w) => h('li', null, `${fmtDate(w.when)} ${w.text}`))) : null,
        sec('Obrasci (probni)', r.patterns.length ? renderRules(r.patterns) : h('p', { class: 'muted' }, 'Nema.')),
        sec('Mogući okidači', r.triggers.length ? renderRules(r.triggers) : h('p', { class: 'muted' }, 'Nema dovoljno podataka.')),
        sec('Lijekovi: nalazi', r.medication_findings.length ? renderRules(r.medication_findings) : h('p', { class: 'muted' }, 'Nema.')),
        sec('Pitanja za ljekara', h('ul', null, r.questions.map((q) => h('li', null, q)))),
        h('p', { class: 'hint' }, r.disclaimer)));
    } catch (e) { out.replaceChildren(); fail(e); }
  }
  load();
}
