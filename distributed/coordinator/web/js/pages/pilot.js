/* Pilotage automatique : mode (Arrêté, Propose seulement, Automatique), pause, observation, propositions, décisions enregistrées (annulables),
   pourquoi chaque machine est (in)active, reste à calculer, incidents, attributions récentes. Tout vient de /api/v1/pilot, /incidents et des événements « decision ». */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, ago, dur, toast, paint, plural, taskTitle } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty, kindLabel } from './shared.js';

const ST = { free: ['Libre', 'free', ''], busy: ['Occupée', 'busy', ''], partial: ['Partiellement libre', 'free', ''], paused: ['En pause', 'paused', 'w-warn'], stale: ['Télémétrie périmée', 'pending', 'w-warn'], offline: ['Hors ligne', 'offline', ''], quarantined: ['Quarantaine', 'failed', 'w-fail'], stopping: ['Arrêt demandé', 'paused', 'w-warn'] };
const KIND = { idle_with_backlog: 'Machine libre malgré du travail prêt', stale_telemetry: 'Télémétrie périmée', quarantine: 'Machine en quarantaine', stuck_ready: 'Tâche prête sans machine', retarget_version: 'Version révoquée à re-pointer', retry_transient: 'Panne transitoire à relancer', human_needed: 'Intervention humaine', failed: 'Échec', publish_backlog: 'File de publication', publish_quarantined: 'Publication mise en quarantaine', publish_conflict: 'Conflit de publication', private_store_errors: 'Stockage privé en erreur', release_pin: 'Épinglage levé (machine perdue)', steal_pin: 'Épinglage levé (vol de travail)', release_group: 'Paquet apparié délié (machine perdue)', group_stranded: 'Paquet apparié bloqué (machine perdue, déjà commencé)', placement_unsatisfiable: 'Tâche sans machine compatible', pinned_elsewhere: 'Tâche épinglée sur une machine occupée', idle_compatible: 'Machine libre, tâche compatible non prise', campaign_topup: 'Campagne continue : tâches ajoutées', campaign_invalid: 'Campagne continue invalide' };
const UNDOABLE = ['retarget_version', 'release_pin', 'steal_pin', 'release_group', 'campaign_topup'];
const MODE = { off: 'Arrêté', dry: 'Propose seulement', auto: 'Automatique' };
const UNIT = { games: 'parties', seconds: 'secondes', steps: 'étapes', updates: 'mises à jour', tasks: 'tâches' };
const INC = { 'repare verifie': ['Réparé', 'w-ac'], 'echec definitif': ['Échec définitif', 'w-fail'] };

