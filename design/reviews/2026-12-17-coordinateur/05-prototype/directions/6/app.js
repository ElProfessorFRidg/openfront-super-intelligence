// Maquette statique « Pleine couleur » : ?ecran=accueil|tache|machines|creer|pc  &theme=clair|sombre
(() => {
  const q = new URLSearchParams(location.search);
  const ecran = q.get('ecran') || 'accueil';
  const theme = q.get('theme') === 'sombre' ? 'sombre' : 'clair';
  document.body.className = `t-${theme} mock`;

  // Un seul jeu d'icônes : trait rond, grille 24, épaisseur réglée par la classe.
  const P = {
    accueil: '<path d="M3.5 10.5 12 3.5l8.5 7V20a1 1 0 0 1-1 1H15v-6H9v6H4.5a1 1 0 0 1-1-1z"/>',
    taches: '<path d="M9.5 6h10M9.5 12h10M9.5 18h10"/><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01" stroke-width="3.4"/>',
    machines: '<rect x="3" y="4" width="18" height="12" rx="2.5"/><path d="M8.5 20h7M12 16v4"/>',
    resultats: '<path d="M5 20v-6M12 20V5M19 20v-10"/>',
    plus3: '<path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="3.6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    cherche: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    relancer: '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3.5 4v5h5"/>',
    chev: '<path d="m9 6 6 6-6 6"/>',
    croix: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    pause: '<path d="M9 5.5v13M15 5.5v13"/>',
    horsligne: '<circle cx="12" cy="12" r="8"/><path d="m6.5 6.5 11 11"/>',
    occupee: '<path d="M12 4a8 8 0 1 1-8 8"/><path d="M12 8.5v3.5l2.5 1.5"/>',
    libre: '<circle cx="12" cy="12" r="7.5"/>',
    version: '<path d="M4 12.5V4h8.5l8 8-8.5 8.5z"/><path d="M8.5 8.5h.01" stroke-width="3.4"/>',
    classer: '<rect x="3" y="4" width="18" height="5" rx="1.5"/><path d="M5 9v9.5a1.5 1.5 0 0 0 1.5 1.5h11a1.5 1.5 0 0 0 1.5-1.5V9M10 13h4"/>',
    journal: '<path d="M14 3.5H6.5a1 1 0 0 0-1 1v15a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1V8z"/><path d="M14 3.5V8h4.5M9 13h6M9 16.5h6"/>',
    ailleurs: '<path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/>',
    ordi: '<rect x="3" y="4" width="18" height="12" rx="2.5"/><path d="M8.5 20h7M12 7.5v5M9.5 10h5"/>',
    maj: '<circle cx="12" cy="12" r="8.5"/><path d="M12 16V8.5M8.5 11.5 12 8l3.5 3.5"/>',
    eval: '<path d="M9 3.5h6M10 3.5v5.5L5 18a2 2 0 0 0 1.8 3h10.4A2 2 0 0 0 19 18l-5-9V3.5"/><path d="M7.5 15h9"/>',
    tache: '<path d="M13 2.5 4.5 14H11l-1 7.5L18.5 10H12z"/>',
    stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>',
    branche: '<circle cx="6" cy="5.5" r="2"/><circle cx="6" cy="18.5" r="2"/><circle cx="18" cy="7" r="2"/><path d="M6 7.5v9M18 9a6 6 0 0 1-6 6H8"/>',
    pilote: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2"/><path d="M12 14v6.5M10.2 11.2 3.8 9.5M13.8 11.2l6.4-1.7"/>',
    base: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.5"/><path d="M4.5 5.5v13c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-13M4.5 12c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5"/>',
    cle: '<circle cx="8" cy="15.5" r="4"/><path d="m11 12.5 8.5-8.5M16.5 7l3 3"/>',
    pouls: '<path d="M3 12h4l2.5-7 5 14 2.5-7h4"/>',
    atelier: '<path d="M14.5 6.5a4 4 0 0 0-5.3 5L3.5 17.2l3.3 3.3 5.7-5.7a4 4 0 0 0 5-5.3l-2.5 2.5-2.4-.6-.6-2.4z"/>',
    reglages: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    retour: '<path d="m15 6-6 6 6 6"/>',
  };
  const I = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;

  const statusBar = () => `<div class="sb" aria-hidden="true"><span class="num">18:10</span><span class="ic"><span style="width:17px;height:11px;clip-path:polygon(0 100%,25% 100%,25% 70%,0 70%,0 100%,33% 100%,33% 45%,58% 45%,58% 100%,66% 100%,66% 20%,91% 20%,91% 100%)"></span><span style="width:25px;height:12px;border-radius:4px"></span></span></div>`;

  // ---------- Blocs partagés ----------
  const aTraiter = (pc = false) => `
  <section class="bloc corail verdict" aria-labelledby="v">
    <h1 id="v"><span class="gros num">3</span><span class="mot">à traiter</span></h1>
    <ol class="liste">
      <li>
        <div class="it-h"><span class="pic">${I('croix')}</span>
          <div><h3>Éval it5 carte Monde</h3><p class="etat">Échouée <span class="doux">· cloud-ovh-1 · il y a 30 min</span></p></div></div>
        <p class="cause"><b>Moteur introuvable</b> : node a quitté avec le code 1 (tsconfig). 3 tentatives sur 3.</p>
        <div class="acts"><button class="pill noir">${I('relancer')}Relancer</button><button class="pill voile rondp" aria-label="Autres actions" title="Autres actions">${I('plus3')}</button></div>
      </li>
      <li>
        <div class="it-h"><span class="pic">${I('horsligne')}</span>
          <div><h3>PC salon</h3><p class="etat">Hors ligne <span class="doux">· vu il y a 26 h</span></p></div></div>
        <div class="acts"><button class="pill noir">${I('machines')}Voir la machine</button><button class="pill voile rondp" aria-label="Autres actions" title="Autres actions">${I('plus3')}</button></div>
      </li>
      <li>
        <div class="it-h"><span class="pic">${I('version')}</span>
          <div><h3>Version <span class="mono">ea67dc90</span></h3><p class="etat">À approuver <span class="doux">· en essai sur 1 machine</span></p></div></div>
        <div class="acts"><button class="pill noir">${I('check')}Approuver</button><button class="pill voile rondp" aria-label="Autres actions" title="Autres actions">${I('plus3')}</button></div>
      </li>
    </ol>
  </section>`;

  const r = 50, C = 2 * Math.PI * r, dash = (C * 212 / 300).toFixed(1);
  const enCours = () => `
  <section class="bloc bleu" aria-labelledby="ec">
    <div class="bh"><h2 id="ec">En cours</h2></div>
    <div class="vedette">
      <div class="anneau" role="img" aria-label="71 %, 212 sur 300 mises à jour">
        <svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="${r}" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="14"/>
        <circle cx="60" cy="60" r="${r}" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" stroke-dasharray="${dash} ${C.toFixed(1)}"/></svg>
        <div class="v"><b class="num">71<small>%</small></b></div>
      </div>
      <div><h3>Entraînement PPO it5</h3><p class="sous">MSI · <span class="num">212/300</span></p>
        <p class="fin"><span>Fin vers</span><b class="num">18:47</b></p></div>
    </div>
    <div class="duo"><div><span>Taux de victoire</span><b class="num">0,59</b></div><div><span>Meilleur</span><b class="num">0,62</b></div></div>
    <button class="ligne" style="border-top:2px solid var(--ligne);margin-top:12px"><span class="pic">${I('pause')}</span>
      <span class="tx"><b>3 évals en file</b><span style="color:var(--bleu-2)">Attendent le moteur réparé</span></span>${I('chev', 'chev')}</button>
  </section>`;

  const machinesBloc = () => `
  <section class="bloc menthe" aria-labelledby="mc">
    <div class="bh"><h2 id="mc">Machines</h2><span class="n num">4</span></div>
    ${[['horsligne', 'PC salon', 'Hors ligne', 'vu il y a 26 h'], ['pause', 'Portable Aubin', 'En pause', 'depuis 14:02'], ['occupee', 'MSI', 'Occupée', 'Entraînement PPO it5'], ['libre', 'cloud-ovh-1', 'Libre', 'aucune tâche compatible']]
      .map(([ic, n, e, c]) => `<button class="ligne"><span class="pic">${I(ic)}</span><span class="tx"><b>${n}</b><span><strong>${e}</strong> · ${c}</span></span>${I('chev', 'chev')}</button>`).join('')}
  </section>`;

  const dock = (actif, ouvert = false) => `
  <nav class="dock" aria-label="Navigation">
    <a class="ong ${actif === 'accueil' ? 'actif' : ''}" href="#">${I('accueil')}Accueil<span class="badge">3</span></a>
    <a class="ong ${actif === 'taches' ? 'actif' : ''}" href="#">${I('taches')}Tâches</a>
    <button class="creer ${ouvert ? 'ouvert' : ''}" aria-label="Créer">${I('plus')}</button>
    <a class="ong ${actif === 'machines' ? 'actif' : ''}" href="#">${I('machines')}Machines</a>
    <a class="ong ${actif === 'resultats' ? 'actif' : ''}" href="#">${I('resultats')}Résultats</a>
    <a class="ong ${actif === 'plus' ? 'actif' : ''}" href="#">${I('plus3')}Plus</a>
  </nav><div class="indic" aria-hidden="true"></div>`;

  const accueilTel = () => `
  <div class="tel">
    ${statusBar()}
    <div class="haut"><span class="direct"><i></i>En direct</span><span class="avatar" aria-label="Aubin">A</span></div>
    <label class="recherche">${I('cherche')}<span>Rechercher une tâche, une machine, une action</span></label>
    <main>${aTraiter()}${enCours()}${machinesBloc()}</main>
  </div>`;

  const screens = {
    accueil: () => accueilTel() + dock('accueil'),

    creer: () => accueilTel() + dock('accueil', true) + `
    <div class="voile-fond"></div>
    <div class="feuille" role="dialog" aria-label="Créer">
      <div class="poignee"></div>
      <div class="f-tete"><h2>Créer</h2><button class="fermer" aria-label="Fermer">${I('croix')}</button></div>
      <button class="choix"><span class="c" style="background:var(--bleu);color:#fff">${I('tache')}</span><b>Créer une tâche</b>${I('chev', 'chev')}</button>
      <button class="choix"><span class="c" style="background:var(--lilas)">${I('eval')}</span><b>Créer une évaluation</b>${I('chev', 'chev')}</button>
      <button class="choix"><span class="c" style="background:var(--menthe)">${I('ordi')}</span><b>Ajouter un ordinateur</b>${I('chev', 'chev')}</button>
    </div>`,

    tache: () => `
    <div class="plein">
      ${statusBar()}
      <div class="barre"><button class="fermer" aria-label="Retour">${I('retour')}</button><span class="fil">Tâches</span><button class="fermer" aria-label="Autres actions">${I('plus3')}</button></div>
      <section class="bloc corail tache-tete">
        <span class="pic l">${I('croix')}</span>
        <h1>Éval it5 carte Monde</h1>
        <p class="etat">Échouée <span class="doux">· il y a 30 min, à 17:40</span></p>
        <div class="tentatives"><b class="num">3/3</b><span>tentatives<br>sur cloud-ovh-1</span></div>
        <div class="boite-cause"><span class="lab">Cause</span><p>Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p></div>
      </section>
      <button class="bloc bleu ligne" style="padding:14px 20px;border-top:0;display:flex">
        <span class="pic">${I('pause')}</span><span class="tx"><b>Bloque aussi 3 évals en file</b><span style="color:var(--bleu-2)">Éval it5 lot 1, lot 2, lot 3</span></span>${I('chev', 'chev')}</button>
      <div class="segment" role="tablist"><button class="on" role="tab">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
      <div class="infos">
        <div class="r"><span>Type</span><b>Évaluation</b></div>
        <div class="r"><span>Machine</span><b>cloud-ovh-1</b></div>
        <div class="r"><span>Dernière tentative</span><b class="num">17:40</b></div>
      </div>
      <div class="ronds">
        <button class="rond"><span class="b">${I('ailleurs')}</span>Relancer ailleurs</button>
        <button class="rond"><span class="b">${I('journal')}</span>Voir le journal</button>
        <button class="rond"><span class="b">${I('classer')}</span>Classer</button>
      </div>
    </div>
    <div class="bas-fixe"><button class="pill noir large">${I('relancer')}Relancer</button></div><div class="indic" aria-hidden="true"></div>`,

    machines: () => `
    <div class="tel">
      ${statusBar()}
      <div class="haut"><span class="direct"><i></i>En direct</span><span class="avatar" aria-label="Aubin">A</span></div>
      <h1 class="titre-page">Machines</h1>
      <button class="pill soleil large" style="margin-bottom:12px">${I('ordi')}Ajouter un ordinateur</button>
      <section class="bloc menthe">
        <div class="bh"><h2>À mettre à jour</h2><span class="n num">2</span></div>
        <div class="maj"><span class="pic">${I('maj')}</span><div class="tx"><b>Portable Aubin</b><span>Agent 3.2 · 3.3 disponible</span></div><button class="pill noir petit">Mettre à jour</button></div>
        <div class="maj"><span class="pic">${I('horsligne')}</span><div class="tx"><b>PC salon</b><span>Agent 1.8 · trop ancien</span></div><button class="pill noir petit off" disabled>Hors ligne</button></div>
      </section>
      <section class="bloc menthe">
        <div class="bh"><h2>Toutes</h2><span class="n num">4</span></div>
        ${[
          ['horsligne', 'PC salon', 'Hors ligne', 'vu il y a 26 h', 'Intel Core i5‑10400F · 16 Go · RTX 3060<br>Moteur absent, installation interrompue', null],
          ['pause', 'Portable Aubin', 'En pause', 'depuis 14:02', 'AMD Ryzen 7 5800U · 8 cœurs · 16 Go', false],
          ['occupee', 'MSI', 'Occupée', 'Entraînement PPO it5', 'Processeur 71 % · GPU 88 % · mémoire 22,6/32 Go', true],
          ['libre', 'cloud-ovh-1', 'Libre', 'aucune tâche compatible', 'AMD EPYC 7543 · 8 cœurs · processeur 12 %', true],
        ].map(([ic, n, e, c, d, on]) => `<div class="m-ligne">
          <button class="ligne"><span class="pic">${I(ic)}</span><span class="tx"><b>${n}</b><span><strong>${e}</strong> · ${c}</span></span>${I('chev', 'chev')}</button>
          <p class="m-detail num">${d}</p>
          <button class="inter" role="switch" aria-checked="${!!on}" ${on === null ? 'disabled' : ''}><span>Accepte des tâches</span><span class="switch ${on ? 'on' : ''} ${on === null ? 'off-dis' : ''}"></span></button>
        </div>`).join('')}
      </section>
      <div class="vide"><b>Révoquées</b><span>Aucune</span></div>
    </div>` + dock('machines'),

    pc: () => {
      const pts = [[0, .18], [12, .21], [25, .26], [38, .29], [50, .33], [62, .35], [75, .40], [88, .42], [100, .46], [112, .48], [125, .52], [138, .53], [150, .55], [162, .58], [175, .60], [188, .62], [200, .60], [212, .59]];
      const X = x => (x / 300 * 520).toFixed(1), Y = y => (150 - (y - .1) / .6 * 150).toFixed(1);
      const d = pts.map(([x, y], k) => `${k ? 'L' : 'M'}${X(x)} ${Y(y)}`).join(' ');
      const rail = [['accueil', 'Accueil', 1], ['taches', 'Tâches'], ['machines', 'Machines'], ['resultats', 'Résultats']];
      const plus = [['branche', 'Versions du code'], ['pilote', 'Pilotage automatique'], ['journal', 'Journaux'], ['base', 'Stockage et publication'], ['cle', 'Accès et jetons'], ['pouls', 'Diagnostics'], ['atelier', 'Atelier'], ['reglages', 'Préférences']];
      return `
      <div class="pc">
        <nav class="rail" aria-label="Navigation">
          <div class="marque"><i></i>OpenFront</div>
          <button class="pill soleil">${I('plus')}Créer</button>
          ${rail.map(([i, l, b]) => `<a class="r-it ${b ? 'on' : ''}" href="#">${I(i)}${l}${b ? '<span class="badge">3</span>' : ''}</a>`).join('')}
          <div class="r-sep">Plus</div>
          ${plus.map(([i, l]) => `<a class="r-it p" href="#">${I(i)}${l}</a>`).join('')}
        </nav>
        <div class="centre">
          <div class="haut" style="height:44px;margin-bottom:10px"><span class="direct"><i></i>En direct</span></div>
          <label class="recherche">${I('cherche')}<span>Rechercher une tâche, une machine, une action</span></label>
          ${aTraiter(true)}
          <section class="bloc bleu cours-pc choisi" aria-labelledby="ec2">
            <div class="bh"><h2 id="ec2">En cours</h2><span style="font:600 14px/1 var(--f-texte);color:var(--bleu-2)">et 3 en file</span></div>
            <div class="ligne-c"><span class="pic">${I('occupee')}</span><div style="flex:1"><h3 style="font:800 18px/1.2 var(--f-titre)">Entraînement PPO it5</h3><span style="font-size:14px;color:var(--bleu-2)">MSI · fin vers 18:47</span></div><span class="p71 num">71<small>%</small></span></div>
            <div class="barre-p"><i></i></div>
            <div class="bas"><span class="num">212/300</span><span>Taux de victoire <span class="num">0,59</span></span></div>
          </section>
          ${machinesBloc()}
        </div>
        <section class="detail" aria-label="Détail">
          <div class="d-barre"><span class="fil">Tâches ${I('chev')} Entraînement</span><button class="fermer" aria-label="Fermer le détail">${I('croix')}</button></div>
          <div class="bloc bleu d-vedette">
            <div class="top"><div><h2>Entraînement PPO it5</h2><p class="etat">${I('occupee')} En cours <span class="doux" style="color:var(--bleu-2)">· MSI · démarré à 16:40</span></p></div><span class="pic l">${I('tache')}</span></div>
            <div class="grand">
              <span class="pct num">71<small>%</small></span>
              <div class="c"><span>Mises à jour</span><b class="num">212/300</b></div>
              <div class="c"><span>Fin vers</span><b class="num">18:47</b></div>
            </div>
            <div class="barre-p"><i></i></div>
            <div class="acts"><button class="pill blanc">${I('pause')}Suspendre</button><button class="pill voile">${I('stop')}Annuler</button></div>
          </div>
          <div class="segment" role="tablist" style="max-width:520px"><button class="on">Résumé</button><button>Métriques</button><button>Journal</button><button>Configuration</button></div>
          <div class="bloc lilas courbe">
            <h3>Taux de victoire</h3>
            <div class="val"><b class="num">0,59</b><span>Meilleur<b class="num">0,62</b></span><span>Perte<b class="num">0,33</b></span></div>
            <svg viewBox="0 0 520 150" preserveAspectRatio="none" role="img" aria-label="Taux de victoire par mise à jour, de 0,18 à 0,59, meilleur 0,62">
              ${[.2, .4, .6].map(v => `<line x1="0" x2="520" y1="${Y(v)}" y2="${Y(v)}" stroke="rgba(21,23,43,.18)" stroke-width="1.5" stroke-dasharray="3 5"/>`).join('')}
              <line x1="${X(212)}" x2="520" y1="${Y(.59)}" y2="${Y(.59)}" stroke="rgba(21,23,43,.35)" stroke-width="2" stroke-dasharray="2 6" stroke-linecap="round"/>
              <path d="${d}" fill="none" stroke="#15172B" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>
              <circle cx="${X(188)}" cy="${Y(.62)}" r="6" fill="#C9B8FF" stroke="#15172B" stroke-width="3"/>
              <circle cx="${X(212)}" cy="${Y(.59)}" r="8" fill="#15172B"/>
            </svg>
            <div class="axe"><span>0</span><span class="num" style="position:absolute;left:calc(70.67% - 12px)">212</span><span>300</span></div>
          </div>
          <div class="infos d-infos">
            <div class="r"><span>Machine</span><b>MSI</b></div>
            <div class="r"><span>Démarré</span><b class="num">16:40, il y a 1 h 30</b></div>
            <div class="r"><span>GPU</span><b class="num">88 %</b></div>
            <div class="r"><span>Ensuite</span><b>3 évals en file</b></div>
          </div>
        </section>
      </div>`;
    },
  };
  document.getElementById('app').innerHTML = (screens[ecran] || screens.accueil)();
})();
