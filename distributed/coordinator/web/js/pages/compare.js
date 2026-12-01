/* Comparateur scientifique : courbes superposees (lissage affiche), evaluations par protocole (heatmap + classement + IC de Wilson), comparaisons appariees agregees (McNemar exact, difference B-A).
   Regle d'integrite : seules des evaluations de MEME protocole sont rapprochees ; ce qui manque est ecrit « indisponible », jamais remplace par zero. */
import { api, state } from '../api.js';
import { h, raw, esc, icon, num, ago, dur, copy, toast, paint } from '../util.js';
import { multiLine, SERIES } from '../charts.js';
import { wilson, mcnemarExact, pairedDiff, ema, mean, protocolKey, toCsv } from '../stats.js';
import { empty } from './shared.js';

const ui = { gameA: '', gameB: '', gmax: 150, tab: 'curves', sel: new Set(), metric: '', smooth: 1, proto: '', group: '', difficulty: 'ALL' };
const DIFFS = ['Easy', 'Medium', 'Hard', 'Impossible', 'ALL'], DN = { Easy: 'Facile', Medium: 'Moyen', Hard: 'Difficile', Impossible: 'Impossible', ALL: 'Toutes' };
const sg = (v, n = 4) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: n }).format(v);
const protoLabel = k => { const o = Object.fromEntries(k.split('|').map(x => x.split('='))); return `${o.maps} · ${o.difficulties} · ${o.per}/carte · bots ${o.bots} · graine ${o.seed0}${o.sample === 'true' ? ' · échantillonné' : ''}` };
const pc = (v, d = 1) => v == null ? 'indisponible' : (v * 100).toFixed(d).replace('.', ',') + ' %';
function download(name, text, type = 'text/csv') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000) }
const label = (t, which = 'agent') => { const a = t.params?.[which]; if (a == null) return t.name || t.id; if (typeof a === 'string') return a === 'teacher' ? 'Professeur' : a === 'random' ? 'Aléatoire' : a.slice(0, 12); if (a.from_task) return a.from_task; if (a.sha) return a.sha.slice(0, 12); return t.name || t.id };
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="ct" role="group" aria-label="Type de comparaison"><button data-t="curves">Courbes d’entraînement</button><button data-t="evals">Évaluations</button><button data-t="paired">Comparaisons appariées</button><button data-t="games">Parties évaluées</button></div><span class="sp"></span></div><div id="cv" class="grid" style="gap:14px"></div>`;
  const q = s => root.querySelector(s); let tasks = [], busy = 0;
  const syncTab = () => q('#ct').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.t === ui.tab));
  async function load() { try { tasks = await api('/api/v1/tasks?limit=500'); state.tasks = tasks } catch (e) { q('#cv').innerHTML = `<p class="err">${esc(e.message)}</p>`; return } draw() }
  function draw() { syncTab(); const v = ++busy; ({ curves, evals, paired, games })[ui.tab](v) }
  /* ---------- courbes ---------- */
  async function curves(v) {
    const cand = tasks.filter(t => ['ppo_train', 'synthetic'].includes(t.kind) && t.status !== 'cancelled').slice(0, 60);
    if (!cand.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune tâche d’entraînement : les courbes apparaîtront dès qu’une tâche remonte des métriques.', 'pulse')}</section>`; return }
    for (const id of [...ui.sel]) if (!cand.some(t => t.id === id)) ui.sel.delete(id);
    if (!ui.sel.size) cand.filter(t => ['running', 'succeeded'].includes(t.status)).slice(0, 2).forEach(t => ui.sel.add(t.id));
    const sel = cand.filter(t => ui.sel.has(t.id)); const data = await Promise.all(sel.map(t => api('/api/v1/tasks/' + encodeURIComponent(t.id) + '/metrics?n=800').catch(() => [])));
    if (v !== busy) return;
    const keys = [...new Set(data.flat().flatMap(r => Object.keys(r).filter(k => typeof r[k] === 'number' && !['t', 'seq', 'update', 'step'].includes(k))))];
    if (!keys.includes(ui.metric)) ui.metric = keys.find(k => /winrate|score|return|reward/i.test(k)) || keys[0] || '';
    const series = sel.map((t, i) => { const rows = data[i].map((r, j) => [r.update ?? r.step ?? j, r[ui.metric]]).filter(p => typeof p[1] === 'number'); const sm = ema(rows.map(p => p[1]), ui.smooth); return { id: t.id, name: t.name || t.id, pts: rows.map((p, j) => [p[0], sm[j]]), raw: rows.map(p => p[1]) } });
    q('#cv').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Courbes d’entraînement</h2><span class="sub">jusqu’à 8 tâches · même axe horizontal (étape)</span></div>
      <div class="ff" style="margin-bottom:12px"><label class="f">Métrique<select id="mm">${keys.map(k => h`<option ${k === ui.metric ? raw('selected') : ''}>${k}</option>`)}</select></label><label class="f">Lissage<select id="sm"><option value="1" ${ui.smooth === 1 ? raw('selected') : ''}>Aucun (brut)</option>${[5, 10, 20].map(w => h`<option value="${w}" ${ui.smooth === w ? raw('selected') : ''}>Moyenne exponentielle, fenêtre ${w}</option>`)}</select></label></div>
      <div class="row" id="pick" style="margin-bottom:10px">${cand.map(t => { const i = [...ui.sel].indexOf(t.id); return h`<label class="badge ${ui.sel.has(t.id) ? 'acc' : ''}" style="cursor:pointer"><input type="checkbox" value="${t.id}" ${ui.sel.has(t.id) ? raw('checked') : ''}> ${i >= 0 ? raw(`<span style="color:${SERIES[i % 8][0]}">━</span>`) : ''}${t.name || t.id}</label>` })}</div>
      ${series.some(s => s.pts.length) ? h`<div class="chart" id="mc"></div><p class="sub">${ui.smooth > 1 ? `Lissage affiché : moyenne exponentielle, fenêtre ${ui.smooth} (les valeurs du tableau sont brutes).` : 'Courbes brutes, sans lissage.'} Survolez pour lire la valeur exacte de chaque série.</p>` : empty('Aucune métrique remontée pour la sélection.', 'pulse')}
      ${series.length ? h`<div class="tbl-wrap" style="margin-top:12px"><table class="t"><thead><tr><th>Tâche</th><th>Points</th><th>Dernier</th><th>Meilleur</th><th>Moyenne</th></tr></thead><tbody>${series.map((s, i) => h`<tr><td><span style="color:${SERIES[i % 8][0]}">━</span> ${s.name}</td><td>${s.raw.length}</td><td>${s.raw.length ? sg(s.raw.at(-1)) : 'indisponible'}</td><td>${s.raw.length ? sg(Math.max(...s.raw)) : 'indisponible'}</td><td>${s.raw.length ? sg(mean(s.raw)) : 'indisponible'}</td></tr>`)}</tbody></table></div>` : ''}
      <div class="row" style="margin-top:10px"><button class="btn sm" id="xc">${icon('down')}Exporter CSV</button></div></section>`);
    const mc = q('#mc'); if (mc) multiLine(mc, series.map(s => ({ name: s.name, pts: s.pts })), { xLabel: 'étape' });
    q('#mm')?.addEventListener('change', e => { ui.metric = e.target.value; draw() }); q('#sm')?.addEventListener('change', e => { ui.smooth = +e.target.value; draw() });
    q('#pick').onchange = e => { if (e.target.checked) { if (ui.sel.size >= 8) { e.target.checked = false; toast('8 courbes au maximum.'); return } ui.sel.add(e.target.value) } else ui.sel.delete(e.target.value); draw() };
    q('#xc')?.addEventListener('click', () => download('courbes.csv', toCsv(series.flatMap(s => s.pts.map((p, j) => ({ tache: s.id, metrique: ui.metric, x: p[0], valeur_affichee: p[1], valeur_brute: s.raw[j], lissage: ui.smooth }))), ['tache', 'metrique', 'x', 'valeur_brute', 'valeur_affichee', 'lissage'])));
  }
  /* ---------- evaluations ---------- */
  function evals(v) {
    const ev = tasks.filter(t => t.kind === 'eval' && t.status === 'succeeded' && t.result?.by_difficulty);
    if (!ev.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune évaluation terminée avec résultats détaillés. Lancez « Évaluer un agent » depuis Tâches.', 'flask')}</section>`; return }
    const byProto = new Map(); for (const t of ev) { const k = protocolKey(t.params); (byProto.get(k) || byProto.set(k, []).get(k)).push(t) }
    const protos = [...byProto.keys()].sort((a, b) => byProto.get(b).length - byProto.get(a).length); if (!byProto.has(ui.proto)) ui.proto = protos[0];
    const rows = byProto.get(ui.proto), groups = [...new Set(rows.flatMap(t => Object.keys(t.result.by_difficulty)))]; if (!groups.includes(ui.group)) ui.group = groups.includes('heldout') ? 'heldout' : groups[0];
    const cell = (t, d) => { const c = t.result.by_difficulty?.[ui.group]?.[d]; return c ? { n: c.parties, k: c.victoires, p: c.taux, ci: c.ic95 || wilson(c.victoires, c.parties) } : null };
    const ranked = rows.map(t => ({ t, all: cell(t, 'ALL') })).sort((a, b) => (b.all?.p ?? -1) - (a.all?.p ?? -1));
    const shade = p => p == null ? 'transparent' : `color-mix(in srgb, var(--acc) ${Math.round(p * 55)}%, var(--card2))`;
    q('#cv').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Évaluations par protocole</h2><span class="sub">classement et heatmap · IC de Wilson 95 %</span></div>
      <div class="ff"><label class="f">Protocole d’évaluation<select id="pr">${protos.map(k => h`<option value="${k}" ${k === ui.proto ? raw('selected') : ''}>${byProto.get(k).length} éval. · ${protoLabel(k)}</option>`)}</select></label><label class="f">Groupe de cartes<select id="gr">${groups.map(g => h`<option ${g === ui.group ? raw('selected') : ''}>${g}</option>`)}</select></label></div>
      <p class="sub" style="margin:10px 0">Seules les évaluations au <b>protocole identique</b> sont rapprochées (cartes, difficultés, parties, bots, graine, horizon, mode). Une victoire contre des bots n’est pas une victoire contre des humains.</p>
      <div class="tbl-wrap"><table class="t"><thead><tr><th>#</th><th>Agent</th>${DIFFS.map(d => h`<th>${DN[d]}</th>`)}<th>Parties</th></tr></thead><tbody>${ranked.map(({ t, all }, i) => h`<tr><td>${i + 1}</td><td><a href="#/taches/${encodeURIComponent(t.id)}"><b>${label(t)}</b></a><div class="sub">${t.name || t.id} · ${ago(t.updated)}</div></td>${DIFFS.map(d => { const c = cell(t, d); return c ? raw(`<td style="background:${shade(c.p)};color:var(--fg)" title="${esc(c.k + '/' + c.n + ' victoires · IC95 ' + pc(c.ci[0], 0) + '–' + pc(c.ci[1], 0))}"><b>${esc(pc(c.p, 0))}</b><div class="sub">${esc(c.k + '/' + c.n)}</div></td>`) : raw('<td class="dim" title="Non évalué à cette difficulté">indisponible</td>') })}<td>${all ? all.n : 'indisponible'}</td></tr>`)}</tbody></table></div>
      <p class="sub" style="margin-top:8px">Si les intervalles de confiance de deux agents se chevauchent, l’écart n’est pas établi : lancez une comparaison appariée pour trancher.</p>
      <div class="row" style="margin-top:10px"><button class="btn sm" id="xe">${icon('down')}Exporter CSV</button><button class="btn sm" id="xj">Exporter JSON</button></div></section>`);
    q('#pr').onchange = e => { ui.proto = e.target.value; draw() }; q('#gr').onchange = e => { ui.group = e.target.value; draw() };
    const flat = ranked.flatMap(({ t }) => DIFFS.map(d => { const c = cell(t, d); return { tache: t.id, agent: label(t), protocole: ui.proto, groupe: ui.group, difficulte: d, parties: c?.n, victoires: c?.k, taux: c?.p, ic95_bas: c?.ci?.[0], ic95_haut: c?.ci?.[1] } }));
    q('#xe').onclick = () => download('evaluations.csv', toCsv(flat, ['tache', 'agent', 'protocole', 'groupe', 'difficulte', 'parties', 'victoires', 'taux', 'ic95_bas', 'ic95_haut'])); q('#xj').onclick = () => download('evaluations.json', JSON.stringify(flat, null, 1), 'application/json');
  }
  /* ---------- comparaisons appariees ---------- */
  async function paired(v) {
    const exps = [...new Set(tasks.filter(t => t.kind === 'paired_eval').map(t => t.experiment_id))];
    if (!exps.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune comparaison appariée. Lancez « Comparer deux agents » depuis Tâches : mêmes cartes, mêmes graines, même PC.', 'flask')}</section>`; return }
    const aggs = await Promise.all(exps.map(e => api('/api/v1/aggregate/' + encodeURIComponent(e)).then(g => [e, g]).catch(() => [e, {}]))); if (v !== busy) return;
    const cards = [];
    for (const [eid, groups] of aggs) for (const [key, g] of Object.entries(groups)) {
      const t = tasks.find(x => x.experiment_id === eid && x.kind === 'paired_eval'), n = g.n || 0, A = g.a_wins || 0, B = g.b_wins || 0, d = pairedDiff(g.b_only || 0, g.a_only || 0, n), ca = wilson(A, n), cb = wilson(B, n), p = g.p_mcnemar_exact ?? mcnemarExact(g.b_only || 0, g.a_only || 0);
      cards.push({ eid, key, g, n, A, B, d, ca, cb, p, la: t ? label(t, 'agent_a') : 'A', lb: t ? label(t, 'agent_b') : 'B' });
    }
    q('#cv').innerHTML = String(h`${cards.map(c => h`<section class="card"><div class="card-h"><h2>${c.la} ↔ ${c.lb}</h2><span class="badge ${c.g.complete ? 'ok' : 'warn'}">${c.g.complete ? 'complet' : c.g.done + '/' + c.g.shards + ' fragments'}</span><span class="sub">expérience ${c.eid}</span></div>
      ${c.g.warning ? h`<div class="alert al-warning" style="margin-bottom:10px">${c.g.warning}</div>` : ''}
      <div class="grid g3"><div><div class="sub">A · ${c.la}</div><div class="kpi"><span class="v">${pc(c.n ? c.A / c.n : null, 1)}</span><span class="s">${c.A}/${c.n} · IC95 ${pc(c.ca[0], 0)}–${pc(c.ca[1], 0)}</span></div></div><div><div class="sub">B · ${c.lb}</div><div class="kpi"><span class="v">${pc(c.n ? c.B / c.n : null, 1)}</span><span class="s">${c.B}/${c.n} · IC95 ${pc(c.cb[0], 0)}–${pc(c.cb[1], 0)}</span></div></div>
        <div><div class="sub">Écart B − A (apparié)</div><div class="kpi"><span class="v ${c.p < .05 ? (c.d.d > 0 ? 'ok' : 'err') : ''}">${c.d.d == null ? 'indisponible' : (c.d.d >= 0 ? '+' : '') + (c.d.d * 100).toFixed(1).replace('.', ',') + ' pt'}</span><span class="s">IC95 ${c.d.lo == null ? '—' : (c.d.lo * 100).toFixed(1).replace('.', ',')} à ${c.d.hi == null ? '—' : (c.d.hi * 100).toFixed(1).replace('.', ',')} pt · p exact ${c.p < 1e-4 ? '< 0,0001' : c.p.toFixed(4).replace('.', ',')}</span></div></div></div>
      <p class="sub" style="margin-top:8px">Paires discordantes : B seul gagne <b>${c.g.b_only || 0}</b>, A seul gagne <b>${c.g.a_only || 0}</b>. ${c.p < .05 ? 'Écart statistiquement établi sur ce protocole.' : 'Écart non établi : plus de parties sont nécessaires.'} Machines : ${(c.g.machines || []).join(', ') || 'indisponible'}.</p></section>`)}
      <div class="row"><button class="btn sm" id="xp">${icon('down')}Exporter JSON</button></div>`);
    q('#xp')?.addEventListener('click', () => download('comparaisons-appariees.json', JSON.stringify(cards.map(c => ({ experience: c.eid, groupe: c.key, a: c.la, b: c.lb, paires: c.n, a_victoires: c.A, b_victoires: c.B, b_seul: c.g.b_only, a_seul: c.g.a_only, ecart_b_moins_a: c.d.d, ic95: [c.d.lo, c.d.hi], p_mcnemar_exact: c.p, complet: c.g.complete, avertissement: c.g.warning || null })), null, 1), 'application/json'));
  }

  /* ---------- parties evaluees (donnees REELLES du fichier d'evaluation envoye par le worker) ---------- */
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
  async function games(v) {
    const ev = tasks.filter(t => ['eval', 'paired_eval'].includes(t.kind) && t.status === 'succeeded');
    if (!ev.length) { q('#cv').innerHTML = `<section class="card">${empty('Aucune évaluation terminée : les parties individuelles apparaissent ici dès qu’un worker remonte son fichier d’évaluation.', 'flask')}</section>`; return }
    const arts = await artList(), has = t => arts.some(a => a.task_id === t.id && a.kind === 'eval');
    if (!ev.some(t => t.id === ui.gameA)) ui.gameA = (ev.find(has) || ev[0]).id;
    const ta = ev.find(t => t.id === ui.gameA), tb = ev.find(t => t.id === ui.gameB);
    const [oa, ob] = await Promise.all([gamesOf(ta), tb ? gamesOf(tb) : []]); if (v !== busy) return;
    const A = oa[0]; if (!A) { q('#cv').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Parties évaluées</h2></div><label class="f">Évaluation<select id="ga">${ev.map(t => h`<option value="${t.id}" ${t.id === ui.gameA ? raw('selected') : ''}>${t.name || t.id}</option>`)}</select></label>${empty('Le fichier détaillé de cette évaluation n’est pas (ou plus) disponible sur le coordinateur : indisponible.', 'info')}</section>`); q('#ga').onchange = e => { ui.gameA = e.target.value; draw() }; return }
    const maps = [...new Set(A.parties.map(g => g.cfg?.map))].sort(), diffs = DIFFS.slice(0, 4).filter(d => A.parties.some(g => g.cfg?.difficulty === d));
    const cellOf = (m, d) => { const g = A.parties.filter(x => (m == null || x.cfg?.map === m) && (d == null || x.cfg?.difficulty === d)); if (!g.length) return null; const k = g.filter(x => x.win).length; return { n: g.length, k, p: k / g.length, ci: wilson(k, g.length) } };
    const shade = p => `color-mix(in srgb, var(--acc) ${Math.round(p * 55)}%, var(--card2))`, cellTd = c => c ? raw(`<td style="background:${shade(c.p)};color:var(--fg)" title="${esc(c.k + '/' + c.n + ' · IC95 ' + pc(c.ci[0], 0) + '–' + pc(c.ci[1], 0))}"><b>${esc(pc(c.p, 0))}</b><div class="sub">${esc(c.k + '/' + c.n)}</div></td>`) : raw('<td class="dim">indisponible</td>');
    const ends = {}; for (const g of A.parties) ends[g.end] = (ends[g.end] || 0) + 1;
    const shown = A.parties.slice(0, ui.gmax);
    const uA = A.usage, uB = ob[0]?.usage || null, types = [...new Set([...Object.keys(uA), ...Object.keys(uB || {})])].sort((a, b) => (uA[b] || 0) - (uA[a] || 0)), tot = o => Object.values(o).reduce((a, b) => a + b, 0) || 1;
    q('#cv').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Parties évaluées</h2><span class="sub">fichier d’évaluation remonté par le worker · ${A.parties.length} parties${A.secondes ? ' · ' + dur(A.secondes) : ''}</span></div>
      <div class="ff"><label class="f">Évaluation<select id="ga">${ev.map(t => h`<option value="${t.id}" ${t.id === ui.gameA ? raw('selected') : ''}>${t.name || t.id}${has(t) ? '' : ' (détail indisponible)'}</option>`)}</select></label><label class="f">Comparer l’usage des actions à<select id="gb"><option value="">(aucune)</option>${ev.filter(t => t.id !== ui.gameA).map(t => h`<option value="${t.id}" ${t.id === ui.gameB ? raw('selected') : ''}>${t.name || t.id}</option>`)}</select></label></div>
      <h3 style="margin:14px 0 8px">Victoires par carte et difficulté</h3><div class="tbl-wrap"><table class="t"><thead><tr><th>Carte</th>${diffs.map(d => h`<th>${DN[d]}</th>`)}<th>Toutes</th></tr></thead><tbody>${maps.map(m => h`<tr><td><b>${m || 'inconnue'}</b></td>${diffs.map(d => cellTd(cellOf(m, d)))}${cellTd(cellOf(m, null))}</tr>`)}<tr><td><b>Toutes les cartes</b></td>${diffs.map(d => cellTd(cellOf(null, d)))}${cellTd(cellOf(null, null))}</tr></tbody></table></div>
      <p class="sub" style="margin-top:6px">Issues : ${Object.entries(ends).map(([k, n]) => k + ' ' + n).join(' · ') || 'indisponible'}. Cases vides = combinaison non jouée.</p></section>
      ${types.length ? h`<section class="card"><div class="card-h"><h2>Usage des types d’actions</h2><span class="sub">part de chaque type parmi toutes les décisions${uB ? ' · A (plein) contre B (contour)' : ''}</span></div><div class="grid" style="gap:8px">${types.map(tp => { const a = (uA[tp] || 0) / tot(uA), b = uB ? (uB[tp] || 0) / tot(uB) : null; return h`<div class="gauge" style="grid-template-columns:150px 1fr 120px"><span class="mut">${tp}</span><div><div class="bar" title="A : ${pc(a)}"><i style="width:${(a * 100).toFixed(1)}%"></i></div>${b != null ? raw(`<div class="bar" style="margin-top:3px;background:transparent" title="B : ${esc(pc(b))}"><i style="width:${(b * 100).toFixed(1)}%;background:var(--info)"></i></div>`) : ''}</div><b>${pc(a)}${b != null ? ' / ' + pc(b) : ''}</b></div>` })}</div><p class="sub" style="margin-top:8px">Fréquence d’emploi, pas qualité : une action fréquente n’est pas forcément bonne.</p></section>` : ''}
      <section class="card"><div class="card-h"><h2>Liste des parties</h2><span class="sub">${shown.length} sur ${A.parties.length}</span></div><div class="tbl-wrap" style="max-height:50vh"><table class="t"><thead><tr><th>Carte</th><th>Difficulté</th><th>Bots</th><th>Issue</th><th>Victoire</th><th>Progression</th><th>Décisions</th></tr></thead><tbody>${shown.map(g => h`<tr><td>${g.cfg?.map || 'indisponible'}</td><td>${DN[g.cfg?.difficulty] || g.cfg?.difficulty || '—'}</td><td>${g.cfg?.bots ?? g.cfg?.n_bots ?? '—'}</td><td>${g.end}</td><td>${g.win ? raw('<span class="badge ok">oui</span>') : raw('<span class="badge">non</span>')}</td><td>${g.progress == null ? 'indisponible' : pc(g.progress, 0)}</td><td>${g.steps ?? '—'}</td></tr>`)}</tbody></table></div>${A.parties.length > shown.length ? h`<div class="row" style="margin-top:8px"><button class="btn sm" id="gmore">Afficher plus</button></div>` : ''}<div class="row" style="margin-top:8px"><button class="btn sm" id="xg">${icon('down')}Exporter CSV</button></div></section>`);
    q('#ga').onchange = e => { ui.gameA = e.target.value; ui.gmax = 150; draw() }; q('#gb').onchange = e => { ui.gameB = e.target.value; draw() }; q('#gmore')?.addEventListener('click', () => { ui.gmax += 300; draw() });
    q('#xg').onclick = () => download('parties.csv', toCsv(A.parties.map(g => ({ carte: g.cfg?.map, difficulte: g.cfg?.difficulty, bots: g.cfg?.bots, issue: g.end, victoire: g.win, progression: g.progress, decisions: g.steps, tick: g.tick })), ['carte', 'difficulte', 'bots', 'issue', 'victoire', 'progression', 'decisions', 'tick']));
  }
  q('#ct').onclick = e => { const b = e.target.closest('button[data-t]'); if (b) { ui.tab = b.dataset.t; draw() } };
  load(); let t = null; return { update(w) { if (['refresh'].includes(w)) { clearTimeout(t); t = setTimeout(load, 600) } }, destroy() { clearTimeout(t) } };
}
