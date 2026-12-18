# Lot 0 : notes d'implémentation

## Fichiers modifiés / créés (tous dans `distributed/coordinator/web/` sauf le test)
Modifiés : `index.html`, `app.css` (remplacement complet), `js/app.js` (coque, routeur, palette), `js/ui.js`, `js/util.js`, `js/labels.js`, `js/live.js` (2 gardes hors ligne), `js/charts.js` (couleurs des séries en variables), `js/pages/shared.js` (rebasé sur dfb8d6ff : `gamesLine`/`data-gph` conservés), `distributed/tests/ui_browser_check.js`.
Créés : `js/pages/plus.js` (hub Plus + Préférences), `js/pages/atelier.js`, `css/{home,tasks,machines,results,more}.css` (en-tête seul, liés après `app.css`).
Scripts et captures : `lot0/{capture,states,verify,parcours}.js`, `lot0/shots/` (2 passes), `verify-out*.json`.

## Liste des comportements de la coque d'avant (relue après)
Connexion (mauvais jeton, erreur `#lerr`, jeton en session) · déconnexion · session expirée · rôle · badges (alertes, tâches en cours, machines en ligne) · fraîcheur et bandeau hors ligne · routeur `#/page/id?filtres` + `openTask` · palette (pages, machines, tâches, vues, actions, installer) · raccourcis `g`+lettre, `/`, `?`, Ctrl K · favoris, ouverture de tâche, menu machine (délégation) · thème · pages d'extension chargées à la connexion · `window.OFSI` · actualisation sur `ofsi:refresh` / retour d'onglet · service worker · règle `.admin-only`. Tous vérifiés présents (parcours + tests existants). Changés volontairement : `/` ouvre la recherche (au lieu des journaux, repris par une commande), « Supprimer la vue » déplacé dans Préférences, tiret cadratin du bandeau supprimé.

