/* Operator controls for the distributed coordinator. */
const taskKinds = {ppo_train:'Entraînement PPO', eval:'Évaluation', paired_eval:'Comparaison appariée',
  selftest:'Auto-test moteur', synthetic:'Diagnostic worker', script:'Script du projet'};
const pcStates = {free:'Libre', busy:'Occupé', paused:'En pause', offline:'Hors ligne', stopping:'Arrêt demandé'};
const deviceNames = {cpu:'CPU uniquement', prefer:'GPU préféré, CPU possible', cuda:'GPU CUDA obligatoire'};
const terminalTasks = new Set(['failed','succeeded','cancelled']);
const activeTasks = new Set(['leased','running','suspending']);
let consoleData = null;
let fleetSnapshot = [];
const previousMarkup = new WeakMap();

function resetConsole() {
  consoleData = null;
  fleetSnapshot = [];
  delete document.body.dataset.write;
  if ($('operatorDialog').open) $('operatorDialog').close();
  if ($('dlg').open) $('dlg').close();
  $('dTok').value = '';
  $('operatorBody').replaceChildren();
  for (const id of ['workers','tasks','enr','rev','att','blk','exps','vers','dec','kp']) {
    previousMarkup.delete($(id));
    $(id).replaceChildren();
  }
  $('consoleNotice').hidden = true;
}

async function loadConsole() {
  const session = TOK;
  try {
    const data = await api('/api/v1/console');
    if (TOK !== session) return;
    consoleData = data;
    document.body.dataset.write = String(data.write);
    $('roleLabel').textContent = data.write ? 'Administration' : 'Lecture seule';
    $('login').hidden = true;
    $('app').hidden = false;
    refresh();
    pollEvents();
  } catch (error) {
    if (TOK === session) $('loginError').textContent = error.message;
  }
}

function notice(message, failure = false) {
  const output = $('consoleNotice');
  output.textContent = message;
  output.className = failure ? 'err' : 'ok';
  output.hidden = false;
}

function replaceStable(element, html) {
  if (previousMarkup.get(element) === html) return;
  const focused = document.activeElement;
  const action = element.contains(focused) ? focused.dataset.action : null;
  const id = action ? focused.dataset.id : null;
  element.innerHTML = html;
  previousMarkup.set(element,html);
  if (action) {
    const replacement = [...element.querySelectorAll('button[data-action]')]
      .find(button=>button.dataset.action===action && button.dataset.id===id);
    replacement?.focus({preventScroll:true});
  }
}

function actionButton(action, label, id, classes = '') {
  return `<button type="button" data-action="${esc(action)}" data-id="${esc(id)}" class="${classes}">${esc(label)}</button>`;
}

function autostartLabel(w) {
  const a = w.autostart || {}, wantTxt = w.autostart_want ? ` · <b>en attente : ${w.autostart_want === 'on' ? 'activation' : 'désactivation'}</b> (appliquée dès que le PC est en ligne)` : '';
  const m = {task:'activé · tous les utilisateurs, dès le démarrage de Windows', user:'activé · ce compte Windows seulement', none:'désactivé',
    unsupported:'non pris en charge ici ('+esc(a.detail||'')+')', error:'erreur : '+esc(a.detail||'inconnue')}[a.mode];
  return `Démarrage automatique : ${m || 'inconnu (agent trop ancien : mettez à jour le paquet worker)'}${wantTxt}`;
}

