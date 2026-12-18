# Critique du mix « Noir carbone × matière » (directions 5 et 9)

Date : 17 déc. 2026 · Rôle : ui-critic, indépendant, n'a pas participé à la conception.
Objet : `05-prototype/directions/5/` (`index.html`, `style.css`, `app.js`), ouvert en `file://` avec Playwright.
Preuves : `04-critique/mix/` (captures `m-*` à 390 × 844 isMobile/hasTouch ×2, `d-*` à 1280 × 800), scripts `parcours.js`, `mesures2.js`, `mesures3.js`, journaux `parcours.log`, `mesures2.log`, `mesures3.log`.
Limite des captures : le conteneur n'a pas SF Pro ; comme l'auteur, j'ai forcé « Liberation Sans ». Les largeurs de texte sur iPhone peuvent varier de quelques pixels.

---

## 1. Verdict (pour Aubin)

1. Oui, ça fait premium : noir profond, citron rare sur le « 3 », boutons en relief, ombres en couches, verre sur le dock, glissière soignée. C'est de loin la version la plus aboutie, et elle est très loin de l'existant.
2. Mais ce n'est pas vraiment un mélange : c'est **la mise en page de la 9, presque bloc pour bloc, repeinte aux couleurs de la 5**. La 5 apporte le citron, les petits libellés en police fixe, les graduations de l'anneau, les interrupteurs et la grosse heure de fin. Ce n'est donc pas « une 5 maquillée », c'est plutôt l'inverse.
3. Réussi : le verdict en grand, une action principale par carte, la cause de l'échec lisible dès l'accueil, la glissière qui demande quand même une confirmation, le thème sombre.
4. Raté : sur iPhone, **l'heure de fin « 18:47 » est coupée** dans la fiche de l'entraînement (« 18:4 »). « Suspendre » coupe l'entraînement en 1 tap sans confirmation. « Relancer ailleurs » propose la machine qui vient d'échouer.
5. Les effets sont plutôt bien dosés (3 surfaces floutées au plus, mesuré). Le grain et la lueur corail se voient à peine. Le « translucide » des cartes ne se remarque presque pas.
6. Le thème clair tient la route, mais il est un cran en dessous : le bloc vedette reste un pavé noir-olive au milieu du beige.

## 2. Score par dimension

Repère : baseline 33/100.

| Dimension | Score | Preuve | Défaut principal | Solution |
|---|---|---|---|---|
| Réussite des tâches, ergonomie | **17/25** | `parcours.log` : T1 0 tap, T2 1 tap, T4 2 taps, T6 2 gestes ; `m-08`, `mesures3.log` | L'heure de fin déborde de 43 px à 390 px (73 px à 360 px). « Relancer ailleurs » n'a ni présélection ni validation. Suspendre sans confirmation. T5 et Résultats ne sont pas dessinés. | Voir P0-1, P1-1, P1-2 |
| Composition | **10/15** | `m-01`, `m-02` : 3 cartes à traiter de 207 à 212 px, vedette à y = 928 | La rangée de pastilles (44 px + marges) répète les 3 cartes juste en dessous. La glissière, au repos, est à moitié sous le dock (724–784 contre un dock à 758). | Retirer les pastilles sur iPhone, ajouter un fondu sous le dock |
| Hiérarchie | **10/15** | `m-01` : « Autres actions » fait 50 % de la largeur, à côté du bouton principal | « Autres actions » pèse autant que Relancer ; dans la carte Version, il prend toute la largeur | Bouton secondaire compact (P2-1) |
| Actions et composants | **9/15** | `m-06`, `m-13`, `parcours.log` (« Ignorer », « Annuler ») | Vocabulaire hors §3.2/§5 ; la confirmation d'approbation n'a ni date, ni signature, ni résultat de l'essai ; « Ajouter un ordinateur » ouvre la feuille Créer générique | P1-3, P1-4, P2-5 |
| Cohérence esthétique | **8/10** | `m-02`, `m-21`, `d-01` | Les rayons sont cohérents (13/14/20/22/24/28/30 px), mais il y en a 7. Le bloc vedette, toujours sombre, casse le thème clair. | Voir la question 1 pour Aubin |
| Personnalisation et états | **5/10** | Thème Système/Clair/Sombre mémorisé, `?etat=calme` (`m-24`) | Ni chargement, ni hors ligne, ni lecture seule, ni données anciennes (SYNTHESE, correction 2). Après « Suspendre », MSI reste « Occupée » alors que sa tâche est suspendue. | P1-2, plus les états à dessiner |
| Responsive | **3/5** | Pas de débordement de page (390/390) ; 3 volets 236/480/540 px | Rognage dans la feuille Entraînement ; 66 px vides sous le détail du PC | P0-1 |
| Accessibilité | **2/5** | Contraste ≥ 5,33:1 sur tout texte actif mesuré ; `parcours.log` (clavier) | Le focus revient sur `BODY` après chaque action. Le Tab sort des feuilles `aria-modal`. Les feuilles sont nommées `detail`, `approve`, `pause-msi`. | P1-5 |
| **Total** | **64/100** | | | |

