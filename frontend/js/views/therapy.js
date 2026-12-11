import { h, fmtDate, toLocalInput } from '../util.js';
import { icon } from '../icons.js';
import { api } from '../api.js';
import { state, set, loadProfile, invalidate } from '../store.js';
import { skeletonCards, empty } from '../ui/skeleton.js';
import { ok, fail } from '../ui/toast.js';
import { openModal, confirmDialog } from '../ui/modal.js';
import { renderDrugs } from './result.js';

export function showDrugCheck(name) {
  const body = h('div', { 'aria-busy': 'true' }, skeletonCards(1));
  const m = openModal({ title: `Provjera: ${name}`, content: body, footer: (close) => [h('button', { class: 'btn primary', onclick: () => close() }, 'Zatvori')] });
  api.get('/drug?name=' + encodeURIComponent(name)).then((d) => {
    const parts = d.parts || [];
    body.replaceChildren(h('p', { class: 'muted small' }, 'Podaci uživo iz RxNorm i openFDA (ili iz keša). Ne zamjenjuje savjet ljekara ili farmaceuta.'),
      renderDrugs([{ name: d.name, ingredients: d.ingredients, known_alias: d.known_alias, status: parts.map((x) => x.status),
        label_neuro: parts.flatMap((x) => x.label?.neuro || []), faers_neuro: parts.flatMap((x) => x.faers?.neuro || []).sort((a, b) => b.count - a.count).slice(0, 6) }]));
  }).catch((e) => { body.replaceChildren(h('div', { class: 'err' }, e.message)); }).finally(() => body.removeAttribute('aria-busy'));
}