function renderWorkers(workers) {
  fleetSnapshot = workers;
  replaceStable($('workers'), workers.map(w => {
    const {hw, live, task} = w;
    const state = w.stopping ? 'stopping' : !w.online ? 'offline' : w.paused ? 'paused' : task ? 'busy' : 'free';
    const gpu = hw.gpus?.[0];
    return `<article class="pc-card">
      <header><h3>${esc(w.name)}</h3><span class="chip ${state === 'free' ? 'ok' : state === 'offline' ? 'mut' : 'warn'}">${pcStates[state]}</span></header>
      <p>${esc(hw.cpu_model || 'Processeur indisponible')} · ${esc(hw.cores ?? '—')} cœurs · ${esc(hw.ram_gb ?? '—')} Go RAM</p>
      <p class="mut">${gpu ? esc(gpu.name)+' · '+esc(gpu.vram_gb ?? '—')+' Go VRAM' : 'GPU indisponible'} · ${hw.cuda ? 'CUDA détecté' : 'sans CUDA'} · ${hw.engine ? 'moteur détecté' : 'moteur absent'}</p>
      <p class="mut">RAM libre ${esc(live.ram_avail_gb ?? '—')} Go · dernière activité il y a ${ago(w.last_seen)} · agent ${esc(w.agent || 'inconnu')}</p>
      <p class="mut">${autostartLabel(w)}</p>
      <p>${task ? actionButton('details',task.name || task.id,task.id,'task-name') : esc(w.idle_reason || 'Aucune tâche attribuée')}</p>
      <div class="row-actions">
        ${actionButton('create-on','Créer pour ce PC',w.id,'admin-only')}
        ${actionButton(w.paused?'pc-resume':'pc-pause',w.paused?'Reprendre':'Mettre en pause',w.id,'admin-only')}
        ${w.autostart && ['task','user','none','error'].includes(w.autostart.mode) ? (w.autostart.mode === 'task' || w.autostart.mode === 'user' ?
          actionButton('pc-as-off','Désactiver le démarrage auto',w.id,'admin-only') : actionButton('pc-as-on','Activer le démarrage auto',w.id,'admin-only')) : ''}
        ${w.autostart_want ? actionButton('pc-as-cancel','Annuler la demande',w.id,'admin-only') : ''}
        ${w.online && !w.stopping ? actionButton('pc-restart','Redémarrer le worker',w.id,'admin-only') : ''}
        ${w.online && !w.stopping ? actionButton('pc-stop','Arrêter le worker',w.id,'admin-only danger') : ''}
        ${actionButton('pc-limits','Limites',w.id,'admin-only')}
        ${actionButton('pc-revoke','Révoquer',w.id,'admin-only danger')}
      </div></article>`;
  }).join('') || '<p class="mut">Aucun PC enrôlé.</p>');
}

function targetLabel(policy, names) {
  if (!policy?.workers?.length) return policy?.best ? 'Meilleur PC libre' : 'Attribution automatique';
  return policy.workers.map(id => names.get(id) || id).join(' ou ');
}

function renderTasks(tasks, machines) {
  const names = new Map(machines.map(w => [w.id,w.name]));
  replaceStable($('tasks'), '<thead><tr><th>Tâche</th><th>État</th><th>Attribution</th><th>Progression</th><th>Actions</th></tr></thead><tbody>' +
    (tasks.map(t => {
      const step = t.progress?.update ?? t.progress?.step;
      const actions = terminalTasks.has(t.status) && t.status !== 'failed' ?
        actionButton('copy-task','Relancer une copie',t.id,'admin-only') :
        actionButton('placement',activeTasks.has(t.status) ? 'Déplacer…' : ['failed','held','suspended'].includes(t.status) ? 'Relancer sur…' : 'Attribuer…',t.id,'admin-only');
      return `<tr><td>${actionButton('details',t.name || t.id,t.id,'task-name')}<br>
        <span class="mut">${esc(taskKinds[t.kind] || t.kind)} · ${esc(t.experiment_id)}</span>
        ${t.description ? `<span class="task-goal mut">${esc(t.description)}</span>` : ''}</td>
        <td>${st(t.status)}${t.reason ? `<br><span class="mut">${esc(t.reason.slice(0,160))}</span>` : ''}</td>
        <td>${t.lease_worker ? esc(names.get(t.lease_worker) || t.lease_worker)+'<br>' : ''}
        <span class="mut">${esc(targetLabel(t.placement,names))}</span></td>
        <td>${esc(t.result?.summary ?? (step != null ? 'Étape '+step : 'Indisponible'))}</td>
        <td><div class="row-actions">${actions}${activeTasks.has(t.status) && t.status!=='suspending' ? actionButton('suspend','Suspendre',t.id,'admin-only') : ''}</div></td></tr>`;
    }).join('') || '<tr><td colspan="5" class="mut">Aucune tâche pour ce filtre.</td></tr>') + '</tbody>');
}

