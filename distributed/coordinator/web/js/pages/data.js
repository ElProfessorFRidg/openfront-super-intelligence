/* Donnees : tous les artefacts adresses par contenu (hors checkpoints : voir Modeles), par type, avec occupation du stockage, epinglage et telechargement. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, bytes, copy, toast, paint } from '../util.js';
import { empty } from './shared.js';
import { download } from './models.js';

const ui = { kind: '' };
export function mount(root) {
  root.innerHTML = `<div class="card" id="sto"></div><div class="bar-tools"><div class="seg" id="kf" role="group" aria-label="Type d’artefact"></div><input id="dq" type="search" placeholder="Rechercher (nom, empreinte, tâche)…" style="max-width:340px" aria-label="Rechercher"><span class="sp"></span><span class="sub" id="dc"></span></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Artefact</th><th>Type</th><th>Tâche</th><th>Envoyé</th><th>Taille</th><th></th></tr></thead><tbody id="db"></tbody></table></div>`;
  const q = s => root.querySelector(s); let arts = [];
  async function load() { try { arts = await api('/api/v1/artifacts') } catch (e) { q('#dc').textContent = e.message; return } draw() }
  function draw() {
    const S = state.status, st = S?.storage, f = st?.quota_bytes ? st.used_bytes / st.quota_bytes : 0, items = arts.filter(a => a.kind !== 'checkpoint'), kinds = [...new Set(items.map(a => a.kind))].sort();
    if (st) paint(q('#sto'), h`<div class="card-h"><h2>Stockage</h2><span class="sub">${bytes(st.used_bytes)} / ${bytes(st.quota_bytes)} · ${Math.round(f * 100)} %</span></div><div class="bar ${f > .95 ? 'err' : f > .85 ? 'warn' : ''}"><i style="width:${(f * 100).toFixed(1)}%"></i></div><p class="sub" style="margin-top:6px">Ménage (artefacts non épinglés et non référencés) : Administration → Stockage.</p>`.s);
    paint(q('#kf'), ['', ...kinds].map(k => `<button data-k2="${esc(k)}" aria-pressed="${k === ui.kind}">${k ? esc(k) : 'Tous'} <span class="dim">${k ? items.filter(a => a.kind === k).length : items.length}</span></button>`).join(''));
    const needle = q('#dq').value.toLowerCase(), list = items.filter(a => (!ui.kind || a.kind === ui.kind) && (!needle || (a.name + ' ' + a.sha + ' ' + a.task_id).toLowerCase().includes(needle)));
    q('#dc').textContent = list.length + ' artefact(s)';
    paint(q('#db'), list.length ? list.map(a => h`<tr><td><div class="nm" style="overflow-wrap:anywhere">${a.name || a.sha.slice(0, 12)} ${a.pinned ? raw('<span class="badge info">épinglé</span>') : ''}</div><div class="sub mono">${a.sha.slice(0, 16)}…</div></td><td><span class="badge">${a.kind}</span></td><td>${a.task_id ? h`<a href="#/taches/${encodeURIComponent(a.task_id)}">${a.task_id}</a>` : raw('<span class="dim">—</span>')}</td><td class="sub">${ago(a.created)}${a.worker ? ' · ' + a.worker : ''}</td><td class="sub">${bytes(a.size)}</td><td style="text-align:right;white-space:nowrap"><button class="btn sm" data-do="dl" data-sha="${a.sha}" data-name="${a.name || ''}">${icon('down')}</button> <button class="btn sm ghost ic" data-do="copy" data-sha="${a.sha}" aria-label="Copier l’empreinte">${icon('copy')}</button> <button class="btn sm admin-only" data-do="pin" data-sha="${a.sha}" data-pinned="${a.pinned ? 1 : 0}">${a.pinned ? 'Désépingler' : 'Épingler'}</button></td></tr>`).join('') : `<tr><td colspan="6">${empty(items.length ? 'Aucun artefact ne correspond.' : 'Aucun artefact pour le moment : les évaluations, jeux de données et journaux envoyés par les workers apparaîtront ici.', 'box')}</td></tr>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  q('#dq').oninput = draw; q('#kf').onclick = e => { const b = e.target.closest('[data-k2]'); if (b) { ui.kind = b.dataset.k2; draw() } };
  q('#db').onclick = async e => { const b = e.target.closest('[data-do]'); if (!b) return; const sha = b.dataset.sha; try { if (b.dataset.do === 'dl') await download(sha, b.dataset.name); else if (b.dataset.do === 'copy') copy(sha, 'Empreinte copiée.'); else { await api(`/api/v1/artifacts/${sha}/pin`, { pinned: b.dataset.pinned !== '1' }); toast('Mis à jour.', 'ok'); load() } } catch (x) { toast(x.message, 'err') } };
  load(); let t = null; return { update(w) { if (['refresh', 'events'].includes(w)) { clearTimeout(t); t = setTimeout(load, 900) } else if (w === 'status') draw() }, destroy() { clearTimeout(t) } };
}
