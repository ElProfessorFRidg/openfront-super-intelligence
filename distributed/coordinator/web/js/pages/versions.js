/* Versions du code : une carte par version (en essai, approuvée, révoquée). Aucune action sans confirmation :
   Approuver = glissière puis fiche de confirmation complète, Mettre en essai et Révoquer = confirmation qui nomme la conséquence.
   Les valeurs d'API restent « approved / canary / revoked » ; « canary » s'affiche « En essai ». Les mises à jour des EXE (OFSI-Updater) sont décrites dans distributed/exe/README.md. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, ago, copy, toast, paint, plural } from '../util.js';
import { empty } from './shared.js';
import { STATUS, STATUS_GLYPH, eventInfo } from '../labels.js';
import { confirmDialog, dialog, menu, slideConfirm } from '../ui.js';

const fmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const when = t => t ? fmt.format(new Date(t * 1000)).replace(',', '') : 'Inconnue';
const short = id => String(id).slice(0, 8);
const TEST = { succeeded: 'réussi', failed: 'échoué', running: 'en cours', leased: 'en cours', ready: 'en file', waiting: 'en file', cancelled: 'annulé' };
const FAM = { ok: '', err: 'w-fail', warn: 'w-warn', info: '', '': '' };

/* Fiche d'approbation (empreinte, date, essai, auto-test, conséquence) : la même depuis Versions et depuis l'Accueil (« À traiter »).
   `ctx` peut fournir tasks/vers déjà chargés ; sinon ils sont lus ici. Résout à vrai si la version a été approuvée. */
