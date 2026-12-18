/* Détails (feuille iPhone / volet PC) et calques : feuilles, formulaires, confirmations. */
(function (NC) {
'use strict';
const { I, G, S, MACH, WORD, GLYPH, esc } = NC;
const TABS_T = [['resume', 'Résumé'], ['metriques', 'Métriques'], ['journal', 'Journal'], ['config', 'Configuration']];
const TABS_M = [['resume', 'Résumé'], ['perf', 'Performances'], ['journal', 'Journal'], ['maj', 'Mises à jour']];
const mono = (v) => `<span class="mono">${v}</span>`;
const expLink = () => `<div class="card qrow" data-a="open" data-id="x:it5">${NC.pastille('pilot', 'p-neutral').replace(NC.G('pilot'), NC.I('pilot'))}<button class="mr-t" data-a="open" data-id="x:it5"><b>Expérience it5</b><span>5 tâches liées</span></button>${I('chev', 'chev')}</div>`;
const zone = (rows) => `<section class="zone"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list">${rows.map(([k, id, l, ic]) => `<button class="cr-row" data-a="layer" data-k="${k}" data-id="${id}" data-w="1"><span class="cr-i">${I(ic)}</span><span>${l}</span></button>`).join('')}</div></section>`;
const stateCard = (g, cls, word, meta, extra = '') => `<div class="card fail"><div class="fail-h">${NC.pastille(g, cls + ' big')}<span class="fail-w">${word}</span><span class="fail-m mono">${meta}</span></div>${extra}</div>`;
const evalBody = (e) => `<div class="card ev" style="cursor:default"><span class="ev-h"><b>Taux de victoire</b><span class="k">${e.when} · ${e.machine}</span></span>
  <span class="ev-big"><strong>${e.pct} %</strong><span class="k">${e.k}/${e.n} victoires · ${e.ci[0]} à ${e.ci[1]} %</span></span>
  ${e.diff ? `<span class="bars">${e.diff.map(([l, v]) => `<span class="bar-r"><span>${l}</span><i style="--v:${v / 16}"></i><b class="mono">${v}/16</b></span>`).join('')}</span>` : ''}</div>`;
const duelBody = () => `<div class="card ev" style="cursor:default"><span class="duel-v">Professeur meilleur</span><span class="k">60 paires · McNemar p &lt; 0,001</span>
  <span class="duel-n"><span><span class="k">Professeur gagne</span><b>52</b></span><span><span class="k">Aléatoire gagne</span><b>17</b></span></span></div>
  ${NC.kv([['Professeur seul gagnant', mono(38)], ['Aléatoire seul gagnant', mono(3)], ['Paires', mono(60)]])}`;

NC.detail = (id) => {
  /* ---- Éval it5 carte Monde ---- */
  if (id === 'eval') {
    const st = S.evalState;
    return { kick: 'Évaluation · cloud-ovh-1', title: 'Éval it5 carte Monde', tabs: TABS_T, fav: 'eval',
      body: (t) => {
        if (t === 'metriques') return NC.empty('Aucune partie jouée sur les 3 tentatives', 'queue');
        if (t === 'journal') return NC.logs([...(st === 'queued' ? ['18:10 Relancée' + (S.evalOn ? ' sur ' + S.evalOn : '') + ', en file'] : []), '17:40 Échouée sur cloud-ovh-1 : moteur introuvable']);
        if (t === 'config') return NC.kv([['Type', 'Évaluation'], ['Carte', 'Monde'], ['Machine', 'cloud-ovh-1'], ['Tentatives', mono('3 au plus')], NC.codeVer('eval')]) + NC.copyCfg();
        const top = st === 'failed'
          ? stateCard('failed', 'p-fail', 'Échouée', '17:40<br>il y a 30 min', `<p class="cause cause-fail">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
              ${S.retryErr ? `<p class="err" role="alert">${G('failed')}<span>Relance refusée : le serveur ne répond pas</span></p>` : ''}
              <div class="tries" aria-label="3 tentatives sur 3, toutes échouées"><i></i><i></i><i></i><span class="mono">3 tentatives sur 3</span></div>`)
          : stateCard(st === 'queued' ? 'queue' : 'done', 'p-neutral', st === 'queued' ? 'En file' : 'Classée', '18:10', `<p class="cause">${st === 'queued' ? (S.evalOn ? 'Partira sur ' + S.evalOn + ' · ' : '') + 'attend le moteur réparé' : 'Retirée des éléments à traiter'}</p>`);
        return `${top}<div class="card qrow">${NC.pastille('queue', 'p-neutral')}<span class="mr-t"><b>Bloque aussi 3 évals en file</b><span>Éval it5 lot 1, lot 2, lot 3</span></span></div>${expLink()}
          ${NC.kv([['Machine', 'cloud-ovh-1'], ['Type', 'Évaluation'], ['Tentatives', mono('3 sur 3')], ['Dernier échec', mono('17:40')]])}
          ${st === 'failed' ? `<div class="qa-row">${NC.qa('elsewhere', 'Relancer ailleurs', 'layer', 'data-k="ailleurs" data-w="1"')}${NC.qa('journal', 'Journal', 'dtab', 'data-t="journal"')}${NC.qa('archive', 'Classer', 'archive', 'data-w="1"')}</div>` : ''}`;
      },
      foot: st === 'failed' ? `<button class="pill ac big" data-a="retry" data-w="1">${I('retry')}${S.retryErr ? 'Réessayer' : 'Relancer'}</button>` : '' };
  }
  /* ---- Entraînement PPO it5 ---- */
  if (id === 'ppo') {
    return { kick: 'Entraînement · MSI', title: 'Entraînement PPO it5', tabs: TABS_T, fav: 'ppo',
      body: (t) => {
        if (t === 'metriques') return `<div class="hero hero-plot">${NC.curve(NC.isDesk() ? 470 : 320, 170, true)}</div>${NC.kv([['Taux de victoire', mono('0,59')], ['Meilleur', mono('0,62')], ['Perte', mono('0,33')], ['Avancement', mono('212/300')]])}`;
        if (t === 'journal') return NC.logs(['16:40 Entraînement PPO it5 démarré sur MSI', ...(S.ppo === 'suspended' ? ['18:10 Suspendu à 212/300'] : []), ...(S.ppo === 'cancelled' ? ['18:10 Annulé à 212/300'] : [])]);
        if (t === 'config') return NC.kv([['Type', 'Entraînement PPO'], ['Machine', 'MSI'], ['Avancement visé', mono(300)], NC.codeVer('ppo')]) + NC.copyCfg();
        return `${S.mode === 'ancien' ? `<p class="banner">${G('warn')}Avancement mis à jour il y a 8 min</p>` : ''}${NC.hero(NC.isDesk() ? 'desk' : 'sheet')}${NC.kv(NC.MACH.msi.perf.slice(0, 4).map((p) => [p[0], mono(p[2])]))}
          ${expLink()}
          ${S.ppo === 'cancelled' ? '' : zone([['cancel', '', 'Annuler l\'entraînement PPO it5', 'stop']])}`;
      },
      foot: S.ppo === 'cancelled' ? '' : `<div class="foot-2"><button class="pill ac" data-a="ppo-toggle" data-w="1">${I(S.ppo === 'running' ? 'pause' : 'play')}${S.ppo === 'running' ? 'Suspendre' : 'Reprendre'}</button></div>` };
  }
  /* ---- Machines ---- */
  if (id.startsWith('m:')) {
    const mid = id.slice(2), M = MACH[mid], st = S.m[mid], rev = S.revoked.includes(mid), off = S.mode === 'horsligne';
    return { kick: 'Machine · agent ' + M.agent, title: M.name, tabs: TABS_M, more: rev ? '' : 'm:' + mid,
      body: (t) => {
        if (t === 'perf') {
          if (st === 'offline') return NC.empty('Hors ligne depuis 26 h : aucune mesure récente', 'offline');
          return NC.bars(M.perf) + (S.perfReq[mid] ? `<p class="banner">${G('pending')}Mode et performances : demande en attente</p>` : '');
        }
        if (t === 'journal') return NC.logs(M.log);
        if (t === 'maj') {
          const can = M.agent !== '3.3';
          return `${NC.kv([['Agent', mono(M.agent)], ['État', S.updating[mid] ? (st === 'offline' ? 'Mise à jour à la reconnexion' : 'Mise à jour demandée') : M.agentNote]])}
            <div class="card sw-card">${NC.sw2(S.autoUpdate, 'autoupd', '', 'Mise à jour automatique des agents')}</div>
            ${can ? `<button class="pill ac big" data-a="upd" data-id="${mid}" data-w="1" ${S.updating[mid] ? 'disabled' : ''}>${I('update')}Mettre à jour vers 3.3</button>` : ''}`;
        }
        const g = off ? 'offline' : GLYPH[st];
        return `${stateCard(g, st === 'busy' && !off ? 'p-ac' : 'p-neutral', rev ? 'Révoquée' : off ? 'Inconnu' : WORD[st], off ? 'depuis 18:02' : NC.comp(mid), '')}
          ${NC.engineCard(mid)}
          ${rev ? '' : `<div class="card sw-card">
            ${st !== 'offline' && st !== 'stopping' ? `<div class="sw-line"><span>Recevoir des tâches</span>${NC.sw(mid)}</div>` : ''}
            ${NC.sw2(S.autostart[mid], 'autostart', mid, 'Démarrage automatique')}
            ${NC.sw2(S.canary[mid], 'canary', mid, 'Recevoir les versions en essai')}</div>`}
          ${NC.kv([['Matériel', M.hw], ['Agent', `${mono(M.agent)} · ${M.agentNote}`]])}
          ${rev ? '' : zone([...(st !== 'offline' ? [['stop-m', mid, `Arrêter le worker de ${M.name}`, 'stop']] : []), ['revoke-m', mid, `Révoquer ${M.name}`, 'close']])}`;
      }, foot: '' };
  }
  /* ---- Fiche d'expérience (synthétique : regroupe PPO it5 et les évaluations it5) ---- */
  if (id === 'x:it5') {
    const tasks = NC.EXP_TASKS.map(NC.task), p = S.expPrio || 'Normale';
    return { kick: 'Expérience', title: 'Expérience it5', tabs: [['resume', 'Résumé']],
      body: () => `${stateCard(S.expState === 'paused' ? 'paused' : S.expState === 'cancelled' ? 'offline' : 'running', 'p-neutral', ({ running: 'En cours', paused: 'En pause', cancelled: 'Annulée' })[S.expState || 'running'], 'priorité ' + p.toLowerCase())}
        <p class="sr-g">Tâches de l'expérience</p>
        <div class="card list">${tasks.map((t) => { const st = NC.taskState(t); return NC.row({ g: NC.TASK_GLYPH[st], gc: st === 'failed' ? 'p-fail' : 'p-neutral', title: t.name, sub: `${NC.TASK_WORD[st]} · ${NC.taskLine(t)}`, act: `data-a="open" data-id="${t.id}"` }); }).join('')}</div>
        ${NC.kv([['Priorité', `${p} <button class="pill glass xs" data-a="layer" data-k="prio" data-id="x:it5" data-w="1">Changer</button>`]])}
        ${S.expState === 'cancelled' ? '' : zone([['cancel-exp', 'x:it5', 'Annuler l\'expérience it5', 'stop']])}`,
      foot: S.expState === 'cancelled' ? '' : `<button class="pill ac big" data-a="exp-toggle" data-w="1">${I(S.expState === 'paused' ? 'play' : 'pause')}${S.expState === 'paused' ? 'Reprendre l\'expérience' : 'Mettre en pause l\'expérience'}</button>` };
  }
  /* ---- Résultats ---- */
  if (id.startsWith('r:')) {
    const e = NC.EVALS.find((x) => x.id === id);
    if (e) return { kick: 'Évaluation · ' + e.machine, title: e.name, tabs: [['resume', 'Résumé']], body: () => evalBody(e) + NC.kv([['Parties', mono(e.n)], ['Machine', e.machine], ['Terminée', e.when]]), foot: '' };
    if (id === 'r:duel') return { kick: 'Duel · MSI', title: 'Professeur contre aléatoire', tabs: [['resume', 'Résumé']], body: duelBody, foot: '' };
    if (id === 'r:d1') return { kick: 'Expérience D1 · NorthAmerica', title: 'it4 contre it3', tabs: [['resume', 'Résumé']], body: () => `<div class="card ev" style="cursor:default"><span class="duel-v">it4 meilleur</span>
        <span class="duel-n"><span><span class="k">it4</span><b>24,4 %</b><span class="k">263/1 080</span></span><span><span class="k">it3</span><b>14,3 %</b><span class="k">154/1 080</span></span></span></div>
        <p class="sr-g">Historique</p><div class="card list">${NC.HISTORY.map(([k, w, g]) => `<div class="row">${NC.pastille(g, 'p-neutral')}<span class="mr-t"><b>Expérience ${k}</b><span>${w}</span></span></div>`).join('')}</div>`, foot: '' };
    const a = NC.ARTEFACTS.find((x) => x.id === id);
    if (a) return { kick: a.sub, title: a.name, tabs: [['resume', 'Résumé']],
      body: () => `${NC.kv([['Type', a.sub.split(' · ')[0]], ['Épinglé', S.pins[a.id] ? 'Oui' : 'Non']])}
        <div class="card" style="padding:4px 16px"><div class="sw-row" style="border:0;margin:0;padding:8px 0"><span>Épingler</span><button class="sw ${S.pins[a.id] ? 'on' : ''}" role="switch" aria-checked="${!!S.pins[a.id]}" data-a="pin" data-id="${a.id}" data-w="1" aria-label="Épingler ${a.name}"><span class="sw-k"></span></button></div></div>`,
      foot: `<div class="foot-2">${a.kind === 'ckpt' ? `<button class="pill ac" data-a="layer" data-k="newtask" data-id="eval" data-w="1">${I('flask')}Évaluer ce modèle</button>` : ''}<button class="pill glass" data-a="toast" data-msg="Téléchargement de ${a.name} lancé">${I('download')}Télécharger</button></div>` };
  }
  /* ---- Autres tâches ---- */
  const t = NC.task(id), st = NC.taskState(t);
  const head = { kick: NC.TYPE_WORD[t.type] + (t.machine ? ' · ' + t.machine : ''), title: t.name, tabs: TABS_T, fav: t.id };
  if (st === 'ready' || st === 'held') return Object.assign(head, {
    body: (tab) => {
      if (tab === 'journal') return NC.logs([(t.at || '16:40') + ' Mise en file']);
      if (tab === 'metriques') return NC.empty('Pas encore de point mesuré', 'queue');
      if (tab === 'config') return NC.kv([...(t.params || [['Type', 'Évaluation'], ['Parties', mono(t.games)], ['Cartes', 'Validation (4)']]), NC.codeVer(t.id)]) + NC.copyCfg();
      return `${stateCard(NC.TASK_GLYPH[st], 'p-neutral', NC.TASK_WORD[st], 'priorité ' + (S.prio[t.id] || 'Normale').toLowerCase(), `<p class="cause">${st === 'held' ? 'Créée en pause' : t.why || NC.waitWhy()}</p>`)}
        ${NC.kv([['Type', NC.TYPE_WORD[t.type]], ['Machine', t.machine || 'Première disponible'], ['Priorité', S.prio[t.id] || 'Normale']])}
        ${NC.EXP_TASKS.includes(t.id) ? expLink() : ''}
        ${zone([['cancel-task', t.id, `Annuler ${t.name}`, 'stop']])}`;
    },
    foot: st === 'held' ? `<div class="acts" style="margin:0"><button class="pill ac" data-a="task-resume" data-id="${t.id}" data-w="1">${I('play')}Mettre en file</button><button class="pill glass" data-a="layer" data-k="prio" data-id="${t.id}" data-w="1">Priorité</button></div>`
      : `<button class="pill ac big" data-a="layer" data-k="prio" data-id="${t.id}" data-w="1">${I('sliders')}Changer la priorité</button>` });
  if (st === 'cancelled') return Object.assign(head, { body: () => stateCard('offline', 'p-neutral', 'Annulée', '18:10'), foot: '' });
  const e = t.res && NC.EVALS.find((x) => x.id === t.res);
  return Object.assign(head, {
    body: (tab) => {
      if (tab === 'journal') return NC.logs([(t.when && t.when.includes(':') ? t.when : '16:08') + ' Tâche réussie sur ' + t.machine]);
      if (tab === 'config') return NC.kv([['Type', NC.TYPE_WORD[t.type]], ['Machine', t.machine], ...(e ? [['Parties', mono(e.n)]] : []), ['Version du code', mono('d4865a22')]]) + NC.copyCfg();
      if (tab === 'metriques') return e ? evalBody(e) : t.id === 'pair' ? duelBody() : NC.kv([['Paires', mono(4)], ['Replay', 'image par image']]);
      return `${stateCard('done', 'p-neutral', 'Réussie', t.when || '')}${e ? evalBody(e) : t.id === 'pair' ? duelBody() : NC.kv([['Paires', mono(4)], ['Replay', 'image par image disponible']])}`;
    },
    foot: t.id === 'replay' ? `<div class="acts" style="margin:0"><button class="pill ac" data-a="layer" data-k="replay" data-id="1">${I('play')}Regarder le replay</button>${NC.more('t:' + t.id)}</div>`
      : `<div class="acts" style="margin:0"><button class="pill ac" data-a="go" data-v="resultats" data-t="${t.id === 'pair' ? 'duels' : 'evals'}">${I('results')}Voir dans Résultats</button>${NC.more('t:' + t.id)}</div>` });
};

NC.detailHtml = (id, mode) => {
  const d = NC.detail(id), tabs = d.tabs, t = tabs.find((x) => x[0] === S.dtab) ? S.dtab : tabs[0][0], tid = mode === 'sheet' ? 'lt' : 'd-title';
  const close = mode === 'sheet' ? `<button class="rbtn" data-a="close" aria-label="Fermer">${I('close')}</button>` : '';
  const moreB = d.more ? NC.more(d.more) : '';
  const fav = d.fav ? `<button class="star" data-a="fav" data-id="${d.fav}" aria-pressed="${!!S.fav[d.fav]}" aria-label="Favori">${I('star')}</button>` : '';
  return `<div class="d-head"><div style="min-width:0"><p class="kick">${d.kick}</p><h2 class="d-title" id="${tid}">${d.title}</h2></div><span class="row-end">${fav}${moreB}${close}</span></div>
    ${tabs.length > 1 ? `<div class="seg" role="tablist" aria-label="Sections">${tabs.map(([k, l]) => `<button role="tab" aria-selected="${k === t}" data-a="dtab" data-t="${k}">${l}</button>`).join('')}</div>` : ''}
    <div class="d-body" role="tabpanel" aria-label="${tabs.find((x) => x[0] === t)[1]}">${d.body(t)}</div>
    ${d.foot ? `<div class="d-foot">${d.foot}</div>` : ''}`;
};

/* ---------- Recherche ---------- */
NC.norm = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function searchItems() {
  const pages = [['Accueil', 'accueil', 'home'], ['Tâches', 'taches', 'tasks'], ['Machines', 'machines', 'machines'], ['Résultats', 'resultats', 'results'], ['Plus', 'plus', 'more'],
    ...['versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie'].map((v) => [NC.TITLES[v], v, 'chev'])];
  return [
    ['Actions', [
      ...(S.m.msi === 'busy' ? [['Mettre MSI en pause', 'PPO it5 s\'arrête à 212/300', 'data-a="layer" data-k="pause-msi" data-w="1"', 'pause']] : []),
      ...(S.evalState === 'failed' ? [['Relancer Éval it5 carte Monde', 'Sur la première machine disponible', 'data-a="retry" data-w="1"', 'retry']] : []),
      ...(S.version === 'pending' ? [['Approuver ea67dc90', 'En essai sur MSI depuis 16:05', 'data-a="layer" data-k="approve" data-w="1"', 'check']] : []),
      ['Créer une tâche', 'Entraîner, évaluer ou comparer', 'data-a="layer" data-k="newtask" data-w="1"', 'newtask'],
      ['Créer une évaluation', 'Évaluer un agent', 'data-a="layer" data-k="newtask" data-id="eval" data-w="1"', 'flask'],
      ['Ajouter un ordinateur', 'Nom puis code d\'enrôlement', 'data-a="layer" data-k="add" data-w="1"', 'laptop'],
      ['Réparer le moteur de cloud-ovh-1', 'Moteur à réparer', 'data-a="layer" data-k="engine" data-id="cloud" data-w="1"', 'tool'],
      ['Actualiser maintenant', 'Recharger les données', 'data-a="refresh"', 'retry'],
      ['Copier le lien de cette vue', NC.TITLES[S.view] || S.view, 'data-a="copy-view"', 'copy'],
      ['Enregistrer cette vue', NC.TITLES[S.view] || S.view, 'data-a="save-view"', 'star'],
      ['Thème', 'Système, clair ou sombre', 'data-a="go" data-v="preferences"', 'sun'],
      ['Notifications', 'Préférences', 'data-a="go" data-v="preferences"', 'bell'],
      ['Raccourcis clavier', 'g puis une lettre, Ctrl K, ?', 'data-a="layer" data-k="keys"', 'sliders'],
      ['Se déconnecter', 'Le jeton devra être recollé', 'data-a="layer" data-k="logout"', 'logout']]],
    ['Vues enregistrées', NC.views().map((v, i) => [v.n, v.h, `data-a="open-view" data-t="${i}"`, 'star'])],
    ['Machines', NC.machines().map((id) => [MACH[id].name, WORD[S.m[id]] + ' · ' + NC.comp(id), `data-a="open" data-id="m:${id}"`, 'machines'])],
    ['Tâches', NC.allTasks().map((t) => [t.name, NC.TASK_WORD[NC.taskState(t)] + (t.machine ? ' · ' + t.machine : ''), `data-a="open" data-id="${t.id}"`, t.type === 'train' ? 'pilot' : 'flask'])],
    ['Pages', pages.map(([l, v, ic]) => [l, v === 'accueil' ? 'Verdict et éléments à traiter' : NC.SECTION(v) === 'plus' && v !== 'plus' ? 'Plus' : 'Section', `data-a="go" data-v="${v}"`, ic])]
  ];
}
NC.searchResults = (qs) => {
  const n = NC.norm(qs);
  const groups = searchItems().map(([g, rows]) => [g, rows.filter((r) => !n || NC.norm(r[0] + ' ' + r[1]).includes(n))]).filter((g) => g[1].length);
  if (!groups.length) return `<p class="sr-none">Aucun résultat pour « ${esc(qs)} »</p>`;
  return groups.map(([g, rows]) => `<p class="sr-g">${g}</p><div class="card cr-list">${rows.slice(0, n ? 20 : 6).map(([t, s, a, ic]) => `<button class="cr-row" ${a}><span class="cr-i">${I(ic)}</span><span class="mr-t"><b>${t}</b><span>${s}</span></span>${I('chev', 'chev')}</button>`).join('')}</div>`).join('');
};

/* ---------- Formulaire « Créer une tâche » : valeurs par défaut affichées en grisé, jamais de champ vide ---------- */
const SCEN = {
  ppo: { label: 'Entraîner un agent PPO', name: 'Entraînement PPO it6', type: 'train',
    fields: [['n', 'Mises à jour', '300'], ['s', 'Machine', ['Première disponible', 'MSI', 'cloud-ovh-1', 'Portable Aubin']], ['n', 'Moteurs en parallèle', '4'], ['n', 'Décisions par moteur', '64']] },
  eval: { label: 'Évaluer un agent', name: 'Éval it5 lot 4', type: 'eval',
    fields: [['s', 'Agent', ['PPO it5 · ckpt_latest.pt', 'Professeur', 'Élève it4']], ['s', 'Machine', ['Première disponible', 'MSI', 'cloud-ovh-1', 'Portable Aubin']], ['n', 'Parties', '64'], ['s', 'Cartes', ['Validation (4)', 'Monde']], ['s', 'Difficultés', ['Toutes', 'Facile', 'Moyen', 'Difficile', 'Impossible']]] },
  pair: { label: 'Comparer deux agents', name: 'Professeur contre élève it4', type: 'pair',
    fields: [['s', 'Joueur 1', ['Professeur', 'Élève it4', 'PPO it5', 'Aléatoire']], ['s', 'Joueur 2', ['Élève it4', 'Professeur', 'PPO it5', 'Aléatoire']], ['s', 'Machine', ['Première disponible', 'MSI', 'cloud-ovh-1', 'Portable Aubin']], ['n', 'Paires', '60']] }
};
NC.SCEN = SCEN;
/* Version du code d'une tâche non terminée (changeable) et copie de la configuration */
NC.codeVer = (id) => ['Version du code', `${mono(S.codever[id] || 'd4865a22')} <button class="pill glass xs" data-a="layer" data-k="codever" data-id="${id}" data-w="1">Changer</button>`];
NC.copyCfg = () => `<button class="pill glass big" data-a="toast" data-msg="Configuration copiée">${I('copy')}Copier la configuration</button>`;
/* préréglages (maquette : les vrais viennent du serveur) */
const PRESETS = { last: 'Dernières valeurs', quick: 'Rapide', full: 'Complet' };
const PRESET_VALS = { quick: { 'Mises à jour': '100', Parties: '16', Paires: '20' }, full: { 'Mises à jour': '300', Parties: '64', Paires: '60' } };
function formHtml() {
  const sc = SCEN[S.form.sc];
  const pv = (PRESET_VALS[S.form.preset] || {});
  const f = (x, i) => x[0] === 'n'
    ? `<label class="fld"><span>${x[1]}</span><input class="nt-f" data-i="${i}" type="text" inputmode="numeric" placeholder="${pv[x[1]] || x[2]}" autocomplete="off"></label>`
    : (() => { const pre = x[1] === 'Machine' && S.form.machine && x[2].includes(S.form.machine) ? S.form.machine : null;
      return `<label class="fld"><span>${x[1]}</span><select class="nt-f ${pre ? '' : 'dflt'}" data-i="${i}">${x[2].map((o) => `<option ${o === pre ? 'selected' : ''}>${o}</option>`).join('')}</select></label>`; })();
  return `<span class="grab"></span><div class="s-hrow"><h2 class="s-title" id="lt">Créer une tâche</h2><button class="rbtn" data-a="close" aria-label="Fermer">${I('close')}</button></div>
    <div class="form-scroll">
      <div class="scen" role="radiogroup" aria-label="Scénario">${Object.entries(SCEN).map(([k, s]) => `<button class="radio" role="radio" aria-checked="${S.form.sc === k}" data-a="scen" data-t="${k}"><span class="r-dot"></span><span class="mr-t"><b>${s.label}</b></span></button>`).join('')}</div>
      <p class="sr-g">Préréglage</p>
      ${NC.seg(Object.entries(PRESETS), S.form.preset || 'last', 'preset', 'Préréglage').replace(/role="tab"/g, 'role="radio"').replace(/aria-selected/g, 'aria-checked').replace('role="tablist"', 'role="radiogroup"')}
      <label class="fld"><span>Nom</span><input id="nt-name" type="text" placeholder="${sc.name}" autocomplete="off"></label>
      ${sc.fields.map(f).join('')}
      <div class="card sw-card" style="margin-top:14px">${NC.sw2(S.form.paused, 'nt-paused', '', 'Créer en pause').replace(' data-w="1"', '')}</div>
      <button class="pill glass big" style="margin-top:12px" data-a="nt-check">${I('machines')}Vérifier les machines</button>
      ${S.form.checked ? `<div class="card list" style="margin-top:10px" role="status">${[['MSI', 'Peut l\'exécuter · après PPO it5', 'done'], ['cloud-ovh-1', S.engine.cloud === 'ok' ? 'Peut l\'exécuter' : 'Non · moteur à réparer', S.engine.cloud === 'ok' ? 'done' : 'failed'], ['Portable Aubin', S.m.portable === 'paused' ? 'Non · en pause' : 'Peut l\'exécuter', S.m.portable === 'paused' ? 'paused' : 'done'], ['PC salon', 'Non · hors ligne', 'offline']].map(([m, w, g]) => `<div class="row">${NC.pastille(g, g === 'failed' ? 'p-fail' : 'p-neutral')}<span class="mr-t"><b>${m}</b><span>${w}</span></span></div>`).join('')}</div>` : ''}
    </div>
    <div class="d-foot"><button class="pill ac big" data-a="nt-create" data-w="1">${I('plus')}Créer</button></div>`;
}

/* ---------- Calques ---------- */
NC.layerHtml = () => {
  const L = S.layer; if (!L) return '';
  let inner = '', cls = 'sheet-sm';
  const head = (title, x = true) => `<span class="grab"></span><div class="s-hrow"><h2 class="s-title" id="lt">${title}</h2>${x ? `<button class="rbtn" data-a="close" aria-label="Fermer">${I('close')}</button>` : ''}</div>`;
  const confirm = (title, rows, line, ok, exit = 'Garder') => `${head(title, false)}${rows ? NC.kv(rows) : ''}<p class="conseq">${line}</p><div class="foot-2">${ok}<button class="pill glass" data-a="close">${exit}</button></div>`;
  const list = (rows) => `<div class="cr-list">${rows.map(([ic, l, a, why]) => why
    ? `<button class="cr-row" aria-disabled="true"><span class="cr-i">${I(ic)}</span><span>${l}</span><span class="row-v">${why}</span></button>`
    : `<button class="cr-row" ${a}><span class="cr-i">${I(ic)}</span><span>${l}</span>${I('chev', 'chev')}</button>`).join('')}</div>`;
  const k = L.k, id = L.id;
  if (k === 'detail') { cls = 'sheet-full'; inner = `<span class="grab"></span>${NC.detailHtml(id, 'sheet')}`; }
  else if (k === 'creer') inner = `${head('Créer')}${list([['newtask', 'Créer une tâche', 'data-a="layer" data-k="newtask" data-w="1"'], ['laptop', 'Ajouter un ordinateur', 'data-a="layer" data-k="add" data-w="1"'], ['flask', 'Créer une évaluation', 'data-a="layer" data-k="newtask" data-id="eval" data-w="1"']]).replace('<span class="cr-i">', '<span class="cr-i ac">')}`;
  else if (k === 'newtask') { cls = 'sheet-full'; inner = formHtml(); }
  else if (k === 'approve') inner = confirm('Approuver <span class="mono">ea67dc90</span>', [
      ['Empreinte', mono('ea67dc90')], ['Déposée', mono('17 déc. à 15:38')], ['Signature', `<span class="ok">${G('done')}Vérifiée</span>`],
      ['Essai', 'Sur MSI depuis ' + mono('16:05')], ['Résultat de l\'essai', mono(1) + ' tâche réussie, ' + mono(0) + ' échec'], ['Remplace', mono('d4865a22')]],
    'Toutes les machines l\'exécuteront à leur prochaine tâche, à la place de d4865a22.', `<button class="pill ac" data-a="do-approve" data-w="1">${I('check')}Approuver ea67dc90</button>`, 'Fermer');
  else if (k === 'pause-msi') inner = confirm('Mettre MSI en pause', null, 'L\'entraînement PPO it5 s\'arrête à son prochain point de reprise (212/300).', `<button class="pill ac" data-a="do-pause-msi" data-w="1">${I('pause')}Mettre en pause</button>`);
  else if (k === 'suspend') inner = confirm('Suspendre PPO it5', null, 'La tâche s\'arrête à son prochain point de reprise (212/300), MSI redevient libre.', `<button class="pill ac" data-a="do-suspend" data-w="1">${I('pause')}Suspendre</button>`);
  else if (k === 'cancel') inner = confirm('Annuler l\'entraînement PPO it5', null, 'L\'entraînement s\'arrête définitivement à 212/300.', `<button class="pill danger" data-a="do-cancel" data-w="1">${I('stop')}Annuler l'entraînement</button>`);
  else if (k === 'codever') {
    const cur = L.v || S.codever[id] || 'd4865a22';
    inner = `${head('Version du code')}<p class="step">${esc(NC.task(id).name)}</p><div class="card radios" role="radiogroup" aria-labelledby="lt">${[['d4865a22', 'Approuvée'], ['ea67dc90', 'En essai']].map(([v, w]) => `<button class="radio" role="radio" aria-checked="${cur === v}" data-a="pick" data-t="${v}"><span class="r-dot"></span><span class="mr-t"><b class="mono">${v}</b><span>${w}</span></span></button>`).join('')}</div>
      <button class="pill ac big go" data-a="do-codever" data-id="${id}" data-w="1">Utiliser ${cur}</button>`;
  }
  else if (k === 'classall') inner = confirm('Tout classer', null, `Les ${NC.todos().length} éléments quittent « À traiter » ; ils restent dans leurs pages.`, `<button class="pill ac" data-a="do-classall" data-w="1">${I('archive')}Tout classer</button>`);
  else if (k === 'cancel-exp') inner = confirm('Annuler l\'expérience it5', null, 'Les tâches en file de l\'expérience quittent la file ; l\'entraînement en cours s\'arrête à son prochain point de reprise.', `<button class="pill danger" data-a="do-cancel-exp" data-w="1">${I('stop')}Annuler l'expérience</button>`);
  else if (k === 'cancel-task') { const t = NC.task(id); inner = confirm(`Annuler ${t.name}`, null, 'La tâche quitte la file et ne sera pas jouée.', `<button class="pill danger" data-a="do-cancel-task" data-id="${id}" data-w="1">${I('stop')}Annuler la tâche</button>`); }
  else if (k === 'prio') {
    const cur = id === 'x:it5' ? (S.expPrio || 'Normale') : S.prio[id] || 'Normale';
    inner = `${head('Changer la priorité')}<p class="step">${esc(id === 'x:it5' ? 'Expérience it5' : NC.task(id).name)}</p><div class="card radios" role="radiogroup" aria-labelledby="lt">${['Haute', 'Normale', 'Basse'].map((p) => `<button class="radio" role="radio" aria-checked="${(L.v || cur) === p}" data-a="prio-pick" data-t="${p}"><span class="r-dot"></span><span class="mr-t"><b>${p}</b></span></button>`).join('')}</div>
      <button class="pill ac big go" data-a="prio-set" data-id="${id}" data-w="1">Appliquer : ${(L.v || cur).toLowerCase()}</button>`;
  } else if (k === 'ailleurs') {
    const opts = [['first', 'Première machine disponible', 'Celle qui se libère en premier', true],
      ['MSI', 'MSI', S.m.msi === 'busy' ? 'Occupée · démarre après PPO it5' : WORD[S.m.msi], S.m.msi !== 'offline' && S.m.msi !== 'paused'],
      ['cloud-ovh-1', 'cloud-ovh-1', 'Moteur à réparer · échec ici à 17:40', false],
      ['Portable Aubin', 'Portable Aubin', S.m.portable === 'paused' ? 'En pause' : 'Libre', S.m.portable !== 'paused'],
      ['PC salon', 'PC salon', 'Hors ligne · moteur absent', false]];
    if (!opts.find((o) => o[0] === S.where && o[3])) S.where = 'first';
    inner = `${head('Relancer ailleurs')}<div class="card radios" role="radiogroup" aria-labelledby="lt">${opts.map(([v, t, s, ok]) => `<button class="radio" role="radio" aria-checked="${S.where === v}" ${ok ? `data-a="where" data-t="${v}"` : 'aria-disabled="true"'}><span class="r-dot"></span><span class="mr-t"><b>${t}</b><span>${s}</span></span></button>`).join('')}</div>
      <button class="pill ac big go" data-a="retry-where" data-w="1">${I('retry')}Relancer sur ${S.where === 'first' ? 'la première disponible' : S.where}</button>`;
  } else if (k === 'more') {
    const it = { eval: [['tool', 'Réparer le moteur de cloud-ovh-1', 'data-a="layer" data-k="engine" data-id="cloud" data-w="1"'], ['elsewhere', 'Relancer ailleurs', 'data-a="layer" data-k="ailleurs" data-w="1"'], ['journal', 'Voir le journal', 'data-a="open" data-id="eval" data-t="journal"'], ['later', 'Reporter 1 h', 'data-a="later" data-id="eval" data-t="1 h"'], ['later', 'Reporter 24 h', 'data-a="later" data-id="eval" data-t="24 h"'], ['archive', 'Classer', 'data-a="archive" data-w="1"']],
      pcsalon: [['tool', 'Installer le moteur', 'data-a="layer" data-k="engine" data-id="pcsalon" data-w="1"'], ['machines', 'Voir la machine', 'data-a="open" data-id="m:pcsalon"'], ['later', 'Reporter 1 h', 'data-a="later" data-id="pcsalon" data-t="1 h"'], ['later', 'Reporter 24 h', 'data-a="later" data-id="pcsalon" data-t="24 h"']],
      version: [['check', 'Approuver ea67dc90', 'data-a="layer" data-k="approve" data-w="1"'], ['branch', 'Mettre en essai sur une autre machine', 'data-a="layer" data-k="trial" data-w="1"'], ['later', 'Reporter 1 h', 'data-a="later" data-id="version" data-t="1 h"'], ['later', 'Reporter 24 h', 'data-a="later" data-id="version" data-t="24 h"']] }[id]
      || (id === 'todo' ? [['archive', 'Tout classer', 'data-a="layer" data-k="classall" data-w="1"']] : null)
      || (id.startsWith('m:') ? NC.machineMenu(id.slice(2)) : null)
      || [['retry', 'Relancer une copie', `data-a="copy-task" data-id="${id.slice(2)}" data-w="1"`], ['copy', 'Copier le lien', 'data-a="toast" data-msg="Lien copié"']];
    inner = `${head('Autres actions')}${list(it)}`;
  } else if (k === 'rviews') inner = `${head('Autres vues')}${list([['results', 'Classement', 'data-a="rview" data-t="classement"'], ['chart', 'Courbes', 'data-a="rview" data-t="courbes"'], ['journal', 'Carnet', 'data-a="rview" data-t="carnet"'],
    ['download', 'Exporter en CSV', 'data-a="toast" data-msg="Export CSV prêt (maquette)"'], ['download', 'Exporter en PNG', 'data-a="toast" data-msg="Export PNG prêt (maquette)"']])}`;
  else if (k === 'tournoi') inner = `${head('Créer le tournoi')}<label class="fld"><span>Joueurs</span><select class="dflt"><option>Professeur, élève it4, aléatoire</option><option>it4, it3</option></select></label>
      <label class="fld"><span>Parties par paire</span><input type="text" inputmode="numeric" placeholder="20" autocomplete="off"></label>
      <div class="foot-2"><button class="pill ac" data-a="do-tournoi" data-w="1">${I('plus')}Créer le tournoi</button></div>`;
  else if (k === 'search') {
    cls = 'sheet-full sheet-search';
    inner = `<span class="grab"></span><h2 class="vh" id="lt">Rechercher</h2><div class="s-hrow"><label class="sr-field">${I('search')}<input id="sr-in" type="search" enterkeyhint="search" autocomplete="off" placeholder="Page, machine, tâche ou action" aria-label="Rechercher" value="${esc(L.q || '')}"></label><button class="pill glass xs" data-a="close">Fermer</button></div>
      <div class="d-body sr-list" aria-live="polite">${NC.searchResults(L.q)}</div>`;
  } else if (k === 'compte') {
    inner = `${head('Aubin')}<p class="acc-role">${S.mode === 'lecture' ? 'Lecture seule' : 'Administrateur'}</p><p class="sr-g">Thème</p>
      <div class="seg" role="radiogroup" aria-label="Thème">${Object.entries(NC.THEMES).map(([kk, [ic, l]]) => `<button role="radio" aria-checked="${NC.pref() === kk}" data-a="theme-set" data-t="${kk}">${I(ic)}${l}</button>`).join('')}</div>
      <div class="cr-list"><button class="cr-row" data-a="go" data-v="preferences"><span class="cr-i">${I('sliders')}</span><span>Préférences</span>${I('chev', 'chev')}</button><button class="cr-row logout" data-a="layer" data-k="logout"><span class="cr-i">${I('logout')}</span><span>Se déconnecter</span>${I('chev', 'chev')}</button></div>`;
  } else if (k === 'add') {
    if (S.addStep === 1) inner = `${head('Ajouter un ordinateur')}<p class="step mono">Étape 1 sur 2</p>
      <label class="fld"><span>Nom de l'ordinateur</span><input id="add-name" type="text" autocomplete="off" placeholder="Ordinateur 5" value="${esc(S.addName)}"></label>
      <div class="foot-2"><button class="pill ac" data-a="add-next" data-w="1">Créer le code${I('arrow')}</button></div>`;
    else inner = `${head('Ajouter un ordinateur')}<p class="step mono">Étape 2 sur 2 · ${esc(S.addName || 'Ordinateur 5')}</p>
      <div class="code-box"><span class="k">Code d'enrôlement de démonstration</span><b class="mono" id="add-code">DEMO-7K4P-2QX9</b></div>
      <p class="conseq">Sur l'ordinateur, installe l'agent puis colle ce code.</p>
      <div class="card cr-list"><button class="cr-row" data-a="toast" data-msg="Téléchargement d'OFSI-Setup pour Windows (maquette)"><span class="cr-i">${I('download')}</span><span>OFSI-Setup pour Windows</span>${I('chev', 'chev')}</button></div>
      <div class="foot-2"><button class="pill glass" data-a="layer" data-k="send">${I('arrow')}Envoyer au PC</button><button class="pill glass" data-a="add-copy">${I('copy')}Copier</button></div>
      <button class="pill ac big go" data-a="add-done">${I('check')}Terminé</button>`;
  } else if (k === 'revoke-m') { const M = MACH[id]; inner = confirm(`Révoquer ${M.name}`, null, `${M.name} ne pourra plus se connecter. Réversible dans Machines › Révoquées.`, `<button class="pill danger" data-a="do-revoke-m" data-id="${id}" data-w="1">Révoquer ${M.name}</button>`); }
  else if (k === 'stop-m') { const M = MACH[id]; inner = confirm(`Arrêter le worker de ${M.name}`, null, S.m[id] === 'busy' ? 'PPO it5 s\'arrête à son prochain point de reprise, puis le worker s\'éteint.' : `${M.name} ne prend plus de tâche jusqu'au prochain démarrage.`, `<button class="pill danger" data-a="do-stop-m" data-id="${id}" data-w="1">${I('stop')}Arrêter</button>`); }
  else if (k === 'restart-m') { const M = MACH[id]; inner = confirm(`Redémarrer le worker de ${M.name}`, null, S.m[id] === 'busy' ? 'PPO it5 reprend à son dernier point de reprise.' : 'Le worker se reconnecte en quelques secondes.', `<button class="pill ac" data-a="do-restart-m" data-id="${id}" data-w="1">${I('retry')}Redémarrer</button>`); }
  else if (k === 'revoke-v') {
    const last = S.version !== 'approved' && id === 'd4865a22' || S.version === 'approved' && id === 'ea67dc90';
    inner = confirm(`Révoquer <span class="mono">${id}</span>`, null, last ? 'Plus aucune version approuvée : les machines s\'arrêteront de calculer.' : 'Les machines ne l\'exécuteront plus.', `<button class="pill danger" data-a="do-revoke-v" data-id="${id}" data-w="1">Révoquer ${id}</button>`);
  } else if (k === 'pilot-auto') inner = confirm('Passer en automatique', null, 'Le pilotage attribuera et relancera les tâches seul, dans la limite de 6 actions par heure.', `<button class="pill ac" data-a="do-pilot-auto" data-w="1">Passer en automatique</button>`);
  else if (k === 'purge') inner = confirm('Lancer le ménage', null, 'Les artefacts non épinglés seront supprimés du stockage.', `<button class="pill danger" data-a="do-purge" data-w="1">Lancer le ménage</button>`);
  else if (k === 'revoke-token') {
    /* double confirmation : le jeton, puis ses machines */
    const t = S.tokens.find((x) => x.code === id);
    inner = L.step === 2
      ? `${head('Révoquer aussi ses machines ?', false)}<p class="conseq">${t.used.join(', ')} s'est enrôlé avec ce jeton : si tu le révoques aussi, il ne pourra plus se connecter.</p>
        <div class="foot-2"><button class="pill danger" data-a="do-revoke-token" data-id="${id}" data-t="all" data-w="1">Révoquer aussi ${t.used.join(', ')}</button><button class="pill glass" data-a="do-revoke-token" data-id="${id}" data-t="only" data-w="1">Garder ${t.used.join(', ')}</button></div>`
      : confirm(`Révoquer le jeton <span class="mono">${id.slice(0, 9)}</span>`, null, 'Ce code ne permettra plus d\'ajouter un ordinateur.', `<button class="pill danger" data-a="do-revoke-token" data-id="${id}" data-w="1">Révoquer le jeton</button>`);
  }
  else if (k === 'logout') inner = confirm('Se déconnecter', null, 'Le jeton devra être recollé pour revenir.', `<button class="pill danger" data-a="do-logout">${I('logout')}Se déconnecter</button>`);
  else if (k === 'replay') {
    /* Lecteur de replay : MAQUETTE. Le cadre de carte est un aplat de démonstration, pas une vraie partie. */
    const p = S.replay;
    const blobs = [[12, 20, 30, 'a'], [40, 60, 22, 'b'], [70, 30, 26, 'a'], [85, 70, 18, 'b'], [25, 75, 20, 'a']];
    inner = `${head(`Paire ${id} · it4 contre it3`)}
      <div class="player"><svg viewBox="0 0 100 75" preserveAspectRatio="none" aria-hidden="true"><rect class="terr-sea" width="100" height="75"/>
        <path class="terr-land" d="M5 10 L45 5 L60 25 L95 15 L92 60 L60 70 L30 65 L8 50 Z"/>
        ${blobs.map(([x, y, r, c]) => `<circle class="terr-${c}" cx="${x}" cy="${y}" r="${(r * (0.3 + p.pos / 350)).toFixed(1)}"/>`).join('')}</svg>
        <span class="demo">Aperçu de démonstration</span></div>
      <div class="p-ctl"><button class="p-play" data-a="play" aria-label="${p.playing ? 'Pause' : 'Lecture'}">${I(p.playing ? 'pause' : 'play')}</button>
        <input id="rp-pos" type="range" min="0" max="100" value="${p.pos}" aria-label="Position dans la partie"><span class="mono" id="rp-v" style="width:48px;text-align:right">${p.pos} %</span></div>
      <p class="sr-g">Inspecteur de décisions · démonstration</p>
      ${NC.seg([['toutes', 'Toutes'], ['attaque', 'Attaques'], ['expansion', 'Expansions'], ['alliance', 'Alliances']], S.itab, 'itab', 'Type d\'action')}
      <ol class="card log" style="margin-top:10px">${NC.DECISIONS.filter((d) => S.itab === 'toutes' || d[1] === S.itab).map(([tr, ty, txt]) => `<li><span class="mono">tour ${tr}</span><span>${txt}</span></li>`).join('')}</ol>`;
  }
  else if (k === 'send') {
    /* « Envoyer au PC » : sur iPhone, feuille de partage du système ; ici (maquette), deux copies */
    inner = `${head('Envoyer au PC')}<p class="step">Feuille de partage indisponible ici</p>
      <div class="cr-list"><button class="cr-row" data-a="add-copy"><span class="cr-i">${I('copy')}</span><span>Copier le code</span>${I('chev', 'chev')}</button>
      <button class="cr-row" data-a="toast" data-msg="Lien d'enrôlement copié"><span class="cr-i">${I('copy')}</span><span>Copier le lien</span>${I('chev', 'chev')}</button></div>`;
  }
  /* Atelier : feuilles de maquette avec les champs principaux de l'existant, valeurs par défaut en grisé */
  else if (k === 'campagne') inner = `${head('Nouvelle campagne')}<div class="form-in">
      <label class="fld"><span>Titre</span><input type="text" placeholder="Campagne it6" autocomplete="off"></label>
      <label class="fld"><span>Hypothèse</span><input type="text" placeholder="it6 bat it5 sur les cartes de validation" autocomplete="off"></label>
      <label class="fld"><span>Référence</span><select class="dflt"><option>Professeur</option><option>it5</option></select></label>
      <div class="fld-row"><label class="fld"><span>Mises à jour PPO</span><input type="text" inputmode="numeric" placeholder="100"></label><label class="fld"><span>Budget parties</span><input type="text" inputmode="numeric" placeholder="2 000"></label></div></div>
      <div class="foot-2"><button class="pill glass" data-a="toast" data-msg="Aperçu : rien n'est créé (maquette)">Aperçu</button><button class="pill ac" data-a="do-atelier" data-msg="Campagne lancée (maquette)" data-w="1">Lancer la campagne</button></div>`;
  else if (k === 'simuler') inner = `${head('Simuler la fin estimée')}<label class="fld"><span>Placement</span><select class="dflt"><option>Toutes les machines mesurées</option><option>Sans MSI</option><option>MSI seule</option><option>cloud-ovh-1 seule</option></select></label>
      <button class="pill ac big go" data-a="sim-run">${I('pulse')}Simuler</button>${L.v ? `<p class="banner" role="status">${G('warn')}Aucune machine mesurée : fin estimée indisponible</p>` : ''}`;
  else if (k === 'valider') inner = `${head('Valider le scénario')}<div class="fld-row"><label class="fld"><span>Cartes</span><select class="dflt"><option>Europe</option><option>Asie</option><option>Validation (4)</option></select></label><label class="fld"><span>Bots</span><input type="text" placeholder="8, 12"></label></div>
      <label class="fld"><span>Difficultés</span><select class="dflt"><option>Facile, Moyen</option><option>Toutes</option></select></label>
      <div class="foot-2"><button class="pill ac" data-a="do-atelier" data-msg="Scénario valide (maquette)" data-w="1">${I('check')}Valider</button></div>`;
  else if (k === 'planifier') inner = `${head('Planifier l\'ablation')}<label class="fld"><span>Base</span><select class="dflt"><option>base_v2@1.0.0</option></select></label>
      <label class="fld"><span>Variante</span><select class="dflt">${NC.VARIANTS.slice(1).map((v) => `<option>${v[1]}</option>`).join('')}</select></label>
      <label class="fld"><span>Première graine</span><input type="text" inputmode="numeric" placeholder="3000000"></label>
      <div class="foot-2"><button class="pill glass" data-a="toast" data-msg="Plan prévisualisé (maquette)">Prévisualiser</button><button class="pill ac" data-a="do-atelier" data-msg="Tâches créées (maquette)" data-w="1">Créer les tâches</button></div>`;
  else if (k === 'importer') inner = `${head('Vérifier et importer')}<label class="fld"><span>Fichier</span><input type="text" placeholder="registre.json" autocomplete="off"></label>
      <div class="foot-2"><button class="pill ac" data-a="do-atelier" data-msg="Registre vérifié et importé (maquette)" data-w="1">Vérifier et importer</button></div>`;
  else if (k === 'keys') {
    const K = [['g puis a', 'Accueil'], ['g puis t', 'Tâches'], ['g puis m', 'Machines'], ['g puis r', 'Résultats'], ['g puis j', 'Journaux'], ['g puis v', 'Versions du code'], ['g puis i', 'Pilotage automatique'],
      ['g puis d', 'Diagnostics'], ['g puis x', 'Accès et jetons'], ['g puis p', 'Parties'], ['g puis o', 'Modèles'], ['g puis e', 'Entraînement en cours'], ['Ctrl K ou /', 'Rechercher'], ['?', 'Cette aide'], ['Échap', 'Fermer']];
    inner = `${head('Raccourcis clavier')}<dl class="card kv">${K.map(([k2, l]) => `<div><dt>${l}</dt><dd><kbd class="mono">${k2}</kbd></dd></div>`).join('')}</dl>`;
  }
  else if (k === 'trial') {
    const cur = L.v || 'cloud-ovh-1';
    inner = `${head('Mettre en essai <span class="mono">ea67dc90</span>')}<p class="step">En essai sur MSI depuis 16:05</p>
      <div class="card radios" role="radiogroup" aria-labelledby="lt">${['cloud-ovh-1', 'Portable Aubin'].map((m) => `<button class="radio" role="radio" aria-checked="${cur === m}" data-a="pick" data-t="${m}"><span class="r-dot"></span><span class="mr-t"><b>${m}</b></span></button>`).join('')}</div>
      <button class="pill ac big go" data-a="do-trial" data-w="1">Mettre en essai sur ${cur}</button>`;
  }
  else if (k === 'engine') {
    const M = MACH[id], rep = S.engine[id] !== 'absent', off = S.m[id] === 'offline';
    inner = confirm(`${rep ? 'Réparer' : 'Installer'} le moteur de ${M.name}`, null,
      off ? `${M.name} est hors ligne : l'installation démarrera à sa reconnexion.` : `${M.name} ${rep ? 'réinstalle' : 'installe'} son moteur et ne prend pas de tâche pendant l'installation.`,
      `<button class="pill ac" data-a="do-engine" data-id="${id}" data-w="1">${I('tool')}${rep ? 'Réparer' : 'Installer'} le moteur</button>`);
  } else if (k === 'install') {
    const M = MACH[id], e = S.engine[id], st = S.install.step, done = e === 'ok';
    const steps = ['Téléchargement', 'Installation des dépendances', 'Vérification du moteur'];
    const lines = [['Téléchargement de node 20', 'node-v20-win-x64.zip · 100 %'], ['Collecting torch', 'Installing collected packages: torch'], ['node --version', 'v20 · moteur prêt']];
    inner = `${head(`Moteur de ${M.name}`)}<p class="step">${done ? 'Installation terminée' : e === 'installing' ? 'Installation en cours' : 'Aucune installation en cours'}</p>
      <div class="card list">${steps.map((l, i) => { const g = done || i < st ? 'done' : i === st && e === 'installing' ? 'running' : 'pending'; return `<div class="row">${NC.pastille(g, g === 'running' ? 'p-ac' : 'p-neutral')}<span class="mr-t"><b>${l}</b><span>${g === 'done' ? 'Terminé' : g === 'running' ? 'En cours' : 'À venir'}</span></span></div>`; }).join('')}</div>
      <p class="sr-g">Dernières lignes · journal de démonstration</p>
      <pre class="code-box out">${(done ? lines.flat() : lines.slice(0, st + 1).flat()).map(NC.esc).join('\n')}</pre>
      <div class="foot-2">${e === 'installing' ? `<button class="pill glass" data-a="eng-cancel" data-id="${id}" data-w="1">Annuler la demande</button>` : ''}<button class="pill ${done ? 'ac' : 'glass'}" data-a="close">Fermer</button></div>`;
  } else if (k === 'rename') {
    inner = `${head('Renommer')}<label class="fld"><span>Nom de la machine</span><input id="rn-name" type="text" autocomplete="off" value="${esc(MACH[id].name)}"></label>
      <div class="foot-2"><button class="pill ac" data-a="do-rename" data-id="${id}" data-w="1">Renommer</button></div>`;
  } else if (k === 'perf') {
    const pend = S.perfReq[id];
    inner = `${head('Mode et performances')}<p class="step">${esc(MACH[id].name)}${pend ? ' · demande en attente' : ''}</p>
      <label class="fld"><span>Profil</span><select class="dflt"><option>Équilibré</option><option>Performance</option><option>Économie</option></select></label>
      <div class="fld-row"><label class="fld"><span>Places en parallèle</span><input type="text" inputmode="numeric" placeholder="1" autocomplete="off"></label>
      <label class="fld"><span>Mémoire réservée</span><input type="text" placeholder="4 Go" autocomplete="off"></label></div>
      <div class="foot-2">${pend ? `<button class="pill glass" data-a="perf-cancel" data-id="${id}" data-w="1">Annuler la demande</button>` : ''}<button class="pill ac" data-a="perf-apply" data-id="${id}" data-w="1">Appliquer à la machine</button></div>`;
  } else if (k === 'console') {
    inner = `${head('Console à distance')}<p class="step">${esc(MACH[id].name)}</p>
      <label class="fld"><span>Commande</span><input id="cs-cmd" type="text" autocomplete="off" placeholder="nvidia-smi"></label>
      <p class="sr-g">Sortie de démonstration</p><pre class="code-box out" id="cs-out">${esc(S.consoleOut || 'Aucune commande exécutée')}</pre>
      <div class="foot-2"><button class="pill glass" data-a="toast" data-msg="Résultat copié">${I('copy')}Copier le résultat</button><button class="pill ac" data-a="cs-run" data-id="${id}" data-w="1">Exécuter</button></div>`;
  } else if (k === 'autostart') {
    const on = S.autostart[id];
    inner = confirm(`${on ? 'Désactiver' : 'Activer'} le démarrage automatique`, null, on ? `${MACH[id].name} ne relancera plus son worker au démarrage de l'ordinateur.` : `${MACH[id].name} relancera son worker à chaque démarrage de l'ordinateur.`,
      `<button class="pill ac" data-a="do-autostart" data-id="${id}" data-w="1">${on ? 'Désactiver' : 'Activer'}</button>`);
  } else if (k === 'canary') {
    const on = S.canary[id];
    inner = confirm(on ? 'Ne plus recevoir les versions en essai' : 'Recevoir les versions en essai', null, on ? `${MACH[id].name} n'exécutera que les versions approuvées.` : `${MACH[id].name} exécutera les versions en essai avant leur approbation.`,
      `<button class="pill ac" data-a="do-canary" data-id="${id}" data-w="1">${on ? 'Arrêter' : 'Recevoir'}</button>`);
  }
  return `<div class="veil" data-a="close"></div><section class="sheet ${cls}" role="dialog" aria-modal="true" aria-labelledby="lt">${inner}</section>`;
};
NC.machineMenu = (id) => {
  const M = MACH[id], off = S.m[id] === 'offline', old = M.agent === '1.8', e = S.engine[id];
  return [
    ['tool', e === 'absent' ? 'Installer le moteur' : 'Réparer le moteur', `data-a="layer" data-k="engine" data-id="${id}" data-w="1"`],
    ['newtask', 'Créer une tâche pour cette machine', `data-a="layer" data-k="newtask" data-id="m:${id}" data-w="1"`],
    ['sliders', 'Mode et performances', `data-a="layer" data-k="perf" data-id="${id}" data-w="1"`, off ? 'Hors ligne' : ''],
    ['journal', 'Console à distance', `data-a="layer" data-k="console" data-id="${id}" data-w="1"`, old ? 'Agent trop ancien' : off ? 'Hors ligne' : ''],
    ['retry', 'Redémarrer le worker', `data-a="layer" data-k="restart-m" data-id="${id}" data-w="1"`, off ? 'Hors ligne' : ''],
    ...(M.agent !== '3.3' ? [['update', 'Mettre à jour le worker', `data-a="upd" data-id="${id}" data-w="1"`]] : []),
    ['edit', 'Renommer', `data-a="layer" data-k="rename" data-id="${id}" data-w="1"`],
    ['copy', 'Copier le lien', `data-a="toast" data-msg="Lien de ${M.name} copié"`]
  ];
};
})(window.NC);
