/* Parties : inspecteur de decisions et comparaison A/B, alimente par les TRACES enregistrees par le worker pendant les evaluations (fichier `trace_*.json`, parties choisies a la creation de la tache).
   Chaque ligne = une decision reelle de l'agent : etape, progression mesuree, actions (type, cible, fraction). Rien n'est reconstitue : la cible est l'indice du candidat (le moteur n'expose pas son libelle ici). */
import { api, state } from '../api.js';
import { h, raw, esc, icon, ago, copy, toast, paint } from '../util.js';
import { empty } from './shared.js';
import { SERIES } from '../charts.js';
import { toCsv } from '../stats.js';

const ui = { task: '', game: '', other: '', type: '', q: '', max: 120 };
const CATS = [['Attaque', t => t.startsWith('ATTACK') || t === 'CANCEL_ATTACK', '#ff7a88'], ['Mer', t => t === 'BOAT' || t === 'CANCEL_BOAT' || t === 'MOVE_WARSHIPS' || t === 'BUILD_Warship', '#7db9ff'], ['Construction', t => t.startsWith('BUILD_') && t !== 'BUILD_Warship' || t === 'UPGRADE', '#f5b955'],
  ['Nucléaire', t => t.startsWith('NUKE_'), '#b8a1ff'], ['Diplomatie', t => t.startsWith('ALLY_') || t.startsWith('EMBARGO') || t === 'TARGET_PLAYER' || t.startsWith('DONATE') || t === 'EMOJI', '#4ade9a'], ['Autre', () => true, '#7a8a9d']];
