/* Machines : parc complet avec jauges en direct, tendance de charge de la session, actions et ajout d'un ordinateur. */
import { state, session } from '../api.js';
import { h, raw, esc, icon, paint, toast, favs } from '../util.js';
import { machineCard, empty } from './shared.js';
import { spark } from '../charts.js';
import { pcState, PC_STATES } from '../labels.js';
import { menu } from '../ui.js';
import { addMachine, createTask, workerControl } from '../operator.js';

const ui = { f: 'all' };
export function pcMenu(anchor, id) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return;
  const items = [{ label: 'Détails de la machine', icon: 'server', run: () => openMachine(id) }];
  if (session.write) items.push({ label: 'Créer une tâche pour ce PC', icon: 'plus', run: () => createTask(id).catch(e => toast(e.message, 'err')) }, { label: w.paused ? 'Reprendre' : 'Mettre en pause', icon: w.paused ? 'play' : 'pause', run: () => workerControl(w.paused ? 'pc-resume' : 'pc-pause', id) },
    { label: 'Limites…', icon: 'cog', run: () => workerControl('pc-limits', id) }, w.online && !w.stopping ? { label: 'Arrêter le worker', icon: 'stop', danger: true, run: () => workerControl('pc-stop', id) } : null, { label: 'Révoquer', icon: 'trash', danger: true, run: () => workerControl('pc-revoke', id) });
  menu(anchor, items);
}
export async function openMachine(id) {
  const { drawer } = await import('../ui.js'), w = state.status.workers.find(x => x.id === id); if (!w) return;
  const hw = w.hw || {}, hist = state.history;
  const d = drawer({ title: w.name, sub: id, badges: `<span class="badge">${esc(PC_STATES[pcState(w)])}</span>`, body: String(h`${machineCard(w, { full: true })}<div class="card"><div class="card-h"><h3>Matériel détecté</h3></div><dl class="facts"><dt>Système</dt><dd>${hw.os || '—'} ${hw.arch || ''}</dd><dt>Processeur</dt><dd>${hw.cpu_model || '—'}</dd><dt>Cœurs</dt><dd>${hw.cores ?? '—'} logiques${hw.physical_cores ? ' · ' + hw.physical_cores + ' physiques' : ''}</dd><dt>Mémoire</dt><dd>${hw.ram_gb ?? '—'} Go</dd><dt>GPU</dt><dd>${(hw.gpus || []).map(g => g.name + ' (' + g.vram_gb + ' Go)').join(', ') || 'aucun'}</dd><dt>PyTorch</dt><dd>${hw.torch_version || (hw.torch === false ? 'absent' : '—')}${hw.cuda ? ' · CUDA' : ''}</dd><dt>Moteur</dt><dd>${hw.engine ? 'détecté' : 'absent : ' + (hw.engine_error || '')}</dd><dt>Disque libre</dt><dd>${hw.disk_free_gb ?? '—'} Go</dd></dl></div>
    <div class="card"><div class="card-h"><h3>Limites locales</h3></div><pre class="json">${JSON.stringify(w.limits || {}, null, 2)}</pre></div>`) });
}
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="mf" role="group" aria-label="Filtre">${[['all', 'Toutes'], ['fav', 'Favoris'], ['on', 'En ligne'], ['busy', 'Occupées'], ['off', 'Hors ligne']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}</button>`).join('')}</div><span class="sp"></span><button class="btn pri admin-only" id="am">${icon('plus').s}Ajouter un ordinateur</button></div><div id="tr" class="card" hidden></div><div class="fleet" id="fl"></div>`;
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
  draw(); return { update(w) { if (['status', 'delta', 'refresh'].includes(w)) draw() }, destroy() { } };
}
