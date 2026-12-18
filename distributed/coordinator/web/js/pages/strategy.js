/* Stratégie (Strategy Studio, catégorie 08) : variantes déclaratives et versionnées du professeur, éditeur de scénario borné à ce que l'environnement accepte,
   générateur d'ablations A/B et factorielles → tâches paired_eval appariées (dev, confirmation indépendante, contrôle d'oubli). Tout vient de /api/v1/x/strategy ;
   aucune variante n'est présentée comme meilleure : statut « hypothèse » tant qu'une confirmation indépendante n'est pas significative. */
import { api, session } from '../api.js';
import { h, raw, esc, ago, toast, paint, plural } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty } from './shared.js';

const pill = (k, l) => `<span class="badge ${k}">${esc(l)}</span>`;
const js = o => esc(JSON.stringify(o));
const pct = (k, n) => n ? `${k}/${n} (${Math.round(100 * k / n)} %)` : 'Aucune';

export function mount(root) {
  root.innerHTML = `<div class="mo-w mo-x"><div class="kpis mo-kpis" id="sk"></div>
  <h2 class="mo-sec">Variantes du professeur</h2><div class="card cr-list" id="sv"></div><div id="sn"></div>
  <h2 class="mo-sec">Scénario</h2><div class="card mo-form" id="ss"></div>
  <h2 class="mo-sec">Plan d'ablation</h2><div class="card mo-form" id="sp"></div>
  <h2 class="mo-sec">Aperçu</h2><div class="card" id="so">${empty('Validez un scénario ou prévisualisez un plan', 'info')}</div>
  <h2 class="mo-sec">Expériences du studio</h2><div id="se"></div>
  <h2 class="mo-sec">Résultat réel enregistré</h2><div class="card" id="sf"></div></div>`;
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
    paint(q('#sk'), `<div class="kpi"><span class="l">Variantes</span><span class="v">${V.length}</span><span class="s">${V.filter(v => v.statut === 'hypothese').length} en hypothèse</span></div>
      <div class="kpi"><span class="l">Expériences</span><span class="v">${E.length}</span><span class="s">${E.reduce((n, e) => n + e.tasks.length, 0)} tâches de comparaison</span></div>
      <div class="kpi"><span class="l">Cartes</span><span class="v">${D.maps.length}</span></div>
      <div class="kpi"><span class="l">Parties enregistrées</span><span class="v">${D.fixture ? D.fixture.n : 'Aucune'}</span></div>`);
    paint(q('#sv'), V.map(v => h`<div class="cr-row mo-lot"><span class="mr-t"><b>${v.titre}</b><span class="mono">${v.id}@${v.version}</span><span>${v.hypothese}${v.limites ? ' · ' + v.limites : ''}</span></span>${raw(v.statut === 'reference' ? pill('info', 'référence') : pill('warn', 'hypothèse'))}</div>`).join(''));
    paint(q('#sn'), '');
    paint(q('#ss'), `<label class="f">Cartes, de 1 à 6 <select id="sc-maps" multiple size="6">${D.maps.map(m => `<option value="${esc(m)}" ${['Europe', 'Pangaea'].includes(m) ? 'selected' : ''}>${esc(m)}${D.priority_maps.includes(m) ? ' ★' : ''}</option>`).join('')}</select></label>
      <div class="mo-steps">${D.difficulties.map(d => `<label class="mo-ck"><input type="checkbox" name="sc-d" value="${d}" ${d === 'Easy' ? 'checked' : ''}> ${d}</label>`).join('')}</div>
      <div class="mo-fields"><label class="f">Bots <input id="sc-bots" value="8,12"></label><label class="f">Nations <select id="sc-nat"><option>default</option><option>disabled</option></select></label>
      <label class="f">Parties par configuration <input id="sc-per" type="number" min="1" max="8" value="1"></label><label class="f">Budget en décisions <input id="sc-bud" type="number" min="50" max="1500" value="1500"></label>
      <label class="f mo-wide">Handicap initial <select id="sc-hand"><option value="">Aucun</option><option value="smallest">Spawn sur la plus petite masse (artificiel)</option><option value="random">Spawn aléatoire (artificiel)</option></select></label></div>
      <button class="btn" type="button" id="sc-val">Valider le scénario</button>`);
    paint(q('#sp'), `<div class="mo-fields"><label class="f mo-wide">Plan <select id="ab-design"><option value="ab">A/B : dev, confirmation et oubli</option><option value="factorial">Factorielle : dev seulement</option></select></label>
      <label class="f">Base <select id="ab-base">${V.map(v => `<option value="${esc(v.id)}">${esc(v.id)}@${esc(v.version)}</option>`).join('')}</select></label>
      <label class="f">Variante B <select id="ab-var">${V.filter(v => v.statut !== 'reference').map(v => `<option value="${esc(v.id)}">${esc(v.id)}@${esc(v.version)}</option>`).join('')}</select></label></div>
      <label class="f">Facteurs de la factorielle, en JSON <textarea id="ab-fac" rows="2" class="mono">{"reserve":[0.3,0.45],"finish_small_tiles":[0,0.25]}</textarea></label>
      <div class="mo-fields"><label class="f">Graines dev <input id="sd-dev" type="number" value="${D.default_seeds.dev}"></label><label class="f">Graines confirmation <input id="sd-conf" type="number" value="${D.default_seeds.confirmation}"></label><label class="f">Graines oubli <input id="sd-oubli" type="number" value="${D.default_seeds.oubli}"></label><label class="f">Moteurs <input id="ab-envs" type="number" min="1" max="16" value="4"></label></div>
      <label class="mo-ck"><input type="checkbox" id="ab-usesc"> Utiliser le scénario ci-dessus</label><label class="mo-ck"><input type="checkbox" id="ab-held" checked> Créer en attente</label>
      <label class="f">Hypothèse, écrite avant les résultats <textarea id="ab-hyp" rows="2"></textarea></label>
      <div class="mo-acts mo-wrap"><button class="btn" type="button" id="ab-prev">Prévisualiser</button><button class="btn pri admin-only" type="button" id="ab-sub">Créer les tâches</button></div>`);
    paint(q('#se'), E.length ? E.map(e => h`<article class="card mo-card mo-exp"><div class="mo-head"><div class="mo-ht"><div class="mo-tr"><b class="mo-title">${e.title}</b><span class="mo-time">${ago(e.created)}</span></div><p class="mo-st">${raw(pill('warn', 'hypothèse'))}${e.meta.confirmation_a_faire ? raw(pill('info', 'confirmation à planifier')) : ''}</p></div></div>
      <p class="sub">${e.hypothesis}</p>${e.meta.artificiel.length ? h`<p class="sub"><b>Artificiel :</b> ${e.meta.artificiel.join(' · ')}</p>` : ''}${e.meta.avertissements.length ? h`<p class="sub warn">${e.meta.avertissements.join(' · ')}</p>` : ''}
      ${e.tasks.map(t => h`<div class="mo-tk"><div class="mo-line"><span class="sub">${t.name}</span><span>${t.status}</span></div><div class="mo-nums"><span>A ${pct(t.a_wins, t.n)}</span><span>B ${pct(t.b_wins, t.n)}</span><span>B seul ${t.b_only ?? 0}</span><span>A seul ${t.a_only ?? 0}</span><span>p ${t.p == null ? '—' : t.p.toFixed(3)}</span>${raw(t.valide == null ? pill('', 'en attente') : t.valide ? pill('ok', 'paramètres vérifiés') : pill('err', 'non valide'))}</div>${e.meta.confirmation_a_faire && t.status === 'succeeded' ? h`<button class="btn sm admin-only" type="button" data-confirm="${e.id}" data-task="${t.id}">Confirmer ce bras</button>` : ''}</div>`)}</article>`).join('') : String(empty('Aucune expérience Studio', 'flask')));
    const F = D.fixture; paint(q('#sf'), F ? h`<dl class="facts mo-kv"><dt>Agent A</dt><dd><span class="mono">${F.A.variant}</span> · ${pct(F.A.wins, F.n)} · progression ${F.A.progress}</dd><dt>Agent B</dt><dd><span class="mono">${F.B.variant}</span> · ${pct(F.B.wins, F.n)} · progression ${F.B.progress}</dd><dt>B seul · A seul</dt><dd>${F.b_only} · ${F.a_only}</dd><dt>p</dt><dd>${F.p}</dd><dt>Conclusion</dt><dd>${F.conclusion}</dd></dl>`.s : String(empty('Aucun résultat enregistré', 'info')));
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  function preview(r) {
    if (r.cartes_source) { paint(q('#so'), h`<p>Scénario valide : ${plural(r.parties, 'partie')} par agent · ${JSON.stringify(r.params)}</p>${r.artificiel.length ? h`<p>${raw(pill('warn', 'ARTIFICIEL'))} ${r.artificiel.join(' · ')}</p>` : ''}${r.avertissements.map(w => h`<p class="sub warn">${w}</p>`)}`.s); return }
    const s = r.resume; paint(q('#so'), h`<p><b>${r.experiment?.title || ''}</b> · ${plural(s.taches, 'tâche')}, ${plural(s.parties_totales, 'partie')} au total · phases ${s.phases.join(', ')} · puissance ESTIMÉE (Δ = 10 pts) ${s.puissance?.puissance ?? 'inconnue'} sur ${s.puissance?.n_dev} parties</p>${s.artificiel.length ? h`<p>${raw(pill('warn', 'ARTIFICIEL'))} ${s.artificiel.join(' · ')}</p>` : ''}${s.avertissements.map(w => h`<p class="sub warn">${w}</p>`)}
      <div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>Graine</th><th>Protocole</th><th>Paramètres B</th></tr></thead><tbody>${(r.tasks || []).map(t => h`<tr><td class="sub">${t.name}</td><td class="mono">${t.params.seed0}</td><td class="mono sub">${t.params.maps} · ${t.params.difficulties} · bots ${t.params.bots} · ×${t.params.per} · ${t.params.max_steps} déc.</td><td class="mono sub">${JSON.stringify(t.params.agent_b_params)}</td></tr>`)}</tbody></table></div>${r.created ? h`<p class="ok">${plural(r.created.length, 'tâche créée', 'tâches créées')}, ${plural(r.duplicates.length, 'doublon ignoré', 'doublons ignorés')}.</p>` : ''}`.s);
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
