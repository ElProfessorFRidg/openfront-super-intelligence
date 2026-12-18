/* Expériences : une carte par expérience (avancement par état), fiche d'expérience en tiroir (tâches, priorité, pause / reprise, annulation en zone dangereuse).
   Les interventions à traiter vivent sur l'Accueil ; « Échecs définitifs » et « Bloquées » renvoient aux regroupements de Tâches.
   Données : /api/v1/x/experiments/overview (ext_training.py) et /api/v1/tasks?experiment=<id> ; écritures par operator.js (/api/v1/experiments/<id>/control). */
import { api, session, state, subscribe } from '../api.js';
import { h, raw, esc, icon, paint, toast, plural } from '../util.js';
import { STATUS } from '../labels.js';
import { drawer, closeAll } from '../ui.js';
import { empty } from './shared.js';
import { rowCard, prioWord, stw, pst } from './tasks.js';
import { experimentControl } from '../operator.js';

const CLS = { config: 'configuration', oom: 'mémoire', gpu: 'GPU', disk: 'disque', network: 'réseau', env: 'environnement', engine: 'moteur', version: 'version', timeout: 'délai d’attribution', data: 'données', diverge: 'divergence', crash: 'plantage', inconnue: 'cause inconnue' };
const ORDER = ['succeeded', 'running', 'leased', 'suspending', 'ready', 'waiting', 'held', 'suspended', 'blocked', 'failed', 'cancelled'];
const COLOR = { succeeded: 'var(--ok)', running: 'var(--info)', leased: 'var(--info)', suspending: 'var(--warn)', ready: 'var(--s5)', waiting: 'var(--warn)', held: 'var(--warn)', suspended: 'var(--warn)', blocked: 'var(--alert)', failed: 'var(--alert)', cancelled: 'var(--line-2)' };
const WORD = { succeeded: ['réussie', 'réussies'], failed: ['échouée', 'échouées'], cancelled: ['annulée', 'annulées'], blocked: ['bloquée', 'bloquées'], suspended: ['suspendue', 'suspendues'], running: ['en cours', 'en cours'], leased: ['au démarrage', 'au démarrage'], suspending: ['en suspension', 'en suspension'], ready: ['en file', 'en file'], waiting: ['en attente', 'en attente'], held: ['en pause', 'en pause'] };
const EXP = { active: ['En cours', 'running'], paused: ['En pause', 'paused'], cancelled: ['Annulée', 'offline'], completed: ['Terminée', 'done'], done: ['Terminée', 'done'] };
const countWord = (s, k) => `${k} ${(WORD[s] || [s, s])[k > 1 ? 1 : 0]}`;
const expState = s => { const [w, g] = EXP[s] || [(STATUS[s] || [s])[0], 'pending']; return { w, g } };
const pill = s => { const { g } = expState(s); return `<span class="tk-pst ${s === 'active' ? 'ac' : s === 'paused' ? 'warn' : ''}">${icon('pilot').s}</span>` };

function top(D) {
  const f = D.failures?.length || 0, b = (D.blocked?.length || 0) + (D.retrying?.length || 0), by = Object.entries(D.failures_by_class || {}).sort((a, c) => c[1] - a[1]);
  const link = (href, ic, cls, title, sub) => h`<a class="card tk-link" href="${href}"><span class="tk-pst ${cls}">${icon(ic)}</span><span class="mr-t"><b>${title}</b><span>${sub}</span></span>${icon('chev', 'chev')}</a>`;
  return h`${f ? link('#/taches?g=failed', 'warn', 'fail', plural(f, 'échec définitif', 'échecs définitifs'), by.map(([c, n]) => (CLS[c] || c) + (n > 1 ? ' ×' + n : '')).join(' · ')) : ''}${b ? link('#/taches?g=ready', 'queue', 'warn', plural(b, 'tâche bloquée ou en reprise', 'tâches bloquées ou en reprise'), 'Voir dans Tâches, En file') : ''}`;
}
function card(e) {
  const n = e.n || 0, parts = ORDER.filter(s => e.tasks?.[s]).map(s => [s, e.tasks[s]]);
  return h`<button class="card xp-card" data-xp="${e.id}" data-k="xp-${e.id}"><span class="xp-h">${raw(pill(e.status))}<span class="mr-t"><b>${e.title || 'Expérience'}</b><span>${expState(e.status).w} · priorité ${prioWord(e.priority).toLowerCase()}</span></span>${icon('chev', 'chev')}</span>
    ${n ? h`<span class="stack" role="img" aria-label="${parts.map(([s, k]) => countWord(s, k)).join(', ')}">${parts.map(([s, k]) => raw(`<i style="width:${(k / n * 100).toFixed(1)}%;background:${COLOR[s] || 'var(--line-2)'}"></i>`))}</span><span class="xp-line">${parts.map(([s, k]) => countWord(s, k)).join(' · ')}</span>` : h`<span class="xp-line">Aucune tâche</span>`}</button>`;
}