const catOf = t => CATS.findIndex(c => c[1](t));
const cache = new Map();
async function traceFile(sha) { if (!cache.has(sha)) cache.set(sha, await api('/api/v1/artifacts/' + sha).catch(() => null)); return cache.get(sha) }
const fr = (tr, t, p) => tr.fraction_types?.includes(t) ? Math.round(tr.fracs[p] * 100) + ' %' : t === 'EMOJI' ? 'emoji ' + p : '';
export const describe = (tr, a) => { const t = tr.types[a[0]] || ('type ' + a[0]), f = fr(tr, t, a[2]); return t.replaceAll('_', ' ') + (a[1] ? ' · cible #' + a[1] : '') + (f ? ' · ' + f : '') };
/** Premiere decision (indice) ou les deux agents divergent ; null si identiques sur la partie commune. Fonction pure, testee. */
export function firstDivergence(sa, sb) {
  const n = Math.min(sa.length, sb.length);
  for (let i = 0; i < n; i++) if (sa[i][0] !== sb[i][0] || JSON.stringify(sa[i][2]) !== JSON.stringify(sb[i][2])) return i;
  return sa.length === sb.length ? null : n;
}
function timeline(el, tr, steps, color) {
  const W = Math.max(360, el.clientWidth || 700), H = 150, L = 92, R = 12, T = 8, B = 22, max = Math.max(1, ...steps.map(s => s[0])), X = x => L + x / max * (W - L - R), rows = CATS.length, rh = (H - T - B) / rows;
  const ticks = [], seen = new Set();
  for (const s of steps) for (const a of s[2]) { const c = catOf(tr.types[a[0]] || ''); ticks.push(`<line x1="${X(s[0]).toFixed(1)}" x2="${X(s[0]).toFixed(1)}" y1="${(T + c * rh + 2).toFixed(1)}" y2="${(T + (c + 1) * rh - 2).toFixed(1)}" stroke="${CATS[c][2]}" stroke-width="2"/>`) }
  const prog = steps.map(s => `${X(s[0]).toFixed(1)},${(H - B - s[1] * (H - T - B)).toFixed(1)}`).join(' ');
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Chronologie des décisions : ${steps.length} décisions, progression finale ${steps.length ? Math.round(steps.at(-1)[1] * 100) : 0} %">${CATS.map((c, i) => `<text x="${L - 8}" y="${T + i * rh + rh / 2 + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${c[0]}</text><line x1="${L}" x2="${W - R}" y1="${T + (i + 1) * rh}" y2="${T + (i + 1) * rh}" stroke="var(--line)"/>`).join('')}${ticks.join('')}<polyline points="${prog}" fill="none" stroke="var(--fg2)" stroke-width="1.5" stroke-dasharray="4 3" opacity=".8"/><text x="${L}" y="${H - 6}" font-size="11" fill="var(--fg3)">décision 0</text><text x="${W - R}" y="${H - 6}" text-anchor="end" font-size="11" fill="var(--fg3)">${max}</text></svg><div class="sub">Trait pointillé : progression mesurée (0 → 100 %). Chaque trait coloré = une action décidée.</div>`;
}
export function mount(root) {
  root.innerHTML = `<div class="card" id="ah"></div><div id="av" class="grid" style="gap:14px"></div>`;
  const q = s => root.querySelector(s); let tasks = [], arts = [], busy = 0;
  async function load() { try { [tasks, arts] = await Promise.all([api('/api/v1/tasks?limit=500'), api('/api/v1/artifacts')]) } catch (e) { q('#ah').innerHTML = `<p class="err">${esc(e.message)}</p>`; return } draw() }
  async function draw() {
    const v = ++busy, withTrace = tasks.filter(t => ['eval', 'paired_eval'].includes(t.kind) && arts.some(a => a.task_id === t.id && a.kind === 'trace'));
    if (!withTrace.length) { q('#ah').innerHTML = String(h`<div class="card-h"><h2>Parties et décisions</h2></div>${empty('Aucune partie enregistrée. Créez une évaluation avec « Parties dont les décisions sont enregistrées » > 0 : le worker remonte alors la suite exacte des décisions de ces parties.', 'flask')}`); q('#av').innerHTML = ''; return }
    if (!withTrace.some(t => t.id === ui.task)) ui.task = withTrace[0].id; const task = withTrace.find(t => t.id === ui.task);
    const files = []; for (const a of arts.filter(a => a.task_id === task.id && a.kind === 'trace')) { const d = await traceFile(a.sha); if (d) files.push({ name: (a.name || '').replace(/^trace_|\.json$/g, ''), d }) }
    if (v !== busy) return; files.sort((x, y) => x.name.localeCompare(y.name));
    const A = files[0]; if (!A) { q('#ah').innerHTML = '<p class="err">Fichier de traces illisible.</p>'; return }
    const ids = Object.keys(A.d.games); if (!ids.includes(ui.game)) ui.game = ids[0]; const g = A.d.games[ui.game], B = files.find(f => f !== A && f.d.games[ui.game]);
    q('#ah').innerHTML = String(h`<div class="card-h"><h2>Parties et décisions</h2><span class="sub">traces enregistrées par le worker · ${ids.length} partie(s) par agent</span></div><div class="ff"><label class="f">Évaluation<select id="at">${withTrace.map(t => h`<option value="${t.id}" ${t.id === ui.task ? raw('selected') : ''}>${t.name || t.id}</option>`)}</select></label><label class="f">Partie<select id="ag">${ids.map(i => { const x = A.d.games[i]; return h`<option value="${i}" ${i === ui.game ? raw('selected') : ''}>#${i} · ${x.cfg.map} · ${x.cfg.difficulty} · ${x.win ? 'victoire' : 'défaite'}</option>` })}</select></label></div>`);
    const steps = g.steps, flat = steps.flatMap(s => s[2].map(a => ({ step: s[0], prog: s[1], a, label: describe(A.d, a), type: A.d.types[a[0]] }))), types = [...new Set(flat.map(x => x.type))].sort();
    const counts = Object.fromEntries(types.map(t => [t, flat.filter(x => x.type === t).length])), needle = ui.q.toLowerCase(), rows = flat.filter(x => (!ui.type || x.type === ui.type) && (!needle || x.label.toLowerCase().includes(needle)));
    const div = B ? firstDivergence(steps, B.d.games[ui.game].steps) : undefined;
    q('#av').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Partie #${ui.game}</h2><span class="badge ${g.win ? 'ok' : ''}">${g.win ? 'victoire' : 'défaite'}</span><span class="sub">${g.cfg.map} · ${g.cfg.difficulty} · ${g.cfg.bots} bots · issue : ${g.end || 'indisponible'} · progression finale ${g.progress == null ? 'indisponible' : Math.round(g.progress * 100) + ' %'} · ${steps.length} décisions</span></div>
      <div class="chart" id="tl"></div><div class="row" style="margin-top:8px">${raw(CATS.map(c => `<span class="badge"><span style="color:${c[2]}">━</span> ${esc(c[0])} ${flat.filter(x => catOf(x.type) === CATS.indexOf(c)).length}</span>`).join(''))}</div></section>
      ${B ? h`<section class="card"><div class="card-h"><h2>Comparaison des deux agents sur la même partie</h2><span class="sub">${A.name} contre ${B.name}</span></div><div class="grid g2"><div><div class="sub">${A.name}</div><div class="chart" id="tla"></div></div><div><div class="sub">${B.name}</div><div class="chart" id="tlb"></div></div></div>
        <p style="margin-top:10px">${div == null ? 'Les deux agents ont pris exactement les mêmes décisions.' : h`Première divergence à la décision <b>${steps[div]?.[0] ?? B.d.games[ui.game].steps[div]?.[0]}</b> : <span class="mono">${steps[div] ? steps[div][2].map(a => describe(A.d, a)).join(' + ') || 'aucune action' : 'fin de partie'}</span> contre <span class="mono">${B.d.games[ui.game].steps[div] ? B.d.games[ui.game].steps[div][2].map(a => describe(B.d, a)).join(' + ') || 'aucune action' : 'fin de partie'}</span>.`}</p>
        <p class="sub">Les parties sont jouées sur la même carte, la même graine et les mêmes bots ; après la première divergence les états diffèrent, la suite n’est plus comparable décision par décision.</p></section>` : ''}
      <section class="card"><div class="card-h"><h2>Décisions</h2><span class="sub">${rows.length} action(s) sur ${flat.length}</span></div><div class="bar-tools" style="margin-bottom:10px"><div class="seg" id="ty" role="group" aria-label="Type d’action"><button data-t="" aria-pressed="${ui.type === ''}">Tous</button>${types.map(t => `<button data-t="${esc(t)}" aria-pressed="${ui.type === t}">${esc(t.replaceAll('_', ' '))} <span class="dim">${counts[t]}</span></button>`).join('')}</div><input id="aq" type="search" placeholder="Filtrer…" value="${esc(ui.q)}" style="max-width:220px" aria-label="Filtrer"><span class="sp"></span><button class="btn sm" id="ax">${icon('down')}CSV</button></div>
        <div class="tbl-wrap" style="max-height:48vh"><table class="t"><thead><tr><th>Décision</th><th>Progression</th><th>Action</th></tr></thead><tbody>${rows.slice(0, ui.max).map(x => h`<tr><td>${x.step}</td><td>${Math.round(x.prog * 100)} %</td><td>${x.label}</td></tr>`)}</tbody></table></div>${rows.length > ui.max ? h`<div class="row" style="margin-top:8px"><button class="btn sm" id="am">Afficher plus</button></div>` : ''}<p class="sub" style="margin-top:6px">La cible est l’indice du candidat légal proposé par le moteur à cette décision (le libellé du candidat n’est pas enregistré).</p></section>`);
    timeline(q('#tl'), A.d, steps); if (B) { timeline(q('#tla'), A.d, steps); timeline(q('#tlb'), B.d, B.d.games[ui.game].steps) }
    q('#at').onchange = e => { ui.task = e.target.value; ui.game = ''; draw() }; q('#ag').onchange = e => { ui.game = e.target.value; ui.max = 120; draw() };
    q('#ty').onclick = e => { const b = e.target.closest('[data-t]'); if (b) { ui.type = b.dataset.t; draw() } }; q('#aq').onchange = e => { ui.q = e.target.value; draw() }; q('#am')?.addEventListener('click', () => { ui.max += 400; draw() });
    q('#ax').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([toCsv(rows.map(x => ({ partie: ui.game, decision: x.step, progression: x.prog, type: x.type, cible: x.a[1], parametre: x.a[2], libelle: x.label })), ['partie', 'decision', 'progression', 'type', 'cible', 'parametre', 'libelle'])], { type: 'text/csv' })); a.download = `partie-${ui.game}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000) };
  }
  load(); let t = null; return { update(w) { if (w === 'refresh') { clearTimeout(t); t = setTimeout(load, 900) } }, destroy() { clearTimeout(t) } };
}