function openOperator(title, html) {
  $('operatorTitle').textContent = title;
  $('operatorBody').innerHTML = html;
  if (!$('operatorDialog').open) $('operatorDialog').showModal();
}

function duration(seconds) {
  if (seconds < 60) return `${seconds} s`;
  if (seconds < 3600) return `${Math.round(seconds/60)} min`;
  return `${(seconds/3600).toLocaleString('fr-FR',{maximumFractionDigits:1})} h`;
}

function pcOptions(element, rows, selected) {
  const suggested = rows.find(w => w.eligible && w.state === 'free' && (!selected.length || selected.includes(w.id)));
  element.replaceChildren();
  if (!rows.length) {
    element.textContent = 'Aucun PC enrôlé.';
    return;
  }
  for (const w of rows) {
    const label = document.createElement('label');
    label.className = 'worker-option';
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.name = 'target';
    check.value = w.id;
    check.checked = selected.includes(w.id);
    const summary = document.createElement('span');
    const name = document.createElement('strong');
    name.textContent = w.name + (suggested?.id === w.id ? ' · Suggéré' : '');
    const info = document.createElement('span');
    info.className = w.eligible ? 'mut' : 'err';
    const estimate = w.estimated_seconds == null ? '' : ` · ${duration(w.estimated_seconds)} (${w.rate_source === 'mesure' ? 'via débit mesuré' : 'estimation'})`;
    info.textContent = `${pcStates[w.state]} · ${w.cores} cœurs · ${w.ram_gb} Go RAM · ${w.cuda ? w.vram_gb+' Go VRAM' : 'sans CUDA'}${estimate} · ${w.eligible ? 'Compatible' : w.reason}`;
    summary.append(name, info);
    label.append(check, summary);
    element.append(label);
  }
}

function placementMarkup() {
  return `<fieldset><legend>Attribution aux PC</legend>
    <label>Stratégie <select name="strategy"><option value="best">Meilleur PC libre compatible</option><option value="auto">Premier PC compatible qui se présente</option></select></label>
    <p class="mut">Cochez un ou plusieurs PC pour réserver la tâche. Elle attend si les PC sélectionnés sont occupés, en pause ou hors ligne.</p>
    <div class="worker-options" data-candidates></div>
  </fieldset>`;
}

function readPlacement(form) {
  return {best:form.elements.strategy.value === 'best',workers:new FormData(form).getAll('target')};
}

function detailGrid(task) {
  const names = new Map(fleetSnapshot.map(w => [w.id,w.name]));
  const checkpoint = task.checkpoint_sha;
  const progress = task.progress?.update ?? task.progress?.step;
  return `<div class="operation-summary">${st(task.status)}<span class="chip">${esc(taskKinds[task.kind] || task.kind)}</span><span class="chip">Priorité ${esc(task.priority)}</span></div>
    <p>${esc(task.description || 'Objectif de la tâche indisponible.')}</p>
    <dl><dt>Expérience</dt><dd>${esc(task.experiment_id)}</dd><dt>Attribution</dt><dd>${esc(targetLabel(task.placement,names))}</dd>
    <dt>PC actuel</dt><dd>${esc(task.lease_worker ? names.get(task.lease_worker) || task.lease_worker : 'Aucun')}</dd>
    <dt>Version</dt><dd>${esc(task.resolved?.version || task.version || 'Indisponible')}</dd>
    <dt>Checkpoint remonté</dt><dd>${esc(checkpoint || 'Aucun')}</dd>
    <dt>Progression</dt><dd>${esc(progress == null ? 'Indisponible' : 'Étape '+progress)}</dd></dl>
    ${task.reason ? `<p class="warn">${esc(task.reason)}</p>` : ''}
    ${task.result?.summary ? `<p>${esc(task.result.summary)}</p>` : ''}
    <details open><summary>Paramètres et matériel requis</summary><pre>${esc(JSON.stringify({
      paramètres:task.params, profil:task.env, matériel:task.req, dépendances:task.deps, initialisation:task.init_from
    },null,2))}</pre></details>
    ${(task.events || []).some(e => e.data?.error) ? `<details><summary>Dernière erreur du worker</summary><pre>${esc(task.events.find(e=>e.data?.error).data.error)}</pre></details>` : ''}`;
}

