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
