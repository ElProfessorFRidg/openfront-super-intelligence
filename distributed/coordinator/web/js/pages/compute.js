/* Calcul : profils par machine, benchmark reçu, recommandations d'autotune (jamais appliquées en silence : on affiche la valeur et la mesure qui la justifie),
   simulateur d'ETA / débit total par placement (débits mesurés seulement, avec incertitude), multi-slots (opt-in, limites affichées). Tout vient de /api/v1/x/compute. */
import { api } from '../api.js';
import { esc, dur, ago, toast, paint, copy } from '../util.js';
import { empty } from './shared.js';

const J = o => esc(JSON.stringify(o));
const range = r => r[0] === r[1] ? '≈ ' + dur(r[0]) : dur(r[0]) + ' – ' + dur(r[1]);

export function mount(root) {
  root.innerHTML = `<div class="mo-w mo-x"><h2 class="mo-sec mo-first">Machines</h2><div class="card" id="cm"></div>
  <h2 class="mo-sec">Simulateur de fin estimée</h2><div class="card" id="cs"></div>
  <h2 class="mo-sec">Plusieurs tâches par PC</h2><div class="card" id="cx"></div></div>`;
  const q = s => root.querySelector(s); let D = null;
  async function load() {
    try { D = await api('/api/v1/x/compute') } catch (e) { q('#cm').innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    draw();
  }
  function machine(m) {
    const a = m.autotune, b = m.bench, perf = Object.entries(m.perf);
    const recs = a.recs.map(r => `<div class="mo-rec"><b>${esc(r.setting)}</b> ${r.value == null ? '<span class="sub">(pas de valeur sans mesure)</span>' : '→ <span class="mono">' + J(r.value) + '</span>'}<div class="sub">${esc(r.evidence)}</div><div class="sub">${esc(r.caveat)}</div></div>`).join('');
    const snippet = a.recs.filter(r => r.value != null).map(r => [r.setting.replace('limits.', ''), r.value]);
    return `<div class="mo-m"><div class="mo-line"><span class="nm">${esc(m.name)} <span class="badge ${m.online ? 'ok' : ''}">${m.online ? 'en ligne' : 'hors ligne'}</span></span>
      <span class="sub">Profil <b>${esc(m.profile)}</b> · ${esc(m.cores ?? '?')} cœurs logiques${m.gpus.length ? ' · ' + esc(m.gpus.join(', ')) : ''}</span></div>
      <div class="sub">Débits mesurés : ${perf.length ? perf.map(([k, v]) => esc(k) + ' = ' + esc(v.rate) + '/s (' + v.samples + ' tâche' + (v.samples > 1 ? 's' : '') + ')').join(' · ') : 'aucun'}</div>
      <div class="sub">Benchmark : ${b ? 'v' + esc(b.bench_version) + ', ' + ago(b.t) + (a.bench_stale ? ' <b>(périmé)</b>' : '') + ' · ' + b.duration_s + ' s' : '<b>aucun</b>'}</div>
      ${recs || ''}${a.missing.map(x => `<div class="sub">Non mesuré : ${esc(x)}</div>`).join('')}
      ${snippet.length ? `<button class="btn" type="button" data-copy='${esc(JSON.stringify(Object.fromEntries(snippet)))}'>Copier la recommandation (limits.json)</button>` : ''}</div>`;
  }
  function draw() {
    paint(q('#cm'), D.machines.length ? D.machines.map(machine).join('') : String(empty('Aucune machine enrôlée', 'server')));
    const S = D.simulation.scenarios;
    paint(q('#cs'), S.length ? S.map(s => `<div class="mo-m"><div class="mo-line"><b>${esc(s.label)}</b><span>${s.placed ? dur(s.eta_s) : 'Inconnue'}</span></div><div class="sub">${s.placed ? range(s.range_s) : 'non placée'}${s.unplaceable_cost ? ' · ' + esc(s.unplaceable_cost) + ' unités sans mesure' : ''}</div><div class="sub">${esc(s.uncertainty)}</div></div>`).join('') : String(empty('Rien à simuler : file vide ou aucun débit mesuré', 'free')));
    paint(q('#cx'), D.multi_slots.implemented ? `<b>Disponible</b><div class="sub">${esc(D.multi_slots.how)}</div><div class="warn">${esc(D.multi_slots.limits)}</div>` : `<b>Non disponible</b><div class="sub">${esc(D.multi_slots.why || '')}</div>`);
  }
  root.addEventListener('click', e => { const b = e.target.closest('[data-copy]'); if (b) copy(b.dataset.copy, 'Recommandation copiée.') });
  load(); const iv = setInterval(() => { if (!root.isConnected) clearInterval(iv); else load() }, 30000);
  return { update() { }, destroy() { clearInterval(iv) } };
}