async function taskDetails(id) {
  openOperator('Détails de la tâche','<p>Chargement…</p>');
  const t = await api('/api/v1/tasks/'+encodeURIComponent(id));
  if (!$('operatorDialog').open || !TOK) return;
  openOperator(t.name || t.id,detailGrid(t)+`<footer>
    ${actionButton('metrics','Voir les métriques',id)}
    ${terminalTasks.has(t.status) && t.status !== 'failed' ? actionButton('copy-task','Relancer une copie',id,'admin-only primary') : actionButton('placement',activeTasks.has(t.status)?'Déplacer…':'Attribuer ou relancer…',id,'admin-only primary')}
    ${!terminalTasks.has(t.status) ? actionButton('priority','Modifier la priorité',id,'admin-only') : ''}
    ${['leased','running','ready','waiting'].includes(t.status) ? actionButton('suspend','Suspendre',id,'admin-only') : ''}
    ${!terminalTasks.has(t.status) ? actionButton('cancel','Annuler la tâche',id,'admin-only danger') : ''}
  </footer>`);
}

async function placementDialog(id, copy) {
  openOperator(copy ? 'Relancer une copie' : 'Choisir les PC','<p>Chargement des machines…</p>');
  const base = '/api/v1/tasks/'+encodeURIComponent(id);
  const [t, data] = await Promise.all([api(base),api(base+'/placement?retry=1'+(copy?'&copy=1':''))]);
  if (!$('operatorDialog').open || !TOK) return;
  const moving = activeTasks.has(t.status) && !copy;
  const button = copy ? 'Créer la copie' : moving ? 'Déplacer avec reprise' : 'Mettre en file';
  openOperator(copy ? 'Relancer une copie' : moving ? 'Déplacer une tâche' : 'Attribuer une tâche',`
    <p><strong>${esc(t.name || t.id)}</strong></p>
    <p class="mut">${copy ? 'La copie repart avec les paramètres d’origine et obtient un nouvel identifiant.' :
      moving ? 'Le worker actuel recevra une demande d’arrêt de la tâche. La tâche repartira sur un PC autorisé depuis le dernier checkpoint remonté, s’il existe.' :
      'La tâche reste dans la file jusqu’à la prise en charge par un PC autorisé et compatible.'}</p>
    <form id="placeForm">${placementMarkup()}
      <p id="placementStatus" role="status"></p>
      <footer><button class="primary" type="submit">${button}</button></footer>
    </form>`);
  const form = $('placeForm');
  form.elements.strategy.value = data.placement.best !== false ? 'best' : 'auto';
  pcOptions(form.querySelector('[data-candidates]'),data.workers,data.placement.workers || []);
  form.onsubmit = async e => {
    e.preventDefault();
    const policy = readPlacement(form);
    if (policy.workers.length && !data.workers.some(w => policy.workers.includes(w.id) && w.eligible)) {
      $('placementStatus').textContent = 'Aucun des PC sélectionnés n’est compatible.';
      $('placementStatus').className = 'err';
      return;
    }
    await submitOperator(form,'placementStatus',async () => {
      if (copy) {
        const result = await api(base+'/copy',{placement:policy});
        return 'Copie mise en file · '+result.created.join(', ');
      }
      await api(base+'/control',{action:'placement',value:policy});
      return moving ? 'Déplacement demandé au worker.' : 'Attribution enregistrée.';
    });
  };
}

