import { h, $ } from '../util.js';
import { api, auth } from '../api.js';
import { set } from '../store.js';
import { markAuth } from '../shell.js';
import { go } from '../router.js';
import { toast, ok } from '../ui/toast.js';

function strength(pw) {
  let s = 0;
  if (pw.length >= 8) s++; if (pw.length >= 12) s++; if (/[A-Za-z]/.test(pw) && /\d/.test(pw)) s++; if (/[^A-Za-z0-9]/.test(pw) || (/[a-z]/.test(pw) && /[A-Z]/.test(pw))) s++;
  return s;
}

export default function mount(root) {
  let mode = 'login', busy = false;
  const user = h('input', { class: 'input', id: 'u', autocomplete: 'username', required: true, 'aria-describedby': 'u-e' });
  const pw = h('input', { class: 'input', id: 'p', type: 'password', autocomplete: 'current-password', required: true, 'aria-describedby': 'p-e' });
  const consent = h('input', { type: 'checkbox', id: 'c' });
  const year = new Date().getFullYear();
  const by = h('input', { class: 'input', id: 'by', type: 'number', inputmode: 'numeric', min: year - 120, max: year, placeholder: 'npr. 1995', autocomplete: 'bday-year', 'aria-describedby': 'by-e' });
  const sexSel = h('select', { class: 'input', id: 'sx', required: true, 'aria-describedby': 'sx-e' }, [['', 'Izaberite…'], ['m', 'Muški'], ['z', 'Ženski']].map(([v, l]) => h('option', { value: v }, l)));
  const sxErr = h('div', { class: 'err', id: 'sx-e' });
  const byErr = h('div', { class: 'err', id: 'by-e' });
  const extra = h('div', { class: 'stack hidden', id: 'extra' },
    h('div', { class: 'field' }, h('label', { for: 'by' }, 'Godina rođenja'), by, byErr, h('span', { class: 'hint' }, 'Starost utiče na pravila (npr. nova glavobolja poslije 50. godine). Čuva se samo godina.')),
    h('div', { class: 'field' }, h('label', { for: 'sx' }, 'Pol'), sexSel, sxErr));
  const uErr = h('div', { class: 'err', id: 'u-e' }), pErr = h('div', { class: 'err', id: 'p-e' }), cErr = h('div', { class: 'err', id: 'c-e' });
  const bar = h('i'); const meter = h('div', { class: 'meter hidden', 'aria-hidden': 'true' }, bar);
  const consentRow = h('div', { class: 'field hidden', id: 'consent-row' }, h('label', { class: 'check' }, consent, h('span', { class: 'small' }, 'Razumijem da sistem ne zamjenjuje ljekara i saglasan/a sam sa čuvanjem unijetih podataka.')), cErr);
  const submit = h('button', { class: 'btn primary', type: 'submit', style: 'width:100%' }, 'Prijavi se');
  const showPw = h('button', { class: 'btn ghost sm', type: 'button', 'aria-pressed': 'false', onclick: () => { const v = pw.type === 'password'; pw.type = v ? 'text' : 'password'; showPw.setAttribute('aria-pressed', String(v)); showPw.textContent = v ? 'Sakrij' : 'Prikaži'; } }, 'Prikaži');
  const tabs = ['login', 'register'].map((m) => h('button', { role: 'tab', type: 'button', id: 'tab-' + m, 'aria-selected': String(m === mode), onclick: () => setMode(m) }, m === 'login' ? 'Prijava' : 'Registracija'));

  function setMode(m) {
    mode = m;
    tabs.forEach((t, i) => t.setAttribute('aria-selected', String((i === 0) === (m === 'login'))));
    consentRow.classList.toggle('hidden', m === 'login'); extra.classList.toggle('hidden', m === 'login'); meter.classList.toggle('hidden', m === 'login');
    pw.autocomplete = m === 'login' ? 'current-password' : 'new-password';
    submit.textContent = m === 'login' ? 'Prijavi se' : 'Napravi nalog';
    uErr.textContent = pErr.textContent = cErr.textContent = byErr.textContent = sxErr.textContent = '';
  }
  function validate() {
    let valid = true; const bad = [];
    uErr.textContent = pErr.textContent = cErr.textContent = '';
    [user, pw].forEach((i) => i.removeAttribute('aria-invalid'));
    if (!/^[A-Za-z0-9_.-]{3,30}$/.test(user.value.trim())) { uErr.textContent = 'Korisničko ime: 3–30 znakova (slova, brojevi, _ . -).'; user.setAttribute('aria-invalid', 'true'); valid = false; bad.push(user); }
    if (mode === 'register' && (pw.value.length < 8 || !/[A-Za-z]/.test(pw.value) || !/\d/.test(pw.value))) { pErr.textContent = 'Lozinka: najmanje 8 znakova, bar jedno slovo i jedan broj.'; pw.setAttribute('aria-invalid', 'true'); valid = false; bad.push(pw); }
    if (mode === 'login' && !pw.value) { pErr.textContent = 'Unesite lozinku.'; pw.setAttribute('aria-invalid', 'true'); valid = false; bad.push(pw); }
    if (mode === 'register') {
      byErr.textContent = ''; by.removeAttribute('aria-invalid');
      const y = Number(by.value);
      if (by.value === '' || !Number.isInteger(y) || y < year - 120 || y > year) { byErr.textContent = `Unesite godinu rođenja između ${year - 120} i ${year}.`; by.setAttribute('aria-invalid', 'true'); valid = false; bad.push(by); }
    }
    if (mode === 'register' && !sexSel.value) { sxErr.textContent = 'Izaberite pol.'; valid = false; bad.push(sexSel); }
    if (mode === 'register' && !consent.checked) { cErr.textContent = 'Saglasnost je obavezna.'; valid = false; bad.push(consent); }
    bad[0]?.focus();
    return valid;
  }
  async function onSubmit(e) {
    e.preventDefault(); if (busy || !validate()) return;
    busy = true; submit.disabled = true; submit.replaceChildren(h('span', { class: 'spin' }), ' Sačekajte…');
    try {
      const j = await api.post(mode === 'login' ? '/login' : '/register', { username: user.value.trim(), password: pw.value, consent: consent.checked, ...(mode === 'register' ? { birth_year: Number(by.value), sex: sexSel.value } : {}) });
      auth.set(j.token, j.user); set({ user: j.user }); markAuth(true);
      ok(mode === 'login' ? `Dobrodošli, ${j.user}.` : 'Nalog je napravljen.');
      go('#/');
    } catch (err) { toast(err.message, 'error'); pErr.textContent = err.status === 401 || err.status === 429 ? err.message : ''; }
    finally { busy = false; submit.disabled = false; submit.textContent = mode === 'login' ? 'Prijavi se' : 'Napravi nalog'; }
  }
  pw.addEventListener('input', () => { const s = strength(pw.value); bar.style.width = (s * 25) + '%'; bar.style.background = s < 2 ? 'var(--red)' : s < 4 ? 'var(--amber)' : 'var(--green)'; });
  root.append(h('div', { class: 'auth-wrap' },
    h('div', { class: 'stack', style: 'text-align:center;margin-bottom:1.5rem' }, h('h1', null, 'NeuroSavjetnik'), h('p', { class: 'muted' }, 'Dnevnik glavobolja i vrtoglavice sa objašnjivom procjenom hitnosti i provjerom lijekova.')),
    h('div', { class: 'card' }, h('div', { class: 'tabs', role: 'tablist', 'aria-label': 'Prijava ili registracija' }, tabs),
      h('form', { onsubmit: onSubmit, novalidate: true, class: 'stack', role: 'tabpanel' },
        h('div', { class: 'field' }, h('label', { for: 'u' }, 'Korisničko ime'), user, uErr),
        h('div', { class: 'field' }, h('div', { class: 'row between' }, h('label', { for: 'p' }, 'Lozinka'), showPw), pw, meter, pErr),
        extra, consentRow, submit)),
    h('div', { class: 'notice' }, 'Edukativna podrška za praćenje stanja i pripremu za pregled. Ne postavlja dijagnozu i ne zamjenjuje ljekara. U hitnim slučajevima pozovite 112. Ne unosite lične dokumente.'),
    h('p', { class: 'small', style: 'text-align:center;margin-top:1rem' }, h('a', { href: '#/o-aplikaciji' }, 'O aplikaciji'), ' · ', h('a', { href: '#/pravila' }, 'Pravila, izvori i status podataka'))));
  user.focus();
}
