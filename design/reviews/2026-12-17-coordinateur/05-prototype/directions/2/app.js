// Direction 2 : Salle de contrôle. Maquette statique : ?ecran=accueil|tache|machines|creer|pc & ?theme=clair|sombre
(function () {
  const q = new URLSearchParams(location.search);
  const ecran = q.get('ecran') || 'accueil';
  const theme = q.get('theme') || (matchMedia('(prefers-color-scheme: light)').matches ? 'clair' : 'sombre');
  document.documentElement.dataset.theme = theme;
  const S = '\u00a0';

  // Icônes : trait 1,6, extrémités carrées, angles vifs, grille 24.
  const P = {
    home: 'M4 11 12 4l8 7M6 9.5V20h12V9.5M10 20v-6h4v6',
    tasks: 'M9 6h11M9 12h11M9 18h11M4 5h2v2H4zM4 11h2v2H4zM4 17h2v2H4z',
    machines: 'M4 4h16v6H4zM4 14h16v6H4zM7 7h2M7 17h2',
    results: 'M4 20h16M6 20v-6M11 20V8M16 20v-9M20 20V5',
    more: 'M4 6h16M4 12h16M4 18h16',
    search: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5 20 20',
    chev: 'M10 6l6 6-6 6',
    chevs: 'M5 7l5 5-5 5M12 7l5 5-5 5',
    close: 'M6 6l12 12M18 6 6 18',
    plus: 'M12 4v16M4 12h16',
    retry: 'M19 12a7 7 0 1 1-2.05-4.95M19 4v4h-4',
    pause: 'M8 5v14M16 5v14',
    stop: 'M6 6h12v12H6z',
    dots: 'M6 12h.01M12 12h.01M18 12h.01',
    branch: 'M7 4v16M7 14c0-4 10-3 10-8M17 4v2',
    pilot: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 12l4-4M12 4v2M4 12h2M18 12h2',
    log: 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h5',
    store: 'M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
    key: 'M8 10a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM11 13l9-9M17 7l2 2M15 9l2 2',
    diag: 'M3 12h4l2-6 4 12 2-6h6',
    tool: 'M14 6a4 4 0 0 0 5 5l-9 9-4-4 9-9z',
    prefs: 'M4 7h10M18 7h2M4 17h4M12 17h8M14 5v4M8 15v4',
    swap: 'M5 8h13l-3-3M19 16H6l3 3',
    archive: 'M4 5h16v4H4zM6 9v10h12V9M10 13h4',
    task: 'M6 4h12v16H6zM9 9h6M9 13h6M9 17h3',
    pc: 'M3 5h18v11H3zM8 20h8M12 16v4',
    eval: 'M4 20h16M7 20v-5M12 20v-9M17 20V7M15 7h4v4',
  };
  const ic = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n]}"/></svg>`;
  const v = (k, w, pl) => `<span class="v ${k}${pl ? ' pl' : ''}">${w}</span>`;
  const seg = (val, max, n, cls = '') => {
    const f = (val / max) * n; let s = '';
    for (let i = 0; i < n; i++) s += i + 1 <= f ? '<i class="on"></i>' : i < f ? `<i class="part" style="--p:${Math.round((f - i) * 100)}%"></i>` : '<i></i>';
    return `<div class="seg ${cls}" role="img" aria-label="${String(val).replace('.', ',')} sur ${max}">${s}</div>`;
  };
  // Jauge annulaire à graduations (270°), les graduations allumées en orange signal
  const ring = (val, max, size) => {
    const n = 40, c = 60, R1 = 52, R2 = 42, on = Math.round((val / max) * n); let t = '';
    for (let i = 0; i < n; i++) {
      const a = (-225 + (270 * i) / (n - 1)) * Math.PI / 180, big = i % 5 === 0;
      const r2 = big ? R2 - 3 : R2;
      t += `<line x1="${(c + R1 * Math.cos(a)).toFixed(1)}" y1="${(c + R1 * Math.sin(a)).toFixed(1)}" x2="${(c + r2 * Math.cos(a)).toFixed(1)}" y2="${(c + r2 * Math.sin(a)).toFixed(1)}" stroke="${i < on ? 'var(--plate)' : 'var(--line2)'}" stroke-width="${big ? 3 : 2.4}"/>`;
    }
    return `<svg class="ring" viewBox="0 0 120 120" role="img" aria-label="${val} sur ${max}, ${Math.round(val / max * 100)} %">${t}
      <text class="c" x="60" y="62" text-anchor="middle">${Math.round(val / max * 100)}${S}%</text>
      <text class="s" x="60" y="80" text-anchor="middle">${val}/${max}</text></svg>`;
  };
  // Données de la courbe du taux de victoire (synthétiques : 0,59 à 212, meilleur 0,62)
  const curvePts = (() => {
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5;
    const pts = []; for (let u = 0; u <= 208; u += 4) { let y = 0.30 + 0.31 * (1 - Math.exp(-u / 62)) + rnd() * 0.024; if (u > 192) y -= (u - 192) * 0.0011; pts.push([u, Math.min(y, 0.612)]); }
    pts.push([212, 0.59]); pts[pts.findIndex(p => p[0] === 188)][1] = 0.62; return pts;
  })();
  const spark = () => {
    const W = 220, H = 40, X = u => (u / 300) * W, Y = y => 2 + (1 - (y - 0.25) / 0.42) * (H - 4);
    const d = curvePts.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
      <line x1="0" x2="${W}" y1="${Y(0.62)}" y2="${Y(0.62)}" stroke="var(--fg3)" stroke-dasharray="2 3" vector-effect="non-scaling-stroke"/>
      <line x1="${X(212)}" x2="${X(212)}" y1="0" y2="${H}" stroke="var(--line2)" vector-effect="non-scaling-stroke"/>
      <path d="${d}" fill="none" stroke="var(--fg)" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
  };

  const statusBar = `<div class="sb" aria-hidden="true"><span class="num">18:10</span><span class="bat"></span></div>`;
  const tabbar = (on, open) => {
    const t = ([i, l, b]) => `<button class="tab ${l === on ? 'on' : ''}" ${l === on ? 'aria-current="page"' : ''}>${ic(i)}${b ? `<span class="badge" aria-label="${b} à traiter">${b}</span>` : ''}<span>${l}</span></button>`;
    return `<nav class="tabbar" id="tabbar" aria-label="Sections">${t(['home', 'Accueil', '3'])}${t(['tasks', 'Tâches'])}
      <button class="create ${open ? 'open' : ''}" id="nt" aria-label="${open ? 'Fermer Créer' : 'Créer'}" aria-expanded="${!!open}">${ic('plus')}</button>
      ${t(['machines', 'Machines'])}${t(['results', 'Résultats'])}${t(['more', 'Plus'])}</nav>`;
  };
  const header = (ph) => `<div class="top"><div class="topline"><span class="brand">OpenFront SI</span><button class="fresh" id="fresh">${v('ok', 'En direct')}</button></div>
    <div class="search" role="search">${ic('search')}<span>${ph}</span></div></div>`;

  // ---------- Blocs partagés ----------
  const verdict = (pc) => `<section class="verdict" aria-label="Verdict"><div class="vt"><h1><span class="num">3</span> à traiter</h1><span class="when">${pc ? 'jeu. 17 déc. · ' : ''}18:10</span></div>
    <div class="cnt"><span><i></i>1 échec</span><span><i></i>1 hors ligne</span><span><i class="t"></i>1 version</span></div></section>`;
  const alerts = (pc) => `
    <article class="alert">
      <div>${v('err', 'Échouée', 1)}</div><span class="age">il y a 30${S}min</span>
      <h3>Éval it5 carte Monde</h3>
      <p class="meta">cloud-ovh-1 · <span class="num">3/3</span> tentatives · bloque 3 évals</p>
      <p class="cause">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
      <div class="acts"><button class="key pri">${ic('retry')}Relancer</button><button class="key" data-act="pc-menu">Autres actions</button></div>
    </article>
    <article class="alert">
      <div>${v('err', 'Hors ligne', 1)}</div><span class="age">vue il y a 26${S}h</span>
      <h3>PC salon</h3>
      <p class="meta">Agent 1.8 trop ancien · moteur absent</p>
      <div class="acts"><button class="key pri">Voir la machine</button><button class="key" data-act="pc-menu">Autres actions</button></div>
    </article>
    <article class="alert">
      <div>${v('warn', 'À approuver', 1)}</div><span class="age">en essai</span>
      <h3>Version <span class="num">ea67dc90</span></h3>
      <p class="meta">En essai sur 1 machine · approuvée : <span class="num">d4865a22</span></p>
      <div class="acts"><button class="slide" role="slider" aria-label="Glisser pour approuver la version ea67dc90" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><span class="h">${ic('chevs')}</span><span class="t">Approuver<span>›››</span></span></button><button class="key" data-act="pc-menu">Autres actions</button></div>
    </article>`;

  const featured = () => `
    <a class="feat" href="#">
      ${ring(212, 300)}
      <div><div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><h3>Entraînement PPO it5</h3></div>
        <div class="m">MSI · ${v('ok', 'En cours')}</div>
        <div class="end"><span class="lab">Fin vers</span><span class="num">18:47</span></div>
        <div class="m">démarré il y a 1${S}h${S}30</div></div>
      <div class="spark">${spark()}<div class="wr"><span class="lab">Taux de victoire</span><span class="num">0,59</span></div></div>
    </a>
    <a class="qrow" href="#"><span>${v('queue', 'En file')} <b class="num" style="margin-left:6px">3</b> évals</span>${ic('chev', 'chev')}<span class="grow">attendent le moteur réparé</span></a>`;

  const machineRows = `
    <a class="mrow pc" href="#"><span class="nm">PC salon</span>${v('err', 'Hors ligne', 1)}${ic('chev', 'chev')}<span class="sub">vue il y a 26${S}h · installation interrompue</span></a>
    <a class="mrow pc" href="#"><span class="nm">Portable Aubin</span>${v('pause', 'En pause', 1)}${ic('chev', 'chev')}<span class="sub">depuis 14:02 · mise à jour 3.3 disponible</span></a>
    <a class="mrow pc" href="#"><span class="nm">MSI</span>${v('ok', 'Occupée', 1)}${ic('chev', 'chev')}<span class="sub">Entraînement PPO it5</span></a>
    <a class="mrow pc" href="#"><span class="nm">cloud-ovh-1</span>${v('idle', 'Libre', 1)}${ic('chev', 'chev')}<span class="sub">aucune tâche compatible</span></a>`;

  // ---------- Écrans ----------
  const accueil = (open) => `<div class="phone">${statusBar}${header('Rechercher ou lancer une action')}
    ${verdict()}
    <section class="sec" aria-label="À traiter">${alerts()}</section>
    <section class="sec"><div class="sech"><span class="lab">En cours <b class="num">1</b></span><span class="lab">File <b class="num">3</b></span></div>${featured()}</section>
    <section class="sec"><div class="sech"><span class="lab">Machines <b class="num">4</b></span><span class="lab">En ligne <b class="num">3</b></span></div>${machineRows}</section>
    ${tabbar('Accueil', open)}</div>`;

  const creer = () => accueil(true) + `<div class="scrim"></div>
    <div class="csheet" role="dialog" aria-label="Créer">
      <div class="grab"></div>
      <div class="hd"><h2>Créer</h2></div>
      <button class="copt"><span class="ico">${ic('task')}</span><span><b>Créer une tâche</b></span>${ic('chev', 'chev')}</button>
      <button class="copt"><span class="ico">${ic('eval')}</span><span><b>Créer une évaluation</b><small>it5 · 64 parties</small></span>${ic('chev', 'chev')}</button>
      <button class="copt"><span class="ico">${ic('pc')}</span><span><b>Ajouter un ordinateur</b></span>${ic('chev', 'chev')}</button>
    </div>`;

  const tache = () => `<div class="phone" style="padding-bottom:0">${statusBar}
    <div class="sheet" role="dialog" aria-label="Éval it5 carte Monde">
      <div class="grab"></div>
      <div class="shead"><span class="crumb">Tâches › Évaluation</span><button class="key sq" aria-label="Fermer">${ic('close')}</button></div>
      <div class="stitle">${v('err', 'Échouée', 1)}<h2>Éval it5 carte Monde</h2></div>
      <div class="sbody">
        <div class="segc" role="tablist"><button class="on" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Config.</button></div>
        <div class="cause-box">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</div>
        <dl class="kv">
          <div><dt>Tentatives</dt><dd class="tries"><span class="num">3/3</span>${seg(3, 3, 3, 'err')}</dd><span></span></div>
          <div><dt>Machine</dt><dd>cloud-ovh-1</dd>${ic('chev', 'chev')}</div>
          <div><dt>Échouée</dt><dd><span class="num">17:40</span> <span class="dim">· il y a 30${S}min</span></dd><span></span></div>
          <div><dt>Type</dt><dd>Évaluation</dd><span></span></div>
        </dl>
        <div class="blocks">
          <div class="sech"><span class="lab">Bloque aussi <b class="num">3</b> évals en file</span></div>
          <a class="lrow" href="#">${v('queue', 'En file')}<span class="grow">Éval it5 lot 1</span>${ic('chev', 'chev')}</a>
          <a class="lrow" href="#">${v('queue', 'En file')}<span class="grow">Éval it5 lot 2</span>${ic('chev', 'chev')}</a>
          <a class="lrow" href="#">${v('queue', 'En file')}<span class="grow">Éval it5 lot 3</span>${ic('chev', 'chev')}</a>
        </div>
      </div>
      <div class="sfoot"><button class="key pri">${ic('retry')}Relancer</button><button class="key">${ic('swap')}Relancer ailleurs</button><button class="key">${ic('archive')}Classer</button></div>
    </div></div>`;

  const gauge = (l, val, max, txt, hot) => `<div class="gauge"><div class="top2"><span class="lab">${l}</span><span class="num">${txt}</span></div>${seg(val, max, 20, 'thin' + (hot ? ' hot' : ''))}</div>`;
  const sw = (on, label) => `<button class="sw" role="switch" aria-checked="${on}"><span class="tr"></span>${label}</button>`;
  const machines = () => `<div class="phone">${statusBar}${header('Rechercher une machine')}
    <div class="ptitle"><h1>Machines</h1><span class="lab"><b class="num" style="color:var(--fg)">3/4</b> en ligne</span></div>
    <button class="key pri add">${ic('plus')}Ajouter un ordinateur</button>
    <section class="sec">
      <div class="sech"><span class="lab">Toutes <b class="num">4</b></span></div>
      <div class="mcard pc"><div class="hd"><span class="nm">PC salon</span>${v('err', 'Hors ligne', 1)}</div>
        <div class="hw">i5-10400F · 6 cœurs · 16 Go · RTX 3060</div><div class="act">Vue il y a 26${S}h · installation interrompue à « Collecting torch »</div>
        <div class="ctl"><span></span><a class="open" href="#">Ouvrir${ic('chev')}</a></div></div>
      <div class="mcard pc"><div class="hd"><span class="nm">Portable Aubin</span>${v('pause', 'En pause', 1)}</div>
        <div class="hw">Ryzen 7 5800U · 8 cœurs · 16 Go</div><div class="act">En pause par Aubin depuis 14:02</div>
        <div class="ctl">${sw(true, 'Pause')}<a class="open" href="#">Ouvrir${ic('chev')}</a></div></div>
      <div class="mcard pc"><div class="hd"><span class="nm">MSI</span>${v('ok', 'Occupée', 1)}</div>
        <div class="hw">i7-13700H · 16 cœurs · 32 Go · RTX 4070</div><div class="act">Entraînement PPO it5 · <span class="num">212/300</span></div>
        <div class="gauges">${gauge('Processeur', 71, 100, `71${S}%`, 1)}${gauge('Mémoire', 22.6, 32, '22,6/32', 1)}${gauge('GPU', 88, 100, `88${S}%`, 1)}${gauge('VRAM', 7.9, 12, '7,9/12', 1)}</div>
        <div class="ctl">${sw(false, 'Pause')}<a class="open" href="#">Ouvrir${ic('chev')}</a></div></div>
      <div class="mcard pc"><div class="hd"><span class="nm">cloud-ovh-1</span>${v('idle', 'Libre', 1)}</div>
        <div class="hw">EPYC 7543 · 8 cœurs · 16 Go · sans GPU</div><div class="act">Aucune tâche compatible : les 3 en file demandent le moteur réparé</div>
        <div class="gauges">${gauge('Processeur', 12, 100, `12${S}%`, 1)}</div>
        <div class="ctl">${sw(false, 'Pause')}<a class="open" href="#">Ouvrir${ic('chev')}</a></div></div>
    </section>
    <section class="sec">
      <div class="sech"><span class="lab">À mettre à jour <b class="num">2</b></span><span class="lab">Agent <b class="num">3.3</b></span></div>
      <div class="upd"><div><div class="nm">Portable Aubin</div><div class="ver">3.2 → 3.3</div></div><button class="key pri">Mettre à jour</button></div>
      <div class="upd"><div><div class="nm">PC salon</div><div class="ver">1.8 → 3.3</div><div class="sub">Hors ligne : à sa reconnexion</div></div><button class="key" disabled>Mettre à jour</button></div>
    </section>
    <section class="sec"><a class="lrow" href="#" style="margin-top:12px"><span class="grow lab">Révoquées</span>${ic('chev', 'chev')}</a></section>
    ${tabbar('Machines')}</div>`;

  // Courbe du taux de victoire, façon oscilloscope sobre
  const curve = () => {
    const W = 560, H = 176, l = 40, r = 12, t = 12, b = 26, X = u => l + (u / 300) * (W - l - r), Y = y => t + (1 - (y - 0.2) / 0.5) * (H - t - b);
    const d = curvePts.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join('');
    let g = '';
    for (const y of [0.3, 0.4, 0.5, 0.6]) g += `<line x1="${l}" x2="${W - r}" y1="${Y(y)}" y2="${Y(y)}" stroke="var(--grid)"/><text x="${l - 8}" y="${Y(y) + 4}" text-anchor="end">${String(y).replace('.', ',')}</text>`;
    for (const u of [0, 100, 200, 300]) g += `<line y1="${t}" y2="${H - b}" x1="${X(u)}" x2="${X(u)}" stroke="var(--grid)"/><text x="${X(u)}" y="${H - 8}" text-anchor="middle">${u}</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Taux de victoire par mise à jour : 0,59 à la mise à jour 212, meilleur 0,62" font-family="var(--mono)" font-size="11" fill="var(--fg3)">
      ${g}
      <line x1="${X(0)}" x2="${W - r}" y1="${Y(0.62)}" y2="${Y(0.62)}" stroke="var(--fg3)" stroke-dasharray="3 4"/>
      <line x1="${X(212)}" x2="${X(212)}" y1="${t}" y2="${H - b}" stroke="var(--fg2)"/>
      <path d="${d}" fill="none" stroke="var(--fg)" stroke-width="1.6" stroke-linejoin="round"/>
      <rect x="${X(188) - 3.5}" y="${Y(0.62) - 3.5}" width="7" height="7" fill="var(--fg)"/>
      <text x="${X(188) - 8}" y="${Y(0.62) - 8}" text-anchor="end" fill="var(--fg2)">meilleur 0,62</text>
      <rect x="${X(212) - 5}" y="${Y(0.59) - 5}" width="10" height="10" fill="var(--plate)" stroke="var(--plate-edge)"/>
      <text x="${X(212) + 10}" y="${Y(0.59) + 4}" fill="var(--fg)">0,59</text>
      <text x="${X(256)}" y="${t + 16}" text-anchor="middle">reste 88</text>
    </svg>`;
  };

  const pc = () => `<div class="desk">
    <nav class="rail" aria-label="Sections">
      <span class="brand">OpenFront SI</span>
      <button class="key pri" id="nt">${ic('plus')}Créer<kbd>c</kbd></button>
      <a class="nav on" href="#" aria-current="page">${ic('home')}Accueil<span class="cnt">3</span></a>
      <a class="nav" href="#">${ic('tasks')}Tâches<span class="k">g t</span></a>
      <a class="nav" href="#">${ic('machines')}Machines<span class="k">g m</span></a>
      <a class="nav" href="#">${ic('results')}Résultats<span class="k">g r</span></a>
      <span class="lab">Plus</span>
      <a class="nav" href="#">${ic('branch')}Versions du code</a>
      <a class="nav" href="#">${ic('pilot')}Pilotage automatique</a>
      <a class="nav" href="#">${ic('log')}Journaux</a>
      <a class="nav" href="#">${ic('store')}Stockage et publication</a>
      <a class="nav" href="#">${ic('key')}Accès et jetons</a>
      <a class="nav" href="#">${ic('diag')}Diagnostics</a>
      <a class="nav" href="#">${ic('tool')}Atelier</a>
      <a class="nav" href="#">${ic('prefs')}Préférences</a>
      <div class="foot"><span id="fresh">${v('ok', 'En direct')}</span><span class="num">jeu. 17 déc. · 18:10</span></div>
    </nav>
    <main class="list">
      <div class="top"><div class="search" role="search">${ic('search')}<span>Rechercher ou lancer une action</span><kbd>Ctrl K</kbd></div></div>
      ${verdict(true)}
      <section class="sec">${alerts(true)}</section>
      <section class="sec"><div class="sech"><span class="lab">En cours <b class="num">1</b></span><span class="lab">File <b class="num">3</b></span></div>
        <a class="run sel" href="#"><div class="row1"><h3>Entraînement PPO it5</h3>${v('ok', 'En cours')}</div>${seg(212, 300, 30, 'hot')}
          <div class="rd"><span>MSI</span><span><span class="num">212/300</span></span><span>fin vers <span class="num">18:47</span></span><span>taux de victoire <span class="num">0,59</span></span></div></a>
        <a class="qrow" href="#"><span>${v('queue', 'En file')} <b class="num" style="margin-left:6px">3</b> évals</span>${ic('chev', 'chev')}<span class="grow">attendent le moteur réparé</span></a></section>
      <section class="sec"><div class="sech" style="border:0"><span class="lab">Machines <b class="num">4</b></span><span class="lab">En ligne <b class="num">3</b></span></div>
        <table class="mt"><thead><tr><th>Machine</th><th>État</th><th class="r">Proc.</th><th class="r">Mém.</th></tr></thead><tbody>
          <tr class="pc"><td class="nm">PC salon<span class="sub">vue il y a 26${S}h</span></td><td>${v('err', 'Hors ligne', 1)}</td><td class="r num dim">–</td><td class="r num dim">–</td></tr>
          <tr class="pc"><td class="nm">Portable Aubin<span class="sub">depuis 14:02</span></td><td>${v('pause', 'En pause', 1)}</td><td class="r num dim">–</td><td class="r num dim">–</td></tr>
          <tr class="pc"><td class="nm">MSI<span class="sub">Entraînement PPO it5</span></td><td>${v('ok', 'Occupée', 1)}</td><td class="r num">71${S}%</td><td class="r num">22,6/32</td></tr>
          <tr class="pc"><td class="nm">cloud-ovh-1<span class="sub">aucune tâche compatible</span></td><td>${v('idle', 'Libre', 1)}</td><td class="r num">12${S}%</td><td class="r num dim">–</td></tr>
        </tbody></table><div style="height:20px"></div></section>
    </main>
    <aside class="det" aria-label="Entraînement PPO it5">
      <div class="dh">
        <div class="crumb"><span>Tâches › Entraînement</span><button class="key sq" aria-label="Fermer le détail">${ic('close')}</button></div>
        <h2>Entraînement PPO it5</h2>
        <div class="dsub">${v('ok', 'En cours', 1)}<span>MSI</span><span class="num">démarré 16:40 · il y a 1${S}h${S}30</span></div>
      </div>
      <div class="segc" role="tablist"><button class="on" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
      <div class="dbody">
        <div class="hero">${ring(212, 300)}
          <div class="read4">
            <div class="end"><span class="lab">Fin estimée</span><span class="num">18:47</span><span class="x">dans 37${S}min</span></div>
            <div><span class="lab">Mises à jour</span><span class="num">212/300</span></div>
            <div><span class="lab">Taux de victoire</span><span class="num">0,59</span><span class="x">meilleur 0,62</span></div>
            <div><span class="lab">Perte</span><span class="num">0,33</span></div>
          </div></div>
        <div class="scope"><div class="hd"><span class="lab">Taux de victoire par mise à jour</span><span class="key2"><span><i></i>mesuré</span><span><i class="b"></i>meilleur</span></span></div>${curve()}</div>
        <div class="hwg">${gauge('Processeur', 71, 100, `71${S}%`, 1)}${gauge('Mémoire', 22.6, 32, '22,6/32', 1)}${gauge('GPU', 88, 100, `88${S}%`, 1)}${gauge('VRAM', 7.9, 12, '7,9/12', 1)}</div>
      </div>
      <div class="dacts"><button class="key">${ic('pause')}Suspendre</button><span class="sp"></span><button class="key danger">${ic('stop')}Annuler</button></div>
    </aside>
  </div>`;

  const map = { accueil: () => accueil(false), tache, machines, creer, pc };
  document.getElementById('app').innerHTML = (map[ecran] || map.accueil)();
  if (ecran === 'creer') document.body.classList.add('creating');
  document.title = `Salle de contrôle · ${ecran} · ${theme}`;
})();
