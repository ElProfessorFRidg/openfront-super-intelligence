/* Couches : tiroir (feuille pleine hauteur sur iPhone, volet de droite sur PC), dialogue et confirmation (feuille basse / fenetre centree), menu (feuille d'actions / menu flottant), glissiere de confirmation.
   Toutes : role=dialog + aria-modal + nom accessible, Tab piege, Echap ferme, arriere-plan inerte, focus rendu a l'element d'origine (ou au suivant s'il a disparu), une confirmation ouverte depuis un tiroir ramene au tiroir. */
import { $, esc, icon } from './util.js';
const FOCUSABLE = 'a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),summary,[tabindex]:not([tabindex="-1"])';
const visible = x => x.offsetParent !== null || x.getClientRects().length > 0;
let stack = [], uid = 0;
const desk = () => matchMedia('(min-width: 900px)').matches;

/* Element a qui rendre le focus : l'origine, sinon le premier element encore present qui la suivait dans l'ordre de tabulation, sinon la page. */
function focusPlan(from) {
  const prev = from || document.activeElement, all = [...document.querySelectorAll(FOCUSABLE)].filter(visible), i = all.indexOf(prev), k = prev?.dataset?.k;
  const after = i >= 0 ? all.slice(i + 1, i + 12) : [];
  return () => {
    let t = prev && prev !== document.body && prev.isConnected && visible(prev) ? prev : null;
    if (!t && k) t = document.querySelector(`[data-k="${CSS.escape(k)}"]`);
    if (!t) t = after.find(x => x.isConnected && visible(x));
    (t || $('#view') || document.body).focus?.({ preventScroll: true });
  };
}
function syncInert() {
  const top = stack.at(-1); const app = $('#app');
  if (app) app.inert = stack.length > 0;
  stack.forEach(l => { l.el.inert = l !== top });
  document.body.classList.toggle('has-layer', stack.length > 0);
}
/* Echap, hors des couches qui le gerent elles-memes (menu, recherche : stopPropagation) */
document.addEventListener('keydown', e => { if (e.key === 'Escape' && stack.length && !e.defaultPrevented) { e.stopPropagation(); stack.at(-1).close() } });
function trapTab(el) {
  el.addEventListener('keydown', e => {
    if (e.key !== 'Tab') return;
    const f = [...el.querySelectorAll(FOCUSABLE)].filter(visible); if (!f.length) { e.preventDefault(); return }
    const a = f[0], b = f.at(-1);
    if (e.shiftKey && (document.activeElement === a || !el.contains(document.activeElement))) { b.focus(); e.preventDefault() } else if (!e.shiftKey && (document.activeElement === b || !el.contains(document.activeElement))) { a.focus(); e.preventDefault() }
  });
}
/* Fermeture par glissement vers le bas sur la poignee (iPhone) */
function dragToClose(el, zone, close) {
  let y0 = null, dy = 0;
  zone.addEventListener('pointerdown', e => { y0 = e.clientY; dy = 0; try { zone.setPointerCapture(e.pointerId) } catch { } el.style.transition = 'none' });
  zone.addEventListener('pointermove', e => { if (y0 == null) return; dy = Math.max(0, e.clientY - y0); el.style.transform = `translateY(${dy}px)` });
  const end = () => { if (y0 == null) return; y0 = null; el.style.transition = 'transform .3s cubic-bezier(.2,.8,.2,1)'; if (dy > 110) close(); else el.style.transform = ''; };
  zone.addEventListener('pointerup', end); zone.addEventListener('pointercancel', end);
}
function layer(el, scrimClose) {
  const restore = focusPlan(), scrim = document.createElement('div'); scrim.className = 'scrim' + (stack.length ? ' sub' : ''); scrim.style.cssText = stack.length ? '-webkit-backdrop-filter:none;backdrop-filter:none;background:transparent' : '';
  document.body.append(scrim, el);
  let closed = false;
  function close() { if (closed) return; closed = true; stack = stack.filter(x => x !== api); scrim.remove(); el.remove(); syncInert(); restore(); api.onClose?.() }
  if (scrimClose) scrim.onclick = close; else scrim.onclick = () => (el.querySelector('[autofocus]') || el.querySelector(FOCUSABLE))?.focus({ preventScroll: true });
  const api = { el, close, onClose: null }; stack.push(api); syncInert(); trapTab(el);
  el.querySelectorAll('[data-grab]').forEach(z => dragToClose(el, z, close));
  requestAnimationFrame(() => (el.querySelector('[autofocus]') || el.querySelector('.body input,.body select,.body textarea') || el.querySelector('[data-close]') || el.querySelector(FOCUSABLE))?.focus({ preventScroll: true }));
  return api;
}
export const closeAll = () => [...stack].reverse().forEach(x => x.close());
const grab = '<div class="grab-zone" data-grab><div class="grab"></div></div>';
export function drawer({ title, sub = '', badges = '', tabs = null, body = '', footer = '' }) {
  const id = 'dw' + ++uid, el = document.createElement('aside'); el.className = 'drawer'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', id);
  el.innerHTML = grab + `<header><div class="u-grow"><div class="sub" data-sub>${esc(sub)}</div><h2 id="${id}">${esc(title)}</h2><div class="row u-mt8" data-badges>${badges}</div></div><button class="btn ghost ic" data-close aria-label="Fermer">${icon('x')}</button></header>`
    + (tabs ? `<div class="tabs" role="tablist">${tabs.map((t, i) => `<button role="tab" data-tab="${esc(t[0])}" aria-selected="${i === 0}">${esc(t[1])}</button>`).join('')}</div>` : '')
    + `<div class="body" data-body>${body}</div><footer data-footer>${footer}</footer>`;
  const c = layer(el, true); el.querySelector('[data-close]').onclick = c.close;
  c.body = el.querySelector('[data-body]'); c.footer = el.querySelector('[data-footer]'); c.setBadges = v => el.querySelector('[data-badges]').innerHTML = v; c.setSub = v => el.querySelector('[data-sub]').textContent = v;
  c.onTab = fn => el.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { el.querySelectorAll('[data-tab]').forEach(x => x.setAttribute('aria-selected', x === b)); fn(b.dataset.tab) });
  return c;
}
export function dialog({ title, body = '', footer = '', wide = false, scrimClose = false }) {
  const id = 'dl' + ++uid, el = document.createElement('section'); el.className = 'dlg' + (wide ? ' wide' : ''); el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', id);
  el.innerHTML = grab + `<header><h2 id="${id}">${esc(title)}</h2><button class="btn ghost ic" data-close aria-label="Fermer">${icon('x')}</button></header><div class="body" data-body>${body}</div><footer data-footer>${footer}</footer>`;
  const c = layer(el, scrimClose); el.querySelector('[data-close]').onclick = c.close; c.body = el.querySelector('[data-body]'); c.footer = el.querySelector('[data-footer]'); return c;
}
export function confirmDialog({ title, text, ok = 'Confirmer', danger = false }) {
  return new Promise(res => {
    const d = dialog({ title, body: `<p>${esc(text)}</p>`, footer: `<button class="btn" data-no>Retour</button><button class="btn ${danger ? 'dng' : 'pri'}" data-yes>${esc(ok)}</button>`, scrimClose: true });   // une confirmation n'a rien à perdre : toucher le fond vaut « Retour »
    let done = false; const fin = v => { if (!done) { done = true; res(v); d.close() } };
    d.el.querySelector('[data-no]').onclick = () => fin(false); d.el.querySelector('[data-yes]').onclick = () => fin(true); d.onClose = () => { if (!done) { done = true; res(false) } };
    requestAnimationFrame(() => d.el.querySelector('[data-yes]').focus({ preventScroll: true }));
  });
}
export function menu(anchor, items) {
  document.querySelector('.menu')?.remove(); document.querySelector('.menu-scrim')?.remove();
  const live = items.filter(Boolean), restore = focusPlan(anchor), el = document.createElement('div'); el.className = 'menu'; el.setAttribute('role', 'menu'); el.setAttribute('aria-label', 'Actions');
  el.innerHTML = live.map((it, i) => `<button role="menuitem" data-i="${i}" class="${it.danger ? 'dng' : ''}">${it.icon ? icon(it.icon).s : ''}${esc(it.label)}</button>`).join('');
  let scrim = null; if (!desk()) { scrim = document.createElement('div'); scrim.className = 'scrim menu-scrim'; scrim.style.zIndex = 71; if (stack.length) scrim.style.cssText += ';-webkit-backdrop-filter:none;backdrop-filter:none;background:transparent'; document.body.append(scrim) }
  document.body.append(el);
  if (desk()) { const r = anchor.getBoundingClientRect(), w = el.offsetWidth, hh = el.offsetHeight; el.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.right - w)) + 'px'; el.style.top = (r.bottom + hh + 8 > innerHeight ? Math.max(8, r.top - hh - 4) : r.bottom + 4) + 'px' }
  let closed = false;
  const close = () => { if (closed) return; closed = true; el.remove(); scrim?.remove(); document.removeEventListener('pointerdown', away, true); document.removeEventListener('keydown', key, true); restore() };
  const away = e => { if (!el.contains(e.target)) { if (scrim && e.target === scrim) e.preventDefault(); close() } };
  const key = e => { if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); close() } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { const b = [...el.querySelectorAll('button')], i = b.indexOf(document.activeElement); b[(i + (e.key === 'ArrowDown' ? 1 : -1) + b.length) % b.length].focus(); e.preventDefault() } else if (e.key === 'Tab') { e.preventDefault(); const b = [...el.querySelectorAll('button')], i = b.indexOf(document.activeElement); b[(i + (e.shiftKey ? -1 : 1) + b.length) % b.length].focus() } };
  el.onclick = e => { const b = e.target.closest('button[data-i]'); if (!b) return; close(); live[+b.dataset.i].run() };
  document.addEventListener('pointerdown', away, true); document.addEventListener('keydown', key, true); el.querySelector('button')?.focus({ preventScroll: true });
}
/* Glissiere de confirmation : un geste volontaire pour une action lourde. Au doigt ou a la souris (glisser > 86 %), ou « click » / Entree / Espace sur le pouce (equivalents clavier).
   Usage : const s = slideConfirm({ label: 'Glisser pour approuver', ariaLabel: 'Approuver ea67dc90', onConfirm: () => ... }); conteneur.append(s); s.setDisabled(true) pour griser. */
