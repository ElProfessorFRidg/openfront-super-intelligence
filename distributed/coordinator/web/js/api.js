/* Session, appels API, magasin d'etat reactif (abonnements), historique de la session pour les mini-courbes. */
export const session = { tok: '', write: false, role: '' };
try { session.tok = sessionStorage.getItem('ofsi_tok') || '' } catch { }
export const setToken = t => { session.tok = t; try { t ? sessionStorage.setItem('ofsi_tok', t) : sessionStorage.removeItem('ofsi_tok') } catch { } };
const authListeners = new Set();
export const onAuthLost = fn => authListeners.add(fn);
export async function api(path, body, { timeout = 10000, method } = {}) {
  const r = await fetch(path, { method: method || (body !== undefined ? 'POST' : 'GET'), headers: { Authorization: 'Bearer ' + session.tok, 'Content-Type': 'application/json' }, body: body !== undefined ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(timeout) });
  if (r.status === 401) { authListeners.forEach(f => f()); throw new Error('Session expirée ou jeton invalide.') }
  let j = null; try { j = await r.json() } catch { }
  if (!r.ok) throw new Error((j && j.error) || 'Erreur ' + r.status);
  return j;
}
const subs = new Set();
export const state = { status: null, alerts: { alerts: [], counts: { error: 0, warning: 0, info: 0 } }, events: [], console: null, history: [], fresh: { live: false, lastMsg: 0, rtt: null, skew: null, mode: 'off' }, tasks: [], tasksAt: 0 };
export const subscribe = fn => { subs.add(fn); return () => subs.delete(fn) };
export function emit(what) { subs.forEach(f => { try { f(what) } catch (e) { console.error(e) } }) }
export function setStatus(s) {
  state.status = s;
  const now = Date.now() / 1000, last = state.history.at(-1);
  if (!last || now - last.t >= 4) {
    const T = s.tasks || {}, on = (s.workers || []).filter(w => w.online);
    state.history.push({ t: now, online: on.length, running: (T.running || 0) + (T.leased || 0), queue: (T.ready || 0) + (T.waiting || 0), failed: T.failed || 0, done: T.succeeded || 0,
      load: on.length ? on.reduce((a, w) => a + loadOf(w), 0) / on.length : 0 });
    if (state.history.length > 120) state.history.shift();
  }
  emit('status');
}
export function loadOf(w) { const c = w.hw?.cores || 1, l = w.live?.load1; return l == null ? 0 : Math.min(1, l / c) }
