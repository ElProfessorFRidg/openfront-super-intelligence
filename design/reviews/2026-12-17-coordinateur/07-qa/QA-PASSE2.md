# QA visuelle indépendante, passe 2 (vérification des corrections de la passe 1)

Application réelle, Chromium seulement, serveur de démonstration relancé à neuf avant chaque parcours qui modifie les données (ports 8791 balayage, 8792 à 8799 parcours). Scripts, captures et mesures : `07-qa/passe2/` (`lib.js`, `d1.js`, `d1b.js`, `search*.js`, `d4*.js`, `d5.js`, `d79.js`, `d6.js`, `cold*.js`, `contr.js`, `inv*.js`, `kb2.js`, `u.js`, `rest.js`, `sweep.js`, `journey.js`, `runj.sh`, `shots/`, `mesures/`). « Exécuté » = joué dans un navigateur ; « déduit » = lu dans le code. Je n'ai pas relancé `corrections1/verif.js` : tous les contrôles ci-dessous sont les miens.

## Verdict (8 lignes)
1. Le P1 de la passe 1 (carte fantôme après relance) est bien corrigé : 6 chemins de relance testés (carte, « Relancer ailleurs », fiche, recherche, API directe ouverte, API directe avant ouverture), badge = verdict à chaque étape, 0 requête en échec, 0 erreur de console. Les cas inverses tiennent : événement dont la tâche est supprimée reste visible et classable ; une tâche qui échoue à nouveau réapparaît (avec ou sans nouvel événement).
2. D2, D3 (recherche), D5 (ligne « en cours »), D7 (accord du bandeau) sont corrigés. D9 l'est à moitié : la confirmation « pause d'une machine occupée » ne se ferme pas au toucher du fond (deuxième implémentation de confirmation dans `operator.js`). D4 l'est à moitié : la carte de l'accueil est bonne, mais la fiche d'une machine hors ligne dit encore « Installation en cours » et les tuiles gardent la ligne brute « Collecting torch==… ».
3. Aucun P0. Un nouveau défaut P2 à corriger avant déploiement : au chargement à froid, l'accueil affiche un verdict faux avant l'arrivée de la liste des échecs (« Tout tourne » ou « 1 à traiter » puis 3), après un écran vide sans squelette.
4. Régressions : aucune. T1 à T6 identiques à la passe 1 (aucun tap de plus) ; T3 est désormais tenu à 390 px avec 3 éléments (ligne en cours à y = 160). 0 débordement, 0 erreur de console, 0 requête en échec sur 33 routes × 4 largeurs × 2 thèmes ; contraste ≥ 5,2:1 (clair) et ≥ 6,0:1 (sombre) dans les tiroirs, feuilles, menus et la recherche.
5. Non testés en passe 1 et maintenant vus : accueil calme (bon), chargement à froid (défaut ci-dessus), contraste des couches (bon), persistance du thème (bonne, 3 choix), U07 réglé, U34 et U36 toujours là, inventaire §2 rejoué (tout retrouvé, aucune fonction perdue).
6. D6 : l'affirmation est exacte (la raison s'affiche dans la liste et la fiche dès que le serveur la fournit) ; la démonstration n'en fournit pas, donc l'écart avec la maquette est un écart de données. Peut attendre.
7. D10 à D18 : D14, D15, D17, D18 sont inchangés et peuvent attendre ; D11 (carte du PC hors ligne en pleine largeur) est le plus visible ; aucun ne bloque.
8. Score indicatif 86/100 (passe 1 : 83 ; interface d'origine 33 ; maquette 87). Déployable après correction du chargement à froid et de la fiche machine (D4).

## Corrections déclarées

| Correction déclarée | Vérifiée comment | Résultat | Preuve |
|---|---|---|---|
| D1 relance depuis la carte | exécuté, 390 px : verdict, badges, échouées serveur, cartes, requêtes, console à +0 s, +3,5 s, +7,5 s | OK : verdict 3 → 2, badges 2/2, 0 échouée, 0 échec réseau | `mesures/d1.log` (a0 à a2), `shots/d1-a.png` |
| D1 « Relancer ailleurs » (carte) | idem | OK, stable 4 s plus tard | `d1.log` b1, b2 |
| D1 relance depuis la fiche | fiche › Relancer › Échap › accueil | OK, 2 à traiter, pas de carte « Tâche échouée » | `d1.log` c1 |
| D1 relance depuis la recherche | « relancer » + Entrée | OK, 2 à traiter | `d1.log` d, d1, d2 |
| D1 relance hors interface, accueil ouvert | `POST /control` direct pendant que l'accueil est ouvert | OK : 2 à +1,5 s, +4 s, +8 s, badges 2/2 | `d1.log` e |
| D1 relance hors interface, avant ouverture | `POST /control` puis ouverture | OK : 2 dès le premier affichage et à +4 s | `d1.log` f |
| D1 cas inverse : événement sans tâche | ligne `tasks` supprimée en base, événement gardé (avant ouverture, puis pendant) | OK : carte « Tâche échouée · Tâche supprimée · cloud-ovh-1 » visible, « Classer » la retire, verdict 3 → 2, 0 requête 404 | `mesures/d1b.log` g1 à g3, `shots/d1-g.png` |
| D1 cas inverse : nouvel échec après relance | base forcée : tâche remise `failed` avec nouvel événement, puis sans nouvel événement | OK : la carte « Échouée » réapparaît en moins de 3 s, verdict 3, badges 3/3 | `d1b.log` h1 à h3, `shots/d1-h.png` |
| D2 recherche des tâches depuis l'accueil | 390 (toucher) et 1280 (Ctrl K) juste après connexion : « lot 3 », « it5 » | OK : « Éval it5 lot 3 », 5 tâches pour « it5 » | `mesures/search.log`, `shots/s2-*-recherche.png` |
| D3 états en français | mêmes requêtes | OK : « en file », « échouée », « en cours » ; plus de « ready » ni « failed » | `search.log` |
| D3 « journal » trouve Journaux, pluriels | « journal », « journaux », « machine », « machines », « tache », « tâche » | OK (« machine » ne propose que la page Machines, pas les machines : le groupe n'est pas cherché) | `search.log` |
| D3 verbes pause, reprise, relance et leur effet réel | Entrée sur « Mettre en pause cloud », « Reprendre », « Relancer » | OK : cloud-ovh-1 passe en pause (toast « Annuler »), Portable Aubin reprend, 0 échouée et verdict 2 ; « Mettre en pause MSI » (occupée) ouvre la confirmation qui nomme la tâche (212/300) ; mot « reprise » seul ne trouve rien (P3) | `search.log`, `search4.js`, `shots/s2-390-pause-msi-palette.png` |
| D3 Entrée, flèches, Échap, vide | exécuté 390 et 1280 | OK : flèches bornées, Échap ferme, focus rendu (bouton `#pal` à 390, `body` à 1280), « Aucun résultat pour « zzzz » », Entrée sur une tâche ouvre la fiche en 33 ms | `search.log`, `search4.js` |
| D3 lecture seule | jeton de lecture : « pause », « relancer », « reprendre », « créer », « ajouter » | OK : « Aucun résultat » pour chacun ; tâches et pages trouvées | `search.log` (lecture seule) |
| D4 texte de la carte machine hors ligne | accueil, tuile, fiche, 390 et 1280 | PARTIEL : carte de l'accueil « Installation du moteur interrompue à « Collecting torch » » (bon). Tuile de Machines : « Moteur : installation interrompue à l'étape pip (machine hors ligne) » + ligne brute « Collecting torch==2.15.0+cu132 ». Fiche : « Moteur · Installation en cours » alors que la machine est hors ligne (contradiction) | `mesures/d4.log`, `shots/d4-390-fiche.png`, `shots/d4-390-machines.png` |
| D4 machine EN LIGNE en installation | job d'installation créé par l'API sur cloud-ovh-1 (en ligne), état forcé « running, étape pip » en base | OK : « Moteur : installation en cours (étape pip) », jamais « interrompue » (tuile et fiche) ; la carte de l'accueil n'en parle pas (la machine est en ligne : correct) | `d4b.js`, `shots/d4b-*.png` |
| D5 ligne « en cours » sous le verdict | 360, 390, 430, sombre et clair, avec 3, 2, 1, 0 éléments ; 1280 | OK : présente à 2 et 3 éléments (hauteur 48 px), absente à 1 et 0 et à 1280 ; y = 158 à 161 ; 1er élément y = 232 à 235, bouton Relancer y bas = 436 à 453 (< 748) ; ouvre bien la fiche de la tâche ; texte lisible, nom tronqué (voir P3 ci-dessous) | `mesures/d5.log`, `shots/d5-*.png` |
| D7 accord du bandeau hors ligne | base forcée à 0, 1, 2 échecs, puis hors ligne | OK : « 0 échouée », « 1 échouée », « 2 échouées » | `mesures/d79.log`, `shots/d7-offline-390.png` |
| D9 le fond ferme les confirmations sans effet | clic sur le voile à 390 et 1280 ; données comparées avant/après | PARTIEL : approbation, tout classer, révocation de version : ferment sans effet. Pause d'une machine occupée : ne ferme pas. Formulaires (création de tâche, ajout d'ordinateur) : restent ouverts (voulu). Tiroir de tâche : se ferme à 1280 | `d79.log` |

## Défauts nouveaux ou persistants

### P2
**N1. Chargement à froid : verdict faux avant l'arrivée de la liste des échecs, écran vide sans squelette** (Accueil, 390 px)
- Reproduction : ouvrir l'accueil juste après la connexion avec des réponses retardées (`page.route` sur `/api/v1/**`, 600 ms puis 1,5 s puis 2,5 s). Exécuté.
- Observé : (a) dès que `#app` est visible, l'écran est vide (barre de recherche, tab bar et avatar vides, aucun `.sk`) pendant toute la latence d'une requête (`shots/cold-dark-390-900.png`) ; (b) puis l'accueil affiche un verdict calculé avec les seules alertes : avec 600 ms de latence « 1 à traiter » pendant ~1 s avant « 3 à traiter » ; avec une base où seul un échec subsiste (version approuvée, PC salon révoqué) l'accueil affiche **« Tout tourne » pendant ~1,2 s** puis « 1 à traiter » puis « 2 à traiter » (`mesures/cold.log`, `cold2.js`, `cold3.js`, `shots/cold3-*.png`). Le badge du dock suit le même chemin.
- Pourquoi c'est grave : c'est la promesse de l'écran (« est-ce que ça tourne ? ») ; sur réseau mobile lent, une tâche échouée est annoncée comme « Tout tourne ». Après la première réponse tout est juste.
- Correction attendue : tant que la liste des échecs (`refreshTodo`) n'a pas répondu une première fois, ne pas afficher de verdict (squelette du verdict et des cartes, ou « Chargement… ») ; afficher un squelette de coque (chrome) dès `#app` visible.

**N2. D4 restant : fiche et tuile de machine hors ligne** (Machines, fiche)
- Reproduction : serveur neuf, Machines › PC salon (390 ou 1280).
- Observé : fiche, bloc « Moteur » : « Installation en cours » (hors ligne depuis 26 h) ; tuile : « installation interrompue à l'étape pip » (jargon) et ligne brute « Collecting torch==2.15.0+cu132 » (`shots/d4-390-fiche.png`, `d4-390-machines.png`). Trois libellés différents pour le même état (accueil, tuile, fiche).
- Correction attendue : `machines.js` (mot du bloc, l.210) doit utiliser le même test « hors ligne » que `runtimeState` : « Installation interrompue » ; garder la ligne brute dans le détail ; unifier la phrase avec celle de l'accueil.

### P3
- **N3. D9 incomplet.** `ask()` de `operator.js` (pause d'une machine occupée, et les autres confirmations de machine : redémarrer, arrêter, révoquer une machine) n'a pas `scrimClose: true`, contrairement à `confirmDialog` de `ui.js`. Exécuté : `d79.log` « pause occupée : ouvert 1 → après fond 1 ». Correction : même option, ou réutiliser `confirmDialog`.
- **N4. Palette périmée après une relance.** Après « Relancer … » depuis la palette (sans passer par Tâches), `state.tasks` n'est pas rafraîchi : au rappel, « Éval it5 carte Monde échouée » et « Relancer Éval it5 carte Monde » sont encore proposés (`search.log`, « après relance, relancer »). L'effet d'un deuxième « Relancer » sur une tâche déjà en file n'a pas été testé. Correction : recharger les tâches à chaque ouverture de la palette.
- **N5. Recherche : « reprise » ne trouve pas « Reprendre »** (radical limité aux pluriels) ; « machine » et « tâche » ne listent pas les machines ni les tâches (seulement les pages et actions).
- **N6. Ligne « en cours » : nom très tronqué.** À 360 px le nom visible est de 92 px sur 280 (« Entraîn… »), à 390 px 122 px, à 430 px 162 px (`d5.log`, `clip`). Proposition : réduire l'espace du pourcentage ou passer le nom sur deux lignes ; la ligne reste utile.
- **N7. Bandeau hors ligne : « dernier état connu il y a 0 min »** (`shots/d7-offline-390.png`). Écrire « à l'instant » sous 1 min.
- **N8. Les toasts interceptent les clics.** « Tout est classé » (390 px) recouvre « En cours » et le titre Machines ; à 1280 px le toast « Ajouté aux favoris. » a bloqué plusieurs secondes un clic sur « Autres actions » dans la fiche de tâche (Playwright : « toast intercepts pointer events », `inv2.js`). Correction : `pointer-events: none` sur la zone des toasts hors de leur bouton « Annuler ».
- **N9. U34, U36 toujours là** (voir plus bas).

### Persistants de la passe 1 (état aujourd'hui, jugement)
D6 (voir plus bas), D8 inchangé (date « 2026-12-18 16:31:33 UTC », « 1 versions approuvées » : texte serveur), D10 (puces « Hors ligne1 », « Favoris0 » rognées à droite dans Machines), D11 (carte du PC hors ligne pleine largeur, 358 px), D13 (« Aléatoire » deux fois dans Évaluations), D14 (`#/entrainements` et `?t=curves` inchangés), D15 (titres de cartes de l'accueil 24 px, liens de Modèles et Données 20 px, Journaux 20 à 41 px, « Actualiser » 38 px), D16 (3 `h1` dans le DOM à l'accueil, 1 visible), D17 (Stratégie 6,8 écrans, Suivi 6,5, Journaux 5,3), D18 (la machine ajoutée n'apparaît pas dans Machines : jeton seulement). Tous exécutés ou mesurés dans cette passe (`rest.js`, `mesures/*.json`, `journey-e-m.log`, `journey-k-m.log`).

## Parcours T1 à T6 (390 × 844, tactile, serveur neuf, un tap = un appui, confirmation comprise)

| Tâche | Budget | Passe 1 | Passe 2 (mesuré) |
|---|---|---|---|
| T1 Voir si tout tourne | 0 tap | 0 | 0 tap, verdict y 112 à 160, 1er élément y 234 à 452 |
| T2 Lire la cause | 1 | 0 | 0 |
| T2 Relancer | 2 | 1 | 1 (verdict 2, focus sur la carte suivante) |
| T2 Relancer ailleurs | 4 | 3 (fantôme) | 3, plus de fantôme |
| T3 Entraînement en cours | 1, sans défiler | non tenu (y 836) | 0 tap, ligne visible à y 160 à 208 ; 1 tap pour ouvrir le suivi |
| T3 Résultat d'éval | 2 | 1 | 1 |
| T4 Pause libre / occupée | 2 / 3 | 1 / 2 | 1 (avec « Annuler ») / 2 (confirmation qui nomme la tâche) |
| T5 Ajouter un ordinateur | 3 | 3 | 3, 0 saisie (nom « Ordinateur 5 ») |
| T6 Approuver | 3 | 2 | 2, confirmation présente ; révocation confirmée |
| Créer une tâche | 2 | 2 | 2 (10 → 11 tâches) |

À 1280 × 800 : mêmes comptes pour T1, T2, T4, T6. Clavier seul : Relancer à la 20e tabulation (inchangé), Entrée relance, `?` ouvre l'aide. Journaux : `mesures/journey-*-m.log`, `runj-d.out`.
Jugement de la ligne D5 : elle ne fait pas doublon gênant (le bloc « En cours » est à y = 917 avec 3 éléments, donc hors écran, et la ligne disparaît à 0 ou 1 élément où il est visible) ; elle ne gêne pas (48 px, le 1er élément et Relancer restent visibles dans les 3 largeurs). Je recommande de la garder ; c'est un ajout à la maquette à faire valider par le propriétaire.

## Mesures
- Balayage 33 routes × 360 / 390 / 768 / 1280 × sombre / clair (`sweep.js`, `summ.js`, `mesures/*.json`) : 0 débordement (`scrollWidth` ≤ largeur demandée, 0 élément hors cadre), 0 erreur ou avertissement de console, 0 requête ≥ 400 ou en échec, 1 surface floutée au plus. Seuls signalements : champs à 14 à 14,5 px à 1280 px seulement (inchangé) et texte réservé aux lecteurs d'écran (faux positif).
- `overflow.js` (06-implementation/outils) sur 31 pages × 360, 390, 768, 1280 : « aucun débordement (31 pages × 360/390/768/1280) » (`passe2/overflow.out`).
- Contraste mesuré sur le rendu réel dans 38 états de couches par thème et largeur (`contr.js`, `contr.out`) : fiches de tâche (échouée, en cours, réussie, en file × 4 onglets), fiches machine (PC salon, MSI × 4 onglets), ajout d'ordinateur, création de tâche, confirmations d'approbation, de pause, de révocation, « Relancer ailleurs », menu de carte, recherche, feuille « + » : minimum sombre 6,08:1 (390) et 5,51:1 (1280, « Ctrl K » de l'accueil) ; clair 5,20:1 (« ● En direct », 390) et 5,16:1 (1280) ; 0 texte sous le seuil. Captures `shots/ctr-*.png`.
- Hauteur de page à 390 px (écrans) : Accueil 2,2 · Tâches 1,1 · Machines 1,6 · Résultats 2,1 · Plus 1,4 · Versions 2,3 · Journaux 5,3 · Suivi 6,5 · Stratégie 6,8.
- Cibles < 44 px sur l'accueil : 3 titres de cartes (24 px de haut), mais chaque carte a un grand bouton principal.

## Points non testés en passe 1, état maintenant
| Point | Résultat |
|---|---|
| Accueil sans rien à traiter | Exécuté (« Tout classer » à 360, 390, 430, sombre et clair). « Tout tourne » en grand, puis « En cours » (carte de l'entraînement) et « 3 en file », puis Machines. Bon, calme, aucune ligne compacte en double (`shots/d5-light-390-0-full.png`, `d5-dark-360-0.png`). Réserve : « Tout tourne » s'affiche alors que PC salon est toujours hors ligne, parce que l'utilisateur l'a classé ; c'est cohérent avec « classer » mais un repère « 1 classé » serait honnête (amélioration). |
| Chargement à froid | Défaut N1 (P2). |
| Contraste des tiroirs et feuilles | Bon (mesures ci-dessus). |
| Persistance du thème | Exécuté sans réécrire le thème au chargement : Clair, Sombre, Système choisis dans Préférences, conservés après rechargement (`data-theme` et `localStorage` identiques), connexion en clair correcte (`mesures/cold.log`). |
| U07 | Réglé : plus de balises en texte, « Aucun retour arrière ni erreur », « Aucune machine en retard » (`u.js`, `shots/u07-versions-390-dark.png`). |
| U34 (échelle de tailles) | Toujours là : 15 tailles distinctes sur l'accueil (10,5 · 11 · 11,5 · 12 · 12,5 · 13 · 13,5 · 14 · 14,5 · 15 · 16 · 17 · 18 …), 13 textes sur 41 sous 12 px dans Tâches, 30 sur 102 dans Résultats. P3 (hiérarchie bonne à l'œil, échelle non resserrée). |
| U36 (contour des champs) | Toujours là : les champs n'ont pas de bordure (0 px) ; leur bord est un fond à 4 % et un anneau interne à 7 %, soit environ 1,1:1 à 1,2:1 contre le fond, sous les 3:1 du critère WCAG 1.4.11 (sombre et clair, `u.js`). Le focus (2 px) est visible. P3 pour une console interne, P2 si une conformité est visée. |
| Inventaire `INVENTAIRE.md` §2 rejoué | Voir ci-dessous. |
| WebKit | Un essai : `Executable doesn't exist at /opt/pw-browsers/webkit-2359/pw_run.sh`. Non exécuté. |

### Inventaire §2 : où est chaque fonction aujourd'hui (exécuté sur 80 écrans à 1280, admin ; `inv.js`, `inv2.js`, `inv3.js`, `mesures/inventaire-labels.json`)
- 2.1, 2.2, 2.3 Machines : menu « … » de la tuile et de la fiche (MSI) : Détails, Réinstaller le moteur ou Suivre l'installation, Créer une tâche pour cette machine, Mettre en pause ou Reprendre, Mode et performances, Console à distance, Redémarrer le worker, Mettre à jour le worker, Renommer…, Recevoir les versions en essai (remplace « Mode canari »), Copier le lien. « Arrêter le worker » et « Révoquer » sont dans la « Zone dangereuse » de la fiche. « Démarrage automatique » est un interrupteur de la fiche. Pas d'« Activer/Désactiver le démarrage automatique » dans le menu (interrupteur de la fiche, état « Non rapporté » sur la démo), « Annuler la demande de démarrage » non vérifiable (aucune demande en cours). « Limites » était déjà inatteignable à l'origine. « Ajouter un ordinateur » : page Machines, feuille « + », palette, Accès et jetons.
- 2.1, 2.4 Tâches : fiche d'une tâche échouée : bouton « Relancer » fixe, menu « Autres actions » : Relancer ailleurs, Relancer une copie, Version du code, Copier le lien, Copier la configuration ; en cours : Déplacer sur une autre machine, Changer la priorité, Copier…, zone dangereuse Suspendre, Annuler ; en file : Choisir une machine, Version du code, Suspendre, Copier…, Changer la priorité, Annuler ; réussie : Relancer une copie, Voir dans Résultats. Onglets Résumé, Métriques, Journal, Configuration.
- 2.5 Accueil : Reporter 1 h et 24 h, Classer (menu « … » des cartes), Tout classer et Actualiser (menu du verdict). Les cartes KPI cliquables n'existent plus (remplacées par le verdict et les tuiles, voulu).
- 2.6 Interventions, administration : Accès et jetons (Nouveau jeton, Afficher, Révoquer, Réautoriser, machines révoquées), Stockage et publication (Lancer le ménage, Publier maintenant), Versions (Approuver, En essai, Révoquer avec confirmation), Données et Modèles (Épingler, Copier l'empreinte, Télécharger, Évaluer). « Acquitter les interventions » : remplacé par Classer et Tout classer de l'accueil. « Marquer comme traité » des expériences : non revu (aucun événement à traiter sur la démo).
- 2.7 Journaux : filtres Niveau (Tous, Erreurs, Avertissements, Info, Réussites), Période, Type, recherche, « Plus ancien », Pause du direct, Exporter, lien de la vue.
- 2.8 Résultats : exports CSV, JSON, PNG, SVG, Rapport HTML et Markdown (onglet Duels), heatmaps (Évaluations), Carnet (Ajouter la note), Classement, Qualité et coût. « Corriger », « Préenregistrer », « Afficher plus » : conditionnels aux données, non déclenchés sur la démo.
- 2.9 à 2.14 Parties (tournoi, direct, replay), Pilotage (mode, pause, observer), Stratégie (Valider, Prévisualiser, Créer les tâches), Studio (Lancer, Transformer, Vérifier et importer, Exporter le manifeste), Campagnes (Aperçu, Lancer), Suivi (suggestion), Diagnostics (Relancer les tests, Copier le rapport, lisible aussi en lecture seule : c'est une lecture), Calcul : tous présents à leur route. « Copier la recommandation » (Calcul) : conditionnel au benchmark, absent de la démo.
- 2.15 Palette et raccourcis : Ctrl K, `/`, `?`, `g` + lettre : actifs (`journey-l`, `kb2.js`) ; `g r` va vers Résultats ; `g p`, `g o` vers Parties et Modèles.
- Conclusion : aucune fonction de l'interface d'origine n'est introuvable ; ce qui a changé de place est retrouvable en 1 à 3 actions.

## Suivi des constats de l'audit revérifiés cette passe
| # | État passe 1 | État passe 2 |
|---|---|---|
| U03 | R | R (classer = retire partout, badge égal au verdict) |
| U07 | N | R |
| U25 | P | R (états en français dans la palette) |
| U34 | N | P : échelle non resserrée |
| U36 | N | T : contour des champs ≈ 1,1 à 1,2:1 |
| U39 | P | R (accord du bandeau) ; reste « 0 min » (N7) |
| U05 | R | R (D9 : une confirmation ne se ferme pas au fond, N3) |

## Score indicatif (grille 25 / 15 / 15 / 15 / 10 / 10 / 5 / 5)
| Dimension | Passe 1 | Passe 2 | Justification |
|---|---|---|---|
| Réussite des tâches, ergonomie | 21/25 | 23/25 | T1 à T6 tenus, T3 inclus ; D1 réglé ; N1 retient 2 points |
| Composition | 12/15 | 12/15 | D11, D12 inchangés |
| Hiérarchie | 13/15 | 14/15 | ligne « en cours » ; échelle U34 non resserrée |
| Pertinence des actions et composants | 12/15 | 13/15 | recherche avec verbes ; confirmations ; N3, N4 |
| Cohérence esthétique | 9/10 | 9/10 | |
| Personnalisation, états | 8/10 | 8/10 | calme et hors ligne bons ; chargement à froid sans squelette (N1) |
| Responsive | 4/5 | 4/5 | 0 débordement ; cibles D15 |
| Accessibilité | 4/5 | 4/5 | contraste bon ; champs U36 ; D16 |
| **Total** | **83** | **87** | repères : interface d'origine 33, maquette 87. Je retiens 86 : N1 est un défaut de confiance sur l'écran principal que la grille compte à moitié |

(Total des lignes 87 ; ajusté à 86/100 pour N1 et N2 non corrigés.)

## À corriger avant de déployer
1. N1 : pas de verdict ni de badge avant la première réponse de la liste des échecs ; squelette de coque au chargement à froid.
2. N2 : fiche machine hors ligne « Installation en cours » et lignes brutes « Collecting torch… » (finir D4 : même phrase partout).
3. N3 : `ask()` de `operator.js` (confirmations de machine) : fermeture au fond, comme `confirmDialog` (petit, mais corrige une incohérence déclarée comme réglée).

## Peut attendre
N4 à N8 (palette périmée, « reprise », nom tronqué de la ligne, « il y a 0 min », toasts qui interceptent les clics) ; D6 (la raison apparaît dès que le serveur la donne : vérifié en forçant `reason` en base, elle s'affiche dans la liste Tâches, la fiche et, via `waiting`/`blocked`, sur l'accueil ; la démo n'en produit pas, et le serveur ne renseigne `reason` d'une tâche en file que pour les dépendances ; pour approcher la maquette il faudrait composer la raison côté client à partir de l'`idle_reason` des machines, décision de conception) ; D8, D10 à D18 ; U34, U36 (le contour des champs devient P2 si une conformité WCAG est visée).

## Ce que je n'ai pas pu tester
- WebKit (un essai, indisponible), iPhone, Safari, PWA installée, feuille de partage, glisser de la glissière au doigt, vrai réseau mobile (la latence est émulée par `page.route`).
- Vraies machines : installation réelle du moteur (l'état « en ligne en cours d'installation » est une écriture directe en base du serveur de démonstration, pas un agent), mise à jour d'agent, apparition d'une nouvelle machine.
- Effet d'un deuxième « Relancer » sur une tâche déjà en file (palette périmée, N4) ; « Réessayer » après échec de la relance ; « Marquer comme traité », « Corriger », « Préenregistrer », « Afficher plus », « Copier la recommandation » (aucune donnée de démonstration pour les déclencher).
- Lecteur d'écran, `prefers-reduced-motion`.
- L'état « 2 échecs » du bandeau et « nouvel échec » ont été produits en modifiant la base du serveur de démonstration (SQLite, hors interface) ; la forme des données suit le serveur réel mais ce n'est pas une panne réelle.
