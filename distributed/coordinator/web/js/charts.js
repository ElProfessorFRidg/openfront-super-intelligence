/* Graphiques SVG sans dependance : mini-courbe, courbe interactive (curseur + infobulle exacte), jauge. Couleurs via les variables CSS de la console. */
import { esc, num } from './util.js';
import { inlineVars, svgStandalone } from './stats.js';
const sig = (v, n = 4) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: n }).format(v);
/* Graduations « rondes » (1, 2, 5 × 10^n) : 0,2 · 0,4 · 0,6 au lieu de 0,658 · 0,401. Renvoie { ticks, fmt }. */
export function niceTicks(lo, hi, n = 5) {
  const raw = (hi - lo) / Math.max(1, n - 1) || 1, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag, step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * mag, dec = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
  const ticks = []; for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) ticks.push(Math.abs(v) < step * 1e-9 ? 0 : +v.toFixed(dec + 2));
  const nf = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: dec, maximumFractionDigits: dec }); return { ticks, fmt: v => nf.format(v) };
}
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
  const yt = niceTicks(y0, y1, 5), xt_ = niceTicks(x0, x1, 5);
  const grid = yt.ticks.map(v => { const y = Y(v); return `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${L - 6}" y="${y + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${yt.fmt(v)}</text>` }).join('');
  const xt = xt_.ticks.map(v => `<text x="${X(v)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="var(--fg3)">${xt_.fmt(v)}</text>`).join('');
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

