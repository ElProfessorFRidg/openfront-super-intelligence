/* Studio : registre immuable des modèles/datasets, lignage, actions de recherche distinctes (retry, reproduction, prolongation, warm-start, extension d'évaluation),
   qualité des données, export/import vérifié. Tout vient de /api/v1/x/registry : « inconnu » reste « inconnu », rien n'est deviné. */
import { api, session } from '../api.js';
import { h, raw, esc, ago, bytes, toast, paint, copy } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty } from './shared.js';
import { dagSvg } from '../stats.js';

const R = '/api/v1/x/registry';
const TABS = [['registre', 'Registre'], ['lignage', 'Lignage'], ['actions', 'Actions'], ['pipelines', 'Pipelines'], ['donnees', 'Qualité des données'], ['export', 'Export / import']];
const ACTIONS = {
  retry: ['Retry', 'Même configuration, mêmes graines, pour une tâche en échec ou annulée.'],
  reproduction: ['Reproduction', 'Même configuration, NOUVELLES graines, avec comparaison à la source.'],
  prolongation: ['Prolongation', 'Reprend le checkpoint final et ajoute des mises à jour PPO.'],
  warm_start: ['Warm-start', 'Nouvelle configuration complète initialisée depuis un checkpoint.'],
  eval_extension: ['Extension d’évaluation', 'Nouvelles graines seulement ; les paires déjà jouées sont refusées.'],
};
const ST = { candidat: 'info', valide: 'ok', archive: '', rejete: 'err' };
const sh = s => (s || '').slice(0, 12);
const pill = (k, l) => `<span class="badge ${k}">${esc(l)}</span>`;
const state = { tab: 'registre', kind: '', sel: '', q: '', preset: '', pv: null };

