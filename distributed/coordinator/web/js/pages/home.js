/* Accueil : etat global en un coup d'oeil (KPI + tendances de la session), machines, activite recente, alertes, experiences, stockage et champion. */
import { state } from '../api.js';
import { h, raw, esc, icon, num, ago, bytes, paint } from '../util.js';
import { spark } from '../charts.js';
import { EVENTS, eventInfo, sevFamily, pcState } from '../labels.js';
import { machineCard, empty, badge } from './shared.js';
import { visibleAlerts, snooze } from '../live.js';
import { openTask } from './tasks.js';

function K(label, value, sub, series, { href, tone = '', unit = '' } = {}) {
  const tag = href ? 'a' : 'div';
  return raw(`<${tag} class="card kpi" ${href ? `href="${esc(href)}" style="text-decoration:none;color:inherit"` : ''}><span class="l">${esc(label)}</span><span class="v ${tone}">${esc(value)}${unit ? ` <small>${esc(unit)}</small>` : ''}</span><span class="s">${esc(sub)}</span>${series ? spark(series, { color: tone === 'err' ? 'var(--err)' : 'var(--acc)' }) : ''}</${tag}>`);
}
function activity(events) {
  const rows = [...events].reverse().filter(e => !['decision'].includes(e.type)).slice(0, 14);
  if (!rows.length) return empty('Aucune activité pour le moment.', 'pulse');
  return h`<div class="tl">${rows.map(e => {
    const [label, ic, fam] = eventInfo(e), f = fam || sevFamily(e);
    return h`<div class="e"><span class="ev-i ${f}">${icon(ic)}</span><div style="min-width:0"><div class="nm" style="font-size:13.5px">${label}</div><div class="sub" style="overflow-wrap:anywhere">${e.task_id ? raw(`<a href="#/taches/${encodeURIComponent(e.task_id)}">${esc(e.task_id)}</a>`) : ''}${e.task_id && e.worker_id ? ' · ' : ''}${e.worker_id ? (state.status?.workers.find(w => w.id === e.worker_id)?.name || e.worker_id) : ''}</div></div><span class="sub" title="${esc(new Date(e.t * 1000).toLocaleString('fr-FR'))}">${ago(e.t)}</span></div>`;
  })}</div>`;
}
function alertsCard() {
  const vis = visibleAlerts();
  if (!vis.length) return h`<div class="empty" style="padding:22px">${icon('check')}<div>Aucune alerte active.</div></div>`;
  return h`<div class="grid" style="gap:10px">${vis.slice(0, 5).map(a => h`<div class="alert al-${a.severity}"><div class="row" style="justify-content:space-between"><b>${a.title}</b>${a.count > 1 ? raw(`<span class="badge">${a.count}</span>`) : ''}</div>${a.detail ? h`<div class="mut">${a.detail}</div>` : ''}${a.cause ? h`<div class="why"><b>Cause probable :</b> ${a.cause}</div>` : ''}${a.advice ? h`<div class="why"><b>Que faire :</b> ${a.advice}</div>` : ''}<div class="row" style="margin-top:4px"><button class="btn sm ghost" data-act="snooze" data-key="${a.key}" data-sec="3600" data-k="sn-${a.key}">Reporter 1 h</button><button class="btn sm ghost" data-act="snooze" data-key="${a.key}" data-sec="86400">24 h</button></div></div>`)}${vis.length > 5 ? h`<div class="sub">… et ${vis.length - 5} autre(s)</div>` : ''}</div>`;
}
function experiments(S) {
  const ex = S.experiments || [];
  if (!ex.length) return empty('Aucune expérience. Créez une tâche pour en démarrer une.', 'flask');
  return h`<div class="grid" style="gap:12px">${ex.slice(0, 6).map(e => {
    const n = e.n || 0, ok = e.ok || 0, ko = e.ko || 0, run = e.run || 0, rest = Math.max(0, n - ok - ko - run), pc = x => n ? (x / n * 100).toFixed(1) : 0;
    return h`<div><div class="row" style="justify-content:space-between"><span class="nm">${e.title || e.id}</span><span class="sub">${ok}/${n} réussies${ko ? raw(` · <span class="err">${ko} échec(s)</span>`) : ''}${run ? ` · ${run} en cours` : ''}</span></div>
      <div class="stack" style="margin-top:6px" role="img" aria-label="${ok} réussies, ${ko} échouées, ${run} en cours, ${rest} en attente"><i style="width:${pc(ok)}%;background:var(--ok)"></i><i style="width:${pc(run)}%;background:var(--info)"></i><i style="width:${pc(ko)}%;background:var(--err)"></i><i style="width:${pc(rest)}%;background:var(--line2)"></i></div></div>`;
  })}</div>`;
}
export function mount(root) {
  root.innerHTML = `<div class="grid g5 kpis" id="kp"></div><div class="split"><div class="grid" style="gap:14px;align-content:start"><section class="card"><div class="card-h"><h2>Machines</h2><span class="sub" id="mcount"></span><a class="btn sm" href="#/machines">Tout voir</a></div><div class="fleet" id="fl"></div></section><section class="card"><div class="card-h"><h2>Expériences</h2><a class="btn sm" href="#/taches">Tâches</a></div><div id="ex"></div></section></div>
    <div class="grid" style="gap:14px;align-content:start"><section class="card" id="alcard"><div class="card-h"><h2>Alertes</h2><span class="sub">regroupées, une par cause</span></div><div id="al"></div></section><section class="card"><div class="card-h"><h2>Activité récente</h2><a class="btn sm" href="#/journaux">Journaux</a></div><div id="ac"></div></section><section class="card" id="inf"></section></div></div>`;
  const q = s => root.querySelector(s);
  function draw() {
    const S = state.status; if (!S) { q('#kp').innerHTML = '<div class="card sk" style="height:96px"></div>'.repeat(5); return }
    const Hh = state.history, T = S.tasks || {}, W = S.workers, on = W.filter(w => w.online), busy = on.filter(w => w.task).length, free = on.filter(w => !w.task && !w.paused).length, st = S.storage, used = st.quota_bytes ? st.used_bytes / st.quota_bytes : 0;
    paint(q('#kp'), K('Machines en ligne', `${on.length}/${W.length}`, `${busy} occupée(s) · ${free} libre(s)`, Hh.map(x => x.online), { href: '#/machines' }) + K('Tâches en cours', (T.running || 0) + (T.leased || 0), `${(T.ready || 0) + (T.waiting || 0)} en file · ${T.blocked || 0} bloquée(s)`, Hh.map(x => x.running), { href: '#/taches' })
      + K('Réussies', T.succeeded || 0, 'depuis le début', Hh.map(x => x.done)) + K('Échouées', T.failed || 0, T.failed ? 'à examiner' : 'aucune', Hh.map(x => x.failed), { href: T.failed ? '#/taches?g=failed' : '', tone: T.failed ? 'err' : '' }) + K('Stockage', Math.round(used * 100), `${bytes(st.used_bytes)} / ${bytes(st.quota_bytes)}`, null, { unit: '%', tone: used > .85 ? 'err' : '' }));
    q('#mcount').textContent = `${on.length} en ligne`;
    paint(q('#fl'), W.length ? W.slice(0, 6).map(w => machineCard(w)).join('') : empty('Aucune machine enrôlée. Ajoutez-en une depuis Machines.', 'server'));
    paint(q('#ex'), experiments(S));
    const champ = S.champion;
    paint(q('#inf'), h`<div class="card-h"><h2>Référence</h2></div><dl class="facts"><dt>Champion</dt><dd>${champ ? raw(`<span class="mono">${esc(champ.sha.slice(0, 12))}</span> <span class="sub">${esc(champ.compare_key || '')}</span>`) : 'Aucun'}</dd><dt>Versions</dt><dd>${S.versions.filter(v => v.status === 'approved').length} approuvée(s) sur ${S.versions.length}</dd><dt>Publication</dt><dd>${Object.entries(S.publish || {}).map(([k, v]) => k + ' ' + v).join(' · ') || 'rien en attente'}</dd></dl>`.s);
  }
  function drawEvents() { paint(q('#ac'), activity(state.events)) }
  function drawAlerts() { paint(q('#al'), alertsCard()) }
  draw(); drawEvents(); drawAlerts();
  root.addEventListener('click', e => { const b = e.target.closest('[data-act=snooze]'); if (b) snooze(b.dataset.key, +b.dataset.sec) });
  return { update(w) { if (['status', 'delta', 'refresh'].includes(w)) draw(); if (w === 'events') drawEvents(); if (w === 'alerts') drawAlerts(); if (w === 'status') { drawEvents() } }, destroy() { } };
}
