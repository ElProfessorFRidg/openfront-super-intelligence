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
/* Preference de theme : 'dark' | 'light' | 'system' ; relit aussi l'ancien format JSON ("light") et la valeur brute (light). */
export function themePref() { try { const t = String(localStorage.getItem('ofsi-theme') || '').replace(/"/g, ''); return t === 'dark' || t === 'light' ? t : 'system' } catch { return 'system' } }
const nf = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
/* Nom affiché d'une tâche ou d'une expérience : jamais l'identifiant brut (t_…, exp_…) en texte principal. */
const RAWID = /^(t|w|exp|e|x)_[0-9a-f]{4,}$/i;
export const taskTitle = t => { const n = t && t.name; return n && !RAWID.test(n) ? n : 'Tâche sans nom' };
export const expTitle = e => { const n = e && (e.title || e.name); return n && !RAWID.test(n) ? n : 'Expérience sans titre' };
export const num = (v, d = 'Inconnu') => v == null || Number.isNaN(v) ? d : nf.format(v);
export const pct = (v, d = 'Inconnu') => v == null || Number.isNaN(v) ? d : Math.round(v * 100) + ' %';
export const dt = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'short', timeStyle: 'medium' });
export const hm = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
export function ago(t, now = Date.now() / 1000) {
  if (!t) return 'jamais';
  const s = Math.max(0, now - t);
  if (s < 5) return 'à l’instant';
  if (s < 90) return 'il y a ' + Math.round(s) + ' s';
  if (s < 5400) return 'il y a ' + Math.round(s / 60) + ' min';
  if (s < 129600) return 'il y a ' + Math.round(s / 3600) + ' h';
  return 'il y a ' + Math.round(s / 86400) + ' j';
}
export function dur(sec) {
  if (sec == null) return 'Inconnu';
  if (sec < 60) return Math.round(sec) + ' s';
  if (sec < 3600) return Math.round(sec / 60) + ' min';
  return nf.format(sec / 3600) + ' h';
}
export const bytes = n => n == null ? 'Inconnu' : n < 1024 ? nf.format(n) + ' o' : n < 2 ** 20 ? nf.format(n / 1024) + ' Ko' : n < 2 ** 30 ? nf.format(n / 2 ** 20) + ' Mo' : nf.format(n / 2 ** 30) + ' Go';
/* Icones : un seul style (trait 1,75, bouts arrondis), reprises du prototype ; les anciens noms restent valides. Valeur = contenu SVG (la classe .f remplit la forme). */
const p = d => `<path d="${d}"/>`;
const P = {
  home: p('M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1z'),
  tasks: p('M9 6h11M9 12h11M9 18h11') + '<path class="f" d="M4.5 4.8a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4zm0 6a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4zm0 6a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4z"/>',
  server: '<rect x="3" y="4" width="18" height="12" rx="2.5"/><path d="M8 20h8M12 16v4"/>',
  results: p('M4 20h16') + p('M7 16v-5M12 16V6M17 16v-8'),
  grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="2"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="2"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="2"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="2"/>',
  plus: p('M12 5v14M5 12h14'), x: p('M6 6l12 12M18 6 6 18'),
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  refresh: p('M4 12a8 8 0 1 0 2.4-5.7') + p('M4 4v4.5h4.5'),
  arrow: p('M5 12h14M13 6l6 6-6 6'), chev: p('m9 5 7 7-7 7'), check: p('m5 12.5 4.5 4.5L19 7.5'), pause: p('M9 6v12M15 6v12'),
  play: '<path class="f" d="M8 5.5v13l10-6.5z"/>', stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  chart: p('M4 19h16') + p('m5 15 4.5-4.5 3.5 3 6-6.5'), expand: p('M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7'),
  logs: p('M6 3.5h8l4 4V20a.5.5 0 0 1-.5.5h-11A.5.5 0 0 1 6 20z') + p('M14 3.5V8h4M9 12h6M9 15.5h6'),
  flask: p('M9.5 3.5h5M10 3.5v6L4.8 18.3A1.5 1.5 0 0 0 6.1 20.5h11.8a1.5 1.5 0 0 0 1.3-2.2L14 9.5v-6M7.5 15h9'),
  newtask: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8.5v7M8.5 12h7"/>',
  branch: '<circle cx="7" cy="5.5" r="2"/><circle cx="7" cy="18.5" r="2"/><circle cx="17" cy="8" r="2"/><path d="M7 7.5v9M17 10c0 4-10 2.5-10 6.5"/>',
  pilot: '<circle cx="12" cy="13" r="7.5"/><path d="M12 13l4-4M12 5.5V4"/>',
  storage: '<ellipse cx="12" cy="6" rx="7" ry="2.5"/><path d="M5 6v12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V6M5 12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="m11 12 8.5-8.5M16 7l2.5 2.5M14 9l2 2"/>',
  pulse: p('M3 12h4l2.5-6 5 12 2.5-6H21'), tool: p('M14.5 6.5a4 4 0 0 0 5 5L12 19a2.1 2.1 0 0 1-3-3z') + p('M14.5 6.5 17 4l3 3-2.5 2.5'),
  sliders: p('M4 7h9M17 7h3M4 17h3M11 17h9') + '<circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  down: p('M12 4v11M7.5 10.5 12 15l4.5-4.5M5 20h14'), later: '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/>',
  more: '<path class="f" d="M5.5 10.6a1.4 1.4 0 1 1 0 2.8 1.4 1.4 0 0 1 0-2.8zm6.5 0a1.4 1.4 0 1 1 0 2.8 1.4 1.4 0 0 1 0-2.8zm6.5 0a1.4 1.4 0 1 1 0 2.8 1.4 1.4 0 0 1 0-2.8z"/>',
  copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2.5"/><path d="M15.5 8.5V6a1.5 1.5 0 0 0-1.5-1.5H6A1.5 1.5 0 0 0 4.5 6v8A1.5 1.5 0 0 0 6 15.5h2.5"/>',
  logout: p('M14 4.5H6.5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1H14M10.5 12H20M16.5 8.5 20 12l-3.5 3.5'), back: p('M19 12H5M11 6l-6 6 6 6'),
  pin: p('M9 3.5h6l-1 5 3.5 3.5h-11L10 8.5zM12 12v8.5'), bell: p('M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0'),
  edit: p('M4 20h4L19 9l-4-4L4 16z') + p('m13.5 6.5 4 4'), star: p('m12 4 2.4 5 5.4.7-4 3.8 1 5.4L12 16.3 7.2 18.9l1-5.4-4-3.8 5.4-.7z'),
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4"/>',
  moon: p('M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z'), auto: '<circle cx="12" cy="12" r="8"/><path class="f" d="M12 4a8 8 0 0 1 0 16z"/>',
  laptop: '<rect x="5" y="5" width="14" height="10" rx="1.5"/><path d="M2.5 19h21"/>', archive: '<rect x="3.5" y="4.5" width="17" height="4" rx="1"/><path d="M5 8.5V19a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8.5M10 12.5h4"/>',
  elsewhere: p('M4 8h13M13 4l4 4-4 4M20 16H7M11 12l-4 4 4 4'),
  // anciens noms conservés (trait unique, même épaisseur)
  cog: '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14 3h-4l-.4 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2L10 21h4l.4-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z"/>',
  ext: p('M14 4h6v6M20 4l-9 9M18 14v5H5V6h5'), warn: p('M12 4l9 16H3zM12 10v4M12 17h.01'), info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>', bolt: p('M13 3L5 14h6l-1 7 8-11h-6z'), box: p('M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10'),
  link: p('M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1'), trash: p('M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13'),
  cpu: '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4"/>',
};
P.machines = P.server; P.journal = P.logs; P.close = P.x; P.retry = P.refresh; P.update = P.down; P.download = P.down; P.dots = P.more;
export const icon = (n, cls = '') => raw(`<svg class="ico ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n] || P.info}</svg>`);
/* Glyphes d'etat (forme + mot : jamais la couleur seule). */
const GL = {
  failed: '<path d="M8 1.8 15 14.2H1z" fill="currentColor"/>',
  offline: '<rect x="2" y="2" width="12" height="12" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 11.5l7-7" stroke="currentColor" stroke-width="1.8"/>',
  pending: '<path d="M8 1.5 14.5 8 8 14.5 1.5 8z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  busy: '<circle cx="8" cy="8" r="6.2" fill="currentColor"/>',
  free: '<circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  paused: '<rect x="3" y="2.5" width="3.4" height="11" rx="1" fill="currentColor"/><rect x="9.6" y="2.5" width="3.4" height="11" rx="1" fill="currentColor"/>',
  running: '<circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" stroke-opacity=".3" stroke-width="2.4"/><path d="M8 2.4A5.6 5.6 0 1 1 2.6 9.5" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>',
  queue: '<rect x="2" y="2.5" width="12" height="2.6" rx="1.3" fill="currentColor"/><rect x="2" y="6.7" width="12" height="2.6" rx="1.3" fill="currentColor"/><rect x="2" y="10.9" width="12" height="2.6" rx="1.3" fill="currentColor"/>',
  warn: '<path d="M8 2.2 14.6 13.8H1.4z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M8 6.5v3.2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><circle cx="8" cy="11.7" r=".95" fill="currentColor"/>',
  done: '<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="m5 8.2 2 2 4-4.2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  live: '<circle cx="8" cy="8" r="3.4" fill="currentColor"/><circle cx="8" cy="8" r="6.4" fill="none" stroke="currentColor" stroke-width="1.4"/>',
};
export const glyph = (n, cls = '') => raw(`<svg class="glyph ${cls}" viewBox="0 0 16 16" aria-hidden="true">${GL[n] || GL.pending}</svg>`);
/* Pluriel francais : plural(2, 'tâche') -> « 2 tâches » ; plural(1, 'cheval', 'chevaux'). */
export const plural = (n, one, many) => `${n} ${n > 1 ? (many || one + 's') : one}`;
/* Message bref ; `action` = { label, run } ajoute un bouton (ex. « Annuler » après une pause) et allonge la durée d'affichage. */
export function toast(msg, kind = '', action = null) {
  const box = $('#toasts'); if (!box) return;
  const el = document.createElement('div'); el.className = 'toast ' + kind; el.setAttribute('role', kind === 'err' ? 'alert' : 'status');
  const t = document.createElement('span'); t.textContent = msg; el.append(t);
  if (action) { const b = document.createElement('button'); b.type = 'button'; b.className = 'toast-act'; b.textContent = action.label; b.onclick = () => { el.remove(); action.run() }; el.append(b) }
  box.append(el);
  setTimeout(() => el.remove(), kind === 'err' ? 7000 : action ? 8000 : 4200);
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
export const star = (kind, id) => raw(`<button class="btn ghost sm ic" data-act="fav" data-kind="${esc(kind)}" data-id="${esc(id)}" data-k="fav-${esc(kind)}-${esc(id)}" aria-pressed="${isFav(kind, id)}" aria-label="${isFav(kind, id) ? 'Retirer des favoris' : 'Ajouter aux favoris'}" title="${isFav(kind, id) ? 'Retirer des favoris' : 'Ajouter aux favoris'}">${icon('star').s}</button>`);
