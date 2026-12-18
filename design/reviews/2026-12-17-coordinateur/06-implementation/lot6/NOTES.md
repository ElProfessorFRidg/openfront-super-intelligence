# Lot 6 : coutures, finitions, tests (notes écrites au fur et à mesure)

## A. Coutures
| # | État | Preuve |
|---|---|---|
| A1 pause | fait | `workerControl('pc-pause'/'pc-resume')` délègue à `toggleReceive` de `machines.js` (import dynamique). Libre : aucune confirmation, message « est en pause » + bouton « Annuler » (nouveau 3e argument de `toast`, `util.js`, style `.toast-act` ≥ 44 px) ; occupée : confirmation nommant la tâche et « 212/300 ». `lot6/a.js` : 7/7 (accueil libre, occupée, Garder sans effet, liste Machines). Recherche et fiche passent par `openMachine` → même `toggleReceive`. |
| A2 ajout | fait | `addMachine` (operator.js) = `addComputer` de machines.js ; `showEnroll(token,label)` = `showCode(token,label,false)` (exporté, sans « Étape 2 sur 2 »). `lot6/a2.js` : recherche, « + », Accès et jetons (nouveau et Afficher) OK. |
| A3 réparer le moteur | fait | `engineBroken(w)` exporté de machines.js (même lecture que la fiche : `runtimeState` + `enginePresent`). Bouton secondaire « Réparer le moteur de X » sur la carte d'échec (`home.js`) et sous la ligne « N en file » quand le serveur donne le moteur en raison (reasons waiting/blocked ou `idle_reason` de la machine). Vu sur `lot6/seed_engine.py` (variante de démonstration, port 8792) : `a3b.js`, `a3c.js` OK, capture `a3-accueil-moteur.png`. Pas de bouton sur la démo d'origine (cloud-ovh-1 a bien un moteur : on ne devine pas d'après le texte d'erreur). |
| A4 approuver | fait | `approveVersionSheet` extrait et exporté de `versions.js` (Versions l'utilise toujours) ; la glissière de l'accueil ouvre cette fiche, rien n'est approuvé avant « Approuver ». `a4.js` 5/5. `approveVersion` mort supprimé de `todo.js`. |
| A5 une seule liste | fait | `admin.js` : segments Jetons et Stockage seulement, plus de liste de machines révoquées. Anciennes adresses `#/admin?s=attention` → Accueil, `?s=experiments` → Expériences (redirigées dans `app.js`). Test : `attention ack1` = classer depuis l'accueil (verdict −1, événement acquitté côté serveur, badge égal), `experiment priority` = fiche d'expérience. |
| A6 runtimeLines | fait | supprimé de `shared.js` (et le paramètre `full` mort de `machineCard`, qui affichait un identifiant brut) ; `grep` sur `distributed/` : aucun appel. |

### Cause de l'échec `test_ui_browser` constaté à la reprise : lecture (b), vrai défaut de l'accueil
Le test émet un événement d'attention `task_failed` pour une tâche absente de la table. Le serveur le compte (`alerts` : `failed:-`), mais `todo.js` ignore les alertes `failed:` (remplacées par une entrée par tâche) et la liste `tasks?status=failed` est vide : l'événement n'apparaissait nulle part et l'accueil disait « Tout tourne » à tort. Corrigé dans `todo.js` (`orphanEvents`) : tout événement d'attention non acquitté, non couvert par une tâche échouée, une machine ou une alerte, devient un élément « Erreur / À examiner » (classable, journal). Le test est gardé tel quel ; ligne de débogage `DBG` retirée.

### Fin de la partie A : suite à 74 tests
`NODE_PATH=$(npm root -g) python3 -m unittest distributed.tests.test_ui_browser distributed.tests.test_rcmd_copy_browser distributed.tests.test_training_view distributed.tests.test_stats_js distributed.tests.test_realtime distributed.tests.test_replay distributed.tests.test_trace distributed.tests.test_live_gph distributed.tests.test_prod_image` : **Ran 74 tests in 118.9 s, OK (skipped=2)** (avant les ajouts du C1).

## C. Tests (C1 et C2 faits ; C3 résultat final en bas)
### C1 : ce qui a été ajouté (`ui_browser_check.js` + étiquettes de `test_ui_browser.py`)
Étiquettes nouvelles : `home verdict equals bar badge`, `home retry one click`, `approve needs confirmation`, `approve closed without effect`, `revoke needs confirmation`, `revoke kept without effect`, `no page overflows at 390` (26 routes, méthode d'`overflow.js` : comparaison à la largeur demandée), `phone search reachable`, `old routes redirect`, `read-only no write control` (accueil, Tâches, Machines, Versions). Étiquettes gardées avec leur nouveau sens : `attention ack1` (classer depuis l'accueil : verdict −1, événement acquitté côté serveur, badge égal), `experiment priority` (fiche d'expérience), `versions rows: 2` (le jeu de test a maintenant une version en essai). Le jeu de test du `.py` crée une vraie tâche échouée (« Calcul interrompu », sur la machine du test) et une version en essai (`cafe0001`) pour que ces parcours existent.

Trois vrais défauts trouvés par ces assertions et corrigés :
1. **Écouteurs en double sur `#view`** (versions.js, et en réalité 12 pages qui font `root.addEventListener` sans le retirer) : revenir sur une page doublait les actions (deux confirmations « Révoquer », donc deux appels possibles). Corrigé une fois pour toutes dans `app.js` (écouteurs ajoutés par une page retirés à sa sortie, `onclick`… remis à null).
2. **Bouton « Créer » du rail visible en lecture seule** (`index.html`, `#create` sans `.admin-only`).
3. **Événement d'attention orphelin invisible** (voir plus haut, `todo.js`).

### C2 : critères d'acceptation, taps comptés sur l'application réelle (390 × 844, tactile, serveur de démonstration neuf avant chaque ligne)
Script `lot6/c2.js` (parties a à f, sortie `c2.log`). Un « tap » = un appui, confirmation comprise ; la glissière est comptée pour 1 (appui sur sa poignée : même chemin que le glisser).
| Tâche | Budget iPhone (architecture §1) | Mesuré | Verdict |
|---|---|---|---|
| T1 Voir si tout tourne | 0 tap, 0 défilement | 0 tap ; verdict y = 112 à 160, premier élément à traiter y = 174 à 392 (< 600) | atteint |
| T2 Lire la cause d'un échec | 1 tap | 0 tap : la cause est dans la carte de l'accueil | mieux que le budget |
| T2 Relancer la tâche échouée | 2 taps | 1 tap (carte d'accueil → « Relancer » ; la tâche repart en file, la carte disparaît, verdict −1) | mieux que le budget |
| T2 Relancer sur une autre machine | 4 taps | 3 taps (« … », « Relancer ailleurs », « Relancer sur la première disponible », présélectionnée) | mieux que le budget |
| T3 Voir l'entraînement en cours | 1 tap, progression, fin estimée et courbe visibles sans défiler | 0 tap pour les voir, MAIS le bloc « En cours » démarre à y = 836 (dessous du pli) quand 3 éléments sont à traiter ; il remonte quand il y a moins d'éléments | **non atteint** avec 3 éléments à traiter (1 défilement) ; atteint si l'accueil est calme |
| T3 Résultat d'une éval terminée | 2 taps | 1 tap (onglet Résultats : taux, intervalle et barres par difficulté visibles) | mieux que le budget |
| T4 Pause d'une machine libre | 2 taps | 1 tap depuis l'accueil (interrupteur ; message avec « Annuler ») | mieux |
| T4 Pause d'une machine occupée | 3 taps | 2 taps (interrupteur + confirmation qui nomme la tâche et 212/300) | mieux |
| T5 Ajouter un ordinateur | 3 taps, 0 saisie | 3 taps jusqu'au code (« + », « Ajouter un ordinateur », « Créer le code »), 0 saisie ; 4 avec « Copier » | atteint |
| T6 Approuver une version | 3 taps | 2 taps (glissière → « Approuver » dans la fiche de confirmation) ; l'élément à traiter est déjà sur l'accueil | mieux (la confirmation est ajoutée, pas retirée) |
Plus mesuré dans le test automatique : `home verdict equals bar badge`, `phone search reachable` (recherche visible, ≥ 44 px, ouvre le panneau).

## B. Finitions
| # | État | Preuve |
|---|---|---|
| B1 écart du duel | fait | `compare.js` : « Professeur + 58,3 pt », sous-titre « contre Aléatoire · +43,5 pt à +73,2 pt » (intervalle retourné du point de vue du gagnant), plus de nombre négatif rouge ; même règle dans le tableau « Par carte et difficulté ». Vu : `b1-duel.png`, `b12.js`. |
| B2 axes, métriques, octets | fait | `charts.js` : `niceTicks` (graduations 1/2/5 × 10^n : « 0,2 · 0,4 · 0,6 », abscisses « 0 · 100 · 200 ») dans `lineChart` et `multiLine` ; `shared.js` : `metricLabel` (français, jamais de clé brute avec soulignés ; « Mise à jour », « Perte » ajoutés) utilisé par Courbes, fiche de tâche, entraînements ; `util.js` : `bytes(30)` = « 30 o », `bytes(0)` = « 0 o ». Vu par `b12.js`. |
| B3 `#nset` | **cause non reproduite, défense ajoutée** | Sur le code actuel `#nset` se clique normalement à 390 × 844, 390 × 600, 1280 × 800 et 1280 × 500, depuis le haut comme depuis le bas de la page, avant et après saisie (`b3.js`, `b3b.js`, `b3c.js` : « Statut ajouté. »). Hypothèse de la cause d'origine : le défilement automatique de Playwright amenait le bouton sous l'en-tête condensé ou la barre du bas. Correctif préventif : `scroll-margin` sur les contrôles de `#view` (`app.css`). Je ne peux pas prouver que c'était la cause. |
| B4 focus | fait pour l'Accueil, non testé ailleurs | Relancer, Classer (au clavier et à la souris), dernier élément classé : le focus va à la carte suivante, sinon au titre « Tout tourne » (`b4.js`, assertion `focus after retry` dans le test). Les tiroirs et feuilles gardent le mécanisme de `ui.js` (retour à l'origine, sinon suivant). Une course réelle (bouton désactivé qui perd le focus APRÈS le redessin) a été trouvée par le test et corrigée (`home.js`, `refocus` + écouteur `focusout`) : 4 exécutions de suite OK. |
| B5 balayage des textes | fait pour le code de `web/js` ; restes côté serveur | Voir « Comptes ». Aussi : `explainTask`/`explainCard`/`judge` (prose « Ce que fait cette tâche », jamais appelés) supprimés de `shared.js`, descriptions de `METRIC_FR` vidées ; identifiants bruts remplacés par `taskTitle` / `expTitle` (« Tâche sans nom ») ; tableau Qualité et coût : nom de tâche au lieu de `t_…`. |
| B6 styles en ligne | fait | 35 → 20 attributs `style="…"` (JS + `index.html`) ; les 20 restants sont dynamiques (largeur de barre, couleur de série ou de cellule calculées, `--v`, hauteur d'anneau) donc non remplaçables par une classe. Classes utilitaires `u-*` dans `app.css`. |
| B7 clair et tablette | fait, contrastes mesurés | Captures dans `lot6/shots/` (29 pages × clair 390, clair 1280, sombre 768, plus mesures) ; feuilles de contact `sheet-*.png` lues avec l'outil Read : clair 390 (4 feuilles), clair 1280 (3 feuilles sur 5 : a, b, c), sombre 768 (1 feuille sur 3). Rien d'illisible ni de cassé vu. Mesure sur le rendu réel (`contraste.js`, 4,5:1 texte, 3:1 grand texte) : voir « Contraste ». Défauts corrigés : couleurs en dur (pastel) de la frise des décisions de Parties, illisibles en clair (1,46:1) → jetons de série `--s1` à `--s6`. |
| B8 volet de droite | fait pour les liens de tâche | Sur PC (≥ 900 px), un lien vers une tâche dans Résultats (Évaluations, Duels, Parties, Modèles, Données) ouvre la fiche dans le volet de droite sans quitter la page (`app.js`, `b8.js` OK pour Évaluations, Modèles, Données). Les cartes de Duels, Classement, Qualité et coût n'ont pas de détail à ouvrir : sans objet. Sur téléphone, comportement inchangé (page). |
| B9 Safari | statique seulement | WebKit de Playwright : **indisponible** (`Executable doesn't exist at /opt/pw-browsers/webkit-2359`), donc rien exécuté sous WebKit. Revue du code : `-webkit-backdrop-filter` présent sur les 4 surfaces floutées (barre du haut condensée, dock, rail, voile) + `@supports not (backdrop-filter …)` qui remplace par un fond plein ; `100vh` avant `100dvh` partout (j'ai ajouté les replis manquants sur `.dlg`, `.menu`, `.tk-form`) ; `:has()` : l'Accueil masquait son titre avec `:has(.home)` → classe `on-home` posée par `app.js` (le `:has()` reste en renfort), tuile machine pleine largeur → classe `has-rt` posée par `machines.js`, le `:has()` de `more.css` (champs de Campagnes) reste sans repli (cosmétique : un champ garde une demi-colonne). `color-mix()` (Safari ≥ 16.2) n'habille que des liserés. Flou : au plus 3 surfaces visibles en même temps (téléphone : barre condensée + dock + voile ; PC : rail + voile). |

### Comptes avant / après (« avant » = arbre de `3cdefdb7`, extrait par `git archive` dans le dossier de travail et servi sur le port 8793 ; « après » = arbre actuel sur 8791)
| Motif | Avant | Après | Méthode |
|---|---|---|---|
| Tirets cadratins « — » dans le code qui s'affiche | 28 | 1 (un séparateur dans un commentaire) | `grep` sur `web/js` hors commentaires |
| Texte rendu : « — » sur 29 pages à 1280 px | 8 | 0 | `sweep-live.js` |
| « (s) » visible (`emplacement(s)`, `tâche(s)`, `créée(s)`…) | 14 dans le code, 1 rendu | 0, 0 | `grep` + `sweep-live.js` |
| « n/d » | 2 | 0 | `grep` |
| « canari » visible | 0 | 0 | `grep` |
| Identifiants bruts `t_…` rendus | 4 (Qualité et coût, Pilotage) | 0 | `sweep-live.js` |
| Replis `t.name || t.id` / `title || id` | 19 | 0 | `grep` |
| Styles en ligne (JS + html) | 35 | 20 (tous dynamiques) | `grep -o 'style="'` |
| Mots sans accents dans le TEXTE RENDU (liste de l'audit étendue) | 42 | 60 | `sweep-live.js` : **non comparable**, la page Suivi charge maintenant son texte avant la mesure ; **aucun** de ces mots n'est dans `web/js` : ils viennent de chaînes du serveur Python (`pilot.py`, `ext_compute.py`, `ext_fleet.py`, roadmap de Suivi, stratégie, sauvegarde privée) que ce lot n'a pas le droit de modifier |
Prose : le balayage des paragraphes rendus (`prose.js`) ne montre plus de prose d'aide d'origine cliente ; ce qui reste vient du serveur (messages de Calcul, Qualité et coût, Journaux).

### Contraste mesuré (rendu réel, `contraste.js`, journal `contraste.log`)
- Sombre 390 : 791 textes, minimum 4,96:1, rien sous le seuil. Sombre 1280 : 1448 textes, minimum 4,96:1, rien sous le seuil. Sombre 768 : 1092 textes, minimum 4,56:1 (légende de frise, avant correction).
- Clair 390 : 790 textes, un seul sous le seuil (« Révoquer PC salon » 3,83:1) : artefact du dégradé du dock sous la ligne ; re-mesuré défilé (`SCROLL=300`) : minimum 4,66:1, rien sous le seuil.
- Clair 1280 : le seul défaut était la légende « ━ » de la frise des décisions (1,46:1 à 3:1) ; corrigé par les jetons de série ; re-mesuré : 4,48:1 pour le glyphe décoratif le plus clair (le texte voisin est à plus de 4,5:1).
- Clair 768 : 1099 textes, minimum 4,48:1, seul le glyphe décoratif « ━ » (légende de la frise de Parties) est sous 4,5:1 ; aucun texte réel sous le seuil.

## C3 : tests, résultats exacts
- Suite ciblée (la commande du lot, 9 modules), dernière exécution après toutes les modifications sauf un correctif de forme de `showEnroll` (voir plus bas) : **Ran 74 tests in 139.105s, OK (skipped=2)**.
- Suite complète du dossier `python3 -m unittest discover -s distributed/tests -t .` : **Ran 615 tests in 751.259s, FAILED (errors=2, skipped=12)**.
  - `test_exe_install.ConnectCodeTests.test_js_encoder_is_identical_to_python` : **régression de ce lot** (le test lit `operator.js` entre `const CRC = ` et `export function showEnroll`, et j'avais écrit `export async function showEnroll`). Corrigé (`export function showEnroll(...) { return import(...)… }`) ; relancé : `test_exe_install` **Ran 89 tests, OK (skipped=1)**.
  - `test_device_mode.Traceability.test_describe` : sans rapport avec l'interface (`ModuleNotFoundError: No module named 'torch'`, PyTorch absent ici). Même échec attendu sans mon lot.
  - Après le correctif de `showEnroll`, je n'ai PAS relancé les 615 tests ni les 74 : j'ai relancé `test_exe_install` (OK), `a2.js` (8/8, ajout d'ordinateur et Afficher), `a.js`, `a3b/a3c/a4` (OK).
- Le test navigateur dure maintenant 75 s (boucle de 26 pages à 390 px) au lieu de 30 s.

## Fichiers modifiés (tous dans `distributed/coordinator/web/` et les 2 tests)
`app.css`, `index.html`, `css/home.css`, `css/machines.css`, `css/tasks.css`, `js/app.js`, `js/util.js`, `js/charts.js`, `js/labels.js`, `js/operator.js`, `js/todo.js`, `js/pages/` : `admin, arena, campaigns, compare, compute, data, governance, home, logs, machines, models, pilot, shared, strategy, studio, tasks, training, versions` ; `distributed/tests/ui_browser_check.js`, `distributed/tests/test_ui_browser.py`. Scripts et captures : `design/reviews/2026-12-17-coordinateur/06-implementation/lot6/` (`seed_engine.py` = variante de démonstration avec une panne de moteur, port 8792).

## Ce qui reste fragile ou non fait
- **WebKit non disponible** : aucun test sous Safari/WebKit, ni parcours principal ; seulement la revue statique des replis.
- **T3** : avec 3 éléments à traiter, le bloc « En cours » est sous le pli de l'iPhone (y = 836). Le budget « sans défiler » n'est tenu que si l'accueil est calme. Une vraie correction demande une décision de conception (réduire les cartes « À traiter » ou remonter « En cours »).
- **B3** : cause du `#nset` non reproduite (voir plus haut), seulement une défense.
- **Textes venant du serveur** non accentués (Pilotage, Calcul, Suivi, Stratégie, stockage privé, Qualité et coût) : à corriger dans le code Python, hors périmètre.
- **Focus** : bien traité à l'Accueil ; les autres pages dépendent du mécanisme générique de `ui.js` (non rejoué page par page). L'élément redessiné à chaque tick prend le focus à nouveau (« out/in » vus dans le journal d'événements) : visible aux lecteurs d'écran.
- Les écouteurs ajoutés à `#view` sont maintenant retirés par `app.js` à chaque changement de page ; une page qui ajoute un écouteur sur `document` ou `window` doit toujours le retirer dans son `destroy` (non audité page par page).
- « Majuscule au premier mot seulement » et formats de nombres/dates : balayage par motifs et lecture des captures, pas de contrôle exhaustif.
- Planning : `lot6/c2.js` ne mesure qu'un parcours par tâche, pas la variance.
- Non fait : balayage visuel des feuilles de contact restantes (clair 1280 d et e, sombre 768 b et c) ; leurs contrastes sont mesurés mais les captures ne sont pas toutes regardées.