## 3. Tests de tâches exécutés

Les taps sont comptés par moi dans `parcours.js`, confirmations comprises.

| Tâche | Budget | Attendu | Observé | Actions | Résultat | Preuve |
|---|---|---|---|---|---|---|
| T1 Voir si tout tourne | 0 tap, 0 défilement | Verdict et 1er élément au-dessus de 600 px | Verdict en bas à 140 px, « Relancer » en bas à 402 px | 0 | **Réussi** | `m-01` |
| T2 Lire la cause | 1 | Cause en entier | Cause entière **déjà sur l'accueil** (0 tap), et en tête de la feuille (1 tap, y = 295) | 0 ou 1 | **Réussi** | `m-01`, `m-04` |
| T2 Relancer | 2 | L'alerte disparaît d'elle-même | 1 tap depuis l'accueil, 2 depuis la fiche ; verdict « 2 à traiter », badge 2, la fiche montre « En file » | 1 ou 2 | **Réussi** | `m-05` |
| T2 Relancer ailleurs | 4 | La machine libre et compatible présélectionnée, les incompatibles grisées, puis valider | 5 lignes sans présélection. **cloud-ovh-1 (moteur introuvable) et MSI (occupée) sont choisissables.** Toucher une ligne relance tout de suite, sans validation, et le message ne nomme pas la machine. | 3 | **Partiel** (sous le budget, mais le choix proposé est faux) | `m-06` |
| T3 Voir l'entraînement | 1 | Progression, fin estimée, courbe sans défiler | 1 tap (« Ouvrir »), mais **« 18:47 » est coupé en « 18:4 »** sur iPhone | 1 | **Échec visuel** | `m-08`, `m-17`, `mesures3.log` |
| T3 Onglets Métriques, Journal, Configuration | – | Contenu | Courbe avec axes, journal, configuration : rien de cassé | 3 | Réussi | `m-09-*` |
| T3 Résultat d'une éval | 2 | Résultats › ligne | L'onglet Résultats est inactif | – | **Impossible** (écran absent) | – |
| T4 Pause de MSI (occupée) | 3 | Confirmation avec le nom et l'avancement de la tâche | Interrupteur puis « Mettre en pause » ; le texte nomme PPO it5 et 212/300 | 2 | **Réussi** (le bouton de fermeture dit « Annuler ») | `m-10`, `m-11` |
| T4 Reprendre Portable Aubin | 2 | – | Interrupteur : « Libre, aucune tâche compatible » | 1 | **Réussi** | `m-11` |
| T5 Ajouter un ordinateur | 3 | Nom proposé en grisé, code, envoi au PC | « + » ou Machines › Ajouter, puis un message « non dessiné » | – | **Impossible** (écran absent) | `m-14` |
| T6 Approuver la version | 3 | Confirmation : empreinte, date, signature, résultat de l'essai | Glisser jusqu'au bout puis « Approuver ». Un simple toucher du pouce ouvre aussi la confirmation. Lâcher à 40 % revient à zéro. La confirmation n'a pas la date, la signature ni le résultat de l'essai. | 2 | **Partiel** | `m-12`, `m-13` |
| Créer | 1 | Feuille à 3 choix | Feuille ouverte, les choix mènent à un message honnête | 1 | Réussi (formulaires absents) | `m-14` |
| Thème | – | – | Le bouton tourne Système → Clair → Sombre : sur un iPhone déjà en sombre, le 1er tap ne change rien à l'écran | 1 à 3 | Réussi, mais peu clair | `parcours.log` |
| Onglet Machines | 1 | Liste, ajout, groupe « À mettre à jour » | Présents. « Ajouter un ordinateur » ouvre la feuille **Créer** générique, pas l'ajout | 1 | Partiel | `m-15` |
| PC : relancer | 1 à 2 | – | Relancer est dans la ligne (1 clic), ou ouvrir puis Relancer (2) ; le volet droit passe à « En file » | 1 ou 2 | Réussi | `d-02` |
| PC : clavier seul | – | Tab, Entrée, Échap, focus visible | L'ordre de tabulation est logique et le contour se voit (`d-04`). Entrée sur la glissière ouvre la confirmation, Échap la ferme. **Mais** Tab sort de la feuille, et le focus revient sur `BODY` après Échap et après Entrée sur un titre. Un arrêt de focus n'a aucun contour (le conteneur défilant du rail). | – | **Partiel** | `parcours.log`, `d-04`, `d-05` |

