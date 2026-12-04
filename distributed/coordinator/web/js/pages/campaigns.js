/* Campagnes scientifiques (03C) : liste, création guidée avec aperçu du DAG et du coût estimé (dry-run, rien n'est créé), état par étape.
   Tout vient de /api/v1/x/campaigns (ext_campaigns.py). Les étapes sans runner sont refusées comme « besoin d'implémentation ». */
import { api, session } from '../api.js';
import { h, raw, esc, ago, num, toast, paint } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty } from './shared.js';

const STAGE = { smoke: 'Smoke test moteur', pilot: 'Pilote PPO (petit budget)', collect: 'Collecte : évaluation de la référence (shards)', train: 'Entraînement PPO depuis l’entrée exacte', paired: 'Évaluation appariée (shards)', confirm: 'Confirmation indépendante (graines disjointes)', aggregate: 'Agrégation vérifiée (coordinateur)' };
const CST = { active: ['Active', 'info'], terminee: ['Terminée', 'ok'], arretee: ['Arrêtée', 'warn'], annulee: ['Annulée', ''] };
const TST = { succeeded: 'ok', failed: 'err', cancelled: '', running: 'info', leased: 'info', ready: 'info', waiting: '', held: '', blocked: 'warn', calculee: 'ok' };
const pill = (k, l) => raw(`<span class="badge ${k}">${esc(l)}</span>`);
const UNIT = { games: 'parties', decisions: 'décisions', seconds: 's' };
const cost = c => Object.entries(c || {}).map(([u, v]) => `${num(v)} ${UNIT[u] || u}`).join(' · ') || '—';