## Fait
- Design « Noir carbone × matière » : jetons du prototype (sombre, clair, système), alias des anciens jetons (`--fg`, `--card2`… ; les exports de graphiques les lisent toujours), habillage de toutes les classes existantes, kpis en lignes compactes, séries de graphiques en variables par thème.
- Coque : dock verre iPhone (Accueil, Tâches, « + », Machines, Résultats, Plus), rail verre PC, en-tête (recherche, `#fresh` cliquable vers Diagnostics, compte), en-tête condensé au défilement, titre de section, sous-navigation (Tâches ; Résultats avec « Autres vues »), retour vers Plus sur iPhone, redirection `#/resultats`, `?t=` du comparateur appliqué en cliquant l'onglet existant, sections selon la table demandée (clé inconnue d'extension → Plus).
- Feuille « Créer » (3 entrées, préréglage `eval` si présent), compte, recherche en feuille (Entrée lance le premier résultat), aide des raccourcis, thème (système par défaut, anciennes valeurs `"light"` JSON ou brutes relues, `theme-color`), connexion (trousseau, identifiant masqué, pas de paragraphe).
- `ui.js` : feuilles/volet/fenêtre/menu, voile, `role=dialog` + nom accessible, Tab piégé, fond inerte, Échap, focus rendu (ou à l'élément suivant), confirmation au-dessus d'un tiroir, fermeture par glissement de la poignée, `slideConfirm`.
- Vocabulaire (`labels.js`), `pcWord`, glyphes forme+mot, événements en français (inconnu = « Événement système »), pluriel `plural`, icônes du prototype.
- `shared.js` : tuile machine (interrupteur `data-act="pc-sw"` géré par `app.js` → `workerControl`, `pc-menu`, `fav`, `gamesLine`), `badge` forme+mot, `explainCard` replié.

## Résultats (exécutés)
- Tests : `NODE_PATH=$(npm root -g) python3 -m unittest distributed.tests.test_ui_browser test_rcmd_copy_browser test_training_view test_stats_js test_realtime test_replay test_trace test_live_gph` : **Ran 73 tests, OK (skipped=2)** (deux fois, avant et après les derniers ajustements).
- Parcours scripté (`parcours.js`) : **36/36 OK** (connexion mauvais/bon jeton, dock, rail, « + » et 3 entrées, recherche + Entrée, thème et persistance, tiroir (role, Tab 25 fois, Échap, focus), confirmation sur tiroir, glissière clic/Entrée/Espace/glisser partiel/glisser complet, hors ligne, lecture seule, zéro erreur console).
- Captures (`capture.js` adapté : 22 pages × 390/768/1280 × 2 thèmes, 2 passes) : **0 erreur JS, 0 débordement**. Vues regardées : accueil, tâches, machines, comparateur, parties, journaux, versions, plus, préférences, studio, connexion, tiroir de tâche, création, menu machine, recherche, « + », en mobile sombre/clair et PC sombre/clair.
- `verify.js` (360/390/430 × 2 thèmes × 23 routes) : débordement 0 ; cibles < 44 px dans dock, en-tête, sous-navigation, tiroir, feuille Créer : 0 (après passage des segments et de `#fresh` à 44 px) ; erreurs 0.
- Contraste calculé (python) : texte ≥ 4,5:1 partout (min. 4,6 : avertissement clair sur fond de page ; 5,0 sur pastille).

## Ruptures de tests corrigées
`ui_browser_check.js` : le contexte desktop démarre avec `ofsi-theme = "dark"` (le défaut suit désormais le système ; le test attend `theme: light` après un clic sur `#th`). Aucun autre test modifié. `live.js` : `fallback()` et `loadAlerts()` ne tentent plus de requête hors ligne (sinon erreur console « Failed to load resource » selon la phase du sondage de 5 s pendant l'étape hors ligne).

## Pas fait / fragile
- Rendu non vu sur un vrai iPhone/Safari : seulement Chromium. Replis prévus : `@supports not (backdrop-filter)`, `-webkit-` pour flou et masques, `100vh` avant `100dvh`. `color-mix()` (Safari ≥ 16.2) n'habille que quelques liserés ; `inert` (Safari ≥ 15.5).
- Le comparateur garde son propre `#ct` (obligatoire pour le test) : deux barres d'onglets se superposent en Résultats › Évaluations/Duels/Autres. À simplifier au lot 4.
- Formulaire « Créer une tâche » : très long, boutons en bas du défilement (lot 2). Pages non restructurées : prose d'aide, « n/d », identifiants et textes à retoucher par leurs lots ; `fleet.js`/`home.js` calculent encore leurs propres libellés (vocabulaire `PC_STATES` partagé, mais pas tous les écrans).
- Compte à rebours de focus après suppression d'élément : géré dans `ui.js` (suivant dans l'ordre de tabulation, sinon `#view`) mais testé seulement sur le cas « origine encore présente ».
- Glisser vertical sur la poignée : écrit, non testé au doigt réel.
- `#bell` masqué (`hidden`) ; badge du dock = alertes visibles (`visibleAlerts`), pas les versions à approuver.

## Demandes aux lots suivants
- Tous : n'utiliser que les classes/jetons de `app.css` ; une seule `.btn.pri` par zone ; boutons ≥ 44 px ; `slideConfirm` (`ui.js`) pour approuver/révoquer ; `plural()` et `pcWord()` ; pas de `n/d`.
- Lot 1/3 : `machineCard` fournit la tuile ; ligne PC avec jauges à écrire dans `shared.js` si besoin (me le demander).
- Lot 2 : `operator.js` : mettre les boutons du formulaire dans le pied de feuille ; libellé « Activer le mode canari » → « Recevoir les versions en essai » (adapter le test).
- Lot 4 : lire `?t=` à l'initialisation de `compare.js` et mettre l'URL à jour pour retirer le contournement de `app.js` (`#ct` cliqué par la coque).
- Lot 5 : `admin.js` doit rester sur `#/admin` (titre « Accès et jetons ») ; retirer le bouton « retour » local s'il existe.