Console : **aucune erreur ni aucun avertissement** pendant les parcours. Aucun débordement horizontal de page à 390 px.

## 4. Défauts

### P0
**P0-1. L'heure de fin est coupée dans la fiche Entraînement sur iPhone.** Où : `app.js` l. 253 (`hero(true)` dans la feuille mobile), `style.css` l. 328 (`.hero-d .h-nums b.big { font-size: 56px }`). Mesure : « 18:47 » finit à 417 px alors que le bloc s'arrête à 374 px (390 px de large) ; 73 px de trop à 360 px (`m-08`, `m-17`). C'est l'information principale de T3, et elle sort du cadre sans que la page déborde, donc aucun test de débordement ne la voit. Les captures de l'auteur ne montrent pas cette feuille. Correction : l. 253, `hero(isDesk())` pour que le téléphone garde la version iPhone (34 px) ; ou `.sheet .hero-d .h-nums b.big { font-size: 40px }` plus `.h-nums { flex-wrap: wrap; row-gap: 8px }`.

### P1
**P1-1. « Relancer ailleurs » propose de mauvaises machines.** Où : `app.js` l. 298-301, `m-06`. cloud-ovh-1, la machine qui vient d'échouer 3 fois, et MSI, occupée, sont choisissables. Rien n'est présélectionné, il n'y a pas de bouton pour valider (SYNTHESE, correction 5 ; architecture T2), et le message ne dit pas où la tâche part. Correction : une liste `role="radiogroup"` avec « Première machine disponible » cochée ; cloud-ovh-1 en `disabled` avec « Moteur absent » ; MSI choisissable avec « Occupée, démarre après PPO it5 » ; puis un bouton `pill ac big` « Relancer sur … » ; et un message qui nomme la machine.

**P1-2. « Suspendre » ne demande pas de confirmation, et l'état devient incohérent.** Où : `app.js` l. 175 et 255 (`ppo-toggle`), l. 426-429. 1 tap sur l'accueil coupe l'entraînement (l'architecture §5 demande « confirmation : La tâche s'arrête à son prochain point de reprise »). Ensuite, MSI reste « Occupée » alors que PPO it5 est « Suspendue » (`parcours.log`). Correction : quand la tâche tourne, `ppo-toggle` ouvre `openLayer({k:'suspend'})` avec « La tâche s'arrête à son prochain point de reprise (212/300) » ; après confirmation, `S.m.msi = 'free'`. « Reprendre » reste en 1 tap.

**P1-3. Le vocabulaire s'écarte de l'architecture.** Où : `app.js` l. 287, le bouton de fermeture des confirmations s'appelle « Annuler » (§5 : « Garder » ou « Fermer », jamais « Annuler », qui est aussi une action) ; l. 303, « Ignorer » au lieu de « Classer » (§3.2, un seul verbe pour clore). Autre doublon : « Mises à jour » désigne à la fois l'avancement de l'entraînement (212/300) et l'onglet des mises à jour de l'agent sur une machine. Correction : l. 287, `Annuler` → `Garder` ; l. 303, `Ignorer` → `Classer` ; « Mises à jour » de l'entraînement → « Avancement ».

