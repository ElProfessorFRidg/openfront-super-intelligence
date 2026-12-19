/* Accès et jetons : jetons d'enrôlement (nouveau, afficher, révoquer avec double confirmation, réautoriser), stockage et publication (jauge, ménage, publier).
   Les interventions vivent à l'Accueil (À traiter), les expériences dans Tâches, les machines révoquées dans Machines. Mêmes endpoints que l'ancienne console.
   Paramètre d'adresse ?s=tokens|storage. */
import { api, state, session } from '../api.js';
import { h, esc, icon, ago, bytes, toast, paint, plural } from '../util.js';
import { empty } from './shared.js';
import { confirmDialog } from '../ui.js';
import { showEnroll, addMachine, refreshAll } from '../operator.js';

const ui = { tab: 'tokens' };
const TABS = [['tokens', 'Jetons'], ['storage', 'Stockage']];
const ART = { trace: 'Traces', eval: 'Évaluations', checkpoint: 'Points de reprise', dataset: 'Jeux de données', model: 'Modèles', log: 'Journaux' };
const act = async (fn, ok) => { try { await fn(); toast(ok, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } };
const tkey = t => t.label || 'Sans nom';

export function mount(root, params) {
  const s0 = params?.get('s'); if (TABS.some(t => t[0] === s0)) ui.tab = s0;
  root.innerHTML = `<div class="mo-w"><div class="seg-scroll"><div class="seg" id="at" role="group" aria-label="Sections">${TABS.map(([k, l]) => `<button type="button" data-t="${k}" aria-pressed="${k === ui.tab}">${l}</button>`).join('')}</div></div><section class="mo-av" id="av"></section></div>`;
  const q = s => root.querySelector(s); let seq = 0;
  const hide = el => { if (!session.write) el.querySelectorAll('.admin-only').forEach(b => b.hidden = true) };
  async function draw() {
    const S = state.status, el = q('#av'), my = ++seq; if (!S) return;
    let html = '';
    try {
      if (ui.tab === 'tokens') {
        const T = await api('/api/v1/enroll-tokens'), on = T.filter(t => !t.revoked), off = T.filter(t => t.revoked);
        const row = (t, end) => h`<div class="cr-row mo-tok"><span class="cr-i">${icon('key')}</span><span class="mr-t"><b>${tkey(t)}</b><span>${!t.machines ? 'Non utilisé' : t.machines_active === t.machines ? plural(t.machines, 'machine') : t.machines_active + ' sur ' + plural(t.machines, 'machine') + ' actives'}${t.last_used ? ' · ' + ago(t.last_used) : ''}</span></span>${end}</div>`;
        html = String(h`<dl class="facts mo-kv mo-role card"><dt>Rôle de cette session</dt><dd>${session.write ? 'Administrateur' : 'Lecture seule'}</dd></dl>
          <button class="btn pri mo-lead admin-only" type="button" data-do="newtok">${icon('laptop')}Ajouter un ordinateur</button>
          <h2 class="mo-sec">Jetons d’enrôlement</h2>${on.length ? h`<div class="card cr-list">${on.map(t => row(t, t.token ? h`<button class="btn sm" type="button" data-do="showtok" data-tok="${t.token}" data-name="${tkey(t)}">Afficher</button>` : ''))}</div>` : (empty('Aucun jeton actif', 'user'))}
          ${off.length ? h`<h2 class="mo-sec">Jetons révoqués</h2><div class="card cr-list">${off.map(t => row(t, h`<button class="btn sm admin-only" type="button" data-do="allow" data-id="${t.id}" data-n="${t.machines}">Réautoriser</button>`))}</div>` : ''}
          ${on.length ? h`<section class="mo-zone admin-only"><h2 class="mo-sec">Zone dangereuse</h2><div class="card cr-list">${on.map(t => h`<button class="cr-row dng" type="button" data-do="revoke" data-id="${t.id}" data-n="${t.machines_active}" data-name="${tkey(t)}" data-k="rv-${t.id}"><span class="cr-i">${icon('x')}</span><span>Révoquer ${tkey(t)}</span></button>`)}</div></section>` : ''}`);
      } else if (ui.tab === 'storage') {
        const [A, PS] = await Promise.all([api('/api/v1/artifacts').catch(() => []), api('/api/v1/private-store').catch(() => null)]);
        const s = S.storage, f = s.quota_bytes ? s.used_bytes / s.quota_bytes : 0, cnt = {}; for (const a of A) cnt[a.kind] = (cnt[a.kind] || 0) + 1;
        const pub = Object.entries(S.publish || {}).filter(([k]) => k !== 'oldest_pending_s');
        html = String(h`<div class="card mo-gcard"><p class="mo-k">Utilisé</p><p class="mo-big">${bytes(s.used_bytes)} <small>sur ${bytes(s.quota_bytes)}</small></p><div class="bar ${f > .95 ? 'err' : f > .85 ? 'warn' : ''} mo-gbar" role="img" aria-label="${Math.round(f * 100)} % utilisé"><i style="width:${Math.max(.6, f * 100).toFixed(1)}%"></i></div></div>
          ${Object.keys(cnt).length ? h`<dl class="facts mo-kv card">${Object.entries(cnt).map(([k, n]) => h`<dt>${ART[k] || k}</dt><dd class="mono">${n}</dd>`)}</dl>` : ''}
          <h2 class="mo-sec">Publication</h2><div class="card cr-list"><div class="cr-row"><span class="cr-i">${icon('check')}</span><span class="mr-t"><b>GitHub public</b><span>${pub.length ? pub.map(([k, n]) => n + ' ' + k).join(' · ') : 'Rien en attente'}</span></span><button class="btn sm admin-only" type="button" data-do="flush">Publier</button></div>
          <div class="cr-row"><span class="cr-i">${icon('storage')}</span><span class="mr-t"><b>Stockage privé</b><span>${PS && PS.configured ? h`${PS.backend} · ${PS.private_confirmed === true ? 'privé confirmé' : 'visibilité non confirmée'} · ${bytes(PS.used_bytes)} sur ${bytes(PS.quota_bytes)}${PS.allow_new_uploads === false ? ' · envois suspendus' : ''}` : 'Non configuré'}</span></span></div></div>
          <section class="mo-zone admin-only"><h2 class="mo-sec">Zone dangereuse</h2><div class="card cr-list"><button class="cr-row dng" type="button" data-do="gc" data-k="gc"><span class="cr-i">${icon('archive')}</span><span>Lancer le ménage</span></button></div></section>`);
      }
    } catch (e) { html = `<p class="err">${esc(e.message)}</p>` }
    if (my !== seq) return; paint(el, html); hide(el);
  }
  q('#at').onclick = e => { const b = e.target.closest('button[data-t]'); if (!b) return; ui.tab = b.dataset.t; q('#at').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); draw() };
  q('#av').onclick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do, id = b.dataset.id;
    if (a === 'newtok') return addMachine(); if (a === 'showtok') return showEnroll(b.dataset.tok, b.dataset.name);
    if (a === 'revoke') { const n = +b.dataset.n; if (!(await confirmDialog({ title: 'Révoquer ' + b.dataset.name + ' ?', text: 'Plus aucune nouvelle machine ne pourra s’enrôler avec ce jeton.', ok: 'Révoquer', danger: true }))) return; const m = n > 0 && await confirmDialog({ title: 'Machines déjà enrôlées', text: `Révoquer aussi ${plural(n, 'machine enrôlée', 'machines enrôlées')} avec ce jeton ? Elles ne pourront plus recevoir de tâches.`, ok: 'Révoquer aussi', danger: true }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'revoke', machines: !!m }), 'Jeton révoqué.').then(draw) }
    if (a === 'allow') { const n = +b.dataset.n; const m = n > 0 && await confirmDialog({ title: 'Réautoriser le jeton', text: 'Réautoriser aussi les machines enrôlées avec ce jeton ?', ok: 'Réautoriser aussi' }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'allow', machines: !!m }), 'Jeton réautorisé.').then(draw) }
    if (a === 'gc') { if (!(await confirmDialog({ title: 'Lancer le ménage ?', text: 'Supprime les artefacts non épinglés et non référencés. Irréversible.', ok: 'Lancer le ménage', danger: true }))) return; return act(async () => { const r = await api('/api/v1/gc', {}); toast('Libéré : ' + bytes(r.freed)) }, 'Ménage terminé.').then(draw) }
    if (a === 'flush') return act(() => api('/api/v1/publish/flush', {}), 'Publication demandée.').then(draw);
  };
  draw(); return { update(w) { if (['status', 'refresh'].includes(w) && !document.querySelector('.dlg,.drawer')) draw() }, destroy() { } };
}
