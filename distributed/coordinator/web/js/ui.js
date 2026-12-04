/* Composants superposes : tiroir, dialogue, confirmation, menu contextuel. Focus pris puis restitue, Echap ferme, Tab piege dans la fenetre, defilement de l'arriere-plan non bloque inutilement. */
import { $, esc, h, raw, icon } from './util.js';
const FOCUSABLE = 'a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex]:not([tabindex="-1"])';
let stack = [];
function trap(el, onClose) {
  const prev = document.activeElement;
  const key = e => {
    if (e.key === 'Escape') { e.stopPropagation(); onClose(); return }
    if (e.key !== 'Tab') return;
    const f = [...el.querySelectorAll(FOCUSABLE)].filter(x => x.offsetParent !== null); if (!f.length) return;
    const a = f[0], b = f.at(-1);
    if (e.shiftKey && document.activeElement === a) { b.focus(); e.preventDefault() } else if (!e.shiftKey && document.activeElement === b) { a.focus(); e.preventDefault() }
  };
  el.addEventListener('keydown', key);
  setTimeout(() => (el.querySelector('[autofocus]') || el.querySelector(FOCUSABLE))?.focus({ preventScroll: true }), 30);
  return () => { el.removeEventListener('keydown', key); prev && prev.isConnected && prev.focus({ preventScroll: true }) };
}
function layer(el, scrimClose) {
  const scrim = document.createElement('div'); scrim.className = 'scrim'; document.body.append(scrim, el);
  let closed = false; const restore = trap(el, close);
  function close() { if (closed) return; closed = true; restore(); scrim.remove(); el.remove(); stack = stack.filter(x => x !== api); api.onClose?.() }
  if (scrimClose) scrim.onclick = close;
  const api = { el, close, onClose: null }; stack.push(api); return api;
}
export const closeAll = () => [...stack].forEach(x => x.close());
export function drawer({ title, sub = '', badges = '', tabs = null, body = '', footer = '' }) {
  const el = document.createElement('aside'); el.className = 'drawer'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', title);
  el.innerHTML = `<header><div style="min-width:0;flex:1"><h2>${esc(title)}</h2><div class="sub" data-sub>${esc(sub)}</div><div class="row" style="margin-top:8px" data-badges>${badges}</div></div><button class="btn ghost ic" data-close aria-label="Fermer">${icon('x')}</button></header>`
    + (tabs ? `<div class="tabs" role="tablist">${tabs.map((t, i) => `<button role="tab" data-tab="${esc(t[0])}" aria-selected="${i === 0}">${esc(t[1])}</button>`).join('')}</div>` : '')
    + `<div class="body" data-body>${body}</div><footer data-footer>${footer}</footer>`;
  const c = layer(el, true); el.querySelector('[data-close]').onclick = c.close;
  c.body = el.querySelector('[data-body]'); c.footer = el.querySelector('[data-footer]'); c.setBadges = v => el.querySelector('[data-badges]').innerHTML = v; c.setSub = v => el.querySelector('[data-sub]').textContent = v;
  c.onTab = fn => el.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { el.querySelectorAll('[data-tab]').forEach(x => x.setAttribute('aria-selected', x === b)); fn(b.dataset.tab) });
  return c;
}
export function dialog({ title, body = '', footer = '', wide = false }) {
  const el = document.createElement('section'); el.className = 'dlg'; if (wide) el.style.width = 'min(900px,calc(100% - 24px))'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', title);
  el.innerHTML = `<header><h2>${esc(title)}</h2><button class="btn ghost ic" data-close aria-label="Fermer">${icon('x')}</button></header><div class="body" data-body>${body}</div><footer data-footer>${footer}</footer>`;
  const c = layer(el, false); el.querySelector('[data-close]').onclick = c.close; c.body = el.querySelector('[data-body]'); c.footer = el.querySelector('[data-footer]'); return c;
}
export function confirmDialog({ title, text, ok = 'Confirmer', danger = false }) {
  return new Promise(res => {
    const d = dialog({ title, body: `<p>${esc(text)}</p>`, footer: `<button class="btn" data-no>Retour</button><button class="btn ${danger ? 'dng' : 'pri'}" data-yes autofocus>${esc(ok)}</button>` });
    let done = false; const fin = v => { if (!done) { done = true; res(v); d.close() } };
    d.el.querySelector('[data-no]').onclick = () => fin(false); d.el.querySelector('[data-yes]').onclick = () => fin(true); d.onClose = () => { if (!done) { done = true; res(false) } };
  });
}
export function menu(anchor, items) {
  document.querySelector('.menu')?.remove();
  const el = document.createElement('div'); el.className = 'menu'; el.setAttribute('role', 'menu');
  el.innerHTML = items.filter(Boolean).map((it, i) => `<button role="menuitem" data-i="${i}" class="${it.danger ? 'dng' : ''}">${it.icon ? icon(it.icon).s : ''}${esc(it.label)}</button>`).join('');
  document.body.append(el);
  const r = anchor.getBoundingClientRect(), w = el.offsetWidth, hh = el.offsetHeight;
  el.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.right - w)) + 'px'; el.style.top = (r.bottom + hh + 8 > innerHeight ? Math.max(8, r.top - hh - 4) : r.bottom + 4) + 'px';
  const live = items.filter(Boolean); const close = () => { el.remove(); document.removeEventListener('pointerdown', away, true); document.removeEventListener('keydown', key, true); anchor.focus?.({ preventScroll: true }) };
  const away = e => { if (!el.contains(e.target)) close() };
  const key = e => { if (e.key === 'Escape') { e.stopPropagation(); close() } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { const b = [...el.querySelectorAll('button')], i = b.indexOf(document.activeElement); b[(i + (e.key === 'ArrowDown' ? 1 : -1) + b.length) % b.length].focus(); e.preventDefault() } };
  el.onclick = e => { const b = e.target.closest('button[data-i]'); if (!b) return; close(); live[+b.dataset.i].run() };
  document.addEventListener('pointerdown', away, true); document.addEventListener('keydown', key, true); el.querySelector('button')?.focus();
}
