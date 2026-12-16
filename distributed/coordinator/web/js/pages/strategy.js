/* Stratégie (Strategy Studio, catégorie 08) : variantes déclaratives et versionnées du professeur, éditeur de scénario borné à ce que l'environnement accepte,
   générateur d'ablations A/B et factorielles → tâches paired_eval appariées (dev, confirmation indépendante, contrôle d'oubli). Tout vient de /api/v1/x/strategy ;
   aucune variante n'est présentée comme meilleure : statut « hypothèse » tant qu'une confirmation indépendante n'est pas significative. */
import { api, session } from '../api.js';
import { h, raw, esc, ago, toast, paint } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty } from './shared.js';

const pill = (k, l) => `<span class="badge ${k}">${esc(l)}</span>`;
const js = o => esc(JSON.stringify(o));
const pct = (k, n) => n ? `${k}/${n} (${Math.round(100 * k / n)} %)` : '—';

export function mount(root) {
  root.innerHTML = `<div class="grid g4 kpis" id="sk"></div>
  <section class="card"><div class="card-h"><h2>Variantes du professeur</h2><span class="sub">fichier versionné distributed/common/strategy_variants.json · règles heuristiques, aucun poids neuronal, récompense inchangée</span></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Variante</th><th>Statut</th><th>Règles</th><th>Hypothèse / limites</th><th>Empreinte</th></tr></thead><tbody id="sv"></tbody></table></div><div id="sn"></div></section>
  <div class="grid g2"><section class="card"><div class="card-h"><h2>Scénario</h2><span class="sub">seulement ce que l'environnement accepte réellement</span></div><div id="ss"></div></section>
  <section class="card"><div class="card-h"><h2>Plan d'ablation</h2><span class="sub">paired_eval : mêmes cartes, graines, bots</span></div><div id="sp"></div></section></div>
  <section class="card"><div class="card-h"><h2>Aperçu</h2></div><div id="so">${empty('Validez un scénario ou prévisualisez un plan.', 'info')}</div></section>
  <section class="card"><div class="card-h"><h2>Expériences Studio</h2><span class="sub">résultats appariés · « non valide » = worker sans paramètres par agent</span></div><div id="se"></div></section>
  <section class="card"><div class="card-h"><h2>Résultat réel enregistré (fixture)</h2><span class="sub">hypothèse, pas un gain</span></div><div id="sf"></div></section>`;
  const q = s => root.querySelector(s); let D = null;
  async function load() { try { D = await api('/api/v1/x/strategy') } catch (e) { q('#sk').innerHTML = `<span class="err">${esc(e.message)}</span>`; return } draw() }
  const val = id => q(id)?.value;
  function scenario() {
    const maps = [...q('#sc-maps').selectedOptions].map(o => o.value); if (!maps.length) return null;
    const sc = { cartes: maps, difficultes: [...root.querySelectorAll('[name=sc-d]:checked')].map(x => x.value), bots: val('#sc-bots').split(',').map(x => parseInt(x, 10)), nations: val('#sc-nat'), parties_par_config: +val('#sc-per'), budget_decisions: +val('#sc-bud') };
    if (val('#sc-hand')) sc.handicap = { spawn: val('#sc-hand') }; return sc;
  }
  function body(submit) {
    const b = { design: val('#ab-design'), base: val('#ab-base'), envs: +val('#ab-envs'), seeds: { dev: +val('#sd-dev'), confirmation: +val('#sd-conf'), oubli: +val('#sd-oubli') }, submit, held: q('#ab-held').checked };
    if (b.design === 'ab') b.variant = val('#ab-var'); else b.factors = JSON.parse(val('#ab-fac') || '{}');
    const sc = q('#ab-usesc').checked ? scenario() : null; if (sc) b.scenario = sc; const hy = val('#ab-hyp').trim(); if (hy) b.hypothesis = hy; return b;
  }
  function draw() {
    const V = D.variants, E = D.experiments;
    paint(q('#sk'), `<div class="card kpi"><span class="l">Variantes</span><span class="v">${V.length}</span><span class="s">${V.filter(v => v.statut === 'hypothese').length} hypothèse(s), aucune confirmée</span></div>
      <div class="card kpi"><span class="l">Expériences Studio</span><span class="v">${E.length}</span><span class="s">${E.reduce((n, e) => n + e.tasks.length, 0)} tâche(s) paired_eval</span></div>
      <div class="card kpi"><span class="l">Cartes</span><span class="v">${D.maps.length}</span><span class="s">source : ${esc(D.maps_source)}</span></div>
      <div class="card kpi"><span class="l">Résultat réel</span><span class="v">${D.fixture ? D.fixture.n : '—'}</span><span class="s">parties appariées enregistrées</span></div>`);
    paint(q('#sv'), V.map(v => h`<tr><td><div class="nm">${v.titre}</div><div class="sub mono">${v.id}@${v.version}</div></td><td>${raw(v.statut === 'reference' ? pill('info', 'référence') : pill('warn', 'hypothèse'))}</td><td class="mono sub" style="max-width:300px">${JSON.stringify(v.regles)}</td><td class="sub" style="max-width:420px">${v.hypothese}${v.limites ? ' — ' + v.limites : ''}</td><td class="mono sub">${v.hash}</td></tr>`).join(''));
    paint(q('#sn'), `<p class="sub"><b>Non supporté (refusé à la validation) :</b> ${Object.entries(D.non_supporte).map(([k, x]) => `<span class="mono">${esc(k)}</span> — ${esc(x)}`).join(' · ')}</p>`);
    paint(q('#ss'), `<label class="sub">Cartes (1 à 6) <select id="sc-maps" multiple size="6" style="width:100%">${D.maps.map(m => `<option value="${esc(m)}" ${['Europe', 'Pangaea'].includes(m) ? 'selected' : ''}>${esc(m)}${D.priority_maps.includes(m) ? ' ★' : ''}</option>`).join('')}</select></label>
      <div class="row" style="gap:10px;flex-wrap:wrap;margin-top:6px">${D.difficulties.map(d => `<label class="sub"><input type="checkbox" name="sc-d" value="${d}" ${d === 'Easy' ? 'checked' : ''}> ${d}</label>`).join('')}</div>
      <div class="row" style="gap:10px;flex-wrap:wrap;margin-top:6px"><label class="sub">Bots <input id="sc-bots" value="8,12" size="8"></label><label class="sub">Nations <select id="sc-nat"><option>default</option><option>disabled</option></select></label>
      <label class="sub">Parties/config <input id="sc-per" type="number" min="1" max="8" value="1" style="width:60px"></label><label class="sub">Budget (décisions) <input id="sc-bud" type="number" min="50" max="1500" value="1500" style="width:80px"></label>
      <label class="sub">Handicap initial <select id="sc-hand"><option value="">aucun</option><option value="smallest">spawn sur la plus petite masse (ARTIFICIEL)</option><option value="random">spawn aléatoire (ARTIFICIEL)</option></select></label></div>
      <p class="sub">★ grandes cartes officielles prioritaires. Troupes/or initiaux, overrides moteur et plusieurs fronts sont refusés : l'environnement ne les accepte pas en évaluation.</p>
      <button class="btn sm" id="sc-val">Valider le scénario</button>`);
    paint(q('#sp'), `<div class="row" style="gap:10px;flex-wrap:wrap"><label class="sub">Plan <select id="ab-design"><option value="ab">A/B (dev + confirmation + oubli)</option><option value="factorial">Factorielle (dev seulement)</option></select></label>
      <label class="sub">Base <select id="ab-base">${V.map(v => `<option value="${esc(v.id)}">${esc(v.id)}@${esc(v.version)}</option>`).join('')}</select></label>
      <label class="sub">Variante B <select id="ab-var">${V.filter(v => v.statut !== 'reference').map(v => `<option value="${esc(v.id)}">${esc(v.id)}@${esc(v.version)}</option>`).join('')}</select></label></div>
      <label class="sub">Facteurs (factorielle, JSON) <textarea id="ab-fac" rows="2" style="width:100%" class="mono">{"reserve":[0.3,0.45],"finish_small_tiles":[0,0.25]}</textarea></label>
      <div class="row" style="gap:10px;flex-wrap:wrap"><label class="sub">Graines dev <input id="sd-dev" type="number" value="${D.default_seeds.dev}" style="width:100px"></label><label class="sub">confirmation <input id="sd-conf" type="number" value="${D.default_seeds.confirmation}" style="width:100px"></label><label class="sub">oubli <input id="sd-oubli" type="number" value="${D.default_seeds.oubli}" style="width:100px"></label><label class="sub">Envs <input id="ab-envs" type="number" min="1" max="16" value="4" style="width:60px"></label></div>
      <label class="sub"><input type="checkbox" id="ab-usesc"> utiliser le scénario ci-contre (sinon protocole de base eval2)</label> <label class="sub"><input type="checkbox" id="ab-held" checked> créer en attente (held)</label>
      <label class="sub">Hypothèse (écrite avant les résultats) <textarea id="ab-hyp" rows="2" style="width:100%"></textarea></label>
      <p class="sub">${esc(D.critere)}</p>
      <div class="row" style="gap:8px"><button class="btn sm" id="ab-prev">Prévisualiser</button><button class="btn sm admin-only" id="ab-sub">Créer les tâches</button></div>`);
    paint(q('#se'), E.length ? E.map(e => h`<div style="padding:8px 0;border-bottom:1px solid var(--line)"><div class="row" style="justify-content:space-between"><span class="nm">${e.title}</span><span class="sub">${ago(e.created)} · ${raw(pill('warn', 'hypothèse'))}${e.meta.confirmation_a_faire ? raw(' ' + pill('info', 'confirmation à planifier')) : ''}</span></div>
      <div class="sub">${e.hypothesis}</div>${e.meta.artificiel.length ? h`<div class="sub"><b>Artificiel :</b> ${e.meta.artificiel.join(' · ')}</div>` : ''}${e.meta.avertissements.length ? h`<div class="sub warn">${e.meta.avertissements.join(' · ')}</div>` : ''}
      <div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>État</th><th>A (base)</th><th>B</th><th>B seul / A seul</th><th>p McNemar</th><th>Validité</th><th></th></tr></thead><tbody>${e.tasks.map(t => h`<tr><td class="sub">${t.name}</td><td>${t.status}</td><td>${pct(t.a_wins, t.n)}</td><td>${pct(t.b_wins, t.n)}</td><td>${t.b_only ?? '—'} / ${t.a_only ?? '—'}</td><td>${t.p == null ? '—' : t.p.toFixed(3)}</td><td>${raw(t.valide == null ? pill('', 'en attente') : t.valide ? pill('ok', 'paramètres vérifiés') : pill('err', 'non valide'))}</td><td>${e.meta.confirmation_a_faire && t.status === 'succeeded' ? h`<button class="btn sm admin-only" data-confirm="${e.id}" data-task="${t.id}">Confirmer ce bras</button>` : ''}</td></tr>`).join('')}</tbody></table></div></div>`).join('') : String(empty('Aucune expérience Studio.', 'flask')));
    const F = D.fixture; paint(q('#sf'), F ? h`<p class="sub">${F.protocole}</p><div class="tbl-wrap"><table class="t"><thead><tr><th>Agent</th><th>Victoires</th><th>Progression moy.</th></tr></thead><tbody><tr><td class="mono">A ${F.A.variant}</td><td>${pct(F.A.wins, F.n)}</td><td>${F.A.progress}</td></tr><tr><td class="mono">B ${F.B.variant}</td><td>${pct(F.B.wins, F.n)}</td><td>${F.B.progress}</td></tr></tbody></table></div><p class="sub">B seul ${F.b_only} · A seul ${F.a_only} · p = ${F.p} · ${F.conclusion}</p>`.s : String(empty('Aucun résultat réel enregistré.', 'info')));
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  function preview(r) {
    if (r.cartes_source) { paint(q('#so'), h`<p>Scénario valide : ${r.parties} partie(s) par agent · ${JSON.stringify(r.params)}</p>${r.artificiel.length ? h`<p>${raw(pill('warn', 'ARTIFICIEL'))} ${r.artificiel.join(' · ')}</p>` : ''}${r.avertissements.map(w => h`<p class="sub warn">${w}</p>`)}`.s); return }
    const s = r.resume; paint(q('#so'), h`<p><b>${r.experiment?.title || ''}</b> · ${s.taches} tâche(s), ${s.parties_totales} parties au total · phases ${s.phases.join(', ')} · puissance ESTIMÉE (Δ = 10 pts) ${s.puissance?.puissance ?? '—'} sur ${s.puissance?.n_dev} parties</p>${s.artificiel.length ? h`<p>${raw(pill('warn', 'ARTIFICIEL'))} ${s.artificiel.join(' · ')}</p>` : ''}${s.avertissements.map(w => h`<p class="sub warn">${w}</p>`)}
      <div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>Graine</th><th>Protocole</th><th>Paramètres B</th></tr></thead><tbody>${(r.tasks || []).map(t => h`<tr><td class="sub">${t.name}</td><td class="mono">${t.params.seed0}</td><td class="mono sub">${t.params.maps} · ${t.params.difficulties} · bots ${t.params.bots} · ×${t.params.per} · ${t.params.max_steps} déc.</td><td class="mono sub">${JSON.stringify(t.params.agent_b_params)}</td></tr>`)}</tbody></table></div>${r.created ? h`<p class="ok">${r.created.length} tâche(s) créée(s), ${r.duplicates.length} doublon(s) ignoré(s).</p>` : ''}`.s);
  }
  async function call(path, b) { try { const r = await api(path, b); preview(r); if (r.created) { toast('Tâches créées.', 'ok'); load() } } catch (e) { paint(q('#so'), `<p class="err">${esc(e.message)}</p>`) } }
  root.addEventListener('click', async e => {
    try {
      if (e.target.closest('#sc-val')) { const sc = scenario(); if (!sc) return toast('Choisissez au moins une carte.', 'err'); call('/api/v1/x/strategy/validate', { scenario: sc }) }
      else if (e.target.closest('#ab-prev')) call('/api/v1/x/strategy/plan', body(false));
      else if (e.target.closest('#ab-sub')) { const b = body(true); if (await confirmDialog({ title: 'Créer les tâches du plan ?', text: 'Les tâches paired_eval exigent un bundle dont le runner transmet les paramètres par agent. Le protocole (graines, critère) est figé maintenant.', ok: 'Créer' })) call('/api/v1/x/strategy/plan', b) }
      else { const c = e.target.closest('[data-confirm]'); if (c) { const ex = D.experiments.find(x => x.id === c.dataset.confirm); const t = ex && ex.tasks.find(x => x.id === c.dataset.task); const arm = t && t.arm; if (!arm) return toast('Paramètres du bras indisponibles.', 'err'); const b = { arm, base: ex.meta.base.split('@')[0], seeds: { ...D.default_seeds, ...ex.meta.seeds }, submit: true, held: true }; if (ex.meta.scenario) b.scenario = ex.meta.scenario; if (await confirmDialog({ title: 'Planifier la confirmation de ce bras ?', text: 'Confirmation sur graines indépendantes + contrôle d’oubli. Choisir un bras après avoir vu les résultats dev : seul ce test indépendant compte.', ok: 'Planifier' })) call('/api/v1/x/strategy/confirm', b) } }
    } catch (x) { toast(x.message, 'err') }
  });
  load(); let t = null; return { update(w) { if (['refresh'].includes(w)) { clearTimeout(t); t = setTimeout(load, 1500) } }, destroy() { clearTimeout(t) } };
}