export default async function mount(root) {
  const cleanupFns = [];
  root.append(h('div', { class: 'page-head' }, h('div', null, h('h1', null, 'Profil i terapija'), h('p', null, 'Podaci iz profila utiču na pravila (npr. starost, trudnoća).'))));
  const body = h('div', null, skeletonCards(2)); root.append(body);
  try { await loadProfile(true); } catch (e) { body.replaceChildren(); fail(e); return; }
  const p = state.profile;
  const year = new Date().getFullYear();
  const by = h('input', { class: 'input', id: 'by', type: 'number', inputmode: 'numeric', min: year - 120, max: year, value: p.birth_year ?? '', placeholder: 'npr. 1995', 'aria-describedby': 'by-e' }); const byErr = h('div', { class: 'err', id: 'by-e' });
  const ageHint = h('span', { class: 'hint' }, p.age != null ? `Starost: ${p.age}` : 'Starost se računa iz godine rođenja.');
  const sex = h('select', { class: 'input', id: 'sex' }, [...(p.sex ? [] : [['', 'Izaberite…']]), ['m', 'Muški'], ['z', 'Ženski']].map(([v, l]) => h('option', { value: v, selected: (p.sex || '') === v }, l)));
  const chk = (id, label, v) => { const i = h('input', { type: 'checkbox', id, checked: !!v }); return [i, h('label', { class: 'check' }, i, h('span', null, label))]; };
  const [preg, pregL] = chk('preg', 'Trudnoća ili babinje', p.pregnant), [imm, immL] = chk('imm', 'Maligna bolest ili oslabljen imunitet', p.immuno_cancer);
  const saved = h('p', { class: 'hint', role: 'status', 'aria-live': 'polite' }, 'Promjene se čuvaju automatski.');

  /** Automatsko čuvanje: svaka izmjena polja šalje se uz kratko kašnjenje; pri napuštanju ekrana čeka se završetak. */
  let timer = null, pending = false, inflight = Promise.resolve();
  const collect = () => ({ birth_year: by.value === '' ? null : Number(by.value), ...(sex.value ? { sex: sex.value } : {}), pregnant: sex.value === 'z' && preg.checked, immuno_cancer: imm.checked });
  function valid() {
    byErr.textContent = ''; by.removeAttribute('aria-invalid');
    if (by.value === '') return true;
    const y = Number(by.value);
    if (!Number.isInteger(y) || y < year - 120 || y > year) { byErr.textContent = `Godina rođenja mora biti između ${year - 120} i ${year}.`; by.setAttribute('aria-invalid', 'true'); return false; }
    return true;
  }
  function flush() {
    clearTimeout(timer); if (!pending) return inflight; pending = false;
    if (!valid()) { saved.textContent = 'Nije sačuvano: ispravite godinu rođenja.'; return inflight; }
    saved.textContent = 'Čuvanje…';
    inflight = api.put('/profile', collect()).then((r) => { set({ profile: r.profile }); ageHint.textContent = r.profile.age != null ? `Starost: ${r.profile.age}` : ''; saved.textContent = 'Sačuvano automatski ✓'; })
      .catch((e) => { saved.textContent = 'Čuvanje nije uspjelo.'; fail(e); });
    return inflight;
  }
  const schedule = () => { pending = true; saved.textContent = 'Izmjene se čuvaju…'; clearTimeout(timer); timer = setTimeout(flush, 700); };
  const syncPreg = () => { pregL.hidden = sex.value !== 'z'; if (sex.value !== 'z') preg.checked = false; };
  syncPreg(); sex.addEventListener('change', syncPreg);
  for (const el of [by, sex, preg, imm]) el.addEventListener(el.type === 'number' ? 'input' : 'change', schedule);
  by.addEventListener('blur', () => { if (pending) flush(); });
  const profileForm = h('form', { class: 'stack', novalidate: true, onsubmit: (e) => { e.preventDefault(); pending = true; flush().then(() => ok('Profil je sačuvan.')); } },
    h('div', { class: 'grid cols-2' }, h('div', { class: 'field' }, h('label', { for: 'by' }, 'Godina rođenja'), by, byErr, ageHint), h('div', { class: 'field' }, h('label', { for: 'sex' }, 'Pol'), sex)),
    h('div', { class: 'checks' }, pregL, immL), saved);
  cleanupFns.push(() => { if (pending) flush(); });

  const medList = h('div', { class: 'list' });
  const name = h('input', { class: 'input', id: 'mn', placeholder: 'npr. Topamax', maxlength: 60, autocomplete: 'off', 'aria-describedby': 'mn-e' }), dose = h('input', { class: 'input', id: 'md', placeholder: 'Doza (npr. 50 mg)', maxlength: 60 });
  const start = h('input', { class: 'input', id: 'ms', type: 'date', max: new Date().toISOString().slice(0, 10), 'aria-label': 'Datum početka' }); const mnErr = h('div', { class: 'err', id: 'mn-e' });
  async function markTaken(medName) {
    const episode = { when: toLocalInput() + ':00', has_headache: false, intensity: 0, text: 'Evidencija uzimanja lijeka', meds_taken: [{ name: medName }] };
    try { await api.post('/analyze', { episode, save: true }); invalidate(); ok(`Upisano u dnevnik: ${medName}.`); } catch (e) { fail(e); }
  }
  async function drawMeds() {
    medList.replaceChildren();
    if (!state.meds.length) { medList.append(empty({ icon: 'pill', title: 'Nema unijete terapije', text: 'Dodajte lijekove koje redovno uzimate. Sistem ih provjerava u FDA bazi i povezuje sa epizodama.' })); return; }
    medList.append(...state.meds.map((m) => h('div', { class: 'item', style: 'grid-template-columns:1fr auto;cursor:default' },
      h('div', null, h('strong', null, m.name), h('div', { class: 'muted small' }, [m.dose, m.started_on ? 'od ' + fmtDate(m.started_on, false) : ''].filter(Boolean).join(' · ') || 'bez doze')),
      h('div', { class: 'row' }, h('button', { class: 'btn sm primary', title: 'Upisuje u dnevnik da ste danas uzeli ovaj lijek', onclick: () => markTaken(m.name) }, 'Uzeo/la sam'), h('button', { class: 'btn sm', onclick: () => showDrugCheck(m.name) }, 'Provjeri'),
        h('button', { class: 'btn sm danger', 'aria-label': `Ukloni ${m.name}`, onclick: async () => {
          if (!(await confirmDialog({ title: 'Ukloniti lijek?', message: `${m.name} će biti uklonjen iz redovne terapije.`, confirmText: 'Ukloni', danger: true }))) return;
          try { await api.del('/meds/' + m.id); set({ meds: await api.get('/meds') }); drawMeds(); ok('Lijek je uklonjen.'); } catch (e) { fail(e); } } }, icon('trash', 16))))));
  }
  const addForm = h('form', { novalidate: true, class: 'stack', onsubmit: async (e) => {
    e.preventDefault(); mnErr.textContent = ''; name.removeAttribute('aria-invalid');
    if (name.value.trim().length < 2) { mnErr.textContent = 'Unesite naziv lijeka (najmanje 2 znaka).'; name.setAttribute('aria-invalid', 'true'); name.focus(); return; }
    try { await api.post('/meds', { name: name.value.trim(), dose: dose.value.trim(), started_on: start.value }); set({ meds: await api.get('/meds') }); name.value = dose.value = start.value = ''; drawMeds(); ok('Lijek je dodat.'); } catch (er) { fail(er); }
  } }, h('div', { class: 'grid cols-3' }, h('div', { class: 'field' }, h('label', { for: 'mn' }, 'Naziv'), name, mnErr), h('div', { class: 'field' }, h('label', { for: 'md' }, 'Doza'), dose), h('div', { class: 'field' }, h('label', { for: 'ms' }, 'Početak uzimanja'), start)),
    h('div', { class: 'row' }, h('button', { class: 'btn primary', type: 'submit' }, icon('plus', 16), 'Dodaj'), h('button', { class: 'btn', type: 'button', onclick: () => { if (name.value.trim().length < 2) { mnErr.textContent = 'Upišite naziv za provjeru.'; name.focus(); } else showDrugCheck(name.value.trim()); } }, 'Samo provjeri lijek')));
  body.replaceChildren(h('section', { class: 'card', 'aria-labelledby': 'p-h' }, h('h2', { id: 'p-h' }, 'Profil'), profileForm),
    h('section', { class: 'card', 'aria-labelledby': 't-h' }, h('h2', { id: 't-h' }, 'Redovna terapija'), medList, h('hr', { style: 'border:0;border-top:1px solid var(--border);margin:1.2rem 0' }), addForm));
  drawMeds();
  return () => cleanupFns.forEach((f) => f());
}
