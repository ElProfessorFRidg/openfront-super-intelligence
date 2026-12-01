/* Modeles : registre des checkpoints remontes par les workers (empreinte, tache source, parent connu, champion, epinglage, telechargement) + lancer une evaluation depuis un modele.
   Source = artefacts de type « checkpoint » et taches : aucune metadonnee inventee (parent inconnu = « inconnu »). */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, bytes, copy, toast, paint } from '../util.js';
import { empty } from './shared.js';
import { createTask } from '../operator.js';

export async function download(sha, name) {
  const r = await fetch('/api/v1/artifacts/' + sha, { headers: { Authorization: 'Bearer ' + session.tok } }); if (!r.ok) return toast('Téléchargement impossible (' + r.status + ').', 'err');
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = name || sha.slice(0, 12); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 8000);
}
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><input id="mq" type="search" placeholder="Rechercher un modèle (nom, empreinte, tâche)…" style="max-width:380px" aria-label="Rechercher"><span class="sp"></span><span class="sub" id="mc"></span></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Modèle</th><th>Origine</th><th>Parent</th><th>Créé</th><th>Taille</th><th></th></tr></thead><tbody id="mb"></tbody></table></div><p class="sub">Un modèle est identifié par l’empreinte SHA-256 de son checkpoint. Le parent n’est affiché que s’il est connu par la tâche d’origine.</p>`;
  const q = s => root.querySelector(s); let arts = [], champs = [], tasks = [];
  async function load() { try { [arts, champs, tasks] = await Promise.all([api('/api/v1/artifacts'), api('/api/v1/champions').catch(() => []), api('/api/v1/tasks?limit=500')]) } catch (e) { q('#mc').textContent = e.message; return } draw() }
  function draw() {
    const needle = q('#mq').value.toLowerCase(), byId = new Map(tasks.map(t => [t.id, t])), champ = new Set(champs.map(c => c.sha));
    const list = arts.filter(a => a.kind === 'checkpoint').filter(a => !needle || (a.name + ' ' + a.sha + ' ' + a.task_id).toLowerCase().includes(needle));
    q('#mc').textContent = list.length + ' modèle(s)';
    paint(q('#mb'), list.length ? list.map(a => {
      const t = byId.get(a.task_id), init = t?.init_from, parent = init?.sha ? init.sha.slice(0, 12) : init?.from_task || null;
      return h`<tr><td><div class="nm">${a.name || 'Checkpoint'} ${champ.has(a.sha) ? raw('<span class="badge ok">champion</span>') : ''}${a.pinned ? raw('<span class="badge info">épinglé</span>') : ''}</div><div class="sub mono">${a.sha.slice(0, 16)}…</div></td>
        <td>${t ? h`<a href="#/taches/${encodeURIComponent(t.id)}">${t.name || t.id}</a><div class="sub">${t.experiment_id || ''}</div>` : raw('<span class="dim">inconnue</span>')}</td><td>${parent ? h`<span class="mono">${parent}</span>` : raw('<span class="dim">inconnu</span>')}</td><td class="sub">${ago(a.created)}</td><td class="sub">${bytes(a.size)}</td>
        <td style="text-align:right;white-space:nowrap"><button class="btn sm admin-only" data-do="eval" data-sha="${a.sha}" data-name="${a.name || ''}">Évaluer</button> <button class="btn sm" data-do="dl" data-sha="${a.sha}" data-name="${a.name || ''}">${icon('down')}</button> <button class="btn sm ghost ic" data-do="copy" data-sha="${a.sha}" aria-label="Copier l’empreinte" title="Copier l’empreinte">${icon('copy')}</button> <button class="btn sm admin-only" data-do="pin" data-sha="${a.sha}" data-pinned="${a.pinned ? 1 : 0}">${a.pinned ? 'Désépingler' : 'Épingler'}</button></td></tr>`;
    }).join('') : `<tr><td colspan="6">${empty(arts.some(a => a.kind === 'checkpoint') ? 'Aucun modèle ne correspond.' : 'Aucun checkpoint remonté pour le moment : ils apparaissent dès qu’un entraînement en produit un.', 'box')}</td></tr>`);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  q('#mq').oninput = draw;
  q('#mb').onclick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do, sha = b.dataset.sha;
    try {
      if (a === 'dl') await download(sha, b.dataset.name); else if (a === 'copy') copy(sha, 'Empreinte copiée.');
      else if (a === 'pin') { await api(`/api/v1/artifacts/${sha}/pin`, { pinned: b.dataset.pinned !== '1' }); toast(b.dataset.pinned === '1' ? 'Désépinglé.' : 'Épinglé : conservé lors du ménage.', 'ok'); load() }
      else if (a === 'eval') await createTask('', { preset: 'eval', agent: sha, name: 'Évaluer ' + (b.dataset.name || sha.slice(0, 8)) });
    } catch (x) { toast(x.message, 'err') }
  };
  load(); let t = null; return { update(w) { if (['refresh', 'events'].includes(w)) { clearTimeout(t); t = setTimeout(load, 900) } }, destroy() { clearTimeout(t) } };
}
