// Direction 9 · Matière et profondeur. Maquette statique : ?ecran=accueil|tache|machines|creer|pc  &theme=clair|sombre  &etat=calme
(function () {
  const q = new URLSearchParams(location.search);
  const ecran = q.get('ecran') || 'accueil';
  const theme = q.get('theme') === 'sombre' ? 'sombre' : 'clair';
  const calme = q.get('etat') === 'calme';
  document.documentElement.dataset.theme = theme;
  document.documentElement.dataset.etat = calme ? 'calme' : 'traiter';

  // ---------- Icônes : un seul style, trait 1,9, bouts arrondis, grille 24 ----------
  const P = {
    home: '<path d="M3.5 10.2 12 3.5l8.5 6.7V19a1.5 1.5 0 0 1-1.5 1.5h-4.2v-5.5H9.2v5.5H5A1.5 1.5 0 0 1 3.5 19z"/>',
    tasks: '<path d="M9 6.5h11M9 12h11M9 17.5h11"/><circle cx="4.6" cy="6.5" r="1.1"/><circle cx="4.6" cy="12" r="1.1"/><circle cx="4.6" cy="17.5" r="1.1"/>',
    laptop: '<rect x="4" y="4.5" width="16" height="11" rx="2"/><path d="M2 19.5h20"/>',
    chart: '<path d="M5 20v-6M12 20V5M19 20v-9"/>',
    more: '<rect x="4" y="4" width="6.5" height="6.5" rx="2"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="2"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="2"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="2"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    refresh: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
    dots: '<circle cx="6" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="18" cy="12" r="1.3"/>',
    chev: '<path d="m9.5 6 6 6-6 6"/>',
    pause: '<path d="M9 5.5v13M15 5.5v13"/>',
    x: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    journal: '<path d="M6.5 3.5h8l4 4v13h-12z"/><path d="M9.5 12h6M9.5 16h6M9.5 8h2.5"/>',
    curve: '<path d="M3.5 17.5l5-6 4 3 8-9"/><path d="M3.5 20.5h17"/>',
    tri: '<path d="M12 4 21 19.5H3z"/><path d="M12 10v4M12 16.8v.2"/>',
    off: '<circle cx="12" cy="12" r="7.5"/><path d="m6.8 6.8 10.4 10.4"/>',
    seal: '<path d="M12 3.2l2.3 1.6 2.8-.1 1 2.6 2.3 1.6-.9 2.6.9 2.6-2.3 1.6-1 2.6-2.8-.1L12 20.8l-2.3-1.6-2.8.1-1-2.6-2.3-1.6.9-2.6-.9-2.6 2.3-1.6 1-2.6 2.8.1z"/><path d="m9.2 12 2 2 3.8-3.8"/>',
    queue: '<path d="M4 7h16M4 12h16M4 17h9"/>',
    run: '<path d="M12 4.5a7.5 7.5 0 1 1-7.5 7.5"/><circle cx="12" cy="12" r="2.2"/>',
    free: '<circle cx="12" cy="12" r="7.5"/>',
    busy: '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="3.2" fill="currentColor"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    laptopPlus: '<rect x="4" y="4.5" width="16" height="11" rx="2"/><path d="M2 19.5h20M12 7.5v5M9.5 10h5"/>',
    flask: '<path d="M9.5 3.5h5M10.5 3.5v6l-5.6 9.4A1.4 1.4 0 0 0 6.1 21h11.8a1.4 1.4 0 0 0 1.2-2.1l-5.6-9.4v-6"/><path d="M7.5 15h9"/>',
    taskPlus: '<rect x="3.5" y="3.5" width="17" height="17" rx="5"/><path d="M12 8.5v7M8.5 12h7"/>',
    archive: '<rect x="3.5" y="4.5" width="17" height="4.5" rx="1.5"/><path d="M5.5 9v9.5a1.5 1.5 0 0 0 1.5 1.5h10a1.5 1.5 0 0 0 1.5-1.5V9M10 13h4"/>',
    elsewhere: '<path d="M4 12h11M11 7l5 5-5 5"/><path d="M20 5v14"/>',
    branch: '<circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="6" r="2.5"/><path d="M6.5 3.5v12M17.5 8.5a8 8 0 0 1-8 8"/>',
    compass: '<circle cx="12" cy="12" r="8.5"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    db: '<ellipse cx="12" cy="6" rx="7.5" ry="2.8"/><path d="M4.5 6v12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8V6M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
    key: '<circle cx="8" cy="15.5" r="4"/><path d="m11 12.5 8.5-8.5M16.5 7l2.5 2.5"/>',
    pulse: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    wrench: '<path d="M14.5 6.2a4 4 0 0 0-5 5L3.8 16.9a1.6 1.6 0 0 0 2.3 2.3l5.7-5.7a4 4 0 0 0 5-5l-2.4 2.4-2.2-.5-.5-2.2z"/>',
    sliders: '<path d="M4 7.5h9M17 7.5h3M4 16.5h3M11 16.5h9"/><circle cx="15" cy="7.5" r="2"/><circle cx="9" cy="16.5" r="2"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="3"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    expand: '<path d="M14 4.5h5.5V10M10 19.5H4.5V14M19.5 4.5l-6 6M4.5 19.5l6-6"/>',
    download: '<path d="M12 4v11M7 10l5 5 5-5M5 19.5h14"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>'
  };
  const I = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;
  const ring = (pct, label, size = 100, sw = 10) => {
    const r = 50 - sw / 2 - 1, c = 2 * Math.PI * r, d = (c * pct / 100).toFixed(1);
    return `<div class="ring" role="img" aria-label="${label}"><svg viewBox="0 0 100 100"><circle class="trk" cx="50" cy="50" r="${r}" fill="none" stroke-width="${sw}"/><circle class="val" cx="50" cy="50" r="${r}" fill="none" stroke-width="${sw}" stroke-linecap="round" stroke-dasharray="${d} ${c.toFixed(1)}"/></svg><div class="lab"><b>${pct}<small> %</small></b></div></div>`;
  };
  // Courbe du taux de victoire (forme illustrative ; seuls 0,59 et le meilleur 0,62 sont des valeurs du jeu de données)
  const pts = [[0, .36], [12, .38], [24, .37], [36, .41], [48, .43], [60, .42], [72, .46], [84, .48], [96, .47], [108, .51], [120, .53], [132, .52], [144, .56], [156, .55], [168, .58], [180, .62], [192, .6], [204, .61], [212, .59]];
  const spark = (w, h) => {
    const x = u => (u / 300 * w).toFixed(1), y = v => (h - (v - .32) / .34 * h).toFixed(1);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + x(p[0]) + ' ' + y(p[1])).join(' ');
    return { d, x, y };
  };
  const state = (tone, icon, word) => `<span class="state ${tone}">${I(icon)}${word}</span>`;

  // ---------- Blocs partagés ----------
  const todo1 = `
    <article class="card todo">
      <div class="todo-head"><span class="sym danger">${I('tri')}</span>
        <div><h3 class="t">Éval it5 carte Monde</h3><p class="meta">${state('danger', 'tri', 'Échouée')}<span>cloud-ovh-1 · il y a 30 min</span></p></div></div>
      <p class="cause">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
      <div class="acts"><a href="?ecran=tache&theme=${theme}" class="btn btn-primary grow press" style="text-decoration:none">${I('refresh')}Relancer</a><button class="btn btn-glass press">Autres actions</button></div>
    </article>`;
  const todo2 = `
    <article class="card todo">
      <div class="todo-head"><span class="sym mute">${I('off')}</span>
        <div><h3 class="t">PC salon</h3><p class="meta">${state('mute', 'off', 'Hors ligne')}<span>vue il y a 26 h</span></p></div></div>
      <p class="cause mute">Installation du moteur interrompue à « Collecting torch »</p>
      <div class="acts"><button class="btn btn-primary grow press">Voir la machine</button><button class="btn btn-glass press">Autres actions</button></div>
    </article>`;
  const todo3 = `
    <article class="card todo">
      <div class="todo-head"><span class="sym info">${I('seal')}</span>
        <div><h3 class="t">Version <span class="rnd">ea67dc90</span></h3><p class="meta">${state('info', 'seal', 'À approuver')}<span>en essai sur 1 machine</span></p></div></div>
      <div class="slide" role="group" aria-label="Glisser pour approuver la version ea67dc90">
        <button class="knob press" aria-label="Approuver ea67dc90">${I('arrow')}</button>
        <span class="lbl">Glisser pour approuver</span>
      </div>
      <div class="acts"><button class="btn btn-glass grow press">Autres actions</button></div>
    </article>`;

  const hero = `
    <article class="card hero">
      <div class="top">
        ${ring(71, 'Progression 71 %')}
        <div style="min-width:0">
          <h3 class="t">Entraînement PPO it5</h3>
          <p class="hrow">${state('teal', 'run', 'En cours')}<span>·</span><span>MSI</span></p>
          <div class="facts">
            <div class="fact"><div class="k">Mises à jour</div><div class="v">212/300</div></div>
            <div class="fact"><div class="k">Fin vers</div><div class="v">18:47</div></div>
          </div>
        </div>
      </div>
      <div class="spark">
        <div><div class="k">Taux de victoire</div><div class="v">0,59</div></div>
        ${(() => { const s = spark(150, 34); return `<svg viewBox="0 0 150 34" preserveAspectRatio="none" aria-hidden="true"><line x1="0" x2="150" y1="${s.y(.62)}" y2="${s.y(.62)}" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/><path d="${s.d}" fill="none" stroke="var(--teal)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${s.x(212)}" cy="${s.y(.59)}" r="3.5" fill="var(--teal)"/></svg>`; })()}
        <div style="text-align:right"><div class="k">Meilleur</div><div class="v" style="font-size:17px">0,62</div></div>
      </div>
      <div class="qa-row">
        <button class="qa press"><span class="orb">${I('pause')}</span><span>Suspendre</span></button>
        <button class="qa press"><span class="orb">${I('curve')}</span><span>Métriques</span></button>
        <button class="qa press"><span class="orb">${I('journal')}</span><span>Journal</span></button>
        <button class="qa press"><span class="orb">${I('expand')}</span><span>Ouvrir</span></button>
      </div>
    </article>
    <button class="card row-link press" style="margin-top:12px">
      <span class="sym mute">${I('queue')}</span>
      <span class="grow"><span class="t">3 en file</span><span class="meta" style="display:block">Éval it5 lots 1, 2 et 3 · attendent le moteur réparé</span></span>
      ${I('chev', 'chev')}
    </button>`;

  const tile = (tone, icon, word, name, meta) => `<button class="card mtile press">${state(tone, icon, word)}<span class="n">${name}</span><span class="meta">${meta}</span></button>`;
  const machinesTiles = `
    <div class="machines-grid">
      ${tile('mute', 'off', 'Hors ligne', 'PC salon', 'vue il y a 26 h')}
      ${tile('amber', 'pause', 'En pause', 'Portable Aubin', 'depuis 14:02')}
      ${tile('teal', 'busy', 'Occupée', 'MSI', 'Entraînement PPO it5')}
      ${tile('mute', 'free', 'Libre', 'cloud-ovh-1', 'aucune tâche compatible')}
    </div>`;

  const dock = (cur, open) => {
    const t = (k, icon, label, extra = '') => `<button class="tab press" ${cur === k ? 'aria-current="page"' : ''}>${I(icon)}<span>${label}</span>${extra}</button>`;
    return `<nav class="dock" aria-label="Navigation">
      ${t('accueil', 'home', 'Accueil', calme ? '' : '<span class="badge" aria-label="3 à traiter">3</span>')}
      ${t('taches', 'tasks', 'Tâches')}
      <button class="tab create ${open ? 'open' : ''}" aria-label="Créer" aria-expanded="${open ? 'true' : 'false'}"><span class="plus">${I('plus')}</span></button>
      ${t('machines', 'laptop', 'Machines')}
      ${t('resultats', 'chart', 'Résultats')}
      ${t('plus', 'more', 'Plus')}
    </nav>`;
  };
  const topbar = mini => `<header class="topbar" id="tb"><span class="mini">${mini}</span>
      <button class="search press">${I('search')}<span>Rechercher</span></button>
      <button class="avatar press" aria-label="Compte Aubin">A</button></header>`;

  const accueilPhone = () => `
    <div class="phone">
      ${topbar(calme ? 'Rien à traiter' : '3 à traiter')}
      <section class="verdict">
        <p class="eyebrow"><span class="live-dot" aria-hidden="true"></span>En direct · jeudi 18:10</p>
        <h1 class="big">${calme ? 'Rien à traiter' : '<span class="num">3</span> à traiter'}</h1>
      </section>
      ${calme ? '' : `<div class="stack">${todo1}${todo2}${todo3}</div>`}
      <section class="section" ${calme ? 'style="margin-top:4px"' : ''}><h2 class="h2">En cours</h2>${hero}</section>
      <section class="section"><h2 class="h2">Machines <span class="count">3 en ligne sur 4</span></h2>${machinesTiles}</section>
    </div>`;

  // ---------- Écrans iPhone ----------
  function accueil() { return accueilPhone() + dock('accueil'); }

  function creer() {
    return `<div class="behind">${accueilPhone()}</div>${dock('accueil', true).replace('class="dock"', 'class="dock over"')}<div class="scrim"></div>
    <section class="sheet create-sheet" role="dialog" aria-label="Créer">
      <div class="grab"></div>
      <div class="sheet-head"><h2>Créer</h2><button class="icon-btn press" aria-label="Fermer">${I('x')}</button></div>
      <div class="qa-row">
        <button class="qa tint press"><span class="orb">${I('taskPlus')}</span><span>Créer une tâche</span></button>
        <button class="qa press"><span class="orb">${I('laptopPlus')}</span><span>Ajouter un ordinateur</span></button>
        <button class="qa press"><span class="orb">${I('flask')}</span><span>Créer une évaluation</span></button>
      </div>
      <button class="search press" style="width:100%">${I('search')}<span>Rechercher une action</span></button>
      <div style="height:84px"></div>
    </section>`;
  }

  function tache() {
    return `<div class="behind">${accueilPhone()}</div><div class="scrim"></div><div class="peek"></div>
    <section class="sheet full" role="dialog" aria-label="Éval it5 carte Monde">
      <div class="grab"></div>
      <div class="sheet-head">
        <button class="icon-btn press" aria-label="Fermer">${I('x')}</button>
        <span style="flex:1"></span>
        <button class="icon-btn press" aria-label="Autres actions">${I('dots')}</button>
      </div>
      <div class="scroll">
        <h1 class="task-title">Éval it5 carte Monde</h1>
        <p>${state('danger', 'tri', 'Échouée')} <span class="meta">· il y a 30 min, 17:40</span></p>
        <div class="seg" role="tablist">
          <button role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button>
        </div>
        <div class="cause-block">
          <div class="k">${I('tri')}Cause</div>
          <p>Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
          <div class="tries"><i></i><i></i><i></i><span style="margin-left:4px">3 tentatives sur 3</span></div>
        </div>
        <div class="kv">
          <div class="r"><span class="k">Machine</span><span class="v">cloud-ovh-1 ${I('chev', 'chev')}</span></div>
          <div class="r link"><span class="k">Bloque aussi</span><span class="v">3 évals en file ${I('chev', 'chev')}</span></div>
          <div class="r"><span class="k">Type</span><span class="v">Évaluation</span></div>
        </div>
      </div>
      <div class="sheet-actions">
        <button class="btn btn-primary press">${I('refresh')}Relancer</button>
        <div class="two"><button class="btn btn-glass grow press">${I('elsewhere')}Relancer ailleurs</button><button class="btn btn-glass grow press">${I('archive')}Classer</button></div>
      </div>
    </section>`;
  }

  function machines() {
    const bar = (k, v, pct) => `<div class="bar"><div class="k"><span>${k}</span><b>${v}</b></div><div class="tr"><i style="width:${pct}%"></i></div></div>`;
    const mc = (o) => `
      <article class="card mcard">
        <div class="top"><span class="sym ${o.tone}">${I(o.icon)}</span>
          <div style="flex:1;min-width:0"><div class="n">${o.name}</div><p style="margin-top:2px">${state(o.tone === 'amber' ? 'amber' : o.tone, o.icon, o.word)} <span class="meta">· ${o.comp}</span></p><div class="hw">${o.hw}</div></div>
          ${I('chev', 'chev')}</div>
        ${o.bars || ''}
        <div class="mfoot"><span class="lbl">Recevoir des tâches${o.sub ? `<small>${o.sub}</small>` : ''}</span><span class="switch-hit"><button class="switch" role="switch" aria-checked="${o.on}" ${o.dis ? 'disabled' : ''} aria-label="Recevoir des tâches, ${o.name}"></button></span></div>
      </article>`;
    return `<div class="phone">
      ${topbar('Machines')}
      <h1 class="page-title">Machines</h1>
      <button class="btn btn-primary press" style="width:100%;min-height:54px;font-size:17px">${I('laptopPlus')}Ajouter un ordinateur</button>
      <section class="section" style="margin-top:22px"><h2 class="h2">À mettre à jour <span class="count">2</span></h2>
        <div class="card update">
          <button class="row-link press"><span class="sym amber" style="background:var(--surface-2);color:var(--accent-ink)">${I('download')}</span><span class="grow"><span class="t">Portable Aubin</span><span class="meta" style="display:block">Mise à jour 3.3 disponible</span></span><span class="btn btn-glass sm">Mettre à jour</span></button>
          <button class="row-link press"><span class="sym mute">${I('off')}</span><span class="grow"><span class="t">PC salon</span><span class="meta" style="display:block">Agent trop ancien · 1.8 · hors ligne</span></span>${I('chev', 'chev')}</button>
        </div></section>
      <section class="section"><h2 class="h2">Toutes <span class="count">4</span></h2><div class="stack">
        ${mc({ name: 'MSI', tone: 'teal', icon: 'busy', word: 'Occupée', comp: 'Entraînement PPO it5', hw: 'Core i7-13700H · 32 Go · RTX 4070 12 Go', on: true, bars: `<div class="bars">${bar('Processeur', '71 %', 71)}${bar('GPU', '88 %', 88)}${bar('Mémoire', '22,6/32 Go', 70.6)}${bar('VRAM', '7,9/12 Go', 65.8)}</div>` })}
        ${mc({ name: 'cloud-ovh-1', tone: 'mute', icon: 'free', word: 'Libre', comp: 'aucune tâche compatible', hw: 'EPYC 7543 · 16 Go · sans GPU', on: true, bars: `<div class="bars">${bar('Processeur', '12 %', 12)}</div>` })}
        ${mc({ name: 'Portable Aubin', tone: 'amber', icon: 'pause', word: 'En pause', comp: 'depuis 14:02', hw: 'Ryzen 7 5800U · 16 Go', on: false })}
        ${mc({ name: 'PC salon', tone: 'mute', icon: 'off', word: 'Hors ligne', comp: 'vue il y a 26 h', hw: 'Core i5-10400F · 16 Go · RTX 3060 12 Go', on: true, dis: true, sub: 'Indisponible hors ligne' })}
      </div></section>
      <button class="card row-link press" style="margin-top:14px"><span class="sym mute">${I('key')}</span><span class="grow"><span class="t">Révoquées</span></span>${I('chev', 'chev')}</button>
    </div>${dock('machines')}`;
  }

  // ---------- PC ----------
  function pc() {
    const rl = (icon, label, cur, extra = '', sub = '') => `<button class="rl ${sub} press" ${cur ? 'aria-current="page"' : ''}>${I(icon)}<span>${label}</span>${extra}</button>`;
    const s = spark(480, 150);
    const X = u => (30 + u / 300 * 450).toFixed(1), Y = v => (8 + (0.7 - v) / 0.35 * 140).toFixed(1);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]) + ' ' + Y(p[1])).join(' ');
    const area = d + ` L${X(212)} ${Y(0.35)} L${X(0)} ${Y(0.35)} Z`;
    const bar = (k, v, pct) => `<div class="bar"><div class="k"><span>${k}</span><b>${v}</b></div><div class="tr"><i style="width:${pct}%"></i></div></div>`;
    const dt = (sym, icon, title, st, meta, btn) => `<article class="card dtodo"><span class="sym ${sym}">${I(icon)}</span><div class="grow"><div class="t">${title}</div><div class="meta">${st} <span>${meta}</span></div></div>${btn}<button class="icon-btn btn-glass press" aria-label="Autres actions">${I('dots')}</button></article>`;
    const mr = (n, st, meta) => `<button class="mrow press"><span class="n">${n}</span>${st}<span class="meta">${meta}</span>${I('chev', 'chev')}</button>`;
    return `<div class="desk">
      <nav class="rail" aria-label="Navigation">
        <div class="brand"><span class="logo">OF</span><div><b>OpenFront SI</b><small><span class="live-dot"></span>En direct</small></div></div>
        ${rl('home', 'Accueil', true, '<span class="badge">3</span>')}
        ${rl('tasks', 'Tâches')}${rl('laptop', 'Machines')}${rl('chart', 'Résultats')}
        <div class="rail-sep">Plus</div>
        ${rl('branch', 'Versions du code', false, '', 'sub')}${rl('compass', 'Pilotage automatique', false, '', 'sub')}${rl('journal', 'Journaux', false, '', 'sub')}
        ${rl('db', 'Stockage et publication', false, '', 'sub')}${rl('key', 'Accès et jetons', false, '', 'sub')}${rl('pulse', 'Diagnostics', false, '', 'sub')}
        ${rl('wrench', 'Atelier', false, '', 'sub')}${rl('sliders', 'Préférences', false, '', 'sub')}
        <div class="create-btn"><button class="btn btn-primary press">${I('plus')}Créer</button></div>
      </nav>
      <main class="list" id="lst">
        <header class="topbar" id="tb"><span class="mini">3 à traiter</span><button class="search press">${I('search')}<span>Rechercher</span><span class="kbd">Ctrl K</span></button></header>
        <section class="verdict"><p class="eyebrow">Jeudi 17 décembre · 18:10</p><h1 class="big"><span class="num">3</span> à traiter</h1></section>
        <div class="stack" style="gap:10px">
          ${dt('danger', 'tri', 'Éval it5 carte Monde', state('danger', 'tri', 'Échouée'), '· cloud-ovh-1, 3 tentatives sur 3', `<button class="btn btn-primary press">${I('refresh')}Relancer</button>`)}
          ${dt('mute', 'off', 'PC salon', state('mute', 'off', 'Hors ligne'), '· vue il y a 26 h', `<button class="btn btn-primary press">Voir la machine</button>`)}
          ${dt('info', 'seal', 'Version <span class="rnd">ea67dc90</span>', state('info', 'seal', 'À approuver'), '· en essai sur 1 machine', `<button class="btn btn-primary info press">${I('seal')}Approuver</button>`)}
        </div>
        <section class="section"><h2 class="h2" style="padding:0 2px 10px">En cours</h2>
          <button class="card drun press" aria-pressed="true">${ring(71, 'Progression 71 %')}<span class="grow"><span class="t" style="display:block">Entraînement PPO it5</span><span class="m">MSI · 212/300 · taux de victoire 0,59</span></span><span class="end"><span class="m" style="display:block">Fin vers</span><span class="rnd">18:47</span></span></button>
          <button class="card row-link press" style="margin-top:10px;min-height:56px"><span class="sym mute" style="width:36px;height:36px;border-radius:12px">${I('queue')}</span><span class="grow"><span class="t">3 en file</span> <span class="meta">· attendent le moteur réparé</span></span>${I('chev', 'chev')}</button>
        </section>
        <section class="section"><h2 class="h2" style="padding:0 2px 10px">Machines <span class="count">3 en ligne sur 4</span></h2>
          <div class="card mrows">
            ${mr('PC salon', state('mute', 'off', 'Hors ligne'), 'vue il y a 26 h')}
            ${mr('Portable Aubin', state('amber', 'pause', 'En pause'), 'depuis 14:02')}
            ${mr('MSI', state('teal', 'busy', 'Occupée'), 'Entraînement PPO it5')}
            ${mr('cloud-ovh-1', state('mute', 'free', 'Libre'), 'aucune tâche compatible')}
          </div></section>
      </main>
      <aside class="detail"><div class="panel">
        <div class="ph">
          <div class="row"><h2>Entraînement PPO it5</h2><button class="icon-btn press" aria-label="Plein écran">${I('expand')}</button><button class="icon-btn press" aria-label="Fermer">${I('x')}</button></div>
          <p style="margin:4px 0 14px">${state('teal', 'run', 'En cours')} <span class="meta">· MSI · démarré à 16:40</span></p>
          <div class="seg" role="tablist"><button role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
        </div>
        <div class="body">
          <div class="dhero">${ring(71, 'Progression 71 %')}
            <div class="facts">
              <div class="fact"><div class="k">Mises à jour</div><div class="v">212/300</div></div>
              <div class="fact"><div class="k">Fin vers</div><div class="v">18:47</div></div>
              <div class="fact"><div class="k">Taux de victoire</div><div class="v">0,59</div></div>
              <div class="fact"><div class="k">Perte</div><div class="v">0,33</div></div>
            </div></div>
          <div class="chart">
            <div class="head"><b>Taux de victoire</b><span class="meta">meilleur <span class="rnd" style="font-size:15px;color:var(--ink)">0,62</span></span></div>
            <svg viewBox="0 0 490 172" role="img" aria-label="Courbe du taux de victoire, 0,59 à 212 mises à jour, meilleur 0,62">
              ${[.4, .5, .6].map(v => `<line class="grid" x1="30" x2="480" y1="${Y(v)}" y2="${Y(v)}"/><text class="ax" x="0" y="${+Y(v) + 4}">${String(v.toFixed(1)).replace('.', ',')}</text>`).join('')}
              <rect class="rest" x="${X(212)}" y="8" width="${(480 - X(212)).toFixed(1)}" height="140" rx="8"/>
              <path class="area" d="${area}"/>
              <line class="best" x1="30" x2="480" y1="${Y(.62)}" y2="${Y(.62)}"/>
              <path class="line" d="${d}"/>
              <circle cx="${X(212)}" cy="${Y(.59)}" r="5.5" fill="var(--surface)" stroke="var(--teal)" stroke-width="3"/>
              ${[0, 100, 200, 300].map(u => `<text class="ax" x="${X(u)}" y="168" text-anchor="${u === 0 ? 'start' : u === 300 ? 'end' : 'middle'}">${u}</text>`).join('')}
            </svg>
          </div>
          <div class="hw4h"><b>MSI</b><span class="meta">RTX 4070 12 Go</span></div>
          <div class="hw4">${bar('Processeur', '71 %', 71)}${bar('GPU', '88 %', 88)}${bar('Mémoire', '22,6/32 Go', 70.6)}${bar('VRAM', '7,9/12 Go', 65.8)}</div>
        </div>
        <div class="foot"><button class="btn btn-glass grow press">${I('pause')}Suspendre</button><button class="btn btn-danger grow press">${I('stop')}Annuler</button></div>
      </div></aside>
    </div>`;
  }

  const R = { accueil, tache, machines, creer, pc };
  document.getElementById('root').innerHTML = (R[ecran] || accueil)();
  if (ecran === 'tache' || ecran === 'creer') document.documentElement.classList.add('modal-open');

  // En-tête qui se réduit (verre seulement quand le contenu passe dessous)
  const tb = document.getElementById('tb'), sc = document.getElementById('lst');
  const onS = () => tb && tb.classList.toggle('compact', (sc ? sc.scrollTop : scrollY) > 70);
  (sc || window).addEventListener('scroll', onS, { passive: true }); onS();
  if (q.get('compact')) tb && tb.classList.add('compact');
})();
