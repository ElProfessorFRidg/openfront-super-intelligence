/* « À traiter » : source unique des éléments qui demandent une décision. L'accueil les affiche, le badge du dock et l'état de la coque les comptent.
   Composition (architecture §3.2) : une entrée par tâche échouée des dernières 24 h, alertes serveur hors échecs (titres recomposés ici), versions en essai ou à approuver.
   API : todoItems() · todoCount() · subscribeTodo(fn) · refreshTodo() · actions : retryTask, classer, reporter, classerTout · isAcked(clé, début).
   Classement : événement d'attention -> POST /api/v1/events/ack ; sinon (et en plus, pour qu'un élément qui reste visible côté serveur disparaisse) classement local `ofsi-ack`
   au schéma versionné { v: 2, items: { clé: { t, début } } } : t = fin du report en secondes (0 = classé jusqu'à une nouvelle occurrence), début = date de début de l'élément
   (un élément dont le début est plus récent réapparaît). L'ancien format { clé: date de fin de report } est relu et converti, jamais effacé. */
import { api, session, state, subscribe } from './api.js';
import { LS, plural, num } from './util.js';
import { eventInfo } from './labels.js';
import { loadAlerts } from './live.js';
import { runtimeState } from './pages/shared.js';

const ACK = 'ofsi-ack', DAY = 86400, now = () => Date.now() / 1000;
const subs = new Set();
export const subscribeTodo = fn => { subs.add(fn); return () => subs.delete(fn) };

/* ---------- classement local (schéma v2) ---------- */
function readAck() {
  let a = LS.get(ACK, {}); if (!a || typeof a !== 'object' || Array.isArray(a)) a = {};
  const items = a.v === 2 && a.items && typeof a.items === 'object' ? { ...a.items } : {}; let dirty = a.v !== 2;
  for (const [k, v] of Object.entries(a)) if (k !== 'v' && k !== 'items' && typeof v === 'number') { if (!items[k]) items[k] = { t: v, début: null }; dirty = true }   // ancien format (ou écriture de l'ancien code)
  const out = { v: 2, items }; if (dirty) LS.set(ACK, out); return out;
}
function writeAck(items) {
  const t = now(); for (const [k, e] of Object.entries(items)) if (e.t !== 0 && e.t < t - DAY) delete items[k];   // les reports échus depuis plus d'un jour n'ont plus d'effet
  LS.set(ACK, { v: 2, items }); armTimer(); recompute(true);
}
export function isAcked(key, since = null) {
  const e = readAck().items[key]; if (!e) return false;
  if (e.début != null && since != null && since > e.début + 1) return false;   // nouvelle occurrence
  return e.t === 0 || e.t > now();
}
function setAck(key, t, since) { const a = readAck(); a.items[key] = { t, début: since ?? null }; writeAck(a.items) }
let timer = null;
function armTimer() {   // un report qui s'achève fait réapparaître l'élément sans attendre un événement
  clearTimeout(timer); const t = now(), next = Math.min(...Object.values(readAck().items).filter(e => e.t > t).map(e => e.t), Infinity);
  if (next !== Infinity) timer = setTimeout(() => recompute(true), Math.min(2 ** 31 - 1, (next - t) * 1000 + 500));
}

/* ---------- données : tâches échouées (24 h) ---------- */
let failed = [], failedAt = 0, failedCount = null, loading = false, seqAcked = new Set(), ready = false;
/** Faux tant que la première liste des échecs n'est pas arrivée : avant, le compte serait partiel (pas de verdict ni de badge sur une liste incomplète). */
export const todoReady = () => ready || !navigator.onLine;
export async function refreshTodo() {
  if (loading || !state.status || !navigator.onLine) return; loading = true;   // hors ligne : aucune requête vouée à l'échec
  try {
    const rows = await api('/api/v1/tasks?status=failed&limit=100'); failed = Array.isArray(rows) ? rows : []; failedAt = Date.now(); failedCount = state.status?.tasks?.failed || 0; evTask.clear();
    if (!ready) { todoItems(); await Promise.allSettled([...evWait]) }   // premier affichage : attendre aussi l'état des tâches d'événements isolés
  } catch { } finally { loading = false; const first = !ready; ready = true; if (first) { recompute(true); return } }
  recompute();
}
const wname = id => state.status?.workers?.find(w => w.id === id)?.name || '';
const worker = id => state.status?.workers?.find(w => w.id === id);