function selectOptions(options, current) {
  return options.map(([key,label])=>`<option value="${esc(key)}"${key===current?' selected':''}>${esc(label)}</option>`).join('');
}

function fieldMarkup(field, data) {
  const name = esc(field.key);
  let control;
  if (field.options) {
    control = `<select name="${name}">${selectOptions(Object.entries(field.options),field.default)}</select>`;
  } else if (field.type === 'model') {
    const options = field.baselines ? [['teacher','Professeur de référence'],['random','Agent aléatoire']] : [['','Choisir un modèle…']];
    options.push(...data.models.map(t => ['task:'+t.id,t.name+' · '+(statusNames[t.status]||t.status)]));
    options.push(...data.checkpoints.map(c => [c.sha,(c.name||'Checkpoint')+' · '+c.sha.slice(0,12)+(c.task_id?' · '+c.task_id:'')]));
    control = `<select name="${name}" required>${selectOptions(options,field.default)}</select>`;
  } else if (field.type === 'bots') {
    control = `<input name="${name}" type="text" value="${esc(field.default)}" maxlength="45" required>`;
  } else {
    control = `<input name="${name}" type="number" min="${field.min}" max="${field.max}" step="${field.step||1}" value="${field.default}" required>`;
  }
  return `<label>${esc(field.label)}${control}</label>`;
}

