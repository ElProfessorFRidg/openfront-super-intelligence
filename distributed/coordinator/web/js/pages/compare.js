/* Résultats : évaluations (cartes), duels (comparaisons appariées : McNemar exact, écart B − A), classement (Bradley-Terry / Elo), courbes d'entraînement, carnet, qualité et coût, parties évaluées.
   Règle d'intégrité : seules des évaluations de MÊME protocole sont rapprochées ; ce qui manque est écrit « indisponible », jamais remplacé par zéro. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, dur, toast, taskTitle } from '../util.js';
import { multiLine, SERIES, exportChart, scatter } from '../charts.js';
import { wilson, mcnemarExact, pairedDiff, ema, mean, protocolKey, toCsv, parseProtocol, filterProtocols, paretoFront, tableSvg, heatFill, sprt } from '../stats.js';
import { empty, METRIC_FR, metricLabel, fmtMetric } from './shared.js';
import { createTask } from '../operator.js';

const ui = { gameA: '', gameB: '', gmax: 150, nk: '', nr: '', nq: '', nfix: 0, tab: 'curves', sel: new Set(), metric: '', smooth: 1, proto: '', group: '', difficulty: 'ALL', seed: '', cost: 'total' };
const TABS = ['curves', 'evals', 'paired', 'games', 'league', 'pareto', 'notes'];
const DIFFS = ['Easy', 'Medium', 'Hard', 'Impossible', 'ALL'], DN = { Easy: 'Facile', Medium: 'Moyen', Hard: 'Difficile', Impossible: 'Impossible', ALL: 'Toutes' };
const GROUP_FR = { heldout: 'Cartes de validation' }, KIND_FR = { general: 'Général', comparaison: 'Comparaison', protocole: 'Protocole', tache: 'Tâche', modele: 'Modèle', campagne: 'Campagne' };
const sg = (v, n = 4) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: n }).format(v);
const nb = '\u00a0';
let TASKS = [];
const protoLabel = k => { const o = parseProtocol(k), ds = String(o.difficulties || '').split(',').map(d => DN[d] || d).join(', '); return `${GROUP_FR[o.maps] || o.maps} · ${ds} · ${o.per} par carte · ${o.bots} bots · graine ${o.seed0}${o.sample === 'true' ? ' · échantillonné' : ''}` };
const pc = (v, d = 1) => v == null ? 'indisponible' : (v * 100).toFixed(d).replace('.', ',') + nb + '%';
const pcp = p => p == null ? 'indisponible' : Math.round(p * 100) + nb + '%';
const pval = p => p < 1e-3 ? 'p < 0,001' : 'p = ' + p.toFixed(3).replace('.', ',');
/* Écart vu du gagnant : « Professeur + 58,3 pt », jamais un nombre négatif pour celui qui gagne. d = B moins A. */
const gapWho = (d, la, lb) => d > 0 ? lb : d < 0 ? la : '';
const gapTxt = (d, la, lb) => d == null ? 'indisponible' : d === 0 ? 'Égalité' : gapWho(d, la, lb) + ' + ' + (Math.abs(d) * 100).toFixed(1).replace('.', ',') + nb + 'pt';
const pt1 = v => v == null ? 'indisponible' : (v >= 0 ? '+' : '') + (v * 100).toFixed(1).replace('.', ',') + nb + 'pt';
function download(name, text, type = 'text/csv') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000) }
/** Nom lisible d'un agent : professeur, aléatoire, tâche source (par son nom) ou modèle (empreinte courte). */
const tname = id => { const t = tasks_().find(x => x.id === id); return t ? taskTitle(t) : 'Tâche sans nom' };
const tasks_ = () => TASKS;
export const agentLabel = (t, which = 'agent', tasks = TASKS) => {
  const a = t.params?.[which]; if (a == null) return taskTitle(t); if (typeof a === 'string') return a === 'teacher' ? 'Professeur' : a === 'random' ? 'Aléatoire' : 'Modèle ' + a.slice(0, 8);
  if (a.from_task) return tasks.find(x => x.id === a.from_task)?.name || 'Modèle d’une tâche'; if (a.sha) return 'Modèle ' + a.sha.slice(0, 8); return taskTitle(t);
};
const label = (t, which = 'agent') => agentLabel(t, which, TASKS);
/** Intervalle à afficher : celui du serveur s'il est informatif, sinon Wilson sur les effectifs réels (un [0, 1] n'informe rien). */
const ciOf = c => c.ic95 && !(c.ic95[0] === 0 && c.ic95[1] === 1) ? c.ic95 : wilson(c.victoires, c.parties);
const ciTxt = ci => ci?.[0] == null ? 'intervalle indisponible' : Math.round(ci[0] * 100) + ' à ' + Math.round(ci[1] * 100) + nb + '%';
const shade = p => p == null ? 'transparent' : `color-mix(in srgb, var(--acc) ${Math.round(p * 45)}%, var(--card-solid))`;
/** Tableaux empilés sur téléphone : copie l'en-tête de colonne dans chaque cellule (`data-l`). */
export function stackTables(root) {
  root.querySelectorAll('table.t:not(.rs-keep)').forEach(t => { t.classList.add('rs-stack'); const hs = [...t.querySelectorAll('thead th')].map(x => x.textContent.trim()); t.querySelectorAll('tbody tr').forEach(tr => [...tr.children].forEach((td, i) => { if (td.colSpan === 1 && hs[i] != null) td.dataset.l = hs[i] })) });
}
const sec = (title, tools = '') => h`<div class="card-h"><h2>${title}</h2>${raw(tools)}</div>`;