export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="st" role="group" aria-label="Sections"></div><span class="sp"></span><span class="sub" id="sc"></span></div><div id="sb"></div>`;
  const q = s => root.querySelector(s); let entries = [], detail = null;
  const body = () => q('#sb');
  paint(q('#st'), TABS.map(([k, l]) => `<button class="btn sm ${state.tab === k ? 'primary' : ''}" data-tab="${k}">${esc(l)}</button>`).join(''));
  async function load() {
    try { const r = await api(`${R}?kind=${encodeURIComponent(state.kind)}&q=${encodeURIComponent(state.q)}`); entries = r.entries; if (!q('#sc')) return; q('#sc').textContent = `${r.n} entrée(s) · registre en ajout seul` }
    catch (e) { if (body()) body().innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    draw();
  }
  async function pick(sha) { state.sel = sha; detail = null; try { detail = await api(`${R}/entry?sha=${sha}`) } catch (e) { toast(e.message, 'err') } draw() }
  const need = () => state.sel ? '' : String(empty('Choisissez une entrée dans le registre.', 'box'));
  function draw() {
    if (!q('#sb')) return;                                                                        // page quittee pendant une requete
    paint(q('#st'), TABS.map(([k, l]) => `<button class="btn sm ${state.tab === k ? 'primary' : ''}" data-tab="${k}">${esc(l)}</button>`).join(''));
    ({ registre: drawRegistry, lignage: drawLineage, actions: drawActions, pipelines: drawPipelines, donnees: drawData, export: drawExport })[state.tab]();
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  function drawRegistry() {
    const rows = entries.map(e => h`<tr data-sel="${e.sha}" style="cursor:pointer"><td><div class="nm">${e.name || '—'}</div><div class="sub mono">${sh(e.sha)}</div></td><td>${e.kind}</td><td>${raw(pill(ST[e.status.status] || '', e.status.status))}</td><td class="sub">${e.parents.length ? e.parents.map(sh).join(', ') : e.parent_state}</td><td class="sub">${e.task_id || 'inconnu'}</td><td class="sub">${e.code && e.code.version ? e.code.version : 'inconnu'}</td><td class="sub">${e.hardware && e.hardware.worker ? e.hardware.worker : 'inconnu'}</td><td class="sub">${bytes(e.size)}</td></tr>`).join('');
    let d = '';
    if (detail) {
      const x = detail.exposure, up = Array.isArray(x.entrainement_amont) ? x.entrainement_amont : [];
      d = h`<section class="card"><div class="card-h"><h2>${detail.name}</h2><span class="sub mono">${detail.sha}</span></div>
        <div class="sub">Statut : <b>${detail.status.status}</b> — ${detail.status.why}</div>
        <div class="sub">Cartes évaluées : ${Array.isArray(x.cartes_evaluees) ? x.cartes_evaluees.join(', ') : 'inconnu'} · difficultés : ${Array.isArray(x.difficultes_evaluees) ? x.difficultes_evaluees.join(', ') : 'inconnu'} · bots : ${Array.isArray(x.bots_evalues) ? x.bots_evalues.join(', ') : 'inconnu'}</div>
        ${raw(up.length ? `<div class="tbl-wrap"><table class="t"><thead><tr><th>Entraînement amont</th><th>Étape 0</th><th>MAJ</th><th>Graine</th><th>Cartes</th><th>Bots</th><th>Difficultés</th><th>Professeur</th><th>Obs</th></tr></thead><tbody>${up.map(u => `<tr><td class="mono">${esc(u.task)}</td><td>${esc(u.curriculum_stage0)}</td><td>${esc(u.updates)}</td><td>${esc(u.seed)}</td><td class="sub">${esc(u.cartes)}</td><td>${esc(u.bots)}</td><td>${esc(u.difficultes)}</td><td class="sub">${esc(u.professeur)}</td><td>${esc(u.obs)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="sub">Entraînement amont : inconnu.</p>')}
        <div class="row" style="gap:8px;margin-top:8px"><select id="ns" class="admin-only">${['candidat', 'valide', 'archive', 'rejete'].map(s => `<option>${s}</option>`).join('')}</select><input id="nw" class="admin-only" placeholder="Raison (obligatoire)" style="max-width:300px"><button class="btn sm admin-only" id="nset">Ajouter au journal de statut</button></div></section>`;
    }
    paint(body(), `<div class="bar-tools"><div class="seg" role="group">${['', 'checkpoint', 'dataset'].map(k => `<button class="btn sm ${state.kind === k ? 'primary' : ''}" data-kind="${k}">${k || 'Tout'}</button>`).join('')}</div><input id="rq" type="search" value="${esc(state.q)}" placeholder="Nom, empreinte, tâche…" style="max-width:300px"></div>
      <div class="tbl-wrap"><table class="t"><thead><tr><th>Entrée</th><th>Type</th><th>Statut</th><th>Parent</th><th>Tâche</th><th>Code</th><th>Matériel</th><th>Taille</th></tr></thead><tbody>${rows || `<tr><td colspan="8">${empty('Aucun modèle ni dataset enregistré.', 'box')}</td></tr>`}</tbody></table></div>${d}`);
  }
  async function drawLineage() {
    if (!state.sel) return paint(body(), need());
    let g; try { g = await api(`${R}/lineage?sha=${state.sel}`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    const by = Object.fromEntries(g.nodes.map(n => [n.sha, n])), kids = {};
    g.edges.forEach(e => (kids[e.from] = kids[e.from] || []).push(e.to));
    const hasParent = new Set(g.edges.map(e => e.to)), roots = g.nodes.filter(n => !hasParent.has(n.sha)).map(n => n.sha), seen = new Set();
    const tree = (s, d) => { if (seen.has(s)) return ''; seen.add(s); const n = by[s]; return `<div style="padding-left:${d * 22}px" class="row"><span class="mono">${esc(sh(s))}</span> <b>${esc(n.name)}</b> <span class="sub">${esc(n.kind)} · ${esc(n.status || '')}${n.absent ? ' · absent du registre' : ''}</span>${s === g.root ? pill('info', 'sélection') : ''}</div>` + (kids[s] || []).map(c => tree(c, d + 1)).join('') };
    paint(body(), `<section class="card"><div class="card-h"><h2>Lignage de ${esc(sh(g.root))}</h2><span class="sub">${g.nodes.length} nœud(s), ${g.edges.length} lien(s) · parents → enfants</span></div>${roots.map(r => tree(r, 0)).join('') || empty('Aucun lien.', 'box')}</section>`);
  }
  function drawActions() {
    paint(body(), `<section class="card"><div class="card-h"><h2>Action sur une tâche</h2><span class="sub">crée de vraies tâches ; la provenance est enregistrée ; refus si incompatible</span></div>
      <div class="row" style="gap:8px;flex-wrap:wrap"><select id="aa">${Object.entries(ACTIONS).map(([k, [l]]) => `<option value="${k}">${esc(l)}</option>`).join('')}</select>
      <input id="at" placeholder="Identifiant de la tâche source (t_…)" value="${esc(detail && detail.task_id || '')}" style="min-width:260px"><input id="ap" placeholder="MAJ en plus / graine" style="max-width:170px"><button class="btn sm admin-only" id="ago">Lancer</button></div>
      <p class="sub" id="ad">${esc(ACTIONS.retry[1])}</p><div id="ar"></div></section><section class="card"><div class="card-h"><h2>Journal des actions</h2></div><div id="al"></div></section>`);
    api(`${R}/actions`).then(r => paint(q('#al'), r.actions.length ? `<div class="tbl-wrap"><table class="t"><thead><tr><th>Quand</th><th>Action</th><th>Source</th><th>Tâches créées</th><th>Provenance</th></tr></thead><tbody>${r.actions.map(a => `<tr><td class="sub">${esc(ago(a.t))}</td><td>${esc((ACTIONS[a.action] || [a.action])[0])}</td><td class="mono">${esc(a.source_task)}</td><td class="mono">${esc(a.created_tasks.join(', ') || 'doublon')}</td><td class="sub">${esc(JSON.stringify(a.provenance.note || a.provenance.seed0 || a.provenance.seed || a.provenance.updates || ''))}</td></tr>`).join('')}</tbody></table></div>` : String(empty('Aucune action enregistrée.', 'logs')))).catch(() => { });
  }
  /* Pipelines : presets reutilisables -> apercu (validation + budget + DAG) -> soumission validee par ext_campaigns. Aucun cout n'est une mesure. */
  async function drawPipelines() {
    let pr; try { pr = await api(`${R}/presets`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    if (!root.isConnected || state.tab !== 'pipelines' || !q('#sb')) return;                      // page quittee ou onglet change pendant l'attente
    if (!state.preset) state.preset = pr.presets[0].key;
    const cur = pr.presets.find(p => p.key === state.preset) || pr.presets[0], ck = entries.filter(e => e.kind === 'checkpoint');
    if (!state.sel && ck[0]) state.sel = ck[0].sha;
    paint(body(), `<section class="card"><div class="card-h"><h2>Presets de pipeline</h2><span class="sub">réutilisent les campagnes : aperçu validé, puis soumission ; rien n'est lancé sans confirmation</span></div>
      <div class="ff"><label class="f">Preset<select id="pp">${pr.presets.map(p => `<option value="${esc(p.key)}" ${p.key === cur.key ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}</select></label>
      <label class="f">Checkpoint source<select id="ps">${ck.map(e => `<option value="${esc(e.sha)}" ${e.sha === state.sel ? 'selected' : ''}>${esc(e.name || '—')} · ${esc(sh(e.sha))}</option>`).join('') || '<option value="">aucun checkpoint</option>'}</select></label>
      ${cur.key === 'prolonger_evaluer_confirmer' ? '<label class="f">MAJ PPO en plus<input id="pu" type="number" value="20" min="1"></label>' : ''}
      <label class="f">Parties par carte<input id="pe" type="number" value="2" min="1"></label><label class="f">Shards appariés<input id="pn" type="number" value="2" min="1" max="16"></label></div>
      <p class="sub">${esc(cur.about)}</p><div class="row" style="gap:8px"><button class="btn sm" id="pvw">Aperçu et budget</button><button class="btn sm primary admin-only" id="psub" ${state.pv && state.pv.ok ? '' : 'disabled'}>Soumettre la campagne</button></div></section><div id="pvo"></div>`);
    if (state.pv && state.pv.preset === cur.key) showPreview(state.pv);
  }
  function showPreview(v) {
    const cost = v.cost || {}, rows = Object.keys(v.budget).map(u => `<tr><td>${esc(u)}</td><td>${cost[u] != null ? esc(cost[u]) : '—'}</td><td><b>${esc(v.budget[u])}</b></td></tr>`).join('');
    paint(q('#pvo'), `<section class="card"><div class="card-h"><h2>Aperçu : ${esc(v.source.name || sh(v.source.sha))}</h2>${pill(v.ok ? 'ok' : 'err', v.ok ? 'valide' : 'refusé')}</div>
      ${v.errors.length ? `<ul class="err">${v.errors.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${v.needs_implementation.length ? `<ul class="err">${v.needs_implementation.map(x => `<li>${esc(x.why)}</li>`).join('')}</ul>` : ''}${v.warnings.length ? `<ul class="sub">${v.warnings.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      <h3 style="margin:10px 0 4px">DAG (étapes ; × n = shards)</h3><div style="overflow:auto">${v.nodes.length ? dagSvg(v.nodes) : '<p class="sub">Plan indisponible.</p>'}</div>
      <h3 style="margin:10px 0 4px">Budget</h3><div class="tbl-wrap"><table class="t"><thead><tr><th>Unité</th><th>Coût estimé</th><th>Budget (×${esc(v.margin)})</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="sub">${esc(v.estimation)} Graines : ${v.seed_ranges.map(r => `${esc(r.stage)} #${r.shard} ${r.lo}–${r.hi}`).join(' · ') || 'indisponible'}.</p></section>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  async function drawData() {
    if (!state.sel) return paint(body(), need());
    let r; try { r = await api(`${R}/quality?sha=${state.sel}`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    const K = { ok: ['ok', 'OK'], alerte: ['err', 'Alerte'], inconnu: ['warn', 'Inconnu'] };
    paint(body(), `<section class="card"><div class="card-h"><h2>Qualité : ${esc(r.entry)}</h2><span class="sub">${r.alertes} alerte(s) · ${r.inconnus} inconnu(s) — un contrôle impossible n'est jamais compté comme réussi</span></div>
      ${r.checks.map(c => `<div class="row" style="justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--line)"><span><b>${esc(c.check)}</b> <span class="sub">${esc(typeof c.detail === 'string' ? c.detail : JSON.stringify(c.detail))}</span></span>${pill(...K[c.state])}</div>`).join('')}
      ${r.leaks.length ? `<p class="err">Fuites détectées : ${esc(JSON.stringify(r.leaks))}</p>` : ''}
      <div class="row admin-only" style="gap:8px;margin-top:10px"><input id="te" placeholder="1 ligne sur k" style="max-width:130px"><button class="btn sm" id="tgo">Transformer (nouvel artefact versionné)</button><span class="sub">subsample_lines@1 : la source n'est jamais modifiée.</span></div></section>`);
  }
  async function drawExport() {
    paint(body(), `<section class="card"><div class="card-h"><h2>Export reproductible</h2></div>${state.sel ? `<button class="btn sm" id="xgo">Exporter le manifeste de ${esc(sh(state.sel))}</button>` : empty('Choisissez une entrée dans le registre.', 'box')}<pre class="mono sub" id="xo" style="max-height:260px;overflow:auto"></pre></section>
      <section class="card admin-only"><div class="card-h"><h2>Import vérifié</h2><span class="sub">manifeste + empreinte ; fichier fourni en base64 si absent du coordinateur</span></div><textarea id="im" rows="5" style="width:100%" placeholder="Manifeste JSON"></textarea><textarea id="if" rows="2" style="width:100%" placeholder="Fichier du modèle en base64 (facultatif)"></textarea><button class="btn sm" id="igo">Vérifier et importer</button><div id="ir" class="sub"></div></section>`);
  }
  root.addEventListener('click', async e => {
    const t = e.target.closest('[data-tab]'); if (t) { state.tab = t.dataset.tab; return draw() }
    const k = e.target.closest('[data-kind]'); if (k) { state.kind = k.dataset.kind; return load() }
    const s = e.target.closest('[data-sel]'); if (s) return pick(s.dataset.sel);
    try {
      if (e.target.closest('#pvw') || e.target.closest('#psub')) {
        const sub = !!e.target.closest('#psub'), b = { preset: q('#pp').value, sha: q('#ps').value, per: +q('#pe').value, shards: +q('#pn').value };
        if (q('#pu')) b.updates = +q('#pu').value;
        if (sub) { b.seed_base = state.pv.seed_ranges[0].seed0; if (!await confirmDialog({ title: 'Soumettre la campagne ?', text: 'Crée de vraies tâches dans le budget affiché (' + JSON.stringify(state.pv.budget) + ').', ok: 'Soumettre' })) return;
          const r = await api(`${R}/preset/submit`, b); toast(`Campagne ${r.campaign} créée (${r.created.length} tâche(s)).`, 'ok'); state.pv = null; return draw() }
        state.pv = await api(`${R}/preset/preview`, b); showPreview(state.pv); q('#psub').disabled = !state.pv.ok; return
      }
      if (e.target.closest('#nset')) { await api(`${R}/status`, { sha: state.sel, status: q('#ns').value, why: q('#nw').value }); toast('Statut ajouté.', 'ok'); await load(); pick(state.sel) }
      else if (e.target.closest('#ago')) {
        const a = q('#aa').value, v = q('#ap').value.trim(), b = { action: a, task: q('#at').value.trim() };
        if (a === 'prolongation') b.updates = +v; else if (a === 'reproduction' && v) b.seed = +v; else if (a === 'eval_extension' && v) b.seed0 = +v;
        if (a === 'warm_start') { const raw = prompt('Nouvelle configuration PPO (JSON : updates, envs, T, lr…)', '{"updates":50,"envs":4,"T":64}'); if (!raw) return; b.params = JSON.parse(raw); if (state.sel) b.sha = state.sel }
        if (!await confirmDialog({ title: ACTIONS[a][0] + ' ?', text: ACTIONS[a][1], ok: 'Créer la tâche' })) return;
        const r = await api(`${R}/action`, b); toast(`${r.created.length} tâche(s) créée(s).`, 'ok'); q('#ar').innerHTML = `<pre class="mono sub">${esc(JSON.stringify(r.provenance, null, 1))}</pre>${r.warning ? `<p class="sub">${esc(r.warning)}</p>` : ''}`; drawActions()
      } else if (e.target.closest('#tgo')) { const r = await api(`${R}/transform`, { sha: state.sel, params: { every: +q('#te').value } }); toast(`Nouvel artefact ${sh(r.output)} (${r.lines_out}/${r.lines_in} lignes).`, 'ok'); await load() }
      else if (e.target.closest('#xgo')) { const m = await api(`${R}/export?sha=${state.sel}`); q('#xo').textContent = JSON.stringify(m, null, 1); copy(JSON.stringify(m), 'Manifeste copié.') }
      else if (e.target.closest('#igo')) { const r = await api(`${R}/import`, { manifest: JSON.parse(q('#im').value), file_b64: q('#if').value.trim() || undefined }); q('#ir').textContent = r.ok ? 'Vérifié et enregistré.' : 'Refusé : ' + r.problems.join(' ; '); if (r.ok) load() }
    } catch (x) { toast(x.message, 'err') }
  });
  root.addEventListener('input', e => { if (e.target.id === 'rq') { state.q = e.target.value; clearTimeout(root._t); root._t = setTimeout(load, 300) } });
  root.addEventListener('change', e => { if (e.target.id === 'pp') { state.preset = e.target.value; state.pv = null; draw() } if (e.target.id === 'ps') { state.sel = e.target.value; state.pv = null } if (e.target.id === 'aa') q('#ad').textContent = ACTIONS[e.target.value][1] });
  load(); return { update(w) { if (w === 'refresh' && state.tab === 'registre') { clearTimeout(root._r); root._r = setTimeout(load, 1500) } }, destroy() { clearTimeout(root._t); clearTimeout(root._r) } };
}
