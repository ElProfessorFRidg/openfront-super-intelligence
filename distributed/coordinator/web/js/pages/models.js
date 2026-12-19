/* Modèles : artefacts remontés par les workers, filtrés par type (checkpoints par défaut, jeux de données, traces). Empreinte, tâche source, parent connu, champion, épinglage, téléchargement, évaluation d'un checkpoint.
   Source = artefacts et tâches : aucune métadonnée inventée (parent inconnu = « inconnu »). */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, bytes, copy, toast, paint, taskTitle } from '../util.js';
import { empty } from './shared.js';
import { createTask } from '../operator.js';
import { stackTables } from './compare.js';

export async function download(sha, name) {
  const r = await fetch('/api/v1/artifacts/' + sha, { headers: { Authorization: 'Bearer ' + session.tok } }); if (!r.ok) return toast('Téléchargement impossible (' + r.status + ').', 'err');
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = name || sha.slice(0, 12); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 8000);
}
const KINDS = { checkpoint: 'Checkpoints', dataset: 'Jeux de données', trace: 'Traces', eval: 'Résultats d’évaluation' }, kindName = k => KINDS[k] || k, ORDER = ['checkpoint', 'dataset', 'trace', 'eval'];
const ui = { kind: 'checkpoint' };
export function mount(root) {
  root.innerHTML = `<button class="btn pri pill-big admin-only rs-new" id="mkeval" type="button">${icon('flask')}Créer une évaluation</button>
    <div class="seg-scroll"><div class="seg" id="mk" role="group" aria-label="Type d’artefact"></div></div>
    <div class="bar-tools"><input id="mq" type="search" placeholder="Rechercher un nom, une empreinte" aria-label="Rechercher"><span class="sp"></span><span class="k" id="mc"></span></div>
    <div class="tbl-wrap"><table class="t"><thead><tr><th>Nom</th><th>Origine</th><th>Parent</th><th>Créé</th><th>Taille</th><th></th></tr></thead><tbody id="mb"></tbody></table></div>`;
  root.classList.add('rs'); const q = s => root.querySelector(s); let arts = [], champs = [], tasks = [];
  q('#mkeval').onclick = () => createTask('', state.console?.presets?.eval ? { preset: 'eval' } : {}).catch(e => toast(e.message, 'err'));
  async function load() { try { [arts, champs, tasks] = await Promise.all([api('/api/v1/artifacts'), api('/api/v1/champions').catch(() => []), api('/api/v1/tasks?limit=500')]) } catch (e) { q('#mc').textContent = e.message; return } draw() }
  function draw() {
    const needle = q('#mq').value.toLowerCase(), byId = new Map(tasks.map(t => [t.id, t])), champ = new Set(champs.map(c => c.sha));
    const kinds = [...new Set(['checkpoint', ...arts.map(a => a.kind)])].sort((a, b) => (ORDER.indexOf(a) + 1 || 99) - (ORDER.indexOf(b) + 1 || 99)); if (!kinds.includes(ui.kind)) ui.kind = kinds[0];
    paint(q('#mk'), kinds.map(k => `<button data-k="${esc(k)}" aria-pressed="${k === ui.kind}">${esc(kindName(k))} <span class="n">${arts.filter(a => a.kind === k).length}</span></button>`).join(''));
    const ck = ui.kind === 'checkpoint', list = arts.filter(a => a.kind === ui.kind).filter(a => !needle || (a.name + ' ' + a.sha + ' ' + a.task_id).toLowerCase().includes(needle));
    q('#mc').textContent = list.length + (list.length > 1 ? ' fichiers' : ' fichier');
    paint(q('#mb'), list.length ? list.map(a => {
      const t = byId.get(a.task_id), init = t?.init_from, parent = init?.sha ? init.sha.slice(0, 12) : init?.from_task ? (byId.get(init.from_task)?.name || null) : null;
      return h`<tr><td><div class="nm">${a.name || kindName(a.kind)} ${champ.has(a.sha) ? raw('<span class="badge ok">Champion</span>') : ''}${a.pinned ? raw('<span class="badge info">Épinglé</span>') : ''}</div><div class="k mono">${a.sha.slice(0, 16)}…</div></td>
        <td>${t ? h`<a href="#/taches/${encodeURIComponent(t.id)}">${taskTitle(t)}</a>` : raw('<span class="dim">inconnue</span>')}</td><td>${ck ? (parent ? h`<span class="mono">${parent}</span>` : raw('<span class="dim">inconnu</span>')) : ''}</td><td class="sub">${ago(a.created)}</td><td class="sub">${bytes(a.size)}</td>
        <td class="rs-acts">${ck ? h`<button class="btn sm admin-only" data-do="eval" data-sha="${a.sha}" data-name="${a.name || ''}">Évaluer</button>` : ''}<button class="btn sm ic" data-do="dl" data-sha="${a.sha}" data-name="${a.name || ''}" aria-label="Télécharger" title="Télécharger">${icon('down')}</button><button class="btn sm ic ghost" data-do="copy" data-sha="${a.sha}" aria-label="Copier l’empreinte" title="Copier l’empreinte">${icon('copy')}</button><button class="btn sm admin-only" data-do="pin" data-sha="${a.sha}" data-pinned="${a.pinned ? 1 : 0}">${a.pinned ? 'Désépingler' : 'Épingler'}</button></td></tr>`;
    }).join('') : `<tr><td colspan="6">${empty(arts.some(a => a.kind === ui.kind) ? 'Aucun résultat.' : 'Aucun fichier de ce type pour le moment.', 'box')}</td></tr>`);
    root.querySelector('thead th:nth-child(3)').hidden = !ck; if (!ck) root.querySelectorAll('#mb tr').forEach(tr => { if (tr.children.length > 1) tr.children[2].hidden = true }); stackTables(root);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  q('#mq').oninput = draw; q('#mk').onclick = e => { const b = e.target.closest('[data-k]'); if (b) { ui.kind = b.dataset.k; draw() } };
  q('#mb').onclick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do, sha = b.dataset.sha;
    try {
      if (a === 'dl') await download(sha, b.dataset.name); else if (a === 'copy') copy(sha, 'Empreinte copiée.');
      else if (a === 'pin') { await api(`/api/v1/artifacts/${sha}/pin`, { pinned: b.dataset.pinned !== '1' }); toast(b.dataset.pinned === '1' ? 'Désépinglé.' : 'Épinglé : conservé lors du ménage.', 'ok'); load() }
      else if (a === 'eval') await createTask('', { preset: 'eval', agent: sha, name: 'Évaluer ' + (b.dataset.name || sha.slice(0, 8)) });
    } catch (x) { toast(x.message, 'err') }
  };
  load(); let t = null; return { update(w) { if (['refresh', 'events'].includes(w)) { clearTimeout(t); t = setTimeout(load, 900) } }, destroy() { clearTimeout(t); root.classList.remove('rs') } };
}