async function createDialog(workerId = '') {
  openOperator('Créer une tâche','<p>Chargement des scénarios…</p>');
  const data = await api('/api/v1/console');
  if (!$('operatorDialog').open || !TOK) return;
  consoleData = data;
  openOperator('Créer une tâche',`
    <form id="makeTask">
      <label class="full">Scénario <select name="preset">${selectOptions(Object.entries(data.presets).map(([k,v])=>[k,v.title]),'ppo')}</select></label>
      <p id="presetDescription" class="mut"></p>
      <div class="form-grid">
        <label>Nom de la tâche <input name="taskname" maxlength="120" required></label>
        <label>Expérience <select name="experiment"><option value="">Créer une expérience</option>${selectOptions(data.experiments.filter(x=>x.status==='active').map(x=>[x.id,x.title||x.id]))}</select></label>
      </div>
      <label class="full">Objectif ou hypothèse <textarea name="goal" maxlength="2000" placeholder="Ex. Comparer le checkpoint A au professeur sur les cartes de validation"></textarea></label>
      <fieldset><legend>Paramètres du scénario</legend><div id="presetFields" class="form-grid"></div>
        <p id="presetScope" class="mut" hidden></p>
        <div class="form-grid">
          <label>Calcul <select name="device"></select></label>
          <label id="obsLabel">Profil d’observation <select name="obs"><option value="v2">v2</option><option value="v3">v3</option></select></label>
          <label>Priorité <input type="number" name="priority" min="-20" max="50" value="0" required></label>
        </div>
        <details><summary>Exigences matérielles</summary><div class="form-grid">${data.requirements.map(f=>fieldMarkup(f,data)).join('')}</div></details>
      </fieldset>
      ${placementMarkup()}
      <label><input type="checkbox" name="held"> Créer en pause pour relire avant l’envoi</label>
      <p id="formStatus" role="status"></p>
      <footer><button type="button" id="checkFit">Vérifier les PC</button><button class="primary" type="submit">Mettre en file</button></footer>
    </form>`);
  const form = $('makeTask');
  const candidates = form.querySelector('[data-candidates]');
  let candidatesData = null;
  let checking = 0;

  function selectPreset() {
    const preset = data.presets[form.elements.preset.value];
    $('presetDescription').textContent = preset.description;
    form.elements.taskname.value = preset.title;
    $('presetFields').innerHTML = preset.fields.map(f=>fieldMarkup(f,data)).join('');
    form.elements.device.innerHTML = selectOptions(preset.devices.map(key=>[key,deviceNames[key]]));
    form.elements.obs.value = form.elements.preset.value === 'ppo' ? 'v3' : 'v2';
    $('obsLabel').hidden = !['ppo_train','eval','paired_eval'].includes(preset.kind);
    const evalScope = ['eval','paired_eval'].includes(preset.kind);
    $('presetScope').hidden = !evalScope;
    $('presetScope').textContent = 'Le nombre de parties dépend du lot de cartes, des difficultés et de la répétition choisie. Le résultat vaut pour ce protocole.';
    updateDevice();
  }
  function updateDevice() {
    const vram = form.elements.vram_gb;
    vram.disabled = form.elements.device.value !== 'cuda';
    if (vram.disabled) vram.value = '0';
  }
  function getBody() {
    const preset = form.elements.preset.value;
    const fd = new FormData(form);
    const fieldValue = f => {
      const value = String(fd.get(f.key) ?? form.elements[f.key]?.value ?? '');
      if (f.type === 'model' && value.startsWith('task:')) return {from_task:value.slice(5)};
      return f.type || f.options ? value : Number(value);
    };
    return {preset, name:fd.get('taskname'), goal:fd.get('goal'), experiment:fd.get('experiment'), device:fd.get('device'),
      obs:fd.get('obs'), priority:Number(fd.get('priority')), held:fd.has('held'), placement:readPlacement(form),
      params:Object.fromEntries(data.presets[preset].fields.map(f=>[f.key,fieldValue(f)])),
      req:Object.fromEntries(data.requirements.map(f=>[f.key,fieldValue(f)]))};
  }
  function initialOptions() {
    pcOptions(candidates,fleetSnapshot.map(w=>({id:w.id,name:w.name,eligible:false,
      state:w.stopping?'stopping':!w.online?'offline':w.paused?'paused':w.task?'busy':'free',
      reason:'Compatibilité à vérifier',cuda:w.hw.cuda, cores:w.hw.cores??'—',ram_gb:w.hw.ram_gb??'—',
      vram_gb:w.hw.gpus?.[0]?.vram_gb??'—'})),workerId?[workerId]:[]);
  }
  async function preview(explicit = false) {
    const body = getBody();
    const version = ++checking;
    const status = $('formStatus');
    if (!form.checkValidity()) {
      if (explicit) form.reportValidity();
      return;
    }
    status.className = 'mut';
    status.textContent = 'Vérification des PC…';
    try {
      const result = await api('/api/v1/console/preview',body);
      if (version !== checking || !form.isConnected) return;
      const selected = readPlacement(form).workers;
      candidatesData = result.workers;
      pcOptions(candidates,result.workers,selected);
      const pool = result.workers.filter(w=>!selected.length||selected.includes(w.id));
      const compatible = pool.filter(w=>w.eligible);
      const free = compatible.find(w=>w.state==='free');
      const detail = result.task.unit === 'games' ? ` · ${result.task.est_cost} exécutions de parties prévues` : '';
      status.textContent = (free ? 'PC libre suggéré : '+free.name : compatible.length ?
        'Un PC compatible devra se libérer ou se connecter.' : 'Aucun PC compatible dans cette sélection.') +
        ` · RAM requise ${result.task.req.ram_gb} Go` + detail;
      status.className = compatible.length ? 'mut' : 'warn';
    } catch (error) {
      if (version === checking && form.isConnected) { status.className = 'err'; status.textContent = error.message; }
    }
  }
  form.elements.preset.onchange = () => { selectPreset(); preview(); };
  form.elements.device.onchange = updateDevice;
  form.onchange = e => {
    if (e.target.name === 'preset') return;
    if (e.target.name !== 'taskname' && e.target.name !== 'goal') preview();
  };
  $('checkFit').onclick = () => preview(true);
  form.elements.held.onchange = () => { form.querySelector('button[type=submit]').textContent = form.elements.held.checked ? 'Créer en pause' : 'Mettre en file'; };
  form.onsubmit = async e => {
    e.preventDefault();
    const body = getBody();
    if (candidatesData && body.placement.workers.length &&
      !candidatesData.some(w=>body.placement.workers.includes(w.id)&&w.eligible)) {
      await preview(true);
      if (!candidatesData?.some(w=>body.placement.workers.includes(w.id)&&w.eligible)) return;
    }
    ++checking;
    await submitOperator(form,'formStatus',async () => {
      const result = await api('/api/v1/console/tasks',body);
      return result.created.length ? (body.held?'Tâche créée en pause · ':'Tâche mise en file · ')+result.created.join(', '):
        'Une tâche identique existe déjà dans cette expérience · '+result.duplicates.join(', ');
    });
  };
  selectPreset();
  initialOptions();
  preview();
}