export function mount(root) {
  root.innerHTML = `<section class="card"><div class="card-h"><h2>Campagnes scientifiques</h2><span class="sub">DAG de vraies tâches : validation avant lancement, graines uniques, aucune promotion automatique</span></div>
    <div class="tbl-wrap"><table class="t"><thead><tr><th>Campagne</th><th>État</th><th>Tâches</th><th>Coût estimé</th><th>Verdict</th><th></th></tr></thead><tbody id="cl"></tbody></table></div></section>
  <section class="card" id="cd" hidden></section>
  <section class="card admin-only"><div class="card-h"><h2>Nouvelle campagne</h2><span class="sub">hypothèse, référence, graines, critères d’arrêt et de promotion et budget sont obligatoires</span></div><form id="cf" class="grid g2" style="gap:10px"></form>
    <div class="row" style="gap:8px;margin-top:10px"><button class="btn sm" id="cprev" type="button">Aperçu (sans rien créer)</button><button class="btn sm pri" id="cgo" type="button" disabled>Lancer la campagne</button></div><div id="cp" style="margin-top:10px"></div></section>`;
  const q = s => root.querySelector(s); let M = null, list = [], sel = null, previewOk = false;
  const inp = (id, label, v, type = 'number', extra = '') => `<label class="sub">${esc(label)}<input id="${id}" type="${type}" value="${esc(v)}" ${extra} style="width:100%"></label>`;
  function form() {
    const ck = (M.checkpoints || []).map(c => `<option value="${esc(c.sha)}">${esc((c.name || '') + ' · ' + c.sha.slice(0, 12))}</option>`).join('');
    q('#cf').innerHTML = inp('f_title', 'Titre', '', 'text') + inp('f_hyp', 'Hypothèse (préenregistrée)', '', 'text') +
      `<label class="sub">Référence (baseline)<select id="f_base" style="width:100%"><option value="teacher">teacher</option><option value="random">random</option>${ck}</select></label>` +
      `<label class="sub">Entrée exacte de l’entraînement (checkpoint)<select id="f_init" style="width:100%"><option value="">aucune (initialisation aléatoire)</option>${ck}</select></label>` +
      `<fieldset class="sub" style="grid-column:1/-1">Étapes ${M.stages.map(s => `<label style="margin-right:10px"><input type="checkbox" data-stage="${s}" checked> ${esc(STAGE[s] || s)}</label>`).join('')}</fieldset>` +
      inp('f_upd', 'Mises à jour PPO', 100) + inp('f_envs', 'Moteurs en parallèle', 4) + inp('f_T', 'Décisions par moteur et MAJ', 64) + inp('f_seed', 'Graine d’entraînement', 0) +
      `<label class="sub">Cartes<select id="f_maps" style="width:100%"><option value="heldout">Validation (4)</option><option value="train">Entraînement (8)</option><option value="train+heldout">Toutes (12)</option></select></label>` +
      inp('f_diff', 'Difficultés (ex. Medium,Hard)', 'Medium', 'text') + inp('f_per', 'Parties par carte et difficulté (par shard)', 8) + inp('f_bots', 'Bots', '12', 'text') +
      inp('f_sbase', 'Première graine (libre suivante proposée)', M.next_free_seed) + inp('f_sc', 'Shards de collecte', 2) + inp('f_sp', 'Shards appariés', 4) + inp('f_sf', 'Shards de confirmation', 2) +
      inp('f_mfs', 'Arrêt : shards en échec tolérés', 1) + inp('f_mh', 'Arrêt : durée maximale (h)', 48) + inp('f_alpha', 'Promotion : seuil p (McNemar exact)', 0.05, 'number', 'step="0.001"') + inp('f_net', 'Promotion : victoires nettes minimales', 5) +
      inp('f_bg', 'Budget parties', 2000) + inp('f_bd', 'Budget décisions', 200000) + inp('f_par', `Shards simultanés max (≤ ${M.max_parallel})`, 4);
  }
  const v = id => q('#' + id).value, n = id => Number(v(id));
  function body() {
    const ag = x => (x === 'teacher' || x === 'random') ? x : { sha: x }, stages = [...root.querySelectorAll('[data-stage]')].filter(c => c.checked).map(c => c.dataset.stage);
    const b = { title: v('f_title'), hypothesis: v('f_hyp'), baseline: ag(v('f_base')), stages,
      eval: { maps: v('f_maps'), difficulties: v('f_diff'), per: n('f_per'), bots: v('f_bots') },
      seeds: { base: n('f_sbase'), collect: n('f_sc'), paired: n('f_sp'), confirm: n('f_sf') },
      stop: { max_failed_shards: n('f_mfs'), max_hours: n('f_mh') }, promotion: { alpha: n('f_alpha'), min_net_wins: n('f_net') },
      budget: { games: n('f_bg'), decisions: n('f_bd'), seconds: 600 }, max_parallel: n('f_par') };
    if (stages.includes('train')) b.train = { updates: n('f_upd'), envs: n('f_envs'), T: n('f_T'), seed: n('f_seed'), ...(v('f_init') ? { init: { sha: v('f_init') } } : {}) };
    return b;
  }
  function drawPreview(r) {
    previewOk = r.ok; q('#cgo').disabled = !r.ok || !session.write;
    const errs = [...(r.errors || []), ...(r.needs_implementation || []).map(x => x.why)];
    let s = errs.length ? h`<div class="err"><b>Refusé avant lancement :</b><ul>${errs.map(e => h`<li>${e}</li>`)}</ul></div>`.s : h`<p class="ok"><b>Valide.</b> Rien n’a été créé.</p>`.s;
    if ((r.warnings || []).length) s += h`<ul class="sub">${r.warnings.map(w => h`<li>${w}</li>`)}</ul>`.s;
    if (r.plan) s += h`<p>Coût estimé (unités du planificateur, non mesuré) : <b>${cost(r.plan.cost)}</b></p><div class="tbl-wrap"><table class="t"><thead><tr><th>Nœud</th><th>Étape</th><th>Type</th><th>Dépend de</th><th>Coût</th></tr></thead><tbody>${r.plan.nodes.map(x => h`<tr><td class="mono sub">${x.id}</td><td>${STAGE[x.stage] || x.stage}</td><td class="mono">${x.kind}</td><td class="mono sub">${(x.deps || []).filter(Boolean).map(d => String(d).replace(r.plan.id + '.', '')).join(', ') || '—'}</td><td class="sub">${x.est_cost == null ? '—' : num(x.est_cost) + ' ' + (UNIT[x.unit] || x.unit)}</td></tr>`)}</tbody></table></div>`.s;
    q('#cp').innerHTML = s;
  }
  async function preview() { try { drawPreview(await api('/api/v1/x/campaigns/preview', body())) } catch (e) { toast(e.message, 'err') } }
  async function create() {
    if (!previewOk || !await confirmDialog({ title: 'Lancer la campagne ?', text: 'Les tâches seront créées et libérées progressivement selon les PC disponibles. Aucune promotion ne sera faite automatiquement.', ok: 'Lancer' })) return;
    try { const r = await api('/api/v1/x/campaigns', body()); toast(`Campagne ${r.id} créée (${r.created.length} tâches).`, 'ok'); sel = r.id; q('#cp').innerHTML = ''; q('#cgo').disabled = true; load() } catch (e) { toast(e.message, 'err') }
  }
  async function detail() {
    if (!sel) { q('#cd').hidden = true; return }
    let d; try { d = await api('/api/v1/x/campaigns/' + encodeURIComponent(sel)) } catch (e) { toast(e.message, 'err'); return }
    const st = d.state || {}, ag = st.aggregates || {}, [l, k] = CST[d.status] || [d.status, ''];
    q('#cd').hidden = false;
    paint(q('#cd'), h`<div class="card-h"><h2>${d.title}</h2><span class="sub mono">${d.id}</span> ${pill(k, l)} ${d.status === 'active' ? raw(`<button class="btn sm admin-only" data-cancel="${esc(d.id)}">Annuler la campagne</button>`) : ''}</div>
      <p class="sub">Hypothèse : ${d.spec.hypothesis || '—'} · Arrêt : ≤ ${d.stop.max_failed_shards} shard(s) en échec, ${d.stop.max_hours} h · Promotion : p &lt; ${d.promotion.alpha} et ≥ ${d.promotion.min_net_wins} victoires nettes · Coût estimé : ${cost(d.cost)}</p>
      ${st.verdict ? h`<p><b>Verdict :</b> ${st.verdict}</p>` : ''}${st.stopped ? h`<p class="warn"><b>Arrêt :</b> ${st.stopped}</p>` : ''}
      ${Object.keys(ag).length ? h`<p class="sub">${Object.entries(ag).map(([s, a]) => s === 'collect' ? `Collecte : ${a.wins}/${a.n} (IC95 ${a.ci95?.join('–')})` : `${STAGE[s] || s} : B seul ${a.b_only}, A seul ${a.a_only}, p = ${Number(a.p).toPrecision(3)} sur ${a.n} parties`).join(' · ')}</p>` : ''}
      ${d.stages.map(s => h`<div style="padding:6px 0;border-top:1px solid var(--line)"><div class="row" style="justify-content:space-between"><b>${STAGE[s.stage] || s.stage}</b><span class="sub">${Object.entries(s.counts).map(([x, c]) => c + ' ' + x).join(' · ')}</span></div>
        <div class="row" style="gap:6px;flex-wrap:wrap">${s.tasks.map(t => h`<span title="${(t.reason || t.summary || '')}">${pill(TST[t.status] || '', t.id.replace(d.id + '.', '') + ' : ' + t.status)}</span>`)}</div></div>`)}
      <p class="sub">Dernières actions de replanification : ${(st.last_actions || []).map(a => a.join(' ')).join(', ') || 'aucune'}${st.last_tick ? ' · ' + ago(st.last_tick) : ''}</p>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  async function load() {
    try { [M, { campaigns: list }] = await Promise.all([M ? Promise.resolve(M) : api('/api/v1/x/campaigns/model'), api('/api/v1/x/campaigns')]) } catch (e) { paint(q('#cl'), `<tr><td colspan="6" class="err">${esc(e.message)}</td></tr>`); return }
    if (!q('#f_title')) form();
    paint(q('#cl'), list.length ? list.map(c => { const [l, k] = CST[c.status] || [c.status, '']; return h`<tr><td><div class="nm">${c.title}</div><div class="sub mono">${c.id} · ${ago(c.created)}</div></td><td>${pill(k, l)}</td><td class="sub">${Object.entries(c.tasks).map(([s, x]) => x + ' ' + s).join(' · ')}</td><td class="sub">${cost(c.cost)}</td><td class="sub">${c.verdict || '—'}</td><td><button class="btn sm" data-open="${c.id}">Détail</button></td></tr>` }).join('') : `<tr><td colspan="6">${empty('Aucune campagne. Préparez-en une ci-dessous : l’aperçu ne crée rien.', 'flask')}</td></tr>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
    detail();
  }
  root.addEventListener('input', e => { if (e.target.closest('#cf')) { previewOk = false; q('#cgo').disabled = true } });
  root.addEventListener('click', async e => {
    if (e.target.closest('#cprev')) preview();
    else if (e.target.closest('#cgo')) create();
    else if (e.target.closest('[data-open]')) { sel = e.target.closest('[data-open]').dataset.open; detail() }
    else if (e.target.closest('[data-cancel]')) {
      const id = e.target.closest('[data-cancel]').dataset.cancel;
      if (await confirmDialog({ title: 'Annuler la campagne ?', text: 'Les tâches non terminées seront annulées ; les résultats déjà obtenus sont conservés.', ok: 'Annuler la campagne' })) {
        try { await api(`/api/v1/x/campaigns/${encodeURIComponent(id)}/cancel`, {}); toast('Campagne annulée.', 'ok'); load() } catch (x) { toast(x.message, 'err') }
      }
    }
  });
  load(); let t = null;
  return { update(w) { if (w === 'refresh') { clearTimeout(t); t = setTimeout(load, 1500) } }, destroy() { clearTimeout(t) } };
}
