/* Entraînements en direct : pour chaque tâche ppo_train en cours ou récente, avancement vers max_decisions, temps restant estimé (débit MESURÉ), machine et GPU,
   courbes des métriques au fil des mises à jour et historique matériel de la machine. Les autres tâches actives (diagnostic, évaluation) sont montrées en dessous : la vue n'est jamais une impasse.
   Données : /api/v1/x/training, /api/v1/x/training/<id>/series, /api/v1/x/machines/<id>/hw-history (ext_training.py), /api/v1/tasks?status=… Rien n'est estimé sans mesure. */
import { api, session, state } from '../api.js';
import { h, raw, esc, icon, num, ago, dur, paint, clearPaint, plural, toast } from '../util.js';
import { lineChart } from '../charts.js';
import { badge, empty, progressBar, progressOf, kindLabel, METRIC_FR, metricLabel } from './shared.js';
import { clock, stw, pst } from './tasks.js';
import { createTask } from '../operator.js';

const ui = { sel: '', f: 'all' };
/* [clé, couleur, légende] : le titre vient de METRIC_FR (un seul libellé par métrique) ; seule la mise en garde sur les victoires internes est gardée. */
const CHARTS = [
  ['decisions_per_s', 'var(--s1)', ''], ['pg_loss', 'var(--s2)', ''], ['v_loss', 'var(--s7)', ''], ['entropy', 'var(--s3)', ''], ['approx_kl', 'var(--s4)', ''], ['grad_norm', 'var(--s5)', ''],
  ['recent200_winrate', 'var(--s6)', 'Victoires sur les 200 dernières parties d’entraînement : ce n’est pas une mesure de force'],
];
const titleOf = k => k === 'recent200_winrate' ? 'Victoires internes' : metricLabel(k);
const pctTxt = v => v == null ? '' : (v * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' %';
const big = v => v == null ? '' : v >= 1e6 ? num(v / 1e6) + ' M' : v >= 1e4 ? num(v / 1e3) + ' k' : num(v);
const isActive = t => ['leased', 'running', 'suspending'].includes(t.status);

function machineLine(t) {
  const w = t.worker; if (!w) return t.status === 'succeeded' || t.status === 'failed' ? 'Machine libérée' : 'Aucune machine attribuée';
  const g = w.gpu, lv = w.live || {};
  return [w.name + (w.online ? '' : ' (hors ligne)'), g ? g.name + (g.vram_gb ? ' ' + num(g.vram_gb) + ' Go' : '') : 'sans GPU', lv.gpu_util != null ? 'GPU ' + Math.round(lv.gpu_util) + ' %' : ''].filter(Boolean).join(' · ');
}
function progress(t, compact) {
  if (t.frac == null) return raw(`<span class="sub">${t.total ? 'Avancement inconnu' : 'Pas de cible fixée'}</span>`);
  const done = t.total_kind === 'updates' ? t.update : t.env_steps;
  return h`<div class="trp"><div class="bar ${t.status === 'failed' ? 'err' : t.status === 'succeeded' ? 'ok' : ''}" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(t.frac * 100)}" aria-label="Avancement"><i style="width:${(t.frac * 100).toFixed(2)}%"></i></div>
    <span class="sub">${big(done)} / ${big(t.total)} ${t.total_kind === 'updates' ? 'mises à jour' : 'décisions'} · ${pctTxt(t.frac)}${!compact && t.eta_s != null ? ' · reste ' + dur(t.eta_s) : ''}</span></div>`;
}
function item(t) {
  return h`<button class="card tr-item" data-sel="${t.id}" aria-pressed="${t.id === ui.sel}" data-k="ti-${t.id}">
    <span class="row tk-nowrap"><span class="tk-t"><b>${t.name || 'Entraînement'}</b><span class="tk-s">${stw(t.status)} · ${machineLine(t)}</span></span></span>${progress(t, true)}
    <span class="sub">${isActive(t) ? (t.rate ? num(t.rate) + ' décisions/s' + (t.eta_s != null ? ' · reste ' + dur(t.eta_s) : '') : 'Débit pas encore mesuré') : t.finished ? 'Terminée ' + ago(t.finished) : 'Mise à jour ' + ago(t.updated)}${t.stale ? raw(' · <b class="warn">sans métrique depuis ' + esc(ago(t.last_metric_t).replace('il y a ', '')) + '</b>') : ''}</span>
  </button>`;
}
function other(t) {
  return h`<button class="card tr-item" data-act="task" data-id="${t.id}" data-k="ot-${t.id}"><span class="row tk-nowrap">${pst(t.status)}<span class="tk-t"><b>${t.name || 'Tâche'}</b><span class="tk-s">${stw(t.status)} · ${[kindLabel(t.kind), (state.status?.workers || []).find(w => w.id === t.lease_worker)?.name].filter(Boolean).join(' · ')}</span></span></span>${progressBar(t)}</button>`;
}
const kpi = (label, value, sub) => `<div class="tk-tr-k"><span class="l">${esc(label)}</span><span class="v">${esc(value)}</span>${sub ? `<span class="s">${esc(sub)}</span>` : ''}</div>`;
function header(t) {
  const L = t.last || {}, w = t.worker, env = Object.entries(t.env || {}).map(([k, v]) => k.replace('OFSI_', '') + '=' + v).join(' · ');
  return h`<div class="tk-tr-h"><h2>${t.name || 'Entraînement'}</h2>${badge(t.status)}<a class="btn sm" href="#/taches/${encodeURIComponent(t.id)}">${icon('tasks')}Ouvrir la tâche</a></div>
  ${t.reason && !isActive(t) ? h`<p class="tk-cause ${t.status === 'failed' ? 'fail' : ''}">${t.reason.slice(0, 400)}</p>` : ''}
  ${t.stale ? h`<p class="tk-cause">Aucune métrique reçue depuis ${ago(t.last_metric_t).replace('il y a ', '')}</p>` : ''}
  <div class="tk-tr-grid">${raw(kpi('Avancement', pctTxt(t.frac) || '0 %', t.total ? `${big(t.total_kind === 'updates' ? t.update : t.env_steps)} / ${big(t.total)} ${t.total_kind === 'updates' ? 'mises à jour' : 'décisions'}` : 'Aucune cible fixée')
    + kpi('Reste', t.eta_s != null ? dur(t.eta_s) : isActive(t) ? 'Mesure en cours' : '', t.eta_s != null ? 'au débit mesuré' : '')
    + kpi('Débit', t.rate ? num(t.rate) + ' /s' : '', t.rate ? t.rate_basis || '' : '')
    + kpi('Mise à jour', t.update != null ? num(t.update) : '', t.last_metric_t ? 'dernière ' + ago(t.last_metric_t) : '')
    + kpi('Victoires internes', L.recent200_winrate != null ? pctTxt(L.recent200_winrate) : '', 'indicateur d’entraînement, pas une mesure de force'))}</div>
  <div class="card tk-kv"><dl class="facts">${w ? h`<dt>Machine</dt><dd>${w.name} · ${w.online ? 'en ligne' : 'hors ligne'}</dd>` : ''}
    ${w?.gpu ? h`<dt>GPU</dt><dd>${w.gpu.name}${w.gpu.vram_gb ? ' · ' + num(w.gpu.vram_gb) + ' Go' : ''}${w.live?.gpu_util != null ? ' · ' + Math.round(w.live.gpu_util) + ' %' : ''}</dd>` : ''}
    ${t.experiment_id ? h`<dt>Tentatives</dt><dd>${t.attempts} sur ${t.max_attempts}</dd>` : ''}${t.started ? h`<dt>Démarrée</dt><dd>${clock(t.started)}${t.finished ? ' · terminée ' + clock(t.finished) : ''}</dd>` : ''}
    ${t.checkpoint_sha ? h`<dt>Point de reprise</dt><dd class="mono">${t.checkpoint_sha.slice(0, 12)}</dd>` : ''}${t.version ? h`<dt>Version du code</dt><dd class="mono">${String(t.version).slice(0, 12)}</dd>` : ''}${env ? h`<dt>Profil</dt><dd class="mono">${env}</dd>` : ''}</dl></div>`;
}

export function mount(root, params) {
  if (params?.get('t')) ui.sel = params.get('t');
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="tf" role="group" aria-label="Filtre">${[['all', 'Toutes'], ['active', 'En cours'], ['done', 'Terminées']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}</button>`).join('')}</div><span class="sp"></span><button class="btn ghost ic" id="trf" aria-label="Actualiser">${icon('refresh').s}</button></div>
    <div class="tr-list" id="tl"><div class="sk tk-sk"></div></div><div id="to"></div>
    <section class="card" id="td" hidden><div id="th"></div>
      <div class="tk-tr-sec"><h3>Métriques</h3><span class="sub" id="ts"></span></div><div class="grid g3 tr-charts" id="tc"></div>
      <div class="tk-tr-sec"><h3>Machine pendant l’entraînement</h3><span class="sub" id="hs"></span></div><div class="grid g3 tr-charts" id="hc"></div></section>`;
  const q = s => root.querySelector(s); let D = null, O = [], S = null, lastSeriesKey = '', loading = false, timer = null, sH = null, firstLoad = false;
  async function load() {
    if (loading) return; loading = true;
    try {
      D = await api('/api/v1/x/training?days=14&limit=40');
      try { const ids = new Set(D.tasks.map(t => t.id)); O = (await api('/api/v1/tasks?status=running,leased,suspending&limit=50')).filter(t => !ids.has(t.id)) } catch { O = [] }
    } catch (e) { loading = false; if (!firstLoad) paint(q('#tl'), h`<div class="empty">${icon('warn')}<div>Chargement impossible : ${e.message}</div><button class="btn" id="tretry">Réessayer</button></div>`); return }
    loading = false; firstLoad = true; drawList(); await loadDetail();
  }
  function visible() { return (D?.tasks || []).filter(t => ui.f === 'all' || (ui.f === 'active' ? isActive(t) : !isActive(t))) }
  function drawList() {
    const L = visible(), act = ui.f !== 'done' ? O : [];
    if (!D.tasks.length) {
      q('#td').hidden = true;
      paint(q('#tl'), act.length ? '' : String(h`<div class="empty">${icon('pulse')}<div>Aucun entraînement en cours</div><span class="row"><a class="btn" href="#/taches?g=all">Voir les tâches</a><button class="btn pri admin-only" id="tnew">${icon('plus')}Créer une tâche</button></span></div>`));
      if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
    } else {
      if (!ui.sel || !D.tasks.some(t => t.id === ui.sel)) ui.sel = (D.tasks.find(isActive) || D.tasks[0]).id;
      paint(q('#tl'), L.length ? L.map(item).join('') : String(empty('Aucune tâche pour ce filtre', 'pulse')));
    }
    paint(q('#to'), act.length ? h`<div class="tk-tr-sec"><h3>Autres tâches en cours</h3></div><div class="tr-list">${act.map(other)}</div>` : '');
  }
  async function loadDetail() {
    const t = D?.tasks.find(x => x.id === ui.sel); if (!t) { q('#td').hidden = true; return }
    q('#td').hidden = false; paint(q('#th'), header(t));
    const key = t.id + ':' + t.points + ':' + t.last_metric_t;
    if (key !== lastSeriesKey) {
      try { S = await api('/api/v1/x/training/' + encodeURIComponent(t.id) + '/series?points=500') } catch (e) { q('#tc').innerHTML = `<p class="err">${esc(e.message)}</p>`; return }
      lastSeriesKey = key; drawCharts();
    }
    if (t.worker) {
      try { const hrs = Math.min(48, Math.max(1, Math.ceil((Date.now() / 1000 - (t.started || Date.now() / 1000)) / 3600) + 1)); sH = { t, d: await api(`/api/v1/x/machines/${encodeURIComponent(t.worker.id)}/hw-history?hours=${hrs}`) } } catch { sH = null }
    } else sH = null;
    drawHw();
  }
  function drawCharts() {
    const box = q('#tc'); clearPaint(box);
    if (!S || !S.x.length) { box.innerHTML = String(empty('Pas encore de point mesuré', 'pulse')); q('#ts').textContent = ''; return }
    q('#ts').textContent = `${plural(S.x.length, 'mise à jour affichée', 'mises à jour affichées')}${S.replaced_by_resume ? ' · ' + plural(S.replaced_by_resume, 'rejouée après reprise', 'rejouées après reprise') : ''}${S.source === 'coordinateur' ? ' · pouls du coordinateur seulement' : ''}`;
    const have = CHARTS.filter(([k]) => S.series[k]?.some(v => v != null));
    box.innerHTML = have.map(([k, , hint]) => `<figure class="card tr-chart"><figcaption><b>${esc(titleOf(k))}</b>${hint ? `<span class="sub">${esc(hint)}</span>` : ''}</figcaption><div class="chart" data-ch="${k}"></div><span class="sub" data-last="${k}"></span></figure>`).join('')
      || String(empty('Ces métriques ne figurent pas dans les lignes reçues', 'pulse'));
    for (const [k, color] of have) {
      const pts = S.x.map((x, i) => [x, S.series[k][i]]).filter(p => typeof p[1] === 'number'), el = box.querySelector(`[data-ch="${k}"]`);
      lineChart(el, pts, { xLabel: 'mise à jour', yLabel: titleOf(k), color, height: 170 });
      const last = pts.at(-1); box.querySelector(`[data-last="${k}"]`).textContent = last ? `Dernier : ${k === 'recent200_winrate' ? pctTxt(last[1]) : Number(last[1]).toLocaleString('fr-FR', { maximumSignificantDigits: 4 })} (mise à jour ${num(last[0])})` : '';
    }
  }
  function drawHw() {
    const box = q('#hc'); clearPaint(box);
    if (!sH) { box.innerHTML = String(empty('Aucune machine attribuée', 'server')); q('#hs').textContent = ''; return }
    const t0 = sH.t.started || 0, P = sH.d.points.filter(p => p.t >= t0 - 60), m = p => (p.t - (t0 || P[0]?.t || 0)) / 60;
    q('#hs').textContent = P.length ? plural(P.length, 'échantillon') : '';
    if (!P.length) { box.innerHTML = String(empty('Aucun échantillon matériel enregistré pour cette machine', 'server')); return }
    const vt = sH.t.worker.gpu?.vram_gb, defs = [['GPU, utilisation (%)', 'var(--s1)', p => p.gpu_util?.[0]], ['GPU, VRAM utilisée (Go)', 'var(--s7)', p => vt != null && p.vram_free_gb?.[0] != null ? vt - p.vram_free_gb[0] : null], ['Processeur, charge sur 1 min', 'var(--s2)', p => p.load1]];
    box.innerHTML = defs.map((d, i) => `<figure class="card tr-chart"><figcaption><b>${esc(d[0])}</b></figcaption><div class="chart" data-hw="${i}"></div></figure>`).join('');
    defs.forEach((d, i) => lineChart(box.querySelector(`[data-hw="${i}"]`), P.map(p => [Math.round(m(p)), d[2](p)]).filter(x => typeof x[1] === 'number'), { xLabel: 'minutes depuis le début', yLabel: d[0], color: d[1], height: 150 }));
  }
  root.addEventListener('click', e => {
    if (e.target.closest('#tretry')) { load(); return }
    if (e.target.closest('#tnew')) { createTask('', { preset: 'ppo' }).catch(x => toast(x.message, 'err')); return }
    const b = e.target.closest('#tl [data-sel]'); if (!b) return; ui.sel = b.dataset.sel; lastSeriesKey = ''; history.replaceState(null, '', '#/entrainements?t=' + encodeURIComponent(ui.sel)); drawList(); loadDetail(); q('#td').scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  q('#tf').onclick = e => { const b = e.target.closest('button[data-f]'); if (!b) return; ui.f = b.dataset.f; q('#tf').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); drawList() };
  q('#trf').onclick = () => { lastSeriesKey = ''; load() };
  let rz = null; const onResize = () => { clearTimeout(rz); rz = setTimeout(() => { drawCharts(); drawHw() }, 250) }; addEventListener('resize', onResize);
  load(); timer = setInterval(() => { if (!document.hidden) load() }, 15000);
  let soon = null;
  return { update(w) { if (w === 'delta' || w === 'refresh') { clearTimeout(soon); soon = setTimeout(load, 1500) } }, destroy() { clearInterval(timer); clearTimeout(soon); removeEventListener('resize', onResize) } };
}
