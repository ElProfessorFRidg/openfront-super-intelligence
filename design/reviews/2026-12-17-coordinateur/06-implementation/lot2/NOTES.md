# Lot 2 : Tâches, notes d'implémentation

Base réelle : commit `7dc2d42e` (lot 0). Le worktree était parti d'un `main` sans `distributed/` ; `git reset --hard 7dc2d42e` sur ma branche avant tout travail.

## Fichiers modifiés
`js/pages/tasks.js`, `js/operator.js`, `js/pages/training.js`, `js/pages/experiments.js`, `css/tasks.css`. Scripts : `shot.js`, `etats.js`, `parcours.js`, `retry.js` ; captures dans `shots/` (avant : `avant/`).

## Avant / après (tout coché dans l'application réelle, `parcours.js` : 36/36 OK, 0 erreur console)
- [x] Liste : cartes iPhone, `table.t`/`tr.rw` sur PC, `#grp [data-g]` (À suivre, En cours, En file, Échecs, Terminées, Favoris, Toutes, Par expérience, avec compteurs), `#tq`, `#nt`, actualiser, favoris.
- [x] Fiche : 4 onglets, état en grand, hero (anneau, fin vers, courbe) pour toute tâche active, résultat d'évaluation / duel, objets liés (expérience, « Bloque aussi » : code écrit, non vu à l'écran car aucune dépendance dans la démo), bouton principal par état, « … », zone dangereuse. Retrait de « Ce que fait cette tâche ».
- [x] Actions : Relancer, Reprendre, Suspendre (Garder puis confirmer), Annuler (idem), Priorité, Version du code, Relancer ailleurs / Déplacer / Choisir une machine, Relancer une copie, Copier le lien, Copier la configuration, Voir dans Résultats.
- [x] Création : feuille avec bouton « Créer » dans le pied, valeurs par défaut en grisé, « Vérifier les PC » en ligne, « Créer en pause », mémoire `ofsi-form` {v:1, parScénario}.
- [x] Placement : choix unique, « Première machine disponible » présélectionnée, incompatibles grisées avec la raison du serveur, état issu de `online` (jamais « Hors ligne » à tort), bouton nommant le choix.
- [x] Entraînements : plus d'impasse (tâches actives non PPO listées, vide avec liens). Expériences : cartes, fiche (tâches, priorité, pause/reprise, annuler en zone dangereuse), interventions retirées, Échecs / Bloquées renvoient à Tâches.
- [x] `workerControl`, `limitsDialog`, `showEnroll`, `addMachine`, `connectCode` : mêmes signatures ; libellé canari → « Recevoir les versions en essai ». Ajout : `experimentControl`, `ask`, actions `retry`/`resume` de `taskControl`.

## Mesures
Débordement 0 à 360, 390, 430 (sombre et clair), 768 et 1280, sur liste, 5 fiches, création, expériences, entraînements. Erreurs console : 0.

## Décisions et écarts
- Défaut de placement à la création et au déplacement : « Première machine disponible » (best:false) ; « Meilleure machine disponible » reste un choix. L'ancien formulaire proposait « meilleur » par défaut.
- Réussie d'évaluation : principal « Voir dans Résultats » (prototype), copie dans « … » (l'architecture disait copie).
- « À suivre » inclut les échecs des 3 derniers jours ; « En file » inclut les bloquées.
- Préréglages Rapide/Complet du prototype non faits (mémoire seule). Note sur le nombre de parties d'une évaluation retirée (prose).
- Multi-sélection de machines remplacée par choix unique.
- Boutons des petites feuilles (renommer, priorité…) restent dans le formulaire (le test cible `#rn button[type=submit]`).
- Non vérifié : Safari/iPhone réel, glisser de poignée, « Bloque aussi ».

## Tests
`NODE_PATH=$(npm root -g) python3 -m unittest …` : Ran 73 tests, OK (skipped=2). Aucune assertion à adapter par moi ; à venir lot 3/6 : le test clique « Activer le mode canari » dans le menu machine (machines.js, lot 3), à passer en « Recevoir les versions en essai ».

## Demandes
- Lot 3 : renommer l'entrée du menu machine ; l'ajout en 2 étapes demande des changements dans `operator.js` (`addMachine`/`showEnroll`, à me demander).
- Lot 1 : `taskControl('retry'|'resume', id)` relance sans dialogue (relève l'erreur) ; `openExperiment(id)` exporté par experiments.js.
- Lot 0 : `GROUPS.follow` n'inclut pas `failed` (surchargé localement).