export function slideConfirm({ label = 'Glisser pour confirmer', ariaLabel = '', onConfirm, disabled = false } = {}) {
  const el = document.createElement('div'); el.className = 'slide'; el.dataset.slide = '';
  el.innerHTML = `<span class="slide-fill"></span><span class="slide-l" aria-hidden="true">${esc(label)}</span><button type="button" class="slide-k" aria-label="${esc(ariaLabel || label)}">${icon('arrow').s}</button>`;
  const k = el.querySelector('.slide-k'), fill = el.querySelector('.slide-fill'); let drag = null, justDragged = false, busy = false;
  const max = () => el.clientWidth - k.offsetWidth - 8;
  const set = p => { k.style.transform = `translateX(${p * max()}px)`; fill.style.transform = `scaleX(${(k.offsetWidth + 8 + p * max()) / el.clientWidth})`; el.style.setProperty('--p', p) };
  const reset = () => { set(0); el.classList.remove('done') };
  const fire = async () => { if (busy || k.disabled) return; busy = true; try { await onConfirm?.() } finally { busy = false; reset() } };
  k.addEventListener('pointerdown', e => { if (k.disabled) return; try { k.setPointerCapture(e.pointerId) } catch { } drag = { x0: e.clientX, y0: e.clientY, id: e.pointerId, axis: null, p: 0 } });
  k.addEventListener('pointermove', e => {
    if (!drag) return; const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0;
    if (!drag.axis && Math.hypot(dx, dy) > 6) { drag.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y'; if (drag.axis === 'x') { try { k.setPointerCapture(drag.id) } catch { } el.classList.add('dragging') } }
    if (drag.axis !== 'x') return; e.preventDefault(); drag.p = Math.max(0, Math.min(max(), dx)) / max(); set(drag.p);
  });
  const end = () => { if (!drag) return; const d = drag; drag = null; el.classList.remove('dragging'); if (d.axis !== 'x') return; justDragged = true; setTimeout(() => justDragged = false, 400); if (d.p > .86) { set(1); el.classList.add('done'); fire() } else set(0) };
  k.addEventListener('pointerup', end); k.addEventListener('pointercancel', () => { if (drag) { drag = null; el.classList.remove('dragging'); set(0) } });
  k.addEventListener('click', e => { e.preventDefault(); if (justDragged) return; fire() });
  el.setDisabled = b => { k.disabled = !!b; el.setAttribute('aria-disabled', String(!!b)) }; if (disabled) el.setDisabled(true);
  return el;
}
