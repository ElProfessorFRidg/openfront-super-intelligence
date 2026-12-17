/* Taches : file filtrable + tiroir de detail (resume, metriques interactives, journal de la tache en direct, configuration) + actions. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, dur, copy, toast, paint, $, star, favs } from '../util.js';
import { STATUS, GROUPS, KINDS, ACTIVE, TERMINAL, eventInfo, sevFamily, deviceModeText } from '../labels.js';
import { drawer } from '../ui.js';
import { lineChart } from '../charts.js';
import { badge, progressBar, progressOf, empty, kindLabel, explainCard, explainTask, METRIC_FR, trendText, fmtMetric } from './shared.js';
import { createTask, placementDialog, taskControl } from '../operator.js';

let current = null;
function progressText(t) {
  const p = progressOf(t), x = explainTask(t), n = v => Number(v).toLocaleString('fr-FR');
  if (p.step == null) return 'Indisponible (pas encore de mesure)';
  const u = p.unit || (t.kind === 'ppo_train' ? 'mises à jour' : 'étapes'), hm = s => s < 90 ? Math.round(s) + ' s' : s < 5400 ? Math.round(s / 60) + ' min' : (s / 3600).toFixed(1) + ' h';
  return n(p.step) + (p.total ? ' sur ' + n(p.total) + ' ' + u + ' (' + Math.round(p.frac * 100) + ' %)' : ' ' + u + ' (pas de total fixé)') + (x.eta ? ' · fin estimée dans ~' + hm(x.eta) : '');
}
const ui = { group: 'follow', q: '', exp: '' };
function rowHtml(t, names) {
  const w = t.lease_worker ? names.get(t.lease_worker) || t.lease_worker : '';
  return h`<tr class="rw" data-act="task" data-id="${t.id}" tabindex="0" data-k="r-${t.id}"><td><div class="row" style="flex-wrap:nowrap;gap:2px">${star("tasks", t.id)}<div><div class="nm">${t.name || t.id}</div><div class="sub">${kindLabel(t.kind)} · ${t.experiment_id || '—'} · <span title="Mode de calcul">${deviceModeText(t)}</span>${t.device_used ? ' · sur ' + t.device_used : ''}${t.progress?.recent200_winrate != null ? ' · victoires ' + Math.round(t.progress.recent200_winrate * 100) + ' %' : ''}</div></div></div></td><td>${badge(t.status)}${t.reason ? h`<div class="sub" style="max-width:260px;overflow-wrap:anywhere">${t.reason.slice(0, 110)}</div>` : ''}</td><td>${w || raw('<span class="dim">—</span>')}</td><td>${progressBar(t)}${t.result?.summary ? h`<div class="sub">${String(t.result.summary).slice(0, 80)}</div>` : ''}</td><td class="sub" style="white-space:nowrap">${ago(t.updated || t.created)}</td></tr>`;
}
export function mount(root, params) {
  if (params.get('g') && GROUPS[params.get('g')]) ui.group = params.get('g');
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="grp" role="group" aria-label="Filtre d’état">${Object.entries(GROUPS).map(([k, [l]]) => `<button data-g="${k}" aria-pressed="${k === ui.group}">${l}</button>`).join('')}</div><input id="tq" type="search" placeholder="Rechercher une tâche, un type, une expérience…" style="max-width:340px" value="${esc(ui.q)}" aria-label="Rechercher"><span class="sp"></span><button class="btn" id="rf">${icon('refresh').s}Actualiser</button><button class="btn pri admin-only" id="nt">${icon('plus').s}Créer une tâche</button></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>État</th><th>Machine</th><th>Progression</th><th>Activité</th></tr></thead><tbody id="tb"></tbody></table></div><p class="sub" id="tn"></p>`;
  const q = s => root.querySelector(s); let rows = [], loading = false, again = false;
  if (!session.write) q('#nt').hidden = true;
  async function load() {
    if (loading) { again = true; return } loading = true;
    try { const p = new URLSearchParams(); const st = GROUPS[ui.group][1]; if (st) p.set('status', st); p.set('limit', '400'); rows = await api('/api/v1/tasks?' + p); state.tasks = rows; draw() } catch (e) { q('#tn').textContent = 'Chargement impossible : ' + e.message } finally { loading = false; if (again) { again = false; load() } }
  }
  function draw() {
    const names = new Map((state.status?.workers || []).map(w => [w.id, w.name])), needle = ui.q.toLowerCase(), fv = favs('tasks');
    const list = rows.filter(t => ui.group !== 'fav' || fv.has(t.id)).filter(t => !needle || (t.name + ' ' + t.id + ' ' + t.kind + ' ' + (t.experiment_id || '') + ' ' + (t.status || '')).toLowerCase().includes(needle));
    list.sort((a, b) => (fv.has(b.id) - fv.has(a.id)));            // favoris d'abord (tri stable)
    paint(q('#tb'), list.length ? list.map(t => rowHtml(t, names)).join('') : `<tr><td colspan="5">${empty(rows.length ? 'Aucune tâche ne correspond à la recherche.' : 'Aucune tâche pour ce filtre.', 'tasks')}</td></tr>`);
    q('#tn').textContent = `${list.length} tâche(s)${rows.length >= 400 ? ' (400 premières)' : ''}`;
  }
  q('#grp').onclick = e => { const b = e.target.closest('button[data-g]'); if (!b) return; ui.group = b.dataset.g; q('#grp').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); load() };
  q('#tq').oninput = e => { ui.q = e.target.value; draw() }; q('#rf').onclick = load; q('#nt').onclick = () => createTask().catch(e => toast(e.message, 'err'));
  root.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('tr.rw')) e.target.click() });
  load();
  let t = null; const soon = () => { clearTimeout(t); t = setTimeout(load, 700) };
  return { update(w) { if (['delta', 'refresh', 'events'].includes(w)) soon(); if (w === 'status') draw(); if (current && ['events', 'refresh', 'delta'].includes(w)) current.refresh() }, destroy() { clearTimeout(t) } };
}
export async function openTask(id) {
  if (current) current.close();
  const d = drawer({ title: id, sub: 'Chargement…', tabs: [['resume', 'Résumé'], ['metrics', 'Métriques'], ['logs', 'Journal'], ['config', 'Configuration']], body: '<div class="sk" style="height:120px"></div>' });
  let tab = 'resume', task = null, stop = false;
  d.onClose = () => { stop = true; if (current === d) current = null; if (location.hash.startsWith('#/taches/')) history.replaceState(null, '', '#/taches') };
  current = d;
  const facts = t => {
    const names = new Map((state.status?.workers || []).map(w => [w.id, w.name])), p = progressOf(t), pol = t.placement;
    const target = !pol?.workers?.length ? (pol?.best ? 'Meilleur PC libre' : 'Attribution automatique') : pol.workers.map(x => names.get(x) || x).join(' ou ');
    return h`<dl class="facts"><dt>Expérience</dt><dd>${t.experiment_id || '—'}</dd><dt>Type</dt><dd>${kindLabel(t.kind)}</dd><dt>Priorité</dt><dd>${t.priority}</dd><dt>PC actuel</dt><dd>${t.lease_worker ? names.get(t.lease_worker) || t.lease_worker : 'Aucun'}</dd><dt>Attribution</dt><dd>${target}</dd><dt>Mode de calcul</dt><dd>${deviceModeText(t)}</dd><dt>Périphérique effectif</dt><dd class="mono">${t.device_used || (ACTIVE.has(t.status) ? 'en attente du premier battement' : '—')}${t.resolved?.device ? ' · placé sur ' + t.resolved.device.toUpperCase() + (t.resolved.gpu_index != null ? ' ' + t.resolved.gpu_index : '') : ''}</dd><dt>Version du code</dt><dd class="mono">${t.resolved?.version || t.version || '—'}</dd>
      <dt>Checkpoint remonté</dt><dd class="mono">${t.checkpoint_sha || 'Aucun'}</dd><dt>Progression</dt><dd>${progressText(t)}</dd><dt>Créée</dt><dd>${ago(t.created)}</dd></dl>`;
  };
  const actions = t => {
    const A = (a, l, c = '', ic = '') => `<button class="btn ${c} admin-only" data-do="${a}">${ic}${l}</button>`;
    const out = [];
    if (TERMINAL.has(t.status) && t.status !== 'failed') out.push(A('copy', 'Relancer une copie', 'pri'));
    else out.push(A('place', ACTIVE.has(t.status) ? 'Déplacer…' : ['failed', 'held', 'suspended'].includes(t.status) ? 'Relancer sur…' : 'Attribuer…', 'pri'));
    if (!TERMINAL.has(t.status)) out.push(A('priority', 'Priorité'));
    if (!['leased', 'running', 'suspending', 'succeeded', 'cancelled'].includes(t.status)) out.push(A('version', 'Version du code…'));
    if (['leased', 'running', 'ready', 'waiting'].includes(t.status)) out.push(A('suspend', 'Suspendre'));
    if (!TERMINAL.has(t.status)) out.push(A('cancel', 'Annuler', 'dng'));
    out.push(`<button class="btn ghost" data-do="link">${icon('link').s}Copier le lien</button>`);
    return out.join('');
  };
  async function load() {
    try { task = await api('/api/v1/tasks/' + encodeURIComponent(id)) } catch (e) { d.body.innerHTML = `<p class="err">${esc(e.message)}</p>`; return }
    if (stop) return; d.setSub(`${kindLabel(task.kind)} · ${id}`); d.el.querySelector('h2').textContent = task.name || id; d.setBadges(badge(task.status).s + (task.reason ? '' : ''));
    d.footer.innerHTML = actions(task); if (!session.write) d.footer.querySelectorAll('.admin-only').forEach(b => b.hidden = true); show();
  }
  async function show() {
    if (!task) return;
    if (tab === 'resume') {
      const err = (task.events || []).find(e => e.data?.error);
      d.body.innerHTML = String(h`${task.description ? h`<p>${task.description}</p>` : ''}${task.reason ? h`<div class="alert al-warning"><b>Raison</b><div>${task.reason}</div></div>` : ''}<div class="card" style="padding:12px">${progressBar(task)}</div><div data-explain>${explainCard(task)}</div>${task.result?.summary ? h`<div class="card"><div class="card-h"><h3>Résultat</h3></div><p>${task.result.summary}</p></div>` : ''}${facts(task)}${err ? h`<div class="alert al-error"><b>Dernière erreur du worker</b><pre class="json">${err.data.error}</pre></div>` : ''}`);
      if (task.kind === 'ppo_train') api('/api/v1/tasks/' + encodeURIComponent(id) + '/metrics?n=600').then(rows => {
        if (stop || tab !== 'resume' || !rows?.length) return; const tr = {};
        for (const k of ['recent200_winrate', 'recent200_mean_return', 'recent200_progress', 'entropy', 'invalid_exec_frac', 'decisions_per_s']) { const v = rows.map(r => r[k]).filter(x => typeof x === 'number'); if (v.length > 1) tr[k] = trendText(k, v[0], v.at(-1)) }
        const el = d.body.querySelector('[data-explain]'); if (el) el.innerHTML = String(explainCard(task, tr));
      }).catch(() => { });
    } else if (tab === 'config') {
      const cfg = JSON.stringify({ mode_de_calcul: task.device_mode || null, paramètres: task.params, profil: task.env, matériel: task.req, dépendances: task.deps, initialisation: task.init_from, placement: task.placement }, null, 2);
      d.body.innerHTML = String(h`<div class="row" style="justify-content:space-between"><span class="mut">Configuration d’origine (lecture seule)</span><button class="btn sm" data-do="copycfg">${icon('copy')}Copier</button></div><pre class="json">${cfg}</pre>`); d.body.dataset.cfg = cfg;
    } else if (tab === 'logs') {
      const ev = (state.events.filter(e => e.task_id === id)).slice(-80); let all = task.events || [];
      const rows = (all.length ? all : ev).slice().sort((a, b) => b.seq - a.seq).slice(0, 120);
      d.body.innerHTML = rows.length ? String(h`<div class="tl">${rows.map(e => { const [l, ic, f] = eventInfo(e), fam = f || sevFamily(e); return h`<div class="e"><span class="ev-i ${fam}">${icon(ic)}</span><div style="min-width:0"><div class="nm" style="font-size:13.5px">${l}</div>${e.data?.error ? h`<pre class="json" style="margin-top:4px">${e.data.error}</pre>` : ''}${e.cause ? h`<div class="sub"><b>Cause probable :</b> ${e.cause}</div>` : ''}</div><span class="sub">${ago(e.t)}</span></div>` })}</div>`) : String(empty('Aucun événement pour cette tâche.', 'logs'));
    } else if (tab === 'metrics') {
      d.body.innerHTML = '<div class="sk" style="height:220px"></div>';
      let data = []; try { data = await api('/api/v1/tasks/' + encodeURIComponent(id) + '/metrics?n=600') } catch { }
      if (stop || tab !== 'metrics') return;
      const keys = [...new Set(data.flatMap(r => Object.keys(r).filter(k => typeof r[k] === 'number' && !['t', 'seq', 'update', 'step'].includes(k))))];
      if (!keys.length) { d.body.innerHTML = String(empty(ACTIVE.has(task.status) ? 'Les métriques apparaîtront dès les premières mises à jour.' : 'Aucune métrique remontée pour cette tâche.', 'pulse')); return }
      const pref = keys.find(k => /winrate|score|return|reward/i.test(k)) || keys[0];
      d.body.innerHTML = String(h`<div class="row"><label class="f" style="min-width:220px">Métrique<select id="mk">${keys.map(k => h`<option value="${k}" ${k === pref ? raw('selected') : ''}>${METRIC_FR[k]?.[0] || k}</option>`)}</select></label><span class="sub" id="ms"></span></div><div class="chart" id="ch"></div><p class="sub">Survolez la courbe pour lire la valeur exacte. Axe horizontal : étape d’entraînement.</p>`);
      const draw = () => { const k = d.body.querySelector('#mk').value, pts = data.map((r, i) => [r.update ?? r.step ?? i, r[k]]).filter(p => typeof p[1] === 'number'); const last = pts.at(-1); d.body.querySelector('#ms').textContent = last ? `dernier : ${fmtMetric(k, last[1])}${pts.length > 1 ? ' · ' + trendText(k, pts[0][1], last[1]) : ''} · ${pts.length} points${METRIC_FR[k]?.[1] ? ' — ' + METRIC_FR[k][1] : ''}` : ''; lineChart(d.body.querySelector('#ch'), pts, { yLabel: k, xLabel: 'étape' }) };
      d.body.querySelector('#mk').onchange = draw; draw();
    }
  }
  d.onTab(t => { tab = t; show() });
  d.footer.onclick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do;
    try { if (a === 'copy') await placementDialog(id, true); else if (a === 'place') await placementDialog(id, false); else if (['priority', 'suspend', 'cancel', 'version'].includes(a)) await taskControl(a, id); else if (a === 'link') copy(location.origin + '/#/taches/' + encodeURIComponent(id), 'Lien copié.') } catch (x) { toast(x.message, 'err') }
  };
  d.body.onclick = e => { const b = e.target.closest('[data-do=copycfg]'); if (b) copy(d.body.dataset.cfg || '', 'Configuration copiée.') };
  d.refresh = () => { if (!stop) load() };
  await load();
}