export function mount(root, params) {
  const t0 = params?.get?.('t'); if (TABS.includes(t0)) ui.tab = t0;
  root.innerHTML = `<div class="rs-ct" id="ct" role="group" aria-label="Vue" aria-hidden="true"><button data-t="curves" tabindex="-1">Courbes</button><button data-t="evals" tabindex="-1">Évaluations</button><button data-t="paired" tabindex="-1">Duels</button><button data-t="games" tabindex="-1">Parties évaluées</button><button data-t="league" tabindex="-1">Classement</button><button data-t="pareto" tabindex="-1">Qualité et coût</button><button data-t="notes" tabindex="-1">Carnet</button></div>
    <button class="btn pri pill-big admin-only rs-new" id="mkeval" type="button">${icon('flask')}Créer une évaluation</button><div id="cv" class="rs-v"></div>`;
  root.classList.add('rs'); const q = s => root.querySelector(s); let tasks = [], busy = 0;
  const syncTab = () => q('#ct').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === ui.tab));
  async function load() { try { tasks = await api('/api/v1/tasks?limit=500'); state.tasks = tasks; TASKS = tasks } catch (e) { q('#cv').innerHTML = `<p class="err">${esc(e.message)}</p>`; return } draw() }
  function bindImg(base) { root.querySelectorAll('button[data-img]').forEach(b => b.onclick = async () => { const el = q('#' + b.dataset.for), r = el && await exportChart(el, b.dataset.img, base); if (!r) return toast('Export impossible : graphique vide.'); const a = document.createElement('a'); a.href = URL.createObjectURL(r.blob); a.download = r.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000) }) }
  const after = () => { stackTables(root) };
  function draw() { syncTab(); const v = ++busy; Promise.resolve(({ curves, evals, paired, games, league, pareto, notes })[ui.tab](v)).then(after, e => { q('#cv').innerHTML = `<p class="err">${esc(e.message)}</p>` }) }
  const openTab = t => { ui.tab = t; if (location.hash.startsWith('#/comparateur')) location.hash = '#/comparateur?t=' + t; else draw() };
  const onHash = () => { if (!location.hash.startsWith('#/comparateur')) return; const t = new URLSearchParams(location.hash.split('?')[1] || '').get('t'); if (TABS.includes(t) && t !== ui.tab) { ui.tab = t; draw() } };
  addEventListener('hashchange', onHash);
  q('#mkeval').onclick = () => createTask('', state.console?.presets?.eval ? { preset: 'eval' } : {}).catch(e => toast(e.message, 'err'));
  /* ---------- courbes ---------- */
  async function curves(v) {
    const cand = tasks.filter(t => ['ppo_train', 'synthetic'].includes(t.kind) && t.status !== 'cancelled').slice(0, 60);
    if (!cand.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune tâche d’entraînement avec des métriques.', 'pulse')}</section>`; return }
    for (const id of [...ui.sel]) if (!cand.some(t => t.id === id)) ui.sel.delete(id);
    if (!ui.sel.size) cand.filter(t => ['running', 'succeeded'].includes(t.status)).slice(0, 2).forEach(t => ui.sel.add(t.id));
    const sel = cand.filter(t => ui.sel.has(t.id)); const data = await Promise.all(sel.map(t => api('/api/v1/tasks/' + encodeURIComponent(t.id) + '/metrics?n=800').catch(() => [])));
    if (v !== busy) return;
    const keys = [...new Set(data.flat().flatMap(r => Object.keys(r).filter(k => typeof r[k] === 'number' && !['t', 'seq', 'update', 'step'].includes(k))))];
    if (!keys.includes(ui.metric)) ui.metric = keys.find(k => /winrate|score|return|reward/i.test(k)) || keys[0] || '';
    const mlab = k => metricLabel(k), fm = x => fmtMetric(ui.metric, x);
    const series = sel.map((t, i) => { const rows = data[i].map((r, j) => [r.update ?? r.step ?? j, r[ui.metric]]).filter(p => typeof p[1] === 'number'); const sm = ema(rows.map(p => p[1]), ui.smooth); return { id: t.id, name: taskTitle(t), pts: rows.map((p, j) => [p[0], sm[j]]), raw: rows.map(p => p[1]) } });
    q('#cv').innerHTML = String(h`<section class="card">${sec('Courbes d’entraînement')}
      <div class="ff"><label class="f">Métrique<select id="mm">${keys.map(k => h`<option value="${k}" ${k === ui.metric ? raw('selected') : ''}>${mlab(k)}</option>`)}</select></label><label class="f">Lissage<select id="sm"><option value="1" ${ui.smooth === 1 ? raw('selected') : ''}>Aucun</option>${[5, 10, 20].map(w => h`<option value="${w}" ${ui.smooth === w ? raw('selected') : ''}>Fenêtre de ${w}</option>`)}</select></label></div>
      <div class="rs-chips" id="pick">${cand.map(t => { const i = [...ui.sel].indexOf(t.id); return h`<label class="rs-chip ${ui.sel.has(t.id) ? 'on' : ''}"><input type="checkbox" value="${t.id}" ${ui.sel.has(t.id) ? raw('checked') : ''}>${i >= 0 ? raw(`<span class="rs-sw" style="color:${SERIES[i % 8][0]}">━</span>`) : ''}${taskTitle(t)}</label>` })}</div>
      ${series.some(s => s.pts.length) ? h`<div class="chart rs-chart" id="mc"></div>${ui.smooth > 1 ? h`<p class="sub">Courbe lissée, valeurs du tableau brutes.</p>` : ''}` : empty('Aucune métrique remontée pour la sélection.', 'pulse')}
      ${series.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>Points</th><th>Dernier</th><th>Meilleur</th><th>Moyenne</th></tr></thead><tbody>${series.map((s, i) => h`<tr><td><span style="color:${SERIES[i % 8][0]}">━</span> ${s.name}</td><td>${s.raw.length}</td><td>${s.raw.length ? fm(s.raw.at(-1)) : 'indisponible'}</td><td>${s.raw.length ? fm(Math.max(...s.raw)) : 'indisponible'}</td><td>${s.raw.length ? fm(mean(s.raw)) : 'indisponible'}</td></tr>`)}</tbody></table></div>` : ''}
      <div class="row"><button class="btn sm" id="xc">${icon('down')}Exporter CSV</button><button class="btn sm" data-img="svg" data-for="mc">Graphique SVG</button><button class="btn sm" data-img="png" data-for="mc">Graphique PNG</button></div></section>`);
    const mc = q('#mc'); if (mc) multiLine(mc, series.map(s => ({ name: s.name, pts: s.pts })), { xLabel: 'étape' }); bindImg('courbes-' + (ui.metric || 'metrique'));
    q('#mm')?.addEventListener('change', e => { ui.metric = e.target.value; draw() }); q('#sm')?.addEventListener('change', e => { ui.smooth = +e.target.value; draw() });
    q('#pick').onchange = e => { if (e.target.checked) { if (ui.sel.size >= 8) { e.target.checked = false; toast('8 courbes au maximum.'); return } ui.sel.add(e.target.value) } else ui.sel.delete(e.target.value); draw() };
    q('#xc')?.addEventListener('click', () => download('courbes.csv', toCsv(series.flatMap(s => s.pts.map((p, j) => ({ tache: s.id, metrique: ui.metric, x: p[0], valeur_affichee: p[1], valeur_brute: s.raw[j], lissage: ui.smooth }))), ['tache', 'metrique', 'x', 'valeur_brute', 'valeur_affichee', 'lissage'])));
  }
  /* ---------- évaluations ---------- */
  function evals(v) {
    const ev = tasks.filter(t => t.kind === 'eval' && t.status === 'succeeded' && t.result?.by_difficulty);
    if (!ev.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune évaluation terminée.', 'flask')}</section>`; return }
    const byProto = new Map(); for (const t of ev) { const k = protocolKey(t.params); (byProto.get(k) || byProto.set(k, []).get(k)).push(t) }
    const allProtos = [...byProto.keys()].sort((a, b) => byProto.get(b).length - byProto.get(a).length), seeds = [...new Set(allProtos.map(k => parseProtocol(k).seed0))].sort();
    if (ui.seed && !seeds.includes(ui.seed)) ui.seed = ''; const protos = filterProtocols(allProtos, { seed0: ui.seed }); if (!byProto.has(ui.proto) || !protos.includes(ui.proto)) ui.proto = protos[0];
    const rows = byProto.get(ui.proto), groups = [...new Set(rows.flatMap(t => Object.keys(t.result.by_difficulty)))]; if (!groups.includes(ui.group)) ui.group = groups.includes('heldout') ? 'heldout' : groups[0];
    const cell = (t, d) => { const c = t.result.by_difficulty?.[ui.group]?.[d]; return c ? { n: c.parties, k: c.victoires, p: c.taux, ci: ciOf(c) } : null };
    const ranked = rows.map(t => ({ t, all: cell(t, 'ALL') })).sort((a, b) => (b.all?.p ?? -1) - (a.all?.p ?? -1));
    const multi = allProtos.length > 1 || seeds.length > 1 || groups.length > 1;
    q('#cv').innerHTML = String(h`<details class="card rs-filt" ${multi ? raw('open') : ''}><summary><span>Protocole</span><span class="k">${protoLabel(ui.proto)}</span></summary>
      <div class="ff"><label class="f">Graine de départ<select id="sd"><option value="">Toutes (${seeds.length})</option>${seeds.map(s => h`<option ${s === ui.seed ? raw('selected') : ''}>${s}</option>`)}</select></label><label class="f">Protocole<select id="pr">${protos.map(k => h`<option value="${k}" ${k === ui.proto ? raw('selected') : ''}>${byProto.get(k).length} éval. · ${protoLabel(k)}</option>`)}</select></label><label class="f">Cartes<select id="gr">${groups.map(g => h`<option value="${g}" ${g === ui.group ? raw('selected') : ''}>${GROUP_FR[g] || g}</option>`)}</select></label></div></details>
      ${ranked.map(({ t, all }) => h`<article class="card rs-ev"><div class="rs-evh"><a href="#/taches/${encodeURIComponent(t.id)}">${t.name || label(t)}</a><span class="k">${ago(t.updated)}</span></div>
        <div class="rs-big"><strong>${all ? pcp(all.p) : 'indisponible'}</strong>${all ? h`<span class="k">${all.k}/${all.n} victoires · ${ciTxt(all.ci)}</span>` : ''}</div>
        ${DIFFS.slice(0, 4).map(d => { const c = cell(t, d); return c ? h`<div class="gauge"><span class="mut">${DN[d]}</span><div class="bar"><i style="width:${(c.p * 100).toFixed(1)}%"></i></div><b>${c.k}/${c.n}</b></div>` : '' })}</article>`)}
      <section class="card rs-mat">${sec('Taux par difficulté')}
      <div class="tbl-wrap"><table class="t rs-keep"><thead><tr><th>Agent</th>${DIFFS.map(d => h`<th>${DN[d]}</th>`)}<th>Parties</th></tr></thead><tbody>${ranked.map(({ t, all }) => h`<tr><td><a href="#/taches/${encodeURIComponent(t.id)}"><b>${ranked.filter(x => label(x.t) === label(t)).length > 1 ? (t.name || label(t)) : label(t)}</b></a></td>${DIFFS.map(d => { const c = cell(t, d); return c ? raw(`<td class="rs-hm" style="background:${shade(c.p)}" title="${esc(c.k + '/' + c.n + ' victoires · ' + ciTxt(c.ci))}"><b>${esc(pcp(c.p))}</b><span class="k">${esc(c.k + '/' + c.n)}</span></td>`) : raw('<td class="dim" title="Non évalué à cette difficulté">indisponible</td>') })}<td>${all ? all.n : 'indisponible'}</td></tr>`)}</tbody></table></div>
      <div class="row"><button class="btn sm" id="xe">${icon('down')}Exporter CSV</button><button class="btn sm" id="xj">Exporter JSON</button><button class="btn sm" data-img="svg" data-for="hm">Heatmap SVG</button><button class="btn sm" data-img="png" data-for="hm">Heatmap PNG</button></div><div id="hm" hidden></div></section>`);
    q('#hm').innerHTML = tableSvg({ title: 'Taux de victoire par difficulté · ' + (GROUP_FR[ui.group] || ui.group), cols: DIFFS.map(d => DN[d]), note: 'Protocole : ' + protoLabel(ui.proto) + ' · intervalle de Wilson à 95 % dans le CSV et le JSON',
      rows: ranked.map(({ t }) => ({ head: label(t), sub: taskTitle(t), cells: DIFFS.map(d => { const c = cell(t, d); return c ? { text: pc(c.p, 0), sub: c.k + '/' + c.n, fill: heatFill(c.p) } : null }) })) }); bindImg('heatmap-' + ui.group);
    q('#sd').onchange = e => { ui.seed = e.target.value; draw() }; q('#pr').onchange = e => { ui.proto = e.target.value; draw() }; q('#gr').onchange = e => { ui.group = e.target.value; draw() };
    const flat = ranked.flatMap(({ t }) => DIFFS.map(d => { const c = cell(t, d); return { tache: t.id, agent: label(t), protocole: ui.proto, groupe: ui.group, difficulte: d, parties: c?.n, victoires: c?.k, taux: c?.p, ic95_bas: c?.ci?.[0], ic95_haut: c?.ci?.[1] } }));
    q('#xe').onclick = () => download('evaluations.csv', toCsv(flat, ['tache', 'agent', 'protocole', 'groupe', 'difficulte', 'parties', 'victoires', 'taux', 'ic95_bas', 'ic95_haut'])); q('#xj').onclick = () => download('evaluations.json', JSON.stringify(flat, null, 1), 'application/json');
  }
  /* ---------- duels (comparaisons appariées) ---------- */
  async function paired(v) {
    const exps = [...new Set(tasks.filter(t => t.kind === 'paired_eval').map(t => t.experiment_id))];
    if (!exps.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucun duel terminé.', 'flask')}</section>`; return }
    const [aggs, sp] = await Promise.all([Promise.all(exps.map(e => api('/api/v1/aggregate/' + encodeURIComponent(e)).then(g => [e, g]).catch(() => [e, {}]))), api('/api/v1/x/sequential/protocols').catch(() => ({ protocols: [] }))]); if (v !== busy) return;
    const protoOf = c => sp.protocols.find(x => x.ref === c.eid + '|' + c.key);
    const cards = [];
    for (const [eid, groups] of aggs) for (const [key, g] of Object.entries(groups)) {
      const t = tasks.find(x => x.experiment_id === eid && x.kind === 'paired_eval'), n = g.n || 0, A = g.a_wins || 0, B = g.b_wins || 0, d = pairedDiff(g.b_only || 0, g.a_only || 0, n), ca = wilson(A, n), cb = wilson(B, n), p = g.p_mcnemar_exact ?? mcnemarExact(g.b_only || 0, g.a_only || 0);
      cards.push({ eid, key, g, n, A, B, d, ca, cb, p, t, la: t ? label(t, 'agent_a') : 'Agent A', lb: t ? label(t, 'agent_b') : 'Agent B' });
    }
    await Promise.all(cards.map(async c => { c.st = await api('/api/v1/x/reports/strata/' + encodeURIComponent(c.eid) + '/' + encodeURIComponent(c.key)).catch(() => null) })); if (v !== busy) return;
    const verdict = c => !c.n ? 'En attente de résultats' : c.p < .05 && c.d.d != null && c.d.d !== 0 ? (c.d.d > 0 ? c.lb : c.la) + ' meilleur' : 'Écart non établi';
    q('#cv').innerHTML = String(h`${cards.map((c, i) => h`<section class="card rs-duel"><div class="rs-evh"><b class="rs-t">${c.t?.name || c.la + ' contre ' + c.lb}</b><span class="badge ${c.g.complete ? 'ok' : 'warn'}">${c.g.complete ? 'Complet' : c.g.done + '/' + c.g.shards + ' lots'}</span></div>
      <div class="rs-verdict">${verdict(c)}</div><div class="k">${c.n} paires · ${pval(c.p)}${(c.g.machines || []).length ? ' · ' + c.g.machines.join(', ') : ''}</div>
      ${c.g.warning ? h`<div class="alert al-warning">${c.g.warning}</div>` : ''}
      <div class="rs-n"><div class="kpi"><span class="l">${c.la}</span><span class="v">${pc(c.n ? c.A / c.n : null, 1)}</span><span class="s">${c.A}/${c.n} · ${ciTxt(c.ca)}</span></div><div class="kpi"><span class="l">${c.lb}</span><span class="v">${pc(c.n ? c.B / c.n : null, 1)}</span><span class="s">${c.B}/${c.n} · ${ciTxt(c.cb)}</span></div>
        <div class="kpi"><span class="l">Écart</span><span class="v ${c.p < .05 && c.d.d ? 'ok' : ''}">${(c.g.b_only || 0) + (c.g.a_only || 0) ? gapTxt(c.d.d, c.la, c.lb) : 'Aucun'}</span><span class="s">${(c.g.b_only || 0) + (c.g.a_only || 0) ? (c.d.d ? 'contre ' + (c.d.d > 0 ? c.la : c.lb) : '') + (c.d.lo == null || !c.d.d ? '' : ' · ' + pt1(c.d.d > 0 ? c.d.lo : -c.d.hi) + ' à ' + pt1(c.d.d > 0 ? c.d.hi : -c.d.lo)) : 'Aucune paire discordante'}</span></div></div>
      <div class="k">Paires discordantes : ${c.lb} seul gagne ${c.g.b_only || 0} · ${c.la} seul gagne ${c.g.a_only || 0}</div>
      ${c.st?.disponible ? h`<details><summary>Par carte et difficulté · ${c.st.n_apparie} paires</summary><div class="tbl-wrap"><table class="t"><thead><tr><th>Carte</th><th>Difficulté</th><th>Paires</th><th>${c.lb} seul / ${c.la} seul</th><th>Écart</th><th>p exact</th></tr></thead><tbody>${c.st.lignes.map(x => h`<tr><td>${x.carte}</td><td>${DN[x.difficulte] || x.difficulte}</td><td>${x.n}${x.faible_effectif ? ' (faible effectif)' : ''}</td><td>${x.b_only} / ${x.a_only}</td><td>${gapTxt(x.ecart_b_moins_a, c.la, c.lb)}</td><td>${x.p_mcnemar_exact < 1e-4 ? '< 0,0001' : x.p_mcnemar_exact.toFixed(4).replace('.', ',')}</td></tr>`)}</tbody></table></div></details>` : h`<div class="k">Par carte et difficulté : indisponible</div>`}
      ${seqBlock(c, protoOf(c), i)}
      <div class="row"><button class="btn sm" data-note="${c.eid}|${c.key}">Noter dans le carnet</button><button class="btn sm" data-rep="md" data-i="${i}">Rapport Markdown</button><button class="btn sm" data-rep="html" data-i="${i}">Rapport HTML</button></div></section>`)}
      <div class="row"><button class="btn sm" id="xp">${icon('down')}Exporter JSON</button></div>`);
    root.querySelectorAll('button[data-note]').forEach(b => b.onclick = () => { ui.nk = 'comparaison'; ui.nr = b.dataset.note; openTab('notes') });
    root.querySelectorAll('button[data-pre]').forEach(b => b.onclick = async () => {
      const f = id => +root.querySelector(`#${id}-${b.dataset.pre}`).value, c = cards[+b.dataset.pre];
      try { await api('/api/v1/x/sequential/preregister', { experiment: c.eid, group: c.key, alpha: f('sa'), beta: f('sb'), p1: f('sp'), max_discordant: f('sm') }); toast('Protocole préenregistré (définitif).', 'ok'); draw() } catch (e) { toast(e.message, 'err') } });
    root.querySelectorAll('button[data-rep]').forEach(b => b.onclick = async () => { const c = cards[+b.dataset.i]; try { const r = await api('/api/v1/x/reports/comparison/' + encodeURIComponent(c.eid) + '/' + encodeURIComponent(c.key)); const md = b.dataset.rep === 'md'; download('rapport-' + c.key + (md ? '.md' : '.html'), md ? r.markdown : r.html, md ? 'text/markdown' : 'text/html') } catch (e) { toast('Rapport impossible : ' + e.message) } });
    q('#xp')?.addEventListener('click', () => download('comparaisons-appariees.json', JSON.stringify(cards.map(c => ({ experience: c.eid, groupe: c.key, a: c.la, b: c.lb, paires: c.n, a_victoires: c.A, b_victoires: c.B, b_seul: c.g.b_only, a_seul: c.g.a_only, ecart_b_moins_a: c.d.d, ic95: [c.d.lo, c.d.hi], p_mcnemar_exact: c.p, complet: c.g.complete, avertissement: c.g.warning || null })), null, 1), 'application/json'));
  }

  /* ---------- protocole séquentiel (SPRT) : n'a de valeur QUE s'il est préenregistré avant de regarder ---------- */
  const DEC = { B_meilleur: ['ok', c => `Arrêt autorisé : ${c.lb} meilleur (borne haute franchie).`], pas_d_avantage: ['warn', c => `Arrêt autorisé : pas d’avantage de ${c.lb} au niveau préenregistré (borne basse franchie).`], continuer: ['', () => 'Continuer : aucun arrêt anticipé tant qu’aucune borne n’est franchie.'], tronque_non_concluant: ['warn', () => 'Troncature atteinte : non concluant, jamais une victoire.'] };
  function seqBlock(c, p, i) {
    if (!p) return h`<details><summary>Protocole séquentiel (SPRT) : non préenregistré</summary><div class="rs-sq"><div class="k">Sans préenregistrement, aucun arrêt anticipé : seul le p exact fait foi. Les valeurs sont définitives.</div>
      <div class="ff admin-only"><label class="f">α<input id="sa-${i}" type="number" step="0.01" value="0.05" inputmode="decimal"></label><label class="f">β<input id="sb-${i}" type="number" step="0.01" value="0.2" inputmode="decimal"></label><label class="f">p1 (${c.lb} gagne parmi les discordantes)<input id="sp-${i}" type="number" step="0.05" value="0.7" inputmode="decimal"></label><label class="f">Troncature (paires discordantes)<input id="sm-${i}" type="number" value="200" inputmode="numeric"></label></div>
      <button class="btn sm admin-only" data-pre="${i}">Préenregistrer le protocole</button></div></details>`;
    const r = sprt(c.g.b_only || 0, c.g.a_only || 0, p.protocole), [k, txt] = DEC[r.decision], pr = p.protocole, f3 = x => x.toFixed(3).replace('.', ',');
    return h`<details open><summary>Protocole séquentiel (SPRT) <span class="badge ${k}">${r.decision.replaceAll('_', ' ')}</span></summary><div class="rs-sq"><div>${txt(c)}</div>
      <div class="k">LLR ${f3(r.llr)} · bornes ${f3(r.lower)} / ${f3(r.upper)} · ${r.n_discordantes}/${pr.max_discordant} discordantes · α ${pr.alpha} · β ${pr.beta} · p1 ${pr.p1} · préenregistré le ${new Date(p.t * 1000).toLocaleString('fr-FR')} · empreinte ${p.sha.slice(0, 12)}${c.g.complete ? '' : ' · résultats partiels'}</div></div></details>`;
  }
  /* ---------- carnet de recherche : notes horodatées en ajout seul, jamais de secret ---------- */
  async function notes(v) {
    const d = await api('/api/v1/x/notebook?kind=' + encodeURIComponent(ui.nk) + '&ref=' + encodeURIComponent(ui.nr) + '&q=' + encodeURIComponent(ui.nq)).catch(e => ({ erreur: e.message })); if (v !== busy) return;
    if (d.erreur) { q('#cv').innerHTML = `<section class="card"><p class="err">${esc(d.erreur)}</p></section>`; return }
    q('#cv').innerHTML = String(h`<section class="card">${sec('Carnet')}
      <div class="admin-only rs-note"><textarea id="nt" rows="3" placeholder="${ui.nfix ? 'Correction de la note #' + ui.nfix : 'Nouvelle note (jamais de jeton ni de chemin local)'}" aria-label="Note"></textarea><div class="row"><button class="btn sm pri" id="na">${ui.nfix ? 'Ajouter la correction' : 'Ajouter la note'}</button>${ui.nfix ? h`<button class="btn sm" id="nc">Annuler la correction</button>` : ''}</div></div>
      <div class="ff"><label class="f">Type<select id="nk"><option value="">Tous</option>${d.kinds.map(k => h`<option value="${k}" ${k === ui.nk ? raw('selected') : ''}>${KIND_FR[k] || k}</option>`)}</select></label><label class="f">Référence<input id="nr" value="${ui.nr}" placeholder="Toutes"></label><label class="f">Recherche<input id="nq" type="search" value="${ui.nq}"></label></div>
      ${d.notes.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>#</th><th>Quand</th><th>Type</th><th>Référence</th><th>Note</th><th></th></tr></thead><tbody>${d.notes.map(n => h`<tr><td>${n.seq}</td><td class="sub">${new Date(n.t * 1000).toLocaleString('fr-FR')}</td><td>${KIND_FR[n.kind] || n.kind}</td><td class="mono sub">${n.ref.length > 40 ? n.ref.slice(0, 40) + '…' : n.ref}</td><td class="rs-text">${n.text}${n.corrige ? h`<div class="sub">corrige la note #${n.corrige}</div>` : ''}</td><td>${n.kind === 'protocole' ? '' : h`<button class="btn sm admin-only" data-fix="${n.seq}" data-kind="${n.kind}" data-ref="${n.ref}">Corriger</button>`}</td></tr>`)}</tbody></table></div>` : empty('Aucune note pour ce filtre.', 'logs')}</section>`);
    q('#nk').onchange = e => { ui.nk = e.target.value; draw() }; q('#nr').onchange = e => { ui.nr = e.target.value.trim(); draw() }; q('#nq').onchange = e => { ui.nq = e.target.value; draw() };
    root.querySelectorAll('button[data-fix]').forEach(b => b.onclick = () => { ui.nfix = +b.dataset.fix; ui.nk = b.dataset.kind; ui.nr = b.dataset.ref; draw() });
    q('#nc')?.addEventListener('click', () => { ui.nfix = 0; draw() });
    q('#na').onclick = async () => { try { await api('/api/v1/x/notebook', { kind: ui.nk || 'general', ref: ui.nr || 'general', text: q('#nt').value, ...(ui.nfix ? { corrige: ui.nfix } : {}) }); ui.nfix = 0; toast('Note ajoutée.', 'ok'); draw() } catch (e) { toast(e.message, 'err') } };
  }
  const limits = l => l?.length ? h`<details><summary>Limites</summary><ul class="rs-lim">${l.map(x => h`<li>${x}</li>`)}</ul></details>` : '';
  /* ---------- classement : Bradley-Terry / Elo sur évaluations APPARIÉES réelles + historique des champions ---------- */
  async function league(v) {
    const d = await api('/api/v1/x/reports/league').catch(e => ({ erreur: e.message })); if (v !== busy) return;
    if (d.erreur) { q('#cv').innerHTML = `<section class="card"><p class="err">${esc(d.erreur)}</p></section>`; return }
    const when = t => new Date(t * 1000).toLocaleString('fr-FR'), el = x => x == null ? 'indisponible' : Math.round(x);
    q('#cv').innerHTML = String(h`<section class="card">${sec('Ligue')}
      ${d.ligues.length ? d.ligues.map(l => h`<div class="rs-lg"><b>${protoLabel(l.protocole)}</b><div class="k">${l.paires_totales} paires · ${l.paires_discordantes} discordantes</div>
        ${l.classement ? h`<div class="rs-rows">${l.classement.agents.map((a, i) => h`<div class="rs-row"><span class="rs-rank">${i + 1}</span><div class="rs-rt"><b>${a.agent}</b><span class="k">${el(a.ic95[0])} à ${el(a.ic95[1])} · ${a.n} discordantes${l.classement.composantes > 1 ? ' · groupe ' + a.composante.slice(0, 6) : ''}</span></div><b class="rs-score">${el(a.elo)}</b></div>`)}</div>${l.classement.comparables ? '' : h`<div class="alert al-warning">Plusieurs groupes : notes non comparables entre elles.</div>`}` : h`<div class="k">Classement indisponible : aucune paire discordante.</div>`}</div>`) : empty('Aucune évaluation appariée terminée : pas de classement.', 'flask')}
      <div class="row"><button class="btn sm" data-img="svg" data-for="lg">Classement SVG</button><button class="btn sm" data-img="png" data-for="lg">Classement PNG</button></div><div id="lg" hidden></div>${limits(d.limites)}</section>
      <section class="card">${sec('Champions')}
      ${d.champions.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Date</th><th>Champion</th><th>Expérience</th><th>Comparaison</th><th>Paires</th><th>p exact</th><th>Motif</th></tr></thead><tbody>${[...d.champions].reverse().map(c => { const g = c.evidence?.aggregate || {}; return h`<tr><td>${when(c.t)}</td><td><code>${(c.sha || '').slice(0, 12)}</code></td><td>${c.experiment}</td><td>${c.compare_key}</td><td>${g.n ?? 'indisponible'}</td><td>${g.p_mcnemar_exact == null ? 'indisponible' : g.p_mcnemar_exact < 1e-4 ? '< 0,0001' : g.p_mcnemar_exact.toFixed(4).replace('.', ',')}</td><td>${c.why || 'indisponible'}</td></tr>` })}</tbody></table></div>` : empty('Aucun champion promu.', 'flask')}</section>`);
    const l0 = d.ligues.find(l => l.classement); if (l0 && q('#lg')) { q('#lg').innerHTML = tableSvg({ title: 'Classement type ligue · ' + l0.classement.agents.length + ' agents', cols: ['Elo', 'IC95 bas', 'IC95 haut', 'n (discordantes)'], note: 'Protocole : ' + protoLabel(l0.protocole) + ' · ' + (l0.classement.comparables ? 'notes comparables' : 'ATTENTION : composantes non comparables'),
      rows: l0.classement.agents.map((a, i) => ({ head: (i + 1) + '. ' + a.agent, cells: [{ text: String(el(a.elo)) }, { text: String(el(a.ic95[0])) }, { text: String(el(a.ic95[1])) }, { text: String(a.n) }] })) }); bindImg('ligue') }
  }
  /* ---------- Pareto qualité/coût + checkpoints d'une même tâche ---------- */
  async function pareto(v) {
    const [d, ck] = await Promise.all([api('/api/v1/x/reports/pareto?cost=' + ui.cost).catch(e => ({ erreur: e.message })), api('/api/v1/x/reports/checkpoints').catch(() => null)]); if (v !== busy) return;
    if (d.erreur) { q('#cv').innerHTML = `<section class="card"><p class="err">${esc(d.erreur)}</p></section>`; return }
    const protos = d.protocoles.map(p => p.protocole); if (!protos.includes(ui.proto)) ui.proto = protos[0] || ''; const cur = d.protocoles.find(p => p.protocole === ui.proto), pts = cur ? paretoFront(cur.points) : [];
    q('#cv').innerHTML = String(h`<section class="card">${sec('Qualité et coût')}
      <div class="ff"><label class="f">Protocole<select id="pp">${protos.map(k => h`<option value="${k}" ${k === ui.proto ? raw('selected') : ''}>${protoLabel(k)}</option>`)}</select></label><label class="f">Coût<select id="pc">${[['total', 'Processeur et GPU'], ['cpu', 'Processeur seul'], ['gpu', 'GPU seul']].map(([k, l]) => h`<option value="${k}" ${k === ui.cost ? raw('selected') : ''}>${l}</option>`)}</select></label></div>
      ${pts.length ? h`<div class="chart rs-chart" id="pc2"></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Agent</th><th>Évaluation</th><th>Taux</th><th>Intervalle</th><th>Parties</th><th>Coût d’entraînement</th><th>Coût d’évaluation</th><th>Front</th></tr></thead><tbody>${pts.map(p => h`<tr><td><code>${p.agent}</code></td><td>${tname(p.task)}</td><td>${pc(p.p)}</td><td>${pcp(p.ic95[0])} à ${pcp(p.ic95[1])}</td><td>${p.n}</td><td>${p.cout_entrainement == null ? 'indisponible' : sg(p.cout_entrainement) + ' s'}</td><td>${p.cout_eval == null ? 'indisponible' : sg(p.cout_eval) + ' s'}</td><td>${p.cost == null ? 'coût indisponible' : p.pareto ? raw('<span class="badge ok">Pareto</span>') : 'dominé'}</td></tr>`)}</tbody></table></div>
      <div class="row"><button class="btn sm" data-img="svg" data-for="pc2">Graphique SVG</button><button class="btn sm" data-img="png" data-for="pc2">Graphique PNG</button></div>` : empty('Aucune évaluation terminée.', 'flask')}${limits(d.limites)}</section>
      <section class="card">${sec('Points de reprise d’une même tâche')}
      ${ck?.groupes?.length ? ck.groupes.map(g => h`<div class="rs-lg"><b>${g.tache}</b><div class="k">${protoLabel(g.protocole)}</div><div class="tbl-wrap"><table class="t"><thead><tr><th>Point de reprise</th><th>Taux</th><th>Intervalle</th><th>Parties</th></tr></thead><tbody>${g.checkpoints.map(p => h`<tr><td><code>${p.agent}</code></td><td>${pc(p.p)}</td><td>${pcp(p.ic95[0])} à ${pcp(p.ic95[1])}</td><td>${p.n}</td></tr>`)}</tbody></table></div></div>`) : empty(ck ? ck.note : 'Indisponible.', 'info')}</section>`);
    q('#pp')?.addEventListener('change', e => { ui.proto = e.target.value; draw() }); q('#pc')?.addEventListener('change', e => { ui.cost = e.target.value; draw() });
    const sc = q('#pc2'); if (sc) scatter(sc, pts.map(p => ({ label: p.agent + ' · ' + tname(p.task), cost: p.cost, p: p.p, ci: p.ic95, n: p.n, pareto: p.pareto })), { xLabel: 'coût (s)' }); bindImg('pareto-qualite-cout');
  }

  /* ---------- parties évaluées (données RÉELLES du fichier d'évaluation envoyé par le worker) ---------- */
  const cache = new Map(); let artsAt = 0, artsV = [];
  async function artList() { if (Date.now() - artsAt > 5000) { artsV = await api('/api/v1/artifacts'); artsAt = Date.now() } return artsV }
  async function gamesOf(task) {
    const arts = await artList(), outs = [];
    for (const a of arts.filter(x => x.task_id === task.id && x.kind === 'eval')) {
      if (!cache.has(a.sha)) cache.set(a.sha, await api('/api/v1/artifacts/' + a.sha).catch(() => null));
      const d = cache.get(a.sha); if (d && Array.isArray(d.parties)) outs.push({ name: task.kind === 'paired_eval' ? (a.name || '').replace(/^eval_|\.json$/g, '') : 'agent', agent: d.agent, parties: d.parties, usage: d.usage_types || {}, secondes: d.secondes });
    }
    return outs.sort((x, y) => x.name.localeCompare(y.name));
  }
  const END_FR = { timeout: 'Temps écoulé' };
  async function games(v) {
    const ev = tasks.filter(t => ['eval', 'paired_eval'].includes(t.kind) && t.status === 'succeeded');
    if (!ev.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune évaluation terminée.', 'flask')}</section>`; return }
    const arts = await artList(), has = t => arts.some(a => a.task_id === t.id && a.kind === 'eval');
    if (!ev.some(t => t.id === ui.gameA)) ui.gameA = (ev.find(has) || ev[0]).id;
    const ta = ev.find(t => t.id === ui.gameA), tb = ev.find(t => t.id === ui.gameB);
    const [oa, ob] = await Promise.all([gamesOf(ta), tb ? gamesOf(tb) : []]); if (v !== busy) return;
    const A = oa[0]; if (!A) { q('#cv').innerHTML = String(h`<section class="card">${sec('Parties évaluées')}<label class="f">Évaluation<select id="ga">${ev.map(t => h`<option value="${t.id}" ${t.id === ui.gameA ? raw('selected') : ''}>${taskTitle(t)}</option>`)}</select></label>${empty('Détail indisponible pour cette évaluation.', 'info')}</section>`); q('#ga').onchange = e => { ui.gameA = e.target.value; draw() }; return }
    const maps = [...new Set(A.parties.map(g => g.cfg?.map))].sort(), diffs = DIFFS.slice(0, 4).filter(d => A.parties.some(g => g.cfg?.difficulty === d));
    const cellOf = (m, d) => { const g = A.parties.filter(x => (m == null || x.cfg?.map === m) && (d == null || x.cfg?.difficulty === d)); if (!g.length) return null; const k = g.filter(x => x.win).length; return { n: g.length, k, p: k / g.length, ci: wilson(k, g.length) } };
    const cellTd = c => c ? raw(`<td class="rs-hm" style="background:${shade(c.p)}" title="${esc(c.k + '/' + c.n + ' · ' + ciTxt(c.ci))}"><b>${esc(pcp(c.p))}</b><span class="k">${esc(c.k + '/' + c.n)}</span></td>`) : raw('<td class="dim">indisponible</td>');
    const ends = {}; for (const g of A.parties) ends[g.end] = (ends[g.end] || 0) + 1;
    const shown = A.parties.slice(0, ui.gmax);
    const uA = A.usage, uB = ob[0]?.usage || null, types = [...new Set([...Object.keys(uA), ...Object.keys(uB || {})])].sort((a, b) => (uA[b] || 0) - (uA[a] || 0)), tot = o => Object.values(o).reduce((a, b) => a + b, 0) || 1;
    q('#cv').innerHTML = String(h`<section class="card">${sec('Parties évaluées', `<span class="k">${A.parties.length} parties${A.secondes ? ' · ' + esc(dur(A.secondes)) : ''}</span>`)}
      <div class="ff"><label class="f">Évaluation<select id="ga">${ev.map(t => h`<option value="${t.id}" ${t.id === ui.gameA ? raw('selected') : ''}>${taskTitle(t)}${has(t) ? '' : ' (détail indisponible)'}</option>`)}</select></label><label class="f">Comparer les actions à<select id="gb"><option value="">Aucune</option>${ev.filter(t => t.id !== ui.gameA).map(t => h`<option value="${t.id}" ${t.id === ui.gameB ? raw('selected') : ''}>${taskTitle(t)}</option>`)}</select></label></div>
      <h3>Victoires par carte et difficulté</h3><div class="tbl-wrap"><table class="t rs-keep"><thead><tr><th>Carte</th>${diffs.map(d => h`<th>${DN[d]}</th>`)}<th>Toutes</th></tr></thead><tbody>${maps.map(m => h`<tr><td><b>${m || 'inconnue'}</b></td>${diffs.map(d => cellTd(cellOf(m, d)))}${cellTd(cellOf(m, null))}</tr>`)}<tr><td><b>Toutes</b></td>${diffs.map(d => cellTd(cellOf(null, d)))}${cellTd(cellOf(null, null))}</tr></tbody></table></div>
      <div class="k">Issues : ${Object.entries(ends).map(([k, n]) => (END_FR[k] || k) + ' ' + n).join(' · ') || 'indisponible'}</div></section>
      ${types.length ? h`<section class="card">${sec('Types d’actions', `<span class="k">${uB ? 'A en plein, B en fin' : 'part des décisions'}</span>`)}<div class="rs-use">${types.map(tp => { const a = (uA[tp] || 0) / tot(uA), b = uB ? (uB[tp] || 0) / tot(uB) : null; return h`<div class="gauge rs-g"><span class="mut">${typeFr(tp)}</span><div><div class="bar" title="A : ${pc(a)}"><i style="width:${(a * 100).toFixed(1)}%"></i></div>${b != null ? raw(`<div class="bar rs-b2" title="B : ${esc(pc(b))}"><i style="width:${(b * 100).toFixed(1)}%"></i></div>`) : ''}</div><b>${pc(a)}${b != null ? ' / ' + pc(b) : ''}</b></div>` })}</div></section>` : ''}
      <section class="card">${sec('Liste des parties', `<span class="k">${shown.length} sur ${A.parties.length}</span>`)}<div class="tbl-wrap rs-tall"><table class="t"><thead><tr><th>Carte</th><th>Difficulté</th><th>Bots</th><th>Issue</th><th>Victoire</th><th>Progression</th><th>Décisions</th></tr></thead><tbody>${shown.map(g => h`<tr><td>${g.cfg?.map || 'indisponible'}</td><td>${DN[g.cfg?.difficulty] || g.cfg?.difficulty || 'indisponible'}</td><td>${g.cfg?.bots ?? g.cfg?.n_bots ?? 'indisponible'}</td><td>${END_FR[g.end] || g.end}</td><td>${g.win ? raw('<span class="badge ok">Oui</span>') : raw('<span class="badge">Non</span>')}</td><td>${g.progress == null ? 'indisponible' : pcp(g.progress)}</td><td>${g.steps ?? 'indisponible'}</td></tr>`)}</tbody></table></div><div class="row">${A.parties.length > shown.length ? h`<button class="btn sm" id="gmore">Afficher plus</button>` : ''}<button class="btn sm" id="xg">${icon('down')}Exporter CSV</button></div></section>`);
    q('#ga').onchange = e => { ui.gameA = e.target.value; ui.gmax = 150; draw() }; q('#gb').onchange = e => { ui.gameB = e.target.value; draw() }; q('#gmore')?.addEventListener('click', () => { ui.gmax += 300; draw() });
    q('#xg').onclick = () => download('parties.csv', toCsv(A.parties.map(g => ({ carte: g.cfg?.map, difficulte: g.cfg?.difficulty, bots: g.cfg?.bots, issue: g.end, victoire: g.win, progression: g.progress, decisions: g.steps, tick: g.tick })), ['carte', 'difficulte', 'bots', 'issue', 'victoire', 'progression', 'decisions', 'tick']));
  }
  q('#ct').onclick = e => { const b = e.target.closest('button[data-t]'); if (b) { ui.tab = b.dataset.t; draw() } };
  load(); let t = null; return { update(w) { if (['refresh'].includes(w)) { clearTimeout(t); t = setTimeout(load, 600) } }, destroy() { clearTimeout(t); removeEventListener('hashchange', onHash); root.classList.remove('rs') } };
}
/** Libellé français d'un type d'action du jeu (clé brute gardée dans les filtres et les exports). */
const TYPE_FR = { Build: 'Construction', Attack: 'Attaque', Boat: 'Mer', ATTACK_NEUTRAL: 'Attaque sur terre libre', ATTACK_PLAYER: 'Attaque d’un joueur', CANCEL_ATTACK: 'Attaque annulée', BOAT: 'Débarquement', CANCEL_BOAT: 'Débarquement annulé', MOVE_WARSHIPS: 'Déplacement de navires', BUILD_Warship: 'Navire de guerre construit', UPGRADE: 'Amélioration', SPAWN: 'Point de départ', TARGET_PLAYER: 'Joueur ciblé', EMBARGO: 'Embargo', EMOJI: 'Émoji' };
export function typeFr(t) {
  if (TYPE_FR[t]) return TYPE_FR[t]; const w = String(t).replace(/^BUILD_/, 'construction ').replace(/^NUKE_/, 'nucléaire ').replace(/^ALLY_/, 'alliance ').replace(/^DONATE_?/, 'don ').replace(/_/g, ' ').trim().toLowerCase();
  return w.charAt(0).toUpperCase() + w.slice(1);
}