export function mount(root) {
  root.innerHTML = `<div id="xs" class="xp-list"></div><div class="tk-tr-sec"><h2>Expériences</h2><span class="sub" id="xn"></span><span class="sp"></span><button class="btn ghost ic" id="xr" aria-label="Actualiser">${icon('refresh').s}</button></div><div class="xp-list" id="xe"><div class="sk tk-sk"></div></div>`;
  const q = s => root.querySelector(s); let busy = false, ok = false;
  async function load() {
    if (busy) return; busy = true; let D;
    try { D = await api('/api/v1/x/experiments/overview') } catch (e) { busy = false; if (!ok) paint(q('#xe'), h`<div class="empty">${icon('warn')}<div>Chargement impossible : ${e.message}</div><button class="btn" id="xretry">Réessayer</button></div>`); return }
    busy = false; ok = true;
    paint(q('#xs'), top(D)); q('#xn').textContent = D.experiments.length ? String(D.experiments.length) : '';
    paint(q('#xe'), D.experiments.length ? D.experiments.slice(0, 60).map(card).join('') : empty('Aucune expérience', 'flask'));
  }
  root.addEventListener('click', e => { if (e.target.closest('#xretry')) { load(); return } const b = e.target.closest('[data-xp]'); if (b) openExperiment(b.dataset.xp) });
  q('#xr').onclick = load; load(); const iv = setInterval(() => { if (!document.hidden) load() }, 20000); let soon = null;
  return { update(w) { if (['events', 'refresh'].includes(w)) { clearTimeout(soon); soon = setTimeout(load, 1500) } }, destroy() { clearInterval(iv); clearTimeout(soon) } };
}

/* Fiche d'expérience : état, tâches liées, priorité ; pause / reprise en bouton principal, annulation en zone dangereuse. */
export async function openExperiment(id) {
  closeAll();
  const e0 = (state.status?.experiments || []).find(x => x.id === id);
  const d = drawer({ title: e0?.title || 'Expérience', sub: 'Expérience', body: '<div class="sk tk-sk"></div>' });
  d.footer.classList.add('tk-foot'); let stop = false, exp = null, tasks = [], rt = null;
  const unsub = subscribe(w => { if (w === 'status' && !stop) { clearTimeout(rt); rt = setTimeout(load, 900) } });
  d.onClose = () => { stop = true; unsub(); clearTimeout(rt) };
  async function load() {
    exp = (state.status?.experiments || []).find(x => x.id === id) || exp;
    try { tasks = await api('/api/v1/tasks?experiment=' + encodeURIComponent(id) + '&limit=200') } catch (e) { if (!tasks.length) { d.body.innerHTML = `<div class="empty">${icon('warn').s}<div>${esc(e.message)}</div></div>`; return } }
    if (stop) return;
    if (!exp) { const D = await api('/api/v1/x/experiments/overview').catch(() => null); exp = D?.experiments.find(x => x.id === id) || { id, title: 'Expérience', status: 'active', priority: 0 } }
    const s = exp.status, { w } = expState(s), open = tasks.some(t => !['failed', 'succeeded', 'cancelled'].includes(t.status)), by = {}; tasks.forEach(t => by[t.status] = (by[t.status] || 0) + 1);
    d.el.querySelector('h2').textContent = exp.title || 'Expérience';
    paint(d.body, h`<section class="card tk-state"><div class="tk-state-h"><span class="tk-pst big ${s === 'active' ? 'ac' : s === 'paused' ? 'warn' : ''}">${icon('pilot')}</span><span class="tk-state-w">${w}</span><span class="tk-state-m mono">priorité ${prioWord(exp.priority).toLowerCase()}</span></div>
      ${exp.hypothesis ? h`<p class="tk-cause">${exp.hypothesis}</p>` : ''}${tasks.length ? h`<p class="xp-line">${raw(ORDER.filter(k => by[k]).map(k => esc(countWord(k, by[k]))).join(' · '))}</p>` : ''}</section>
      <p class="sr-g">Tâches de l’expérience</p>${tasks.length ? h`<div class="card tk-list">${tasks.map(rowCard)}</div>` : empty('Aucune tâche', 'tasks')}
      <div class="card xp-prio"><span class="mut">Priorité</span><span class="row"><b>${prioWord(exp.priority)}${Number(exp.priority) ? ' · ' + exp.priority : ''}</b><button class="btn sm admin-only" data-do="priority">Changer</button></span></div>
      ${s !== 'cancelled' && open ? h`<section class="tk-zone admin-only"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list"><button class="cr-row dng" data-do="cancel"><span class="cr-i">${icon('stop')}</span><span>Annuler ${exp.title || 'l’expérience'}</span></button></div></section>` : ''}`);
    d.footer.innerHTML = s === 'paused' ? `<button class="btn pri admin-only" data-do="resume">${icon('play').s}Reprendre l’expérience</button>` : s === 'active' ? `<button class="btn pri admin-only" data-do="pause">${icon('pause').s}Mettre en pause l’expérience</button>` : '';
    if (!session.write) d.el.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  const act = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; b.disabled = true;
    try { await experimentControl(b.dataset.do, id); await load() } catch (x) { toast(x.message, 'err') } finally { b.disabled = false }
  };
  d.body.onclick = act; d.footer.onclick = act;
  await load();
}
