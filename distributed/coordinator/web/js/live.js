/* Temps reel : WebSocket (snapshots + deltas par cle, reprise par curseur, detection de trou), repli sondage, alertes dedupliquees avec report, notifications navigateur avec cooldown. */
import { api, session, state, emit, setStatus } from './api.js';
import { LS, toast } from './util.js';
let ws = null, timer = null, backoff = 1000, poll = null, cursor = 0, rttAt = 0, pingN = 0, alive = false;
export const f = () => state.fresh;
const hooks = { onEvents: [] };
export const onEvents = fn => { hooks.onEvents.push(fn); return () => { const i = hooks.onEvents.indexOf(fn); if (i >= 0) hooks.onEvents.splice(i, 1) } };
function url() { return (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/api/v1/stream' }
export function start() {
  alive = true; connect(); clearInterval(poll); poll = setInterval(() => { if (!state.fresh.live || Date.now() - state.fresh.lastMsg > 30000) fallback(); }, 5000); fallback(); loadAlerts();
  clearInterval(start.safety); start.safety = setInterval(() => { if (state.fresh.live) { fallback(); loadAlerts() } }, 30000);
}
export function stop() { alive = false; clearTimeout(timer); clearInterval(poll); clearInterval(start.safety); if (ws) { const w = ws; ws = null; try { w.close() } catch { } } state.fresh.live = false; state.fresh.mode = 'off'; emit('fresh') }
async function fallback() {
  if (!session.tok || !navigator.onLine) return;   // hors ligne : aucune requete vouee a l'echec (pas de bruit dans la console)
  try { setStatus(await api('/api/v1/status')); state.fresh.lastMsg = state.fresh.live ? state.fresh.lastMsg : Date.now(); if (!state.fresh.live) { state.fresh.mode = 'poll'; emit('fresh') } } catch { }
}
function connect() {
  if (!alive || !session.tok || ws) return;
  let w; try { w = new WebSocket(url(), ['ofsi.v1', 'bearer.' + session.tok]) } catch { state.fresh.mode = 'poll'; emit('fresh'); return }
  ws = w;
  w.onopen = () => { backoff = 1000; state.fresh.lastMsg = Date.now() };
  w.onmessage = e => { state.fresh.lastMsg = Date.now(); let m; try { m = JSON.parse(e.data) } catch { return } handle(m) };
  w.onclose = () => { if (ws === w) { ws = null; state.fresh.live = false; state.fresh.mode = 'poll'; emit('fresh'); if (alive) { const d = Math.min(30000, backoff) * (.8 + Math.random() * .4); backoff = Math.min(30000, backoff * 2); timer = setTimeout(connect, d) } } };
  w.onerror = () => { try { w.close() } catch { } };
}
const send = o => { if (ws && ws.readyState === 1) ws.send(JSON.stringify(o)) };
export function ping() { pingN++; rttAt = Date.now(); send({ op: 'ping', n: pingN }) }
let aT = null; const soon = () => { clearTimeout(aT); aT = setTimeout(loadAlerts, 600) };
function handle(m) {
  if (m.type === 'hello') {
    state.fresh.live = true; state.fresh.mode = 'live'; state.fresh.skew = Date.now() / 1000 - m.t; cursor = m.cursor; state.console = state.console || null; setStatus(m.status);
    api('/api/v1/events?latest=1&limit=200').then(r => { state.events = r.reverse(); emit('events') }).catch(() => { }); soon(); emit('fresh');
  } else if (m.type === 'events') {
    cursor = m.cursor; state.events = [...state.events, ...m.events].slice(-600); emit('events'); hooks.onEvents.forEach(fn => fn(m.events)); for (const e of m.events) if (e.severity === 'error' || e.type === 'task_failed') notifyEvent(e); soon();
  } else if (m.type === 'status') {
    setStatus({ ...state.status, ...m.changed }); if (m.keys.some(k => ['workers', 'tasks', 'blocked'].includes(k))) soon(); emit('delta');
  } else if (m.type === 'pong' && m.n === pingN) { state.fresh.rtt = Date.now() - rttAt; emit('fresh') }
}
export async function loadAlerts() {
  if (!session.tok || !navigator.onLine) return;
  try { state.alerts = await api('/api/v1/alerts'); emit('alerts'); notifyAlerts() } catch { }
}
/* ---------- alertes : report + notifications ---------- */
/* `ofsi-ack` : schéma v2 { v: 2, items: { clé: { t, début } } } écrit par todo.js ; l'ancien format (clé -> date de fin) reste lu. */
export const ackMap = () => { const a = LS.get('ofsi-ack', {}) || {}; return a.v === 2 ? (a.items || {}) : a };
const ackOn = (e, n) => e != null && (typeof e === 'number' ? e > n : (e.t === 0 || e.t > n));
export function snooze(key, sec) { const items = { ...ackMap() }; delete items.v; delete items.items; for (const k in items) if (typeof items[k] === 'number') items[k] = { t: items[k], début: null }; items[key] = { t: Date.now() / 1000 + sec, début: null }; LS.set('ofsi-ack', { v: 2, items }); emit('alerts') }
export const visibleAlerts = () => { const a = ackMap(), n = Date.now() / 1000; return state.alerts.alerts.filter(x => !ackOn(a[x.key], n)) };
const COOLDOWN = 1800;
export const notifOn = () => 'Notification' in window && Notification.permission === 'granted' && LS.get('ofsi-notif', false);
function push(title, body, tag) {
  if (!notifOn()) return; const o = { body, tag, icon: '/icon.svg', badge: '/icon.svg' };
  navigator.serviceWorker?.ready.then(r => r.showNotification(title, o)).catch(() => { try { new Notification(title, o) } catch { } });
}
function notifyAlerts() {
  if (!notifOn()) return; const sent = LS.get('ofsi-notified', {}), now = Date.now() / 1000; let ch = false;
  for (const a of visibleAlerts()) { if (a.severity === 'info') continue; if (!sent[a.key] || now - sent[a.key] > COOLDOWN) { push(a.title, a.detail || a.advice, a.key); sent[a.key] = now; ch = true } }
  if (ch) LS.set('ofsi-notified', sent);
}
function notifyEvent(e) {
  if (!notifOn()) return; const sent = LS.get('ofsi-notified', {}), k = 'ev:' + e.type + ':' + (e.task_id || ''), now = Date.now() / 1000;
  if (sent[k] && now - sent[k] < COOLDOWN) return; sent[k] = now; LS.set('ofsi-notified', sent); push(e.type + (e.task_id ? ' · ' + e.task_id : ''), e.cause || 'Voir les journaux.', k);
}
export async function toggleNotifications() {
  if (!('Notification' in window)) { toast('Notifications non prises en charge par ce navigateur.', 'err'); return false }
  if (LS.get('ofsi-notif', false)) { LS.set('ofsi-notif', false); toast('Notifications désactivées.'); emit('alerts'); return false }
  const p = Notification.permission === 'granted' ? 'granted' : await Notification.requestPermission();
  if (p === 'granted') { LS.set('ofsi-notif', true); toast('Notifications activées (une par alerte toutes les 30 min au plus).', 'ok'); emit('alerts'); return true }
  toast('Autorisation refusée : à modifier dans les réglages du navigateur.', 'err'); return false;
}
