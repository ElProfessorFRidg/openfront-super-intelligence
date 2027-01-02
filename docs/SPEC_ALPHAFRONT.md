# Spécification : agent de référence `ext:alphafront` (AlphaFront-réimpl. OFSI)

Statut : **spécification de réimplémentation**, rédigée le 2026-12-07 en salle blanche. Aucune partie d'évaluation n'a été jouée ; la seule partie jouée est une fumée technique (§8), dont le résultat n'est pas interprété.

- Abréviations : `OR/` = `/home/user/ext_refs/openfront-rl` (josh-freeman, « AlphaFront », HEAD `1ba66fb`, licence **AGPL-3.0**) ; `W/` = `/home/user/ext_refs/weights_josh` (poids, licence **MIT**, HF `mischievers/openfront-rl-agent`).
- Règle de licence suivie : le code `OR/` a été **lu** pour écrire ce document en prose. Aucune ligne de `OR/` n'est copiée ni paraphrasée ligne à ligne dans `ofsi/ext/`. L'implémentation `ofsi/ext/alphafront.py` a été écrite à partir de ce document. Les poids ne sont pas versionnés (§1).
- Nom du bras : « AlphaFront-réimpl. OFSI », pas « AlphaFront ». Une part importante du comportement de la référence est dans son **exécuteur heuristique côté serveur**. Nous le réimplémentons sous les contraintes de nos candidats légaux. Toute mesure porte donc sur *réseau publié + notre exécuteur*.
- Légende : **[V]** lu et vérifié dans le code ou les fichiers. **[I]** incertain ou non vérifiable. **[D]** divergence inévitable avec notre moteur ou notre arène.

## 1. Poids et réseau

