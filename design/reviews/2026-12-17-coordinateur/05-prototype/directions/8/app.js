// Direction 8 « Interface de jeu » : maquette statique. ?ecran=accueil|tache|machines|creer  ?appareil=pc  ?theme=clair|sombre
(() => {
  const q = new URLSearchParams(location.search);
  const theme = q.get('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'sombre' : 'clair');
  const ecran = q.get('ecran') || 'accueil';
  const pc = q.get('appareil') === 'pc';
  document.documentElement.dataset.theme = theme;
  if (q.get('plein')) document.documentElement.classList.add('plein'); // capture pleine page : barres fixées en bas du document

  // Icônes : trait 2 px, extrémités rondes, grille 24
  const P = {
    accueil: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    taches: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01" stroke-width="3"/>',
    machines: '<rect x="3" y="4" width="18" height="12" rx="1"/><path d="M8 20h8M12 16v4"/>',
    resultats: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
    plus3: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    loupe: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
    relancer: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
    ailleurs: '<path d="M4 17h11"/><path d="M11 13l4 4-4 4"/><rect x="15" y="3" width="6" height="6" rx="1"/><path d="M4 17V9a3 3 0 0 1 3-3h8"/>',
    journal: '<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    classer: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10h14V9M10 13h4"/>',
    chev: '<path d="M9 6l6 6-6 6"/>',
    fermer: '<path d="M6 6l12 12M18 6L6 18"/>',
    pause: '<path d="M9 5v14M15 5v14"/>',
    oeil: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    approuver: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    maj: '<path d="M12 4v11M7 10l5 5 5-5M4 20h16"/>',
    branche: '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="8" r="2"/><path d="M6 7v10M18 10c0 4-6 3-12 7"/>',
    pilote: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    disque: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    cle: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M15 8l2 2"/>',
    diag: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    atelier: '<path d="M14.5 5.5a4 4 0 0 0-5 5L4 16l4 4 5.5-5.5a4 4 0 0 0 5-5l-2.5 2.5-3-1-1-3z"/>',
    reglages: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    annuler: '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    eval: '<path d="M4 20h16"/><path d="M6 16l4-5 3 3 5-7"/><circle cx="18" cy="7" r="1.5"/>',
    cpu: '<rect x="6" y="6" width="12" height="12" rx="1"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  };
  const ic = (n, c = '') => `<svg class="ic ${c}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;

  // Pastilles d'unité : une forme par état (lisible sans couleur)
  const F = {
    occupee: c => `<polygon points="12,2 21,7 21,17 12,22 3,17 3,7" fill="${c}"/><path d="M9 12h6" stroke="var(--panneau)" stroke-width="2.5" stroke-linecap="round"/>`,
    encours: c => `<polygon points="12,2 21,7 21,17 12,22 3,17 3,7" fill="${c}"/><path d="M10 8.5l5 3.5-5 3.5z" fill="${c === '#fff' ? 'var(--bleu)' : 'var(--panneau)'}"/>`,
    libre: c => `<circle cx="12" cy="12" r="9" fill="${c}"/>`,
    pause: c => `<rect x="3" y="3" width="18" height="18" rx="2" fill="${c}"/><path d="M9.5 8v8M14.5 8v8" stroke="var(--panneau)" stroke-width="2.5" stroke-linecap="round"/>`,
    horsligne: c => `<polygon points="12,2.5 21.5,12 12,21.5 2.5,12" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round"/><path d="M8 16L16 8" stroke="${c}" stroke-width="2.5" stroke-linecap="round"/>`,
    echec: c => `<polygon points="8,2 16,2 22,8 22,16 16,22 8,22 2,16 2,8" fill="${c}"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>`,
    echecB: () => `<polygon points="8,2 16,2 22,8 22,16 16,22 8,22 2,16 2,8" fill="#fff"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke="var(--rouge)" stroke-width="2.8" stroke-linecap="round"/>`,
    approuver: c => `<path d="M12 2l9 3.5v6.5c0 5-3.8 8.6-9 10-5.2-1.4-9-5-9-10V5.5z" fill="${c}"/><path d="M8.5 12l2.5 2.5 4.5-5" stroke="var(--panneau)" stroke-width="2.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`,
    triangle: c => `<path d="M12 3l10 18H2z" fill="${c}"/><path d="M12 10v5" stroke="var(--panneau)" stroke-width="2.4" stroke-linecap="round"/><circle cx="12" cy="18" r="1.3" fill="var(--panneau)"/>`,
    file: c => `<circle cx="12" cy="12" r="8.5" fill="none" stroke="${c}" stroke-width="2.5"/><path d="M12 7.5V12l3 2" stroke="${c}" stroke-width="2.2" fill="none" stroke-linecap="round"/>`,
    alerte: () => `<polygon points="8,2 16,2 22,8 22,16 16,22 8,22 2,16 2,8" fill="#fff"/><path d="M12 6.5v7" stroke="var(--rouge)" stroke-width="3" stroke-linecap="round"/><circle cx="12" cy="17.2" r="1.8" fill="var(--rouge)"/>`,
  };
  const u = (f, c, cls = 'unite') => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${F[f](c)}</svg>`;
  const logo = `<svg class="logo" viewBox="0 0 28 28" aria-hidden="true"><rect x="1" y="1" width="12" height="12" fill="var(--bleu)"/><rect x="15" y="1" width="12" height="12" fill="var(--rouge)"/><rect x="1" y="15" width="12" height="12" fill="var(--or)"/><rect x="15" y="15" width="12" height="12" fill="var(--vert)"/></svg>`;
  const seg = (n = 30, plein = 21, entame = true) => Array.from({ length: n }, (_, i) => `<i class="${i < plein ? 'p' : i === plein && entame ? 'd' : ''}"></i>`).join('');
  const piste = (pct, n = 10) => `<span class="piste">${Array.from({ length: n }, (_, i) => `<i class="${i < Math.round(pct * n / 100) ? '' : 'v'}"></i>`).join('')}</span>`;
  const statut = `<div class="statut" aria-hidden="true"><span>18:10</span><span class="ind"><svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4" fill="currentColor"/><rect x="5" y="5" width="3" height="7" fill="currentColor"/><rect x="10" y="2" width="3" height="10" fill="currentColor"/><rect x="15" y="0" width="3" height="12" fill="currentColor"/></svg><span class="bat"><i></i></span></span></div>`;

  // ───── Blocs partagés ─────
  const traiter = (compact) => `
  <section class="verdict" aria-label="Verdict">
    ${u('alerte', '', 'emb')}
    <div><h1><b>3</b> à traiter</h1><div class="v-sous">1 échec · 1 hors ligne · 1 version</div></div>
  </section>
  <div class="traiter">
    <article class="carte rouge">
      <div class="ligne1"><span class="etat rouge">${u('echec', 'var(--t-rouge)', 'unite ic-s')}Échouée</span><span>3 tentatives sur 3 · il y a 30 min</span></div>
      <h2>Éval it5 carte Monde</h2>
      <p class="cause mono">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
      <div class="actions"><button class="btn bleu ${compact ? '' : 'grow grand'}">${ic('relancer')}Relancer</button><button class="btn neutre carre" aria-label="Autres actions" title="Autres actions">${ic('plus3')}</button></div>
    </article>
    <article class="carte rouge">
      <div class="ligne1"><span class="etat rouge">${u('horsligne', 'var(--t-rouge)', 'unite ic-s')}Hors ligne</span><span>vue il y a 26 h</span></div>
      <h2>PC salon</h2>
      <p class="sous">Moteur absent · installation interrompue</p>
      <div class="actions"><button class="btn neutre ${compact ? '' : 'grow'}">${ic('oeil')}Voir la machine</button><button class="btn neutre carre" aria-label="Autres actions" title="Autres actions">${ic('plus3')}</button></div>
    </article>
    <article class="carte or">
      <div class="ligne1"><span class="etat or">${u('approuver', 'var(--t-or)', 'unite ic-s')}À approuver</span><span>En essai sur 1 machine</span></div>
      <h2>Version <span class="mono">ea67dc90</span></h2>
      <p class="sous">Remplacerait <span class="mono">d4865a22</span> sur toutes les machines</p>
      <div class="actions"><button class="btn or ${compact ? '' : 'grow'}">${ic('approuver')}Approuver</button><button class="btn neutre carre" aria-label="Autres actions" title="Autres actions">${ic('plus3')}</button></div>
    </article>
  </div>`;

  const machinesAccueil = `
  <div class="titre-section"><h2>Machines</h2><span class="n">4</span><button class="lien">Tout voir${ic('chev', 'ic-s')}</button></div>
  <div class="unites">
    <button class="u">${u('horsligne', 'var(--t-rouge)')}<span class="info"><span class="nom">PC salon</span><br><span class="det"><span class="etat rouge">Hors ligne</span> · vue il y a 26 h</span></span>${ic('chev', 'chev ic-s')}</button>
    <button class="u">${u('pause', 'var(--t-or)')}<span class="info"><span class="nom">Portable Aubin</span><br><span class="det"><span class="etat or">En pause</span> · depuis 14:02</span></span>${ic('chev', 'chev ic-s')}</button>
    <button class="u">${u('occupee', 'var(--t-bleu)')}<span class="info"><span class="nom">MSI</span><br><span class="det"><span class="etat bleu">Occupée</span> · Entraînement PPO it5</span></span><span class="barre">71 %${piste(71)}</span>${ic('chev', 'chev ic-s')}</button>
    <button class="u">${u('libre', 'var(--t-vert)')}<span class="info"><span class="nom">cloud-ovh-1</span><br><span class="det"><span class="etat vert">Libre</span> · aucune tâche compatible</span></span><span class="barre">12 %${piste(12)}</span>${ic('chev', 'chev ic-s')}</button>
  </div>`;

  const campagne = (pcMode) => `
  <section class="campagne sur-bleu" aria-label="Entraînement en cours">
    <div class="c-haut"><span class="etat">${u('encours', '#fff', 'unite ic-s')}En cours</span><span>· depuis 16:40</span><span class="machine">${ic('machines', 'ic-s')}MSI</span></div>
    ${pcMode ? '' : '<h3>Entraînement PPO it5</h3>'}
    <div class="score"><span class="val">212<small>/300</small></span><span class="pct">71 %</span><span class="fin">Fin vers<b>18:47</b></span></div>
    <div class="segments" role="img" aria-label="212 mises à jour sur 300">${seg()}</div>
    <div class="c-stats"><span>Taux de victoire <b>0,59</b></span><span>meilleur 0,62</span></div>
    ${pcMode ? '' : `<div class="jetons">
      <button class="jeton"><span class="rond">${ic('pause')}</span>Suspendre</button>
      <button class="jeton"><span class="rond">${ic('journal')}</span>Journal</button>
      <button class="jeton"><span class="rond">${ic('resultats')}</span>Courbes</button>
      <button class="jeton"><span class="rond">${ic('chev')}</span>Ouvrir</button>
    </div>`}
  </section>`;

  const fileRow = `<button class="file">${u('file', 'var(--ink-2)', 'unite ic-s')}<span><b>3 en file</b> <span class="muted">· attendent le moteur réparé</span></span>${ic('chev', 'chev ic-s')}</button>`;

  const onglets = `
  <nav class="onglets" aria-label="Navigation">
    <button class="og actif" aria-current="page">${ic('accueil')}Accueil<span class="badge">3</span></button>
    <button class="og">${ic('taches')}Tâches</button>
    <button class="creer" aria-label="Créer"><span class="rond">${ic('plus')}</span>Créer</button>
    <button class="og">${ic('machines')}Machines</button>
    <button class="og">${ic('resultats')}Résultats</button>
    <button class="og">${ic('plus3')}Plus</button>
  </nav>`;

  const enTete = `
  <header class="tete">
    <div class="marque">${logo}OpenFront SI</div>
    <span class="frais"><span class="pt"></span>En direct</span>
    <button class="avatar" aria-label="Compte et préférences"><span>A</span></button>
  </header>
  <button class="recherche">${ic('loupe')}Rechercher ou lancer une action</button>`;

  const accueilM = () => `<div class="phone">${statut}<main class="page">${enTete}${traiter(false)}
    <div class="titre-section"><h2>En cours</h2><span class="n">1 · 3 en file</span></div>
    ${campagne(false)}${fileRow}${machinesAccueil}</main>${onglets}</div>`;

  const creerM = () => `${accueilM()}<div class="voile"></div>
  <section class="creer-f" role="dialog" aria-label="Créer">
    <div class="poignee" style="width:40px;height:5px;border-radius:3px;background:var(--liseré-fort);margin:8px auto 4px"></div>
    <div class="f-tete"><h2 style="margin:0;margin-right:auto;font:900 22px var(--f-titre)">Créer</h2><button class="btn-rond" aria-label="Fermer">${ic('fermer')}</button></div>
    <button class="choix"><span class="tuile bleu">${ic('taches')}</span><span class="t">Créer une tâche</span>${ic('chev', 'chev ic-s')}</button>
    <button class="choix"><span class="tuile or">${ic('eval')}</span><span class="t">Créer une évaluation</span>${ic('chev', 'chev ic-s')}</button>
    <button class="choix"><span class="tuile vert">${ic('machines')}</span><span class="t">Ajouter un ordinateur</span>${ic('chev', 'chev ic-s')}</button>
  </section>`;

  const tacheM = () => `<div class="phone feuille" style="padding-top:12px">
    <main class="page"><div class="poignee"></div>
    <div class="f-tete"><span class="fil">Tâches › Évaluation</span><button class="btn-rond" aria-label="Favori">${'<svg class="ic" viewBox="0 0 24 24"><path d="M12 3l2.7 5.6 6.1.8-4.5 4.3 1.1 6.1L12 16.9 6.6 19.8l1.1-6.1-4.5-4.3 6.1-.8z"/></svg>'}</button><button class="btn-rond" aria-label="Fermer">${ic('fermer')}</button></div>
    <h1 class="f-titre">Éval it5 carte Monde</h1>
    <section class="mission">${u('echecB', '', 'emb')}<div><div class="m-etat">Échouée</div><div class="m-sous">à 17:40 · il y a 30 min</div></div>
      <div class="tent"><b>3/3</b>tentatives<div class="tentatives"><i></i><i></i><i></i></div></div></section>
    <div class="segm" role="tablist"><button class="actif" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
    <div class="bloc"><div class="b-tete">Cause</div><p class="cause-l mono">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p></div>
    <div class="bloc bloque">
      <button class="lie">${u('file', 'var(--t-or)')}<span><span class="nom">Bloque aussi 3 évals en file</span><br><span class="det">Éval it5 lot 1, lot 2, lot 3</span></span>${ic('chev', 'chev ic-s')}</button>
    </div>
    <div class="bloc"><dl class="faits">
      <dt style="border-top:0">Machine</dt><dd style="border-top:0">${u('libre', 'var(--t-vert)', 'unite ic-s')}cloud-ovh-1</dd>
      <dt>Type</dt><dd>Évaluation</dd>
      <dt>Tentatives</dt><dd>3 sur 3</dd>
      <dt>Échec</dt><dd>17:40</dd>
    </dl></div>
    </main>
    <div class="dock">
      <button class="btn bleu grand" style="width:100%">${ic('relancer')}Relancer</button>
      <div class="jetons">
        <button class="jeton"><span class="rond">${ic('ailleurs')}</span>Relancer ailleurs</button>
        <button class="jeton"><span class="rond">${ic('journal')}</span>Journal</button>
        <button class="jeton"><span class="rond">${ic('classer')}</span>Classer</button>
      </div>
    </div></div>`;

  const levier = (on, lib, dis) => `<button class="levier ${on ? 'on' : ''}" role="switch" aria-checked="${on}" ${dis ? 'aria-disabled="true"' : ''}><span class="rail"><span class="tige"></span></span>${lib}</button>`;
  const jauge = (lib, pct, val) => `<div class="jauge"><span>${lib}</span>${piste(pct, 20)}<b>${val}</b></div>`;

  const machinesM = () => `<div class="phone">${statut}<main class="page">
    <div class="m-tete"><h1>Machines</h1><span class="n">4</span><button class="btn-rond" aria-label="Rechercher">${ic('loupe')}</button></div>
    <button class="btn vert grand ajout"><span class="plus">${ic('plus')}</span>Ajouter un ordinateur${ic('chev', 'chev ic-s')}</button>
    <section class="groupe-maj">
      <div class="g-tete">${u('triangle', 'var(--t-or)', 'unite ic-s')}À mettre à jour<span class="muted">2 machines</span></div>
      <div class="maj"><span><span class="nom">Portable Aubin</span><br><span class="det">Agent 3.2 · Mise à jour 3.3 disponible</span></span><button class="btn or">${ic('maj', 'ic-s')}Mettre à jour</button></div>
      <div class="maj"><span><span class="nom">PC salon</span><br><span class="det">Agent 1.8 · Agent trop ancien · hors ligne</span></span></div>
    </section>
    <div class="titre-section"><h2>Toutes</h2></div>
    <article class="fiche">
      <div class="f1">${u('horsligne', 'var(--t-rouge)')}<div class="info"><div class="nom">PC salon</div><div class="det"><span class="etat rouge">Hors ligne</span> · vue il y a 26 h</div></div>${ic('chev', 'chev ic-s')}</div>
      <div class="mat">i5-10400F · 6 cœurs · 16 Go · RTX 3060 · Moteur absent</div>
      <button class="lie" style="padding:6px 0 0 34px;min-height:48px">${ic('journal', 'ic-s')}<span><span class="nom">Journal d'installation</span><br><span class="det">Interrompue à « Collecting torch »</span></span>${ic('chev', 'chev ic-s')}</button>
    </article>
    <article class="fiche">
      <div class="f1">${u('pause', 'var(--t-or)')}<div class="info"><div class="nom">Portable Aubin</div><div class="det"><span class="etat or">En pause</span> · depuis 14:02</div></div>${levier(true, 'Pause')}</div>
      <div class="mat">Ryzen 7 5800U · 8 cœurs · 16 Go · agent 3.2</div>
    </article>
    <article class="fiche">
      <div class="f1">${u('occupee', 'var(--t-bleu)')}<div class="info"><div class="nom">MSI</div><div class="det"><span class="etat bleu">Occupée</span> · Entraînement PPO it5</div></div>${levier(false, 'Pause')}</div>
      <div class="mat">i7-13700H · 16 cœurs · 32 Go · RTX 4070</div>
      <div class="acti" style="grid-template-columns:1fr">${jauge('Processeur', 71, '71 %')}${jauge('GPU', 88, '88 %')}${jauge('Mémoire', 71, '22,6/32')}</div>
    </article>
    <article class="fiche">
      <div class="f1">${u('libre', 'var(--t-vert)')}<div class="info"><div class="nom">cloud-ovh-1</div><div class="det"><span class="etat vert">Libre</span> · aucune tâche compatible</div></div>${levier(false, 'Pause')}</div>
      <div class="mat">EPYC 7543 · 8 cœurs · 16 Go · sans GPU</div>
      <div class="acti" style="grid-template-columns:1fr">${jauge('Processeur', 12, '12 %')}</div>
    </article>
    <button class="revoq">${ic('cle', 'ic-s')}Machines révoquées${ic('chev', 'chev ic-s')}</button>
    </main>${onglets.replace('og actif" aria-current="page"', 'og"').replace('<button class="og">' + ic('machines'), '<button class="og actif" aria-current="page">' + ic('machines'))}</div>`;

  // Courbe du taux de victoire (mises à jour 0 → 212), meilleur 0,62
  const courbe = () => {
    const pts = [[0, .41], [20, .43], [40, .45], [60, .49], [80, .51], [100, .53], [120, .55], [140, .58], [160, .62], [180, .60], [200, .58], [212, .59]];
    const W = 480, H = 150, x0 = 34, y0 = 10, w = W - x0 - 20, h = H - 34;
    const X = v => x0 + v / 300 * w, Y = v => y0 + (0.70 - v) / 0.30 * h;
    const d = pts.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join(' ');
    const grid = [.4, .5, .6, .7].map(v => `<line x1="${x0}" x2="${x0 + w}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--liseré)" stroke-width="1"/><text class="ax" x="${x0 - 6}" y="${Y(v) + 4}" text-anchor="end">${String(v.toFixed(1)).replace('.', ',')}</text>`).join('');
    const xs = [0, 100, 200, 300].map(v => `<text class="ax" x="${X(v)}" y="${H - 8}" text-anchor="middle">${v}</text>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Taux de victoire de 0,41 à 0,59 sur 212 mises à jour, meilleur 0,62">
      ${grid}${xs}
      <rect x="${X(212)}" y="${y0}" width="${X(300) - X(212)}" height="${h}" fill="var(--panneau-2)"/>
      <text class="ax" x="${(X(212) + X(300)) / 2}" y="${y0 + 14}" text-anchor="middle">reste 88</text>
      <line x1="${x0}" x2="${x0 + w}" y1="${Y(.62)}" y2="${Y(.62)}" stroke="var(--t-or)" stroke-width="1.5" stroke-dasharray="4 4"/>
      <path d="${d}" fill="none" stroke="var(--t-bleu)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
      <rect x="${X(160) - 5}" y="${Y(.62) - 5}" width="10" height="10" transform="rotate(45 ${X(160)} ${Y(.62)})" fill="var(--t-or)"/>
      <circle cx="${X(212)}" cy="${Y(.59)}" r="6" fill="var(--t-bleu)" stroke="var(--panneau)" stroke-width="2"/>
    </svg>`;
  };

  const railItem = (i, lib, actif, extra = '', p = '') => `<button class="ri ${actif ? 'actif' : ''} ${p}">${ic(i, 'ic-s')}${lib}${extra}</button>`;
  const accueilPC = () => `<div class="pc">
    <nav class="rail" aria-label="Navigation">
      <div class="marque">${logo}OpenFront SI</div>
      <button class="btn or creer-pc">${ic('plus')}Créer</button>
      ${railItem('accueil', 'Accueil', true, '<span class="badge">3</span>')}
      ${railItem('taches', 'Tâches')}${railItem('machines', 'Machines')}${railItem('resultats', 'Résultats')}
      <div class="sep">Plus</div>
      ${railItem('branche', 'Versions du code', false, '', 'p')}${railItem('pilote', 'Pilotage automatique', false, '', 'p')}${railItem('journal', 'Journaux', false, '', 'p')}${railItem('disque', 'Stockage et publication', false, '', 'p')}${railItem('cle', 'Accès et jetons', false, '', 'p')}${railItem('diag', 'Diagnostics', false, '', 'p')}${railItem('atelier', 'Atelier', false, '', 'p')}${railItem('reglages', 'Préférences', false, '', 'p')}
      <div class="pied"><span style="width:8px;height:8px;border-radius:50%;background:currentColor"></span>En direct</div>
    </nav>
    <main class="liste">
      <div class="l-tete"><button class="recherche">${ic('loupe', 'ic-s')}Rechercher ou lancer une action</button></div>
      ${traiter(true)}
      <div class="titre-section"><h2>En cours</h2><span class="n">1</span></div>
      <button class="selection" aria-current="true">${u('encours', 'var(--t-bleu)')}<span><span class="nom">Entraînement PPO it5</span><br><span class="det"><span class="etat bleu">En cours</span> · MSI · fin vers 18:47</span></span><span class="mini"><b>212</b>/300<span class="sp">${seg(30, 21, false).replace(/class="d"/g, '')}</span></span></button>
      ${fileRow}
      <div class="titre-section"><h2>Machines</h2><span class="n">4</span></div>
      <div class="ent cols"><span></span><span>Nom</span><span>État</span><span>Processeur</span><span>Agent</span><span></span></div>
      <div class="unites">
        <button class="u cols">${u('horsligne', 'var(--t-rouge)')}<span class="nom">PC salon</span><span class="det"><span class="etat rouge">Hors ligne</span> · 26 h</span><span class="det">sans mesure</span><span class="ver alerte">1.8</span>${ic('chev', 'chev ic-s')}</button>
        <button class="u cols">${u('pause', 'var(--t-or)')}<span class="nom">Portable Aubin</span><span class="det"><span class="etat or">En pause</span> · 14:02</span><span class="det">sans mesure</span><span class="ver alerte">3.2</span>${ic('chev', 'chev ic-s')}</button>
        <button class="u cols">${u('occupee', 'var(--t-bleu)')}<span class="nom">MSI</span><span class="det"><span class="etat bleu">Occupée</span> · PPO it5</span><span class="barre">71 %${piste(71)}</span><span class="ver">3.3</span>${ic('chev', 'chev ic-s')}</button>
        <button class="u cols">${u('libre', 'var(--t-vert)')}<span class="nom">cloud-ovh-1</span><span class="det"><span class="etat vert">Libre</span></span><span class="barre">12 %${piste(12)}</span><span class="ver">3.3</span>${ic('chev', 'chev ic-s')}</button>
      </div>
    </main>
    <aside class="detail" aria-label="Détail">
      <div class="d-tete"><span class="fil">Tâches › Entraînement</span><button class="btn-rond" aria-label="Ouvrir en plein écran">${ic('chev')}</button><button class="btn-rond" aria-label="Fermer">${ic('fermer')}</button></div>
      <h1 class="d-titre">Entraînement PPO it5</h1>
      ${campagne(true)}
      <div class="segm" role="tablist"><button class="actif" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
      <div class="bloc courbe"><div class="c-tete"><span class="l">Taux de victoire</span><b>0,59</b><span class="best"><svg width="10" height="10" viewBox="0 0 10 10"><rect x="1.5" y="1.5" width="7" height="7" transform="rotate(45 5 5)" fill="var(--t-or)"/></svg>meilleur 0,62</span></div>${courbe()}</div>
      <div class="deux">
        <div class="bloc"><dl class="faits"><dt style="border-top:0">Perte</dt><dd style="border-top:0">0,33</dd><dt>Démarré</dt><dd>16:40</dd><dt>Fin estimée</dt><dd>18:47</dd></dl></div>
        <div class="bloc"><dl class="faits"><dt style="border-top:0">GPU</dt><dd style="border-top:0">88 %</dd><dt>VRAM</dt><dd>7,9/12 Go</dd><dt>Mémoire</dt><dd>22,6/32 Go</dd></dl></div>
      </div>
      <div class="d-actions"><button class="btn bleu grow">${ic('pause')}Suspendre</button><button class="btn danger">${ic('annuler')}Annuler</button></div>
    </aside>
  </div>`;

  const R = pc ? { accueil: accueilPC } : { accueil: accueilM, tache: tacheM, machines: machinesM, creer: creerM };
  document.getElementById('app').innerHTML = (R[ecran] || R.accueil)();
})();
