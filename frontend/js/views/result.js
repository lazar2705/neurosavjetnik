import { h } from '../util.js';
import { icon } from '../icons.js';
import { pill } from '../util.js';

const HEAD = { hitno: 'HITNO', ubrzano: 'UBRZANO (u narednih 24–48 h)', rutinski: 'RUTINSKI' };
const STATUS = { live: 'uživo', cache: 'iz keša', timeout: 'istek vremena', 'nema podataka': 'nema podataka' };

export function renderRules(rules) {
  return rules.map((r) => h('div', { class: `rule ${r.urgency}` },
    h('div', { class: 't' }, `${r.id} · ${r.title} `, h('span', { class: 'pill neutral' }, `nivo ${r.level}`), ' ', pill(r.urgency)),
    h('div', null, r.text),
    r.facts?.length ? h('div', { class: 'facts' }, 'Na osnovu: ' + r.facts.join('; ')) : null,
    r.sources?.length ? h('div', { class: 'facts' }, 'Izvor: ' + r.sources.join(', ')) : null));
}

export function renderDrugs(drugs) {
  if (!drugs?.length) return null;
  return h('section', { class: 'card', 'aria-labelledby': 'drugs-h' }, h('h2', { id: 'drugs-h' }, 'Provjera lijekova (RxNorm + openFDA)'),
    drugs.map((d) => h('div', { class: 'stack', style: 'margin-bottom:1rem' },
      h('h3', null, d.name, h('span', { class: 'muted' }, ' → ' + (d.ingredients || []).join(', '))),
      d.known_alias ? null : h('div', { class: 'notice' }, 'Naziv nije u lokalnom rječniku; sastojak je pretpostavljen iz unosa. Provjerite sa farmaceutom.'),
      h('div', { class: 'row small muted' }, 'Izvori:', (d.status || []).flatMap((s) => Object.entries(s).map(([k, v]) => h('span', { class: 'pill neutral' }, `${k}: ${STATUS[v] || v}`)))),
      d.label_neuro?.length ? h('div', null, h('strong', null, 'Zvanično uputstvo (FDA) navodi:'), h('ul', null, d.label_neuro.map((t) => h('li', null, t.label_sr || t.term))))
        : h('p', { class: 'muted small' }, 'U dostupnom uputstvu nisu pronađeni neurološki neželjeni efekti ili podaci nisu dostupni.'),
      d.faers_neuro?.length ? h('div', null, h('strong', null, 'Prijavljeni neželjeni događaji (FAERS):'),
        h('table', { class: 'tbl' }, h('tbody', null, d.faers_neuro.map((t) => h('tr', null, h('td', null, t.label_sr || t.term), h('td', null, `${t.count} prijava`))))),
        h('p', { class: 'hint' }, 'Prijave ne dokazuju da je lijek uzrok.')) : null)));
}

export function renderAnalysis(a) {
  return h('div', { 'aria-live': 'polite' },
    a.timing_ms != null ? h('p', { class: 'hint', style: 'text-align:right' }, `Analiza (uključujući pozive ka API-jima): ${a.timing_ms} ms`) : null,
    h('div', { class: `banner ${a.urgency}`, role: a.urgency === 'hitno' ? 'alert' : 'status' }, h('h2', null, `${HEAD[a.urgency]}: ${a.headline}`), h('ul', null, a.actions.map((x) => h('li', null, x)))),
    a.extracted_terms?.length ? h('p', { class: 'small' }, 'Prepoznato u opisu: ', a.extracted_terms.map((t) => h('span', { class: 'chip plain', style: 'margin-right:.3rem' }, t.label))) : null,
    h('section', { class: 'card', 'aria-labelledby': 'rules-h' }, h('h2', { id: 'rules-h' }, 'Aktivirana pravila (objašnjenje)'),
      a.rules.length ? renderRules(a.rules) : h('p', { class: 'muted' }, 'Nijedno pravilo nije aktivirano.'),
      h('p', { class: 'hint' }, `Razmatrano epizoda: ${a.episodes_considered}`)),
    renderDrugs(a.drugs),
    h('p', { class: 'hint' }, icon('alert', 14), ' ', a.disclaimer));
}