| Élément | Spécification | Source |
|---|---|---|
| Fichiers | `W/v19b/best_model.pt` (SHA-256 `27c58dc5…821868`, variante par défaut `v19b`) ; `W/best_model.pt` (SHA-256 `31859589…7820b1`, variante `best`). Empreintes vérifiées **avant** tout dépickling ; tout écart entraîne un refus. **[V]** (recalculées le 2026-12-07) | `docs/FAISABILITE_REFERENCES_PUBLIQUES.md`, addendum |
| Chargement | `torch.load(p, map_location="cpu", weights_only=True)` uniquement. Le contenu est un dictionnaire de tenseurs brut (pas d'enveloppe `model`). **[V]** | `OR/rl/play.py:28-46` |
| Architecture | MLP : 96 → 512 → 512 → 256 avec ReLU après chaque couche (clés `backbone.0/2/4`). Quatre têtes linéaires sur la sortie 256 : type d'action (17), cible (16), troupes (5), valeur (1). **[V]** formes lues sur les deux fichiers | `OR/rl/train.py:64-96` ; `OR/train_v19.slurm:39` |
| Conditions d'entraînement de v19b | Difficulté Easy, `opponents: 2`, `obs_dim` 96, `max_neighbors` 16. Cartes : plains, big_plains, world, giantworldmap, ocean_and_land, half_land_half_ocean. **[V]** Sens exact de « 2 adversaires » (nations ? tribus ?) et cadence `ticks_per_step` : **absents** de `state.json`. **[I]** | `W/v19b/state.json` |
| Provenance de `best_model.pt` (racine) | Version et conditions d'entraînement inconnues. **[I]** | — |
| Code de v19 | Branche `v19-potential-shaping`, absente du clone. Le code de `main` lu ici peut différer de celui qui a produit v19b. **[I]** | `OR/train_v19.slurm:26` |

## 2. Observation (96 flottants)

Index 0 à 15 : soi. Index 16 à 95 : 16 emplacements de 5 valeurs pour les « voisins » (§2.2). Le calcul côté Python est identique dans `OR/rl/env.py:172-214`, `OR/rl/vec_env.py:135-172` et `OR/rl/play.py:137-171`. La version d'entraînement est `vec_env.py` avec le protocole multi-agents du serveur (`OR/rl/vec_env.py:240-242, 305-307` ; `OR/rl/env_server.ts:1266-1299`). Remarque : `env.py` de `main` (champ `numOpponents`, une seule `action`) n'est **plus** synchrone avec `env_server.ts`. **[V]**

### 2.1 Bloc « soi » (référence → notre source)

| i | Sens (référence) | Normalisation | Notre calcul | Statut |
|---|---|---|---|---|
| 0 | tuiles possédées / (W×H), carte entière, eau comprise | ÷ (W×H) | `self.tiles / (w*h)` | [V] `OR/rl/env_server.ts:321, 662` |
| 1 | troupes | ÷ 1e5 | `self.troops / 1e5` | [V] |
| 2 | or | ÷ 1e6 | `self.gold / 1e6` | [V] |
| 3 | `territoryPct` = tuiles / (W×H), redondant avec 0 | brut | identique à 0 | [V] `OR/rl/env_server.ts:663` |
| 4 | nombre d'attaques entrantes (`incomingAttacks().length`) | ÷ 10 | `len(incomingAttacks)` (même appel moteur, retraites comprises chez nous) | [V] `:547` ; inclusion des retraites dans leur fork **[I]** |
| 5 | nombre d'attaques sortantes | ÷ 10 | `len(outgoingAttacks)` | [V] `:548` |
| 6 | nombre de **toutes** mes unités (tous types) | ÷ 20 | `len(st.units)`. **[D]** Notre adaptateur filtre `isActive()` (`adapter/state2.mts:23`) ; la référence compte `units()` sans filtre (`:521`) |
| 7 | nombre de voisins **avant** troncature à 16 (joueurs vivants + pseudo-voisins sauvages) | ÷ 16 (peut dépasser 1) | `nOthersAlive` (compte complet) + nombre de pseudo-voisins sauvages | [V] `OR/rl/vec_env.py:147` ; **[D]** nos pseudo-voisins sont approchés (§2.3) |
| 8 | possède un silo | 0/1 | `units["Missile Silo"] > 0` | [V] `:561` |
| 9 | possède un port | 0/1 | `units["Port"] > 0` | [V] `:562` |
| 10 | possède un SAM | 0/1 | `units["SAM Launcher"] > 0` | [V] `:563` |
| 11 | navires de guerre | ÷ 5 | `units["Warship"]` | [V] `:564` |
| 12 | bombes en vol (Atom + Hydrogen + MIRV, sans les ogives MIRV) | ÷ 5 | somme des trois comptes | [V] `:565-570` |
| 13 | ticks écoulés depuis la **fin** de la phase d'apparition | ÷ 1e5 | `tick − tick0`, où `tick0` est le tick de notre 1re décision après l'apparition | [V] `OR/rl/env_server.ts:1189-1194, 1245, 1296`. **[D]** `spawn_wait` avance par pas de 40 ticks, d'où une erreur de 0 à 39 ticks (moins de 4e-4 après normalisation). Après un changement d'agent (`switch:`), `tick0` est la 1re décision vue par l'agent. |
| 14 | résultat de la dernière construction : 1 = succès, 0 = pas une construction, −1 = échec | — | 1 si notre ordre de construction (types 4 à 10) a été émis, −1 s'il n'a pas pu l'être, 0 pour les autres types | [V] `OR/rl/env_server.ts:184-190, 875, 944-992` ; `OR/rl/vec_env.py` (même règle). **[D]** Chez nous, sens « ordre émis vers un candidat légal ». Chez eux, « `canBuild` passé et exécution ajoutée ». Aucun des deux ne garantit l'achèvement. |
| 15 | dernière action « réussie » (noop compte comme réussite) | 0/1 | vrai si noop ou si un ordre a été émis | [V] `:876, 1070-1073`. Même réserve qu'en 14 |

Avant la 1re action : 14 = 0, 15 = 0 (`:1209-1210`). **[V]**

### 2.2 Voisins (16 emplacements × 5)

- **Liste** : tous les joueurs vivants autres que moi (`OR/rl/env_server.ts:342-354`), puis les pseudo-voisins sauvages (`:443-446`). **Tri stable** : voisins terrestres d'abord, puis tuiles décroissantes (`:513-516`). Les 16 premiers sont gardés. **[V]**
- Pour chaque emplacement : (a) tuiles ÷ (W×H) ; (b) troupes ÷ 1e5 ; (c) relation ÷ 3, avec l'énumération Hostile 0, Distrustful 1, Neutral 2, Friendly 3 (`OR/src/core/game/Game.ts:424-429`, valeur de `me.relation(p)`) ; (d) voisin terrestre 0/1 (partage une frontière : `rlPlayer.neighbors()` filtré sur les joueurs, `:327-332`) ; (e) distance (§2.4). Emplacements vides : zéros. **[V]**
- Nos sources : `st.players` (tuiles, troupes, `relation` = `me.relation(p)`, `border` = `sharesBorderWith`, `allied`).
- **[D]** `state2` ne liste que `maxPlayers` joueurs (24 en v2, 64 en v3/v4 : `adapter/state2.mts:45`), triés selon **notre** pertinence. Nous re-trions selon la règle de la référence. Un joueur non frontalier, gros mais hors des K listés (cas possible avec ≥ 24 joueurs et K = 24), peut manquer et être remplacé par un plus petit. Les égalités de tuiles sont départagées dans notre ordre, pas dans celui de `game.players()`.

### 2.3 Pseudo-voisins « terre sauvage »

- **Référence [V]** (`OR/rl/env_server.ts:356-446`, recalcul tous les 10 ticks `:218`) :
  1. La frange est l'ensemble des tuiles de terre **sans propriétaire** adjacentes (4-voisinage, `OR/src/core/game/GameMap.ts:280-290`) à une de mes tuiles frontière.
  2. Chaque composante 4-connexe de la frange donne un pseudo-voisin.
  3. Taille d'un pseudo-voisin = tuiles de la composante + 3 couches de parcours en largeur sur la terre sans propriétaire.
  4. Valeurs fixes : troupes 0, relation 0, terrestre 1, distance 0.
  5. Il est mémorisé avec ses tuiles frontière à moi, qui servent de point de départ d'attaque.
- **Variante non retenue [V]** : le client navigateur ignore les composantes de moins de 20 tuiles (`OR/rl/bot-rl.mjs:652`). Nous suivons le serveur d'entraînement.
- **Notre approximation [D]** : l'agent n'a pas la carte de propriété. Il reçoit seulement la grille grossière `grid2` de son observation (≤ 32×32 cellules de `blk = ceil(max(W,H)/32)` tuiles ; fractions terre, moi, allié, autre ; échantillon 1/2 ; rafraîchie toutes les 5 décisions, `ofsi/rl2/env2.py:88-93`, `adapter/daemon.mts:151-167`).
  1. Une cellule de frange est une cellule contenant de la terre neutre (terre − moi − allié − autre > 0) qui est soit mixte avec moi, soit 4-voisine d'une cellule à moi.
  2. Les composantes sont 4-connexes.
  3. Taille estimée = min(tuiles neutres des cellules, 4 × blk × nombre de contacts). Le facteur 4 vient de « frange + 3 couches ».
  4. Conséquences : nombre, tailles et ordre des pseudo-voisins seulement **approchés** ; rafraîchissement 100 ticks au lieu de 10. Sans grille (phase d'apparition), il n'y a pas de pseudo-voisin.

### 2.4 Distance (5e valeur d'un emplacement)

- **Référence [V]** (`OR/rl/env_server.ts:448-511`) :
  1. Centroïdes de **mes** tuiles frontière, par composante (connexité à travers mes tuiles intérieures), recalculés tous les 50 ticks (`:219`).
  2. Pour chaque joueur : minimum de la distance L1 entre une de **ses** tuiles frontière et un de mes centroïdes, divisé par (W+H).
  3. Valeur 1,0 si rien n'est calculable ; 0 pour les pseudo-voisins sauvages.
  4. Remarque : pour un territoire compact, le centroïde de l'anneau frontière est proche du centre. Un voisin adjacent n'est donc **pas** à 0.
- **Notre approximation [D]** : nous ne connaissons pas les tuiles des autres joueurs.
  1. Mes centroïdes viennent de `grid2` : centres des cellules frontière, par composante 4-connexe de mes cellules.
  2. Points connus d'un joueur : (i) s'il est frontalier, les centres des cellules « autre » au contact des miennes, **communes à tous les frontaliers**, faute d'attribution par joueur ; (ii) les cibles de nos candidats `boat` et `nuke` dont il est propriétaire.
  3. Sans point connu : 1,0, la valeur par défaut de la référence.

## 3. Actions (`MultiDiscrete [17, 16, 5]`)

`OR/rl/env.py:15-33, 112-114` **[V]**. Types : 0 noop, 1 attaque, 2 attaque par bateau, 3 retraite, 4 ville, 5 usine, 6 poste de défense, 7 port, 8 SAM, 9 silo, 10 navire de guerre, 11 bombe atomique, 12 bombe H, 13 MIRV, 14 déplacer un navire de guerre, 15 amélioration, 16 suppression d'unité.

- **Cible** : indice d'emplacement 0 à 15 dans la liste triée du §2.2. Elle n'est utilisée que par les types 1, 2, 11, 12, 13 et 14 (`OR/rl/env.py:216-259`). **[V]**
- **Troupes** : indice b de 0 à 4, fraction (b+1) × 0,2 ∈ {0,2 ; 0,4 ; 0,6 ; 0,8 ; 1,0} (`OR/rl/env.py:221`), bornée à [0,1 ; 1] côté serveur (`OR/rl/env_server.ts:882`). Le nombre de troupes est l'arrondi inférieur de troupes × fraction ; l'ordre est annulé s'il est < 10 (`:883-884`). **[V]**
- **Tuile** : jamais choisie par le réseau. Elle vient d'heuristiques du serveur (§5). **[V]**

## 4. Masques et décodage

### 4.1 Masque de type (17) et masques de cible (16)

Référence **[V]** (`OR/rl/env_server.ts:572-646`). Le noop est toujours permis (`OR/rl/env.py:156-157`).

| Type | Condition de la référence | Notre approximation du masque de référence |
|---|---|---|
| 1 attaque | une cible terrestre permise et troupes > 10 | identique, sur notre liste de voisins |
| 2 bateau | une cible maritime permise et troupes > 10 | identique |
| 3 retraite | au moins une attaque sortante | identique |
| 4 à 9 constructions | `canBuild` vrai sur **une tuile frontière tirée par `Math.random`** (`:574-598`) ; port seulement s'il y a une côte | or ≥ coût moteur ; port seulement si `hasCoast` (approché) **[D]** |
| 10 navire de guerre | `canBuild` et possède un port | or ≥ coût et port |
| 11/12/13 bombes | silo, or ≥ 750 000 / 5 000 000 / 10 000 000 (**seuils fixes**) et une cible maritime | identique (seuils fixes de la référence) |
| 14 déplacer un navire | au moins un navire de guerre et une cible maritime | identique |
| 15 amélioration | au moins une unité et or ≥ 50 000 (fixe) | identique |
| 16 suppression | au moins une unité et `canDeleteUnit` | `win.canDeleteUnit` de `state2` |

- **Cibles [V]** (`:610-622`) :
  - Terrestre : pseudo-voisin sauvage, ou joueur frontalier non allié.
  - Maritime : joueur non allié, si `hasCoast` ou si je possède un port. `hasCoast` vaut vrai si une des ~201 premières tuiles de `borderTiles()` touche une tuile non terrestre (`:528-544`).
  - Le serveur de politique en ligne (`OR/rl/play.py:183-193`) utilise d'autres masques : il ne vérifie pas la côte et exclut les pseudo-voisins sauvages. Ce n'est pas la version d'entraînement.
- **[D] `hasCoast` approché** : une de mes cellules `grid2` contient de l'eau, ou un candidat de construction est côtier (`shore`), ou il existe un candidat `boat`, ou je possède un port. Une cellule peut contenir un lac : risque de faux positifs.
- **Masque effectif** (choix OFSI, déclaré) = masque de référence approché **ET** « exprimable par nos candidats légaux » (§5). Le noop reste toujours permis. Le compteur `ref_allowed_ours_not` (dans `agent.diag`) mesure les types que la référence permettrait mais que nous ne pouvons pas exprimer. Effet : les actions **qui échoueraient** chez eux, faute de tuile valide, sont **retirées** du tirage chez nous au lieu d'être tentées. **[D]**

### 4.2 Décodage

Référence **[V]** (`OR/rl/train.py:98-159`) :

1. Masquage additif des logits de type (−1e8 sur les types interdits).
2. Tirage catégoriel du type.
3. Masque de cible **conditionnel au type tiré** : masque terrestre pour l'attaque ; masque maritime pour le bateau, les bombes et le déplacement de navire ; tout permis pour les autres types.
4. Tirage de la cible.
5. Tirage des troupes **sans masque**.

Évaluation chez eux : tirage stochastique (`OR/rl/play.py:84-87`).

Nous suivons le même ordre de tirage. Les masques sont exclusifs (probabilité 0), au lieu d'un −1e8 additif : différence numérique négligeable. Le générateur est NumPy `PCG64(graine)`, privé à l'agent. Trois tirages par décision, plus un pour une tuile de construction. Le mode **glouton** (`:greedy`) prend l'argmax de chaque tête ; seule la tuile de construction reste tirée (§5.4), car la référence la tire aussi.

## 5. Traduction vers nos candidats légaux

Chez la référence, l'exécuteur `executeAction` (`OR/rl/env_server.ts:872-1075`) injecte directement des exécutions du moteur (`game.addExecution`), sans passer par la validation des intents. Chez nous, chaque ordre est un triplet `(type_OFSI, pointeur, paramètre)` qui pointe vers un **candidat légal** de `state2`/`cands` et passe par `space.decode`. Si aucune correspondance n'existe, l'agent ne renvoie aucune action (« action nulle »), comptée dans `agent.diag["null_action"]`. Grâce au masque effectif (§4.1), ce cas ne devrait pas se produire ; il reste compté.

| # | Référence [V] | Notre traduction | Divergence |
|---|---|---|---|
| 5.1 attaque d'un joueur | tuile de départ = ma tuile frontière la plus proche (L1) de la tuile « du milieu » de son ensemble frontière (`:767-788, 897-907`) | `ATTACK_PLAYER` vers ce joueur (pointeur `players`), fraction (b+1) × 0,2 transmise **telle quelle** (paramètre flottant accepté par `space.decode`) | **[D]** notre moteur choisit la tuile de départ |
| 5.1 bis attaque d'un pseudo-voisin sauvage | une de **ses** tuiles frontière, tirée par `Math.random` (`:886-896`) | `ATTACK_NEUTRAL` (sans pointeur) | **[D]** on ne peut pas viser une composante précise (`ofsi/rl2/space.py`, `NO_PTR`) |
| 5.2 bateau | exige un **port** (`:921-922`) ; destination = tuile « du milieu » de l'ensemble frontière de la cible (`:924-928`) | exige un port (comme eux) ; premier candidat `boat` légal dont le propriétaire est la cible | **[D]** destination différente ; pas de candidat pour ce propriétaire = cible non exprimable (masquée) |
| 5.3 retraite | **dernière** attaque sortante, si elle ne bat pas déjà en retraite (`:933-942`) | `CANCEL_ATTACK` sur la dernière attaque de `outgoingAttacks` (si elle a l'indice < 8) | même ordre supposé (même appel moteur) **[I]** |
| 5.4 constructions 4 à 9 | (`:794-870`) mes tuiles frontière, triées par distance L1 croissante aux tuiles frontière des joueurs voisins terrestres (50 premières par joueur ; à défaut, au centre de la carte). Ville et usine : 20 % les plus éloignées. Défense et SAM : bande 20-40 %. Silo : bande 40-60 %. Tirage uniforme `Math.random` dans la bande. Port : tirage aléatoire parmi 20 tuiles testées par `canBuild`. | même règle de bandes, sur **nos ≤ 16 candidats légaux** du type. Distance à l'ennemi = L1 aux centres des cellules `grid2` « autre » au contact des miennes (à défaut, au centre de la carte). Port : tirage uniforme parmi nos candidats. Le tirage utilise la graine de l'agent. | **[D]** candidats échantillonnés sur toutes mes tuiles (`adapter/state2.mts`, `buildCandsAll`), pas seulement la frontière ; distance à l'ennemi approchée ; `Math.random` remplacé par un générateur à graine (reproductible) |
| 5.5 navire de guerre (10) | `canBuild` à la tuile du **premier port** (`:958-975`) | candidat `warship` légal le plus proche (L1) de mon premier port | **[D]** |
| 5.6 bombes 11 à 13 | premier silo ; destination = tuile « du milieu » de l'ensemble frontière de la cible (`:994-1023`) | premier candidat `nuke` légal dont le propriétaire est la cible. Nos cibles de bombe sont des **structures** ennemies à portée (`adapter/state2.mts`, `nukeCands`). | **[D]** cible = structure, pas tuile frontière ; le moteur choisit le silo |
| 5.7 déplacer un navire (14) | **un** navire (le premier) vers la tuile « du milieu » de l'ensemble frontière de la cible (`:1025-1044`) | `MOVE_WARSHIPS` (**tous** nos navires) vers le candidat `warship` le plus proche d'un point connu de la cible (candidat `boat`, sinon `nuke`) | **[D]** tous les navires ; destination limitée à nos 8 candidats près de **mes** côtes ; sans point connu, cible masquée |
| 5.8 amélioration | première unité améliorable dans l'ordre de `units()` (`:1046-1056`) | premier candidat `upgrade` légal (même ordre de `units()`) | coût abordable exigé chez nous |
| 5.9 suppression | **dernière** unité de `units()`, tous types confondus (`:1058-1068`) | dernière unité légale du domaine `myunit` | **[D]** nos masques excluent les transports, navires marchands et trains |
| noop | réussite (`:1070-1073`) | aucune action | — |

## 6. Cadence, apparition, partie

1. **Cadence [D]**. Référence : 1 action, puis 10 ticks (`OR/rl/env.py:67`, `OR/rl/train.py:757`, `OR/rl/env_server.ts:1294-1297`). La cadence de v19b n'est pas consignée dans `state.json` **[I]**. Chez nous, `eval_big.play` crée `Session(20, …)` : une décision tous les 20 ticks (`ofsi/rl2/eval_big.py:96`). L'agent émet **au plus 1 action par décision**, soit deux fois moins de décisions par unité de temps que la référence. Pour égaliser la cadence, il faudrait rendre `decide_every` paramétrable par bras dans `eval_big` : ce n'est **pas fait**, conformément à la consigne de modification minimale.
2. **Apparition [D]**. La référence n'a pas de tête d'apparition : son moteur place l'agent aléatoirement (`SpawnExecution` sans tuile, `OR/rl/env_server.ts:1168-1170`). Règle déclarée chez nous : tirage **uniforme** parmi nos candidats `spawn` légaux, avec la graine de l'agent (dans `eval_big`, `decode_seed` de la partie).
3. **Configuration de partie [D]**. Entraînement de la référence : `GameType.Singleplayer`, Easy, 2 adversaires, cartes de test (`OR/rl/env_server.ts:1107-1121` ; `W/v19b/state.json`). Nos parties : cartes officielles, nations par défaut et N bots. Dans nos conditions, la référence est hors de sa distribution d'entraînement (voir le protocole de `docs/FAISABILITE_REFERENCES_PUBLIQUES.md`).
4. **Version du moteur [D]**. Le fork de la référence date d'environ avril 2026 ; notre moteur vendorisé est `db8bf7c4`. Écarts de règles non vérifiés **[I]**.

## 7. Ce qui reste incertain (à vérifier avant tout match)

1. Le code exact de v19b (branche absente) : observation, masques et exécuteur peuvent différer de `main`.
2. La fidélité de nos approximations géométriques (§2.3, §2.4, §4.1 `hasCoast`, §5.4). Elles ne sont testées que sur des grilles synthétiques, jamais comparées à la sortie du serveur de référence, faute de pouvoir l'exécuter (`npm install` interdit).
3. L'effet de la cadence divisée par 2 et des actions retirées du tirage (§4.1) sur le comportement : **non mesuré**.
4. Le taux d'actions nulles et `ref_allowed_ours_not` en partie réelle : non mesurés (la fumée n'en fait pas le relevé).

## 8. Tests

Fichier `ofsi/ext/test_alphafront.py`. Tests unitaires sans moteur :

- formes ;
- refus de SHA et refus **avant** dépickling ;
- refus de formes (ancien format à 80 entrées) ;
- observation sur des états et grilles construits à la main ;
- tri des voisins et pseudo-voisins sauvages ;
- distance ;
- traduction de chaque famille d'actions ;
- déterminisme à graine fixée ; glouton indépendant de la graine pour les trois têtes ;
- aucune action hors masques sur 300 à 600 états aléatoires.

Une fumée de **1 partie** (Iceland, Easy, 2 bots, graine moteur `alphafront-smoke-0`, ≤ 150 décisions) est activée par `OFSI_ALPHAFRONT_SMOKE=1`. Elle vérifie seulement l'absence d'erreur technique ; son résultat de jeu n'est pas interprété.
