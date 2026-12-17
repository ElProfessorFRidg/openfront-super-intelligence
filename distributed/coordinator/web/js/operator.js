/* Operations d'administration : creer une tache (scenarios valides, verification des PC), attribuer/deplacer/copier, suspendre/annuler/priorite, controles de machine (pause, arret, limites, revocation).
   Memes endpoints et memes garde-fous que l'ancienne console ; aucune commande arbitraire. */
import { api, session, state } from './api.js';
import { h, raw, esc, toast, icon, $ } from './util.js';
import { dialog, confirmDialog } from './ui.js';
import { DEVICES, DEVICE_MODES, PC_STATES, ACTIVE, TERMINAL, STATUS, pcState } from './labels.js';
import { dur } from './util.js';

const opt = (pairs, cur) => pairs.map(([k, l]) => `<option value="${esc(k)}"${k === cur ? ' selected' : ''}>${esc(l)}</option>`).join('');
export const refreshAll = () => window.dispatchEvent(new CustomEvent('ofsi:refresh'));
async function run(form, statusEl, fn, dlg) {
  const btn = form.querySelector('button[type=submit]'); if (btn) btn.disabled = true;
  try { const msg = await fn(); dlg.close(); toast(msg, 'ok'); refreshAll() } catch (e) { statusEl.textContent = e.message; statusEl.className = 'err' } finally { if (btn) btn.disabled = false }
}
/* ---------- controle machine ---------- */
export async function workerControl(action, id) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return;
  const base = '/api/v1/workers/' + encodeURIComponent(id) + '/control';
  if (action === 'pc-limits') return limitsDialog(w, base);
  if (action === 'pc-rename') {
    const d = dialog({ title: 'Renommer · ' + w.name, body: `<form id="rn"><p class="mut">Nom affiché dans l’interface et les journaux. L’identifiant (${esc(w.id)}) et l’accès du PC ne changent pas.</p><label class="f" style="margin-top:10px">Nom<input name="name" maxlength="60" required autofocus value="${esc(w.name)}"></label><p id="rs" role="status"></p>
      <footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Renommer</button></footer></form>` });
    const f = d.el.querySelector('#rn'); f.querySelector('[data-x]').onclick = d.close;
    f.onsubmit = e => { e.preventDefault(); run(f, f.querySelector('#rs'), async () => { await api(base, { action: 'rename', value: f.elements.name.value }); refreshAll(); return 'Machine renommée.' }, d) }; return;
  }
  if (action === 'pc-canary-on' || action === 'pc-canary-off') {
    const on = action === 'pc-canary-on';
    if (!(await confirmDialog({ title: (on ? 'Activer' : 'Désactiver') + ' le mode canari · ' + w.name, text: on ? 'Ce PC pourra exécuter les versions du code encore en canari (non approuvées) et leur auto-test. À réserver à un PC de confiance.' : 'Ce PC n’exécutera plus que des versions approuvées.', ok: on ? 'Activer' : 'Désactiver' }))) return;
    try { await api(base, { action: 'canary', value: on }); toast('Mode canari ' + (on ? 'activé' : 'désactivé') + ' · ' + w.name, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } return;
  }
  const ops = {
    'pc-stop': ['Arrêter le worker', 'Le worker s’arrête à sa prochaine connexion (au plus ~20 s). Sa tâche est remise en file et reprend depuis un checkpoint. Un worker arrêté ne peut PAS être relancé à distance : il repartira au prochain démarrage de Windows si le démarrage automatique est actif, ou via START_WORKER.bat. Pour libérer le PC en pouvant le reprendre d’ici, utilisez plutôt « Mettre en pause ».', 'stop', true],
    'pc-restart': ['Redémarrer le worker', 'Le worker s’arrête proprement (tâche en cours remise en file avec son checkpoint) puis son lanceur le relance après ~30 s. Fonctionne si le worker a été lancé par START_WORKER.bat, par le démarrage automatique ou par le service.', 'restart', false],
    'pc-as-on': ['Activer le démarrage automatique', 'Le worker crée la tâche de démarrage sur le PC (tous les utilisateurs, avant toute ouverture de session) s’il tourne en administrateur ; sinon seulement pour son compte. La demande est durable : elle s’applique dès que le PC est en ligne.', 'autostart_on', false],
    'pc-as-off': ['Désactiver le démarrage automatique', 'Le worker supprime la tâche de démarrage ; il continue de tourner jusqu’à son arrêt et ne repartira pas au prochain démarrage de Windows. Réactivable ici tant qu’il est en ligne.', 'autostart_off', false],
    'pc-as-cancel': ['Annuler la demande de démarrage automatique', 'La demande en attente est retirée ; rien ne change sur le PC.', 'autostart_cancel', false],
    'pc-pause': ['Mettre ce PC en pause', 'Le PC ne prend plus de nouvelle tâche ; sa tâche en cours est remise en file après l’arrêt propre du calcul.', 'pause', false],
    'pc-resume': ['Reprendre sur ce PC', 'Le PC reprendra les tâches compatibles dès que le worker est connecté.', 'resume', false],
    'pc-revoke': ['Révoquer ce PC', 'L’accès du worker est coupé et ses tâches sont remises en file. Vous pourrez le réautoriser dans Administration.', 'revoke', true],
  };
  const [title, text, cmd, danger] = ops[action];
  if (!(await confirmDialog({ title: title + ' · ' + w.name, text, ok: title, danger }))) return;
  try { await api(base, { action: cmd }); toast('Commande enregistrée pour ' + w.name + '.', 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') }
}
function limitsDialog(w, base) {
  const l = w.limits || {};
  const d = dialog({ title: 'Limites · ' + w.name, body: `<form id="lim"><p class="mut">Ces limites servent à vérifier si ce PC est compatible avec une tâche. Elles s’ajoutent à celles du propriétaire du PC, qui restent prioritaires.</p>
    <div class="ff" style="margin-top:12px"><label class="f">Cœurs maximum<input name="max_cores" type="number" min="1" max="256" value="${esc(l.max_cores ?? '')}"></label><label class="f">RAM allouée (Go)<input name="max_ram_gb" type="number" min="1" max="2048" step="0.5" value="${esc(l.max_ram_gb ?? '')}"></label>
    <label class="f">Durée maximale estimée (h)<input name="max_task_hours" type="number" min="0.5" max="720" step="0.5" value="${esc(l.max_task_hours ?? '')}"></label><label class="f" style="align-content:end"><span><input name="use_gpu" type="checkbox" ${l.use_gpu !== false ? 'checked' : ''}> Autoriser le GPU</span></label></div>
    <p id="ls" role="status" style="margin-top:10px"></p><footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Enregistrer</button></footer></form>` });
  const f = d.el.querySelector('#lim'); f.querySelector('[data-x]').onclick = d.close;
  f.onsubmit = e => { e.preventDefault(); run(f, f.querySelector('#ls'), async () => { const fd = new FormData(f), v = { ...l, use_gpu: fd.has('use_gpu') }; for (const n of ['max_cores', 'max_ram_gb', 'max_task_hours']) { if (fd.get(n)) v[n] = Number(fd.get(n)); else delete v[n] } await api(base, { action: 'limits', value: v }); return 'Limites enregistrées pour ' + w.name + '.' }, d) };
}
/* ---------- controle tache ---------- */
export async function taskControl(action, id) {
  const base = '/api/v1/tasks/' + encodeURIComponent(id);
  if (action === 'priority') {
    const t = await api(base);
    const d = dialog({ title: 'Modifier la priorité', body: `<form id="pr"><p class="mut">La priorité intervient dans le classement de la file.</p><label class="f" style="margin-top:10px">Priorité<input name="priority" type="number" min="-50" max="1000" value="${esc(t.priority)}" required autofocus></label><p id="ps" role="status"></p>
      <footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Enregistrer</button></footer></form>` });
    const f = d.el.querySelector('#pr'); f.querySelector('[data-x]').onclick = d.close; f.onsubmit = e => { e.preventDefault(); run(f, f.querySelector('#ps'), async () => { await api(base + '/control', { action: 'priority', value: Number(f.priority.value) }); return 'Priorité enregistrée · ' + id }, d) }; return;
  }
  if (action === 'version') {
    const t = await api(base), vers = (state.status?.versions || []).filter(v => ['approved', 'canary'].includes(v.status));
    const d = dialog({ title: 'Version du code · ' + (t.name || id), body: `<form id="vf"><p class="mut">À utiliser après un correctif : la tâche (non en cours d’exécution) utilisera cette version au prochain démarrage. « Dernière approuvée » suit automatiquement les nouvelles versions compatibles.</p>
      <label class="f" style="margin-top:10px">Version<select name="v"><option value="latest">Dernière approuvée (automatique)</option>${vers.map(v => `<option value="${esc(v.id)}" ${v.id === t.version ? 'selected' : ''}>${esc(v.id.slice(0, 12))} · ${v.status === 'canary' ? 'canari' : 'approuvée'} · ${esc((v.notes || '').slice(0, 60))}</option>`).join('')}</select></label>
      <p class="sub">Actuelle : ${esc(t.version || '—')}${t.resolved?.version ? ' (résolue : ' + esc(t.resolved.version) + ')' : ''}</p><p id="vs" role="status"></p>
      <footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Enregistrer</button></footer></form>` });
    const f = d.el.querySelector('#vf'); f.querySelector('[data-x]').onclick = d.close;
    f.onsubmit = e => { e.preventDefault(); run(f, f.querySelector('#vs'), async () => { await api(base + '/control', { action: 'version', value: f.elements.v.value, why: 'depuis l’interface' }); refreshAll(); return 'Version enregistrée · ' + id }, d) }; return;
  }
  const ops = { suspend: ['Suspendre la tâche', 'Le worker termine son interruption propre avant de libérer le PC. La tâche reste suspendue jusqu’à une relance.', 'Suspendre', false], cancel: ['Annuler la tâche', 'La tâche sort de la file. Les tâches qui en dépendent peuvent rester bloquées.', 'Annuler la tâche', true] };
  const [title, text, ok, danger] = ops[action];
  if (!(await confirmDialog({ title, text, ok, danger }))) return;
  try { await api(base + '/control', { action, value: null }); toast(ok + ' · ' + id, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') }
}
/* ---------- attribution ---------- */
function pcOptions(el, rows, selected) {
  const suggested = rows.find(w => w.eligible && w.state === 'free' && (!selected.length || selected.includes(w.id)));
  if (!rows.length) { el.innerHTML = '<p class="mut">Aucun PC enrôlé.</p>'; return }
  el.innerHTML = rows.map(w => {
    const est = w.estimated_seconds == null ? '' : ` · ${dur(w.estimated_seconds)} (${w.rate_source === 'mesure' ? 'débit mesuré' : 'estimation'})`;
    return `<label class="card" style="display:flex;gap:10px;padding:10px 12px;cursor:pointer"><input type="checkbox" name="target" value="${esc(w.id)}" ${selected.includes(w.id) ? 'checked' : ''}><span><b>${esc(w.name)}${suggested?.id === w.id ? ' · <span class="ok">suggéré</span>' : ''}</b><br><span class="${w.eligible ? 'mut' : 'err'} sub">${esc(PC_STATES[w.state])} · ${esc(w.cores)} cœurs · ${esc(w.ram_gb)} Go RAM · ${w.cuda ? esc(w.vram_gb) + ' Go VRAM' : 'sans CUDA'}${esc(est)} · ${w.eligible ? 'compatible' : esc(w.reason)}</span></span></label>`;
  }).join('');
}
const placementBlock = () => `<fieldset style="border:1px solid var(--line);border-radius:10px;padding:12px;display:grid;gap:10px;margin:0"><legend class="mut" style="padding:0 6px">Attribution aux PC</legend>
  <label class="f">Stratégie<select name="strategy"><option value="best">Meilleur PC libre compatible</option><option value="auto">Premier PC compatible qui se présente</option></select></label>
  <p class="sub">Cochez un ou plusieurs PC pour réserver la tâche. Elle attend si ces PC sont occupés, en pause ou hors ligne.</p><div data-cand style="display:grid;gap:8px"></div></fieldset>`;
const readPlacement = f => ({ best: f.elements.strategy.value === 'best', workers: new FormData(f).getAll('target') });
export async function placementDialog(id, copy) {
  const base = '/api/v1/tasks/' + encodeURIComponent(id);
  const [t, data] = await Promise.all([api(base), api(base + '/placement?retry=1' + (copy ? '&copy=1' : ''))]);
  const moving = ACTIVE.has(t.status) && !copy, button = copy ? 'Créer la copie' : moving ? 'Déplacer avec reprise' : 'Mettre en file';
  const d = dialog({ title: copy ? 'Relancer une copie' : moving ? 'Déplacer une tâche' : 'Attribuer une tâche', body: `<form id="pl" style="display:grid;gap:14px"><p><b>${esc(t.name || t.id)}</b></p><p class="mut">${copy ? 'La copie repart avec les paramètres d’origine et obtient un nouvel identifiant.' : moving ? 'Le worker actuel reçoit une demande d’arrêt. La tâche repart sur un PC autorisé depuis le dernier checkpoint remonté, s’il existe.' : 'La tâche reste dans la file jusqu’à la prise en charge par un PC autorisé et compatible.'}</p>${placementBlock()}<p id="pls" role="status"></p>
    <footer style="display:flex;justify-content:flex-end;gap:8px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">${button}</button></footer></form>` });
  const f = d.el.querySelector('#pl'); f.querySelector('[data-x]').onclick = d.close; f.elements.strategy.value = data.placement.best !== false ? 'best' : 'auto'; pcOptions(f.querySelector('[data-cand]'), data.workers, data.placement.workers || []);
  f.onsubmit = e => {
    e.preventDefault(); const pol = readPlacement(f);
    if (pol.workers.length && !data.workers.some(w => pol.workers.includes(w.id) && w.eligible)) { const s = f.querySelector('#pls'); s.textContent = 'Aucun des PC sélectionnés n’est compatible.'; s.className = 'err'; return }
    run(f, f.querySelector('#pls'), async () => { if (copy) { const r = await api(base + '/copy', { placement: pol }); return 'Copie mise en file · ' + r.created.join(', ') } await api(base + '/control', { action: 'placement', value: pol }); return moving ? 'Déplacement demandé au worker.' : 'Attribution enregistrée.' }, d);
  };
}
/* ---------- creation ---------- */
function field(f, data) {
  const n = esc(f.key); let c;
  if (f.options) c = `<select name="${n}">${opt(Object.entries(f.options), f.default)}</select>`;
  else if (f.type === 'model') {
    const o = f.baselines ? [['teacher', 'Professeur de référence'], ['random', 'Agent aléatoire']] : [['', 'Choisir un modèle…']];
    o.push(...data.models.map(t => ['task:' + t.id, t.name + ' · ' + ((STATUS[t.status] || [t.status])[0])]), ...data.checkpoints.map(c => [c.sha, (c.name || 'Checkpoint') + ' · ' + c.sha.slice(0, 12) + (c.task_id ? ' · ' + c.task_id : '')]));
    c = `<select name="${n}" required>${opt(o, f.default)}</select>`;
  } else if (f.type === 'bots') c = `<input name="${n}" type="text" value="${esc(f.default)}" maxlength="45" required>`;
  else c = `<input name="${n}" type="number" min="${f.min}" max="${f.max}" step="${f.step || 1}" value="${f.default}" required>`;
  return `<label class="f">${esc(f.label)}${c}</label>`;
}
export async function createTask(workerId = '', opts = {}) {
  const data = await api('/api/v1/console'); state.console = data;
  const d = dialog({ title: 'Créer une tâche', wide: true, body: `<form id="mk" style="display:grid;gap:14px">
    <label class="f">Scénario<select name="preset">${opt(Object.entries(data.presets).map(([k, v]) => [k, v.title]), 'ppo')}</select></label><p id="pd" class="mut"></p>
    <div class="ff"><label class="f">Nom de la tâche<input name="taskname" maxlength="120" required></label><label class="f">Expérience<select name="experiment"><option value="">Créer une expérience</option>${opt(data.experiments.filter(x => x.status === 'active').map(x => [x.id, x.title || x.id]))}</select></label></div>
    <label class="f">Objectif ou hypothèse<textarea name="goal" maxlength="2000" placeholder="Ex. Comparer le checkpoint A au professeur sur les cartes de validation"></textarea></label>
    <fieldset style="border:1px solid var(--line);border-radius:10px;padding:12px;display:grid;gap:12px;margin:0"><legend class="mut" style="padding:0 6px">Paramètres du scénario</legend><div id="pf" class="ff"></div><p id="ps" class="mut" hidden></p>
      <div class="ff"><label class="f">Calcul<select name="device"></select></label><label class="f">Mode de calcul<select name="device_mode"><option value="">Par défaut (selon « Calcul »)</option>${Object.entries(DEVICE_MODES).map(([k, l]) => `<option value="${k}">${l}</option>`).join('')}</select></label><label class="f" id="ol">Profil d’observation<select name="obs"><option value="v2">v2</option><option value="v3">v3</option></select></label><label class="f">Priorité<input type="number" name="priority" min="-20" max="50" value="0" required></label></div>
      <details><summary class="mut" style="cursor:pointer">Exigences matérielles</summary><div class="ff" style="margin-top:10px">${data.requirements.map(f => field(f, data)).join('')}</div></details></fieldset>
    ${placementBlock()}<label><input type="checkbox" name="held"> Créer en pause pour relire avant l’envoi</label><p id="fs" role="status"></p>
    <footer style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap"><button class="btn" type="button" id="chk">Vérifier les PC</button><button class="btn pri" type="submit">Mettre en file</button></footer></form>` });
  const f = d.el.querySelector('#mk'), cand = f.querySelector('[data-cand]'); let last = null, seq = 0;
  const $q = s => f.querySelector(s);
  function pick() {
    const p = data.presets[f.elements.preset.value]; $q('#pd').textContent = p.description; f.elements.taskname.value = p.title; $q('#pf').innerHTML = p.fields.map(x => field(x, data)).join('');
    f.elements.device.innerHTML = opt(p.devices.map(k => [k, DEVICES[k]])); f.elements.obs.value = f.elements.preset.value === 'ppo' ? 'v3' : 'v2'; $q('#ol').hidden = !['ppo_train', 'eval', 'paired_eval'].includes(p.kind);
    const ev = ['eval', 'paired_eval'].includes(p.kind); $q('#ps').hidden = !ev; $q('#ps').textContent = 'Le nombre de parties dépend du lot de cartes, des difficultés et de la répétition choisie. Le résultat vaut pour ce protocole.'; dev();
  }
  function dev() { const v = f.elements.vram_gb; if (!v) return; v.disabled = f.elements.device.value !== 'cuda'; if (v.disabled) v.value = '0' }
  function body() {
    const preset = f.elements.preset.value, fd = new FormData(f);
    const val = x => { const v = String(fd.get(x.key) ?? f.elements[x.key]?.value ?? ''); if (x.type === 'model' && v.startsWith('task:')) return { from_task: v.slice(5) }; return x.type || x.options ? v : Number(v) };
    return { preset, name: fd.get('taskname'), goal: fd.get('goal'), experiment: fd.get('experiment'), device: fd.get('device'), ...(fd.get('device_mode') ? { device_mode: fd.get('device_mode') } : {}), obs: fd.get('obs'), priority: Number(fd.get('priority')), held: fd.has('held'), placement: readPlacement(f),
      params: Object.fromEntries(data.presets[preset].fields.map(x => [x.key, val(x)])), req: Object.fromEntries(data.requirements.map(x => [x.key, val(x)])) };
  }
  function initial() { pcOptions(cand, (state.status?.workers || []).map(w => ({ id: w.id, name: w.name, eligible: false, state: pcState(w), reason: 'compatibilité à vérifier', cuda: w.hw?.cuda, cores: w.hw?.cores ?? '—', ram_gb: w.hw?.ram_gb ?? '—', vram_gb: w.hw?.gpus?.[0]?.vram_gb ?? '—' })), workerId ? [workerId] : []) }
  async function preview(explicit) {
    const b = body(), v = ++seq, s = $q('#fs'); if (!f.checkValidity()) { if (explicit) f.reportValidity(); return }
    s.className = 'mut'; s.textContent = 'Vérification des PC…';
    try {
      const r = await api('/api/v1/console/preview', b); if (v !== seq || !f.isConnected) return;
      const sel = readPlacement(f).workers; last = r.workers; pcOptions(cand, r.workers, sel);
      const pool = r.workers.filter(w => !sel.length || sel.includes(w.id)), ok = pool.filter(w => w.eligible), free = ok.find(w => w.state === 'free');
      s.textContent = (free ? 'PC libre suggéré : ' + free.name : ok.length ? 'Un PC compatible devra se libérer ou se connecter.' : 'Aucun PC compatible dans cette sélection.') + ` · RAM requise ${r.task.req.ram_gb} Go` + (r.task.unit === 'games' ? ` · ${r.task.est_cost} exécutions de parties prévues` : ''); s.className = ok.length ? 'mut' : 'warn';
    } catch (e) { if (v === seq && f.isConnected) { s.className = 'err'; s.textContent = e.message } }
  }
  f.elements.preset.onchange = () => { pick(); preview() }; f.elements.device.onchange = dev;
  f.onchange = e => { if (e.target.name === 'preset') return; if (!['taskname', 'goal'].includes(e.target.name)) preview() };
  $q('#chk').onclick = () => preview(true); f.elements.held.onchange = () => { $q('button[type=submit]').textContent = f.elements.held.checked ? 'Créer en pause' : 'Mettre en file' };
  f.onsubmit = async e => {
    e.preventDefault(); const b = body();
    if (last && b.placement.workers.length && !last.some(w => b.placement.workers.includes(w.id) && w.eligible)) { await preview(true); if (!last?.some(w => b.placement.workers.includes(w.id) && w.eligible)) return }
    ++seq; run(f, $q('#fs'), async () => { const r = await api('/api/v1/console/tasks', b); return r.created.length ? (b.held ? 'Tâche créée en pause · ' : 'Tâche mise en file · ') + r.created.join(', ') : 'Une tâche identique existe déjà dans cette expérience · ' + r.duplicates.join(', ') }, d);
  };
  if (opts.preset && data.presets[opts.preset]) { f.elements.preset.value = opts.preset; pick(); if (opts.agent && f.elements.agent) f.elements.agent.value = opts.agent; if (opts.name) f.elements.taskname.value = opts.name } else pick();
  initial(); preview();
}
/* ---------- enrolement ---------- */
export async function addMachine() {
  const d = dialog({ title: 'Ajouter un ordinateur', body: `<form id="en" style="display:grid;gap:12px"><p class="mut">Donnez un nom au jeton pour retrouver cet ordinateur dans la liste. Le jeton n’expire pas et sert pour autant de machines que vous voulez ; il se révoque dans Administration.</p>
    <label class="f">Nom du jeton<input name="label" maxlength="80" placeholder="PC du salon…" required autofocus></label><p id="es" role="status"></p><footer style="display:flex;justify-content:flex-end;gap:8px"><button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Créer le jeton</button></footer></form>` });
  const f = d.el.querySelector('#en'); f.querySelector('[data-x]').onclick = d.close;
  f.onsubmit = async e => { e.preventDefault(); try { const r = await api('/api/v1/enroll-tokens', { label: f.label.value }); d.close(); showEnroll(r.enroll_token); refreshAll() } catch (x) { f.querySelector('#es').textContent = x.message; f.querySelector('#es').className = 'err' } };
}
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0 } return s => { let c = 0xFFFFFFFF; for (let i = 0; i < s.length; i++) c = t[(c ^ s.charCodeAt(i)) & 0xFF] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0 } })();
/* Code de connexion : meme algorithme que distributed/common/connect_code.py (teste) : OFSI1-<base64url(JSON compact)>-<crc32> */
export function connectCode(url, token, key = '', releases = '') {
  const d = { u: url.replace(/\/+$/, ''), t: token }; if (key) d.k = key; if (releases) d.r = releases.replace(/\/+$/, '');
  const body = btoa(JSON.stringify(d).replace(/[\u0080-\uffff]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  return 'OFSI1-' + body + '-' + CRC(body).toString(16).padStart(8, '0');
}
export function showEnroll(token) {
  const c = state.console || {}, url = c.public_url || location.origin, code = connectCode(url, token, c.signing_pubkey || '', c.releases_url || '');
  const d = dialog({ title: 'Brancher un ordinateur', body: `<p class="mut">Sur le PC à ajouter, lancez <b>OFSI-Setup</b> (ou OFSI-Lite) et collez ce <b>code de connexion</b> : il contient l’adresse du serveur, le jeton et la clé de signature. L’assistant fait le reste (réglages recommandés, démarrage automatique), le PC apparaît ici sous son nom.</p>
    <label class="f">Code de connexion<textarea readonly id="ec" rows="3" style="font-family:var(--mono);font-size:12px;word-break:break-all" onfocus="this.select()">${esc(code)}</textarea></label>
    <p class="sub">Encore plus simple : renommez l’EXE téléchargé en <span class="mono">OFSI-Setup_${esc(code.slice(0, 12))}….exe</span> (nom complet copié par le bouton ci-dessous) ou posez un fichier <span class="mono">ofsi-code.txt</span> contenant ce code à côté de l’EXE : aucune saisie.</p>
    <p class="sub">Ce code contient le jeton d’enrôlement : transmettez-le comme un mot de passe. Il se révoque dans Administration › Jetons.</p>
    <details><summary class="mut" style="cursor:pointer">Valeurs séparées / ligne de commande</summary><label class="f">Adresse du coordinateur<input readonly value="${esc(url)}" onfocus="this.select()"></label><label class="f">Jeton d’enrôlement<input readonly value="${esc(token)}" onfocus="this.select()"></label><pre class="json" style="margin-top:8px">OFSI-Setup setup --code ${esc(code)} --yes
OFSI-Worker start</pre></details>`, footer: `<button class="btn" id="cn">Copier le nom d’EXE</button><button class="btn pri" id="cc">Copier le code</button>` });
  import('./util.js').then(u => { d.el.querySelector('#cc').onclick = () => u.copy(code, 'Code copié.'); d.el.querySelector('#cn').onclick = () => u.copy('OFSI-Setup_' + code + '.exe', 'Nom d’EXE copié.') });
}
