import { h } from '../util.js';
import { icon } from '../icons.js';

export const skeletonCards = (n = 3) => h('div', { 'aria-busy': 'true', 'aria-label': 'Učitavanje' }, Array.from({ length: n }, () =>
  h('div', { class: 'card' }, h('div', { class: 'sk h' }), h('div', { class: 'sk' }), h('div', { class: 'sk', style: 'width:70%' }))));
export const skeletonList = (n = 6) => h('div', { class: 'list', 'aria-busy': 'true', 'aria-label': 'Učitavanje' }, Array.from({ length: n }, () => h('div', { class: 'sk', style: 'height:56px;border-radius:12px' })));

/** Prazno stanje sa jasnom radnjom. actions: [{label, href|onClick, primary}] */
export function empty({ icon: ic = 'inbox', title, text, actions = [] }) {
  return h('div', { class: 'empty' }, icon(ic, 44), h('h3', null, title), h('p', null, text),
    actions.length ? h('div', { class: 'row' }, actions.map((a) => h(a.href ? 'a' : 'button', { class: 'btn' + (a.primary ? ' primary' : ''), href: a.href, onclick: a.onClick }, a.label))) : null);
}
