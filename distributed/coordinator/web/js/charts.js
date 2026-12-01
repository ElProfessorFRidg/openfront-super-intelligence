/* Graphiques SVG sans dependance : mini-courbe, courbe interactive (curseur + infobulle exacte), jauge. Couleurs via les variables CSS de la console. */
import { esc, num } from './util.js';
const sig = (v, n = 4) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: n }).format(v);
export function spark(vals, { w = 120, h = 34, color = 'var(--acc)', fill = true } = {}) {
  const v = vals.filter(x => typeof x === 'number');
  if (v.length < 2) return '';
  const lo = Math.min(...v), hi = Math.max(...v), rg = hi - lo || 1, X = i => (i / (v.length - 1)) * (w - 2) + 1, Y = x => h - 3 - ((x - lo) / rg) * (h - 6);
  const pts = v.map((x, i) => `${X(i).toFixed(1)},${Y(x).toFixed(1)}`).join(' ');
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">${fill ? `<polygon points="1,${h} ${pts} ${w - 1},${h}" fill="${color}" opacity=".14"/>` : ''}<polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>`;
}
export function gauge(label, frac, text, { warn = .7, err = .9, title = '' } = {}) {
  const f = frac == null || Number.isNaN(frac) ? null : Math.max(0, Math.min(1, frac)), k = f == null ? '' : f >= err ? 'err' : f >= warn ? 'warn' : 'ok';
  return `<div class="gauge" title="${esc(title)}"><span class="mut">${esc(label)}</span><div class="bar ${k}" role="meter" aria-label="${esc(label)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${f == null ? '' : Math.round(f * 100)}"><i style="width:${f == null ? 0 : (f * 100).toFixed(1)}%"></i></div><b>${esc(text)}</b></div>`;
}
/** Courbe interactive : points [[x,y],...]. Curseur vertical + valeur exacte ; resume accessible dans aria-label. */
export function lineChart(el, pts, { xLabel = 'pas', yLabel = '', color = 'var(--acc)', height = 220 } = {}) {
  if (!pts.length) { el.innerHTML = '<div class="empty"><span>Aucune donnée pour cette métrique.</span></div>'; return }
  const W = Math.max(320, el.clientWidth || 600), H = height, L = 46, R = 12, T = 12, B = 26, xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  if (x1 === x0) x1 = x0 + 1; if (y1 === y0) { y1 += 1; y0 -= 1 }
  const pad = (y1 - y0) * .08; y0 -= pad; y1 += pad;
  const X = x => L + (x - x0) / (x1 - x0) * (W - L - R), Y = y => T + (1 - (y - y0) / (y1 - y0)) * (H - T - B);
  const ticks = n => Array.from({ length: n }, (_, i) => i / (n - 1));
  const grid = ticks(5).map(f => { const y = T + f * (H - T - B), v = y1 - f * (y1 - y0); return `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${L - 6}" y="${y + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${sig(v, 3)}</text>` }).join('');
  const xt = ticks(5).map(f => { const x = L + f * (W - L - R), v = x0 + f * (x1 - x0); return `<text x="${x}" y="${H - 6}" text-anchor="${f === 0 ? 'start' : f === 1 ? 'end' : 'middle'}" font-size="11" fill="var(--fg3)">${num(Math.round(v))}</text>` }).join('');
  const d = pts.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(' ');
  const last = pts.at(-1), summary = `Courbe ${yLabel} : ${pts.length} points, dernier ${sig(last[1])}, min ${sig(Math.min(...ys))}, max ${sig(Math.max(...ys))}.`;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(summary)}">${grid}${xt}<polygon points="${L},${H - B} ${d} ${X(last[0])},${H - B}" fill="${color}" opacity=".1"/><polyline points="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/><line class="cur" y1="${T}" y2="${H - B}" stroke="var(--fg3)" stroke-dasharray="3 3" visibility="hidden"/><circle class="pt" r="4.5" fill="${color}" stroke="var(--card)" stroke-width="2" visibility="hidden"/><circle cx="${X(last[0])}" cy="${Y(last[1])}" r="3.5" fill="${color}"/></svg><div class="tip" hidden></div>`;
  const svg = el.querySelector('svg'), cur = svg.querySelector('.cur'), pt = svg.querySelector('.pt'), tip = el.querySelector('.tip');
  const move = ev => {
    const r = svg.getBoundingClientRect(), mx = (ev.clientX - r.left) * (W / r.width); let best = pts[0], bd = 1e9;
    for (const p of pts) { const dd = Math.abs(X(p[0]) - mx); if (dd < bd) { bd = dd; best = p } }
    const cx = X(best[0]), cy = Y(best[1]); cur.setAttribute('x1', cx); cur.setAttribute('x2', cx); cur.setAttribute('visibility', 'visible'); pt.setAttribute('cx', cx); pt.setAttribute('cy', cy); pt.setAttribute('visibility', 'visible');
    tip.hidden = false; tip.innerHTML = `<b>${esc(sig(best[1], 5))}</b> <span class="dim">${esc(xLabel)} ${esc(num(best[0]))}</span>`; tip.style.left = (cx / W * 100) + '%'; tip.style.top = (cy / H * 100) + '%';
  };
  svg.addEventListener('pointermove', move); svg.addEventListener('pointerleave', () => { cur.setAttribute('visibility', 'hidden'); pt.setAttribute('visibility', 'hidden'); tip.hidden = true });
}
