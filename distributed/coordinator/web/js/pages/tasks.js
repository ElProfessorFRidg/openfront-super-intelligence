/* Tâches : liste (cartes sur iPhone, tableau sur PC), regroupements, fiche de tâche en tiroir (résumé, métriques, journal, configuration) et ses actions.
   Données : GET /api/v1/tasks[?status=…], /api/v1/tasks/<id>, /api/v1/tasks/<id>/metrics. Les écritures passent par operator.js (mêmes appels, mêmes garde-fous). */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, ago, dur, num, copy, toast, paint, clearPaint, star, favs, plural } from '../util.js';
import { STATUS, STATUS_GLYPH, GROUPS, ACTIVE, TERMINAL, eventInfo, sevFamily, deviceModeText } from '../labels.js';
import { drawer, menu, closeAll } from '../ui.js';
import { lineChart } from '../charts.js';
import { badge, progressBar, progressOf, empty, kindLabel, METRIC_FR, trendText, fmtMetric } from './shared.js';
import { createTask, placementDialog, taskControl } from '../operator.js';

let current = null;
const desk = () => matchMedia('(min-width: 900px)').matches;
const pad = n => String(n).padStart(2, '0');
const dayOf = x => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();

/* ---------- petits utilitaires partagés (aussi importés par experiments.js et training.js) ---------- */
/* Heure « 18:10 » le jour même, « hier 16:10 », « 15 déc. » au-delà. */
export function clock(t) {
  if (!t) return '';
  const d = new Date(t * 1000), n = new Date(), hm = pad(d.getHours()) + ':' + pad(d.getMinutes()), diff = Math.round((dayOf(n) - dayOf(d)) / 864e5);
  if (diff <= 0) return hm; if (diff === 1) return 'hier ' + hm;
  return d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) + (d.getFullYear() !== n.getFullYear() ? ' ' + d.getFullYear() : '');
}
const nameOfTask = id => (state.tasks || []).find(x => x.id === id)?.name;
/* Raison donnée par le serveur : un identifiant de tâche devient son nom, un statut brut devient son libellé. */
export function plainReason(r) {
  return String(r || '').replace(/\bt_[0-9a-f]{6,}\b/g, id => nameOfTask(id) || 'une autre tâche')
    .replace(/\((running|ready|waiting|blocked|failed|cancelled|succeeded|held|suspended|leased|suspending)\)/g, (m, s) => '(' + (STATUS[s]?.[0] || s).toLowerCase() + ')')
    .replace(/^dependance/i, 'Dépendance');
}
export const prioWord = p => { const v = Number(p) || 0; return v === 0 ? 'Normale' : v > 0 ? 'Haute' : 'Basse' };
const machineName = id => id ? ((state.status?.workers || []).find(w => w.id === id)?.name || '') : '';
const expOf = id => id ? (state.status?.experiments || []).find(e => e.id === id) : null;
export const AGENT_NAMES = { teacher: 'Professeur', random: 'Aléatoire' };
export function agentName(a) {
  if (!a) return 'Agent';
  if (typeof a === 'object') return a.from_task ? (nameOfTask(a.from_task) || 'Modèle entraîné') : a.sha ? 'Modèle ' + String(a.sha).slice(0, 8) : 'Modèle';
  return AGENT_NAMES[a] || 'Modèle ' + String(a).slice(0, 8);
}
/* Forme + mot de l'état (jamais la couleur seule). */
const FAM = { err: 'w-fail', warn: 'w-warn', info: 'w-ac' };
export const stw = s => { const [w, k] = STATUS[s] || [s, '']; return raw(`<span class="stw ${FAM[k] || ''}">${glyph(STATUS_GLYPH[s] || 'pending').s}${esc(w)}</span>`) };
export const pst = (s, big = false) => { const k = (STATUS[s] || [])[1]; return raw(`<span class="tk-pst ${big ? 'big' : ''} ${k === 'err' ? 'fail' : k === 'warn' ? 'warn' : s === 'running' || s === 'leased' ? 'ac' : ''}">${glyph(STATUS_GLYPH[s] || 'pending').s}</span>`) };
/* Anneau d'avancement (repris du prototype) : pct 0..1, `inner` = contenu central. */
export function ring(size, stroke, pct, inner) {
  const c = size / 2, r = (size - stroke) / 2 - 2, C = 2 * Math.PI * r, a = -Math.PI / 2 + pct * 2 * Math.PI; let t = '';
  for (let k = 0; k < 60; k++) { const an = k / 60 * 2 * Math.PI - Math.PI / 2, r1 = r - stroke / 2 - 4, r2 = r1 - (k % 5 ? 2.5 : 5); t += `<line x1="${(c + r1 * Math.cos(an)).toFixed(1)}" y1="${(c + r1 * Math.sin(an)).toFixed(1)}" x2="${(c + r2 * Math.cos(an)).toFixed(1)}" y2="${(c + r2 * Math.sin(an)).toFixed(1)}"/>` }
  return `<div class="tk-ring"><svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" aria-hidden="true"><g class="r-ticks">${t}</g><circle class="r-track" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}"/><circle class="r-groove" cx="${c}" cy="${c}" r="${(r - stroke / 2 + .5).toFixed(1)}"/>`
    + (pct > 0 ? `<circle class="r-val" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}" stroke-dasharray="${(C * pct).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 ${c} ${c})"/><circle class="r-head" cx="${(c + r * Math.cos(a)).toFixed(1)}" cy="${(c + r * Math.sin(a)).toFixed(1)}" r="${stroke / 2 - 2.5}"/>` : '')
    + `</svg><div class="tk-ring-in">${inner}</div></div>`;
}
/* Courbe de tendance : `frac` = part de la largeur occupée (le reste est en pointillé : ce qui reste à faire). Valeurs réelles seulement. */
let cuid = 0;
export function curve(vals, { w = 180, h = 56, frac = 1, best = null } = {}) {
  const v = vals.filter(x => typeof x === 'number'); if (v.length < 2) return '';
  const id = 'tkc' + cuid++, T = 7, B = 7, R = 8, f = Math.max(.15, Math.min(1, frac || 1));
  let lo = Math.min(...v, best ?? Infinity), hi = Math.max(...v, best ?? -Infinity); if (hi === lo) { hi += 1; lo -= 1 }
  const X = i => 2 + i / (v.length - 1) * (w - 2 - R) * f, Y = x => T + (1 - (x - lo) / (hi - lo)) * (h - T - B);
  const pts = v.map((x, i) => [X(i), Y(x)]), line = pts.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' '), [xe, ye] = pts.at(-1);
  return `<svg class="tk-curve" viewBox="0 0 ${w} ${h}" role="img" aria-label="Tendance : dernier point ${esc(sigFr(v.at(-1)))}${best != null ? ', meilleur ' + esc(sigFr(best)) : ''}"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" class="c-a0"/><stop offset="1" class="c-a1"/></linearGradient></defs>`
    + (best != null ? `<line class="c-best" x1="2" x2="${w - R}" y1="${Y(best).toFixed(1)}" y2="${Y(best).toFixed(1)}"/>` : '') + (f < 1 ? `<line class="c-rest" x1="${xe.toFixed(1)}" x2="${w - R}" y1="${h - B}" y2="${h - B}"/>` : '')
    + `<path d="M${pts[0][0].toFixed(1)},${h - B} L${line.replace(/ /g, ' L')} L${xe.toFixed(1)},${h - B} Z" fill="url(#${id})"/><polyline class="c-line" points="${line}"/><circle class="c-dot" cx="${xe.toFixed(1)}" cy="${ye.toFixed(1)}" r="4"/></svg>`;
}
const sigFr = x => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 3 }).format(x);

