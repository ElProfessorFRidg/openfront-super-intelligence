/* Journaux en direct : filtres combinables (niveau, type, tache, machine, periode, texte), pagination, pause, export expurge, lien de vue, cause probable et conseil. */
import { api, state } from '../api.js';
import { h, raw, esc, icon, dt, hm, copy, toast, paint } from '../util.js';
import { eventInfo, sevFamily } from '../labels.js';
import { empty } from './shared.js';
import { onEvents } from '../live.js';

const MAX = 2000;
export function mount(root, params) {
  const f = { level: params.get('level') || '', period: params.get('period') || '86400', type: params.get('type') || '', task: params.get('task') || '', worker: params.get('worker') || '', q: params.get('q') || '' };
  let rows = [], oldest = null, paused = false, open = new Set();
  root.innerHTML = `<form class="card" id="lgf" role="search"><div class="row" style="align-items:end"><label class="f" style="min-width:130px">Niveau<select name="level"><option value="">Tous</option><option value="error">Erreurs</option><option value="warning">Alertes</option><option value="info">Infos</option><option value="success">Réussites</option></select></label>
    <label class="f" style="min-width:120px">Période<select name="period"><option value="3600">1 heure</option><option value="86400">24 heures</option><option value="604800">7 jours</option><option value="0">Tout</option></select></label>
    <label class="f" style="flex:1;min-width:150px">Type<input name="type" placeholder="task_failed…" autocomplete="off"></label><label class="f" style="flex:1;min-width:130px">Tâche<input name="task" autocomplete="off"></label><label class="f" style="flex:1;min-width:130px">Machine<input name="worker" autocomplete="off"></label>
    <label class="f" style="flex:2;min-width:200px">Recherche<input name="q" type="search" placeholder="texte libre  ( / )" autocomplete="off" id="lq"></label><button class="btn pri" type="submit">Filtrer</button></div></form>
    <div class="bar-tools"><span class="badge" id="lv">…</span><span class="sub" id="lc"></span><span class="sp"></span><button class="btn" id="lp">${icon('pause').s}Pause</button><button class="btn" id="lo">Plus ancien</button><button class="btn" id="le">${icon('down').s}Exporter (JSONL expurgé)</button><button class="btn" id="ll">${icon('link').s}Lien de la vue</button></div>
    <div class="tbl-wrap" id="lw" style="max-height:62vh" tabindex="0" aria-label="Journaux"><table class="t"><thead><tr><th>Heure</th><th>Événement</th><th>Tâche</th><th>Machine</th><th>Détails</th></tr></thead><tbody id="lr"></tbody></table></div>`;
  const q = s => root.querySelector(s), form = q("#lgf");
  for (const [k, v] of Object.entries(f)) form.elements[k].value = v;
  const fp = () => { const p = new URLSearchParams(); for (const [k, v] of Object.entries(f)) if (v && !(k === 'period' && v === '86400')) p.set(k, v); return p };
  const aq = (extra = {}) => { const p = new URLSearchParams(); for (const k of ['level', 'type', 'task', 'worker', 'q']) if (f[k]) p.set(k, f[k]); if (f.period !== '0') p.set('since', String(Date.now() / 1000 - Number(f.period))); for (const [k, v] of Object.entries(extra)) p.set(k, v); return p };
  const matches = e => { if (f.level) { if (f.level === 'error') { if (!(e.severity === 'error' || e.type === 'task_failed')) return false } else if (e.severity !== f.level) return false } if (f.type && e.type !== f.type) return false; if (f.task && e.task_id !== f.task) return false; if (f.worker && e.worker_id !== f.worker) return false; if (f.q && !(e.type + ' ' + JSON.stringify(e.data) + ' ' + (e.task_id || '') + ' ' + (e.worker_id || '')).toLowerCase().includes(f.q.toLowerCase())) return false; return true };
  const row = e => {
    const [lab, , fam] = eventInfo(e), cls = fam || sevFamily(e), { error, ...rest } = e.data || {}, det = Object.keys(rest).length ? JSON.stringify(rest) : '', ex = open.has(e.seq);
    return `<tr class="rw" data-seq="${e.seq}" tabindex="0" data-k="lg-${e.seq}"><td class="sub" style="white-space:nowrap" title="${esc(dt.format(new Date(e.t * 1000)))}">${esc(hm.format(new Date(e.t * 1000)))}</td><td><span class="badge ${cls}">${esc(lab)}</span><div class="sub mono">${esc(e.type)}</div></td><td>${e.task_id ? `<a href="#/taches/${encodeURIComponent(e.task_id)}">${esc(e.task_id)}</a>` : ''}</td><td class="sub">${esc(e.worker_id || '')}</td>
      <td style="max-width:520px;overflow-wrap:anywhere"><span class="mono sub">${esc((error ? error + ' ' : '') + det).slice(0, ex ? 4000 : 140)}${!ex && (error || det).length > 140 ? '…' : ''}</span>${e.cause ? `<div class="sub" style="margin-top:4px"><b>Cause probable :</b> ${esc(e.cause)}<br><b>Que faire :</b> ${esc(e.advice)}</div>` : ''}</td></tr>`;
  };
  function draw(end) { const w = q('#lw'), stick = end || w.scrollHeight - w.scrollTop - w.clientHeight < 40; paint(q('#lr'), rows.length ? rows.map(row).join('') : `<tr><td colspan="5">${empty('Aucun événement pour ces filtres.', 'logs')}</td></tr>`); q('#lc').textContent = rows.length + ' événement(s)'; if (stick) w.scrollTop = w.scrollHeight }
  async function load() { try { const r = await api('/api/v1/logs?' + aq({ limit: '300' })); rows = r.events; oldest = r.first; draw(true) } catch (e) { q('#lc').textContent = 'Chargement impossible : ' + e.message } }
  const live = () => { q('#lv').className = 'badge ' + (state.fresh.live && !paused ? 'ok' : 'warn'); q('#lv').textContent = paused ? '⏸ en pause' : state.fresh.live ? '● en direct' : 'sondage' };
  form.onsubmit = e => { e.preventDefault(); for (const k of Object.keys(f)) f[k] = form.elements[k].value.trim(); const p = fp(); history.replaceState(null, '', '#/journaux' + (p.toString() ? '?' + p : '')); load() };
  q('#lp').onclick = () => { paused = !paused; q('#lp').innerHTML = (paused ? icon('play') : icon('pause')).s + (paused ? 'Reprendre' : 'Pause'); if (!paused) load(); live() };
  q('#lo').onclick = async () => { if (!oldest) return; const r = await api('/api/v1/logs?' + aq({ limit: '300', before: String(oldest) })); if (r.events.length) { rows = [...r.events, ...rows]; oldest = r.first; draw(false) } else toast('Début de l’historique atteint.') };
  q('#le').onclick = async () => { const r = await fetch('/api/v1/logs/export?' + aq({ limit: '20000' }), { headers: { Authorization: 'Bearer ' + (await import('../api.js')).session.tok } }); if (!r.ok) return toast('Export impossible.', 'err'); const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = 'ofsi-journal-expurge.jsonl'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000) };
  q('#ll').onclick = () => copy(location.origin + '/#/journaux' + (fp().toString() ? '?' + fp() : ''), 'Lien copié.');
  q('#lr').onclick = e => { const tr = e.target.closest('tr[data-seq]'); if (!tr || e.target.closest('a')) return; const s = +tr.dataset.seq; open.has(s) ? open.delete(s) : open.add(s); draw(false) };
  const off = onEvents(evs => { if (paused) return; const add = evs.filter(e => matches(e) && !rows.some(r => r.seq === e.seq)); if (add.length) { rows = [...rows, ...add].slice(-MAX); draw(false) } });
  load(); live();
  return { update(w) { if (w === 'fresh') live() }, focusSearch() { q('#lq').focus() }, destroy() { off() } };
}
