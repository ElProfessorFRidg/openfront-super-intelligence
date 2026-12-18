/* Accès et jetons : jetons d'enrôlement (nouveau, afficher, révoquer avec double confirmation, réautoriser), stockage et publication (jauge, ménage, publier),
   plus deux segments gardés pour les gestes qui n'ont pas encore leur page : interventions (Accueil) et expériences (Tâches). Mêmes endpoints que l'ancienne console.
   Paramètre d'adresse ?s=tokens|storage|attention|experiments. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, ago, bytes, toast, paint, plural } from '../util.js';
import { empty } from './shared.js';
import { confirmDialog, dialog } from '../ui.js';
import { showEnroll, addMachine, refreshAll } from '../operator.js';
import { eventInfo } from '../labels.js';

const ui = { tab: 'tokens' };
const TABS = [['tokens', 'Jetons'], ['storage', 'Stockage'], ['attention', 'À traiter'], ['experiments', 'Expériences']];
const ART = { trace: 'Traces', eval: 'Évaluations', checkpoint: 'Points de reprise', dataset: 'Jeux de données', model: 'Modèles', log: 'Journaux' };
const EXP = { running: ['En cours', 'running', ''], active: ['En cours', 'running', ''], paused: ['En pause', 'paused', 'w-warn'], cancelled: ['Annulée', 'offline', ''], completed: ['Terminée', 'done', 'w-ac'], done: ['Terminée', 'done', 'w-ac'] };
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
        const T = await api('/api/v1/enroll-tokens'), R = S.revoked_workers || [], on = T.filter(t => !t.revoked), off = T.filter(t => t.revoked);
        const row = (t, end) => h`<div class="cr-row mo-tok"><span class="cr-i">${icon('key')}</span><span class="mr-t"><b>${tkey(t)}</b><span>${!t.machines ? 'Non utilisé' : t.machines_active === t.machines ? plural(t.machines, 'machine') : t.machines_active + ' sur ' + plural(t.machines, 'machine') + ' actives'}${t.last_used ? ' · ' + ago(t.last_used) : ''}</span></span>${end}</div>`;
        html = String(h`<dl class="facts mo-kv mo-role card"><dt>Rôle de cette session</dt><dd>${session.write ? 'Administrateur' : 'Lecture seule'}</dd></dl>
          <button class="btn pri mo-lead admin-only" type="button" data-do="newtok">${icon('laptop')}Ajouter un ordinateur</button>
          <h2 class="mo-sec">Jetons d’enrôlement</h2>${on.length ? h`<div class="card cr-list">${on.map(t => row(t, t.token ? h`<button class="btn sm" type="button" data-do="showtok" data-tok="${t.token}">Afficher</button>` : ''))}</div>` : (empty('Aucun jeton actif', 'user'))}
          ${off.length ? h`<h2 class="mo-sec">Jetons révoqués</h2><div class="card cr-list">${off.map(t => row(t, h`<button class="btn sm admin-only" type="button" data-do="allow" data-id="${t.id}" data-n="${t.machines}">Réautoriser</button>`))}</div>` : ''}
          ${R.length ? h`<h2 class="mo-sec">Machines révoquées</h2><div class="card cr-list"><a class="cr-row" href="#/machines"><span class="cr-i">${icon('server')}</span><span>${plural(R.length, 'machine')} révoquée${R.length > 1 ? 's' : ''}</span>${icon('chev', 'chev')}</a></div>` : ''}
          ${on.length ? h`<section class="mo-zone admin-only"><h2 class="mo-sec">Zone dangereuse</h2><div class="card cr-list">${on.map(t => h`<button class="cr-row dng" type="button" data-do="revoke" data-id="${t.id}" data-n="${t.machines_active}" data-name="${tkey(t)}" data-k="rv-${t.id}"><span class="cr-i">${icon('x')}</span><span>Révoquer ${tkey(t)}</span></button>`)}</div></section>` : ''}`);
      } else if (ui.tab === 'attention') {
        const A = (await api('/api/v1/events?attention=1&limit=500')).slice().reverse();
        html = String(h`<div class="mo-sech"><h2 class="mo-sec">Interventions</h2><span class="mo-n">${A.length || ''}</span></div>${A.length ? h`<button class="btn mo-lead admin-only" type="button" id="ack">Tout acquitter</button><div class="card cr-list">${A.map(e => h`<div class="cr-row mo-int"><span class="mo-pst ${e.severity === 'error' ? 'err' : 'warn'}">${glyph(e.severity === 'error' ? 'failed' : 'pending')}</span><span class="mr-t"><b>${eventInfo(e)[0]}</b><span>${ago(e.t)}${e.task_id ? h` · <a href="#/taches/${encodeURIComponent(e.task_id)}">${(state.tasks || []).find(t => t.id === e.task_id)?.name || 'tâche'}</a>` : ''}${e.worker_id ? ' · ' + ((S.workers || []).find(w => w.id === e.worker_id)?.name || 'machine') : ''}</span>${e.data?.error || e.data?.warning || e.data?.message || e.data?.advice ? h`<span class="mo-err mono">${String(e.data.error || e.data.warning || e.data.message || e.data.advice).slice(-200)}</span>` : ''}</span><button class="btn sm admin-only" type="button" data-do="ack1" data-id="${e.seq}">Acquitter</button></div>`)}</div>` : (empty('Aucune intervention en attente', 'check'))}`);
      } else if (ui.tab === 'experiments') {
        html = String(h`<h2 class="mo-sec mo-first">Expériences</h2>${S.experiments.length ? h`<div class="mo-stack">${S.experiments.map(e => { const [w, g, cl] = EXP[e.status] || [e.status, 'pending', '']; return h`<article class="card mo-card"><div class="mo-head"><div class="mo-ht"><div class="mo-tr"><b class="mo-title">${e.title || e.id}</b></div><p class="mo-st"><span class="stw ${cl}">${glyph(g)}${w}</span><span>priorité ${e.priority}</span></p></div></div>
          <p class="mo-cause">${plural(e.ok || 0, 'réussie')} · ${plural(e.ko || 0, 'échouée')} · ${e.run || 0} en cours · ${e.n || 0} au total · ${Math.round((e.cpu_s || 0) / 3600 * 10) / 10} h CPU · ${Math.round((e.gpu_s || 0) / 3600 * 10) / 10} h GPU</p>
          ${e.status === 'cancelled' ? '' : h`<div class="mo-acts mo-wrap"><button class="btn sm admin-only" type="button" data-do="${e.status === 'paused' ? 'eresume' : 'epause'}" data-id="${e.id}">${e.status === 'paused' ? 'Reprendre' : 'Mettre en pause'}</button><button class="btn sm admin-only" type="button" data-do="eprio" data-id="${e.id}" data-p="${e.priority}">Priorité</button><button class="btn sm dng admin-only" type="button" data-do="ecancel" data-id="${e.id}" data-name="${e.title || e.id}">Annuler</button></div>`}</article>` })}</div>` : (empty('Aucune expérience', 'flask'))}`);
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
    if (e.target.closest('#ack')) { if (!(await confirmDialog({ title: 'Tout acquitter', text: 'Toutes les interventions en attente seront marquées comme traitées.', ok: 'Tout acquitter' }))) return; act(() => api('/api/v1/events/ack', { all: true }), 'Interventions acquittées.').then(draw); return }
    const b = e.target.closest('[data-do]'); if (!b) return; const a = b.dataset.do, id = b.dataset.id;
    if (a === 'newtok') return addMachine(); if (a === 'showtok') return showEnroll(b.dataset.tok);
    if (a === 'revoke') { const n = +b.dataset.n; if (!(await confirmDialog({ title: 'Révoquer ' + b.dataset.name + ' ?', text: 'Plus aucune nouvelle machine ne pourra s’enrôler avec ce jeton.', ok: 'Révoquer', danger: true }))) return; const m = n > 0 && await confirmDialog({ title: 'Machines déjà enrôlées', text: `Révoquer aussi ${plural(n, 'machine enrôlée', 'machines enrôlées')} avec ce jeton ? Elles ne pourront plus recevoir de tâches.`, ok: 'Révoquer aussi', danger: true }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'revoke', machines: !!m }), 'Jeton révoqué.').then(draw) }
    if (a === 'allow') { const n = +b.dataset.n; const m = n > 0 && await confirmDialog({ title: 'Réautoriser le jeton', text: 'Réautoriser aussi les machines enrôlées avec ce jeton ?', ok: 'Réautoriser aussi' }); return act(() => api(`/api/v1/enroll-tokens/${id}/control`, { action: 'allow', machines: !!m }), 'Jeton réautorisé.').then(draw) }
    if (a === 'ack1') return act(() => api('/api/v1/events/ack', { seqs: [+id] }), 'Intervention acquittée.').then(draw);
    if (a === 'eprio') {
      const d = dialog({ title: 'Priorité de l’expérience', body: h`<form id="ep"><label class="f">Priorité<input name="p" type="number" min="-50" max="1000" step="1" inputmode="numeric" required autofocus value="${b.dataset.p}"></label><footer><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Enregistrer</button></footer></form>`.s });
      const f = d.el.querySelector('#ep'); f.querySelector('[data-x]').onclick = d.close;
      f.onsubmit = e => { e.preventDefault(); d.close(); act(() => api(`/api/v1/experiments/${id}/control`, { action: 'priority', value: +f.elements.p.value }), 'Priorité enregistrée.').then(draw) }; return;
    }
    if (a === 'ecancel') { if (!(await confirmDialog({ title: 'Annuler ' + b.dataset.name + ' ?', text: 'Toutes ses tâches non terminées sont annulées. Les résultats déjà obtenus sont conservés. Irréversible.', ok: 'Annuler l’expérience', danger: true }))) return; return act(() => api(`/api/v1/experiments/${id}/control`, { action: 'cancel', why: 'depuis l’interface' }), 'Expérience annulée.').then(draw) }
    if (a === 'epause' || a === 'eresume') return act(() => api(`/api/v1/experiments/${id}/control`, { action: a === 'epause' ? 'pause' : 'resume' }), 'Expérience mise à jour.').then(draw);
    if (a === 'gc') { if (!(await confirmDialog({ title: 'Lancer le ménage ?', text: 'Supprime les artefacts non épinglés et non référencés. Irréversible.', ok: 'Lancer le ménage', danger: true }))) return; return act(async () => { const r = await api('/api/v1/gc', {}); toast('Libéré : ' + bytes(r.freed)) }, 'Ménage terminé.').then(draw) }
    if (a === 'flush') return act(() => api('/api/v1/publish/flush', {}), 'Publication demandée.').then(draw);
  };
  draw(); return { update(w) { if (['status', 'refresh'].includes(w) && !document.querySelector('.dlg,.drawer')) draw() }, destroy() { } };
}
