# Lot 4 : Résultats (notes)

Base réelle du travail : `7dc2d42e` (fondation lot 0). Le worktree avait d'abord été créé depuis `main` (sans `distributed/`) : `git reset --hard claude/confident-cray-vgzrlt` (7dc2d42e) avant tout travail.
Fichiers modifiés : `js/pages/compare.js`, `arena.js`, `models.js`, `data.js`, `css/results.css`. `js/stats.js` inchangé (aucune logique statistique modifiée). `distributed/tests/` non modifié.
Scripts : `shoot.js` (captures), `parcours.js` (actions), `verify.js` (360/390/430 × 2 thèmes), `replay.js`. Captures : `shots/avant`, `shots/p1..p3`, `shots/replay`, `shots/final`.

## Liste avant / après (cochée dans l'application réelle, `parcours.js`)
Comparateur : onglets `#ct [data-t]` (7, gardés dans le DOM, invisibles, cliquables) ✔ · `?t=` lu à l'arrivée et sur `hashchange`, adresse mise à jour par les clics `#ct` ✔ · Courbes : choix des tâches (8 max), métrique (libellés `METRIC_FR`), lissage, CSV, SVG, PNG ✔ · Évaluations : filtre graine / protocole / cartes, cartes + matrice, CSV, JSON, heatmap SVG/PNG ✔ · Duels : cartes, strates, SPRT et formulaire de préenregistrement (présents, non exécutés : définitif), Noter dans le carnet, rapports Markdown/HTML (boutons branchés, voir « pas vérifié »), JSON ✔ · Classement : ligue, champions, SVG, PNG ✔ · Qualité et coût : protocole, coût, SVG, PNG, points de reprise ✔ · Carnet : filtres, ajouter, corriger, annuler la correction ✔ · Parties évaluées : choix, comparaison d'usage, Afficher plus (absent : 60 < 150), CSV ✔.
Parties : choix évaluation / partie, chronologie, replay (lecture, curseur, vitesse, zoom + − 1:1, molette, survol, appui au doigt), comparaison de deux agents et divergence, décisions (filtre par type, recherche, Afficher plus, CSV, clic = placer le lecteur), tournois (création), direct (démarrer / arrêter : code gardé, non exécutable sans évaluation tracée en cours) ✔.
Modèles : recherche, filtre par type (Checkpoints, Jeux de données, Traces, Résultats d'évaluation), Évaluer, Télécharger, Copier l'empreinte, Épingler / Désépingler ✔. Données (Plus › Stockage) : jauge, stockage privé, filtre, recherche, épingler, télécharger, copier ✔.

## Changements
- « Créer une évaluation » (pilule citron, `.admin-only`, `createTask` préréglage `eval`) en tête de Résultats (Comparateur, Parties, Modèles) ; état vide de Parties propose aussi la création.
- Cartes d'évaluation (taux en grand, effectifs, intervalle, mini-barres Facile à Impossible) ; matrice par difficulté sous les cartes (le test attend un `table.t tbody tr` visible). Cartes de duel : verdict nommant le joueur (« Professeur meilleur », « Écart non établi », « En attente de résultats »), noms des joueurs au lieu de A et B (tâche source résolue par son nom, `Modèle ea67dc90` sinon), « Aucun » écart quand il n'y a aucune paire discordante.
- U06 corrigé : boutons du filtre par type de décision passés par `raw()`. Types d'action en français à l'affichage (clés brutes gardées dans les filtres et les exports).
- Prose retirée ; les limites méthodologiques du serveur et le sens des verdicts restent repliés (`<details>`), par intégrité scientifique.
- Tableaux : sur ≤ 700 px chaque ligne devient une carte (en-tête de colonne copié dans `data-l`), sauf les matrices (compactées, jamais de défilement de page).
- Replay : boutons ≥ 44 px, barre de commandes collante, événements pointeur (souris, doigt, stylet) : un doigt fait défiler la page à zoom 1 et déplace la carte quand elle est zoomée, deux doigts pincent, un appui lit la case ; `touch-action` suit le zoom.
- Intervalle : l'`ic95` du serveur est ignoré s'il vaut [0, 1] (non informatif, c'est le cas des données de démonstration), Wilson est calculé sur les effectifs réels (même fonction qu'avant).
- Double barre d'onglets réglée : `#ct` devient une bande fixe de 2 px, transparente, hors du flux ; la sous-navigation de la coque pilote les onglets.

## Tests (exécutés)
`NODE_PATH=$(npm root -g) python3 -m unittest distributed.tests.test_ui_browser … test_live_gph` : **Ran 73 tests, OK (skipped=2)**. Marqueurs conservés : `decodeOwners`/`ownersOf`, `firstDivergence`/`timeline`, `#ct`, `#cv`, `#mc`, `#mb`, `#db`, `#av`, `#at`, `#rps`, `#rpp`, `#rzi`, `#arows`, `canvas.rpc`, `.rpi` (« Image décision N »), `#atn`. Aucune rupture CONTRAT §4 à signaler.
Parcours : 58 contrôles, 56 OK, 2 KO (rapports Markdown / HTML : la donnée de démonstration n'a pas de strates, le serveur répond 400 « aucune évaluation appariée '_vs_' », donc pas de fichier ; le bouton est inchangé). Balayage `verify.js` : 66 vues (11 × 3 largeurs × 2 thèmes) : débordement 0, cibles < 44 px 0, champs < 16 px 0, erreurs JS 0. Console : seules 2 réponses réseau 400 des strates et du rapport de ce jeu de démonstration (même requête que l'ancien code).

## Pas fait / pas vérifié
- Volet de détail à droite sur PC (≥ 900 px) : non fait (la page garde une colonne de 900 px max).
- Glisser du curseur de replay et pincement au doigt réel : écrits, non vérifiés (appui, boutons de zoom et lecture vérifiés en émulation tactile). Rendu Safari non vu. Capture « clavier ouvert » non faite.
- Direct, préenregistrement SPRT et rapports : non exécutés sur données réelles.
- Graduations des axes non arrondies (U43) : dans `charts.js` (lot 0).

## Demandes aux autres lots
- Lot 0 : `charts.js` graduations arrondies (0,2 · 0,4) ; `bytes()` affiche « 0 Ko » pour 30 octets ; une fois `?t=` lu par `compare.js`, le contournement `#ct` cliqué de `app.js` peut rester (il ne se déclenche plus quand l'onglet est déjà le bon).
- Lot 5 : le stockage (jauge, stockage privé) est toujours dans `data.js` ; le déplacer dans Plus › Stockage ou lier `#/donnees`.
