/* Machines : parc complet avec jauges en direct, tendance de charge de la session, actions et ajout d'un ordinateur. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, paint, toast, favs } from '../util.js';
import { machineCard, empty } from './shared.js';
import { spark } from '../charts.js';
import { pcState, PC_STATES } from '../labels.js';
import { menu } from '../ui.js';
import { addMachine, createTask, workerControl } from '../operator.js';
import { drawOverview, hwPanel } from './fleet.js';

const ui = { f: 'all' };
const AS = { task: 'activé · tous les utilisateurs, dès le démarrage de Windows', user: 'activé · ce compte Windows seulement', none: 'désactivé' };
export function autostartText(w) {
  const a = w.autostart || {}, want = w.autostart_want ? ` · en attente : ${w.autostart_want === 'on' ? 'activation' : 'désactivation'} (appliquée dès que le PC est en ligne)` : '';
  const m = AS[a.mode] || (a.mode === 'unsupported' ? 'non pris en charge ici (' + (a.detail || '') + ')' : a.mode === 'error' ? 'erreur : ' + (a.detail || 'inconnue') : 'inconnu (agent trop ancien : mettez à jour le paquet worker)');
  return m + want;
}
export function pcMenu(anchor, id) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return;
  const items = [{ label: 'Détails de la machine', icon: 'server', run: () => openMachine(id) }];
  if (session.write) items.push({ label: 'Créer une tâche pour ce PC', icon: 'plus', run: () => createTask(id).catch(e => toast(e.message, 'err')) }, { label: w.paused ? 'Reprendre' : 'Mettre en pause', icon: w.paused ? 'play' : 'pause', run: () => workerControl(w.paused ? 'pc-resume' : 'pc-pause', id) },
    { label: 'Limites…', icon: 'cog', run: () => workerControl('pc-limits', id) }, w.online && !w.stopping ? { label: 'Redémarrer le worker', icon: 'play', run: () => workerControl('pc-restart', id) } : null, ...(['task', 'user'].includes(w.autostart?.mode) ? [{ label: 'Désactiver le démarrage automatique', icon: 'cog', run: () => workerControl('pc-as-off', id) }] : ['none', 'error'].includes(w.autostart?.mode) ? [{ label: 'Activer le démarrage automatique', icon: 'cog', run: () => workerControl('pc-as-on', id) }] : []), w.autostart_want ? { label: 'Annuler la demande de démarrage auto', icon: 'cog', run: () => workerControl('pc-as-cancel', id) } : null, w.online && !w.stopping ? { label: 'Arrêter le worker', icon: 'stop', danger: true, run: () => workerControl('pc-stop', id) } : null, { label: 'Mettre à jour le worker', icon: 'refresh', run: () => agentUpdate(id) }, { label: 'Renommer…', icon: 'cog', run: () => workerControl('pc-rename', id) }, { label: w.canary ? 'Désactiver le mode canari' : 'Activer le mode canari', icon: 'bolt', run: () => workerControl(w.canary ? 'pc-canary-off' : 'pc-canary-on', id) }, { label: 'Révoquer', icon: 'trash', danger: true, run: () => workerControl('pc-revoke', id) });
  menu(anchor, items);
}
export async function openMachine(id) {
  const { drawer } = await import('../ui.js'), w = state.status.workers.find(x => x.id === id); if (!w) return;
  const hw = w.hw || {}, hist = state.history;
  const d = drawer({ title: w.name, sub: id, badges: `<span class="badge">${esc(PC_STATES[pcState(w)])}</span>`, body: String(h`${machineCard(w, { full: true })}<div class="card"><div class="card-h"><h3>Matériel détecté</h3></div><dl class="facts"><dt>Système</dt><dd>${hw.os || '—'} ${hw.arch || ''}</dd><dt>Processeur</dt><dd>${hw.cpu_model || '—'}</dd><dt>Cœurs</dt><dd>${hw.cores ?? '—'} logiques${hw.physical_cores ? ' · ' + hw.physical_cores + ' physiques' : ''}</dd><dt>Mémoire</dt><dd>${hw.ram_gb ?? '—'} Go</dd><dt>GPU</dt><dd>${(hw.gpus || []).map(g => g.name + ' (' + g.vram_gb + ' Go)').join(', ') || 'aucun'}</dd><dt>PyTorch</dt><dd>${hw.torch_version || (hw.torch === false ? 'absent' : '—')}${hw.cuda ? ' · CUDA' : ''}</dd><dt>Moteur</dt><dd>${hw.engine ? 'détecté' : 'absent : ' + (hw.engine_error || '')}</dd><dt>Disque libre</dt><dd>${hw.disk_free_gb ?? '—'} Go</dd></dl></div>
    <div class="card"><div class="card-h"><h3>Démarrage automatique</h3></div><p class="sub">${esc(autostartText(w))}</p></div>
    <div class="card"><div class="card-h"><h3>Limites locales</h3></div><pre class="json">${JSON.stringify(w.limits || {}, null, 2)}</pre></div><div class="card" data-hwh hidden></div>`) });
  const hw_el = d.el.querySelector('[data-hwh]'); if (hw_el) hwPanel(hw_el, id, 24);
}
const AU_STATE = { a_jour: ['À jour', 'ok'], en_attente: ['Mise à jour prévue', 'warn'], en_cours: ['Mise à jour en cours', 'warn'], redemarrage: ['Redémarrage…', 'warn'], abandon: ['Échec répété : voir Interventions', 'err'] };
export async function agentUpdate(id) {
  try { const r = await api('/api/v1/x/agent/update', { worker: id }); toast(r.message || 'Mise à jour demandée.', 'ok') } catch (e) { toast(e.message, 'err') }
}
async function drawAgent(el) {
  let A; try { A = await api('/api/v1/x/agent') } catch { el.hidden = true; return }
  el.hidden = false; const late = A.workers.filter(w => w.state !== 'a_jour');
  paint(el, h`<div class="card-h"><h3>Mises à jour du worker</h3><span class="sub">${A.latest.agent ? raw(h`dernier agent publié : <b>${A.latest.agent}</b> (version signée <span class="mono">${(A.latest.version || '').slice(0, 12)}</span>)`.s) : 'aucune version approuvée ne contient d’agent'}</span></div>
    <div class="row" style="gap:16px;flex-wrap:wrap;align-items:center"><label class="admin-only"><input type="checkbox" id="auauto" ${A.auto ? raw('checked') : ''}> Mise à jour automatique</label>
    <span class="sub">${late.length ? late.length + ' machine(s) à mettre à jour' : 'toutes les machines sont à jour'} · agent ≥ ${A.rules.command_min_agent} : directement ; plus ancien : via une tâche réservée · jamais pendant un calcul · ${A.rules.max_tries} essais max, retour arrière automatique</span></div>
    ${late.length ? h`<div class="tbl-wrap" style="margin-top:8px"><table class="t"><tbody>${late.map(w => h`<tr><td><div class="nm">${w.name}</div><div class="sub">agent ${w.agent || 'inconnu'} · ${w.online ? 'en ligne' : 'hors ligne'} · ${w.via === 'tache' ? 'par tâche' : 'par commande'}${w.tries?.n ? ' · essai ' + w.tries.n + '/' + A.rules.max_tries : ''}</div></td><td><span class="${AU_STATE[w.state]?.[1] || ''}">${AU_STATE[w.state]?.[0] || w.state}</span>${w.task ? h`<div class="sub"><a href="#/taches/${encodeURIComponent(w.task)}">voir la tâche</a></div>` : ''}</td><td style="text-align:right"><button class="btn sm admin-only" data-au="${w.id}">Mettre à jour maintenant</button></td></tr>`)}</tbody></table></div>` : ''}`.s);
  if (!session.write) el.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  const cb = el.querySelector('#auauto'); if (cb) cb.onchange = async () => { try { await api('/api/v1/x/agent/settings', { auto: cb.checked }); toast('Mise à jour automatique ' + (cb.checked ? 'activée' : 'désactivée') + '.', 'ok') } catch (e) { toast(e.message, 'err'); cb.checked = !cb.checked } };
  el.onclick = e => { const b = e.target.closest('[data-au]'); if (b) agentUpdate(b.dataset.au).then(() => drawAgent(el)) };
}
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="mf" role="group" aria-label="Filtre">${[['all', 'Toutes'], ['fav', 'Favoris'], ['on', 'En ligne'], ['busy', 'Occupées'], ['off', 'Hors ligne']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}</button>`).join('')}</div><span class="sp"></span><button class="btn pri admin-only" id="am">${icon('plus').s}Ajouter un ordinateur</button></div><section id="ov" class="card" hidden aria-label="Vue d’ensemble des machines"></section><div id="au" class="card" hidden></div><div id="tr" class="card" hidden></div><div class="fleet" id="fl"></div>`;
  const q = s => root.querySelector(s); if (!session.write) q('#am').hidden = true;
  function draw() {
    const S = state.status; if (!S) { q('#fl').innerHTML = '<div class="card sk" style="height:220px"></div>'.repeat(3); return }
    const fv = favs('machines'), W = S.workers.filter(w => ui.f === 'all' || (ui.f === 'fav' && fv.has(w.id)) || (ui.f === 'on' && w.online) || (ui.f === 'busy' && w.task) || (ui.f === 'off' && !w.online));
    W.sort((a, b) => fv.has(b.id) - fv.has(a.id));
    paint(q('#fl'), W.length ? W.map(w => machineCard(w, { full: true })).join('') : empty(S.workers.length ? 'Aucune machine pour ce filtre.' : 'Aucune machine enrôlée pour le moment.', 'server', session.write ? '<button class="btn pri" data-act="add">Ajouter un ordinateur</button>' : ''));
    const tr = q('#tr'), series = state.history.map(x => x.load); tr.hidden = series.length < 3;
    if (!tr.hidden) paint(tr, `<div class="card-h"><h3>Charge moyenne du parc</h3><span class="sub">depuis l’ouverture de cette page (${state.history.length} mesures)</span></div><div style="height:50px">${spark(series, { w: 600, h: 50 })}</div>`);
  }
  q('#mf').onclick = e => { const b = e.target.closest('button[data-f]'); if (!b) return; ui.f = b.dataset.f; q('#mf').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); draw() };
  q('#am').onclick = addMachine; root.addEventListener('click', e => { if (e.target.closest('[data-act=add]')) addMachine() });
  draw(); drawAgent(q('#au')); drawOverview(q('#ov'), openMachine); let lastAu = Date.now(), lastOv = Date.now();
  return { update(w) { if (['status', 'delta', 'refresh'].includes(w)) { draw(); if (Date.now() - lastAu > 15000) { lastAu = Date.now(); drawAgent(q('#au')) } if (w === 'refresh' || Date.now() - lastOv > 10000) { lastOv = Date.now(); drawOverview(q('#ov'), openMachine) } } }, destroy() { } };
}
