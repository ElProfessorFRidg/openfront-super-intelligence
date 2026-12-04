/* Utilitaires : gabarits HTML echappes par defaut, formats FR, icones SVG, toasts, presse-papiers, stockage local tolerant aux pannes. */
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ESC[c]);
export class Raw { constructor(s) { this.s = s } toString() { return this.s } }
export const raw = s => new Raw(s);
/** Gabarit : toute valeur interpolee est echappee, sauf `raw()` ou un resultat de `h` ; les tableaux sont aplatis. */
export function h(strings, ...vals) {
  let out = '';
  strings.forEach((s, i) => {
    out += s;
    if (i < vals.length) { const v = vals[i]; out += v instanceof Raw ? v.s : Array.isArray(v) ? v.map(x => x instanceof Raw ? x.s : esc(x)).join('') : esc(v) }
  });
  return new Raw(out);
}
export const LS = {
  get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v) } catch { return d } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)) } catch { } },
};
const nf = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
export const num = (v, d = '—') => v == null || Number.isNaN(v) ? d : nf.format(v);
export const pct = (v, d = '—') => v == null || Number.isNaN(v) ? d : Math.round(v * 100) + ' %';
export const dt = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'short', timeStyle: 'medium' });
export const hm = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
export function ago(t, now = Date.now() / 1000) {
  if (!t) return '—';
  const s = Math.max(0, now - t);
  if (s < 5) return 'à l’instant';
  if (s < 90) return 'il y a ' + Math.round(s) + ' s';
  if (s < 5400) return 'il y a ' + Math.round(s / 60) + ' min';
  if (s < 129600) return 'il y a ' + Math.round(s / 3600) + ' h';
  return 'il y a ' + Math.round(s / 86400) + ' j';
}
export function dur(sec) {
  if (sec == null) return '—';
  if (sec < 60) return Math.round(sec) + ' s';
  if (sec < 3600) return Math.round(sec / 60) + ' min';
  return nf.format(sec / 3600) + ' h';
}
export const bytes = n => n == null ? '—' : n < 2 ** 20 ? nf.format(n / 1024) + ' Ko' : n < 2 ** 30 ? nf.format(n / 2 ** 20) + ' Mo' : nf.format(n / 2 ** 30) + ' Go';
const P = {
  home: 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',
  tasks: 'M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2',
  server: 'M4 5h16v6H4zM4 13h16v6H4zM8 8h.01M8 16h.01',
  logs: 'M5 4h14v16H5zM9 9h6M9 13h6M9 17h3',
  pulse: 'M3 12h4l2-6 4 12 2-6h6',
  cog: 'M12 15a3 3 0 100-6 3 3 0 000 6zM19 12a7 7 0 00-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 00-2-1.2L14 3h-4l-.4 2.7a7 7 0 00-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 005 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 002 1.2L10 21h4l.4-2.7a7 7 0 002-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z',
  bell: 'M6 9a6 6 0 1112 0c0 6 2 7 2 7H4s2-1 2-7zM10 20a2 2 0 004 0',
  search: 'M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-4-4',
  plus: 'M12 5v14M5 12h14', x: 'M6 6l12 12M18 6L6 18', more: 'M5 12h.01M12 12h.01M19 12h.01', chev: 'M9 6l6 6-6 6',
  play: 'M7 5l12 7-12 7z', pause: 'M8 5v14M16 5v14', stop: 'M6 6h12v12H6z', copy: 'M9 9h11v11H9zM5 15V4h11', ext: 'M14 4h6v6M20 4l-9 9M18 14v5H5V6h5',
  check: 'M5 13l4 4L19 7', warn: 'M12 4l9 16H3zM12 10v4M12 17h.01', info: 'M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v5M12 8h.01', user: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0',
  sun: 'M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5', moon: 'M20 14A8 8 0 0110 4a8 8 0 1010 10z',
  down: 'M12 4v12M6 11l6 6 6-6M5 20h14', refresh: 'M4 12a8 8 0 0114-5l2 2M20 4v5h-5M20 12a8 8 0 01-14 5l-2-2M4 20v-5h5', bolt: 'M13 3L5 14h6l-1 7 8-11h-6z', flask: 'M9 3h6M10 3v6L4 19a2 2 0 002 3h12a2 2 0 002-3l-6-10V3', box: 'M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10',
  link: 'M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1', trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13', cpu: 'M7 7h10v10H7zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4', logout: 'M10 4H5v16h5M15 8l4 4-4 4M19 12H9',
};
export const icon = (n, cls = '') => raw(`<svg class="ico ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n] || P.info}"/></svg>`);
export function toast(msg, kind = '') {
  const box = $('#toasts'); if (!box) return;
  const el = document.createElement('div'); el.className = 'toast ' + kind; el.setAttribute('role', kind === 'err' ? 'alert' : 'status'); el.textContent = msg; box.append(el);
  setTimeout(() => el.remove(), kind === 'err' ? 7000 : 4200);
}
export async function copy(text, msg = 'Copié.') {
  try { await navigator.clipboard.writeText(text); toast(msg, 'ok') } catch { const a = document.createElement('textarea'); a.value = text; document.body.append(a); a.select(); try { document.execCommand('copy'); toast(msg, 'ok') } catch { prompt('Copier :', text) } a.remove() }
}
export const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms) } };
/** Remplace le contenu d'un conteneur seulement s'il a change ; conserve le focus (data-k) pendant les rafraichissements en direct. */
const last = new WeakMap();
export function paint(el, html) {
  const s = String(html);
  if (!el || last.get(el) === s) return false;
  const fk = document.activeElement && el.contains(document.activeElement) ? document.activeElement.dataset.k : null;
  el.innerHTML = s; last.set(el, s);
  if (fk) el.querySelector(`[data-k="${CSS.escape(fk)}"]`)?.focus({ preventScroll: true });
  return true;
}
export const clearPaint = el => last.delete(el);

/* Favoris (par navigateur) : taches et machines epinglees en tete de liste. */
const FAV = 'ofsi-fav';
export const favs = kind => new Set(LS.get(FAV, {})[kind] || []);
export const isFav = (kind, id) => favs(kind).has(id);
export function toggleFav(kind, id) { const all = LS.get(FAV, {}), s = new Set(all[kind] || []); s.has(id) ? s.delete(id) : s.add(id); all[kind] = [...s]; LS.set(FAV, all); return s.has(id) }
export const star = (kind, id) => raw(`<button class="btn ghost sm ic" data-act="fav" data-kind="${esc(kind)}" data-id="${esc(id)}" data-k="fav-${esc(kind)}-${esc(id)}" aria-pressed="${isFav(kind, id)}" aria-label="${isFav(kind, id) ? 'Retirer des favoris' : 'Ajouter aux favoris'}" title="${isFav(kind, id) ? 'Retirer des favoris' : 'Ajouter aux favoris'}"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true" style="${isFav(kind, id) ? 'fill:var(--warn);stroke:var(--warn)' : ''}"><path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.2 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z"/></svg></button>`);
