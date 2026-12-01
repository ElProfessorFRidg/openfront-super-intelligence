/* Calcul : profils par machine, benchmark reçu, recommandations d'autotune (jamais appliquées en silence : on affiche la valeur et la mesure qui la justifie),
   simulateur d'ETA / débit total par placement (débits mesurés seulement, avec incertitude), multi-slots (opt-in, limites affichées). Tout vient de /api/v1/x/compute. */
import { api } from '../api.js';
import { esc, dur, ago, toast, paint, copy } from '../util.js';
import { empty } from './shared.js';

const J = o => esc(JSON.stringify(o));
const range = r => r[0] === r[1] ? '≈ ' + dur(r[0]) : dur(r[0]) + ' – ' + dur(r[1]);

export function mount(root) {
  root.innerHTML = `<section class="card"><div class="card-h"><h2>Machines, mesures et recommandations</h2><span class="sub">les recommandations ne sont pas appliquées : copiez-les dans limits.json de la machine si vous les acceptez (le contrôle local prime)</span></div><div id="cm"></div></section>
  <section class="card"><div class="card-h"><h2>Simulateur d’ETA et de débit total</h2><span class="sub">file actuelle, débits mesurés seulement</span></div><div id="cs"></div></section>
  <section class="card"><div class="card-h"><h2>Plusieurs tâches par PC (multi-slots)</h2></div><div id="cx" class="sub"></div></section>`;
  const q = s => root.querySelector(s); let D = null;
  async function load() {
    try { D = await api('/api/v1/x/compute') } catch (e) { q('#cm').innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    draw();
  }
  function machine(m) {
    const a = m.autotune, b = m.bench, perf = Object.entries(m.perf);
    const recs = a.recs.map(r => `<div style="padding:6px 0;border-bottom:1px solid var(--line)"><b>${esc(r.setting)}</b> ${r.value == null ? '<span class="sub">(pas de valeur sans mesure)</span>' : '→ <span class="mono">' + J(r.value) + '</span>'}<div class="sub">Mesure : ${esc(r.evidence)}</div><div class="sub">Réserve : ${esc(r.caveat)}</div></div>`).join('');
    const snippet = a.recs.filter(r => r.value != null).map(r => [r.setting.replace('limits.', ''), r.value]);
    return `<div style="padding:10px 0;border-bottom:1px solid var(--line)"><div class="row" style="justify-content:space-between;gap:8px;flex-wrap:wrap"><span class="nm">${esc(m.name)} <span class="badge ${m.online ? 'ok' : ''}">${m.online ? 'en ligne' : 'hors ligne'}</span></span>
      <span class="sub">Profil : <b>${esc(m.profile)}</b> · ${esc(m.cores ?? '?')} cœurs logiques${m.gpus.length ? ' · ' + esc(m.gpus.join(', ')) : ''}</span></div>
      <div class="sub">Débits mesurés : ${perf.length ? perf.map(([k, v]) => esc(k) + ' = ' + esc(v.rate) + '/s (' + v.samples + ' tâche(s))').join(' · ') : 'aucun'}</div>
      <div class="sub">Benchmark : ${b ? 'v' + esc(b.bench_version) + ', ' + ago(b.t) + (a.bench_stale ? ' <b>(périmé)</b>' : '') + ' · ' + b.duration_s + ' s' : '<b>aucun</b>'}</div>
      ${recs || ''}${a.missing.map(x => `<div class="sub">Non mesuré : ${esc(x)}</div>`).join('')}
      ${snippet.length ? `<button class="btn sm" data-copy='${esc(JSON.stringify(Object.fromEntries(snippet)))}'>Copier la recommandation (limits.json)</button>` : ''}</div>`;
  }
  function draw() {
    paint(q('#cm'), D.machines.length ? D.machines.map(machine).join('') + `<p class="sub">Lancer un benchmark : tâche <span class="mono">script</span> existante, params <span class="mono">${J(D.bench_task.params)}</span>, ou <span class="mono">python -m distributed.worker.bench</span> sur la machine puis POST du JSON sur <span class="mono">/api/v1/x/compute/bench</span>. ${esc(D.bench_task.note)}</p>` : String(empty('Aucune machine enrôlée.', 'server')));
    const S = D.simulation.scenarios;
    paint(q('#cs'), S.length ? `<div class="tbl-wrap"><table class="t"><thead><tr><th>Placement</th><th>ETA (central)</th><th>Fourchette</th><th>Hors estimation</th><th>Incertitude</th></tr></thead><tbody>${S.map(s => `<tr><td>${esc(s.label)}</td><td>${s.placed ? dur(s.eta_s) : '—'}</td><td>${s.placed ? range(s.range_s) : '—'}</td><td class="sub">${s.unplaceable_cost ? esc(s.unplaceable_cost) + ' unités sans mesure' : '—'}</td><td class="sub">${esc(s.uncertainty)}</td></tr>`).join('')}</tbody></table></div><p class="sub">${esc(D.simulation.note)}</p>` : String(empty('File vide ou aucune machine en ligne avec un débit mesuré.', 'check')));
    paint(q('#cx'), D.multi_slots.implemented ? `<b>Disponible (opt-in).</b> ${esc(D.multi_slots.how)}<br><span class="warn">Limites : ${esc(D.multi_slots.limits)}</span>` : `<b>Non implémenté.</b> ${esc(D.multi_slots.why || '')}`);
  }
  root.addEventListener('click', e => { const b = e.target.closest('[data-copy]'); if (b) copy(b.dataset.copy, 'Recommandation copiée.') });
  load(); const iv = setInterval(() => { if (!root.isConnected) clearInterval(iv); else load() }, 30000);
}
