/* Expériences et interventions : ce qui demande une décision humaine en premier (interventions non traitées, échecs définitifs avec leur classe d'erreur
   et la conduite à tenir, tâches bloquées), puis les tâches en reprise automatique et l'avancement de chaque expérience par statut.
   Données : /api/v1/x/experiments/overview (ext_training.py) ; « Marquer comme traité » = POST /api/v1/events/ack (administrateur). */
import { api, session } from '../api.js';
import { h, raw, esc, icon, ago, dur, paint, toast } from '../util.js';
import { STATUS, EVENTS } from '../labels.js';
import { badge, empty, kindLabel } from './shared.js';

const CLS = { config: 'configuration', oom: 'mémoire', gpu: 'GPU', disk: 'disque', network: 'réseau', env: 'environnement', engine: 'moteur', version: 'version', timeout: 'délai / bail', data: 'données', diverge: 'divergence', crash: 'plantage', inconnue: 'inconnue' };
const ORDER = ['succeeded', 'running', 'leased', 'suspending', 'ready', 'waiting', 'held', 'suspended', 'blocked', 'failed', 'cancelled'];
const COLOR = { succeeded: 'var(--ok)', running: 'var(--info)', leased: 'var(--info)', suspending: 'var(--warn)', ready: 'var(--acc)', waiting: 'var(--warn)', held: 'var(--warn)', suspended: 'var(--warn)', blocked: 'var(--err)', failed: 'var(--err)', cancelled: 'var(--line2)' };
const clsBadge = c => raw(`<span class="badge ${['data', 'diverge', 'config', 'engine'].includes(c) ? 'err' : 'warn'}" title="classe d’erreur : ${esc(c)}">${esc(CLS[c] || c)}</span>`);
const tlink = (id, name) => h`<a href="#/taches/${encodeURIComponent(id)}">${name || id}</a>`;

function attention(D) {
  if (!D.attention.length) return h`<div class="empty" style="padding:18px">${icon('check')}<div>Aucune intervention en attente.</div></div>`;
  return h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Quand</th><th>Événement</th><th>Détail</th><th></th></tr></thead><tbody>${D.attention.map(a => {
    const s = a.summary || {}, lab = (EVENTS[a.type] || [a.type.replaceAll('_', ' ')])[0];
    return h`<tr><td class="sub" style="white-space:nowrap">${ago(a.t)}</td><td><div class="nm">${lab}</div><div class="sub">${a.task_id ? tlink(a.task_id) : ''}${a.worker_id ? ' · ' + a.worker_id : ''}</div></td>
      <td style="max-width:520px;overflow-wrap:anywhere">${s.error_class ? clsBadge(s.error_class) : ''} ${s.reason || s.why || ''}${s.advice ? h`<div class="sub"><b>Que faire :</b> ${s.advice}</div>` : ''}${s.error ? h`<details><summary class="sub">Erreur brute</summary><pre class="json">${s.error}</pre></details>` : ''}</td>
      <td style="text-align:right"><button class="btn sm admin-only" data-ack="${a.seq}" data-k="ack-${a.seq}">Marquer comme traité</button></td></tr>`;
  })}</tbody></table></div>`;
}
function failures(D) {
  if (!D.failures.length) return empty('Aucune tâche en échec définitif.', 'check');
  const by = Object.entries(D.failures_by_class).sort((a, b) => b[1] - a[1]);
  return h`<div class="row" style="gap:6px;margin-bottom:8px">${by.map(([c, n]) => h`${clsBadge(c)}<span class="sub">× ${n}</span>`)}</div>
    <div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>Classe</th><th>Tentatives</th><th>Raison et conduite à tenir</th><th>Quand</th></tr></thead><tbody>${D.failures.slice(0, 60).map(f => h`<tr>
      <td><div class="nm">${tlink(f.id, f.name)}</div><div class="sub">${kindLabel(f.kind)} · ${f.experiment_id || '—'}</div></td><td>${clsBadge(f.error_class)}${f.human ? raw('<div class="sub warn">décision humaine</div>') : ''}</td>
      <td>${f.attempts}/${f.max_attempts}</td><td style="max-width:520px;overflow-wrap:anywhere"><div class="sub">${f.reason}</div><div class="sub"><b>Que faire :</b> ${f.advice}</div></td><td class="sub" style="white-space:nowrap">${ago(f.finished || f.updated)}</td></tr>`)}</tbody></table></div>`;
}
function blockedRetry(D) {
  const b = D.blocked.map(t => h`<tr><td>${tlink(t.id, t.name)}<div class="sub">${kindLabel(t.kind)} · ${t.experiment_id || '—'}</div></td><td>${badge(t.status || 'blocked')}</td><td class="sub" style="overflow-wrap:anywhere;max-width:560px">${t.reason || '—'}</td></tr>`);
  const r = D.retrying.map(t => h`<tr><td>${tlink(t.id, t.name)}<div class="sub">${kindLabel(t.kind)} · ${t.experiment_id || '—'}</div></td><td>${clsBadge(t.error_class)}</td><td class="sub">tentative ${t.attempts + 1}/${t.max_attempts} ${t.retry_in_s ? '· dans ' + dur(t.retry_in_s) : '· dès qu’une machine est libre'}</td></tr>`);
  if (!b.length && !r.length) return empty('Rien de bloqué ni en reprise.', 'check');
  return h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Tâche</th><th>État</th><th>Pourquoi</th></tr></thead><tbody>${b}${r}</tbody></table></div>`;
}
function experiments(D) {
  if (!D.experiments.length) return empty('Aucune expérience.', 'flask');
  return h`<div class="grid g2">${D.experiments.slice(0, 40).map(e => {
    const n = e.n || 0, parts = ORDER.filter(s => e.tasks[s]).map(s => [s, e.tasks[s]]), fails = Object.entries(e.failed_by_class || {});
    return h`<article class="card" style="padding:12px"><div class="row" style="justify-content:space-between;gap:6px;flex-wrap:nowrap"><span class="nm" style="overflow-wrap:anywhere">${e.title || e.id}</span>${badge(e.status)}</div>
      <div class="sub mono">${e.id}${e.priority ? ' · priorité ' + e.priority : ''}</div>${e.hypothesis ? h`<div class="sub" style="margin-top:4px">${e.hypothesis.slice(0, 220)}</div>` : ''}
      <div class="stack" style="margin-top:8px" role="img" aria-label="${parts.map(([s, k]) => k + ' ' + (STATUS[s]?.[0] || s)).join(', ')}">${parts.map(([s, k]) => raw(`<i style="width:${(k / n * 100).toFixed(1)}%;background:${COLOR[s] || 'var(--line2)'}" title="${esc((STATUS[s]?.[0] || s) + ' : ' + k)}"></i>`))}</div>
      <div class="sub" style="margin-top:6px">${parts.map(([s, k]) => `${k} ${(STATUS[s]?.[0] || s).toLowerCase()}`).join(' · ') || 'aucune tâche'}</div>
      ${fails.length ? h`<div class="row" style="gap:4px;margin-top:6px">${fails.map(([c, k]) => h`${clsBadge(c)}<span class="sub">× ${k}</span>`)}</div>` : ''}
      <a class="btn sm" style="margin-top:8px" href="#/taches">Voir les tâches</a></article>`;
  })}</div>`;
}

