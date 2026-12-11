import { h } from '../util.js';

const NS = 'http://www.w3.org/2000/svg';
const s = (tag, attrs = {}) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
const COLOR = { hitno: 'var(--red)', ubrzano: 'var(--amber)', rutinski: 'var(--primary)' };

/** Stubići jačine bola (0–10). points: [{label, value, urgency}] u hronološkom redoslijedu. Tačke su fokusabilne radi pristupačnosti. */
export function barChart(points, { height = 150, title = 'Jačina bola po epizodama' } = {}) {
  const W = Math.max(640, points.length * 14 + 36), H = height, top = 10, bottom = 22, left = 26;
  const bw = Math.min(60, Math.floor((W - 36) / Math.max(points.length, 1)));
  const svg = s('svg', { width: '100%', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${title}. ${points.length} epizoda.` });
  for (const t of [0, 5, 10]) {
    const y = top + (H - top - bottom) * (1 - t / 10);
    svg.append(s('line', { x1: left, x2: W, y1: y, y2: y, stroke: 'var(--border)', 'stroke-dasharray': t ? '3 4' : '' }));
    const tx = s('text', { x: 0, y: y + 4 }); tx.textContent = t; svg.append(tx);
  }
  points.forEach((p, i) => {
    const bh = (H - top - bottom) * (p.value / 10), x = left + i * bw + 3;
    const r = s('rect', { x, y: top + (H - top - bottom) - bh, width: bw - 6, height: Math.max(bh, 2), rx: 4, fill: COLOR[p.urgency] || COLOR.rutinski, tabindex: 0, role: 'img', 'aria-label': `${p.label}: ${p.value} od 10` });
    const t = s('title'); t.textContent = `${p.label}: ${p.value}/10`; r.append(t); svg.append(r);
    if (points.length <= 14 || i % Math.ceil(points.length / 10) === 0) { const lb = s('text', { x: x + (bw - 6) / 2, y: H - 6, 'text-anchor': 'middle' }); lb.textContent = p.short; svg.append(lb); }
  });
  return h('div', { class: 'chart' }, svg);
}