export const SERIES = [['var(--s1)', ''], ['var(--s2)', '6 3'], ['var(--s3)', '2 3'], ['var(--s4)', '9 3 2 3'], ['var(--s5)', ''], ['var(--s6)', '6 3'], ['var(--s7)', '2 3'], ['var(--s8)', '9 3 2 3']];   // couleur + trait : lisible aussi en daltonisme
/** Courbes superposees sur un axe X commun (curseur synchronise, valeurs exactes de TOUTES les series a l'abscisse la plus proche). series : [{name, pts:[[x,y]]}] */
export function multiLine(el, series, { xLabel = 'pas', height = 280 } = {}) {
  const all = series.flatMap(s => s.pts); if (!all.length) { el.innerHTML = '<div class="empty"><span>Aucune donnée à afficher.</span></div>'; return }
  const W = Math.max(360, el.clientWidth || 700), H = height, L = 50, R = 14, T = 12, B = 28; let x0 = Math.min(...all.map(p => p[0])), x1 = Math.max(...all.map(p => p[0])), y0 = Math.min(...all.map(p => p[1])), y1 = Math.max(...all.map(p => p[1]));
  if (x1 === x0) x1 = x0 + 1; if (y1 === y0) { y1 += 1; y0 -= 1 } const pad = (y1 - y0) * .08; y0 -= pad; y1 += pad;
  const X = x => L + (x - x0) / (x1 - x0) * (W - L - R), Y = y => T + (1 - (y - y0) / (y1 - y0)) * (H - T - B), sg = (v, n = 4) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: n }).format(v);
  const yt = niceTicks(y0, y1, 5), xq = niceTicks(x0, x1, 5);
  const grid = yt.ticks.map(v => { const y = Y(v); return `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${L - 6}" y="${y + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${yt.fmt(v)}</text>` }).join('');
  const xt = xq.ticks.map(v => `<text x="${X(v)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--fg3)">${xq.fmt(v)}</text>`).join('');
  const lines = series.map((s, i) => `<polyline points="${s.pts.map(p => X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1)).join(' ')}" fill="none" stroke="${SERIES[i % 8][0]}" stroke-width="2" stroke-dasharray="${SERIES[i % 8][1]}" stroke-linejoin="round"/>`).join('');
  const sum = series.map(s => `${s.name} : dernier ${s.pts.length ? sg(s.pts.at(-1)[1]) : 'inconnu'}`).join(' ; ');
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc('Comparaison de ' + series.length + ' courbes. ' + sum)}">${grid}${xt}${lines}<line class="cur" y1="${T}" y2="${H - B}" stroke="var(--fg3)" stroke-dasharray="3 3" visibility="hidden"/></svg><div class="tip" hidden></div>`;
  const svg = el.querySelector('svg'), cur = svg.querySelector('.cur'), tip = el.querySelector('.tip');
  svg.addEventListener('pointermove', ev => {
    const r = svg.getBoundingClientRect(), mx = (ev.clientX - r.left) * (W / r.width), xv = x0 + (mx - L) / (W - L - R) * (x1 - x0); let bx = null;
    for (const p of all) if (bx == null || Math.abs(p[0] - xv) < Math.abs(bx - xv)) bx = p[0];
    cur.setAttribute('x1', X(bx)); cur.setAttribute('x2', X(bx)); cur.setAttribute('visibility', 'visible');
    const rows = series.map((s, i) => { let b = null; for (const p of s.pts) if (b == null || Math.abs(p[0] - bx) < Math.abs(b[0] - bx)) b = p; return `<div><span style="color:${SERIES[i % 8][0]}">━</span> ${esc(s.name)} : <b>${b && Math.abs(b[0] - bx) <= (x1 - x0) / 20 ? esc(sg(b[1], 5)) : 'inconnu'}</b></div>` }).join('');
    tip.hidden = false; tip.innerHTML = `<div class="dim">${esc(xLabel)} ${esc(sg(bx, 6))}</div>${rows}`; tip.style.left = Math.min(88, Math.max(12, X(bx) / W * 100)) + '%'; tip.style.top = '20%'; tip.style.transform = 'translate(-50%,0)';
  });
  svg.addEventListener('pointerleave', () => { cur.setAttribute('visibility', 'hidden'); tip.hidden = true });
}
/** Export d'un graphique SVG de la console : SVG autonome (variables CSS resolues) ou PNG (canvas x2). Retourne Promise<{name, blob}|null>. */
export function chartSvgText(el) {
  const svg = el.querySelector('svg'); if (!svg) return null;
  const cs = getComputedStyle(el), r = svg.viewBox.baseVal, w = r?.width || svg.clientWidth, h = r?.height || svg.clientHeight, clone = svg.cloneNode(true);
  clone.querySelectorAll('.cur,.pt').forEach(n => n.remove());
  return svgStandalone(inlineVars(new XMLSerializer().serializeToString(clone), n => cs.getPropertyValue(n).trim()), { w, h, bg: cs.getPropertyValue('--card').trim() || '#ffffff' });
}
export function exportChart(el, fmt, name) {
  const txt = chartSvgText(el); if (!txt) return Promise.resolve(null);
  if (fmt === 'svg') return Promise.resolve({ name: name + '.svg', blob: new Blob([txt], { type: 'image/svg+xml' }) });
  return new Promise(res => {
    const m = txt.match(/ width="([\d.]+)" height="([\d.]+)"/), w = +m[1], h = +m[2], img = new Image();
    img.onload = () => { const c = document.createElement('canvas'); c.width = w * 2; c.height = h * 2; const g = c.getContext('2d'); g.scale(2, 2); g.drawImage(img, 0, 0, w, h); c.toBlob(b => res(b ? { name: name + '.png', blob: b } : null), 'image/png') };
    img.onerror = () => res(null); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(txt);
  });
}
/** Nuage qualite/cout : taux (IC de Wilson en barre) contre cout reel, front de Pareto relie. pts : [{label,cost,p,ci:[lo,hi],pareto,n}] ; cout absent = point non trace. */
export function scatter(el, pts, { xLabel = 'coût (s)', height = 280 } = {}) {
  const P = pts.filter(q => q.cost != null && q.p != null); if (!P.length) { el.innerHTML = '<div class="empty"><span>Aucun point avec un coût réel disponible.</span></div>'; return }
  const W = Math.max(360, el.clientWidth || 700), H = height, L = 50, R = 16, T = 12, B = 34, x1 = Math.max(...P.map(q => q.cost)) * 1.08 || 1;
  const X = x => L + x / x1 * (W - L - R), Y = y => T + (1 - y) * (H - T - B), fs = [0, .25, .5, .75, 1];
  const grid = fs.map(f => `<line x1="${L}" x2="${W - R}" y1="${Y(f)}" y2="${Y(f)}" stroke="var(--line)"/><text x="${L - 6}" y="${Y(f) + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${Math.round(f * 100)} %</text>`).join('')
    + fs.map(f => `<text x="${L + f * (W - L - R)}" y="${H - 18}" text-anchor="${f === 0 ? 'start' : f === 1 ? 'end' : 'middle'}" font-size="11" fill="var(--fg3)">${sig(f * x1, 3)}</text>`).join('') + `<text x="${(W + L) / 2}" y="${H - 4}" text-anchor="middle" font-size="11" fill="var(--fg3)">${esc(xLabel)}</text>`;
  const fr = P.filter(q => q.pareto).sort((a, b) => a.cost - b.cost), line = fr.length > 1 ? `<polyline points="${fr.map(q => X(q.cost).toFixed(1) + ',' + Y(q.p).toFixed(1)).join(' ')}" fill="none" stroke="var(--acc)" stroke-width="1.5" stroke-dasharray="4 3"/>` : '';
  const dots = P.map(q => `<g><title>${esc(`${q.label} : ${(q.p * 100).toFixed(1)} % (n=${q.n}), coût ${sig(q.cost)}${q.pareto ? ' · front de Pareto' : ''}`)}</title>${q.ci?.[0] != null ? `<line x1="${X(q.cost)}" x2="${X(q.cost)}" y1="${Y(q.ci[0])}" y2="${Y(q.ci[1])}" stroke="var(--fg3)"/>` : ''}<circle cx="${X(q.cost)}" cy="${Y(q.p)}" r="${q.pareto ? 5.5 : 4}" fill="${q.pareto ? 'var(--acc)' : 'var(--fg3)'}" stroke="var(--card)" stroke-width="1.5"/></g>`).join('');
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Qualité contre coût : ${P.length} points, ${fr.length} sur le front de Pareto.`)}">${grid}${line}${dots}</svg>`;
}