export async function approveVersionSheet(v, ctx = {}) {
  const tasks = ctx.tasks || await api('/api/v1/tasks?limit=500').catch(() => []), vers = ctx.vers || state.status?.versions || [];
  const control = async () => { try { await api(`/api/v1/versions/${v.id}/control`, { action: 'approve' }); toast('Version approuvée.', 'ok'); if (ctx.after) await ctx.after(); else window.dispatchEvent(new CustomEvent('ofsi:refresh')) } catch (x) { toast(x.message, 'err') } };
  const canaryNames = () => (state.status?.workers || []).filter(w => w.canary).map(w => w.name);
  const usage = id => tasks.filter(t => (t.resolved?.version || t.version) === id).length;
  const selftest = id => tasks.find(t => t.id === 'selftest_' + id);
  return new Promise(res => {
    const names = canaryNames(), st = selftest(v.id), cur = vers.filter(x => x.status === 'approved' && x.id !== v.id).sort((a, b) => b.created - a.created)[0], n = usage(v.id);
    const rows = [['Empreinte', h`<span class="mono">${short(v.id)}</span>`], ['Déposée', h`<span class="mono">${when(v.created)}</span>`],
      ['Bundle', h`<span class="mono">${String(v.bundle_sha || v.manifest?.bundle_sha256 || '').slice(0, 12) || 'Inconnue'}</span>`],
      ['Essai', names.length ? h`Sur ${names.join(', ')}` : 'Aucune machine en essai'], ['Auto-test', st ? (TEST[st.status] || st.status) : 'Aucun'],
      ...(n ? [['Tâches', String(n)]] : []), ...(cur ? [['Approuvée actuellement', h`<span class="mono">${short(cur.id)}</span>`]] : [])];
    const d = dialog({ title: 'Approuver ' + short(v.id), body: String(h`<dl class="facts mo-kv">${rows.map(([k, x]) => h`<dt>${k}</dt><dd>${x}</dd>`)}</dl><p class="mo-conseq">Toutes les machines pourront exécuter cette version à leur prochaine tâche, y compris celles qui ne reçoivent pas les versions en essai.</p>`),
      footer: `<button class="btn pri" data-yes>${icon('check').s}Approuver ${esc(short(v.id))}</button><button class="btn" data-no>Fermer</button>`, scrimClose: true });
    let done = false; const fin = async yes => { if (done) return; done = true; d.close(); if (yes) await control(); res(yes) };
    d.el.querySelector('[data-yes]').onclick = () => fin(true); d.el.querySelector('[data-no]').onclick = () => fin(false); d.onClose = () => { if (!done) { done = true; res(false) } };
  });
}
export function mount(root) {
  root.innerHTML = `<div class="mo-w"><div class="mo-stack"><table class="mo-tab" aria-label="Versions"><tbody id="vb"></tbody></table></div><section class="mo-zone admin-only" id="vz" hidden><h2 class="mo-sec">Zone dangereuse</h2><div class="card cr-list" id="vzl"></div></section>
  <h2 class="mo-sec">Agents des machines</h2><div class="card cr-list" id="va"></div>
  <h2 class="mo-sec">Historique</h2><div class="card" id="vh"></div>
  <h2 class="mo-sec">Déploiement des EXE</h2><div class="card" id="vfb"></div></div>`;
  const q = s => root.querySelector(s); let vers = [], tasks = [], evs = [], fleet = null, loaded = false;
  async function load() {
    try {
      [vers, tasks, evs] = await Promise.all([api('/api/v1/versions'), api('/api/v1/tasks?limit=500').catch(() => []), api('/api/v1/events?type=version_control&latest=1&limit=30').catch(() => [])]);
      const nv = await api('/api/v1/events?type=new_version&latest=1&limit=30').catch(() => []); evs = [...evs, ...nv].sort((a, b) => b.t - a.t).slice(0, 20);
      fleet = await api('/api/v1/x/fleet').catch(() => null); loaded = true;
    } catch (e) { q('#vb').innerHTML = `<tr><td class="err">${esc(e.message)}</td></tr>`; return }
    draw();
  }
  const canaryNames = () => (state.status?.workers || []).filter(w => w.canary).map(w => w.name);
  const usage = id => tasks.filter(t => (t.resolved?.version || t.version) === id).length;
  const selftest = id => tasks.find(t => t.id === 'selftest_' + id);

  function card(v) {
    const [word, fam] = STATUS[v.status] || [v.status, ''], g = STATUS_GLYPH[v.status] || 'pending', trial = v.status === 'canary';
    const names = canaryNames(), st = selftest(v.id), n = usage(v.id);
    const detail = v.status === 'approved' ? 'toutes les machines' : trial ? (names.length ? 'sur ' + names.join(', ') : 'aucune machine en essai') : 'plus utilisée par les machines';
    const proof = trial ? [st ? 'auto-test ' + (TEST[st.status] || STATUS[st.status]?.[0].toLowerCase() || st.status) : '', n ? plural(n, 'tâche') + ' sur cette version' : ''].filter(Boolean).join(' · ') : '';
    const pst = trial ? 'ac' : v.status === 'revoked' ? 'err' : '', slide = trial || v.status === 'revoked';
    const more = h`<button class="btn ic ghost mo-more" type="button" data-more="${v.id}" data-k="vm-${v.id}" aria-label="Actions pour ${short(v.id)}" aria-haspopup="menu">${icon('more')}</button>`;
    return h`<tr class="mo-vc" data-id="${v.id}"><td><article class="card mo-card">
      <div class="mo-head"><span class="mo-pst ${pst}">${glyph(trial ? 'pending' : g)}</span><div class="mo-ht"><div class="mo-tr"><b class="mono mo-title">${short(v.id)}</b><span class="mo-time mono">${when(v.created)}</span></div>
        <p class="mo-st"><span class="stw ${FAM[fam] || ''}">${glyph(trial ? 'pending' : g)}${trial ? 'À approuver' : word}</span><span>${detail}</span></p></div>${slide ? '' : more}</div>
      ${proof ? h`<p class="mo-cause">${proof}</p>` : ''}
      ${slide ? h`<div class="mo-acts"><span class="admin-only mo-slot" data-slide="${v.id}"></span>${more}</div>` : ''}
    </article></td></tr>`;
  }
  function draw() {
    const S = state.status; if (!S && !loaded) return;
    const cards = vers.length ? vers.map(card).join('') : `<tr><td>${empty('Aucune version déposée', 'box')}</td></tr>`;
    const changed = paint(q('#vb'), cards);
    if (changed) q('#vb').querySelectorAll('[data-slide]').forEach(slot => {
      const v = vers.find(x => x.id === slot.dataset.slide); if (!v) return;
      const s = slideConfirm({ label: v.status === 'revoked' ? 'Glisser pour réapprouver' : 'Glisser pour approuver', ariaLabel: 'Approuver ' + short(v.id), onConfirm: () => approveSheet(v) });
      slot.replaceWith(s); s.classList.add('admin-only');
    });
    const live = vers.filter(v => v.status !== 'revoked');
    q('#vz').hidden = !session.write || !live.length;
    paint(q('#vzl'), String(h`${live.map(v => h`<button class="cr-row dng" type="button" data-revoke="${v.id}" data-k="vr-${v.id}"><span class="cr-i">${icon('x')}</span><span>Révoquer <span class="mono">${short(v.id)}</span></span></button>`)}`));
    const ag = {}; for (const w of (S?.workers || [])) { const k = w.agent || 'inconnu'; (ag[k] = ag[k] || []).push(w) }
    paint(q('#va'), Object.keys(ag).length ? String(h`${Object.entries(ag).map(([k, ws]) => h`<div class="mo-line"><b class="mono">${k}</b><span class="sub">${ws.map(w => w.name).join(', ')}</span></div>`)}`) : String(empty('Aucune machine', 'server')));
    paint(q('#vh'), evs.length ? String(h`<div class="tl">${evs.map(e => { const [l, ic, f] = eventInfo(e); return h`<div class="e"><span class="ev-i ${f}">${icon(ic)}</span><div><div class="nm">${l}</div><div class="sub mono">${(e.data?.version || '').slice(0, 8)} ${e.data?.action || e.data?.status || ''}</div></div><span class="sub">${ago(e.t)}</span></div>` })}</div>`) : String(empty('Aucun changement enregistré', 'logs')));
    drawFleet();
  }
  function drawFleet() {
    const f = fleet, box = q('#vfb'); if (!f) { paint(box, String(empty('Télémétrie de déploiement indisponible', 'server'))); return }
    const dist = o => Object.entries(o || {}).map(([k, n]) => h`<span class="badge ${/^non /.test(k) ? '' : 'acc'}">${k} · ${n}</span>`).join('');
    const st = { ok: 'ok', rollback: 'retour arrière', erreur: 'erreur' };
    paint(box, String(h`<dl class="facts"><dt>Versions</dt><dd class="tags">${raw(dist(f.versions))}</dd><dt>Canaux</dt><dd class="tags">${raw(dist(f.channels))}</dd><dt>Modes</dt><dd class="tags">${raw(dist(f.modes))}</dd>
      <dt>Machines</dt><dd>${f.reported} sur ${f.n} rapportent leur déploiement${f.newest ? h` · dernière version <span class="mono">${f.newest}</span>` : ''}</dd></dl>
      <h3 class="mo-sub">Retours arrière et erreurs · ${f.window_days} j</h3>${f.rollbacks.length ? raw(f.rollbacks.map(r => String(h`<div class="mo-line"><span><b>${r.name}</b> <span class="badge ${r.status === 'erreur' ? 'err' : 'warn'}">${st[r.status] || r.status}</span> <span class="mono">${r.version || ''}</span></span><span class="sub">${r.why || ''} ${r.time || ''}</span></div>`)).join('')) : empty('Aucun retour arrière ni erreur', 'logs')}
      <h3 class="mo-sub">Machines en retard</h3>${f.behind.length ? raw(f.behind.map(m => String(h`<div class="mo-line"><span><b>${m.name}</b>${m.online ? '' : ' · hors ligne'}</span><span class="sub mono">${m.exe_version} &lt; ${f.newest}</span></div>`)).join('')) : empty('Aucune machine en retard', 'server')}`));
  }
  /* ----- actions : jamais sans confirmation ----- */
  async function control(v, action, ok) { try { await api(`/api/v1/versions/${v.id}/control`, { action }); toast(ok, 'ok'); await load() } catch (x) { toast(x.message, 'err') } }
  const approveSheet = v => approveVersionSheet(v, { tasks, vers, after: load });
  async function trial(v) { if (await confirmDialog({ title: 'Mettre ' + short(v.id) + ' en essai ?', text: 'Seules les machines qui reçoivent les versions en essai pourront encore l’exécuter.', ok: 'Mettre en essai' })) control(v, 'canary', 'Version mise en essai.') }
  async function revoke(v) { if (await confirmDialog({ title: 'Révoquer ' + short(v.id) + ' ?', text: 'Plus aucune machine n’exécutera cette version. Les tâches qui la demandent restent bloquées tant qu’une autre n’est pas choisie.', ok: 'Révoquer ' + short(v.id), danger: true })) control(v, 'revoke', 'Version révoquée.') }
  function details(v) {
    const c = v.manifest?.compat || {}, n = usage(v.id), eq = Object.entries(v.equiv || {});
    const d = dialog({ title: 'Version ' + short(v.id), body: String(h`<dl class="facts mo-kv"><dt>Identifiant</dt><dd class="mono">${v.id}</dd><dt>État</dt><dd>${(STATUS[v.status] || [v.status])[0]}</dd><dt>Déposée</dt><dd>${ago(v.created)}</dd>
      ${v.commit_sha ? h`<dt>Commit</dt><dd class="mono">${v.commit_sha.slice(0, 12)}</dd>` : ''}${v.bundle_sha ? h`<dt>Bundle</dt><dd class="mono">${v.bundle_sha.slice(0, 16)}</dd>` : ''}
      <dt>Tâches</dt><dd>${n}</dd><dt>Compatibilité</dt><dd class="mono">${Object.entries(c).map(([k, x]) => k + ' : ' + String(x).slice(0, 8)).join(' · ') || 'indisponible'}</dd>
      ${eq.length ? h`<dt>Équivalences</dt><dd class="mono">${eq.map(([k, x]) => k + ' : ' + x.map(y => String(y).slice(0, 8)).join(', ')).join(' · ')}</dd>` : ''}${v.manifest?.subject || v.notes ? h`<dt>Notes</dt><dd>${v.manifest?.subject || v.notes}</dd>` : ''}</dl>`),
      footer: `<button class="btn" data-cp>${icon('copy').s}Copier l’identifiant</button><button class="btn pri" data-x>Fermer</button>` });
    d.el.querySelector('[data-x]').onclick = d.close; d.el.querySelector('[data-cp]').onclick = () => copy(v.id, 'Identifiant copié.');
  }
  root.addEventListener('click', e => {
    const m = e.target.closest('[data-more]'), r = e.target.closest('[data-revoke]');
    if (r) { const v = vers.find(x => x.id === r.dataset.revoke); if (v) revoke(v); return }
    if (!m) return; const v = vers.find(x => x.id === m.dataset.more); if (!v) return;
    menu(m, [{ label: 'Détails', icon: 'info', run: () => details(v) },
      ...(session.write ? [v.status !== 'approved' && v.status !== 'canary' ? { label: 'Approuver', icon: 'check', run: () => approveSheet(v) } : null, v.status !== 'canary' ? { label: 'Mettre en essai', icon: 'branch', run: () => trial(v) } : null] : [])]);
  });
  load(); let t = null; return { update(w) { if (w === 'refresh') { clearTimeout(t); t = setTimeout(load, 900) } else if (w === 'status') draw() }, destroy() { clearTimeout(t) } };
}
