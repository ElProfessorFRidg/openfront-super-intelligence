/* Studio : registre immuable des modèles/datasets, lignage, actions de recherche distinctes (retry, reproduction, prolongation, warm-start, extension d'évaluation),
   qualité des données, export/import vérifié. Tout vient de /api/v1/x/registry : « inconnu » reste « inconnu », rien n'est deviné. */
import { api, session } from '../api.js';
import { h, raw, esc, ago, bytes, icon, toast, paint, copy, plural } from '../util.js';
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
  root.innerHTML = `<div class="mo-w mo-x"><div class="seg-scroll"><div class="seg" id="st" role="group" aria-label="Sections"></div></div><p class="sub mo-count" id="sc"></p><div id="sb"></div></div>`;
  const q = s => root.querySelector(s); let entries = [], detail = null;
  const body = () => q('#sb');
  paint(q('#st'), TABS.map(([k, l]) => `<button type="button" data-tab="${k}" aria-pressed="${state.tab === k}">${esc(l)}</button>`).join(''));
  async function load() {
    try { const r = await api(`${R}?kind=${encodeURIComponent(state.kind)}&q=${encodeURIComponent(state.q)}`); entries = r.entries; if (!q('#sc')) return; q('#sc').textContent = `${r.n} ${r.n > 1 ? 'entrées' : 'entrée'}` }
    catch (e) { if (body()) body().innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    draw();
  }
  async function pick(sha) { state.sel = sha; detail = null; try { detail = await api(`${R}/entry?sha=${sha}`) } catch (e) { toast(e.message, 'err') } draw() }
  const need = () => state.sel ? '' : String(empty('Choisissez une entrée dans le registre', 'box'));
  function draw() {
    if (!q('#sb')) return;                                                                        // page quittee pendant une requete
    paint(q('#st'), TABS.map(([k, l]) => `<button type="button" data-tab="${k}" aria-pressed="${state.tab === k}">${esc(l)}</button>`).join(''));
    ({ registre: drawRegistry, lignage: drawLineage, actions: drawActions, pipelines: drawPipelines, donnees: drawData, export: drawExport })[state.tab]();
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  function drawRegistry() {
    const rows = entries.map(e => h`<button class="cr-row mo-lot" type="button" data-sel="${e.sha}" aria-pressed="${e.sha === state.sel}"><span class="mr-t"><b>${e.name || 'Sans nom'}</b><span class="mono">${sh(e.sha)} · ${e.kind} · ${bytes(e.size)}</span><span>Parent ${e.parents.length ? e.parents.map(sh).join(', ') : e.parent_state} · code ${e.code && e.code.version ? e.code.version : 'inconnu'} · ${e.hardware && e.hardware.worker ? e.hardware.worker : 'matériel inconnu'}</span></span>${raw(pill(ST[e.status.status] || '', e.status.status))}</button>`).join('');
    let d = '';
    if (detail) {
      const x = detail.exposure, up = Array.isArray(x.entrainement_amont) ? x.entrainement_amont : [];
      d = h`<section class="card mo-form"><div class="card-h"><h2>${detail.name}</h2></div><p class="mono sub mo-sha">${detail.sha}</p>
        <dl class="facts mo-kv"><dt>Statut</dt><dd>${detail.status.status} · ${detail.status.why}</dd><dt>Cartes évaluées</dt><dd>${Array.isArray(x.cartes_evaluees) ? x.cartes_evaluees.join(', ') : 'inconnu'}</dd><dt>Difficultés</dt><dd>${Array.isArray(x.difficultes_evaluees) ? x.difficultes_evaluees.join(', ') : 'inconnu'}</dd><dt>Bots</dt><dd>${Array.isArray(x.bots_evalues) ? x.bots_evalues.join(', ') : 'inconnu'}</dd></dl>
        ${raw(up.length ? `<div class="tbl-wrap"><table class="t"><thead><tr><th>Entraînement amont</th><th>Étape 0</th><th>MAJ</th><th>Graine</th><th>Cartes</th><th>Bots</th><th>Difficultés</th><th>Professeur</th><th>Obs</th></tr></thead><tbody>${up.map(u => `<tr><td class="mono">${esc(u.task)}</td><td>${esc(u.curriculum_stage0)}</td><td>${esc(u.updates)}</td><td>${esc(u.seed)}</td><td class="sub">${esc(u.cartes)}</td><td>${esc(u.bots)}</td><td>${esc(u.difficultes)}</td><td class="sub">${esc(u.professeur)}</td><td>${esc(u.obs)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="sub">Entraînement amont inconnu</p>')}
        <div class="mo-fields admin-only"><select id="ns">${raw(['candidat', 'valide', 'archive', 'rejete'].map(s => `<option>${s}</option>`).join(''))}</select><input id="nw" placeholder="Raison obligatoire"></div><button class="btn admin-only" type="button" id="nset">Ajouter au journal de statut</button></section>`;
    }
    paint(body(), `<label class="sr-field mo-sf">${icon('search').s}<input id="rq" type="search" value="${esc(state.q)}" placeholder="Nom, empreinte ou tâche" aria-label="Rechercher dans le registre"></label><div class="seg-scroll"><div class="seg" role="group" aria-label="Type">${[['', 'Tout'], ['checkpoint', 'Points de reprise'], ['dataset', 'Jeux de données']].map(([k, l]) => `<button type="button" data-kind="${k}" aria-pressed="${state.kind === k}">${l}</button>`).join('')}</div></div>
      <div class="card cr-list">${rows || String(empty('Aucun modèle ni jeu de données enregistré', 'box'))}</div>${d}`);
  }
  async function drawLineage() {
    if (!state.sel) return paint(body(), need());
    let g; try { g = await api(`${R}/lineage?sha=${state.sel}`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    const by = Object.fromEntries(g.nodes.map(n => [n.sha, n])), kids = {};
    g.edges.forEach(e => (kids[e.from] = kids[e.from] || []).push(e.to));
    const hasParent = new Set(g.edges.map(e => e.to)), roots = g.nodes.filter(n => !hasParent.has(n.sha)).map(n => n.sha), seen = new Set();
    const tree = (s, d) => { if (seen.has(s)) return ''; seen.add(s); const n = by[s]; return `<div style="padding-left:${d * 22}px" class="row"><span class="mono">${esc(sh(s))}</span> <b>${esc(n.name)}</b> <span class="sub">${esc(n.kind)} · ${esc(n.status || '')}${n.absent ? ' · absent du registre' : ''}</span>${s === g.root ? pill('info', 'sélection') : ''}</div>` + (kids[s] || []).map(c => tree(c, d + 1)).join('') };
    paint(body(), `<section class="card"><div class="card-h"><h2>Lignage de ${esc(sh(g.root))}</h2><span class="sub">${plural(g.nodes.length, 'nœud')}, ${plural(g.edges.length, 'lien')} · parents → enfants</span></div>${roots.map(r => tree(r, 0)).join('') || empty('Aucun lien.', 'box')}</section>`);
  }
  function drawActions() {
    paint(body(), `<section class="card mo-form"><div class="card-h"><h2>Action sur une tâche</h2></div>
      <label class="f">Action<select id="aa">${Object.entries(ACTIONS).map(([k, [l]]) => `<option value="${k}">${esc(l)}</option>`).join('')}</select></label>
      <label class="f">Tâche source<input id="at" placeholder="Identifiant de la tâche" value="${esc(detail && detail.task_id || '')}"></label><label class="f">Mises à jour en plus ou graine<input id="ap" placeholder="Facultatif"></label>
      <button class="btn pri admin-only" type="button" id="ago">Lancer</button><div id="ar"></div></section><h2 class="mo-sec">Journal des actions</h2><div class="card" id="al"></div>`);
    api(`${R}/actions`).then(r => paint(q('#al'), r.actions.length ? r.actions.map(a => `<div class="mo-m"><div class="mo-line"><b>${esc((ACTIONS[a.action] || [a.action])[0])}</b><span class="sub">${esc(ago(a.t))}</span></div><div class="sub mono">${esc(a.source_task)} → ${esc(a.created_tasks.join(', ') || 'doublon')}</div><div class="sub">${esc(JSON.stringify(a.provenance.note || a.provenance.seed0 || a.provenance.seed || a.provenance.updates || ''))}</div></div>`).join('') : String(empty('Aucune action enregistrée', 'logs')))).catch(() => { });
  }
  /* Pipelines : presets reutilisables -> apercu (validation + budget + DAG) -> soumission validee par ext_campaigns. Aucun cout n'est une mesure. */
  async function drawPipelines() {
    let pr; try { pr = await api(`${R}/presets`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    if (!root.isConnected || state.tab !== 'pipelines' || !q('#sb')) return;                      // page quittee ou onglet change pendant l'attente
    if (!state.preset) state.preset = pr.presets[0].key;
    const cur = pr.presets.find(p => p.key === state.preset) || pr.presets[0], ck = entries.filter(e => e.kind === 'checkpoint');
    if (!state.sel && ck[0]) state.sel = ck[0].sha;
    paint(body(), `<section class="card mo-form"><div class="card-h"><h2>Presets de pipeline</h2></div>
      <div class="ff"><label class="f">Preset<select id="pp">${pr.presets.map(p => `<option value="${esc(p.key)}" ${p.key === cur.key ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}</select></label>
      <label class="f">Checkpoint source<select id="ps">${ck.map(e => `<option value="${esc(e.sha)}" ${e.sha === state.sel ? 'selected' : ''}>${esc(e.name || 'Sans nom')} · ${esc(sh(e.sha))}</option>`).join('') || '<option value="">aucun checkpoint</option>'}</select></label>
      ${cur.key === 'prolonger_evaluer_confirmer' ? '<label class="f">MAJ PPO en plus<input id="pu" type="number" value="20" min="1"></label>' : ''}
      <label class="f">Parties par carte<input id="pe" type="number" value="2" min="1"></label><label class="f">Shards appariés<input id="pn" type="number" value="2" min="1" max="16"></label></div>
      <p class="mo-cause">${esc(cur.about)}</p><div class="mo-acts mo-wrap"><button class="btn" type="button" id="pvw">Aperçu et budget</button><button class="btn pri admin-only" type="button" id="psub" ${state.pv && state.pv.ok ? '' : 'disabled'}>Soumettre la campagne</button></div></section><div id="pvo"></div>`);
    if (state.pv && state.pv.preset === cur.key) showPreview(state.pv);
  }
  function showPreview(v) {
    const cost = v.cost || {}, rows = Object.keys(v.budget).map(u => `<tr><td>${esc(u)}</td><td>${cost[u] != null ? esc(cost[u]) : 'Inconnu'}</td><td><b>${esc(v.budget[u])}</b></td></tr>`).join('');
    paint(q('#pvo'), `<section class="card"><div class="card-h"><h2>Aperçu : ${esc(v.source.name || sh(v.source.sha))}</h2>${pill(v.ok ? 'ok' : 'err', v.ok ? 'valide' : 'refusé')}</div>
      ${v.errors.length ? `<ul class="err">${v.errors.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${v.needs_implementation.length ? `<ul class="err">${v.needs_implementation.map(x => `<li>${esc(x.why)}</li>`).join('')}</ul>` : ''}${v.warnings.length ? `<ul class="sub">${v.warnings.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      <h3 class="mo-sub">Étapes</h3><div class="mo-scroll">${v.nodes.length ? dagSvg(v.nodes) : '<p class="sub">Plan indisponible.</p>'}</div>
      <h3 class="mo-sub">Budget</h3><div class="tbl-wrap"><table class="t"><thead><tr><th>Unité</th><th>Coût estimé</th><th>Budget (×${esc(v.margin)})</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="sub">Graines : ${v.seed_ranges.map(r => `${esc(r.stage)} #${r.shard} ${r.lo}–${r.hi}`).join(' · ') || 'indisponible'}</p></section>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  async function drawData() {
    if (!state.sel) return paint(body(), need());
    let r; try { r = await api(`${R}/quality?sha=${state.sel}`) } catch (e) { return paint(body(), `<span class="err">${esc(e.message)}</span>`) }
    const K = { ok: ['ok', 'OK'], alerte: ['err', 'Alerte'], inconnu: ['warn', 'Inconnu'] };
    paint(body(), `<section class="card"><div class="card-h"><h2>Qualité : ${esc(r.entry)}</h2><span class="sub">${r.alertes} ${r.alertes > 1 ? 'alertes' : 'alerte'} · ${r.inconnus} ${r.inconnus > 1 ? 'inconnus' : 'inconnu'}</span></div>
      ${r.checks.map(c => `<div class="mo-line"><span class="mo-dt"><b>${esc(c.check)}</b><span class="sub">${esc(typeof c.detail === 'string' ? c.detail : JSON.stringify(c.detail))}</span></span>${pill(...K[c.state])}</div>`).join('')}
      ${r.leaks.length ? `<p class="err">Fuites détectées : ${esc(JSON.stringify(r.leaks))}</p>` : ''}
      <div class="mo-form admin-only"><label class="f">Garder 1 ligne sur<input id="te" type="number" min="1" placeholder="k"></label><button class="btn admin-only" type="button" id="tgo">Transformer en nouvel artefact</button></div></section>`);
  }
  async function drawExport() {
    paint(body(), `<section class="card mo-form"><div class="card-h"><h2>Export</h2></div>${state.sel ? `<button class="btn" type="button" id="xgo">Exporter le manifeste de ${esc(sh(state.sel))}</button>` : empty('Choisissez une entrée dans le registre', 'box')}<pre class="json" id="xo" hidden></pre></section>
      <section class="card mo-form admin-only"><div class="card-h"><h2>Import vérifié</h2></div><textarea id="im" rows="5" placeholder="Manifeste JSON" aria-label="Manifeste JSON"></textarea><textarea id="if" rows="2" placeholder="Fichier du modèle en base64, facultatif" aria-label="Fichier en base64"></textarea><button class="btn pri admin-only" type="button" id="igo">Vérifier et importer</button><div id="ir" class="sub"></div></section>`);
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
          const r = await api(`${R}/preset/submit`, b); toast(`Campagne ${r.campaign} créée (${plural(r.created.length, 'tâche')}).`, 'ok'); state.pv = null; return draw() }
        state.pv = await api(`${R}/preset/preview`, b); showPreview(state.pv); q('#psub').disabled = !state.pv.ok; return
      }
      if (e.target.closest('#nset')) { await api(`${R}/status`, { sha: state.sel, status: q('#ns').value, why: q('#nw').value }); toast('Statut ajouté.', 'ok'); await load(); pick(state.sel) }
      else if (e.target.closest('#ago')) {
        const a = q('#aa').value, v = q('#ap').value.trim(), b = { action: a, task: q('#at').value.trim() };
        if (a === 'prolongation') b.updates = +v; else if (a === 'reproduction' && v) b.seed = +v; else if (a === 'eval_extension' && v) b.seed0 = +v;
        if (a === 'warm_start') { const raw = prompt('Nouvelle configuration PPO (JSON : updates, envs, T, lr…)', '{"updates":50,"envs":4,"T":64}'); if (!raw) return; b.params = JSON.parse(raw); if (state.sel) b.sha = state.sel }
        if (!await confirmDialog({ title: ACTIONS[a][0] + ' ?', text: ACTIONS[a][1], ok: 'Créer la tâche' })) return;
        const r = await api(`${R}/action`, b); toast(`${plural(r.created.length, 'tâche créée', 'tâches créées')}.`, 'ok'); q('#ar').innerHTML = `<pre class="mono sub">${esc(JSON.stringify(r.provenance, null, 1))}</pre>${r.warning ? `<p class="sub">${esc(r.warning)}</p>` : ''}`; drawActions()
      } else if (e.target.closest('#tgo')) { const r = await api(`${R}/transform`, { sha: state.sel, params: { every: +q('#te').value } }); toast(`Nouvel artefact ${sh(r.output)} (${r.lines_out}/${r.lines_in} lignes).`, 'ok'); await load() }
      else if (e.target.closest('#xgo')) { const m = await api(`${R}/export?sha=${state.sel}`); q('#xo').hidden = false; q('#xo').textContent = JSON.stringify(m, null, 1); copy(JSON.stringify(m), 'Manifeste copié.') }
      else if (e.target.closest('#igo')) { const r = await api(`${R}/import`, { manifest: JSON.parse(q('#im').value), file_b64: q('#if').value.trim() || undefined }); q('#ir').textContent = r.ok ? 'Vérifié et enregistré.' : 'Refusé : ' + r.problems.join(' ; '); if (r.ok) load() }
    } catch (x) { toast(x.message, 'err') }
  });
  root.addEventListener('input', e => { if (e.target.id === 'rq') { state.q = e.target.value; clearTimeout(root._t); root._t = setTimeout(load, 300) } });
  root.addEventListener('change', e => { if (e.target.id === 'pp') { state.preset = e.target.value; state.pv = null; draw() } if (e.target.id === 'ps') { state.sel = e.target.value; state.pv = null } });
  load(); return { update(w) { if (w === 'refresh' && state.tab === 'registre') { clearTimeout(root._r); root._r = setTimeout(load, 1500) } }, destroy() { clearTimeout(root._t); clearTimeout(root._r) } };
}