**P1-4. La confirmation d'approbation est incomplète.** Où : `app.js` l. 294-295, `m-13`. Il manque la date, la signature et le résultat de l'essai (SYNTHESE, correction 3). « Essai : En essai sur 1 machine » décrit un état, pas un résultat. Le bouton dit « Approuver » et non « Approuver ea67dc90 » (§5). `CONTENU.md` ne donne pas ces valeurs : il faut les ajouter au jeu de données plutôt que de les inventer. Correction : des lignes `Date`, `Signature`, `Résultat de l'essai` lues dans les données, et le libellé du bouton `Approuver ea67dc90`.

**P1-5. Focus et feuilles au clavier ou au lecteur d'écran.** Où : `app.js` l. 373 (tout est réécrit en `innerHTML` à chaque action), l. 309 (`aria-label="${L.k}"`), l. 331 (`.cbar aria-hidden`). Mesures : après Échap ou une action, `document.activeElement` est `BODY`. Tab passe de « Annuler » à des éléments hors de la feuille alors que celle-ci est `aria-modal`. Les feuilles sont annoncées « detail », « approve », « pause-msi ». Correction : garder l'élément d'origine (`lastFocus = document.activeElement`), le retrouver après `render()` par son sélecteur `[data-a][data-id]` et lui rendre le focus ; garder le Tab dans la feuille (premier et dernier bouton focalisables) ; `aria-labelledby` vers `.s-title` ou `.d-title` ; donner à `.cbar` `aria-hidden` seulement quand elle est cachée.

### P2
**P2-1. « Autres actions » pèse trop lourd.** Où : `style.css` l. 132 et 83, `m-01`. Le bouton secondaire est aussi grand que le principal, et pleine largeur dans la carte Version. Correction : `.acts .pill.glass { flex: 0 0 auto; padding: 0 18px; color: var(--mu); font-weight: 600 }` ; retirer `.wide` (l. 147) et aligner ce bouton à droite.

**P2-2. La rangée de pastilles Échec / Hors ligne / Version fait du bruit sur iPhone.** Où : `app.js` l. 123-125. Elle annonce exactement les 3 cartes qui commencent 14 px plus bas : 56 px perdus, et 3 cibles en plus qui ne font que défiler. Elle ne servirait qu'au-delà de 3 éléments, quand certains sont repliés. Correction : `.is-phone .chips { display: none }`, ou ne l'afficher que si `todos().length > 3`. On la garde sur PC si on veut.

**P2-3. La glissière gêne le défilement et dort sous le dock.** Où : `style.css` l. 135 (`touch-action: none` sur toute la rangée de 326 × 60 px). Un défilement vertical qui commence sur la glissière est bloqué sur iPhone. Au repos, elle est à moitié sous le dock (724–784 contre 758, `m-01`), ce qui ressemble à un bug sur le premier écran. Correction : `.slide { touch-action: pan-y }` et `touch-action: none` seulement sur `.slide-k` ; et un fondu ton sur ton sous le dock : `body.is-phone::after { content: ""; position: fixed; inset: auto 0 0; height: calc(var(--sab) + 100px); background: linear-gradient(to top, var(--bg) 30%, transparent); pointer-events: none; z-index: 25 }`.

**P2-4. Les interrupteurs des tuiles sont ambigus.** Où : `app.js` l. 110-112, `m-11`. Le pouce montre « lecture » quand la machine travaille et « pause » quand elle est en pause : c'est l'icône de l'état, alors que sur iPhone une icône de pause veut d'habitude dire « appuie pour mettre en pause ». Rien de visible ne dit ce que fait l'interrupteur (le nom « Recevoir des tâches » n'existe que pour le lecteur d'écran). Sur une machine libre, 1 tap met en pause sans moyen d'annuler. Correction : retirer l'icône du pouce (`.sw-k .i { display: none }`), ce qui laisse un interrupteur iOS classique ; ajouter un bouton « Annuler » dans le message (« cloud-ovh-1 en pause · Annuler ») ; la fiche garde la ligne « Recevoir des tâches ».