/* ---------- composition ---------- */
const SEV = { err: 0, warn: 1, ver: 1.5, info: 2 };
function failedItems() {
  const t = now(), S = state.status; if (!S) return [];
  return failed.filter(x => x.status === 'failed' && t - (x.finished || x.updated || 0) < DAY).map(x => {
    const w = wname(x.lease_worker), tries = x.max_attempts ? `essai ${x.attempts}/${x.max_attempts}` : '';
    return { key: 'task:' + x.id, kind: 'task', sev: 'err', title: x.name || 'Tâche sans nom', since: x.finished || x.updated || null, time: x.finished || x.updated || null, glyph: 'failed', pst: 'p-fail', stw: 'w-fail', word: 'Échouée',
      meta: [w, tries].filter(Boolean).join(' · '), cause: x.reason || '', taskId: x.id, workerId: x.lease_worker || '', placement: x.placement || null };
  });
}
/* Cause lisible d'une machine hors ligne dont le moteur est en panne ou en cours d'installation : une phrase, pas la ligne brute du journal (elle reste dans la fiche). */
function engineCause(rs) {
  const short = String(rs.detail || '').split(/==|\s+\(/)[0].trim().slice(0, 48);
  if (rs.active) return 'Installation du moteur interrompue' + (short ? ' à « ' + short + ' »' : '');
  if (rs.k === 'err') return rs.label.charAt(0).toUpperCase() + rs.label.slice(1) + (rs.detail ? ' : ' + rs.detail : '');
  return '';
}
function machineItem(w, extra = {}) {
  const rs = runtimeState(w), noEngine = w.hw && w.hw.engine === false;
  return { key: 'worker_offline:' + w.id, kind: 'machine', sev: 'warn', title: w.name, since: w.last_seen || null, time: null, seen: w.last_seen || null, glyph: 'offline', pst: 'p-neutral', stw: '', word: 'Hors ligne',
    meta: noEngine ? 'Moteur absent' : '', cause: engineCause(rs), workerId: w.id, ...extra };
}
function alertItems() {
  const S = state.status, out = [], seen = new Set(); if (!S) return out;
  const push = it => { if (!seen.has(it.key)) { seen.add(it.key); out.push(it) } };
  const attn = (state.events || []).filter(e => e.attention && !e.acked && !seqAcked.has(e.seq));
  for (const a of state.alerts?.alerts || []) {
    const k = a.key || '', [kind, id] = [k.split(':')[0], k.slice(k.indexOf(':') + 1)];
    if (kind === 'failed') continue;   // remplacé par une entrée par tâche
    const w = worker(id), sev = a.severity === 'error' ? 'err' : a.severity === 'info' ? 'info' : 'warn', since = a.since || null;
    if (kind === 'worker_offline') { if (w && !w.online) push(machineItem(w)); continue }
    if (kind === 'gpu_unused' && w) { push({ key: k, kind: 'machine', sev, title: w.name, since, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: 'GPU inutilisé', meta: w.hw?.gpus?.[0]?.name || '', workerId: w.id }); continue }
    if (kind === 'disk' && w) { const f = w.live?.disk_free_gb; push({ key: k, kind: 'machine', sev, title: w.name, since, glyph: 'warn', pst: sev === 'err' ? 'p-fail' : 'p-warn', stw: sev === 'err' ? 'w-fail' : 'w-warn', word: 'Disque presque plein', meta: f != null ? `${num(f)} Go libres` : '', workerId: w.id }); continue }
    if (kind === 'ram' && w) { const f = w.live?.ram_avail_gb; push({ key: k, kind: 'machine', sev, title: w.name, since, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: 'Mémoire faible', meta: f != null ? `${num(f)} Go disponibles` : '', workerId: w.id }); continue }
    if (k === 'storage') { const st = S.storage, r = st?.quota_bytes ? Math.round(st.used_bytes / st.quota_bytes * 100) : null; push({ key: k, kind: 'link', sev, title: 'Stockage du coordinateur', since, glyph: 'warn', pst: sev === 'err' ? 'p-fail' : 'p-warn', stw: sev === 'err' ? 'w-fail' : 'w-warn', word: 'Presque plein', meta: r != null ? `${r} % utilisés` : '', href: '#/donnees', label: 'Voir le stockage' }); continue }
    if (k === 'blocked') { const b = S.blocked || [], n = b.length || a.count || 1; push({ key: k, kind: 'link', sev, title: plural(n, 'tâche bloquée', 'tâches bloquées'), since, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: 'Bloquée' + (n > 1 ? 's' : ''), meta: b[0]?.reason || '', href: '#/taches?g=follow', label: 'Voir les tâches' }); continue }
    if (k === 'publish') { push({ key: k, kind: 'link', sev, title: 'Publication des résultats', since, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: 'En erreur', meta: '', href: '#/donnees', label: 'Voir la publication' }); continue }
    if (kind === 'attention') {   // un élément par événement connu, sinon un élément groupé
      const evs = attn.filter(e => e.type === id), label = eventInfo({ type: id })[0];
      if (id === 'worker_offline') { for (const e of evs) { const x = worker(e.worker_id); if (x && !x.online) push(machineItem(x, { seqs: [e.seq] })) } continue }
      if (evs.length) { for (const e of evs) { const x = worker(e.worker_id), nm = x?.name || state.tasks?.find?.(t => t.id === e.task_id)?.name || '';
        push({ key: 'ev:' + e.seq, kind: 'event', sev, title: label, since: e.t || null, time: e.t || null, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: sev === 'err' ? 'Erreur' : 'À examiner', meta: nm, cause: '', seqs: [e.seq], href: '#/journaux', label: 'Voir le journal' }) } continue }
      if (a.count) push({ key: k, kind: 'event', sev, title: label, since, time: since, glyph: 'warn', pst: 'p-warn', stw: 'w-warn', word: 'À examiner', meta: a.count > 1 ? plural(a.count, 'événement') : '', evType: id, href: '#/journaux', label: 'Voir le journal' });
    }
  }
  return out;
}
function versionItems() {
  return (state.status?.versions || []).filter(v => v.status === 'canary' || v.status === 'pending').map(v => ({ key: 'version:' + v.id, kind: 'version', sev: 'ver', title: v.id.slice(0, 8), since: v.created || null, time: v.created || null,
    glyph: 'pending', pst: 'p-ac', stw: '', word: 'À approuver', meta: v.status === 'canary' ? 'En essai' : '', versionId: v.id }));
}
/* État actuel de la tâche d'un événement « tâche échouée » que la liste des échecs ne couvre pas : relancée ailleurs (autre écran, autre appareil), elle n'est plus à traiter ;
   supprimée, l'événement reste à classer. Relu à chaque rafraîchissement des échecs ; tant que la réponse n'est pas là, l'élément n'est pas affiché (pas de carte fantôme). */
const evTask = new Map(), evWait = new Set();
function taskOf(id) {
  if (evTask.has(id)) return evTask.get(id);
  evTask.set(id, null); if (!navigator.onLine) { evTask.delete(id); return null }
  const w = api('/api/v1/tasks?limit=1&id=' + encodeURIComponent(id))   // la liste filtrée répond [] pour une tâche supprimée (pas d'erreur 404 dans la console)
    .then(r => { if (!Array.isArray(r)) throw 0; const t = r[0]; evTask.set(id, t ? { status: t.status, name: t.name || '' } : { gone: true }); if (ready) recompute(true) })
    .catch(() => evTask.delete(id)).finally(() => evWait.delete(w));
  evWait.add(w);
  return null;
}
/* Aucun événement d'attention non acquitté ne reste invisible : un événement que ni une tâche échouée connue, ni une machine, ni une alerte n'a produit devient un élément à part entière. */
function orphanEvents(known) {
  const covered = new Set(), seqs = new Set(); for (const i of known) { if (i.taskId) covered.add(i.taskId); (i.seqs || []).forEach(x => seqs.add(x)); if (i.key.startsWith('ev:')) seqs.add(+i.key.slice(3)) }
  const out = [];
  for (const e of state.events || []) {
    if (!e.attention || e.acked || seqAcked.has(e.seq) || seqs.has(e.seq) || (e.task_id && covered.has(e.task_id) && e.type === 'task_failed')) continue;
    let tk = null; if (e.type === 'task_failed' && e.task_id) { tk = taskOf(e.task_id); if (!tk || (!tk.gone && tk.status !== 'failed')) continue }   // en attente de réponse, ou tâche repartie
    const x = worker(e.worker_id), nm = [tk?.name || state.tasks?.find?.(t => t.id === e.task_id)?.name || (tk?.gone ? 'Tâche supprimée' : ''), x?.name || ''].filter(Boolean).join(' · '), err = e.severity === 'error';
    out.push({ key: 'ev:' + e.seq, kind: 'event', sev: err ? 'err' : 'warn', title: eventInfo(e)[0], since: e.t || null, time: e.t || null, glyph: err ? 'failed' : 'warn', pst: err ? 'p-fail' : 'p-warn', stw: err ? 'w-fail' : 'w-warn', word: err ? 'Erreur' : 'À examiner', meta: nm, cause: '', seqs: [e.seq], href: '#/journaux', label: 'Voir le journal' });
  }
  return out;
}
export function todoItems() {
  if (!state.status) return [];
  const base = [...failedItems(), ...alertItems(), ...versionItems()];
  return [...base, ...orphanEvents(base)].filter(i => !isAcked(i.key, i.since))
    .sort((a, b) => SEV[a.sev] - SEV[b.sev] || (b.since || 0) - (a.since || 0));
}
export const todoCount = () => todoItems().length;

/* notification des abonnés quand la liste (clés, gravités) change */
let sig = null;
function recompute(force) {
  const s = todoItems().map(i => i.key + ':' + i.sev + ':' + i.meta + ':' + i.word).join('|');
  if (s !== sig || force) { sig = s; subs.forEach(f => { try { f() } catch (e) { console.error(e) } }) }
}
let dT = null;
subscribe(what => {
  if (!state.status) { failed = []; failedAt = 0; failedCount = null; seqAcked.clear(); evTask.clear(); ready = false; sig = null; return }
  if (['status', 'delta', 'refresh', 'alerts', 'events'].includes(what)) {
    const n = state.status.tasks?.failed || 0;
    if (what === 'refresh' || n !== failedCount || Date.now() - failedAt > 60000) { clearTimeout(dT); dT = setTimeout(refreshTodo, what === 'refresh' ? 0 : 400) }
    recompute();
  }
});

/* ---------- actions ---------- */
/** Acquitte côté serveur les événements d'attention non classés qui correspondent au filtre ; renvoie le nombre acquitté. */
async function ackServer(match, seqs = []) {
  const ids = new Set(seqs);
  if (match) { const rows = await api('/api/v1/events?attention=1&latest=1&limit=500'); for (const e of rows) if (match(e)) ids.add(e.seq) }
  if (!ids.size) return 0;
  await api('/api/v1/events/ack', { seqs: [...ids] });
  ids.forEach(s => seqAcked.add(s)); for (const e of state.events) if (ids.has(e.seq)) e.acked = 1;
  loadAlerts(); return ids.size;
}
const matcher = it => it.kind === 'task' ? e => e.type === 'task_failed' && e.task_id === it.taskId
  : it.kind === 'machine' && !it.seqs ? e => e.type === 'worker_offline' && e.worker_id === it.workerId
  : it.evType ? e => e.type === it.evType : null;
/** Classer : serveur pour un événement d'attention, puis local (la tâche échouée ou la machine reste visible côté serveur). Lève une erreur si le serveur refuse. */
export async function classer(it) {
  await ackServer(matcher(it), it.seqs || []);
  setAck(it.key, 0, it.since);
}
export function reporter(it, sec) { setAck(it.key, now() + sec, it.since) }
export async function classerTout(items = todoItems()) {
  const ids = new Set(), rows = await api('/api/v1/events?attention=1&latest=1&limit=500').catch(() => []);
  for (const it of items) { const m = matcher(it); (it.seqs || []).forEach(s => ids.add(s)); if (m) for (const e of rows) if (m(e)) ids.add(e.seq) }
  if (ids.size) { await api('/api/v1/events/ack', { seqs: [...ids] }); ids.forEach(s => seqAcked.add(s)); for (const e of state.events) if (ids.has(e.seq)) e.acked = 1; loadAlerts() }
  const a = readAck(); for (const it of items) a.items[it.key] = { t: 0, début: it.since ?? null }; writeAck(a.items);
}
/** Relancer : même appel que « Relancer sur… » du tiroir (control placement avec la politique actuelle) ; remet la même tâche en file. */
export async function retryTask(id, placement) {
  const base = '/api/v1/tasks/' + encodeURIComponent(id);
  const pol = placement || (await api(base)).placement || { workers: [], best: true };
  await api(base + '/control', { action: 'placement', value: pol });
  taskRetried(id);
}
/** À appeler après toute relance réussie d'une tâche échouée (accueil, fiche de tâche, « Relancer ailleurs ») : la carte disparaît et l'événement d'attention est classé côté serveur. */
export function taskRetried(id) {
  failed = failed.filter(x => x.id !== id); evTask.delete(id); const st = state.tasks?.find?.(t => t.id === id); if (st && st.status === 'failed') st.status = 'ready'; recompute(true);
  if (session.write) ackServer(e => e.type === 'task_failed' && e.task_id === id).catch(() => { });
}
armTimer();
