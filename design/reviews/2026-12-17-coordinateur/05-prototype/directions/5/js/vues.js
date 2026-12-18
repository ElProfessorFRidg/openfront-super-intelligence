/* Vues (contenu de la colonne principale) : accueil, tâches, machines, résultats, plus et sous-vues, connexion. */
(function (NC) {
'use strict';
const { I, G, S, MACH, WORD, GLYPH, esc } = NC;
const V = NC.V = {};

/* ---------- Accueil ---------- */
function fresh() {
  if (S.mode === 'ancien') return `<p class="fresh old" id="fresh">${G('warn')}Données de <span class="mono">18:02</span></p>`;
  if (S.mode === 'horsligne') return `<p class="fresh old" id="fresh">${G('offline')}Hors ligne · dernier état connu à <span class="mono">18:02</span></p>`;
  return `<p class="fresh" id="fresh">${G('live')}En direct · <span class="mono">jeudi 18:10</span></p>`;
}
function verdict() {
  const t = NC.todos();
  if (!t.length) return `${fresh()}<h1 class="verdict calm" tabindex="-1">Tout tourne</h1>`;
  return `${fresh()}<div class="v-row"><h1 class="verdict" tabindex="-1"><span class="v-n">${t.length}</span> à traiter</h1><button class="rbtn more" data-a="more" data-id="todo" aria-label="Actions sur les éléments à traiter">${I('dots')}</button></div>`;
}
function slider() {
  return `<div class="slide" data-slide>
    <span class="slide-fill"></span><span class="slide-l" aria-hidden="true">Glisser pour approuver</span>
    <span class="slide-ch" aria-hidden="true"><i></i><i></i><i></i></span>
    <button class="slide-k" data-w="1" aria-label="Glisser pour approuver ea67dc90 (Entrée ouvre la confirmation)">${I('arrow')}</button></div>`;
}
NC.slider = slider;
function todoCards() {
  return NC.todos().map((k) => {
    const sel = NC.isDesk() && (S.sel === k || S.sel === 'm:' + k) ? ' is-sel' : '';
    if (k === 'eval') return `<article class="card todo${sel}" id="todo-eval">
      <div class="c-head">${NC.pastille('failed', 'p-fail')}<div class="c-ht">
        <div class="c-tr"><button class="c-title" data-a="open" data-id="eval">Éval it5 carte Monde</button><span class="c-time">il y a 30 min</span></div>
        <p class="c-st">${NC.stw('failed', 'Échouée', 'w-fail')}<span>cloud-ovh-1 · <span class="mono">3 sur 3</span></span></p></div></div>
      <p class="cause cause-fail">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
      ${NC.fixBtn()}
      ${S.retryErr ? `<p class="err" role="alert">${G('failed')}<span>Relance refusée : le serveur ne répond pas</span></p>` : ''}
      <div class="acts"><button class="pill ac" data-a="retry" data-w="1">${I('retry')}${S.retryErr ? 'Réessayer' : 'Relancer'}</button>${NC.more('eval')}</div></article>`;
    if (k === 'pcsalon') return `<article class="card todo${sel}" id="todo-pcsalon">
      <div class="c-head">${NC.pastille('offline', 'p-neutral')}<div class="c-ht">
        <div class="c-tr"><button class="c-title" data-a="open" data-id="m:pcsalon">PC salon</button><span class="c-time">vue il y a 26 h</span></div>
        <p class="c-st">${NC.stw('offline', 'Hors ligne')}<span>Moteur absent</span></p></div></div>
      <p class="cause">Installation du moteur interrompue à «&nbsp;Collecting torch&nbsp;»</p>
      <div class="acts"><button class="pill glass" style="flex:1" data-a="open" data-id="m:pcsalon">Voir la machine</button>${NC.more('pcsalon')}</div></article>`;
    return `<article class="card todo" id="todo-version">
      <div class="c-head">${NC.pastille('pending', 'p-ac')}<div class="c-ht">
        <div class="c-tr"><button class="c-title" data-a="layer" data-k="approve">Version <span class="mono">ea67dc90</span></button></div>
        <p class="c-st">${NC.stw('pending', 'À approuver')}<span>En essai sur MSI</span></p></div></div>
      <div class="acts">${slider()}${NC.more('version')}</div></article>`;
  }).join('');
}
NC.hero = (mode) => {
  const st = S.ppo, home = mode === 'home', desk = mode === 'desk';
  const size = desk ? 168 : home ? 124 : 132, stroke = desk ? 18 : 15;
  return `<article class="hero hero-${mode}" ${home ? 'data-a="open" data-id="ppo"' : ''}>
    <div class="h-top">${NC.ring(size, stroke, .71, `<span class="ring-n">71<small> %</small></span><span class="ring-s mono">212/300</span>`)}
      <div class="h-r">${home ? '<h3 class="h-t">Entraînement PPO it5</h3>' : ''}
        <p class="h-st">${G(NC.ppoGlyph())}${NC.ppoWord()} · MSI</p>
        <span class="k">Fin vers</span><b class="h-end">${st === 'running' ? '18:47' : '–'}</b></div></div>
    <div class="h-band"><div class="hb-l"><span class="k">Taux de victoire</span><b>0,59</b></div>${NC.curve(desk ? 250 : 140, 56)}<div class="hb-r"><span class="k">Meilleur</span><b>0,62</b></div></div>
    ${home ? `<div class="h-acts">
      ${NC.qa(st === 'running' ? 'pause' : 'play', st === 'running' ? 'Suspendre' : 'Reprendre', 'ppo-toggle', st === 'cancelled' ? 'disabled' : 'data-w="1"')}
      ${NC.qa('chart', 'Métriques', 'open', 'data-id="ppo" data-t="metriques"')}${NC.qa('journal', 'Journal', 'open', 'data-id="ppo" data-t="journal"')}${NC.qa('expand', 'Ouvrir', 'open', 'data-id="ppo" data-t="resume"')}
    </div>` : ''}</article>`;
};
NC.tiles = (ids = NC.machines(), withFav = false) => ids.length ? `<div class="tiles">${ids.map((id) => {
  const st = S.m[id];
  const right = st === 'offline' || st === 'stopping' ? `<button class="pill glass xs" data-a="open" data-id="m:${id}" aria-label="Voir ${MACH[id].name}">Voir</button>` : NC.sw(id);
  return `<article class="card tile pc ${S.sel === 'm:' + id && NC.isDesk() ? 'is-sel' : ''}">
    <div class="t-top">${S.mode === 'horsligne' ? NC.stw('offline', 'Inconnu') : NC.stw(GLYPH[st], WORD[st], st === 'busy' ? 'w-ac' : '')}${right}</div>
    <div class="t-name-row"><button class="t-name" data-a="open" data-id="m:${id}">${MACH[id].name}</button>${withFav ? NC.mstar(id) : ''}</div>
    <p class="t-why">${S.mode === 'horsligne' ? 'depuis 18:02' : NC.comp(id)}</p></article>`;
}).join('')}</div>` : NC.empty('Aucune machine pour ce filtre');
NC.mstar = (id) => `<button class="star" data-a="mfav" data-id="${id}" data-act="fav" aria-pressed="${!!S.mfav[id]}" aria-label="Favori : ${MACH[id].name}">${I('star')}</button>`;
/* PC : une ligne par machine avec jauges processeur, mémoire, GPU */
NC.machineRows = (ids) => ids.length ? `<div class="card list">${ids.map((id) => {
  const st = S.m[id], M = MACH[id], off = S.mode === 'horsligne';
  const g = (M.perf || []).filter((p) => ['Processeur', 'Mémoire', 'GPU'].includes(p[0]));
  return `<div class="mrow pc ${S.sel === 'm:' + id ? 'is-sel' : ''}" data-a="open" data-id="m:${id}">
    <div class="mrow-h">${NC.pastille(off ? 'offline' : GLYPH[st], st === 'busy' && !off ? 'p-ac' : 'p-neutral')}<button class="mr-t" data-a="open" data-id="m:${id}"><b>${M.name}</b><span>${off ? 'Inconnu · depuis 18:02' : WORD[st] + ' · ' + NC.comp(id)}</span></button>
      ${st === 'offline' || st === 'stopping' ? '' : NC.sw(id)}${NC.mstar(id)}</div>
    ${st === 'offline' || off || !g.length ? `<p class="k mrow-g">Aucune mesure récente</p>` : `<div class="mrow-g">${g.map((p) => `<span class="mg"><span class="k">${p[0]}</span><i class="gauge" style="--v:${p[1]}"></i><b class="mono">${p[2]}</b></span>`).join('')}</div>`}</div>`;
}).join('')}</div>` : NC.empty('Aucune machine pour ce filtre');
V.accueil = (desk) => {
  if (S.loadingUntil > Date.now()) return NC.skeleton();
  const sel = desk && S.sel === 'ppo', n = NC.queued();
  return `${verdict()}
  <div class="todo-list">${todoCards()}</div>
  <div class="sec-h"><h2>En cours</h2></div>
  ${desk ? `<button class="card drun ${sel ? 'is-sel' : ''}" data-a="open" data-id="ppo">${NC.ring(58, 8, .71, '<span class="ring-n xs">71</span>', false)}
      <span class="mr-t"><b>Entraînement PPO it5</b><span>${NC.ppoWord()} · MSI · fin vers <span class="mono">18:47</span></span></span><span class="drun-v">0,59</span>${I('chev', 'chev')}</button>` : NC.hero('home')}
  <div class="card qrow" data-a="go" data-v="taches" data-t="ready">${NC.pastille('queue', 'p-neutral')}<button class="mr-t" data-a="go" data-v="taches" data-t="ready" style="text-align:left"><b><span class="mono">${n}</span> en file</b><span>Éval it5 lot 1, 2 et 3${S.evalState === 'queued' ? ', carte Monde' : ''} · ${S.engine.cloud === 'ok' ? 'partent sur cloud-ovh-1' : 'attendent le moteur réparé'}</span></button>${S.engine.cloud === 'broken' ? `<button class="pill glass xs" data-a="layer" data-k="engine" data-id="cloud" data-w="1" aria-label="Réparer le moteur de cloud-ovh-1">Réparer</button>` : I('chev', 'chev')}</div>
  <div class="sec-h"><h2>Machines</h2><span class="sec-m">${NC.onlineLabel()}</span></div>
  ${NC.tiles()}`;
};

/* ---------- Tâches ---------- */
NC.taskRow = (t) => { const st = NC.taskState(t);
  return NC.row({ g: NC.TASK_GLYPH[st], gc: st === 'failed' ? 'p-fail' : st === 'running' ? 'p-ac' : 'p-neutral', title: t.name,
    sub: `${NC.stw(NC.TASK_GLYPH[st], NC.TASK_WORD[st], st === 'failed' ? 'w-fail' : '')} · ${NC.taskLine(t)}`, act: `data-a="open" data-id="${t.id}"`, sel: NC.isDesk() && S.sel === t.id,
    end: `<button class="star" data-a="fav" data-id="${t.id}" aria-pressed="${!!S.fav[t.id]}" aria-label="Favori : ${esc(t.name)}">${I('star')}</button>` }); };
NC.expGroups = (all) => `<p class="sr-g" style="margin-top:16px">Expérience it5</p><div class="card list">${NC.row({ g: 'pilot', title: 'Expérience it5', sub: `${({ running: 'En cours', paused: 'En pause', cancelled: 'Annulée' })[S.expState || 'running']} · priorité ${(S.expPrio || 'Normale').toLowerCase()}`, act: 'data-a="open" data-id="x:it5"', sel: NC.isDesk() && S.sel === 'x:it5' }).replace(NC.G('pilot'), NC.I('pilot'))}${all.filter((t) => NC.EXP_TASKS.includes(t.id)).map(NC.taskRow).join('')}</div>
  <p class="sr-g" style="margin-top:16px">Sans expérience</p><div class="card list">${all.filter((t) => !NC.EXP_TASKS.includes(t.id)).map(NC.taskRow).join('')}</div>`;
V.taches = () => {
  const all = NC.allTasks();
  const g = NC.GROUPS.find((x) => x[0] === S.group);
  const counts = NC.GROUPS.map(([k, l, f]) => [k, l, all.filter((t) => f(NC.taskState(t), t)).length]);
  const list = all.filter((t) => g[2](NC.taskState(t), t)).sort((a, b) => (S.fav[b.id] ? 1 : 0) - (S.fav[a.id] ? 1 : 0));
  const emptyTxt = { follow: 'Rien à suivre', running: 'Rien en cours', ready: 'Rien en file', failed: 'Aucun échec', done: 'Rien de terminé', fav: 'Aucun favori', all: 'Aucune tâche' }[S.group];
  return `${NC.pageHead('Tâches', NC.plural(all.length, 'tâche', 'tâches'))}${NC.oldBanner()}
  <button class="pill ac big lead-btn" id="nt" data-a="layer" data-k="newtask" data-w="1">${I('plus')}Créer une tâche</button>
  ${NC.seg(counts, S.group, 'group', 'Regroupements', true).replace('class="seg"', 'class="seg" id="grp"')}
  ${S.group === 'exp' ? NC.expGroups(all) : list.length ? `<div class="card list" style="margin-top:12px">${list.map((t) => {
    const st = NC.taskState(t);
    return NC.row({ g: NC.TASK_GLYPH[st], gc: st === 'failed' ? 'p-fail' : st === 'running' ? 'p-ac' : 'p-neutral', title: t.name,
      sub: `${NC.stw(NC.TASK_GLYPH[st], NC.TASK_WORD[st], st === 'failed' ? 'w-fail' : '')} · ${NC.taskLine(t)}`, act: `data-a="open" data-id="${t.id}"`,
      sel: NC.isDesk() && S.sel === t.id,
      end: `<button class="star" data-a="fav" data-id="${t.id}" aria-pressed="${!!S.fav[t.id]}" aria-label="Favori : ${esc(t.name)}">${I('star')}</button>` });
  }).join('')}</div>` : `<div style="margin-top:12px">${NC.empty(emptyTxt)}</div>`}`;
};

/* ---------- Machines ---------- */
V.machines = (desk) => {
  const ms = NC.machines();
  const F = [['all', 'Toutes', () => true], ['online', 'En ligne', (id) => S.m[id] !== 'offline'], ['busy', 'Occupées', (id) => S.m[id] === 'busy'], ['offline', 'Hors ligne', (id) => S.m[id] === 'offline'], ['fav', 'Favoris', (id) => !!S.mfav[id]]];
  const f = F.find((x) => x[0] === S.mview), ids = ms.filter(f[2]);
  return `${NC.pageHead('Machines', NC.onlineLabel())}${NC.oldBanner()}
  <button class="card add" id="am" data-a="layer" data-k="add" data-w="1"><span class="add-i">${I('plus')}</span><span>Ajouter un ordinateur</span>${I('chev', 'chev')}</button>
  <section class="card upd">
    <div class="upd-h"><h2>À mettre à jour</h2><span class="sec-m">2 machines</span></div>
    <div class="upd-r"><span class="mr-t"><b>Portable Aubin</b><span>Agent <span class="mono">3.2</span> · ${S.updating.portable ? 'Mise à jour demandée' : 'Mise à jour 3.3 disponible'}</span></span><button class="pill ac sm" data-a="upd" data-id="portable" data-w="1" ${S.updating.portable ? 'disabled' : ''}>${I('update')}Mettre à jour</button></div>
    <div class="upd-r"><span class="mr-t"><b>PC salon</b><span>Agent <span class="mono">1.8</span> · ${S.updating.pcsalon ? 'Mise à jour à la reconnexion' : 'Agent trop ancien'}</span></span><button class="pill glass sm" data-a="upd" data-id="pcsalon" data-w="1" ${S.updating.pcsalon ? 'disabled' : ''}>Mettre à jour</button></div>
    ${NC.sw2(S.autoUpdate, 'autoupd', '', 'Mise à jour automatique').replace('class="sw-line"', 'class="sw-line upd-r" id="auauto"')}
  </section>
  <div class="sec-h"><h2>Toutes</h2></div>
  ${NC.seg(F.map(([k, l, fn]) => [k, l, ms.filter(fn).length]), S.mview, 'mview', 'Filtre des machines', true)}
  <div style="margin-top:12px">${desk ? NC.machineRows(ids) : NC.tiles(ids, true)}</div>
  <div class="sec-h"><h2>Révoquées</h2></div>
  ${S.revoked.length ? `<div class="card list">${S.revoked.map((id) => `<div class="row">${NC.pastille('offline', 'p-neutral')}<span class="mr-t"><b>${MACH[id].name}</b><span>Révoquée à <span class="mono">18:10</span></span></span><button class="pill glass xs" data-a="reauth" data-id="${id}" data-w="1">Réautoriser</button></div>`).join('')}</div>`
    : `<div class="card empty mute"><p>Aucune</p></div>`}`;
};

/* ---------- Résultats ---------- */
function evalCard(e) {
  return `<button class="card ev ${NC.isDesk() && S.sel === e.id ? 'is-sel' : ''}" data-a="open" data-id="${e.id}">
    <span class="ev-h"><b>${e.name}</b><span class="k">${e.when}</span></span>
    <span class="ev-big"><strong>${e.pct} %</strong><span class="k">${e.k}/${e.n} victoires · ${e.ci[0]} à ${e.ci[1]} %</span></span>
    ${e.diff ? `<span class="bars">${e.diff.map(([l, v]) => `<span class="bar-r"><span>${l}</span><i style="--v:${v / 16}"></i><b class="mono">${v}/16</b></span>`).join('')}</span>` : ''}
  </button>`;
}
V.resultats = () => {
  const tabs = [['evals', 'Évaluations'], ['duels', 'Duels'], ['parties', 'Parties'], ['modeles', 'Modèles']];
  let body = '';
  if (S.rview) {
    const back = `<div class="sub-h"><button class="rbtn" data-a="rview" data-t="" aria-label="Retour aux résultats">${I('back')}</button><h2 class="pg-t" style="font-size:28px">${({ classement: 'Classement', courbes: 'Courbes', carnet: 'Carnet' })[S.rview]}</h2></div>`;
    if (S.rview === 'classement') {
      const ranked = [...NC.EVALS].sort((a, b) => b.pct - a.pct);
      body = back + NC.seg([['ligue', 'Ligue'], ['champions', 'Champions'], ['cout', 'Qualité et coût']], S.ctab, 'ctab', 'Classement') + (S.ctab === 'champions'
        ? `<div class="card list" style="margin-top:12px"><div class="row">${NC.pastille('done', 'p-ac')}<span class="mr-t"><b>Professeur</b><span>Champion actuel · ${ranked[0].pct} % (${ranked[0].ci[0]} à ${ranked[0].ci[1]} %)</span></span></div></div>`
        : S.ctab === 'cout' ? `<div class="card list" style="margin-top:12px">${ranked.map((e) => `<div class="row"><span class="mr-t"><b>${e.name.replace('Éval ', '')}</b><span>${e.pct} % pour <span class="mono">${e.n}</span> parties · ${e.machine}</span></span></div>`).join('')}</div>`
        : `<div class="card list" style="margin-top:12px">${ranked.map((e, i) => `<div class="row"><span class="pst p-neutral mono rank">${i + 1}</span><span class="mr-t"><b>${e.name.replace('Éval ', '')}</b><span>${e.k}/${e.n} · ${e.ci[0]} à ${e.ci[1]} %</span></span><b class="drun-v">${e.pct} %</b></div>`).join('')}</div>`);
    }
    if (S.rview === 'courbes') body = back + `<div class="hero hero-plot" style="margin-top:12px"><p class="k">Taux de victoire · Entraînement PPO it5</p>${NC.curve(NC.isDesk() ? 560 : 320, 190, true)}</div>`;
    if (S.rview === 'carnet') body = back + `<div class="card list" style="margin-top:12px">${NC.HISTORY.map(([k, w, g]) => `<div class="row">${NC.pastille(g, 'p-neutral')}<span class="mr-t"><b>Expérience ${k}</b><span>${w}</span></span></div>`).join('')}</div>`;
    return `${NC.pageHead('Résultats')}${body}`;
  }
  if (S.rtab === 'evals') body = `<div class="stack" style="margin-top:12px">${NC.EVALS.map(evalCard).join('')}</div>`;
  if (S.rtab === 'duels') body = `<div class="stack" style="margin-top:12px">
    <button class="card ev ${NC.isDesk() && S.sel === 'r:duel' ? 'is-sel' : ''}" data-a="open" data-id="r:duel"><span class="ev-h"><b>Professeur contre aléatoire</b><span class="k">18:08</span></span>
      <span class="duel-v">Professeur meilleur</span><span class="k">60 paires · p &lt; 0,001</span>
      <span class="duel-n"><span><span class="k">Professeur gagne</span><b>52</b></span><span><span class="k">Aléatoire gagne</span><b>17</b></span></span></button>
    <button class="card ev ${NC.isDesk() && S.sel === 'r:d1' ? 'is-sel' : ''}" data-a="open" data-id="r:d1"><span class="ev-h"><b>Expérience D1 · it4 contre it3</b><span class="k">NorthAmerica</span></span>
      <span class="duel-v">it4 meilleur</span>
      <span class="duel-n"><span><span class="k">it4</span><b>24,4 %</b><span class="k">263/1 080</span></span><span><span class="k">it3</span><b>14,3 %</b><span class="k">154/1 080</span></span></span></button></div>`;
  if (S.rtab === 'parties') body = `${NC.seg([['replays', 'Replays', 4], ['tournois', 'Tournois', 0], ['direct', 'Direct', 0]], S.ptab, 'ptab', 'Parties')}
    ${S.ptab === 'tournois' ? `${NC.empty('Aucun tournoi')}<button class="pill ac big" style="margin-top:12px" data-a="layer" data-k="tournoi" data-w="1">${I('plus')}Créer le tournoi</button>`
      : S.ptab === 'direct' ? NC.empty('Aucune partie en direct', 'live')
      : `<div class="card list" style="margin-top:12px">${[1, 2, 3, 4].map((p) => NC.row({ g: 'play', title: `Replay A/B it4 contre it3 · paire ${p}`, sub: 'Image par image · MSI', act: `data-a="layer" data-k="replay" data-id="${p}"` }).replace(NC.G('play'), NC.I('play'))).join('')}</div>`}`;
  if (S.rtab === 'modeles') {
    const f = [['ckpt', 'Checkpoints'], ['data', 'Jeux de données'], ['trace', 'Traces']];
    body = `${NC.seg(f, S.mfilter, 'mfilter', 'Type d\'artefact')}<div class="card list" style="margin-top:12px">${NC.ARTEFACTS.filter((a) => a.kind === S.mfilter).map((a) => NC.row({ g: 'done', title: `<span class="mono">${a.name}</span>`, sub: a.sub + (S.pins[a.id] ? ' · épinglé' : ''), act: `data-a="open" data-id="${a.id}"`, sel: NC.isDesk() && S.sel === a.id,
      end: `<button class="star" data-a="pin" data-id="${a.id}" data-w="1" aria-pressed="${!!S.pins[a.id]}" aria-label="Épingler ${a.name}">${I('pin')}</button>` })).join('')}</div>`;
  }
  return `${NC.pageHead('Résultats')}
  <button class="pill ac big lead-btn" data-a="layer" data-k="newtask" data-id="eval" data-w="1">${I('flask')}Créer une évaluation</button>
  <div style="display:flex;gap:8px;align-items:center;margin-top:14px">${NC.seg(tabs, S.rtab, 'rtab', 'Vues des résultats').replace('class="seg"', 'class="seg" style="margin:0;flex:1;min-width:0"')}<button class="rbtn more" data-a="layer" data-k="rviews" aria-label="Autres vues">${I('dots')}</button></div>
  ${body}`;
};

/* ---------- Plus ---------- */
V.plus = () => {
  const e = (v, icon, label, state) => `<button class="cr-row" data-a="go" data-v="${v}"><span class="cr-i">${I(icon)}</span><span>${label}</span><span class="row-v">${state}</span>${I('chev', 'chev')}</button>`;
  const appr = S.version === 'pending' ? '1 à approuver' : 'À jour';
  return `${NC.pageHead('Plus')}
  <div class="plus-group" style="margin-top:16px"><p class="sr-g">Code et automatisme</p><div class="card cr-list">${e('versions', 'branch', 'Versions du code', appr)}${e('pilotage', 'pilot', 'Pilotage automatique', NC.PILOT[S.pilot])}</div></div>
  <div class="plus-group"><p class="sr-g">Surveillance</p><div class="card cr-list">${e('journaux', 'journal', 'Journaux', NC.plural(NC.LOGS.length, 'événement', 'événements'))}${e('diagnostics', 'pulse', 'Diagnostics', '1 point à surveiller')}</div></div>
  <div class="plus-group"><p class="sr-g">Données et accès</p><div class="card cr-list">${e('stockage', 'storage', 'Stockage et publication', '275 Ko sur 5 Go')}${e('acces', 'key', 'Accès et jetons', S.mode === 'lecture' ? 'Lecture seule' : 'Administrateur')}</div></div>
  <div class="plus-group"><p class="sr-g">Outils et réglages</p><div class="card cr-list">${e('atelier', 'tool', 'Atelier', '5 pages')}${e('preferences', 'sliders', 'Préférences', 'Thème ' + NC.THEMES[NC.pref()][1].toLowerCase())}</div></div>
  <div class="plus-group"><div class="card cr-list"><button class="cr-row logout" data-a="layer" data-k="logout"><span class="cr-i">${I('logout')}</span><span>Se déconnecter</span></button></div></div>`;
};
NC.PILOT = { off: 'Arrêté', dry: 'Propose seulement', auto: 'Automatique' };
V.versions = () => {
  const appr = S.version === 'approved';
  return `${NC.subHead('Versions du code')}
  <div class="stack" style="margin-top:14px">
  ${S.version === 'pending' ? `<article class="card todo"><div class="c-head">${NC.pastille('pending', 'p-ac')}<div class="c-ht"><div class="c-tr"><b class="c-title"><span class="mono">ea67dc90</span></b><span class="c-time">17 déc. 15:38</span></div>
    <p class="c-st">${NC.stw('pending', 'À approuver')}<span>En essai sur MSI</span></p></div></div>
    <p class="cause">Depuis <span class="mono">16:05</span> · Signature vérifiée · essai : 1 tâche réussie, 0 échec</p><div class="acts">${slider()}${NC.more('version')}</div></article>`
    : S.revokedVersions.includes('ea67dc90') ? '' : `<article class="card todo"><div class="c-head">${NC.pastille('done', 'p-neutral')}<div class="c-ht"><b class="c-title"><span class="mono">ea67dc90</span></b><p class="c-st">${NC.stw('done', appr ? 'Approuvée' : 'En essai')}<span>${appr ? 'toutes les machines' : 'reportée'}</span></p></div></div></article>`}
  ${S.revokedVersions.includes('d4865a22') ? '' : `<article class="card todo"><div class="c-head">${NC.pastille('done', 'p-neutral')}<div class="c-ht"><b class="c-title"><span class="mono">d4865a22</span></b><p class="c-st">${NC.stw('done', appr ? 'Remplacée' : 'Approuvée')}<span>${appr ? 'par ea67dc90' : 'toutes les machines'}</span></p></div></div></article>`}
  </div>
  <section class="zone"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list">
    ${['ea67dc90', 'd4865a22'].filter((v) => !S.revokedVersions.includes(v)).map((v) => `<button class="cr-row" data-a="layer" data-k="revoke-v" data-id="${v}" data-w="1"><span class="cr-i">${I('close')}</span><span>Révoquer <span class="mono">${v}</span></span></button>`).join('')}</div></section>`;
};
V.pilotage = () => `${NC.subHead('Pilotage automatique')}
  <p class="sr-g" style="margin-top:18px">Mode</p>
  <div class="card radios" id="pmode" role="radiogroup" aria-label="Mode du pilotage">${Object.entries(NC.PILOT).map(([k, l]) => `<button class="radio" role="radio" aria-checked="${S.pilot === k}" data-a="pilot" data-t="${k}" data-w="1"><span class="r-dot"></span><span class="mr-t"><b>${l}</b></span></button>`).join('')}</div>
  <div class="tools"><button class="pill glass" data-a="pilot-pause" data-w="1">${I(S.pilotPaused ? 'play' : 'pause')}${S.pilotPaused ? 'Reprendre' : 'Mettre en pause'}</button><button class="pill glass" data-a="toast" data-msg="Observation lancée à 18:10">${I('search')}Observer maintenant</button></div>
  <div class="sec-h"><h2>Propositions</h2><span class="sec-m">1</span></div>
  <div class="card list">${NC.row({ g: 'warn', gc: 'p-warn', title: 'Machine libre malgré du travail prêt', sub: 'cloud-ovh-1 est libre alors que 3 tâches sont en file : aucune tâche compatible', act: 'data-a="open" data-id="m:cloud"' })}</div>
  <div class="sec-h"><h2>Décisions enregistrées</h2></div>${NC.empty('Aucune décision enregistrée')}
  <div class="sec-h"><h2>Reste à calculer</h2></div>${NC.kv([['Évaluations', '<span class="mono">384</span> parties'], ['Synthétique', '<span class="mono">60</span> secondes'], ['Budget', '<span class="mono">6</span> actions par heure']])}`;
V.journaux = () => {
  const lv = [['tous', 'Tous'], ['info', 'Info'], ['avert', 'Avertissements'], ['erreur', 'Erreurs']];
  const qn = NC.norm(S.lq), sel = (id, label, opts, cur) => `<label class="fld"><span>${label}</span><select id="${id}" class="log-f ${cur === opts[0] ? 'dflt' : ''}">${opts.map((o) => `<option ${o === cur ? 'selected' : ''}>${o}</option>`).join('')}</select></label>`;
  const rows = NC.LOGS.filter((l) => (S.lfilter === 'tous' || l[1] === S.lfilter) && (!qn || NC.norm(l[2] + ' ' + l[3]).includes(qn))
    && (S.ltype === 'Tous' || (S.ltype === 'Tâches') === /«|Entraînement/.test(l[2])) && (S.lmach === 'Toutes' || l[3] === S.lmach));
  return `${NC.subHead('Journaux', NC.plural(NC.LOGS.length, 'événement', 'événements'))}
  <label class="sr-field" style="margin-top:14px">${I('search')}<input id="log-q" type="search" placeholder="Rechercher dans les journaux" aria-label="Rechercher dans les journaux" value="${esc(S.lq)}"></label>
  <div class="seg-scroll">${NC.seg(lv, S.lfilter, 'lfilter', 'Niveau')}</div>
  <div class="fld-row fld-3">${sel('lf-per', 'Période', ['Aujourd\'hui', '24 h', '7 jours'], S.lper)}${sel('lf-type', 'Type', ['Tous', 'Tâches', 'Machines'], S.ltype)}${sel('lf-mach', 'Machine', ['Toutes', 'MSI', 'cloud-ovh-1', 'Portable Aubin', 'PC salon'], S.lmach)}</div>
  <div class="tools"><button class="pill glass sm" data-a="log-live" aria-pressed="${!!S.lpause}">${I(S.lpause ? 'play' : 'pause')}${S.lpause ? 'Reprendre le direct' : 'Pause du direct'}</button><button class="pill glass sm" data-a="log-export">${I('download')}Exporter</button></div>
  ${S.lpause ? `<p class="banner" role="status">${G('paused')}Direct en pause</p>` : ''}
  <div id="log-list" style="margin-top:12px">${rows.length ? `<ol class="card log">${rows.map(([t, l, m, w]) => `<li><span class="mono">${t}</span>${NC.G(NC.LEVEL[l][1], NC.LEVEL[l][2])}<span><b style="font-weight:650">${m}</b><br><span class="k">${NC.LEVEL[l][0]} · ${w}</span></span></li>`).join('')}</ol>` : NC.empty('Aucun événement pour ces filtres')}</div>
  <button class="pill glass big" style="margin-top:12px" data-a="toast" data-msg="Aucun événement plus ancien">Plus ancien</button>`;
};
V.stockage = () => `${NC.subHead('Stockage et publication')}
  <div class="card" style="padding:16px;margin-top:14px"><p class="k">Utilisé</p><p class="diag-v" style="margin-top:4px">275 Ko <span class="pg-n">sur 5 Go</span></p><span class="gauge big" style="--v:.0001;margin-top:12px"></span></div>
  ${NC.kv([['Traces', '<span class="mono">4</span>'], ['Évaluations', '<span class="mono">3</span>'], ['Checkpoint', '<span class="mono">ckpt_latest.pt</span>'], ['Jeu de données', '<span class="mono">demos.npz</span>']])}
  <div class="sec-h"><h2>Publication</h2></div>
  <div class="card list">${NC.row({ g: 'done', title: 'GitHub public', sub: 'Identifiants opaques seulement', act: 'data-a="toast" data-msg="Publication lancée"', chev: false, end: `<button class="pill glass xs" data-a="toast" data-msg="Publication lancée" data-w="1">Publier</button>` })}</div>
  <section class="zone"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list"><button class="cr-row" data-a="layer" data-k="purge" data-w="1"><span class="cr-i">${I('archive')}</span><span>Lancer le ménage</span></button></div></section>`;
V.acces = () => {
  const act = S.tokens.filter((t) => t.state === 'active'), rev = S.tokens.filter((t) => t.state === 'revoked');
  const code = (t) => S.shown[t.code] ? t.code : t.code.slice(0, 5) + '••••-••••';
  return `${NC.subHead('Accès et jetons')}
  ${NC.kv([['Rôle de cette session', S.mode === 'lecture' ? 'Lecture seule' : 'Administrateur']])}
  <button class="pill ac big lead-btn" data-a="layer" data-k="add" data-w="1">${I('laptop')}Ajouter un ordinateur</button>
  <div class="sec-h"><h2>Jetons d'enrôlement</h2><span class="sec-m">démonstration</span></div>
  ${act.length ? `<div class="card list">${act.map((t) => `<div class="row">${NC.pastille('pending', 'p-neutral').replace(NC.G('pending'), NC.I('key'))}<span class="mr-t"><b class="mono">${code(t)}</b><span>${t.used.length ? 'Utilisé par ' + t.used.join(', ') : 'Non utilisé'}</span></span><button class="pill glass xs" data-a="tok-show" data-id="${t.code}" aria-pressed="${!!S.shown[t.code]}">${S.shown[t.code] ? 'Masquer' : 'Afficher'}</button></div>`).join('')}</div>` : NC.empty('Aucun jeton actif')}
  ${rev.length ? `<div class="sec-h"><h2>Jetons révoqués</h2></div><div class="card list">${rev.map((t) => `<div class="row">${NC.pastille('offline', 'p-neutral')}<span class="mr-t"><b class="mono">${t.code.slice(0, 5)}••••-••••</b><span>Révoqué à <span class="mono">18:10</span></span></span><button class="pill glass xs" data-a="tok-reauth" data-id="${t.code}" data-w="1">Réautoriser</button></div>`).join('')}</div>` : ''}
  ${act.length ? `<section class="zone"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list">${act.map((t) => `<button class="cr-row" data-a="layer" data-k="revoke-token" data-id="${t.code}" data-w="1"><span class="cr-i">${I('close')}</span><span>Révoquer <span class="mono">${t.code.slice(0, 9)}</span></span></button>`).join('')}</div></section>` : ''}`;
};
V.diagnostics = () => `${NC.subHead('Diagnostics')}
  <p class="diag-v">${NC.G('warn', 'w-warn')} 1 point à surveiller</p>
  <div class="tools"><button class="pill glass" data-a="toast" data-msg="Tests relancés : 1 point à surveiller">${I('retry')}Relancer les tests</button><button class="pill glass" data-a="toast" data-msg="Rapport copié">${I('copy')}Copier le rapport</button></div>
  ${NC.DIAG.map(([g, rows]) => `<div class="sec-h"><h2>${g}</h2></div><div class="card list">${rows.map(([t, s, d]) => `<div class="row">${NC.pastille(s === 'ok' ? 'done' : 'warn', s === 'ok' ? 'p-neutral' : 'p-warn')}<span class="mr-t"><b>${t}</b><span>${NC.stw(s === 'ok' ? 'done' : 'warn', s === 'ok' ? 'Réussi' : 'À surveiller', s === 'ok' ? '' : 'w-warn')} · ${d}</span></span></div>`).join('')}</div>`).join('')}`;
V.atelier = () => `${NC.subHead('Atelier', '5 pages')}
  <div class="card cr-list" style="margin-top:14px">${NC.ATELIER.map(([v, l, ic]) => `<button class="cr-row" data-a="go" data-v="${v}"><span class="cr-i">${I(ic)}</span><span>${l}</span>${I('chev', 'chev')}</button>`).join('')}</div>`;
V.campagnes = () => `${NC.subHead('Campagnes')}<button class="pill ac big lead-btn" data-a="layer" data-k="campagne" data-w="1">${I('plus')}Nouvelle campagne</button><div style="margin-top:12px">${NC.empty('Aucune campagne', 'flask')}</div>
  <div class="sec-h"><h2>Réglages par défaut</h2></div>${NC.kv(NC.CAMPAIGN.map(([k, v]) => [k, `<span class="mono">${v}</span>`]))}`;
V.calcul = () => `${NC.subHead('Calcul')}<button class="pill ac big lead-btn" data-a="layer" data-k="simuler">${I('pulse')}Simuler</button>
  <div class="card list" style="margin-top:12px">${NC.ORDER.map((id) => `<div class="row">${NC.pastille(GLYPH[S.m[id]], 'p-neutral')}<span class="mr-t"><b>${MACH[id].name}</b><span>${MACH[id].cores} · débits non mesurés</span></span></div>`).join('')}</div>
  <div class="sec-h"><h2>Simulateur de fin estimée</h2></div>${NC.empty('Aucune machine mesurée : fin estimée indisponible', 'free')}`;
V.suivi = () => {
  const c = (s) => NC.LOTS.filter((l) => l[2] === s).length;
  const f = [['tous', 'Tous', NC.LOTS.length], ['ready', 'Proposés', c('ready')], ['running', 'En cours', c('running')], ['done', 'Livrés', c('done')], ['valid', 'Validés', 0]];
  const rows = NC.LOTS.filter((l) => S.lotf === 'tous' || l[2] === S.lotf);
  return `${NC.subHead('Suivi du projet')}${NC.seg(f, S.lotf, 'lotf', 'État des lots', true)}
  ${rows.length ? `<div class="card list lots" style="margin-top:12px">${rows.map(([k, t, s]) => `<div class="row">${NC.pastille(s === 'done' ? 'done' : s === 'running' ? 'running' : 'pending', 'p-neutral')}<span class="mr-t"><b><span class="mono">${k}</span> · ${t}</b><span>${NC.LOT_WORD[s]} · non validé</span></span></div>`).join('')}</div>` : `<div style="margin-top:12px">${NC.empty('Aucun lot validé')}</div>`}
  <div class="sec-h"><h2>Registre des décisions</h2></div>${NC.kv([['Décisions', '<span class="mono">13</span>'], ['Acceptées', '<span class="mono">11</span>'], ['Proposées', '<span class="mono">2</span>']])}`;
};
V.studio = () => `${NC.subHead('Studio', '2 entrées')}
  ${NC.seg([['registre', 'Registre'], ['lignage', 'Lignage'], ['actions', 'Actions'], ['pipelines', 'Pipelines'], ['qualite', 'Qualité des données'], ['export', 'Export et import']], S.stab, 'stab', 'Studio', true)}
  ${NC.studioTab()}<div class="card list" ${S.stab === 'registre' ? '' : 'hidden'} style="margin-top:12px">${[['demos.npz', 'Jeu de données · candidat · MSI · 4 Ko'], ['ckpt_latest.pt', 'Checkpoint · candidat · MSI · 0 Ko']].map(([n, s]) => `<div class="row">${NC.pastille('pending', 'p-neutral')}<span class="mr-t"><b class="mono">${n}</b><span>${s}</span></span></div>`).join('')}</div>`;
V.strategie = () => `${NC.subHead('Stratégie', '10 variantes')}
  <div class="tools"><button class="pill ac" data-a="layer" data-k="valider" data-w="1">${I('check')}Valider le scénario</button><button class="pill glass" data-a="layer" data-k="planifier" data-w="1">${I('branch')}Planifier</button></div>
  <div class="card list" style="margin-top:12px">${NC.VARIANTS.map(([n, c, ref]) => `<div class="row">${NC.pastille(ref ? 'done' : 'pending', ref ? 'p-ac' : 'p-neutral')}<span class="mr-t"><b>${n}</b><span>${ref ? 'Référence' : 'Hypothèse'} · <span class="mono">${c}</span></span></span></div>`).join('')}</div>`;
NC.studioTab = () => ({
  registre: '',
  lignage: `<div class="card list" style="margin-top:12px">${[['ckpt_latest.pt', 'racine · initialisation sans checkpoint'], ['demos.npz', 'racine · aucune entrée déclarée']].map(([n, s2]) => `<div class="row">${NC.pastille('branch', 'p-neutral').replace(NC.G('branch'), NC.I('branch'))}<span class="mr-t"><b class="mono">${n}</b><span>${s2}</span></span></div>`).join('')}</div>`,
  actions: `<div style="margin-top:12px">${NC.empty('Aucune action en cours')}</div>`,
  pipelines: `<div style="margin-top:12px">${NC.empty('Aucun pipeline')}</div>`,
  qualite: `<div style="margin-top:12px">${NC.empty('Aucun contrôle de qualité')}</div>`,
  export: `<div class="tools"><button class="pill glass" data-a="toast" data-msg="Registre exporté (maquette)">${I('download')}Exporter le registre</button><button class="pill ac" data-a="layer" data-k="importer" data-w="1">${I('update')}Vérifier et importer</button></div>`
})[S.stab];
V.preferences = () => `${NC.subHead('Préférences')}
  <p class="sr-g" style="margin-top:18px">Thème</p>
  ${NC.seg(Object.entries(NC.THEMES).map(([k, [ic, l]]) => [k, NC.I(ic) + l]), NC.pref(), 'theme-set', 'Thème').replace(/role="tab"/g, 'role="radio"').replace(/aria-selected/g, 'aria-checked').replace('role="tablist"', 'role="radiogroup"')}
  <div class="card" style="padding:4px 16px;margin-top:14px"><div class="sw-row" style="border:0;margin:0;padding:8px 0"><span>Notifications</span><button class="sw ${S.notif ? 'on' : ''}" role="switch" aria-checked="${S.notif}" data-a="notif" aria-label="Notifications"><span class="sw-k"></span></button></div></div>
  <p class="sr-g" style="margin-top:18px">Densité sur PC</p>
  ${NC.seg([['conf', 'Confortable'], ['dense', 'Compacte']], S.dense ? 'dense' : 'conf', 'dense', 'Densité')}
  <p class="sr-g" style="margin-top:18px">Vues enregistrées</p>
  ${NC.views().length ? `<div class="card list">${NC.views().map((v, i) => `<div class="row">${NC.pastille('done', 'p-neutral').replace(NC.G('done'), NC.I('star'))}<button class="mr-t" data-a="open-view" data-t="${i}"><b>${v.n}</b><span>#${v.h}</span></button><button class="pill glass xs" data-a="del-view" data-t="${i}">Supprimer</button></div>`).join('')}</div>` : NC.empty('Aucune vue enregistrée', 'free')}
  <p class="sr-g" style="margin-top:18px">États de démonstration</p>
  <div class="card radios" role="radiogroup" aria-label="États de démonstration">${NC.STATES.map(([k, l]) => `<button class="radio" role="radio" aria-checked="${NC.curState() === k}" data-a="demo-state" data-t="${k}"><span class="r-dot"></span><span class="mr-t"><b>${l}</b></span></button>`).join('')}</div>`;
NC.curState = () => S.mode !== 'normal' ? S.mode : (S.evalState === 'queued' && S.version === 'approved' && S.pcLater ? 'calme' : 'normal');

/* ---------- Connexion ---------- */
V.connexion = () => `<main class="login">
  <div class="brand"><span class="brand-m"></span>OpenFront SI</div>
  <h1 tabindex="-1">Connexion</h1>
  <form id="login-f" novalidate>
    <label class="fld"><span>Jeton d'accès</span><input id="tok" type="password" name="password" autocomplete="current-password" aria-describedby="tok-err" aria-invalid="${!!S.loginErr}"></label>
    ${S.loginErr ? `<p class="f-err" id="tok-err" role="alert">${G('failed')}Jeton invalide</p>` : '<p id="tok-err" class="vh"></p>'}
    <button class="pill ac big" type="submit">Se connecter</button>
  </form></main>`;
})(window.NC);
