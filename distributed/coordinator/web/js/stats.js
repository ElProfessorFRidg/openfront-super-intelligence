/* Statistiques du comparateur (fonctions pures, testees contre des valeurs de reference). Rien n'est estime en silence : chaque fonction rend aussi les effectifs. */
export const Z95 = 1.959963984540054;
/** Intervalle de Wilson 95 % pour k succes sur n essais. */
export function wilson(k, n, z = Z95) {
  if (!n) return [null, null];
  const p = k / n, z2 = z * z, d = 1 + z2 / n, c = p + z2 / (2 * n), m = z * Math.sqrt(p * (1 - p) / n + z2 / (4 * n * n));
  return [Math.max(0, (c - m) / d), Math.min(1, (c + m) / d)];
}
/** p bilateral exact (binomiale, p = 0,5) sur les paires discordantes : meme formule que le coordinateur. */
export function mcnemarExact(b, c) {
  const n = b + c; if (n === 0) return 1;
  const k = Math.min(b, c); let tail = 0, term = Math.pow(0.5, n);                      // somme_{i<=k} C(n,i) / 2^n, calculee de proche en proche
  tail = term; for (let i = 1; i <= k; i++) { term = term * (n - i + 1) / i; tail += term }
  return Math.min(1, 2 * tail);
}
/** Difference appariee (B - A) en points de taux, avec IC 95 % normal sur les paires discordantes ; b = B seul gagne, c = A seul gagne, n = paires. */
export function pairedDiff(b, c, n) {
  if (!n) return { d: null, lo: null, hi: null };
  const d = (b - c) / n, v = (b + c - (b - c) * (b - c) / n) / (n * n), s = Math.sqrt(Math.max(0, v));
  return { d, lo: d - Z95 * s, hi: d + Z95 * s };
}
/** Moyenne mobile exponentielle (alpha = 2/(w+1)) ; w <= 1 : serie brute. La fenetre est TOUJOURS affichee a cote du graphique. */
export function ema(vals, w) {
  if (!(w > 1)) return vals.slice();
  const a = 2 / (w + 1); let s = null; return vals.map(v => (s = s == null ? v : a * v + (1 - a) * s));
}
export const mean = v => v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
/** Empreinte de protocole d'evaluation : deux evaluations ne se comparent que si elle est identique (cartes, difficultes, parties, bots, graine, horizon, mode). */
export function protocolKey(p = {}) {
  return ['maps', 'difficulties', 'per', 'bots', 'seed0', 'max_steps', 'sample'].map(k => `${k}=${p[k] ?? '?'}`).join('|');
}
export function toCsv(rows, cols) {
  const q = v => { const s = v == null ? '' : String(v); return /[",\n;]/.test(s) ? '"' + s.replaceAll('"', '""') + '"' : s };
  return [cols.join(',')].concat(rows.map(r => cols.map(c => q(r[c])).join(','))).join('\n') + '\n';
}
/** Cle de protocole -> objet (inverse de protocolKey). */
export function parseProtocol(k) { return Object.fromEntries(String(k).split('|').map(x => { const i = x.indexOf('='); return [x.slice(0, i), x.slice(i + 1)] })) }
/** Filtre de protocoles par graine (seed0), cartes, difficultes ; critere vide = pas de filtre. Ne melange JAMAIS des protocoles : il ne fait que restreindre la liste. */
export function filterProtocols(keys, { seed0 = '', maps = '', difficulties = '' } = {}) {
  return keys.filter(k => { const o = parseProtocol(k); return (!seed0 || o.seed0 === String(seed0)) && (!maps || o.maps === maps) && (!difficulties || o.difficulties === difficulties) });
}
/** Front de Pareto qualite/cout : un point est domine si un autre a cout <= et taux >= (une inegalite stricte). cost ou p nul : exclu du front (jamais traite comme 0). */
export function paretoFront(points) {
  const ok = points.filter(q => q.cost != null && q.p != null);
  return points.map(q => ({ ...q, pareto: q.cost != null && q.p != null && !ok.some(r => r !== q && r.cost <= q.cost && r.p >= q.p && (r.cost < q.cost || r.p > q.p)) }));
}
/** Remplace var(--nom[, repli]) par la valeur resolue (getVar) : un SVG exporte n'a plus acces aux variables CSS de la console. */
export function inlineVars(text, getVar) {
  return text.replace(/var\(\s*(--[\w-]+)\s*(?:,\s*([^)]*))?\)/g, (m, n, fb) => { const v = getVar(n); return v ? v : (fb ? fb.trim() : '#888') });
}
/** SVG autonome : espace de noms XML, dimensions explicites, fond opaque, police inline (aucune reference externe). */
export function svgStandalone(svgText, { w, h, bg = '#ffffff', font = 'system-ui, sans-serif' } = {}) {
  const s = svgText.replace(/<svg\b([^>]*)>/, (m, a) => {
    a = a.replace(/\s(width|height)="[^"]*"/g, '');
    if (!/xmlns=/.test(a)) a += ' xmlns="http://www.w3.org/2000/svg"';
    return `<svg${a} width="${w}" height="${h}" font-family="${font}"><rect width="100%" height="100%" fill="${bg}"/>`;
  });
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + s;
}

/** Couleur de cellule d'une heatmap de taux (0..1) : melange lineaire gris clair -> turquoise ; null = gris neutre (non evalue). Pur, couleurs litterales (export autonome). */
export function heatFill(p) {
  if (p == null || Number.isNaN(p)) return '#e5e7eb';
  const a = [241, 245, 249], b = [45, 212, 191], t = Math.max(0, Math.min(1, p)), m = a.map((x, i) => Math.round(x + (b[i] - x) * t));
  return '#' + m.map(x => x.toString(16).padStart(2, '0')).join('');
}
const xmlEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
/** Tableau / heatmap en SVG pur (couleurs litterales, aucune variable CSS) pour exporter heatmaps et classements de tournoi en SVG/PNG.
 *  rows : [{ head, sub?, cells: [{ text, sub?, fill? } | null] }] ; cols : [string]. Une cellule null est ecrite « indisponible » (jamais zero). Retourne une chaine <svg>. */
export function tableSvg({ title = '', cols = [], rows = [], note = '' } = {}) {
  const hw = 190, cw = 112, rh = 46, th = title ? 34 : 8, hh = 30, fh = note ? 26 : 8, W = hw + cw * cols.length + 8, H = th + hh + rh * rows.length + fh;
  let o = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${xmlEsc(title || 'tableau')}">`;
  if (title) o += `<text x="8" y="22" font-size="15" font-weight="700" fill="#111827">${xmlEsc(title)}</text>`;
  cols.forEach((c, j) => { o += `<text x="${hw + cw * j + cw / 2}" y="${th + 20}" font-size="12" font-weight="600" text-anchor="middle" fill="#374151">${xmlEsc(c)}</text>`; });
  rows.forEach((r, i) => {
    const y = th + hh + rh * i;
    o += `<text x="8" y="${y + (r.sub ? 20 : 27)}" font-size="13" font-weight="600" fill="#111827">${xmlEsc(String(r.head).slice(0, 26))}</text>`;
    if (r.sub) o += `<text x="8" y="${y + 36}" font-size="10.5" fill="#6b7280">${xmlEsc(String(r.sub).slice(0, 34))}</text>`;
    r.cells.forEach((c, j) => {
      const x = hw + cw * j;
      o += `<rect x="${x + 1}" y="${y + 1}" width="${cw - 2}" height="${rh - 2}" rx="4" fill="${c ? (c.fill || '#f9fafb') : '#e5e7eb'}" stroke="#d1d5db"/>`;
      o += c ? `<text x="${x + cw / 2}" y="${y + (c.sub ? 21 : 28)}" font-size="14" font-weight="700" text-anchor="middle" fill="#111827">${xmlEsc(c.text)}</text>${c.sub ? `<text x="${x + cw / 2}" y="${y + 36}" font-size="10.5" text-anchor="middle" fill="#4b5563">${xmlEsc(c.sub)}</text>` : ''}`
               : `<text x="${x + cw / 2}" y="${y + 27}" font-size="11" text-anchor="middle" fill="#6b7280">indisponible</text>`;
    });
  });
  if (note) o += `<text x="8" y="${H - 9}" font-size="10.5" fill="#6b7280">${xmlEsc(note.slice(0, 160))}</text>`;
  return o + '</svg>';
}