/* Résultat court d'une tâche terminée : « 45/64 · 70 % » (évaluation) ou le vainqueur du duel. */
const evalAll = t => { const g = t.result?.by_difficulty && Object.values(t.result.by_difficulty)[0]; return g?.ALL?.parties ? g.ALL : null };
export function duelVerdict(t) {
  const r = t.result; if (!r || r.p == null) return '';
  const A = agentName(t.params?.agent_a), B = agentName(t.params?.agent_b);
  return r.p < 0.05 && r.a_only !== r.b_only ? (r.a_only > r.b_only ? A : B) + ' meilleur' : 'Pas de différence nette';
}
export function resultShort(t) {
  const a = evalAll(t); if (a) return `${a.victoires}/${a.parties} · ${Math.round(a.taux * 100)} %`;
  if (t.kind === 'paired_eval') return duelVerdict(t);
  return '';
}
export function subOf(t) {
  const out = [], w = machineName(t.lease_worker), p = progressOf(t);
  if (w) out.push(w);
  if (ACTIVE.has(t.status)) out.push(p.step == null ? '' : p.total ? `${num(p.step)}/${num(p.total)} · ${Math.round(p.frac * 100)} %` : 'étape ' + num(p.step));
  else if (['ready', 'waiting', 'blocked', 'held', 'suspended'].includes(t.status)) out.push(plainReason(t.reason).slice(0, 90));
  else if (t.status === 'failed') out.push(t.attempts ? `${t.attempts}\u00a0sur\u00a0${t.max_attempts}` : '');
  else if (t.status === 'succeeded') out.push(resultShort(t));
  return out.filter(Boolean).join(' · ').replace(/ %/g, '\u00a0%');
}