export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><span class="sub" id="xu" aria-live="polite"></span><span class="sp"></span><button class="btn" id="xr">${icon('refresh').s}Actualiser</button></div>
    <div class="grid g4 kpis" id="xk"></div>
    <section class="card"><div class="card-h"><h2>Interventions requises</h2><span class="sub">événements signalés et non traités, du plus récent au plus ancien</span></div><div id="xa"><div class="sk" style="height:80px"></div></div></section>
    <section class="card"><div class="card-h"><h2>Échecs définitifs</h2><span class="sub">classe d’erreur et conduite à tenir (politique de reprise du coordinateur)</span></div><div id="xf"></div></section>
    <section class="card"><div class="card-h"><h2>Bloquées, en pause ou en reprise</h2></div><div id="xb"></div></section>
    <section class="card"><div class="card-h"><h2>Expériences</h2><span class="sub">tâches par statut</span></div><div id="xe"></div></section>`;
  const q = s => root.querySelector(s); let D = null, busy = false;
  async function load() {
    if (busy) return; busy = true;
    try { D = await api('/api/v1/x/experiments/overview') } catch (e) { q('#xa').innerHTML = `<p class="err">${esc(e.message)}</p>`; busy = false; return }
    busy = false; q('#xu').textContent = 'actualisé à ' + new Date().toLocaleTimeString('fr-FR');
    const k = (l, v, s, tone = '') => `<div class="card kpi"><span class="l">${esc(l)}</span><span class="v ${tone}">${esc(v)}</span><span class="s">${esc(s)}</span></div>`;
    paint(q('#xk'), k('Interventions', D.attention.length, D.attention.length ? 'à traiter' : 'rien à faire', D.attention.length ? 'warn' : '') + k('Échecs définitifs', D.failures.length, Object.keys(D.failures_by_class).length + ' classe(s)', D.failures.length ? 'err' : '')
      + k('Bloquées / en pause', D.blocked.length, 'attendent une décision ou une dépendance') + k('En reprise automatique', D.retrying.length, 'backoff de la politique d’incidents'));
    paint(q('#xa'), attention(D)); paint(q('#xf'), failures(D)); paint(q('#xb'), blockedRetry(D)); paint(q('#xe'), experiments(D));
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  root.addEventListener('click', async e => {
    const b = e.target.closest('[data-ack]'); if (!b) return; b.disabled = true;
    try { await api('/api/v1/events/ack', { seqs: [+b.dataset.ack] }); toast('Intervention marquée comme traitée.', 'ok'); load() } catch (x) { toast(x.message, 'err'); b.disabled = false }
  });
  q('#xr').onclick = load; load(); const iv = setInterval(() => { if (!document.hidden) load() }, 20000); let soon = null;
  return { update(w) { if (['events', 'refresh'].includes(w)) { clearTimeout(soon); soon = setTimeout(load, 1500) } }, destroy() { clearInterval(iv); clearTimeout(soon) } };
}
