# Contrefactuel par composante sur les morts précoces d'e08 (2026-12-03)

Statut : **diagnostic exploratoire, protocole fixé AVANT de lancer les rejeux** (cette section a été commitée avant tout résultat). Échantillon minuscule : 5 parties de sélection déjà consommées (bg72000011/12/17/19/20), 3 graines de décodage par bras. Aucune statistique inférentielle, aucune preuve de force.

## Protocole (fixé d'avance)
- Agent : `spawngreedy:runs/_snap/spawn_it1_e08.pt`. Parties : ids 11, 12, 17, 19, 20 de `benchmarks/sel_sg_it1_e08_n30.json` (cartes NorthAmerica, graines 72 000 011–020, déjà consommées ; aucune graine ≥ 82 000 001, aucune carte réservée).
- Rejeu déterministe depuis le début via `eval_big.play` ; e08 décide jusqu'à la décision K1 (≈ 1 000 ticks avant la mort, comme `reports/diag_morts/cf_summary.json` ; id 11 : K1 = 250, ≈ 2 000 ticks avant l'effondrement, car à K1 = 367 e08 n'a déjà plus que 3 tuiles). Ensuite, **une seule composante** de sa décision est remplacée jusqu'à la fin du suivi (mort d'origine + 150 décisions). Le RNG de décodage torch est ré-initialisé (graine 1, 2 ou 3) à K1+1 dans TOUS les bras, témoin compris : les bras sont appariés par graine.
- RNG de `NeuralAgent` : comportement **corrigé** (défaut du dépôt, `OFSI_RNG_LEGACY` non défini ; refusé par le script sinon).
- Bras (voir l'en-tête de `ofsi/rl2/diag_composantes.py`) : `ctrl` (e08 sans changement) ; `capped` (décodage `capped:` littéral : neutre ≤ 0,26, bateau ≤ 0,30, ATTACK_PLAYER non plafonné) ; `cap5` (fraction de toute attaque plafonnée à la borne qu'appliquerait TeacherV5 ; type et cible inchangés) ; `hold` (suppression des ATTACK_PLAYER/BOAT visant une NATION dont les troupes > les troupes d'e08) ; `city` (BUILD_City ajouté quand le moteur le déclare légal) ; `all` (hold + cap5 + city, bras de somme non demandé).
- **Critères fixés d'avance** : (1) survie locale à mort d'origine + 150 décisions (la partie n'a pas fini en `dead`, ni en `loss_winner_other`) ; (2) nombre de décisions sous attaque entrante (au moins une attaque non en retraite) entre K1+1 et la fin du suivi, avec le nombre de décisions observées (une partie morte a moins de décisions). Porte de fidélité : les K1−1 premiers états enregistrés doivent être identiques (tick, tuiles, troupes, or, unités) à ceux du rejeu fidèle `reports/diag_morts/e08_<id>_warm.json`.
- Aucune conclusion de force : comptes bruts uniquement.

## Écarts au protocole et déroulé (FAITS)
- 105 rejeux : 5 parties × 7 bras × 3 graines de décodage. Les bras du protocole fixé d'avance sont `ctrl`, `capped`, `cap5`, `hold`, `city` et `all` (somme, annoncé comme non demandé). **`city2` a été ajouté APRÈS avoir vu** que `city` ne s'applique presque jamais (voir § Économie) : il est post hoc, exploratoire.
- La journalisation de la légalité de BUILD_City (compteurs `city_non_legal_*`) et `city2` ont été ajoutés au script après les 90 premiers rejeux. Les 30 rejeux `city` et `all` ont été refaits avec le script final : **les 30 donnent exactement la même issue, la même décision de fin et le même historique de tuiles** que la première passe (la journalisation n'influence pas la décision).
- **Porte de fidélité : 105 rejeux sur 105 passent** (les K1−1 premiers états identiques au rejeu fidèle d'e08, pour tous les bras).
- **Les 15 témoins `ctrl` reproduisent exactement les anciens bras `reseed<N>` de `reports/diag_morts`** (même issue, même nombre de décisions, même `tuiles_hist`). Avec le comportement RNG corrigé, ces parties retrouvent donc les flux de l'ancien rejeu « cache chaud » ; le pilote est déterministe.
- Aucun rejeu ne finit en `loss_winner_other` : toutes les issues sont `dead` ou `horizon`. « Survie » = `horizon` (vivant à mort d'origine + 150 décisions). Il s'agit de survie LOCALE, pas de victoire.
- Aucune graine ≥ 82 000 001, aucune carte réservée. Cartes : NorthAmerica uniquement (les 5 ids). 2 processus lourds au plus. Environnement : le worktree de ce travail avait été créé sur un commit ancien et a été avancé (fast-forward) à 8f5e2a0 ; `vendor/` et `tools/` y sont des liens vers le dépôt principal (non commités).

## Résultats bruts (FAITS)
Fichiers : `reports/diag_composantes/summary.json` (une ligne par rejeu), `summary_tables.txt`, `matrice_par_graine.txt`, `fenetre50_par_graine.txt`, rejeux complets dans `runs/*.json.gz`.

### Tableau par bras (5 parties × 3 graines = 15 rejeux par bras)
« Sous attaque » = décisions avec au moins une attaque entrante non en retraite / décisions observées entre K1+1 et la fin du suivi (une partie morte a moins de décisions observées : le dénominateur diffère).
« Appariés » = sur les 15 couples (id, graine) : [bras vivant et témoin mort] / [bras mort et témoin vivant].
« Identiques » = nombre de rejeux dont la trajectoire (historique de tuiles et nombre de décisions) est exactement celle du témoin de même graine.

| bras | composante changée | survie /15 | survie hors id 12 /12 | sous attaque (part) | appariés +/− | identiques au témoin | intervention appliquée (somme des 15 rejeux) |
|---|---|---|---|---|---|---|---|
| `ctrl` | aucune (e08, graine réinitialisée à K1+1) | 5 | 2 | 631/2 234 (0,28) | — | — | — |
| `capped` | `capped:` littéral (neutre ≤ 0,26, bateau ≤ 0,30) | 5 | 2 | 657/2 146 (0,31) | 0 / 0 | 11/15 | pas de compteur (décodage) |
| `cap5` | fraction ≤ borne v5 (réserve, 1,67 × défenseur, 8 500) | **7** | 4 | 925/2 424 (**0,38**) | 3 / 1 | 1/15 | 550 ordres réduits : ATTACK_PLAYER 46 (106 déjà sous la borne), NEUTRAL 393 (249), BOAT 111 (59) |
| `hold` | pas d'attaque contre une NATION plus forte | 4 | 3 | 669/2 327 (0,29) | 1 / 2 | 8/15 | **22 ATTACK_PLAYER supprimés en tout**, dans 7 rejeux ; 0 BOAT |
| `city` | BUILD_City forcé quand légal | 5 | 2 | 641/2 218 (0,29) | 1 / 1 | 10/15 | **14 villes ajoutées en tout** sur 2 228 décisions |
| `all` | hold + cap5 + city | 7 | 4 | 916/2 377 (0,39) | 3 / 1 | 1/15 | 12 attaques supprimées, 9 villes ajoutées, fractions réduites comme `cap5` |
| `city2` (post hoc) | autres BUILD_*/UPGRADE supprimés + city | 6 | 3 | 632/2 115 (0,30) | 2 / 1 | 2/15 | 26 villes ajoutées ; 153 postes de défense, 63 ports, 11 usines, 5 améliorations supprimés |

Référence (non rejouée ici, `reports/diag_morts/cf_summary.json`) : v5 prenant la main définitivement à K1 survit dans les mêmes 5 parties (11 à K1 = 250, 12, 17, 19, 20), une seule trajectoire déterministe par partie.

### Survie par partie (vivants sur 3 graines · sous attaque / observées, somme des 3 graines)
| id (K1, horizon) | ctrl | capped | cap5 | hold | city | all | city2 |
|---|---|---|---|---|---|---|---|
| 11 (250, 567) | 0/3 · 109/410 | 0/3 · 119/323 | 0/3 · 228/604 | 0/3 · 105/435 | 0/3 · 109/410 | 1/3 · 228/612 | 0/3 · 105/374 |
| 12 (428, 628) | 3/3 · 139/600 | 3/3 · 154/600 | 3/3 · 310/600 | **1/3** · 192/521 | 3/3 · 139/600 | 3/3 · 308/600 | 3/3 · 137/600 |
| 17 (512, 712) | 1/3 · 138/489 | 1/3 · 138/489 | 1/3 · 122/373 | 1/3 · 138/489 | 0/3 · 148/380 | 0/3 · 117/260 | 1/3 · 156/355 |
| 19 (93, 293) | 1/3 · 152/480 | 1/3 · 153/479 | **3/3** · 173/600 | 2/3 · 145/597 | 2/3 · 152/573 | 3/3 · 175/600 | 2/3 · 149/573 |
| 20 (327, 527) | 0/3 · 93/255 | 0/3 · 93/255 | 0/3 · 92/247 | 0/3 · 89/285 | 0/3 · 93/255 | 0/3 · 88/305 | 0/3 · 85/213 |

Le détail par graine, avec la décision de mort, est dans `matrice_par_graine.txt`.

### Fenêtre fixe des 100 premières décisions après K1 (somme des 15 rejeux par bras ; `summary_tables.txt`)
| bras | décisions observées | sous attaque | ATTACK_PLAYER émis | BUILD_City émis | postes de défense émis | réserve moyenne troupes/max |
|---|---|---|---|---|---|---|
| ctrl | 1 411 | 456 | 73 | 7 | 31 | 0,64 |
| capped | 1 411 | 468 | 75 | 7 | 32 | 0,64 |
| cap5 | 1 402 | 623 | 97 | 9 | 28 | 0,62 |
| hold | 1 413 | 441 | 65 | 6 | 32 | 0,67 |
| city | 1 411 | 462 | 74 | 12 | 31 | 0,64 |
| all | 1 392 | 606 | 91 | 11 | 26 | 0,64 |
| city2 | 1 334 | 453 | 71 | 21 | 0 | 0,62 |

### Économie : pourquoi `city` s'applique si peu (FAIT, compteurs `city_non_legal_*`)
BUILD_City est « légal » (masque du moteur) quand l'or couvre le coût ET qu'une tuile candidate existe. Sur les 2 211 décisions où il ne l'est pas dans le bras `city`, **2 197 le sont par or insuffisant** et 14 faute de tuile. Le coût d'une ville observé double à chaque ville construite : 125 000, 250 000, 500 000, puis 1 000 000. L'or médian d'e08 après K1 vaut 52 000 à 289 000 selon le rejeu (15 rejeux `city`) ; il dépasse rarement le coût de la prochaine ville. Forcer la construction « quand c'est possible » change donc peu de chose ; même en supprimant les autres dépenses (`city2`), le bras ajoute seulement 26 villes en 15 rejeux.

## Lecture (FAITS d'abord, puis HYPOTHÈSES)
**Faits**
1. Aucun des trois remplacements pris seul ne ramène la survie au niveau de v5 (5 parties sur 5). Meilleur bras : `cap5`, 7 survies sur 15 contre 5 sur 15 pour le témoin ; hors id 12 (où les 3 témoins survivent), 4 sur 12 contre 2 sur 12. L'écart vient d'une seule partie : id 19 (1/3 → 3/3 pour `cap5`). Dans id 11, `cap5` retarde la mort sans l'éviter (morts aux décisions 395, 418, 544 contre 349, 448, 366).
2. `capped:` littéral = témoin : 5 sur 15, trajectoire identique au témoin dans 11 rejeux sur 15. Il ne plafonne ni ATTACK_PLAYER, ni, en pratique, les fractions neutre et bateau d'e08.
3. `hold` ne s'applique presque jamais : 22 attaques supprimées en tout, dans 7 rejeux sur 15 ; les 8 autres sont identiques au témoin. Il donne 4 survies sur 15 (témoin 5). Dans id 12, une seule attaque supprimée par rejeu fait passer 2 graines sur 3 de la survie à la mort (décisions 610 et 569) : une perturbation minime suffit à faire basculer une partie, dans ce sens comme dans l'autre.
4. Le critère « décisions sous attaque » n'est pas réduit par `cap5` ni `all` : part de 0,38–0,39 contre 0,28 pour le témoin, sur la fenêtre complète comme sur les 100 premières décisions (623/1 402 contre 456/1 411). Elle est plus haute dans id 12 (310 contre 139 sur 3 graines) et dans id 11 (228 contre 109) ; sur les 50 premières décisions, elle est plus basse seulement dans id 11 (9/14/7 contre 13/34/10 selon la graine) et plus haute dans id 12 et id 17 (graine 1 : 29 contre 0). Les autres bras sont à 0,29–0,31. Dans le diagnostic précédent, v5 repris à K1 n'était plus attaqué du tout sur 50 décisions dans id 11 et id 17 ; **aucun bras de composante ne reproduit ce « plus jamais attaqué »** (id 17, graine 1 : 0 attaque pour le témoin, `hold`, `city`, `city2` ; 29 pour `cap5`).
5. Pour id 20, aucun bras ne change quoi que ce soit : 0 survie sur 21 rejeux (7 bras × 3 graines), et 0 à 1 ATTACK_PLAYER émis dans la fenêtre de 50 décisions. Les composantes testées ne jouent aucun rôle dans cette partie. Idem id 11 : 1 survie sur 21 rejeux (bras `all`, graine 3).
6. Les témoins reproduisent les anciens bras `reseed` : 5 survies sur 15 (id 11 : 0/3, id 12 : 3/3, id 17 : 1/3, id 19 : 1/3, id 20 : 0/3).

**Hypothèses (non testées ici)**
- H1. Parmi les trois composantes, la fraction (version v5 : réserve et dimensionnement par rapport au défenseur) est la seule dont l'effet sur la survie n'est pas nul, uniquement dans id 19, et sans baisse des attaques subies. Elle réduit surtout les envois d'expansion (NEUTRAL réduit 393 fois sur 642 ordres, BOAT 111 sur 170). Pourquoi la part sous attaque monte reste inexpliqué : un territoire qui s'étend moins vite est une piste, une meilleure survie qui prolonge l'exposition aussi ; rien n'a été isolé.
- H2. Ce qui fait survivre v5 n'est pas contenu dans une seule des trois composantes (v5 : 5 survies sur 5 ; meilleur bras : 7 sur 15). Candidats non rejoués : choix de la CIBLE (v5 attaque le joueur le plus faible, seulement quand il a de quoi envoyer 1,22 × le défenseur), gestion des alliances, réserve calculée sur la menace entrante, et l'historique interne de v5 (v5 démarre ici à K1 avec un historique vide).
- H3. À ≈ 1 000 ticks avant la mort, la partie est peut-être déjà perdue pour les ids 11, 17 et 20 quelle que soit la composante : l'état d'e08 à K1 (troupes, voisins) domine. Le diagnostic précédent montre pourtant que v5 repris à K1 survit dans ces trois parties, ce qui renvoie à H2.
- H4. Le bruit de décodage et la sensibilité aux perturbations expliquent une part des écarts observés (voir Limites).

## Limites
- **n minuscule** : 5 parties, une carte (NorthAmerica), 3 graines par bras ; chaque partie de sélection a été choisie parce qu'e08 y meurt (régression vers la moyenne : le témoin survit déjà 5 fois sur 15). Une différence de 1 à 2 survies sur 15 est dans l'ordre de grandeur du bruit : id 12 passe de 3/3 à 1/3 avec une seule attaque supprimée. Aucun test d'hypothèse n'est calculé ; les décomptes « appariés » sont des comptes de couples discordants, pas des p-valeurs.
- Les trajectoires sont chaotiques : tout changement de décision modifie la suite du moteur ; `cap5` modifie 550 ordres et `hold` 22, donc leurs effets ne sont pas comparables en « dose ».
- « Nation plus forte » = troupes actuelles de la NATION cible > troupes d'e08 (les bots ne sont pas concernés ; les débarquements BOAT vers une NATION plus forte sont inclus, 0 cas). D'autres définitions (tuiles, rapport 1,22 comme v5) donneraient une retenue plus large ; non testé.
- `cap5` ajoute au plafond de fraction la RÈGLE DE RÉSERVE de v5 (réserve = max(1,3 × menace entrante ; 0,15 × maxTroops)) : la composante n'est donc pas « fraction pure ». Les attaques ne sont jamais supprimées, alors que v5 en supprime quand il n'a pas 1,22 × le défenseur (cela relève de la retenue, non testé ici).
- L'économie testée est « construire une ville quand c'est légal » ; elle est limitée par l'or (voir § Économie), pas par le choix. Une économie plus riche (ports, marchands, usines, navires de commerce de v5) n'a pas été remplacée.
- Les remplacements sont définitifs (de K1+1 à la fin du suivi). Pas de variante en fenêtre courte, pas d'autre K1 (id 11 à K1 = 367 non rejoué : e08 y est déjà réduit à 3 tuiles).
- Tout est local, à ≈ 1 000 ticks avant la mort d'origine. Aucune évaluation de victoire, aucun lien avec les benchmarks.

## Pistes (provisoires, à confirmer avant tout entraînement)
Ces résultats ne désignent pas de composante sur laquelle appliquer un DAgger ciblé : la fraction seule n'explique pas l'effet v5, et la retenue et l'économie, telles que définies ici, ne s'appliquent presque pas. Si l'on poursuit, les expériences les plus informatives seraient des contrefactuels sur la CIBLE et la RÉSERVE, ou un relais « v5 sauf une composante » (on part de v5 et on lui retire une composante, au lieu d'en ajouter une à e08), avec davantage de parties et des graines neuves hors de l'échantillon de sélection.

## Fichiers
- `ofsi/rl2/diag_composantes.py` (pilote, un rejeu par appel), `ofsi/rl2/run_composantes.sh` (2 processus au plus ; saute les sorties existantes), `ofsi/rl2/diag_composantes_summary.py` (porte de fidélité, tableaux, `summary.json`).
- `reports/diag_composantes/` : `runs/c_<id>_k<K1>_<bras>_s<graine>.json.gz` (105 rejeux complets : trajectoire, compteurs et évènements d'intervention, intégrité), `summary.json`, `summary_tables.txt`, `matrice_par_graine.txt`, `fenetre50_par_graine.txt`, `run.log`, `run2.log`.
- Commandes : avec `. reports/diag_morts/env.sh`, `bash ofsi/rl2/run_composantes.sh` puis `python ofsi/rl2/diag_composantes_summary.py`.