/* ---------- liste ---------- */
const ORDER = ['follow', 'running', 'ready', 'failed', 'done', 'fav', 'all', 'exp'];
const LABEL = { ...Object.fromEntries(Object.entries(GROUPS).map(([k, v]) => [k, v[0]])), exp: 'Par expérience' };
const STATUSES = { ...Object.fromEntries(Object.entries(GROUPS).map(([k, v]) => [k, v[1]])), follow: 'failed,running,leased,suspending,ready,waiting,blocked,suspended,held', ready: 'ready,waiting,blocked', exp: '' };   // « À suivre » garde les échecs récents ; les tâches bloquées attendent : elles sont « En file »
const FOLLOW_FAIL_S = 3 * 86400;
const EMPTY = { follow: 'Rien à suivre', running: 'Rien en cours', ready: 'Rien en file', failed: 'Aucun échec', done: 'Rien de terminé', fav: 'Aucun favori', all: 'Aucune tâche', exp: 'Aucune tâche' };
const RANK = { failed: 0, running: 1, leased: 1, suspending: 1, blocked: 2, ready: 3, waiting: 3, held: 4, suspended: 4 };
const ui = { group: 'follow', q: '' };
const countOf = g => {
  const T = state.status?.tasks; if (g === 'fav') return favs('tasks').size; if (g === 'exp') return null; if (!T) return null;
  const st = STATUSES[g]; return st ? st.split(',').reduce((a, s) => a + (T[s] || 0), 0) : Object.values(T).reduce((a, n) => a + (typeof n === 'number' ? n : 0), 0);
};
export function rowCard(t) {
  return h`<div class="tk-r" data-id="${t.id}"><button class="tk-main" data-act="task" data-id="${t.id}" data-k="r-${t.id}">${pst(t.status)}<span class="tk-t"><b>${t.name || 'Tâche'}</b><span class="tk-s">${stw(t.status)}${subOf(t) ? ' · ' + subOf(t) : ''}</span></span></button>${star('tasks', t.id)}<span class="tk-chev" aria-hidden="true">${icon('chev')}</span></div>`;
}
function progCell(t) {
  if (ACTIVE.has(t.status)) return progressOf(t).step != null ? progressBar(t) : '';
  return resultShort(t) || (t.status === 'failed' && t.attempts ? `${t.attempts}\u00a0sur\u00a0${t.max_attempts}` : '');
}
function rowTable(t) {
  const w = machineName(t.lease_worker), e = expOf(t.experiment_id);
  return h`<tr class="rw" data-act="task" data-id="${t.id}" tabindex="0" data-k="r-${t.id}"><td><div class="row tk-nowrap">${star('tasks', t.id)}<div><div class="nm">${t.name || 'Tâche'}</div><div class="sub">${kindLabel(t.kind)}${e && e.title !== t.name ? ' · ' + e.title : ''}</div></div></div></td><td>${badge(t.status)}${t.reason && !ACTIVE.has(t.status) ? h`<div class="sub tk-why">${plainReason(t.reason).slice(0, 110)}</div>` : ''}</td><td class="tk-m">${w}</td><td>${progCell(t)}</td><td class="sub tk-when">${ago(t.updated || t.created)}</td></tr>`;
}
export function mount(root, params) {
  const g0 = params.get('g'); if (g0 && LABEL[g0]) ui.group = g0;
  root.innerHTML = `<div class="tk-tools"><button class="btn pri pill-big admin-only" id="nt">${icon('plus').s}Créer une tâche</button>
    <div class="seg" id="grp" role="group" aria-label="Regroupements">${ORDER.map(k => `<button data-g="${k}" aria-pressed="${k === ui.group}">${LABEL[k]}<span class="n" data-n="${k}"></span></button>`).join('')}</div>
    <div class="tk-find"><input id="tq" type="search" placeholder="Rechercher une tâche" value="${esc(ui.q)}" aria-label="Rechercher une tâche"><button class="btn ghost ic" id="rf" aria-label="Actualiser">${icon('refresh').s}</button></div></div>
    <div id="lst" aria-live="polite"><div class="sk tk-sk"></div></div>`;
  const q = s => root.querySelector(s); let rows = [], loading = false, again = false, loaded = false, order = new Map();
  if (!session.write) q('#nt').hidden = true;
  async function load() {
    if (loading) { again = true; return } loading = true;
    try { const p = new URLSearchParams(), st = STATUSES[ui.group]; if (st) p.set('status', st); p.set('limit', '400'); rows = await api('/api/v1/tasks?' + p); state.tasks = rows; loaded = true; draw() }
    catch (e) { if (!loaded) paint(q('#lst'), h`<div class="empty">${icon('warn')}<div>Chargement impossible : ${e.message}</div><button class="btn" id="retry">Réessayer</button></div>`) }
    finally { loading = false; if (again) { again = false; load() } }
  }
  function counts(own) { root.querySelectorAll('[data-n]').forEach(s => { const n = s.dataset.n === ui.group && own != null ? own : countOf(s.dataset.n); s.textContent = n == null ? '' : n }) }
  function expSections(list) {
    const exps = new Map((state.status?.experiments || []).map(e => [e.id, e])), by = new Map();
    for (const t of list) { const k = t.experiment_id || ''; if (!by.has(k)) by.set(k, []); by.get(k).push(t) }
    const word = { active: 'En cours', paused: 'En pause', cancelled: 'Annulée', completed: 'Terminée', done: 'Terminée' };
    return [...by.entries()].sort((a, b) => !a[0] - !b[0]).map(([k, ts]) => {
      const e = exps.get(k);
      return h`<p class="sr-g">${e ? 'Expérience ' + (e.title || '') : 'Sans expérience'}</p><div class="card tk-list">${e ? h`<div class="tk-r tk-xr"><button class="tk-main" data-xp="${k}" data-k="xp-${k}"><span class="tk-pst">${icon('pilot').s}</span><span class="tk-t"><b>${e.title || 'Expérience'}</b><span class="tk-s">${word[e.status] || e.status} · priorité ${prioWord(e.priority).toLowerCase()}</span></span></button><span class="tk-chev" aria-hidden="true">${icon('chev')}</span></div>` : ''}${ts.map(rowCard)}</div>`;
    });
  }
  function draw() {
    const needle = ui.q.toLowerCase(), fv = favs('tasks'), now = Date.now() / 1000;
    const grp = rows.filter(t => ui.group !== 'fav' || fv.has(t.id)).filter(t => ui.group !== 'follow' || t.status !== 'failed' || now - (t.finished || t.updated || 0) < FOLLOW_FAIL_S); counts(loaded ? grp.length : null);
    const list = grp.filter(t => !needle || (t.name + ' ' + kindLabel(t.kind) + ' ' + (expOf(t.experiment_id)?.title || '') + ' ' + (STATUS[t.status]?.[0] || '')).toLowerCase().includes(needle));
    if (ui.group === 'follow') list.sort((a, b) => (RANK[a.status] ?? 5) - (RANK[b.status] ?? 5));
    list.sort((a, b) => fv.has(b.id) - fv.has(a.id));                      // favoris d'abord (tri stable)
    if (document.body.classList.contains('has-layer') && order.size) list.sort((a, b) => (order.get(a.id) ?? 1e9) - (order.get(b.id) ?? 1e9));   // un tiroir est ouvert : l'ordre ne bouge pas
    else order = new Map(list.map((t, i) => [t.id, i]));
    let html;
    if (!list.length) html = String(h`<div class="tk-empty">${empty(rows.length ? 'Aucune tâche ne correspond à la recherche' : EMPTY[ui.group], 'tasks')}${!rows.length && ui.group === 'all' ? raw('<button class="btn pri admin-only" data-do="new">' + icon('plus').s + 'Créer une tâche</button>') : ''}</div>`);
    else if (ui.group === 'exp') html = expSections(list).join('');
    else if (desk()) html = String(h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>État</th><th>Machine</th><th>Avancement</th><th>Activité</th></tr></thead><tbody id="tb">${list.map(rowTable)}</tbody></table></div>`);
    else html = String(h`<div class="card tk-list">${list.map(rowCard)}</div>`);
    paint(q('#lst'), html);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  q('#grp').onclick = e => { const b = e.target.closest('button[data-g]'); if (!b) return; ui.group = b.dataset.g; q('#grp').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); history.replaceState(null, '', '#/taches' + (ui.group === 'follow' ? '' : '?g=' + ui.group)); loaded = false; paint(q('#lst'), '<div class="sk tk-sk"></div>'); load() };
  q('#tq').oninput = e => { ui.q = e.target.value; draw() }; q('#rf').onclick = load; q('#nt').onclick = () => createTask().catch(e => toast(e.message, 'err'));
  root.addEventListener('click', e => {
    if (e.target.closest('#retry')) { load(); return }
    if (e.target.closest('[data-do=new]')) { createTask().catch(x => toast(x.message, 'err')); return }
    const x = e.target.closest('[data-xp]'); if (x) import('./experiments.js').then(m => m.openExperiment(x.dataset.xp)).catch(err => toast(err.message, 'err'));
  });
  root.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('tr.rw')) e.target.click() });
  const mq = matchMedia('(min-width: 900px)'), onMq = () => draw(); mq.addEventListener?.('change', onMq);
  load();
  let t = null; const soon = () => { clearTimeout(t); t = setTimeout(load, 700) };
  return {
    update(w) { if (['delta', 'refresh', 'events'].includes(w)) soon(); if (w === 'status') draw(); if (current && ['events', 'refresh', 'delta'].includes(w)) current.refresh() },
    destroy() { clearTimeout(t); mq.removeEventListener?.('change', onMq); current?.close() },
  };
}

/* ---------- fiche de tâche ---------- */
const hmDur = s => s < 90 ? Math.round(s) + ' s' : s < 5400 ? Math.round(s / 60) + ' min' : (s / 3600).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' h';
const mono = v => raw('<span class="mono">' + esc(v) + '</span>');
const kv = rows => { const r = rows.filter(x => x && x[1] != null && x[1] !== ''); return r.length ? h`<div class="card tk-kv"><dl class="facts">${r.map(([k, v]) => h`<dt>${k}</dt><dd>${v}</dd>`)}</dl></div>` : '' };
const DIFF = [['Easy', 'Facile'], ['Medium', 'Moyen'], ['Hard', 'Difficile'], ['Impossible', 'Impossible']];
const metricKeys = rows => [...new Set(rows.flatMap(r => Object.keys(r).filter(k => typeof r[k] === 'number' && !['t', 'seq', 'update', 'step'].includes(k))))];
const prefKey = keys => keys.find(k => /winrate|score|return|reward/i.test(k)) || null;
const sheetLink = (icn, title, sub, attrs = '') => raw(`<${attrs ? 'button' : 'div'} class="card tk-link" ${attrs}><span class="tk-pst">${icon(icn).s}</span><span class="mr-t"><b>${esc(title)}</b><span>${esc(sub)}</span></span>${attrs ? icon('chev', 'chev').s : ''}</${attrs ? 'button' : 'div'}>`);

function hero(t, w, rows) {
  const p = progressOf(t), now = Date.now() / 1000, pr = t.progress || {}, el = pr.wall_s || pr.elapsed_s || (t.started ? now - t.started : 0);
  const eta = ACTIVE.has(t.status) && p.frac && p.frac > .01 && p.frac < 1 && el > 20 ? el * (1 - p.frac) / p.frac : null;
  const inner = p.frac != null ? `<div class="tk-ring-n">${Math.round(p.frac * 100)}<small>%</small></div><div class="tk-ring-s">${esc(num(p.step))}/${esc(num(p.total))}</div>` : p.step != null ? `<div class="tk-ring-n xs">${esc(num(p.step))}</div><div class="tk-ring-s">étape</div>` : `<div class="tk-ring-n xs">0</div>`;
  const keys = metricKeys(rows || []), k = prefKey(keys), vals = k ? rows.map(r => r[k]).filter(x => typeof x === 'number') : [];
  const last = vals.at(-1), best = vals.length ? Math.max(...vals) : null;
  return h`<section class="tk-hero" aria-label="Avancement"><div class="tk-hero-top">${raw(ring(128, 14, p.frac || 0, inner))}<div class="tk-hero-r"><div class="tk-hero-st">${glyph(STATUS_GLYPH[t.status] || 'running')}${(STATUS[t.status] || [t.status])[0]}${w ? ' · ' + w : ''}</div>
    ${eta ? h`<div class="k">Fin vers</div><div class="tk-hero-end">${clock(now + eta)}</div>` : t.started ? h`<div class="k">Démarrée</div><div class="tk-hero-end sm">${clock(t.started)}</div>` : ''}</div></div>
    ${vals.length > 1 ? h`<div class="tk-band"><div class="hb-l"><span class="k">${METRIC_FR[k]?.[0]?.replace(/ \(.*\)/, '') || k}</span><b>${fmtMetric(k, last)}</b></div>${raw(curve(vals.slice(-200), { frac: p.frac || 1, best }))}<div class="hb-r"><span class="k">Meilleur</span><b>${fmtMetric(k, best)}</b></div></div>` : ''}</section>`;
}
function live(w) {
  const lv = w?.live || {}, hw = w?.hw || {}, out = [], gpu = hw.gpus?.[0], gu = Array.isArray(lv.gpu_util) ? lv.gpu_util[0] : null, vf = Array.isArray(lv.vram_free_gb) ? lv.vram_free_gb[0] : null;
  if (lv.cpu_pct != null) out.push(['Processeur', mono(Math.round(lv.cpu_pct) + ' %')]);
  if (hw.ram_gb && lv.ram_avail_gb != null) out.push(['Mémoire', mono(num(hw.ram_gb - lv.ram_avail_gb) + '/' + num(hw.ram_gb) + ' Go')]);
  if (gpu && gu != null) out.push(['GPU', mono(Math.round(gu) + ' %')]);
  if (gpu?.vram_gb && vf != null) out.push(['VRAM', mono(num(gpu.vram_gb - vf) + '/' + num(gpu.vram_gb) + ' Go')]);
  return out;
}
function stateCard(t, err) {
  const [word] = STATUS[t.status] || [t.status], fin = t.finished || t.updated, t0 = Date.now() / 1000;
  const meta = TERMINAL.has(t.status) ? h`${clock(fin)}${t0 - fin < 3600 ? raw('<br>' + esc(ago(fin))) : ''}` : ['ready', 'waiting'].includes(t.status) ? h`priorité ${prioWord(t.priority).toLowerCase()}` : h`depuis ${clock(t.updated)}`;
  const reason = plainReason(t.reason);
  return h`<section class="card tk-state"><div class="tk-state-h">${pst(t.status, true)}<span class="tk-state-w">${word}</span><span class="tk-state-m mono">${meta}</span></div>
    ${reason ? h`<p class="tk-cause ${t.status === 'failed' ? 'fail' : ''}">${reason}</p>` : ''}
    ${t.status === 'failed' && t.attempts ? h`<div class="tk-tries" role="img" aria-label="${plural(t.attempts, 'tentative')} sur ${t.max_attempts}">${raw(Array.from({ length: Math.min(t.max_attempts || t.attempts, 8) }, (_, i) => `<i class="${i < t.attempts ? 'on' : ''}"></i>`).join(''))}<span class="mono">${plural(t.attempts, 'tentative')} sur ${t.max_attempts}</span></div>` : ''}
    ${err && err !== t.reason ? h`<details class="tk-raw"><summary>Erreur du worker</summary><pre class="json">${err}</pre></details>` : ''}</section>`;
}
function resultCard(t) {
  const r = t.result; if (!r) return '';
  const a = evalAll(t);
  if (a) {
    const g = Object.values(r.by_difficulty)[0], ci = Array.isArray(a.ic95) && a.ic95[1] - a.ic95[0] < .95 ? ` · ${Math.round(a.ic95[0] * 100)} à ${Math.round(a.ic95[1] * 100)} %` : '';
    return h`<section class="card tk-res"><div class="tk-res-h"><b>${METRIC_FR.winrate[0]}</b><span class="k">${clock(t.finished)}${machineName(t.lease_worker) ? ' · ' + machineName(t.lease_worker) : ''}</span></div>
      <div class="tk-res-big"><strong>${Math.round(a.taux * 100)} %</strong><span class="k">${a.victoires}/${a.parties} victoires${ci}</span></div>
      <div class="tk-bars">${DIFF.filter(([k]) => g[k]).map(([k, l]) => h`<div><span>${l}</span><i style="--v:${g[k].parties ? g[k].victoires / g[k].parties : 0}"></i><b class="mono">${g[k].victoires}/${g[k].parties}</b></div>`)}</div></section>`;
  }
  if (t.kind === 'paired_eval' && r.p != null) {
    const A = agentName(t.params?.agent_a), B = agentName(t.params?.agent_b), p = r.p < 0.001 ? 'p < 0,001' : 'p = ' + r.p.toLocaleString('fr-FR', { maximumSignificantDigits: 2 });
    return h`<section class="card tk-res"><div class="tk-res-h"><b>${duelVerdict(t)}</b><span class="k">${clock(t.finished)}</span></div><p class="k">${plural(r.n, 'paire')} · ${p}</p>
      <div class="tk-duel"><span><span class="k">${A} gagne</span><b>${r.a_wins}</b></span><span><span class="k">${B} gagne</span><b>${r.b_wins}</b></span></div></section>`;
  }
  const s = r.summary && String(r.summary).length > 3 ? String(r.summary) : '';
  return s ? h`<section class="card tk-res"><div class="tk-res-h"><b>Résultat</b></div><p>${s}</p></section>` : '';
}
const resultTab = t => t.kind === 'paired_eval' ? 'paired' : 'evals';

export async function openTask(id) {
  closeAll();
  const known = (state.tasks || []).find(x => x.id === id);
  const d = drawer({ title: known?.name || 'Tâche', sub: known ? kindLabel(known.kind) : '', tabs: [['resume', 'Résumé'], ['metrics', 'Métriques'], ['logs', 'Journal'], ['config', 'Configuration']], body: '<div class="sk tk-sk"></div>' });
  d.footer.classList.add('tk-foot'); d.el.classList.add('tk-drawer');
  let tab = 'resume', task = null, stop = false, ctx = { rows: null, deps: [] }, mkey = '', metricRows = [];
  const mine = () => { try { return decodeURIComponent(location.hash.split('?')[0].split('/')[2] || '') === id } catch { return false } };
  d.onClose = () => { stop = true; clearTimeout(rt); if (current === d) current = null; if (mine() && location.hash.startsWith('#/taches/')) history.replaceState(null, '', '#/taches' + (ui.group === 'follow' ? '' : '?g=' + ui.group)) };
  current = d;
  const workerOf = t => (state.status?.workers || []).find(w => w.id === t.lease_worker);
  /* ----- pied : bouton principal selon l'état, « … » pour le reste ----- */
  const PRI = { retry: ['Relancer', 'retry'], suspend: ['Suspendre', 'pause'], priority: ['Changer la priorité', 'sliders'], resume: ['Reprendre', 'play'], copy: ['Relancer une copie', 'retry'], results: ['Voir dans Résultats', 'results'] };
  const primaryOf = t => {
    const s = t.status;
    if (s === 'failed') return 'retry'; if (ACTIVE.has(s)) return s === 'suspending' ? 'wait' : 'suspend'; if (['ready', 'waiting'].includes(s)) return 'priority'; if (['suspended', 'held'].includes(s)) return 'resume';
    if (s === 'succeeded' && ['eval', 'paired_eval'].includes(t.kind)) return 'results'; if (TERMINAL.has(s)) return 'copy'; return '';
  };
  const primary = t => {
    const k = primaryOf(t); if (!k) return ''; if (k === 'wait') return `<button class="btn pri" disabled>${icon('pause').s}Suspension…</button>`;
    return `<button class="btn pri ${k === 'results' ? '' : 'admin-only'}" data-do="${k}">${icon(PRI[k][1]).s}${PRI[k][0]}</button>`;
  };
  const moreItems = t => {
    const s = t.status, W = session.write, it = [], pa = primaryOf(t), add = (a, label, ic) => { if (a !== pa) it.push({ label, icon: ic, run: () => go(a) }) };
    if (W) {
      if (s === 'failed') add('place', 'Relancer ailleurs', 'elsewhere');
      else if (!TERMINAL.has(s) && s !== 'suspending') add('place', ACTIVE.has(s) ? 'Déplacer sur une autre machine' : ['held', 'suspended'].includes(s) ? 'Relancer ailleurs' : 'Choisir une machine', 'elsewhere');
      if (TERMINAL.has(s)) add('copy', 'Relancer une copie', 'copy');
      if (!TERMINAL.has(s)) add('priority', 'Changer la priorité', 'sliders');
      if (!['leased', 'running', 'suspending', 'succeeded', 'cancelled'].includes(s)) add('version', 'Version du code', 'branch');
      if (['ready', 'waiting'].includes(s)) add('suspend', 'Suspendre', 'pause');
    }
    it.push({ label: 'Copier le lien', icon: 'link', run: () => go('link') }, { label: 'Copier la configuration', icon: 'copy', run: () => go('copycfg') });
    return it;
  };
  const footer = t => { d.footer.innerHTML = `<p class="tk-ferr" role="alert" hidden></p>${primary(t)}<button class="btn ic" data-do="more" aria-label="Autres actions" aria-haspopup="menu">${icon('more').s}</button>`; if (!session.write) d.footer.querySelectorAll('.admin-only').forEach(b => b.hidden = true) };
  const cfgText = t => JSON.stringify({ mode_de_calcul: t.device_mode || null, paramètres: t.params, profil: t.env, matériel: t.req, dépendances: t.deps, initialisation: t.init_from, placement: t.placement }, null, 2);
  async function go(a, btn) {
    const ferr = d.footer.querySelector('.tk-ferr'); if (ferr) ferr.hidden = true;
    try {
      if (a === 'copy') await placementDialog(id, true); else if (a === 'place') await placementDialog(id, false);
      else if (['retry', 'resume'].includes(a)) { if (btn) btn.disabled = true; await taskControl(a, id) }
      else if (['priority', 'suspend', 'cancel', 'version'].includes(a)) await taskControl(a, id);
      else if (a === 'link') copy(location.origin + '/#/taches/' + encodeURIComponent(id), 'Lien copié.');
      else if (a === 'copycfg') copy(cfgText(task), 'Configuration copiée.');
      else if (a === 'results') { d.close(); location.hash = '#/comparateur?t=' + resultTab(task) }
      else if (a === 'exp') { const m = await import('./experiments.js'); m.openExperiment(task.experiment_id) }
    } catch (x) { if (ferr) { ferr.textContent = x.message; ferr.hidden = false } else toast(x.message, 'err') } finally { if (btn) btn.disabled = false }
  }
  /* ----- chargement ----- */
  async function load() {
    try { task = await api('/api/v1/tasks/' + encodeURIComponent(id)) } catch (e) { if (!stop) d.body.innerHTML = `<div class="empty">${icon('warn').s}<div>${esc(e.message)}</div></div>`; return }
    if (stop) return;
    const w = workerOf(task);
    d.setSub([kindLabel(task.kind), machineName(task.lease_worker)].filter(Boolean).join(' · ')); d.el.querySelector('h2').textContent = task.name || 'Tâche';
    d.el.querySelector('header .btn[data-act=fav]')?.remove(); d.el.querySelector('[data-close]').insertAdjacentHTML('beforebegin', star('tasks', id).s);
    footer(task);
    if (ACTIVE.has(task.status) || task.kind === 'ppo_train') { try { ctx.rows = await api('/api/v1/tasks/' + encodeURIComponent(id) + '/metrics?n=300') } catch { ctx.rows = null } } else ctx.rows = null;
    if (['failed', 'blocked', 'waiting', 'ready'].includes(task.status)) { try { ctx.deps = (await api('/api/v1/tasks?status=waiting,ready,blocked,held,suspended&limit=400')).filter(x => x.id !== id && (x.deps || []).some(dp => (typeof dp === 'string' ? dp : dp?.task) === id)) } catch { ctx.deps = [] } } else ctx.deps = [];
    if (stop) return; show(w);
  }
  let rt = null; d.refresh = () => { if (stop) return; clearTimeout(rt); rt = setTimeout(load, 700) };
  function show(w) {
    if (!task) return; w = w || workerOf(task);
    if (tab === 'resume') {
      const t = task, err = (t.events || []).find(e => e.data?.error)?.data.error, ex = expOf(t.experiment_id), A = ACTIVE.has(t.status);
      const dl = ctx.deps.length ? sheetLink('queue', 'Bloque aussi ' + plural(ctx.deps.length, 'tâche'), ctx.deps.slice(0, 3).map(x => x.name).join(', ') + (ctx.deps.length > 3 ? ' et ' + (ctx.deps.length - 3) + ' autres' : '')) : '';
      const target = t.placement?.workers?.length ? t.placement.workers.map(x => machineName(x) || 'Machine').join(' ou ') : t.placement?.best ? 'Meilleure disponible' : 'Première disponible';
      const rows = [A || t.status === 'failed' ? ['Machine', machineName(t.lease_worker)] : ['Machine', TERMINAL.has(t.status) ? machineName(t.lease_worker) : target], ['Type', kindLabel(t.kind)],
        ...(A ? live(w) : []), ['Tentatives', t.status === 'failed' && t.attempts ? mono(t.attempts + ' sur ' + t.max_attempts) : ''], ['Dernier échec', t.status === 'failed' ? mono(clock(t.finished)) : ''],
        ['Priorité', ['ready', 'waiting', 'suspended', 'held', 'blocked'].includes(t.status) || Number(t.priority) ? prioWord(t.priority) + (Number(t.priority) ? ' · ' + t.priority : '') : ''], ['Version du code', t.resolved?.version || (t.version && t.version !== 'latest') ? mono(String(t.resolved?.version || t.version).slice(0, 12)) : ''], ['Créée', clock(t.created)]];
      paint(d.body, h`${A ? hero(t, machineName(t.lease_worker), ctx.rows) : stateCard(t, err)}${resultCard(t)}${dl}${ex ? sheetLink('pilot', 'Expérience ' + (ex.title || ''), plural(ex.n || 1, 'tâche') + (ex.n > 1 ? ' liées' : ' liée'), 'data-do="exp"') : ''}${kv(rows)}
        ${!TERMINAL.has(t.status) ? h`<section class="tk-zone admin-only"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list"><button class="cr-row dng" data-do="cancel"><span class="cr-i">${icon('stop')}</span><span>Annuler ${t.name || 'la tâche'}</span></button></div></section>` : ''}`);
      if (!session.write) d.body.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
    } else if (tab === 'config') {
      const t = task, cfg = cfgText(t), r = t.req || {};
      paint(d.body, h`${kv([['Identifiant', mono(t.id)], ['Type', kindLabel(t.kind)], ['Expérience', expOf(t.experiment_id)?.title || ''], ['Mode de calcul', deviceModeText(t) === '—' ? '' : deviceModeText(t)], ['Périphérique', t.device_used ? mono(t.device_used) : ''],
        ['Exigences', [r.cores ? plural(r.cores, 'cœur') : '', r.ram_gb ? r.ram_gb + ' Go de RAM' : '', r.vram_gb ? r.vram_gb + ' Go de VRAM' : ''].filter(Boolean).join(' · ')], ['Point de reprise', t.checkpoint_sha ? mono(t.checkpoint_sha.slice(0, 12)) : '']])}
        <div class="card"><div class="card-h"><h3>Configuration d’origine</h3><span class="sp"></span><button class="btn sm" data-do="copycfg">${icon('copy').s}Copier</button></div><pre class="json">${cfg}</pre></div>`);
    } else if (tab === 'logs') {
      const ev = (state.events.filter(e => e.task_id === id)).slice(-80), all = task.events || [], rows = (all.length ? all : ev).slice().sort((a, b) => b.seq - a.seq).slice(0, 120);
      paint(d.body, rows.length ? h`<div class="card"><div class="tl">${rows.map(e => { const [l, ic, f] = eventInfo(e), fam = f || sevFamily(e); return h`<div class="e"><span class="ev-i ${fam}">${icon(ic)}</span><div class="tk-ev"><div class="nm">${l}</div>${e.data?.error ? h`<pre class="json">${e.data.error}</pre>` : ''}${e.cause ? h`<div class="sub">${e.cause}</div>` : ''}</div><span class="sub">${clock(e.t)}</span></div>` })}</div></div>` : empty('Aucun événement pour cette tâche', 'logs'));
    } else if (tab === 'metrics') metricsView();
  }
  async function metricsView() {
    const first = mkey !== id + ':' + tab; if (first) { mkey = id + ':' + tab; clearPaint(d.body); d.body.innerHTML = '<div class="sk tk-sk"></div>' }
    let data = metricRows; try { data = metricRows = await api('/api/v1/tasks/' + encodeURIComponent(id) + '/metrics?n=600') } catch { }
    if (stop || tab !== 'metrics') return;
    const keys = metricKeys(data);
    if (!keys.length) { d.body.innerHTML = String(empty(ACTIVE.has(task.status) ? 'Pas encore de point mesuré' : 'Aucune métrique remontée', 'pulse')); mkey = ''; return }
    const sel = d.body.querySelector('#mk'), pref = sel?.value || prefKey(keys) || keys[0];
    if (!sel) {
      d.body.innerHTML = String(h`<div class="card tk-met"><label class="f">Métrique<select id="mk">${keys.map(k => h`<option value="${k}" ${k === pref ? raw('selected') : ''}>${METRIC_FR[k]?.[0] || k}</option>`)}</select></label><div class="tk-met-s" id="ms"></div><div class="chart" id="ch"></div></div>${task.kind === 'ppo_train' ? h`<a class="btn" href="#/entrainements?t=${encodeURIComponent(id)}" data-xclose>${icon('chart').s}Toutes les courbes d’entraînement</a>` : ''}`);
      d.body.querySelector('#mk').onchange = draw;
    }
    draw();
    function draw() {
      const k = d.body.querySelector('#mk').value, pts = metricRows.map((r, i) => [r.update ?? r.step ?? i, r[k]]).filter(p => typeof p[1] === 'number'), last = pts.at(-1);
      d.body.querySelector('#ms').innerHTML = last ? String(h`<b>${fmtMetric(k, last[1])}</b><span class="sub">${pts.length > 1 ? trendText(k, pts[0][1], last[1]) + ' · ' : ''}${plural(pts.length, 'point')}</span>`) : '';
      lineChart(d.body.querySelector('#ch'), pts, { yLabel: METRIC_FR[k]?.[0] || k, xLabel: 'étape' });
    }
  }
  d.onTab(t => { tab = t; clearPaint(d.body); mkey = ''; show() });
  d.footer.onclick = e => { const b = e.target.closest('[data-do]'); if (!b || !task) return; if (b.dataset.do === 'more') { menu(b, moreItems(task)); return } go(b.dataset.do, b) };
  d.body.onclick = e => { const b = e.target.closest('[data-do]'); if (b) { go(b.dataset.do); return } if (e.target.closest('[data-xclose]')) d.close() };
  await load();
}
