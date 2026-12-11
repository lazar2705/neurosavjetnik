import { h, $, $$, debounce, toLocalInput } from '../util.js';
import { icon } from '../icons.js';
import { api } from '../api.js';
import { pref, invalidate } from '../store.js';
import { ok, fail, toast } from '../ui/toast.js';
import { skeletonCards } from '../ui/skeleton.js';
import { RED_FLAGS, SYMPTOMS, TRIGGERS, NUMBERS, ENUMS, BOOL_KEYS } from '../data.js';
import { renderAnalysis } from './result.js';
import { go } from '../router.js';

const STEPS = ['Znaci upozorenja', 'Glavobolja i vrtoglavica', 'Okidači, lijekovi, opis'];
const blank = () => ({ when: toLocalInput(), intensity: 0, meds: [], text: '', save: true });

export default async function mount(root, { params }) {
  const editId = params[0] ? Number(params[0]) : null;
  let f = blank(), step = 0, extractSeq = 0;
  const cleanups = [];

  if (editId) {
    root.append(skeletonCards(2));
    try {
      const r = await api.get('/episodes/' + editId);
      f = { ...blank(), ...r.data, when: (r.data.when || r.when).slice(0, 16), meds: (r.data.meds_taken || []).map((m) => m.name), text: r.data.text || '', save: true };
    } catch (e) { fail(e); go('#/dnevnik'); return; }
    root.replaceChildren();
  } else {
    const draft = pref.get('draft', null);
    if (draft?.f) { f = { ...blank(), ...draft.f }; step = Math.min(draft.step || 0, 2); toast('Vraćen je nesačuvani nacrt unosa.', 'info'); }
  }
  const saveDraft = debounce(() => { if (!editId) pref.set('draft', { f, step }); }, 400);
  const dirty = () => saveDraft();

  const head = h('div', { class: 'page-head' }, h('div', null, h('h1', null, editId ? 'Uređivanje epizode' : 'Novi unos'), h('p', null, 'Unesite šta se dešava ili se desilo. Pravila provjeravaju znake upozorenja, obrasce i lijekove.')),
    editId ? null : h('button', { class: 'btn ghost sm', type: 'button', onclick: () => { pref.del('draft'); f = blank(); step = 0; draw(); toast('Nacrt je odbačen.'); } }, 'Odbaci nacrt'));
  const stepper = h('ol', { class: 'steps', 'aria-label': 'Koraci' });
  const panel = h('div', { id: 'panel' });
  const result = h('div', { id: 'result', class: 'hidden' });
  const form = h('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); next(); } }, stepper, panel);
  const card = h('div', { class: 'card' }, form);
  root.append(head, card, result);

  // ---- gradivni elementi ----
  const checkCard = (key, label, danger) => {
    const i = h('input', { type: 'checkbox', checked: !!f[key], onchange: () => { f[key] = i.checked; dirty(); } });
    return h('label', { class: 'check' + (danger ? ' danger' : '') }, i, h('span', null, label));
  };
  function numField(key) {
    const spec = NUMBERS[key], id = 'f-' + key;
    const err = h('div', { class: 'err', id: id + '-e' });
    const i = h('input', { class: 'input', id, type: 'number', inputmode: spec.int ? 'numeric' : 'decimal', min: spec.min, max: spec.max, step: spec.step || 1, value: f[key] ?? '', 'aria-describedby': id + '-e',
      oninput: () => { f[key] = i.value === '' ? undefined : Number(i.value); check(); dirty(); } });
    const check = () => { const msg = numError(key); err.textContent = msg; msg ? i.setAttribute('aria-invalid', 'true') : i.removeAttribute('aria-invalid'); return !msg; };
    i._check = check;
    return h('div', { class: 'field' }, h('label', { for: id }, spec.label), i, err);
  }
  function numError(key) {
    const v = f[key], s = NUMBERS[key];
    if (v == null || Number.isNaN(v)) return '';
    if (s.int && !Number.isInteger(v)) return 'Unesite cijeli broj.';
    return v < s.min || v > s.max ? `Dozvoljeno je od ${s.min} do ${s.max}.` : '';
  }
  function selField(key) {
    const id = 'f-' + key;
    const s = h('select', { class: 'input', id, onchange: () => { f[key] = s.value || undefined; dirty(); } }, h('option', { value: '' }, '—'), ENUMS[key].options.map(([v, l]) => h('option', { value: v, selected: f[key] === v }, l)));
    return h('div', { class: 'field' }, h('label', { for: id }, ENUMS[key].label), s);
  }

  const panels = [
    () => [h('p', { class: 'muted small' }, 'Označite sve što se odnosi na ovu epizodu. Ako ništa od ovoga ne postoji, nastavite dalje.'), h('div', { class: 'checks' }, RED_FLAGS.map(([k, l]) => checkCard(k, l, true)))],
    () => {
      const val = h('output', { class: 'range-val', for: 'f-intensity' }, String(f.intensity ?? 0));
      const r = h('input', { type: 'range', id: 'f-intensity', min: 0, max: 10, step: 1, value: f.intensity ?? 0, 'aria-valuetext': `${f.intensity ?? 0} od 10`,
        oninput: () => { f.intensity = Number(r.value); val.textContent = r.value; r.setAttribute('aria-valuetext', `${r.value} od 10`); dirty(); } });
      return [h('div', { class: 'field' }, h('label', { for: 'f-intensity' }, 'Jačina bola (0 = nema bola, 10 = najjači)'), h('div', { class: 'range-wrap' }, r, val)),
        h('div', { class: 'grid cols-3', style: 'margin-top:1rem' }, numField('duration_min'), selField('side'), selField('quality'), selField('aura'), numField('aura_minutes'), selField('vertigo_type'), numField('vertigo_minutes')),
        h('h3', { style: 'margin:1.2rem 0 .6rem' }, 'Pratući simptomi'), h('div', { class: 'checks' }, SYMPTOMS.map(([k, l]) => checkCard(k, l)))];
    },
    () => {
      const when = h('input', { class: 'input', id: 'f-when', type: 'datetime-local', value: f.when, max: toLocalInput(), oninput: () => { f.when = when.value; dirty(); } });
      const chips = h('div', { class: 'row', style: 'margin-top:.4rem' });
      const drawChips = () => chips.replaceChildren(...f.meds.map((m, ix) => h('span', { class: 'chip' }, m, h('button', { type: 'button', 'aria-label': `Ukloni ${m}`, onclick: () => { f.meds.splice(ix, 1); drawChips(); dirty(); } }, '×'))));
      const medIn = h('input', { class: 'input', id: 'f-med', placeholder: 'npr. Brufen, pa Enter', autocomplete: 'off', onkeydown: (e) => { if (e.key === 'Enter') { e.preventDefault(); addMed(); } } });
      const addMed = () => { const v = medIn.value.trim().slice(0, 60); if (v.length < 2) return; if (f.meds.length >= 10) return toast('Najviše 10 lijekova po epizodi.', 'error'); if (!f.meds.includes(v)) f.meds.push(v); medIn.value = ''; drawChips(); dirty(); };
      drawChips();
      const found = h('div', { class: 'small', style: 'min-height:1.4em', 'aria-live': 'polite' });
      const doExtract = debounce(async () => {
        const my = ++extractSeq;
        if (f.text.trim().length < 4) { found.replaceChildren(); return; }
        try { const j = await api.post('/extract', { text: f.text }); if (my !== extractSeq) return;
          found.replaceChildren(...(j.length ? ['Prepoznato u opisu: ', ...j.map((t) => h('span', { class: 'chip plain', style: 'margin-right:.3rem' }, t.label))] : ['U opisu nije prepoznat nijedan znak upozorenja.'])); } catch { /* nije kritično */ }
      }, 500);
      const ta = h('textarea', { class: 'input', id: 'f-text', maxlength: 1000, placeholder: 'npr. Pulsira sa lijeve strane, muka mi je i smeta mi svjetlo.', oninput: () => { f.text = ta.value; cnt.textContent = `${ta.value.length}/1000`; doExtract(); dirty(); } }, f.text || '');
      const cnt = h('span', { class: 'hint' }, `${(f.text || '').length}/1000`);
      cleanups.push(() => doExtract.cancel());
      const err = h('div', { class: 'err', id: 'f-when-e' });
      when._err = err;
      return [h('div', { class: 'field' }, h('label', { for: 'f-when' }, 'Kada je počelo'), when, err),
        h('h3', { style: 'margin:1.2rem 0 .6rem' }, 'Okidači i navike'), h('div', { class: 'grid cols-3' }, numField('sleep_h'), numField('stress'), numField('caffeine_cups'), numField('water_l'), numField('screen_h')),
        h('div', { class: 'checks', style: 'margin-top:.8rem' }, TRIGGERS.map(([k, l]) => checkCard(k, l))),
        h('div', { class: 'field', style: 'margin-top:1.2rem' }, h('label', { for: 'f-med' }, 'Lijekovi uzeti za ovu epizodu'), h('div', { class: 'row' }, medIn, h('button', { class: 'btn', type: 'button', onclick: addMed }, 'Dodaj')), chips),
        h('div', { class: 'field', style: 'margin-top:1.2rem' }, h('div', { class: 'row between' }, h('label', { for: 'f-text' }, 'Opis svojim riječima'), cnt), ta, found),
        editId ? null : h('label', { class: 'check', style: 'margin-top:1rem' }, h('input', { type: 'checkbox', checked: f.save, onchange: (e) => { f.save = e.target.checked; } }), h('span', null, 'Sačuvaj u dnevnik'))];
    },
  ];

  function draw() {
    stepper.replaceChildren(...STEPS.map((s, i) => h('li', { class: i < step ? 'done' : '', 'aria-current': i === step ? 'step' : null }, h('span', null, s))));
    const nav = h('div', { class: 'row between', style: 'margin-top:1.5rem' },
      h('button', { class: 'btn', type: 'button', disabled: step === 0, onclick: () => { step--; draw(); dirty(); } }, 'Nazad'),
      h('button', { class: 'btn primary', type: 'submit', id: 'next' }, step === 2 ? (editId ? 'Sačuvaj izmjene i analiziraj' : 'Analiziraj') : 'Dalje', step === 2 ? h('kbd', { style: 'margin-left:.4rem' }, 'Ctrl+Enter') : null));
    panel.replaceChildren(h('h2', { style: 'margin-bottom:.8rem' }, `Korak ${step + 1}: ${STEPS[step]}`), ...panels[step](), nav);
  }

  function validateStep() {
    const keys = step === 1 ? ['intensity', 'duration_min', 'aura_minutes', 'vertigo_minutes'] : step === 2 ? ['sleep_h', 'stress', 'caffeine_cups', 'water_l', 'screen_h'] : [];
    let first = null;
    for (const k of keys) { const el = $('#f-' + k); if (el?._check && !el._check() && !first) first = el; }
    if (step === 1 && (f.duration_min ?? 0) > 0 && !(f.intensity > 0)) toast('Navedeno je trajanje, a jačina bola je 0. Ako je bilo bola, pomjerite klizač.', 'info');
    if (step === 2) {
      const w = $('#f-when'); const bad = !f.when || Number.isNaN(new Date(f.when).getTime()) || new Date(f.when).getTime() > Date.now() + 300000;
      w._err.textContent = bad ? 'Unesite ispravno vrijeme koje nije u budućnosti.' : ''; if (bad) { w.setAttribute('aria-invalid', 'true'); first ||= w; } else w.removeAttribute('aria-invalid');
    }
    if (first) { first.focus(); toast('Ispravite označena polja.', 'error'); return false; }
    return true;
  }

  async function next() {
    if (!validateStep()) return;
    if (step < 2) { step++; draw(); dirty(); window.scrollTo({ top: 0 }); return; }
    const ep = { when: f.when + ':00', intensity: f.intensity ?? 0, has_headache: (f.intensity ?? 0) > 0, text: f.text || '', meds_taken: f.meds.map((name) => ({ name })) };
    for (const k of BOOL_KEYS) if (f[k]) ep[k] = true;
    for (const k of Object.keys(NUMBERS)) if (f[k] != null && !Number.isNaN(f[k])) ep[k] = f[k];
    for (const k of Object.keys(ENUMS)) if (f[k]) ep[k] = f[k];
    const btn = $('#next'); btn.disabled = true; btn.replaceChildren(h('span', { class: 'spin' }), ' Analiza i provjera lijekova…');
    try {
      const r = editId ? await api.put('/episodes/' + editId, { episode: ep }) : await api.post('/analyze', { episode: ep, save: f.save });
      invalidate(); pref.del('draft');
      card.classList.add('hidden'); result.classList.remove('hidden');
      result.replaceChildren(renderAnalysis(r.analysis), h('div', { class: 'row no-print' },
        h('button', { class: 'btn primary', onclick: () => go(editId ? '#/dnevnik' : '#/') }, editId ? 'U dnevnik' : 'Gotovo'),
        editId ? null : h('button', { class: 'btn', onclick: () => { f = blank(); step = 0; result.classList.add('hidden'); card.classList.remove('hidden'); draw(); window.scrollTo(0, 0); } }, icon('plus', 16), 'Novi unos'),
        h('button', { class: 'btn', onclick: () => window.print() }, icon('printer', 16), 'Štampaj')));
      ok(editId ? 'Izmjene su sačuvane.' : r.episode_id ? 'Epizoda je sačuvana u dnevnik.' : 'Analiza je završena (nije sačuvano).');
      result.scrollIntoView({ behavior: 'smooth' });
    } catch (e) { fail(e); btn.disabled = false; btn.textContent = 'Analiziraj'; }
  }
  const onKey = (e) => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !card.classList.contains('hidden') && step === 2) { e.preventDefault(); next(); } };
  document.addEventListener('keydown', onKey);
  draw();
  return () => { document.removeEventListener('keydown', onKey); cleanups.forEach((c) => c()); saveDraft.cancel(); };
}