**P2-5. Des boutons ne font rien ou mènent au mauvais endroit.** Où : `app.js` l. 333 et 336 (Rechercher, avatar, recherche de l'en-tête condensé, sans `data-a`), l. 208 (« Ajouter un ordinateur » ouvre la feuille Créer). C'est contraire à `pieges-claude.md` §5. Correction : `data-a="toast" data-msg="Recherche non dessinée dans ce prototype"`, et un appel direct au message d'ajout d'ordinateur.

**P2-6. Le symbole « en file » (trois points) ressemble à « plus d'actions ».** Où : la ligne « 3 en file » et « Bloque aussi 3 évals en file » (`m-04`). En plus, la ligne n'est pas cliquable, alors que la 9 avait un chevron. Correction : un autre symbole (trois barres empilées) ; ligne cliquable avec chevron, qui ouvrira Tâches › En file.

### P3
**P3-1.** Le thème tourne sur 3 positions avec une icône ; sur un iPhone déjà en sombre, le 1er tap (« Système ») ne change rien à l'écran. Correction : sur iPhone, alterner Clair et Sombre, et garder Système dans Préférences.
**P3-2.** Les chevrons de la glissière clignotent sans fin (`style.css` l. 141-143). C'est de l'animation permanente pour un élément au repos. Correction : 2 cycles puis arrêt (`animation-iteration-count: 2`).
**P3-3.** PC : 66 px vides sous le détail de l'entraînement, et 8 entrées grisées sur 13 dans le rail (`d-01`). Le rail donne l'impression d'une application cassée. Correction : rien à faire pour un prototype, mais à signaler à Aubin.
**P3-4.** Les 3 onglets inactifs du dock tombent à 2,37:1 en sombre et 1,97:1 en clair (désactivés, donc hors de la règle WCAG, mais ils se lisent mal). C'est assumé, mais 3 destinations sur 5 paraissent mortes.
**P3-5.** Le défilement scriptable du rail reçoit le focus sans contour (`parcours.log`, arrêt « OpenFront SI Créer… »). Correction : `.rail { outline-offset: -2px }` et un `:focus-visible` hérité.

### Points vérifiés et corrects
- **Flou** mesuré dans le DOM : 1 surface au repos (dock), 2 après défilement (dock et en-tête), 2 avec une feuille ouverte depuis le haut (dock et voile), donc 3 au plus. Sur PC, 1 seule (le rail). C'est dans la limite annoncée. Les cartes ne sont pas floutées, donc les performances sont raisonnables ; le dock reste flouté en permanence pendant le défilement, à vérifier sur un iPhone ancien.
- **Contraste** mesuré sur pixels (fond capturé sans le texte) : tous les textes actifs sont entre 5,33:1 (fraîcheur, clair) et 18,56:1. Le badge « 3 » fait 5,40:1 en sombre. Pas d'écart avec ce qu'annonce l'auteur (5,18:1 au minimum).
- **Citron** : 6 endroits sur le premier écran iPhone (le « 3 », le point « En direct », le losange de la version, le pouce de la glissière, le « + », l'onglet actif). Ça reste juste. Il se dilue plus bas : l'anneau, la courbe, le mot d'état, le point « Occupée » et 2 interrupteurs allumés dans la même vue. Les interrupteurs citron entrent en concurrence avec le « + ».
- **Effets** : le grain (`opacity .5` × `.05`) ne se voit pas, et la lueur corail (`.22`) à peine (`m-01`). Ils ne gênent pas, mais ils n'apportent presque rien. La vraie profondeur vient des ombres en couches et des encarts en creux, qui fonctionnent.
- **Langue** : pas de « (s) », pas de tiret cadratin, majuscule au premier mot seulement, nombres au format français. Libellés courts. Messages honnêtes sur ce qui n'est pas dessiné.
- **Cibles** : seuls les titres de carte (24 px) et les noms de tuile (26 px) mesurent moins de 44 px, et un pseudo-élément de 44 px élargit leur zone (`style.css` l. 401-402).

## 5. Risques plausibles
1. **Rendu complet à chaque action** (`innerHTML` sur `#app`) : avec de vraies données qui arrivent toutes les quelques secondes, une glissière en cours, un défilement de feuille ou le focus seront perdus à chaque mise à jour. Ce choix d'architecture doit changer à l'intégration.
2. **Pause accidentelle d'une machine libre** : l'interrupteur à 1 tap, sans possibilité d'annuler, est placé là où le pouce défile sur l'accueil.
3. **Défilement bloqué sur la glissière** (`touch-action: none` sur 326 × 60 px) : l'utilisateur pose le pouce sur la carte Version pour descendre, et la page ne bouge pas.
4. **Flou permanent du dock** sur un iPhone ancien, plus un en-tête flouté pendant le défilement : risque de saccades. Je n'ai pas pu le mesurer ici (pas d'appareil).
5. **Lueur corail tant qu'un échec existe** : si un échec reste plusieurs jours, l'écran garde une teinte d'alerte qui finit par se faire oublier. Elle est faible, donc peu de risque de fatigue, mais aussi peu d'effet.
6. **Largeurs de police** : les captures utilisent Liberation Sans. SF Pro Display est un peu plus étroit, mais avec 43 px de débordement, le rognage de P0-1 restera visible.

## 6. Ce que le mix fait moins bien
**Que la direction 9 d'origine** (`9/shots/m-accueil-sombre.png`) :
- Bouton principal **coloré** (ambre) dans la 9, blanc ou noir ici : l'action principale se distingue moins d'un simple bouton plein, et la couleur de marque n'apparaît pas sur l'action la plus fréquente.
- La 9 n'avait pas de rangée de pastilles : son premier élément à traiter commence plus haut.
- La ligne « 3 en file » de la 9 nommait les lots et avait un chevron ; ici, elle ne s'ouvre pas.
- Le fond brun chaud de la 9 donnait vraiment une « matière » ; ici la lueur se voit à peine, et l'ensemble est surtout noir.
- Les tuiles de la 9 étaient plus calmes (sans interrupteurs) ; ici, elles sont plus utiles, mais plus chargées et ambiguës (P2-4).

**Que la baseline** : les jauges processeur, mémoire et disque, l'activité récente et les 6 onglets fonctionnels ne sont plus là (Tâches, Résultats et Plus sont inactifs dans ce prototype). Seuls Accueil et Machines fonctionnent.

## 7. À corriger avant de montrer à Aubin
1. **Heure de fin coupée** : `app.js` l. 253, `hero(true)` → `hero(isDesk())`, ou `.sheet .hero-d .h-nums b.big { font-size: 40px }`.
2. **Confirmation de « Suspendre »** (`ppo-toggle` quand la tâche tourne → feuille « La tâche s'arrête à son prochain point de reprise (212/300) ») et `S.m.msi = 'free'` une fois la tâche suspendue.
3. **Relancer ailleurs** : groupe radio, « Première machine disponible » cochée, cloud-ovh-1 grisée avec « Moteur absent », bouton « Relancer sur … », message qui nomme la machine.
4. **Vocabulaire** : « Annuler » → « Garder » dans les confirmations (l. 287) ; « Ignorer » → « Classer » (l. 303) ; « Mises à jour » de l'entraînement → « Avancement ».
5. **Confirmation d'approbation** : lignes Date, Signature et Résultat de l'essai (à ajouter aux données, pas à inventer), bouton « Approuver ea67dc90 ».
6. **Focus** : le rendre à l'élément d'origine après `render()`, le garder dans les feuilles, `aria-labelledby` vers le titre de la feuille.
7. **Pastilles** : `.is-phone .chips { display: none }`, sauf au-delà de 3 éléments.
8. **« Autres actions » compact** : `flex: 0 0 auto; padding: 0 18px; color: var(--mu)` ; retirer `.wide` dans la carte Version.
9. **Glissière** : `.slide { touch-action: pan-y }`, `touch-action: none` seulement sur `.slide-k`, et un fondu sous le dock pour qu'elle ne paraisse pas coupée.
10. **Boutons morts** : Rechercher, avatar et la recherche de l'en-tête affichent un message honnête ; « Ajouter un ordinateur » (Machines) mène à l'ajout, pas à Créer.

## À décider par Aubin
1. **Le bouton principal** (Relancer, Voir la machine) : blanc ou noir comme maintenant, très sobre, ou **citron** comme la glissière et le « + », plus visible mais moins rare ?
2. **Le fond** : noir presque pur (la 5) ou une vraie teinte d'ambiance visible, corail quand quelque chose cloche, comme la matière de la 9 ? Aujourd'hui, c'est entre les deux et presque invisible.
3. **Thème clair** : garder le bloc « En cours » noir-olive en signature, ou une version claire (fond citron très pâle, texte noir) plus fondue dans la page ?
