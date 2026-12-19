/* Journaux en direct : filtres combinables (niveau, type, tâche, machine, période, texte), « Plus ancien », pause, export expurgé, lien de la vue.
   Liste d'événements lisible sur iPhone (heure, forme + niveau, phrase en français, objet lié cliquable) ; toucher une ligne déplie le détail. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, dt, copy, toast, paint, taskTitle } from '../util.js';
import { EVENTS, eventInfo, sevFamily } from '../labels.js';
import { empty } from './shared.js';
import { onEvents } from '../live.js';

const MAX = 2000;
const hm = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }), day = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' });
const LEVELS = [['', 'Tous'], ['error', 'Erreurs'], ['warning', 'Avertissements'], ['info', 'Info'], ['success', 'Réussites']];
const FAMW = { err: ['Erreur', 'failed', 'w-fail'], warn: ['Avertissement', 'pending', 'w-warn'], ok: ['Réussite', 'done', 'w-ac'], info: ['Info', 'free', ''], '': ['Info', 'free', ''] };
const PERIODS = [['3600', '1 heure'], ['86400', '24 heures'], ['604800', '7 jours'], ['0', 'Tout']];

export function mount(root, params) {
  const f = { level: params.get('level') || '', period: params.get('period') || '86400', type: params.get('type') || '', task: params.get('task') || '', worker: params.get('worker') || '', q: params.get('q') || '' };
  let rows = [], oldest = null, paused = false, open = new Set(), tnames = {};
  const typeOpts = () => { const seen = new Map(); for (const [k, v] of Object.entries(EVENTS)) if (!seen.has(v[0])) seen.set(v[0], k); if (f.type && ![...seen.values()].includes(f.type)) seen.set(eventInfo({ type: f.type })[0] + ' (' + f.type + ')', f.type); return [...seen].sort((a, b) => a[0].localeCompare(b[0], 'fr')) };
  const workerOpts = () => { const ws = (state.status?.workers || []).map(w => [w.id, w.name]); if (f.worker && !ws.some(x => x[0] === f.worker)) ws.push([f.worker, f.worker]); return ws };
  root.innerHTML = `<div class="mo-w mo-logs"><form id="lgf" role="search" class="mo-lgf"><label class="sr-field">${icon('search').s}<input id="lq" name="q" type="search" placeholder="Rechercher dans les journaux" aria-label="Rechercher dans les journaux" autocomplete="off" enterkeyhint="search"></label>
    <div class="seg-scroll"><div class="seg" id="lvl" role="group" aria-label="Niveau">${LEVELS.map(([k, l]) => `<button type="button" data-lv="${k}" aria-pressed="${k === f.level}">${l}</button>`).join('')}</div></div>
    <button class="btn mo-advb" type="button" id="lt" aria-expanded="false">${icon('sliders').s}Filtres et outils</button>
    <div class="mo-fields"><label class="f mo-wide">Période<select name="period">${PERIODS.map(([k, l]) => `<option value="${k}">${l}</option>`).join('')}</select></label>
      <label class="f">Type<select name="type"><option value="">Tous</option>${typeOpts().map(([l, k]) => `<option value="${esc(k)}">${esc(l)}</option>`).join('')}</select></label>
      <label class="f">Machine<select name="worker"><option value="">Toutes</option>${workerOpts().map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join('')}</select></label></div>
    <div class="mo-chips" id="lchip"></div><button class="btn pri mo-filter" type="submit">${icon('search').s}Filtrer</button></form>
    <div class="mo-meta"><span class="badge" id="lv">…</span><span class="sub" id="lc"></span></div>
    <div class="tools mo-tools"><button class="btn" type="button" id="lp">${icon('pause').s}Pause du direct</button><button class="btn" type="button" id="le">${icon('down').s}Exporter</button><button class="btn" type="button" id="ll">${icon('link').s}Lien de la vue</button></div>
    <ol class="card mo-log" id="lr" aria-label="Événements" aria-live="off"></ol><button class="btn mo-more-btn" type="button" id="lo">Plus ancien</button></div>`;
  const q = s => root.querySelector(s), form = q('#lgf');
  q('#lt').onclick = () => { const on = q('.mo-logs').classList.toggle('adv-open'); q('#lt').setAttribute('aria-expanded', on) };   // téléphone : période, type, machine et outils repliés, la liste arrive tout de suite
  const sync = () => { form.elements.q.value = f.q; form.elements.period.value = f.period; form.elements.type.value = f.type; form.elements.worker.value = f.worker; q('#lvl').querySelectorAll('[data-lv]').forEach(b => b.setAttribute('aria-pressed', b.dataset.lv === f.level)) };
  const chips = () => paint(q('#lchip'), String(f.task ? h`<button class="badge mo-chip" type="button" data-clear="task">Tâche : ${tnames[f.task] || 'sélectionnée'}${icon('x')}</button>` : ''));
  const fp = () => { const p = new URLSearchParams(); for (const [k, v] of Object.entries(f)) if (v && !(k === 'period' && v === '86400')) p.set(k, v); return p };
  const aq = (extra = {}) => { const p = new URLSearchParams(); for (const k of ['level', 'type', 'task', 'worker', 'q']) if (f[k]) p.set(k, f[k]); if (f.period !== '0') p.set('since', String(Date.now() / 1000 - Number(f.period))); for (const [k, v] of Object.entries(extra)) p.set(k, v); return p };
  const matches = e => { if (f.level) { if (f.level === 'error') { if (!(e.severity === 'error' || e.type === 'task_failed')) return false } else if (e.severity !== f.level) return false } if (f.type && e.type !== f.type) return false; if (f.task && e.task_id !== f.task) return false; if (f.worker && e.worker_id !== f.worker) return false; if (f.q && !(e.type + ' ' + JSON.stringify(e.data) + ' ' + (e.task_id || '') + ' ' + (e.worker_id || '')).toLowerCase().includes(f.q.toLowerCase())) return false; return true };
  const wname = id => (state.status?.workers || []).find(w => w.id === id)?.name || (state.status?.revoked_workers || []).find(w => w.id === id)?.name || '';
  const today = day.format(new Date());
  const row = e => {
    const [lab, , fam0] = eventInfo(e), fam = fam0 || sevFamily(e), [lvw, g, wc] = FAMW[fam] || FAMW[''], { error, ...rest } = e.data || {}, d = new Date(e.t * 1000), ex = open.has(e.seq);
    const tn = e.task_id ? (tnames[e.task_id] || 'tâche') : '', wn = e.worker_id ? (wname(e.worker_id) || 'machine') : '', ver = e.data?.version ? String(e.data.version).slice(0, 8) : '';
    const det = Object.keys(rest).length ? JSON.stringify(rest, null, 1) : '';
    return String(h`<li class="mo-ev" data-seq="${e.seq}" data-k="lg-${e.seq}"><span class="mo-t mono" title="${dt.format(d)}">${hm.format(d)}${day.format(d) !== today ? h`<small>${day.format(d)}</small>` : ''}</span><span class="stw ${wc} mo-lv">${glyph(g)}<span class="sr">${lvw}</span></span>
      <div class="mo-body"><button type="button" class="mo-open" data-open="${e.seq}" aria-expanded="${ex}"><b>${lab}${ver ? h` <span class="mono">${ver}</span>` : ''}</b></button>${e.task_id ? h` <a class="mo-ln" href="#/taches/${encodeURIComponent(e.task_id)}">« ${tn} »</a>` : ''}
        <div class="mo-k">${lvw}${e.worker_id ? h` · <button type="button" class="mo-ln" data-w="${e.worker_id}">${wn}</button>` : ''}</div>
        ${error ? h`<div class="mo-err mono">${String(error).slice(-(ex ? 1200 : 160))}</div>` : ''}${e.cause ? h`<div class="mo-k">${e.cause}</div>` : ''}${ex && det ? h`<pre class="json">${det.slice(0, 4000)}</pre>` : ''}</div></li>`);
  };
  function draw() {
    paint(q('#lr'), rows.length ? rows.slice().reverse().map(row).join('') : String(h`<li class="mo-none">${empty('Aucun événement pour ces filtres', 'logs')}</li>`));
    q('#lc').textContent = rows.length + (rows.length > 1 ? ' événements' : ' événement'); chips();
    q('#lo').hidden = !oldest || !rows.length;
  }
  async function names() { try { const t = await api('/api/v1/tasks?limit=500'); for (const x of t) tnames[x.id] = taskTitle(x); state.tasks = state.tasks?.length ? state.tasks : t; draw() } catch { } }
  async function load() { try { const r = await api('/api/v1/logs?' + aq({ limit: '300' })); rows = r.events; oldest = r.first; draw() } catch (e) { q('#lc').textContent = 'Chargement impossible : ' + e.message } }
  const live = () => { q('#lv').className = 'badge ' + (state.fresh.live && !paused ? 'ok' : 'warn'); q('#lv').innerHTML = (paused ? 'En pause' : state.fresh.live ? 'En direct' : 'Sondage'); };
  const apply = () => { for (const k of Object.keys(f)) if (form.elements[k]) f[k] = form.elements[k].value.trim(); const p = fp(); history.replaceState(null, '', '#/journaux' + (p.toString() ? '?' + p : '')); load() };
  form.onsubmit = e => { e.preventDefault(); apply() };
  form.addEventListener('change', e => { if (e.target.tagName === 'SELECT') apply() });
  q('#lvl').onclick = e => { const b = e.target.closest('[data-lv]'); if (!b) return; f.level = b.dataset.lv; sync(); apply() };
  q('#lchip').onclick = e => { const b = e.target.closest('[data-clear]'); if (!b) return; f[b.dataset.clear] = ''; apply() };
  q('#lp').onclick = () => { paused = !paused; q('#lp').innerHTML = (paused ? icon('play') : icon('pause')).s + (paused ? 'Reprendre le direct' : 'Pause du direct'); q('#lp').setAttribute('aria-pressed', paused); if (!paused) load(); live() };
  q('#lo').onclick = async () => { if (!oldest) return; try { const r = await api('/api/v1/logs?' + aq({ limit: '300', before: String(oldest) })); if (r.events.length) { rows = [...r.events, ...rows]; oldest = r.first; draw() } else toast('Début de l’historique atteint.') } catch (e) { toast(e.message, 'err') } };
  q('#le').onclick = async () => { const r = await fetch('/api/v1/logs/export?' + aq({ limit: '20000' }), { headers: { Authorization: 'Bearer ' + session.tok } }); if (!r.ok) return toast('Export impossible.', 'err'); const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = 'ofsi-journal-expurge.jsonl'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000) };
  q('#ll').onclick = () => copy(location.origin + '/#/journaux' + (fp().toString() ? '?' + fp() : ''), 'Lien copié.');
  q('#lr').onclick = e => {
    const w = e.target.closest('[data-w]'); if (w) { import('./machines.js').then(m => m.openMachine?.(w.dataset.w)).catch(() => { }); return }
    const b = e.target.closest('[data-open]'); if (!b) return; const s = +b.dataset.open; open.has(s) ? open.delete(s) : open.add(s); draw();
  };
  const off = onEvents(evs => { if (paused) return; const add = evs.filter(e => matches(e) && !rows.some(r => r.seq === e.seq)); if (add.length) { rows = [...rows, ...add].slice(-MAX); draw() } });
  sync(); load(); live(); names();
  return { update(w) { if (w === 'fresh') live() }, focusSearch() { q('#lq').focus() }, destroy() { off() } };
}
