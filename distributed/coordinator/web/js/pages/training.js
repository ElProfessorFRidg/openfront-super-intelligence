/* Entraînements en direct : pour chaque tâche ppo_train en cours ou récente, progression vers max_decisions, temps restant estimé (débit MESURÉ), machine et GPU,
   courbes des métriques au fil des updates (décisions/s, pertes, entropie, KL, norme du gradient, victoires internes) et historique GPU de la machine.
   Données : /api/v1/x/training, /api/v1/x/training/<id>/series, /api/v1/x/machines/<id>/hw-history (ext_training.py). Rien n'est estimé sans mesure. */
import { api } from '../api.js';
import { h, raw, esc, icon, num, ago, dur, paint, clearPaint } from '../util.js';
import { lineChart } from '../charts.js';
import { badge, empty } from './shared.js';

const ui = { sel: '', f: 'all' };
const CHARTS = [
  ['decisions_per_s', 'Débit (décisions/s)', 'var(--acc)', 'Décisions de jeu traitées par seconde pendant l’update (collecte + apprentissage).'],
  ['pg_loss', 'Perte de politique (pg_loss)', 'var(--info)', ''],
  ['v_loss', 'Perte de valeur (v_loss)', 'var(--vio)', ''],
  ['entropy', 'Entropie de la politique', 'var(--warn)', 'Baisse = politique plus déterministe.'],
  ['approx_kl', 'KL approximée (ancienne → nouvelle)', 'var(--err)', 'Ampleur du changement de politique à chaque update.'],
  ['grad_norm', 'Norme du gradient (avant écrêtage)', 'var(--fg2)', ''],
  ['recent200_winrate', 'Victoires internes — indicateur d’entraînement', 'var(--ok)', 'Part de victoires sur les 200 dernières parties D’ENTRAÎNEMENT (adversaires et cartes du curriculum). Ce n’est pas une mesure de force.'],
];
const pctTxt = v => v == null ? '—' : (v * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' %';
const big = v => v == null ? '—' : v >= 1e6 ? num(v / 1e6) + ' M' : v >= 1e4 ? num(v / 1e3) + ' k' : num(v);
const isActive = t => ['leased', 'running', 'suspending'].includes(t.status);

function machineLine(t) {
  const w = t.worker; if (!w) return t.status === 'succeeded' || t.status === 'failed' ? 'Terminée — machine libérée' : 'Aucune machine attribuée';
  const g = w.gpu, lv = w.live || {};
  return `${w.name}${w.online ? '' : ' (hors ligne)'} · ${g ? g.name + (g.vram_gb ? ' ' + num(g.vram_gb) + ' Go' : '') : 'sans GPU'}${lv.gpu_util != null ? ' · GPU ' + Math.round(lv.gpu_util) + ' %' : ''}${lv.vram_free_gb != null && g?.vram_gb ? ' · VRAM ' + num(g.vram_gb - lv.vram_free_gb) + '/' + num(g.vram_gb) + ' Go' : ''}`;
}
function progress(t, compact) {
  if (t.frac == null) return raw(`<span class="dim">${t.total ? 'Avancement inconnu' : 'Pas de cible (max_decisions) dans les paramètres'}</span>`);
  const done = t.total_kind === 'updates' ? t.update : t.env_steps;
  return h`<div class="trp"><div class="bar ${t.status === 'failed' ? 'err' : t.status === 'succeeded' ? 'ok' : ''}" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(t.frac * 100)}" aria-label="Avancement"><i style="width:${(t.frac * 100).toFixed(2)}%"></i></div>
    <span class="sub">${big(done)} / ${big(t.total)} ${t.total_kind === 'updates' ? 'updates' : 'décisions'} · ${pctTxt(t.frac)}${!compact && t.eta_s != null ? ' · reste ≈ ' + dur(t.eta_s) : ''}</span></div>`;
}
function item(t) {
  return h`<button class="card tr-item" data-sel="${t.id}" aria-pressed="${t.id === ui.sel}" data-k="ti-${t.id}">
    <span class="row" style="justify-content:space-between;flex-wrap:nowrap;gap:8px"><span class="nm" style="overflow-wrap:anywhere;text-align:left">${t.name || t.id}</span>${badge(t.status)}</span>
    <span class="sub" style="text-align:left">${machineLine(t)}</span>${progress(t, true)}
    <span class="sub" style="text-align:left">${isActive(t) ? (t.rate ? num(t.rate) + ' décisions/s · reste ≈ ' + (t.eta_s != null ? dur(t.eta_s) : '—') : 'débit pas encore mesuré') : t.finished ? 'terminée ' + ago(t.finished) : 'mise à jour ' + ago(t.updated)}${t.stale ? raw(' · <b class="warn">aucune métrique depuis ' + esc(ago(t.last_metric_t).replace('il y a ', '')) + '</b>') : ''}</span>
  </button>`;
}
function kpi(label, value, sub, tone = '') { return `<div class="card kpi"><span class="l">${esc(label)}</span><span class="v ${tone}" style="font-size:22px">${esc(value)}</span><span class="s">${esc(sub)}</span></div>` }
function header(t, note) {
  const L = t.last || {}, w = t.worker, env = Object.entries(t.env || {}).map(([k, v]) => k.replace('OFSI_', '') + '=' + v).join(' · ') || 'défaut';
  return h`<div class="card-h"><h2 style="overflow-wrap:anywhere">${t.name || t.id}</h2>${badge(t.status)}<span class="sp"></span><a class="btn sm" href="#/taches/${encodeURIComponent(t.id)}">${icon('tasks')}Détail de la tâche</a></div>
  ${t.reason && !isActive(t) ? h`<div class="alert al-${t.status === 'failed' ? 'error' : 'warning'}"><b>${t.error_class ? 'Échec · classe ' + t.error_class : 'Raison'}</b><div style="overflow-wrap:anywhere">${t.reason.slice(0, 400)}</div></div>` : ''}
  ${t.stale ? h`<div class="alert al-warning"><b>Aucune métrique reçue depuis ${ago(t.last_metric_t).replace('il y a ', '')}</b><div>La tâche est marquée en cours mais le worker n’envoie plus de mises à jour (calcul long, machine en veille ou bail sur le point d’expirer).</div></div>` : ''}
  <div class="grid g5 kpis" style="margin:10px 0">${raw(kpi('Avancement', pctTxt(t.frac), t.total ? `${big(t.total_kind === 'updates' ? t.update : t.env_steps)} / ${big(t.total)} ${t.total_kind === 'updates' ? 'updates' : 'décisions'}` : 'aucune cible max_decisions')
    + kpi('Temps restant estimé', t.eta_s != null ? dur(t.eta_s) : '—', t.eta_s != null ? 'au débit mesuré, sans pauses' : isActive(t) ? 'débit pas encore mesuré' : 'tâche non active')
    + kpi('Débit mesuré', t.rate ? num(t.rate) + ' /s' : '—', t.rate_basis || '')
    + kpi('Update', t.update != null ? num(t.update) : '—', t.points + ' point(s) de métriques' + (t.last_metric_t ? ' · dernier ' + ago(t.last_metric_t) : ''))
    + kpi('Victoires internes', L.recent200_winrate != null ? pctTxt(L.recent200_winrate) : '—', 'indicateur d’entraînement, pas une mesure de force', ''))}</div>
  <dl class="facts"><dt>Machine</dt><dd>${w ? raw(`<a href="#/machines">${esc(w.name)}</a> <span class="badge ${w.online ? 'ok' : ''}">${w.online ? 'en ligne' : 'hors ligne'}</span>`) : 'aucune'}</dd>
    <dt>GPU</dt><dd>${w?.gpu ? `${w.gpu.name}${w.gpu.vram_gb ? ' · ' + num(w.gpu.vram_gb) + ' Go' : ''}${w.live?.gpu_util != null ? ' · utilisation ' + Math.round(w.live.gpu_util) + ' %' : ''}${w.live?.vram_free_gb != null ? ' · VRAM libre ' + num(w.live.vram_free_gb) + ' Go' : ''}` : (w ? 'aucun GPU détecté' : '—')}</dd>
    <dt>Périphérique demandé</dt><dd>${{ cuda: 'GPU CUDA obligatoire', cpu: 'CPU', auto: 'automatique', prefer: 'GPU préféré' }[t.device] || t.device}${t.used_gpu != null ? (t.used_gpu ? ' · GPU utilisé' : ' · exécutée sans GPU') : ''}</dd>
    <dt>Profil</dt><dd class="mono">${env}</dd><dt>Expérience</dt><dd>${t.experiment_id || '—'}</dd><dt>Version du code</dt><dd class="mono">${t.version || '—'}</dd>
    <dt>Tentatives</dt><dd>${t.attempts} / ${t.max_attempts}</dd><dt>Checkpoint remonté</dt><dd class="mono">${t.checkpoint_sha ? t.checkpoint_sha.slice(0, 16) + '…' : 'aucun'}</dd>
    <dt>Démarrée</dt><dd>${t.started ? ago(t.started) : '—'}${t.finished ? ' · terminée ' + ago(t.finished) : ''}</dd></dl>
  <p class="sub" style="margin-top:8px">${icon('info')} ${note}</p>`;
}

export function mount(root, params) {
  if (params?.get('t')) ui.sel = params.get('t');
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="tf" role="group" aria-label="Filtre">${[['all', 'Toutes'], ['active', 'En cours'], ['done', 'Terminées']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}</button>`).join('')}</div><span class="sp"></span><span class="sub" id="tu" aria-live="polite"></span><button class="btn" id="trf">${icon('refresh').s}Actualiser</button></div>
    <div class="tr-list" id="tl"><div class="card sk" style="height:110px"></div></div>
    <section class="card" id="td" hidden><div id="th"></div>
      <div class="card-h" style="margin-top:14px"><h3>Métriques au fil des updates</h3><span class="sub" id="ts"></span></div><div class="grid g3 tr-charts" id="tc"></div>
      <div class="card-h" style="margin-top:14px"><h3>Machine pendant l’entraînement</h3><span class="sub" id="hs"></span></div><div class="grid g3 tr-charts" id="hc"></div></section>`;
  const q = s => root.querySelector(s); let D = null, S = null, lastSeriesKey = '', loading = false, timer = null, sH = null;
  async function load() {
    if (loading) return; loading = true;
    try { D = await api('/api/v1/x/training?days=14&limit=40'); q('#tu').textContent = 'actualisé à ' + new Date().toLocaleTimeString('fr-FR') } catch (e) { q('#tl').innerHTML = `<p class="err">${esc(e.message)}</p>`; loading = false; return }
    loading = false; drawList(); await loadDetail();
  }
  function visible() { return (D?.tasks || []).filter(t => ui.f === 'all' || (ui.f === 'active' ? isActive(t) : !isActive(t))) }
  function drawList() {
    const L = visible();
    if (!D.tasks.length) { paint(q('#tl'), empty('Aucun entraînement PPO en cours ni dans les 14 derniers jours.', 'pulse')); q('#td').hidden = true; return }
    if (!ui.sel || !D.tasks.some(t => t.id === ui.sel)) ui.sel = (D.tasks.find(isActive) || D.tasks[0]).id;
    paint(q('#tl'), L.length ? L.map(item).join('') : String(empty('Aucune tâche pour ce filtre.', 'pulse')));
  }
  async function loadDetail() {
    const t = D?.tasks.find(x => x.id === ui.sel); if (!t) { q('#td').hidden = true; return }
    q('#td').hidden = false; paint(q('#th'), header(t, D.winrate_note));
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
    if (!S || !S.x.length) { box.innerHTML = String(empty('Aucune métrique remontée pour le moment : les courbes apparaissent après les premières updates.', 'pulse')); q('#ts').textContent = ''; return }
    q('#ts').textContent = `${S.x.length} updates affichées sur ${S.n_rows} lignes${S.replaced_by_resume ? ' · ' + S.replaced_by_resume + ' update(s) rejouée(s) après reprise (dernière valeur conservée)' : ''}${S.source === 'coordinateur' ? ' · seulement le pouls du coordinateur (pas de métriques d’entraînement)' : ''}`;
    const have = CHARTS.filter(([k]) => S.series[k]?.some(v => v != null));
    box.innerHTML = have.map(([k, title, , hint]) => `<figure class="card tr-chart"><figcaption><b>${esc(title)}</b>${hint ? `<span class="sub">${esc(hint)}</span>` : ''}</figcaption><div class="chart" data-ch="${k}"></div><span class="sub" data-last="${k}"></span></figure>`).join('')
      || String(empty('Ces métriques ne figurent pas dans les lignes reçues.', 'pulse'));
    for (const [k, title, color] of have) {
      const pts = S.x.map((x, i) => [x, S.series[k][i]]).filter(p => typeof p[1] === 'number'), el = box.querySelector(`[data-ch="${k}"]`);
      lineChart(el, pts, { xLabel: 'update', yLabel: title, color, height: 170 });
      const last = pts.at(-1); box.querySelector(`[data-last="${k}"]`).textContent = last ? `dernier (update ${num(last[0])}) : ${k === 'recent200_winrate' ? pctTxt(last[1]) : last[1].toPrecision(4)}` : '';
    }
  }
  function drawHw() {
    const box = q('#hc'); clearPaint(box);
    if (!sH) { box.innerHTML = String(empty('Pas de machine attribuée : historique matériel non affiché.', 'server')); q('#hs').textContent = ''; return }
    const t0 = sH.t.started || 0, P = sH.d.points.filter(p => p.t >= t0 - 60), m = p => (p.t - (t0 || P[0]?.t || 0)) / 60;
    q('#hs').textContent = P.length ? `${P.length} échantillon(s) pris par le coordinateur (1 par ${sH.d.sample_s} s au plus, conservés ${sH.d.keep_h} h)` : '';
    if (!P.length) { box.innerHTML = String(empty('Aucun échantillon matériel encore enregistré pour cette machine (nouveauté de cette version du coordinateur).', 'server')); return }
    const vt = sH.t.worker.gpu?.vram_gb, defs = [['GPU · utilisation (%)', 'var(--acc)', p => p.gpu_util?.[0]], ['GPU · VRAM utilisée (Go)', 'var(--vio)', p => vt != null && p.vram_free_gb?.[0] != null ? vt - p.vram_free_gb[0] : null], ['Processeur · charge (1 min)', 'var(--info)', p => p.load1]];
    box.innerHTML = defs.map((d, i) => `<figure class="card tr-chart"><figcaption><b>${esc(d[0])}</b></figcaption><div class="chart" data-hw="${i}"></div></figure>`).join('');
    defs.forEach((d, i) => lineChart(box.querySelector(`[data-hw="${i}"]`), P.map(p => [Math.round(m(p)), d[2](p)]).filter(x => typeof x[1] === 'number'), { xLabel: 'min depuis le début', yLabel: d[0], color: d[1], height: 150 }));
  }
  q('#tl').onclick = e => { const b = e.target.closest('[data-sel]'); if (!b) return; ui.sel = b.dataset.sel; lastSeriesKey = ''; history.replaceState(null, '', '#/entrainements?t=' + encodeURIComponent(ui.sel)); drawList(); loadDetail(); q('#td').scrollIntoView({ behavior: 'smooth', block: 'start' }) };
  q('#tf').onclick = e => { const b = e.target.closest('button[data-f]'); if (!b) return; ui.f = b.dataset.f; q('#tf').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); drawList() };
  q('#trf').onclick = () => { lastSeriesKey = ''; load() };
  let rz = null; const onResize = () => { clearTimeout(rz); rz = setTimeout(() => { drawCharts(); drawHw() }, 250) }; addEventListener('resize', onResize);
  load(); timer = setInterval(() => { if (!document.hidden) load() }, 15000);
  let soon = null;
  return { update(w) { if (w === 'delta' || w === 'refresh') { clearTimeout(soon); soon = setTimeout(load, 1500) } }, destroy() { clearInterval(timer); clearTimeout(soon); removeEventListener('resize', onResize) } };
}
