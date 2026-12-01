/* Administration : jetons d'enrolement, machines revoquees, versions, experiences, stockage et publication, decisions d'attribution, acquittement. Memes endpoints que l'ancienne console. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, bytes, toast, paint } from '../util.js';
import { badge, empty } from './shared.js';
import { confirmDialog } from '../ui.js';
import { showEnroll, addMachine, refreshAll } from '../operator.js';
import { STATUS } from '../labels.js';

const ui = { tab: 'tokens' };
const TABS = [['tokens', 'Jetons d’enrôlement'], ['revoked', 'Machines révoquées'], ['versions', 'Versions'], ['experiments', 'Expériences'], ['storage', 'Stockage & publication'], ['decisions', 'Décisions d’attribution']];
const act = async (fn, ok) => { try { await fn(); toast(ok, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } };
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="at" role="group" aria-label="Sections">${TABS.map(([k, l]) => `<button data-t="${k}" aria-pressed="${k === ui.tab}">${l}</button>`).join('')}</div><span class="sp"></span><button class="btn" id="ack">Acquitter les interventions</button></div><section class="card" id="av"></section>`;
  const q = s => root.querySelector(s); if (!session.write) { root.querySelector('#ack').hidden = true }
  async function draw() {
    const S = state.status, el = q('#av'); if (!S) return;
    if (ui.tab === 'tokens') {
      let T = []; try { T = await api('/api/v1/enroll-tokens') } catch (e) { el.innerHTML = `<p class="err">${esc(e.message)}</p>`; return }
      paint(el, h`<div class="card-h"><h2>Jetons d’enrôlement</h2><button class="btn pri admin-only" data-do="newtok">${icon('plus')}Nouveau jeton</button></div>${T.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Jeton</th><th>État</th><th>Machines</th><th></th></tr></thead><tbody>${T.map(t => h`<tr><td><div class="nm">${t.label || t.id}</div><div class="sub">créé ${ago(t.created)} · ${t.uses_total} enrôlement(s)${t.last_used ? ' · dernier ' + ago(t.last_used) : ''}</div></td><td><span class="badge ${t.state === 'actif' ? 'ok' : 'warn'}">${t.state}</span></td><td>${t.machines_active}/${t.machines}</td><td style="text-align:right;white-space:nowrap">${t.token ? h`<button class="btn sm" data-do="showtok" data-tok="${t.token}">Afficher</button> ` : ''}${t.revoked ? h`<button class="btn sm admin-only" data-do="allow" data-id="${t.id}" data-n="${t.machines}">Réautoriser</button>` : h`<button class="btn sm dng admin-only" data-do="revoke" data-id="${t.id}" data-n="${t.machines_active}">Révoquer</button>`}</td></tr>`)}</tbody></table></div>` : empty('Aucun jeton. Créez-en un pour brancher un ordinateur.', 'user')}`.s);
    } else if (ui.tab === 'revoked') {
      const R = S.revoked_workers || [];
      paint(el, h`<div class="card-h"><h2>Machines révoquées</h2></div>${R.length ? h`<div class="tbl-wrap"><table class="t"><tbody>${R.map(w => h`<tr><td><div class="nm">${w.name}</div><div class="sub">${w.id}${w.enroll_label ? ' · jeton ' + w.enroll_label : ''} · vue ${ago(w.last_seen)}</div></td><td class="sub">${w.hw?.cpu_model || ''}</td><td style="text-align:right"><button class="btn sm admin-only" data-do="wallow" data-id="${w.id}">Réautoriser</button></td></tr>`)}</tbody></table></div>` : empty('Aucune machine révoquée.', 'check')}`.s);
    } else if (ui.tab === 'versions') {
      paint(el, h`<div class="card-h"><h2>Versions du code d’entraînement</h2><span class="sub">les workers n’exécutent que des versions signées et approuvées</span></div>${S.versions.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Version</th><th>État</th><th>Déposée</th><th>Notes</th><th></th></tr></thead><tbody>${S.versions.map(v => h`<tr><td class="mono">${v.id.slice(0, 12)}</td><td>${badge(v.status)}</td><td class="sub">${ago(v.created)}</td><td class="sub" style="max-width:320px">${v.notes || ''}</td><td style="text-align:right;white-space:nowrap">${v.status !== 'approved' ? h`<button class="btn sm admin-only" data-do="vapprove" data-id="${v.id}">Approuver</button> ` : ''}${v.status !== 'canary' ? h`<button class="btn sm admin-only" data-do="vcanary" data-id="${v.id}">Canari</button> ` : ''}${v.status !== 'revoked' ? h`<button class="btn sm dng admin-only" data-do="vrevoke" data-id="${v.id}">Révoquer</button>` : ''}</td></tr>`)}</tbody></table></div>` : empty('Aucune version déposée.', 'box')}`.s);
    } else if (ui.tab === 'experiments') {
      paint(el, h`<div class="card-h"><h2>Expériences</h2></div>${S.experiments.length ? h`<div class="tbl-wrap"><table class="t"><thead><tr><th>Expérience</th><th>Tâches</th><th>Calcul</th><th></th></tr></thead><tbody>${S.experiments.map(e => h`<tr><td><div class="nm">${e.title || e.id}</div><div class="sub mono">${e.id} · ${e.status} · priorité ${e.priority}</div></td><td>${e.ok || 0} réussies · ${e.ko || 0} échouées · ${e.run || 0} en cours · ${e.n || 0} au total</td><td class="sub">${Math.round((e.cpu_s || 0) / 3600 * 10) / 10} h CPU · ${Math.round((e.gpu_s || 0) / 3600 * 10) / 10} h GPU</td><td style="text-align:right"><button class="btn sm admin-only" data-do="${e.status === 'paused' ? 'eresume' : 'epause'}" data-id="${e.id}">${e.status === 'paused' ? 'Reprendre' : 'Mettre en pause'}</button></td></tr>`)}</tbody></table></div>` : empty('Aucune expérience.', 'flask')}`.s);
    } else if (ui.tab === 'storage') {
      const s = S.storage, f = s.quota_bytes ? s.used_bytes / s.quota_bytes : 0;
      paint(el, h`<div class="card-h"><h2>Stockage & publication</h2></div><div class="grid g2"><div><div class="row" style="justify-content:space-between"><b>Stockage des artefacts</b><span class="sub">${bytes(s.used_bytes)} / ${bytes(s.quota_bytes)}</span></div><div class="bar ${f > .95 ? 'err' : f > .85 ? 'warn' : ''}" style="margin:8px 0"><i style="width:${(f * 100).toFixed(1)}%"></i></div><button class="btn admin-only" data-do="gc">Lancer le ménage (hors artefacts épinglés)</button></div>
        <div><b>Publication GitHub</b><p class="mut" style="margin:6px 0">${Object.entries(S.publish || {}).map(([k, v]) => k + ' : ' + v).join(' · ') || 'rien en attente'}</p><button class="btn admin-only" data-do="flush">Publier maintenant</button></div></div>`.s);
    } else if (ui.tab === 'decisions') {
      let D = []; try { D = await api('/api/v1/events?type=decision&latest=1&limit=40') } catch { }
      paint(el, h`<div class="card-h"><h2>Décisions d’attribution</h2><span class="sub">pourquoi une tâche est allée sur une machine</span></div>${D.length ? h`<div class="tbl-wrap"><table class="t"><tbody>${D.map(e => h`<tr><td class="sub" style="white-space:nowrap">${ago(e.t)}</td><td class="nm">${e.task_id} → ${S.workers.find(w => w.id === e.worker_id)?.name || e.worker_id}</td><td class="sub">${e.data.why || ''}${e.data.alternatives?.length ? ' · écartées : ' + e.data.alternatives.map(a => (a.task || '') + ' (' + (a.why || '') + ')').join(', ') : ''}</td></tr>`)}</tbody></table></div>` : empty('Aucune décision enregistrée.', 'tasks')}`.s);
    }
    if (!session.write) el.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  q('#at').onclick = e => { const b = e.target.closest('button[data-t]'); if (!b) return; ui.tab = b.dataset.t; q('#at').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); draw() };
  q('#ack').onclick = () => act(() => api('/api/v1/events/ack', { all: true }), 'Interventions acquittées.');
  q('#av').onclick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do, id = b.dataset.id;
    if (a === 'newtok') return addMachine(); if (a === 'showtok') return showEnroll(b.dataset.tok);
    if (a === 'revoke') { const n = +b.dataset.n; if (!(await confirmDialog({ title: 'Révoquer ce jeton', text: 'Plus aucune nouvelle machine ne pourra s’enrôler avec.', ok: 'Révoquer', danger: true }))) return; const m = n > 0 && await confirmDialog({ title: 'Machines déjà enrôlées', text: `Révoquer aussi les ${n} machine(s) enrôlée(s) avec ce jeton ?`, ok: 'Révoquer aussi', danger: true }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'revoke', machines: !!m }), 'Jeton révoqué.') }
    if (a === 'allow') { const n = +b.dataset.n; const m = n > 0 && await confirmDialog({ title: 'Réautoriser le jeton', text: 'Réautoriser aussi les machines enrôlées avec ce jeton ?', ok: 'Réautoriser aussi' }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'allow', machines: !!m }), 'Jeton réautorisé.') }
    if (a === 'wallow') return act(() => api(`/api/v1/workers/${id}/control`, { action: 'allow' }), 'Machine réautorisée.');
    if (a.startsWith('v')) { const m = { vapprove: 'approve', vcanary: 'canary', vrevoke: 'revoke' }[a]; if (m === 'revoke' && !(await confirmDialog({ title: 'Révoquer cette version', text: 'Les workers cesseront de l’utiliser.', ok: 'Révoquer', danger: true }))) return; return act(() => api(`/api/v1/versions/${id}/control`, { action: m }), 'Version mise à jour.') }
    if (a === 'epause' || a === 'eresume') return act(() => api(`/api/v1/experiments/${id}/control`, { action: a === 'epause' ? 'pause' : 'resume' }), 'Expérience mise à jour.');
    if (a === 'gc') { if (!(await confirmDialog({ title: 'Lancer le ménage', text: 'Supprime les artefacts non épinglés et non référencés.', ok: 'Lancer' }))) return; return act(async () => { const r = await api('/api/v1/gc', {}); toast('Libéré : ' + bytes(r.freed)) }, 'Ménage terminé.') }
    if (a === 'flush') return act(() => api('/api/v1/publish/flush', {}), 'Publication demandée.');
  };
  draw(); return { update(w) { if (['status', 'refresh'].includes(w)) draw() }, destroy() { } };
}
