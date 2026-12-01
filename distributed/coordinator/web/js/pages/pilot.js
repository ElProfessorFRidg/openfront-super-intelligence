/* Pilotage : ce que le superviseur déterministe voit, pourquoi une machine est inactive, ce qu'il propose, ce qu'il a fait (mode, budget, annulation),
   incidents avec diagnostic, stockage privé (quota, vérification), publication. Aucune commande fictive : tout vient de /api/v1/pilot, /incidents, /private-store. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, ago, dur, bytes, toast, paint } from '../util.js';
import { confirmDialog } from '../ui.js';
import { empty } from './shared.js';

const ST = { free: ['Libre', 'ok'], busy: ['Occupée', 'info'], partial: ['Partiellement libre', 'ok'], paused: ['En pause', 'warn'], stale: ['Télémétrie périmée', 'warn'], offline: ['Hors ligne', 'err'], quarantined: ['Quarantaine', 'err'], stopping: ['Arrêt demandé', 'warn'] };
const KIND = { idle_with_backlog: 'Machine libre malgré du travail prêt', stale_telemetry: 'Télémétrie périmée', quarantine: 'Machine en quarantaine', stuck_ready: 'Tâche prête sans machine', retarget_version: 'Version révoquée à re-pointer', retry_transient: 'Panne transitoire à relancer', human_needed: 'Intervention humaine', failed: 'Échec', publish_backlog: 'File de publication', publish_quarantined: 'Publication mise en quarantaine', publish_conflict: 'Conflit de publication', private_store_errors: 'Stockage privé en erreur' };
const MODE = { off: 'Désactivé', dry: 'Observer seulement (dry-run)', auto: 'Automatique borné' };
const pill = (k, l) => `<span class="badge ${k}">${esc(l)}</span>`;

export function mount(root) {
  root.innerHTML = `<div class="grid g4 kpis" id="pk"></div>
  <section class="card"><div class="card-h"><h2>Pilotage automatique</h2><span class="sub">superviseur déterministe : aucun modèle de langage dans la boucle des baux</span></div><div class="row" style="gap:12px;flex-wrap:wrap;align-items:center" id="pc"></div></section>
  <div class="grid g2"><section class="card"><div class="card-h"><h2>Pourquoi chaque machine est (in)active</h2></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Machine</th><th>État</th><th>Raison</th></tr></thead><tbody id="pw"></tbody></table></div></section>
  <section class="card"><div class="card-h"><h2>Reste à calculer</h2><span class="sub">fourchettes issues de débits mesurés</span></div><div id="pe"></div></section></div>
  <section class="card"><div class="card-h"><h2>Propositions du superviseur</h2></div><div id="pp"></div></section>
  <section class="card"><div class="card-h"><h2>Décisions enregistrées</h2><span class="sub">chaque décision garde sa raison, avant/après et son auteur</span></div><div class="tbl-wrap"><table class="t"><thead><tr><th>Quand</th><th>Genre</th><th>Sujet</th><th>Raison</th><th>Statut</th><th></th></tr></thead><tbody id="pd"></tbody></table></div></section>
  <div class="grid g2"><section class="card"><div class="card-h"><h2>Incidents</h2></div><div id="pi"></div></section><section class="card"><div class="card-h"><h2>Stockage privé et publication</h2></div><div id="ps"></div></section></div>`;
  const q = s => root.querySelector(s); let P = null, I = null, S = null;
  async function load() {
    try { [P, I, S] = await Promise.all([api('/api/v1/pilot'), api('/api/v1/incidents').catch(() => null), api('/api/v1/private-store').catch(() => null)]) }
    catch (e) { q('#pc').innerHTML = `<span class="err">${esc(e.message)}</span>`; return }
    draw();
  }
  function draw() {
    if (!P) return; const c = P.config, s = P.state, ws = s.workers, free = ws.filter(w => w.state === 'free' || w.state === 'partial').length, tk = s.tasks;
    paint(q('#pk'), `<div class="card kpi"><span class="l">Machines libres</span><span class="v ${free ? 'ok' : ''}">${free}<small>/${ws.length}</small></span><span class="s">télémétrie fraîche seulement</span></div>
      <div class="card kpi"><span class="l">Tâches prêtes</span><span class="v">${s.ready}</span><span class="s">${(s.stuck || []).length} sans machine depuis &gt; 10 min</span></div>
      <div class="card kpi"><span class="l">Propositions</span><span class="v ${P.proposals.length ? 'warn' : ''}">${P.proposals.length}</span><span class="s">mode : ${esc(MODE[c.mode])}${c.paused ? ' · en pause' : ''}</span></div>
      <div class="card kpi"><span class="l">Publication</span><span class="v">${s.publish.pending || 0}</span><span class="s">en attente · ${s.publish.quarantined || 0} en quarantaine</span></div>`);
    paint(q('#pc'), `<label class="sub">Mode <select id="pmode" ${session.write ? '' : 'disabled'}>${Object.entries(MODE).map(([k, l]) => `<option value="${k}" ${k === c.mode ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
      <button class="btn sm admin-only" id="ppause">${c.paused ? 'Reprendre l’automatisme' : 'Mettre l’automatisme en pause'}</button>
      <button class="btn sm admin-only" id="ptick">Observer maintenant</button>
      <span class="sub">Budget : ${c.budget_per_h} action(s)/h · actions possibles seulement : re-pointer une tâche dont la version est révoquée, relancer une fois une panne réseau. Contrôle local et pauses toujours respectés.</span>`);
    paint(q('#pw'), ws.length ? ws.map(w => { const [l, k] = ST[w.state] || [w.state, '']; return h`<tr><td><div class="nm">${w.name}</div><div class="sub">${w.last_seen_s == null ? '—' : 'vue il y a ' + dur(w.last_seen_s)}</div></td><td>${raw(pill(k, l))}</td><td class="sub">${w.why}</td></tr>` }).join('') : `<tr><td colspan="3">${empty('Aucune machine enrôlée.', 'server')}</td></tr>`);
    const e = s.eta; paint(q('#pe'), e.items.length ? h`<div>${e.items.map(i => h`<div class="row" style="justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--line)"><span><b>${i.kind}</b> <span class="sub">${Math.round(i.remaining)} ${i.unit}</span></span><span>${i.range_s ? (i.range_s[0] === i.range_s[1] ? '≈ ' + dur(i.range_s[0]) : dur(i.range_s[0]) + ' – ' + dur(i.range_s[1])) : h`<span class="sub">inconnu</span>`}</span></div>`)}<p class="sub">${e.total_range_s ? 'Total : ' + dur(e.total_range_s[0]) + ' – ' + dur(e.total_range_s[1]) + '. ' : ''}${e.note}</p></div>`.s : String(empty('Plus rien à calculer.', 'check')));
    paint(q('#pp'), P.proposals.length ? P.proposals.map(p => h`<div class="row" style="gap:10px;padding:8px 0;border-bottom:1px solid var(--line);align-items:flex-start"><span class="ev-i warn">${icon('info')}</span><div style="flex:1"><div class="nm" style="font-size:13.5px">${KIND[p.kind] || p.kind}</div><div class="sub">${p.reason}</div></div><span class="sub mono">${p.subject}</span></div>`).join('') : String(empty('Rien à signaler : le superviseur ne propose aucune action.', 'check')));
    const D = P.decisions; paint(q('#pd'), D.length ? D.map(d => h`<tr><td class="sub">${ago(d.t)}</td><td>${KIND[d.kind] || d.kind}</td><td class="mono sub">${d.subject}</td><td class="sub" style="max-width:360px">${d.reason}</td><td>${raw(d.undone ? pill('', 'annulée') : d.applied ? pill('ok', 'appliquée') : pill('info', 'proposée'))}</td><td>${d.applied && !d.undone && d.kind === 'retarget_version' ? h`<button class="btn sm admin-only" data-undo="${d.id}">Annuler</button>` : ''}</td></tr>`).join('') : `<tr><td colspan="6">${empty('Aucune décision enregistrée.', 'logs')}</td></tr>`);
    const L = I?.incidents || []; paint(q('#pi'), L.length ? h`<div>${L.slice(0, 12).map(i => h`<div style="padding:8px 0;border-bottom:1px solid var(--line)"><div class="row" style="justify-content:space-between"><span class="nm" style="font-size:13.5px">${i.task} · <span class="mono">${i.class}</span></span>${raw(pill(i.state === 'repare verifie' ? 'ok' : i.state === 'echec definitif' ? 'err' : 'warn', i.state))}</div><div class="sub">${i.advice || ''}${i.retry_in_s ? ' · reprise dans ' + dur(i.retry_in_s) : ''}${i.human_needed ? ' · intervention humaine nécessaire' : ''}</div></div>`)}<p class="sub">${I.stats.repares_verifies}/${I.stats.total} réparé(s) vérifié(s). ${I.stats.note}</p></div>`.s : String(empty('Aucun incident.', 'check')));
    let st = '';
    if (!S || !S.configured) st += `<p class="sub">Stockage privé <b>non configuré</b> : les artefacts restent sur le VPS seulement. Configurez <span class="mono">OFSI_PRIVATE_BACKEND</span> (Hugging Face privé) côté serveur.</p>`;
    else st += `<div class="row" style="justify-content:space-between"><span>${esc(S.backend)} · ${S.private_confirmed === true ? pill('ok', 'privé confirmé') : pill('err', 'visibilité non confirmée')}</span><span class="sub">${bytes(S.used_bytes)} / ${bytes(S.quota_bytes)} · ${pill(S.level === 'normal' ? 'ok' : S.level === 'attention' ? 'warn' : 'err', S.level)}</span></div><div class="sub" style="padding:6px 0">En attente d’envoi : ${bytes(S.pending_bytes)} · ${Object.entries(S.refs || {}).map(([k, n]) => n + ' ' + k).join(', ') || 'rien'}${S.allow_new_uploads ? '' : ' · <b>envois suspendus (quota)</b>'}</div>`;
    st += `<div class="sub" style="padding:6px 0">GitHub (public) : ${Object.entries(s.publish).filter(([k]) => k !== 'oldest_pending_s').map(([k, n]) => n + ' ' + k).join(', ') || 'rien'}. Seul un identifiant opaque (SHA-256) y référence un artefact privé.</div>`;
    paint(q('#ps'), st);
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  }
  async function ctl(body) { try { await api('/api/v1/pilot/control', body); toast('Réglage enregistré.', 'ok'); load() } catch (e) { toast(e.message, 'err') } }
  root.addEventListener('change', async e => { if (e.target.id !== 'pmode') return; const m = e.target.value; if (m === 'auto' && !await confirmDialog({ title: 'Activer le mode automatique ?', text: 'Le superviseur appliquera seul une liste fermée d’actions bornées (budget horaire, annulables). Les pauses et contrôles locaux restent prioritaires.', ok: 'Activer' })) { e.target.value = P.config.mode; return } ctl({ mode: m }) });
  root.addEventListener('click', async e => {
    if (e.target.closest('#ppause')) ctl({ paused: !P.config.paused });
    else if (e.target.closest('#ptick')) { try { const r = await api('/api/v1/pilot/tick', {}); toast(`${r.observations} observation(s), ${r.applied || 0} appliquée(s).`, 'ok'); load() } catch (x) { toast(x.message, 'err') } }
    else { const u = e.target.closest('[data-undo]'); if (u) { try { await api(`/api/v1/pilot/decisions/${u.dataset.undo}/undo`, {}); toast('Décision annulée.', 'ok'); load() } catch (x) { toast(x.message, 'err') } } }
  });
  load(); let t = null; return { update(w) { if (['refresh'].includes(w)) { clearTimeout(t); t = setTimeout(load, 1200) } }, destroy() { clearTimeout(t) } };
}