async function submitOperator(form, statusId, callback) {
  const button = form.querySelector('button[type=submit]');
  const status = $(statusId);
  button.disabled = true;
  try {
    const message = await callback();
    if (!form.isConnected) return;
    $('operatorDialog').close();
    notice(message);
    await refresh();
  } catch (error) {
    if (status?.isConnected) {
      status.textContent = error.message;
      status.className = 'err';
    }
  } finally { button.disabled = false; }
}

function controlDialog(title, description, controls, action, buttonLabel, dangerous = false) {
  openOperator(title,`<p>${esc(description)}</p><form id="controlForm">${controls}
    <p id="controlStatus" role="status"></p><footer><button class="${dangerous?'danger':'primary'}" type="submit">${esc(buttonLabel)}</button>
    <button type="button" data-action="dismiss">Retour</button></footer></form>`);
  const form = $('controlForm');
  form.onsubmit = async e => {
    e.preventDefault();
    await submitOperator(form,'controlStatus',()=>action(new FormData(form)));
  };
}

async function consoleAction(action,id) {
  if (action === 'dismiss') { $('operatorDialog').close(); return; }
  if (action === 'details') return taskDetails(id);
  if (action === 'metrics') {
    $('operatorDialog').close();
    sel(id);
    $('metrics').scrollIntoView();
    return;
  }
  if (!consoleData?.write) return;
  if (action === 'create-on') return createDialog(id);
  if (action === 'placement' || action === 'copy-task') return placementDialog(id, action === 'copy-task');
  const worker = fleetSnapshot.find(w=>w.id===id);
  if (action.startsWith('pc-') && worker) {
    const base = '/api/v1/workers/'+encodeURIComponent(id)+'/control';
    const operations = {
      'pc-stop':['Arrêter le worker','Le worker s’arrête à sa prochaine connexion (au plus ~20 s). La tâche en cours est réintégrée à la file et reprend depuis un checkpoint. Un worker arrêté ne peut PAS être relancé à distance : il repartira au prochain démarrage de Windows si le démarrage automatique est actif, ou via START_WORKER.bat. Pour libérer le PC en pouvant le reprendre d’ici, utilisez plutôt « Mettre en pause ».','stop'],
      'pc-restart':['Redémarrer le worker','Le worker s’arrête proprement (tâche en cours remise en file avec son checkpoint) puis son lanceur le relance après ~30 s. Fonctionne si le worker a été lancé par START_WORKER.bat ou par le démarrage automatique.','restart'],
      'pc-as-on':['Activer le démarrage automatique','Le worker crée la tâche de démarrage sur le PC (tous les utilisateurs, avant toute ouverture de session) s’il tourne en administrateur ; sinon seulement pour son compte. La demande est durable : elle s’applique dès que le PC est en ligne.','autostart_on'],
      'pc-as-off':['Désactiver le démarrage automatique','Le worker supprime la tâche de démarrage ; il continue de tourner jusqu’à son arrêt. Il ne repartira pas au prochain démarrage de Windows. Réactivable ici tant qu’il est en ligne (ou relancé à la main).','autostart_off'],
      'pc-as-cancel':['Annuler la demande de démarrage automatique','La demande en attente est retirée ; rien ne change sur le PC.','autostart_cancel'],
      'pc-pause':['Mettre le PC en pause','Le PC ne prend plus de nouvelles tâches. Sa tâche en cours est remise en file après l’arrêt du calcul.','pause'],
      'pc-resume':['Reprendre sur ce PC','Le PC pourra reprendre les tâches compatibles dès que le worker est connecté.','resume'],
      'pc-revoke':['Révoquer le PC','L’accès du worker sera coupé. Ses tâches seront réintégrées à la file. Vous pourrez le réautoriser dans Administration.','revoke']
    };
    if (action === 'pc-limits') {
      const limits=worker.limits || {};
      controlDialog('Limites · '+worker.name,'Ces limites servent à vérifier si le PC est compatible avec une tâche.',`
        <div class="form-grid">
          <label>Cœurs maximum <input name="max_cores" type="number" min="1" max="256" value="${esc(limits.max_cores)}"></label>
          <label>RAM allouée (Go) <input name="max_ram_gb" type="number" min="1" max="2048" step="0.5" value="${esc(limits.max_ram_gb)}"></label>
          <label>Durée maximale estimée (h) <input name="max_task_hours" type="number" min="0.5" max="720" step="0.5" value="${esc(limits.max_task_hours)}"></label>
          <label><input name="use_gpu" type="checkbox" ${limits.use_gpu!==false?'checked':''}> Autoriser le GPU</label>
        </div>`,async form=>{
        const value={...limits,use_gpu:form.has('use_gpu')};
        for (const name of ['max_cores','max_ram_gb','max_task_hours']) {
          if (form.get(name)) value[name]=Number(form.get(name)); else delete value[name];
        }
        await api(base,{action:'limits',value});
        return 'Limites enregistrées pour '+worker.name+'.';
      },'Enregistrer');
    } else if (operations[action]) {
      const [title,explain,command] = operations[action];
      controlDialog(title+' · '+worker.name,explain,'',async ()=>{
        await api(base,{action:command});
        return 'Commande enregistrée pour '+worker.name+'.';
      },title,['stop','revoke'].includes(command));
    }
    return;
  }
  const controls = {priority:['Modifier la priorité','La priorité intervient dans le classement de la file.','Enregistrer'],
    suspend:['Suspendre la tâche','Le worker termine son interruption propre avant de libérer le PC. La tâche reste suspendue jusqu’à une relance.','Suspendre'],
    cancel:['Annuler la tâche','La tâche sort de la file. Les tâches qui en dépendent peuvent rester bloquées.','Annuler la tâche']};
  const operation = controls[action];
  if (operation) {
    const base = '/api/v1/tasks/'+encodeURIComponent(id);
    let inputs = '';
    if (action === 'priority') {
      const task = await api(base);
      inputs = `<label>Priorité <input name="priority" type="number" min="-50" max="1000" value="${esc(task.priority)}" required></label>`;
    }
    controlDialog(operation[0],operation[1],inputs,async form=>{
      await api(base+'/control',{action,value:action==='priority'?Number(form.get('priority')):null});
      return operation[2]+' · '+id;
    },operation[2],action==='cancel');
  }
}

function setupConsole() {
  $('operatorClose').onclick = () => $('operatorDialog').close();
  $('newTask').onclick = () => createDialog().catch(error => {
    $('operatorDialog').close(); notice(error.message,true);
  });
  document.addEventListener('click',e=>{
    const button = e.target.closest('button[data-action]');
    if (!button) return;
    consoleAction(button.dataset.action,button.dataset.id).catch(error=>{
      if ($('operatorDialog').open) $('operatorDialog').close();
      notice(error.message,true);
    });
  });
  window.addEventListener('unhandledrejection',event=>{
    if (!TOK) return;
    notice(event.reason?.message || 'Action indisponible.',true);
  });
}