export function mount(root) {
  root.innerHTML = `<div class="mo-w"><h2 class="mo-sec mo-first">Mode</h2><div class="card radios" id="pmodes" role="radiogroup" aria-label="Mode du pilotage"></div><select id="pmode" class="sr" tabindex="-1" aria-hidden="true"></select>
  <div class="tools mo-tools"><button class="btn admin-only" type="button" id="ppause"></button><button class="btn admin-only" type="button" id="ptick">${icon('search').s}Observer maintenant</button></div>
  <div class="kpis mo-kpis" id="pk"></div>
  <div class="mo-sech"><h2 class="mo-sec">Propositions</h2><span class="mo-n" id="pn"></span></div><div class="card cr-list" id="pp"></div>
  <h2 class="mo-sec">Décisions enregistrées</h2><div class="card" id="pdw"><div id="pd"></div></div>
  <h2 class="mo-sec">Pourquoi chaque machine est libre ou non</h2><table class="mo-tab card mo-ptab" aria-label="Machines"><tbody id="pw"></tbody></table>
  <h2 class="mo-sec">Reste à calculer</h2><div class="card" id="pe"></div>
  <h2 class="mo-sec">Incidents</h2><div class="card" id="pi"></div>
  <h2 class="mo-sec">Attributions récentes</h2><div class="card" id="pa"></div></div>`;
  const q = s => root.querySelector(s); let P = null, I = null, A = [], names = {};
  async function load() {
    try { [P, I, A] = await Promise.all([api('/api/v1/pilot'), api('/api/v1/incidents').catch(() => null), api('/api/v1/events?type=decision&latest=1&limit=12').catch(() => [])]) }
    catch (e) { q('#pk').innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    if (!Object.keys(names).length) api('/api/v1/tasks?limit=500').then(t => { for (const x of t) names[x.id] = taskTitle(x); draw() }).catch(() => { });
    draw();
  }
  const tn = id => names[id] || 'tâche', wn = id => (state.status?.workers || []).find(w => w.id === id)?.name || 'machine';
  function draw() {
    if (!P) return; const c = P.config, s = P.state, ws = s.workers, free = ws.filter(w => w.state === 'free' || w.state === 'partial').length, w = session.write;
    paint(q('#pmodes'), String(h`${Object.entries(MODE).map(([k, l]) => h`<button class="radio" type="button" role="radio" aria-checked="${k === c.mode}" data-mode="${k}" data-k="pm-${k}" ${w ? '' : raw('disabled')}><span class="r-dot"></span><span class="mr-t"><b>${l}</b></span></button>`)}`));
    paint(q('#pmode'), Object.entries(MODE).map(([k, l]) => `<option value="${k}" ${k === c.mode ? 'selected' : ''}>${esc(l)}</option>`).join('')); q('#pmode').value = c.mode; q('#pmode').disabled = !w;
    q('#ppause').innerHTML = (c.paused ? icon('play') : icon('pause')).s + (c.paused ? 'Reprendre' : 'Mettre en pause');
    paint(q('#pk'), String(h`<div class="kpi"><span class="l">Machines libres</span><span class="v ${free ? 'ok' : ''}">${free}<small> sur ${ws.length}</small></span></div>
      <div class="kpi"><span class="l">Tâches prêtes</span><span class="v">${s.ready}</span>${(s.stuck || []).length ? h`<span class="s">${plural(s.stuck.length, 'tâche')} sans machine depuis plus de 10 min</span>` : ''}</div>
      <div class="kpi"><span class="l">Budget</span><span class="v">${c.budget_per_h}<small> actions par heure</small></span></div>
      <div class="kpi"><span class="l">Publication</span><span class="v">${s.publish.pending || 0}<small> en attente${s.publish.quarantined ? ' · ' + s.publish.quarantined + ' à l’écart' : ''}</small></span></div>`));
    q('#pn').textContent = P.proposals.length || '';
    paint(q('#pp'), P.proposals.length ? String(h`${P.proposals.map(p => h`<div class="cr-row mo-prop"><span class="mo-pst warn">${glyph('warn')}</span><span class="mr-t"><b>${KIND[p.kind] || p.kind}</b><span>${p.reason}</span></span></div>`)}`) : String(empty('Rien à signaler', 'check')));
    const D = P.decisions; paint(q('#pd'), D.length ? String(h`${D.map(d => h`<div class="mo-line mo-dec"><span class="mo-dt"><b>${KIND[d.kind] || d.kind}</b><span class="sub">${d.reason}</span><span class="sub">${ago(d.t)} · <span class="stw ${d.undone ? '' : d.applied ? 'w-ac' : ''}">${glyph(d.undone ? 'offline' : d.applied ? 'done' : 'pending')}${d.undone ? 'Annulée' : d.applied ? 'Appliquée' : 'Proposée'}</span></span></span>${d.applied && !d.undone && UNDOABLE.includes(d.kind) ? h`<button class="btn sm admin-only" type="button" data-undo="${d.id}">Annuler</button>` : ''}</div>`)}`) : String(empty('Aucune décision enregistrée', 'logs')));
    paint(q('#pw'), ws.length ? String(h`${ws.map(x => { const [l, g, cl] = ST[x.state] || [x.state, 'pending', '']; return h`<tr><td><div class="mo-ml"><span class="mr-t"><b class="nm">${x.name}</b><span class="sub">${x.why}${x.last_seen_s != null && x.state !== 'free' ? ' · vue ' + ago(Date.now() / 1000 - x.last_seen_s) : ''}</span></span><span class="stw ${cl}">${glyph(g)}${l}</span></div></td></tr>` })}`) : `<tr><td>${empty('Aucune machine enrôlée', 'server')}</td></tr>`);
    const e = s.eta; paint(q('#pe'), e.items.length ? String(h`<dl class="facts mo-kv">${e.items.map(i => h`<dt>${kindLabel(i.kind)}</dt><dd>${Math.round(i.remaining)} ${UNIT[i.unit] || i.unit}${i.range_s ? h`<br><span class="sub">${i.range_s[0] === i.range_s[1] ? '≈ ' + dur(i.range_s[0]) : dur(i.range_s[0]) + ' à ' + dur(i.range_s[1])}</span>` : ''}</dd>`)}${e.total_range_s ? h`<dt>Total</dt><dd>${dur(e.total_range_s[0])} à ${dur(e.total_range_s[1])}</dd>` : ''}</dl>`) : String(empty('Plus rien à calculer', 'check')));
    const L = I?.incidents || []; paint(q('#pi'), L.length ? String(h`${L.slice(0, 12).map(i => { const [l, cl] = INC[i.state] || [i.state, 'w-warn']; return h`<div class="mo-line mo-inc"><span class="mo-dt"><b>${tn(i.task)}</b><span class="sub">${i.advice || ''}${i.retry_in_s ? ' · reprise dans ' + dur(i.retry_in_s) : ''}${i.human_needed ? ' · intervention humaine nécessaire' : ''}</span></span><span class="stw ${cl}">${l}</span></div>` })}<p class="sub mo-tot">${I.stats.repares_verifies} sur ${I.stats.total} réparés et vérifiés</p>`) : String(empty('Aucun incident', 'check')));
    paint(q('#pa'), A.length ? String(h`${A.map(x => h`<div class="mo-line"><span class="mo-dt"><b>${tn(x.task_id)} → ${(state.status?.workers || []).find(m => m.id === x.worker_id)?.name || wn(x.worker_id)}</b><span class="sub">${x.data.why || ''}${x.data.alternatives?.length ? ' · écartées : ' + x.data.alternatives.map(a => tn(a.task) + (a.why ? ' (' + a.why + ')' : '')).join(', ') : ''}</span></span><span class="sub">${ago(x.t)}</span></div>`)}`) : String(empty('Aucune attribution enregistrée', 'tasks')));
    if (!w) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  async function ctl(body) { try { await api('/api/v1/pilot/control', body); toast('Réglage enregistré.', 'ok'); load() } catch (e) { toast(e.message, 'err'); load() } }
  async function setMode(m) {
    if (!P || m === P.config.mode) return;
    if (m === 'auto' && !await confirmDialog({ title: 'Passer en automatique', text: `Le pilotage attribuera et relancera les tâches seul, dans la limite de ${P.config.budget_per_h} actions par heure. Les pauses et les contrôles locaux restent prioritaires.`, ok: 'Passer en automatique' })) { q('#pmode').value = P.config.mode; return }
    ctl({ mode: m });
  }
  root.addEventListener('change', e => { if (e.target.id === 'pmode') setMode(e.target.value) });
  root.addEventListener('click', async e => {
    const m = e.target.closest('[data-mode]');
    if (m) setMode(m.dataset.mode);
    else if (e.target.closest('#ppause')) ctl({ paused: !P.config.paused });
    else if (e.target.closest('#ptick')) { try { const r = await api('/api/v1/pilot/tick', {}); toast(`${plural(r.observations, 'observation')}, ${r.applied || 0} appliquée${(r.applied || 0) > 1 ? 's' : ''}.`, 'ok'); load() } catch (x) { toast(x.message, 'err') } }
    else { const u = e.target.closest('[data-undo]'); if (u) { try { await api(`/api/v1/pilot/decisions/${u.dataset.undo}/undo`, {}); toast('Décision annulée.', 'ok'); load() } catch (x) { toast(x.message, 'err') } } }
  });
  load(); let t = null; return { update(w) { if (['refresh'].includes(w)) { clearTimeout(t); t = setTimeout(load, 1200) } }, destroy() { clearTimeout(t) } };
}
