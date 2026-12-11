import { h } from '../util.js';
import { icon } from '../icons.js';
import { api, auth } from '../api.js';
import { state, reset } from '../store.js';
import { markAuth, toggleTheme, showShortcuts } from '../shell.js';
import { go } from '../router.js';
import { ok, fail } from '../ui/toast.js';
import { openModal } from '../ui/modal.js';

export function logout(msg = 'Odjavljeni ste.') { auth.clear(); reset(); markAuth(false); ok(msg); go('#/prijava'); }

export default function mount(root) {
  const field = (id, label, type = 'password', ac = 'current-password') => { const i = h('input', { class: 'input', id, type, autocomplete: ac }); const e = h('div', { class: 'err' }); return { i, e, node: h('div', { class: 'field' }, h('label', { for: id }, label), i, e) }; };
  const oldP = field('op', 'Stara lozinka'), newP = field('np', 'Nova lozinka (najmanje 8 znakova, slovo i broj)', 'password', 'new-password');
  const pwForm = h('form', { class: 'stack', novalidate: true, onsubmit: async (e) => {
    e.preventDefault(); oldP.e.textContent = newP.e.textContent = '';
    if (!oldP.i.value) { oldP.e.textContent = 'Unesite staru lozinku.'; oldP.i.focus(); return; }
    if (newP.i.value.length < 8 || !/[A-Za-z]/.test(newP.i.value) || !/\d/.test(newP.i.value)) { newP.e.textContent = 'Najmanje 8 znakova, bar jedno slovo i jedan broj.'; newP.i.focus(); return; }
    try { const j = await api.post('/password', { old: oldP.i.value, new: newP.i.value }); auth.set(j.token); oldP.i.value = newP.i.value = ''; ok('Lozinka je promijenjena.'); } catch (er) { oldP.e.textContent = er.message; fail(er); }
  } }, oldP.node, newP.node, h('div', null, h('button', { class: 'btn primary', type: 'submit' }, 'Promijeni lozinku')));
  const del = () => {
    const pw = field('dp', 'Lozinka za potvrdu');
    openModal({ title: 'Obrisati nalog?', small: true, content: h('div', { class: 'stack' }, h('p', null, 'Trajno će biti obrisani nalog, profil, terapija i sve epizode. Ova radnja se ne može poništiti.'), pw.node),
      footer: (close) => [h('button', { class: 'btn', onclick: () => close() }, 'Odustani'), h('button', { class: 'btn danger solid', onclick: async () => {
        if (!pw.i.value) { pw.e.textContent = 'Unesite lozinku.'; pw.i.focus(); return; }
        try { await api.del('/account', { password: pw.i.value }); close(); logout('Nalog je obrisan.'); } catch (e) { pw.e.textContent = e.message; } } }, 'Obriši trajno')] });
  };
  root.append(h('div', { class: 'page-head' }, h('div', null, h('h1', null, 'Nalog'), h('p', null, `Prijavljeni ste kao ${state.user || auth.user() || ''}.`))),
    h('section', { class: 'card' }, h('h2', null, 'Izgled i prečice'), h('div', { class: 'row' }, h('button', { class: 'btn', onclick: toggleTheme }, icon('moon', 16), 'Promijeni svijetli/tamni režim'), h('button', { class: 'btn', onclick: showShortcuts }, icon('keyboard', 16), 'Prečice'))),
    h('section', { class: 'card' }, h('h2', null, 'Lozinka'), pwForm),
    h('section', { class: 'card' }, h('h2', null, 'Sesija i podaci'), h('div', { class: 'row' }, h('button', { class: 'btn', onclick: () => logout() }, icon('logout', 16), 'Odjavi se'), h('button', { class: 'btn danger', onclick: del }, icon('trash', 16), 'Obriši nalog'))));
}
