/* Direction 3 : App iPhone native. Maquette statique.
   ?ecran=accueil | tache | machines | creer | accueil-pc   ?theme=clair | sombre   ?simu=0 pour retirer la barre d'état simulée */
(function () {
  const q = new URLSearchParams(location.search);
  const ecran = q.get('ecran') || 'accueil';
  const theme = q.get('theme') === 'sombre' ? 'sombre' : 'clair';
  const simu = q.get('simu') !== '0';
  const root = document.documentElement;
  root.dataset.theme = theme;
  const NB = '\u00A0';

  /* Icônes : un seul style, trait 2,2 arrondi, grille 24 */
  const P = {
    x: '<path d="M7 7l10 10M17 7L7 17"/>',
    wifiOff: '<path d="M2.5 9a14 14 0 0 1 19 0M5.8 12.4a9.3 9.3 0 0 1 12.4 0M9 15.8a4.6 4.6 0 0 1 6 0"/><circle cx="12" cy="19.3" r=".9" fill="currentColor"/><path d="M3.5 3.5l17 17"/>',
    shield: '<path d="M12 3l7 2.8v5.6c0 4.4-2.9 7.8-7 9.6-4.1-1.8-7-5.2-7-9.6V5.8z"/><path d="M8.8 12.1l2.3 2.3 4.2-4.5"/>',
    chart: '<path d="M4 19.5h16"/><path d="M5 15.5l4.2-5 3.6 3 6.2-7.5"/>',
    stack: '<path d="M4 7h16M4 12h16M4 17h10"/>',
    cpu: '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M10 3v3M14 3v3M10 18v3M14 18v3M3 10h3M3 14h3M18 10h3M18 14h3"/>',
    pause: '<path d="M9 6v12M15 6v12"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    house: '<path d="M3.5 11.2L12 4l8.5 7.2"/><path d="M6 9.6V20h12V9.6"/><path d="M10 20v-5h4v5"/>',
    tasks: '<path d="M9.5 6h10.5M9.5 12h10.5M9.5 18h10.5"/><path d="M4 6h.5M4 12h.5M4 18h.5" stroke-width="3"/>',
    desktop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8.5 20h7M12 16v4"/>',
    trophy: '<path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5.2a3 3 0 0 0 3 4M16 6h2.8a3 3 0 0 1-3 4"/><path d="M12 13v4M8.5 20h7"/>',
    dots: '<circle cx="6" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="18" cy="12" r="1.7" fill="currentColor" stroke="none"/>',
    search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L20 20"/>',
    chev: '<path d="M9.5 6l6 6-6 6"/>',
    chevDown: '<path d="M7 10l5 5 5-5"/>',
    retry: '<path d="M19.5 12.5a7.5 7.5 0 1 1-2.2-6.1"/><path d="M19.5 4.5v5h-5"/>',
    elsewhere: '<path d="M4 12h12"/><path d="M12 7.5l4.5 4.5-4.5 4.5"/><path d="M20 5v14"/>',
    doc: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
    archive: '<rect x="3.5" y="4" width="17" height="4.5" rx="1.2"/><path d="M5.5 8.5V19a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1V8.5M10 12.5h4"/>',
    sliders: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    branch: '<circle cx="6.5" cy="5.5" r="2"/><circle cx="6.5" cy="18.5" r="2"/><circle cx="17.5" cy="7.5" r="2"/><path d="M6.5 7.5v9M17.5 9.5c0 4.5-5 4.5-10 7.5"/>',
    gauge: '<path d="M4 16.5a8 8 0 1 1 16 0"/><path d="M12 16.5l4-5"/>',
    cloud: '<path d="M7.5 18.5h9.5a4 4 0 0 0 .6-8 6 6 0 0 0-11.6 1.6 3.2 3.2 0 0 0 1.5 6.4z"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l8.5-8.5M16 7l3 3"/>',
    pulse: '<path d="M3 12h4l2.2-5.5 4.4 11 2.2-5.5H21"/>',
    wrench: '<path d="M14.8 4.2a5 5 0 0 0-4.5 6.7L4 17.2 6.8 20l6.3-6.3a5 5 0 0 0 6.7-4.5l-2.9 1-2.1-2.1z"/>',
    laptop: '<rect x="5" y="5" width="14" height="10" rx="1.6"/><path d="M3 19h18"/>',
    target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8" fill="currentColor"/>',
    docPlus: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M12.5 11v6M9.5 14h6"/>',
    update: '<circle cx="12" cy="12" r="8.5"/><path d="M12 16V8M8.5 11.5L12 8l3.5 3.5"/>',
    stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/>',
  };
  const ico = (n, s = 18, w = 2.2) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n]}</svg>`;
  const pill = (n, c, size = '') => `<span class="ic ${size} ${c}">${ico(n, size === 'lg' ? 32 : size === 'md' ? 22 : 18, size === 'lg' ? 2.4 : 2.2)}</span>`;
  const chev = `<span class="chev">${ico('chev', 16, 2.6)}</span>`;

  const statusbar = () => simu ? `<div class="statusbar" aria-hidden="true"><span>18:10</span><span class="sb-r">
    <svg width="18" height="12" viewBox="0 0 18 12" fill="currentColor"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5.5" width="3" height="6.5" rx="1"/><rect x="10" y="3" width="3" height="9" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/></svg>
    <svg width="16" height="12" viewBox="0 0 16 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M1.5 4.5a9.5 9.5 0 0 1 13 0M4 7.3a5.8 5.8 0 0 1 8 0"/><circle cx="8" cy="10" r="1.2" fill="currentColor" stroke="none"/></svg>
    <svg width="27" height="13" viewBox="0 0 27 13"><rect x=".5" y=".5" width="23" height="12" rx="3.5" fill="none" stroke="currentColor" opacity=".4"/><rect x="2" y="2" width="16" height="9" rx="2" fill="currentColor"/><rect x="24.5" y="4.5" width="1.5" height="4" rx=".7" fill="currentColor" opacity=".4"/></svg>
    </span></div><div class="home-ind" aria-hidden="true"></div>` : '';

  const tabbar = (active) => {
    const t = (id, label, icon, badge) => `<li><a href="?ecran=${id === 'accueil' ? 'accueil' : id}&theme=${theme}" ${active === id ? 'aria-current="page"' : ''}>${ico(icon, 25, active === id ? 2.4 : 1.9)}${badge ? `<span class="badge" aria-label="${badge} à traiter">${badge}</span>` : ''}<span>${label}</span></a></li>`;
    return `<nav class="tabbar" aria-label="Sections"><ul>
      ${t('accueil', 'Accueil', 'house', 3)}${t('taches', 'Tâches', 'tasks')}
      <li class="tab-create"><button aria-label="Créer" onclick="location.search='?ecran=creer&theme=${theme}'">${ico('plus', 24, 2.8)}</button></li>
      ${t('machines', 'Machines', 'desktop')}${t('resultats', 'Résultats', 'trophy')}${t('plus', 'Plus', 'dots')}
    </ul></nav>`;
  };

  /* Anneau de progression façon Forme */
  const ring = (pct, size, stroke) => {
    const r = (size - stroke) / 2, c = 2 * Math.PI * r;
    return `<div class="ring" style="width:${size}px;height:${size}px" role="img" aria-label="Progression ${pct}${NB}%">
      <svg width="${size}" height="${size}"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="rgba(255,255,255,.26)" stroke-width="${stroke}"/>
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#fff" stroke-width="${stroke}" stroke-linecap="round" stroke-dasharray="${(c * pct / 100).toFixed(1)} ${c.toFixed(1)}"/></svg>
      <div class="ring-n"><span>${pct}<small>${NB}%</small></span></div></div>`;
  };

  /* ---------- Blocs partagés de l'accueil ---------- */
  const todo = () => `
    <section aria-labelledby="h-todo">
      <h2 id="h-todo" class="sr">À traiter</h2>
      <div class="group verdict-list">
        <div class="row todo">
          ${pill('x', 'red', '').replace('class="ic', 'class="ic top')}
          <div class="body">
            <div class="t strong">Éval it5 carte Monde</div>
            <div class="s"><span class="w-red">Échouée</span> · cloud-ovh-1 · il y a 30${NB}min</div>
            <div class="cause-l">Moteur introuvable${NB}: node a quitté avec le code 1 (tsconfig)</div>
            <div class="m">3 tentatives sur 3 · bloque aussi 3 évals en file</div>
            <div class="actions">
              <button class="btn fill grow">${ico('retry', 18, 2.4)}Relancer</button>
              <button class="btn tint more" aria-haspopup="menu" aria-label="Autres actions" title="Autres actions">${ico('dots', 22)}</button>
            </div>
          </div>
        </div>
        <div class="row todo">
          ${pill('wifiOff', 'red').replace('class="ic', 'class="ic top')}
          <div class="body">
            <div class="t strong">PC salon</div>
            <div class="s"><span class="w-red">Hors ligne</span> · vue il y a 26${NB}h</div>
            <div class="cause-l">Moteur absent, installation interrompue à «${NB}Collecting torch${NB}»</div>
            <div class="actions">
              <button class="btn fill grow">${ico('desktop', 18, 2.2)}Voir la machine</button>
              <button class="btn tint more" aria-haspopup="menu" aria-label="Autres actions" title="Autres actions">${ico('dots', 22)}</button>
            </div>
          </div>
        </div>
        <div class="row todo">
          ${pill('shield', 'indigo').replace('class="ic', 'class="ic top')}
          <div class="body">
            <div class="t strong">Version <span class="num">ea67dc90</span></div>
            <div class="s"><span class="w-blue">À approuver</span> · en essai sur 1 machine</div>
            <div class="actions">
              <button class="btn fill grow">${ico('check', 18, 2.6)}Approuver</button>
              <button class="btn tint more" aria-haspopup="menu" aria-label="Autres actions" title="Autres actions">${ico('dots', 22)}</button>
            </div>
          </div>
        </div>
      </div>
    </section>`;

  const running = (selected) => `
    <section aria-labelledby="h-run">
      <div class="sec-h"><h2 id="h-run">En cours</h2><a href="?ecran=taches&theme=${theme}">Tâches</a></div>
      <a class="hero ${selected ? 'selected' : ''}" href="?ecran=accueil-pc&theme=${theme}" aria-label="Entraînement PPO it5, en cours sur MSI, 71 %">
        <div class="hero-top">
          ${ring(71, 84, 10)}
          <div style="min-width:0">
            <h3>Entraînement PPO it5</h3>
            <div class="hs">En cours · MSI</div>
            <div class="hs">212 sur 300 mises à jour</div>
          </div>
        </div>
        <span class="hero-chev">${ico('chev', 18, 2.6)}</span>
        <div class="hero-stats">
          <div>Fin vers<b>18:47</b></div>
          <div>Taux de victoire<b>0,59</b></div>
          <div>Meilleur<b>0,62</b></div>
        </div>
      </a>
      <div class="group" style="margin-top:10px">
        <a class="row tall" href="?ecran=taches&theme=${theme}">
          ${pill('stack', 'gray')}
          <div class="body"><div class="t">Éval it5 lot 1, 2 et 3</div><div class="s"><span class="w-gray">En file</span> · attendent le moteur réparé</div></div>
          <span class="trail"><span class="v num">3</span>${chev}</span>
        </a>
      </div>
    </section>`;

  const machinesTiles = () => `
    <section aria-labelledby="h-mach">
      <div class="sec-h"><h2 id="h-mach">Machines</h2><a href="?ecran=machines&theme=${theme}">Tout voir</a></div>
      <div class="tiles">
        <a class="tile" href="?ecran=machines&theme=${theme}">${pill('wifiOff', 'red')}<div><div class="tn">PC salon</div><div class="ts w-red">Hors ligne</div><div class="tx">vue il y a 26${NB}h</div></div></a>
        <a class="tile" href="?ecran=machines&theme=${theme}">${pill('pause', 'orange')}<div><div class="tn">Portable Aubin</div><div class="ts w-orange">En pause</div><div class="tx">depuis 14:02</div></div></a>
        <a class="tile" href="?ecran=machines&theme=${theme}">${pill('cpu', 'blue')}<div><div class="tn">MSI</div><div class="ts w-blue">Occupée</div><div class="tx">Entraînement PPO it5</div></div></a>
        <a class="tile" href="?ecran=machines&theme=${theme}">${pill('check', 'green')}<div><div class="tn">cloud-ovh-1</div><div class="ts w-green">Libre</div><div class="tx">aucune tâche compatible</div></div></a>
      </div>
    </section>`;

  const band = (pc) => `
    <header class="vband ${pc ? 'pc-band' : ''}">
      <div class="nav-row"><span class="live"><i></i>En direct</span>
        ${pc ? '' : `<button class="nav-btn round light" aria-label="Préférences">${ico('sliders', 18, 2.2)}</button>`}</div>
      <h1 class="large-title" id="titre">3 à traiter</h1>
      ${pc ? '' : `<label class="search"><span>${ico('search', 18, 2.2)}</span><span class="sr">Rechercher</span><input type="search" placeholder="Rechercher ou lancer une action"></label>`}
    </header>`;

  const accueilMobile = () => `
    ${statusbar()}
    <div class="vbar" id="vbar" aria-hidden="true"><span>3 à traiter</span></div>
    <main class="content">
      ${band(false)}
      ${todo()}
      ${running(false)}
      ${machinesTiles()}
    </main>
    ${tabbar('accueil')}`;

  /* ---------- Feuille de la tâche échouée ---------- */
  const tache = () => `
    ${statusbar()}
    <div class="behind" aria-hidden="true"></div>
    <div class="sheet" role="dialog" aria-modal="true" aria-labelledby="t-titre">
      <div class="grabber" aria-hidden="true"></div>
      <div class="nav-row">
        <button class="nav-btn round" aria-label="Autres actions" aria-haspopup="menu">${ico('dots', 20)}</button>
        <button class="nav-btn" style="font-weight:600;padding:0 8px">Fermer</button>
      </div>
      <div class="sheet-head">
        ${pill('x', 'red', 'lg')}
        <div style="min-width:0">
          <h1 id="t-titre">Éval it5 carte Monde</h1>
          <div class="st"><span class="w-red">Échouée</span><span>· évaluation · il y a 30${NB}min</span></div>
        </div>
      </div>
      <div class="qa" style="grid-template-columns:repeat(3,1fr)">
        <button>${ico('elsewhere', 22, 2.2)}Relancer ailleurs</button>
        <button>${ico('doc', 22, 2.2)}Journal</button>
        <button>${ico('archive', 22, 2.2)}Classer</button>
      </div>
      <div class="seg" role="tablist" aria-label="Vues de la tâche">
        <button role="tab" aria-selected="true">Résumé</button><button role="tab" aria-selected="false">Métriques</button><button role="tab" aria-selected="false">Journal</button><button role="tab" aria-selected="false">Configuration</button>
      </div>
      <div class="sec-h small"><h2>Échec</h2></div>
      <div class="group no-icon">
        <div class="row cause"><div><div class="lbl">Cause</div><div class="val">Moteur introuvable${NB}: node a quitté avec le code 1 (tsconfig)</div></div></div>
        <div class="row"><div class="body">Tentatives</div><span class="v num">3 sur 3</span></div>
        <a class="row" href="?ecran=machines&theme=${theme}"><div class="body">Machine</div><span class="trail"><span class="v">cloud-ovh-1</span>${chev}</span></a>
        <div class="row"><div class="body">Échouée à</div><span class="v num">17:40</span></div>
      </div>
      <div class="sec-h small"><h2>Conséquence</h2></div>
      <div class="group">
        <a class="row tall" href="?ecran=taches&theme=${theme}">${pill('stack', 'orange')}<div class="body"><div class="t">Bloque aussi</div><div class="s">Éval it5 lot 1, 2 et 3</div></div><span class="trail"><span class="v">3 évals en file</span>${chev}</span></a>
      </div>
    </div>
    <div class="sheet-actions">
      <button class="btn fill lg">${ico('retry', 20, 2.4)}Relancer</button>
    </div>`;

  /* ---------- Liste des machines ---------- */
  const toggle = (on, label, dis) => `<span class="toggle-hit"><button class="toggle" role="switch" aria-checked="${on}" aria-label="${label}" ${dis ? 'disabled' : ''}></button></span>`;
  const machines = () => `
    ${statusbar()}
    <header class="nav" id="nav">
      <div class="nav-row"><span class="live"><i></i>En direct</span><span class="nav-inline">Machines</span>
        <button class="nav-btn round" aria-label="Ajouter un ordinateur">${ico('plus', 18, 2.6)}</button></div>
      <h1 class="large-title" id="titre">Machines</h1>
      <label class="search"><span>${ico('search', 18, 2.2)}</span><span class="sr">Rechercher</span><input type="search" placeholder="Rechercher"></label>
    </header>
    <main class="content">
      <div class="group" style="margin-top:12px">
        <a class="row" href="#">${pill('plus', 'blue')}<div class="body t w-blue" style="font-weight:400">Ajouter un ordinateur</div>${chev}</a>
      </div>
      <div class="sec-h"><h2>À mettre à jour</h2><span class="v num" style="color:var(--label-2)">2</span></div>
      <div class="group">
        <div class="row tall">${pill('update', 'orange')}<div class="body"><div class="t strong">Portable Aubin</div><div class="s"><span class="w-orange">Mise à jour 3.3 disponible</span></div><div class="m">Agent 3.2</div></div><button class="btn tint" style="padding:0 14px">Installer</button></div>
        <div class="row tall">${pill('update', 'red')}<div class="body"><div class="t strong">PC salon</div><div class="s"><span class="w-red">Agent trop ancien</span></div><div class="m">Agent 1.8 · au retour en ligne</div></div></div>
      </div>
      <div class="sec-h"><h2>Mes machines</h2><span class="col-h">En service</span></div>
      <div class="group">
        <div class="row tall">${pill('cpu', 'blue')}<a class="body" href="#"><div class="t strong">MSI</div><div class="s"><span class="w-blue">Occupée</span></div><div class="m">Entraînement PPO it5</div></a>${toggle(true, 'Accepter des tâches sur MSI')}${chev}</div>
        <div class="row tall">${pill('check', 'green')}<a class="body" href="#"><div class="t strong">cloud-ovh-1</div><div class="s"><span class="w-green">Libre</span></div><div class="m">aucune tâche compatible</div></a>${toggle(true, 'Accepter des tâches sur cloud-ovh-1')}${chev}</div>
        <div class="row tall">${pill('pause', 'orange')}<a class="body" href="#"><div class="t strong">Portable Aubin</div><div class="s"><span class="w-orange">En pause</span></div><div class="m">depuis 14:02</div></a>${toggle(false, 'Accepter des tâches sur Portable Aubin')}${chev}</div>
        <div class="row tall">${pill('wifiOff', 'red')}<a class="body" href="#"><div class="t strong">PC salon</div><div class="s"><span class="w-red">Hors ligne</span></div><div class="m">vue il y a 26${NB}h · moteur absent</div></a>${toggle(true, 'Accepter des tâches sur PC salon', true)}${chev}</div>
      </div>
      <div class="group" style="margin-top:26px">
        <a class="row" href="#">${pill('archive', 'gray')}<div class="body">Révoquées</div><span class="trail"><span class="v">Aucune</span>${chev}</span></a>
      </div>
    </main>
    ${tabbar('machines')}`;

  /* ---------- Feuille Créer ---------- */
  const creer = () => accueilMobile() + `
    <div class="scrim" aria-hidden="true"></div>
    <div class="sheet-mid" role="dialog" aria-modal="true" aria-labelledby="c-titre">
      <div class="grabber" aria-hidden="true"></div>
      <div class="nav-row"><h2 id="c-titre">Créer</h2><button class="nav-btn round" aria-label="Fermer">${ico('x', 16, 2.8)}</button></div>
      <div class="create-grid">
        <button class="blue"><span class="cg-i">${ico('docPlus', 22, 2.2)}</span>Créer une tâche</button>
        <button class="orange"><span class="cg-i">${ico('target', 22, 2.2)}</span>Créer une évaluation</button>
        <button class="teal"><span class="cg-i">${ico('laptop', 22, 2.2)}</span>Ajouter un ordinateur</button>
      </div>
    </div>`;

  /* ---------- PC : 3 volets ---------- */
  /* Courbe : seuls 0,59 (actuel, mise à jour 212) et 0,62 (meilleur) viennent de CONTENU.md ;
     les points intermédiaires sont des données de démonstration pour dessiner la forme. */
  const curve = [[0, .31], [15, .34], [30, .38], [45, .41], [60, .44], [75, .46], [90, .49], [105, .51], [120, .53], [135, .55], [150, .56], [165, .58], [180, .60], [195, .62], [205, .60], [212, .59]];
  const chart = () => {
    const W = 560, H = 170, L = 6, R = 44, T = 10, B = 26;
    const x = (u) => L + (u / 300) * (W - L - R), y = (v) => T + (0.7 - v) / 0.4 * (H - T - B);
    const pts = curve.map(([u, v]) => `${x(u).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
    const area = `M${x(0)},${y(.3)} L${pts.replace(/ /g, ' L')} L${x(212)},${y(.3)} Z`;
    const grid = [.3, .4, .5, .6, .7].map(v => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--chart-grid)" stroke-width="1"/><text x="${W - R + 8}" y="${y(v) + 4}">${String(v).replace('.', ',')}</text>`).join('');
    const xl = [0, 100, 200, 300].map(u => `<text x="${x(u)}" y="${H - 6}" text-anchor="${u === 0 ? 'start' : u === 300 ? 'end' : 'middle'}">${u}</text>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Taux de victoire de 0,31 à 0,59 sur 212 mises à jour, meilleur 0,62">
      ${grid}${xl}
      <line x1="${x(212)}" x2="${x(212)}" y1="${T}" y2="${H - B}" stroke="var(--label-2)" stroke-dasharray="3 4" stroke-width="1"/>
      <path d="${area}" fill="var(--accent)" opacity=".12"/>
      <polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>
      <circle cx="${x(195)}" cy="${y(.62)}" r="4" fill="var(--cell)" stroke="var(--accent)" stroke-width="2"/>
      <circle cx="${x(212)}" cy="${y(.59)}" r="5.5" fill="var(--accent)" stroke="var(--cell)" stroke-width="2.5"/>
    </svg>`;
  };

  const side = () => {
    const it = (label, icon, c, cur, cnt) => `<li><a href="#" ${cur ? 'aria-current="page"' : ''}>${pill(icon, c, 'sm')}<span>${label}</span>${cnt ? `<span class="cnt" aria-label="${cnt} à traiter">${cnt}</span>` : ''}</a></li>`;
    return `<aside class="pane side" aria-label="Navigation">
      <div class="side-top"><h2 class="large-title">OpenFront</h2><button class="btn fill create-pc" aria-label="Créer">${ico('plus', 20, 2.8)}</button></div>
      <label class="search"><span>${ico('search', 18, 2.2)}</span><span class="sr">Rechercher</span><input type="search" placeholder="Rechercher  Ctrl K"></label>
      <nav><ul>
        ${it('Accueil', 'house', 'blue', true, 3)}${it('Tâches', 'tasks', 'indigo')}${it('Machines', 'desktop', 'teal')}${it('Résultats', 'trophy', 'green')}
      </ul>
      <div class="side-h">Plus</div>
      <ul>
        ${it('Versions du code', 'branch', 'pink')}${it('Pilotage automatique', 'gauge', 'orange')}${it('Journaux', 'doc', 'gray')}${it('Stockage et publication', 'cloud', 'blue')}
        ${it('Accès et jetons', 'key', 'gray')}${it('Diagnostics', 'pulse', 'red')}${it('Atelier', 'wrench', 'indigo')}${it('Préférences', 'sliders', 'gray')}
      </ul></nav>
    </aside>`;
  };

  const accueilPC = () => `
    <div class="split">
      ${side()}
      <main class="pane list" aria-label="Accueil">
        ${band(true)}
        ${todo()}
        ${running(true)}
        ${machinesTiles()}
      </main>
      <section class="pane detail" aria-labelledby="d-titre">
        <div class="toolbar"><span style="color:var(--label-2);font-weight:400">Tâche</span>
          <span class="tb-r"><button class="nav-btn round" aria-label="Autres actions" aria-haspopup="menu">${ico('dots', 20)}</button></span></div>
        <div class="sheet-head">
          ${pill('chart', 'blue', 'lg')}
          <div><h1 id="d-titre">Entraînement PPO it5</h1>
          <div class="st"><span class="w-blue">En cours</span><span>· MSI · démarré à 16:40, il y a 1${NB}h${NB}30</span></div></div>
        </div>
        <div class="dhero">
          ${ring(71, 124, 14)}
          <div class="dfacts">
            <div>Mises à jour<b>212 / 300</b></div>
            <div>Fin estimée<b>vers 18:47</b></div>
            <div>Taux de victoire<b>0,59</b></div>
            <div>Perte<b>0,33</b></div>
          </div>
        </div>
        <div class="seg" role="tablist" aria-label="Vues de la tâche" style="margin-top:16px">
          <button role="tab" aria-selected="true">Résumé</button><button role="tab" aria-selected="false">Métriques</button><button role="tab" aria-selected="false">Journal</button><button role="tab" aria-selected="false">Configuration</button>
        </div>
        <div class="group chart-card" style="margin-top:16px">
          <div class="lbl">Taux de victoire</div>
          <div class="val">0,59<small>meilleur 0,62 à la mise à jour 195</small></div>
          ${chart()}
        </div>
        <div class="sec-h small"><h2>Machine</h2></div>
        <div class="group no-icon">
          <a class="row" href="#"><div class="body">MSI</div><span class="trail"><span class="v w-blue" style="font-weight:400">Occupée</span>${chev}</span></a>
          <div class="row"><div class="body">GPU</div><span class="v num">88${NB}%</span></div>
          <div class="row"><div class="body">Mémoire vidéo</div><span class="v num">7,9 / 12 Go</span></div>
          <div class="row"><div class="body">Processeur</div><span class="v num">71${NB}%</span></div>
        </div>
        <div class="detail-actions">
          <button class="btn tint lg">${ico('pause', 20, 2.6)}Suspendre</button>
          <button class="btn tint-red lg">${ico('stop', 18, 2.4)}Annuler</button>
        </div>
      </section>
    </div>`;

  const app = document.getElementById('app');
  const b = document.body;
  if (simu && ecran !== 'accueil-pc') b.classList.add('simu');
  if (ecran === 'accueil' || ecran === 'creer') b.classList.add('has-band');
  if (ecran === 'tache') { b.classList.add('sheet-mode'); app.innerHTML = tache(); }
  else if (ecran === 'machines') app.innerHTML = machines();
  else if (ecran === 'creer') { app.innerHTML = creer(); }
  else if (ecran === 'accueil-pc') { b.classList.add('pc'); app.innerHTML = accueilPC(); }
  else app.innerHTML = accueilMobile();
  document.title = 'OpenFront, ' + ({ tache: 'Éval it5 carte Monde', machines: 'Machines', creer: 'Créer' }[ecran] || '3 à traiter');

  /* Grand titre qui se réduit au défilement */
  const t = document.getElementById('titre');
  const nav = document.getElementById('nav'), vbar = document.getElementById('vbar');
  if (t && (nav || vbar)) {
    const onScroll = () => {
      const past = t.getBoundingClientRect().bottom < (simu ? 47 : 0) + 44;
      if (nav) nav.classList.toggle('collapsed', past);
      if (vbar) vbar.classList.toggle('on', past);
    };
    addEventListener('scroll', onScroll, { passive: true }); onScroll();
  }
})();
