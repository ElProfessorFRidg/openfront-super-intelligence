# Plan : vision multi-échelles et spécialiste « envahir un continent » (2026-12-02)

Statut des affirmations : **[F]** fait (lu dans le code ou mesuré, source citée) · **[M]** mesuré ici, indicatif (petit échantillon, voir limites) · **[H]** hypothèse non testée · **[E]** estimation (non mesurée) · **[O]** objectif / critère pré-enregistré.
Aucun entraînement n'a été lancé pour ce document. Seuls calculs : un sondage en lecture seule (`ofsi/rl2/probe_vision.py`, 150 s CPU, `nice -n 19`, 1 fil) et l'agrégation des registres déjà publiés (`ofsi/rl2/naval_inventory.py`).

---

## MISSION 1 — Audit de ce que le réseau voit

### 1.1 Ce que contient l'observation (lecture du code) [F]

| Source | Contenu | Ce qui MANQUE |
|---|---|---|
| `self` (56) — `space.build_obs` | or, troupes, troupes/max, part de territoire, part de la condition de victoire, frontière/tuiles, tick, statuts, alliés, commerce, transports/quota, revenus, attaques entrantes/sortantes (sommes), nombre de chaque type d'unité propre, abordabilité ; agrégat des joueurs non listés (v3) | aucune position |
| `players` (64 × 28) — `state2.mts` | taille, troupes, rapport à mes troupes, relation, type, drapeaux d'interaction (frontière commune, peut attaquer, embargo, alliance…) | **aucune coordonnée** : le réseau ne peut pas relier un joueur à un endroit de la grille ; aucune information sur ses unités, ports, flotte, continent |
| `units` (48 × 20) | **mes** unités seulement (`me.units()`) : type, niveau, x, y, améliorable | **aucune unité adverse** : navires de guerre, transports, ports, silos, SAM ennemis invisibles, alors que l'interface humaine les montre (`state2` se présente comme « ce qu'un humain peut voir ») ; ni troupes à bord d'un transport, ni santé d'un navire |
| `atts` (16 × 6) | mes attaques sortantes / entrantes : troupes, retraite, cible joueur ou non | origine/position du front ; transports ennemis en route (invisibles jusqu'au débarquement) |
| `grid` (4 × 32 × 32) — `daemon.mts` `grid2` / `fast.mts grid2Fast` | par cellule : fraction terre, à moi, alliée, « autre propriétaire » (tous les non-alliés confondus), échantillonnage 1/2 ; rafraîchie toutes les 5 décisions (`env2._grid`, 100 ticks) | eau/côtes distinctes, relief, **continents (composantes)**, accessibilité maritime, propriétaire individuel, densité de troupes, **toute unité** (ports, flottes, structures), fronts actifs, menaces |
| banque `boat` (24 × 10) — `cands.mts boatCandidates` | tuile côtière cible légale : x, y, taille de la masse terrestre, neutre ou non, tuiles/troupes/type du propriétaire | distance / longueur de route, danger sur la route (navires ennemis), lien vers le jeton du propriétaire, port de départ |
| banque `warship` (8 × 3) — `state2.mts warshipCands` | x, y, coût ; **eau adjacente à MES côtes uniquement** | aucune destination en mer ouverte ni près d'une côte cible |

Conséquences structurelles [F] :
* **Grille et carte réelle** : `blk = ceil(max(W,H)/32)` ; les cartes larges n'utilisent qu'une partie de la grille, le reste est du remplissage nul. Mesuré sur `data/val_common_v3` (1 200 états) : lignes utilisées (médiane) World **16/32**, Europe 19/32, Asia 19/32 ; Africa 32×31, SouthAmerica 32×24. Sur World (2 130 048 tuiles, `benchmarks/bigmap_world_v0.jsonl`) une cellule couvre ≈ 63 × 63 tuiles [E : déduit de blk], donc détroits, îles et petites nations disparaissent. Médiane des cellules où j'ai du territoire : World 6, Europe 8 (sur 1 024).
* **Convolution** (`model.py`) : 3 couches (4→32→64→128, deux pas de 2) → 64 jetons 8×8 ; champ récepteur ≈ 9×9 cellules [F : arithmétique des noyaux] ; encodage de position = embedding appris par jeton (`slot_g`), sans lien avec les coordonnées x,y utilisées ailleurs (unités, candidats).
* **Actions navales** (`space.py`) : `MOVE_WARSHIPS` envoie **tous** les navires vers **un** des 8 points d'eau adjacents à mes côtes ; `BOAT` = cible parmi 24 tuiles + fraction ; la route du transport est choisie par le moteur. **L'escorte d'un transport vers une côte lointaine n'est donc pas exprimable** dans l'espace d'actions actuel (sauf si la côte cible est voisine de la mienne).

### 1.2 Ce que le réseau UTILISE : ablation d'entrée [M]

Protocole (`ofsi/rl2/probe_vision.py`) : checkpoint `runs/bc_v5_dagger3/ckpt_latest.pt` (sha256 `ac6dea83…13c5a`, OBS v3, FRACS fine), 1 200 états hors spawn tirés de `data/val_common_v3` (jeu de validation fixe, 58 épisodes du professeur de `collect_v2` (v2 par défaut ; `--teacher` absent des arguments enregistrés), ε = 0,05, Asia/SouthAmerica/World/Europe/Africa, 20/100 bots, Medium ; **jamais entraîné dessus** selon `val_common.py`). On remplace une partie de l'entrée par celle d'un AUTRE état du même lot (permutation : reste dans la distribution) ou par zéro, puis on mesure la divergence KL(original ‖ ablation) de la distribution des TYPES au premier pas et des POINTEURS (cible) par type. Résultats bruts : `benchmarks/probe_vision_val1200.json`.

| Ablation | KL types (moy.) | type argmax changé | KL pointeur BOAT (n = 897) | KL pointeur ATTACK_PLAYER (n = 1 053) | KL pointeur BUILD_Warship (n = 212) |
|---|---|---|---|---|---|
| grille → zéro | 0,053 | 6,5 % | 0,0001 | 0,0025 | 0,0000 |
| grille d'un autre état | 0,022 | 4,6 % | 0,0001 | 0,0021 | 0,0000 |
| canal terre seul permuté | 0,006 | 2,6 % | 0,0001 | 0,0004 | 0,0000 |
| canal « à moi » seul | 0,011 | 3,2 % | 0,0001 | 0,0008 | 0,0000 |
| canal allié seul | 0,0002 | 0,3 % | 0,0000 | 0,0000 | 0,0000 |
| canal « autre » seul | 0,013 | 3,0 % | 0,0001 | 0,0018 | 0,0000 |
| jetons joueurs d'un autre état | **0,990** | **35,0 %** | (non interprétable) | (non interprétable) | — |
| vecteur `self` d'un autre état | **0,718** | **21,6 %** | 0,0008 | 0,0038 | 0,0000 |

Lecture [M] : le réseau BC actuel **utilise très peu la grille** (KL ≈ 30 à 45 fois plus faible que pour `self` ou les joueurs) et **le choix de la cible d'un transport ou d'un navire de guerre ne dépend pratiquement pas de la grille**. Limites : un seul checkpoint (BC imitant un professeur qui ne regarde jamais la grille : l'imitation n'a aucune raison de s'en servir) ; états du professeur, pas du modèle ; un effet faible en moyenne peut être fort dans de rares états critiques (non mesuré par état).

### 1.3 Ce que le latent conserve : sondes linéaires [M]

Cibles **calculées à partir de la grille d'entrée** (donc présentes dans l'observation, au moins approximativement) : longueur du front (cellules à moi adjacentes à « autre »), cellules côtières à moi, nombre de composantes de mon territoire, part de la masse « autre » sur MON continent (composante terrestre de la grille contenant l'essentiel de mon territoire), nombre de continents occupés, distance au plus proche ennemi, mon centroïde, masses. Ridge, λ choisi par validation interne par épisode, R² sur 14 épisodes de test jamais vus (≈ 300 états). Référence « réseau aléatoire de même architecture » et référence « entrée sans grille ».

| Cible (log1p si queue lourde) | ctx entraîné (jeton lu par le décodeur) | jetons grille entraînés | ctx aléatoire | entrée sans grille | grille brute 8×8 |
|---|---|---|---|---|---|
| front (cellules) | 0,73 | 0,71 | 0,62 | 0,57 | 0,33 |
| côte (cellules) | 0,62 | 0,72 | 0,58 | 0,67 | 0,44 |
| composantes de mon territoire | 0,21 | 0,22 | 0,23 | 0,36 | 0,17 |
| part ennemie sur mon continent | 0,43 | 0,60 | −0,16 | 0,32 | 0,78 |
| continents occupés | 0,28 | 0,36 | 0,28 | 0,30 | 0,33 |
| distance ennemi le plus proche | 0,47 | 0,16 | 0,31 | 0,33 | 0,12 |
| centroïde x / y | 0,24 / −0,09 | 0,07 / 0,31 | 0,06 / −0,17 | −0,02 / −0,07 | 0,20 / 0,34 |
| masse à moi / « autre » | 0,89 / 0,80 | 0,94 / 0,86 | 0,81 / 0,66 | 0,80 / 0,90 | 0,52 / 0,81 |

Lecture [M], prudente : (1) les quantités de **comptage** (masses, front, côte) sont récupérables, mais presque autant depuis un réseau aléatoire ou depuis l'entrée sans grille (elles sont redondantes avec `self` : tuiles, frontière) ; (2) les relations **topologiques** (composantes, continents occupés, position de mon territoire sur la carte) ne sont pas mieux décodées du latent entraîné que des références (R² ≤ 0,36 partout) : **aucune preuve que le réseau représente les continents ou sa position** ; (3) « part ennemie sur mon continent » est mieux lue dans les jetons de grille (0,60) que dans `ctx` (0,43), qui est seul transmis au décodeur de types ; mais les jetons d'un réseau **aléatoire** donnent 0,65 : l'information vient de la convolution, pas de l'apprentissage. Limites : sondes linéaires (une représentation non linéaire peut exister), 14 épisodes de test (écarts < 0,1–0,15 non interprétables, pas d'IC calculé), cibles approchées sur une grille déjà grossière (un détroit < 1 cellule fusionne deux continents).

### 1.4 Synthèse FAITS / HYPOTHÈSES

| Question | Réponse |
|---|---|
| Continents | [F] non fournis explicitement (la grille n'a que « terre ») ; [M] non décodés linéairement mieux qu'un réseau aléatoire ; [F] la taille de la masse terrestre n'apparaît que dans les candidats `boat` et `spawn` |
| Voisins | [F] identité, force, relation, frontière commune : OUI (jetons joueurs) ; position/direction : NON |
| Ports, flottes | [F] les miens : positions via `units` ; ceux des autres : **invisibles** |
| Fronts | [F] longueur de frontière agrégée (`self`) ; localisation grossière (grille) ; **pas** l'endroit des attaques en cours |
| Menaces | [F] troupes des attaques entrantes (somme / 8 premières) ; transports ennemis en route, navires de guerre, silos : **invisibles** |
| Accessibilité maritime | [F] seulement via la légalité des candidats `boat` (moteur) ; aucune distance, route ni danger |
| Le réseau exploite-t-il la grille ? | [M] très peu (1.2) ; [H] parce que le professeur imité ne s'en sert pas et que la grille est pauvre/mal échelonnée ; à tester par l'ablation du §1.6 |

### 1.5 Vues complémentaires proposées

Principe : n'ajouter que ce qu'un joueur humain voit à l'écran ; aucune règle, seulement de l'information. Chaque vue produit des **jetons** pour le transformeur existant (comme la grille actuelle), avec un embedding d'échelle et un **encodage de position en coordonnées de carte** (x, y normalisés) partagé avec unités/candidats — pour que le réseau puisse aligner « ce candidat » et « cet endroit de la vue ».

| Vue | Résolution / emprise | Canaux | Jetons | Coût CPU adaptateur | Taille stockée / état |
|---|---|---|---|---|---|
| **V1 globale corrigée** (remplace `grid`) | 32×32 conservant le rapport d'aspect (masque « hors carte ») ; ex. World 32×16 au lieu de 32×32 dont moitié vide, ou 48×24 | 12 : terre, eau, côte, relief (magnitude), à moi, allié, neutre, autre, **masse terrestre de mon territoire** (même composante), **eau reliée à mes côtes** (composante d'eau), densité de troupes du propriétaire (troupes/tuiles), structures/flottes adverses (comptes) | 64 (conv identique, 8×8) | terrain/composantes : précalculés par carte (`landCompFast` existe) ; par décision : même passage que `grid2Fast` + unités O(nb unités) [E : ≈ 1–3 ms, à mesurer ; `grid2` mesuré 9–15 ms par décision sur World (`bigmap_world_v0.jsonl`) ; noyau natif 4,5 → 0,42 ms en micro-benchmark (journal)] | 12×32×32 = 12 288 (×3 vs aujourd'hui) ; uint8 : 12 Ko |
| **V2 régionale centrée sur moi** | 32×32 couvrant la boîte englobante de mon territoire + 50 % de marge (échelle variable, échelle passée en scalaire) | mêmes 12 canaux | 64 | un échantillonnage de 1 024 points + unités dans la boîte [E : < 1 ms] | 12 288 ; uint8 12 Ko |
| **V3 locale haute résolution** (front / côte d'invasion) | 48×48 tuiles réelles (ou 1/2), centrée sur un point d'intérêt observable : barycentre de ma plus longue frontière active, ou côte cible du candidat `boat` le plus grand | mêmes canaux + mes transports, navires adverses, cases sous tir de navire (portée 130 tuiles du moteur, **observation**, pas règle) | 36 (conv 48→12→6, à mesurer) | 2 304 points [E : < 1 ms] | 27 648 ; uint8 27 Ko |
| **V4 jetons navals** (entités, pas image) | — | jusqu'à 32 unités navales VISIBLES (navires de guerre, transports, navires marchands, ports) adverses et miennes : type, propriétaire (lien vers le jeton joueur), x, y, niveau/santé si exposée ; enrichir chaque candidat `boat` de : longueur de route par l'eau, nb de navires de guerre adverses / miens à ≤ 130 tuiles du point d'arrivée et de la route | 32 | parcours des unités O(n) ; longueur de route : une recherche de chemin par candidat (coûteuse : à mettre en cache par composante, comme `boatProbe`) [E] | 32 × 12 = 384 + 24 × 4 |

Impact sur le contrat [F pour l'existant, O pour la suite] :
* **Profil d'observation v4** (`OFSI_OBS=v4`) : nouvelles clés `grid` (C canaux, gh×gw variable + masque), `grid_reg`, `grid_loc`, `naval`/`nmask`, banque `boat` FC élargie. Ajouter `views` et `grid_channels` dans `arch` et l'assertion d'architecture de `PolicyV2.__init__` (comme `n_players`, `agg`, `spawnfeat`) ; `audit_obs_limits.py` doit lister les nouvelles vues.
* **Checkpoints** : incompatibles tels quels (1re conv 4→C, nouveaux jetons). Démarrage à chaud possible : copier toutes les couches communes ; nouveaux canaux de la 1re conv initialisés à **zéro** (sortie identique pour les anciens canaux) ; nouveaux jetons **masqués** (`src_key_padding_mask`) au départ → réseau fonctionnellement identique à v3 [à vérifier par un test bit à bit comme `test_fastinf.py`], puis démasquage et réentraînement.
* **Données** : les shards existants ne contiennent que la grille 4×32×32 → **aucune** des nouvelles vues n'est reconstructible ; nouvelle collecte obligatoire (mêmes graines pour l'appariement). Taille par état aujourd'hui ≈ 15 400 nombres fp16 ≈ 31 Ko [F : somme des formes des shards] ; avec V1+V2+V3+V4 en uint8 pour les vues ≈ 31 + 12 + 12 + 27 + 1 ≈ **83 Ko** [E].
* **Calcul réseau** : jetons 1 + 64 + 48 + 16 + 64 = 193 aujourd'hui → ≈ 193 + 64 + 36 + 32 = 325 [E] ; coût du transformeur ≈ ×1,7–2,5 (attention quadratique, couches linéaires linéaires) [E, à mesurer avec `profile_loop.py`].

### 1.6 Plan d'ablation à paramètres égaux [O]

Hypothèse principale (H1) : à paramètres et calcul égaux, des vues multi-échelles riches améliorent la force en partie complète, en particulier sur les cartes à continents séparés.

1. **Une seule collecte** avec TOUTES les vues (professeur v5 + états DAgger du meilleur modèle, cartes de développement, graines neuves) ; chaque bras **masque** les vues qu'il n'a pas → mêmes états, mêmes étiquettes.
2. Bras : **A0** grille actuelle (4 canaux) · **A1** V1 · **A2** V1+V2+V3 · **A3** V1+V2+V3+V4 · **A3-témoin** même architecture et même nombre de jetons que A3 mais vues remplacées par celles d'un autre état (capacité et calcul identiques, information détruite) · **A0+** A0 élargi (d, ff) pour égaler le nombre de paramètres de A3. Comparer A3 à A0+ (capacité) et à A3-témoin (information).
3. Même recette BC (epochs, EMA, patience), **3 graines d'entraînement** par bras, sélection du checkpoint par le même protocole (30 parties de sélection).
4. Diagnostics nécessaires (pas suffisants) : rejouer §1.2–1.3 sur chaque bras (KL de permutation par vue, sondes topologiques) — un bras qui n'utilise pas ses vues ne peut pas en tirer de gain.
5. Évaluation : parties complètes appariées (mêmes graines), décodage **échantillonné**, cartes de dev puis **confirmation sur cartes/graines réservées** (GiantWorldMap, Australia, MiddleEast, graines ≥ 30 000 000 : `PLAN_EXPERIENCES.md` §0) + configuration `public_ffa` sur au moins une grande carte. Critère pré-enregistré : victoires (McNemar exact) et part de territoire (bootstrap par partie) ; effet minimal d'intérêt fixé avant ; puissance : ≈ 137 paires pour +15 pts, ≈ 311 pour +10 pts (`PLAN_EXPERIENCES.md` §3, `ofsi/power.py`).
6. Coût [E] : collecte ×1,1–1,3 (adaptateur) ; BC ×2 par époque pour A3 ; 6 bras × 3 graines = 18 entraînements BC → à budgéter sur machine dédiée, pas sur cette machine pendant une collecte.

---

## MISSION 2 — Spécialiste « envahir un continent »

### 2.1 Inventaire naval d'aujourd'hui [F, sources : `benchmarks/*.json`, agrégation `ofsi/rl2/naval_inventory.py`]

Définition du registre (`action_ledger.py`) : « acceptée » = le nombre de transports (ou d'unités du type) a augmenté dans les 3 décisions suivantes. **Aucune mesure d'arrivée, de débarquement réussi ou de naufrage n'existe** ; « efficace » n'est défini que pour attaques et constructions.

| Fichier (agent) | Parties | Victoires | BOAT exécutés | dont acceptés | BUILD_Warship | MOVE_WARSHIPS | CANCEL_BOAT |
|---|---|---|---|---|---|---|---|
| confirm_v2_n66 (professeur v2) | 66 | 20 | 1 849 | 1 252 (68 %) | 0 | 0 | 0 |
| confirm_v5_n66 (professeur v5) | 66 | 22 | 3 951 | 1 276 (32 %) | 0 | 0 | 0 |
| confirm_bcv5_final_n66 (BC) | 66 | 2 | 1 283 | 821 (64 %) | 0 | 0 | 2 |
| long_dagger3_n30 (dagger3) | 30 | 5 | 1 166 | 513 (44 %) | 0 | 0 | 2 |
| long_ppo_d3_n30 (PPO) | 30 | 8 | 1 652 | 549 (33 %) | 0 | 0 | 0 |
| t4prof_naval (professeur v4 « naval ») | 18 | 6 | 559 | 375 (67 %) | 92 | 278 | 51 (6 acceptés) |
| t4prof_all (v4 tous modules) | 18 | 2 | 414 | 270 (65 %) | 51 | 153 | 44 (7 acceptés) |
| worldfull_dagger3_n6 (World) | 6 | 0 | 599 | 198 (33 %) | 0 | 0 | 0 |

Configurations relues : confirm_* = Europe/NorthAmerica/Asia × {20, 100} bots, Medium, 11 parties chacune ; long_*/sel_* = mêmes cartes, 5 chacune ; t4prof_* = 3 chacune ; worldfull = World {20, 100}. **Aucune** n'est en `public_ffa` 400 bots.

Faits complémentaires :
* [F] Données d'imitation : 0 `BUILD_Warship`, 0 `MOVE_WARSHIPS` sur 207 676 décisions (`coverage_teacher.json`) ; seul `t4prof_*` (professeur v4, jamais utilisé comme source de données validée) construit et déplace des navires de guerre, vers le **barycentre de ses ports** (défense), jamais en escorte.
* [F] Professeurs v2/v5 : transport seulement quand l'expansion stagne, cible = neutre ou propriétaire < 0,8× mes troupes, préférence grande masse ; aucune prise en compte de navires adverses (invisibles de toute façon).
* [F] Moteur (`WarshipExecution.ts`, `EngineConfig.ts`, commit épinglé) : un navire de guerre tire **en priorité sur les transports** à portée (portée de ciblage 130 tuiles, patrouille 100), puis sur les navires de guerre ; les **nations** construisent des navires de guerre (`NationWarshipBehavior.ts`) ; au plus 3 transports simultanés ; coût d'un navire de guerre min(1 M, (n+1)·250 k).
* [F] Le taux « rejetés ou sans effet » de BOAT varie de 6 % (deaths_bc_v3b) à 77 % (worldfull_v5) selon l'agent ; **la cause n'est pas mesurée** [H : quota de 3 transports, candidats périmés (cache 8 décisions), troupes insuffisantes après un autre ordre de la même décision (STR-020)].
* Conclusion [F] : aucun agent actuel n'utilise l'escorte ; on ne sait même pas combien de transports arrivent ou coulent.

### 2.2 Prérequis (avant tout entraînement) [O]

1. **Instrumentation du cycle de vie des transports** (adaptateur, lecture seule) : pour chaque transport propre — tick de départ, troupes, tuile cible, masse cible, longueur de route ; issue : **arrivé** (débarquement → attaque/tuiles sur la masse cible), **coulé** (unité disparue sans débarquement pendant que des obus/navires adverses étaient à portée), **annulé**, **perdu autrement** ; covariables au départ et pendant le trajet : navires de guerre adverses et propres à ≤ 130 tuiles. Étendre `action_ledger` (niveau « efficace » pour BOAT) et `eval_big` (résumé par partie). Test : rejouer une trace connue et vérifier manuellement quelques issues avec le visualiseur.
2. **Mesure de base** (sans entraînement) sur les parties de sélection existantes rejouées : taux d'arrivée / de naufrage par agent, et **fréquence des situations dangereuses** (navire adverse à portée de la route). Si les situations dangereuses sont rares dans les configurations réelles → le signal pour apprendre l'escorte est trop faible : le consigner, choisir d'autres cartes/phases de jeu, **ne pas** injecter de navires artificiels.
3. **Observation** : V4 (jetons navals + enrichissement des candidats `boat`) au minimum ; V3 utile pour la côte cible.
4. **Espace d'actions** : rendre l'escorte EXPRIMABLE sans la coder — candidats `MOVE_WARSHIPS` incluant des points d'eau près des côtes cibles des candidats `boat` et le long des routes (pas seulement près de mes côtes) ; choix d'un **sous-ensemble** de navires (pointeur vers un navire ou un groupe) au lieu de « tous ». Aucun lien automatique transport↔navire : c'est à la politique de les coordonner (ordre des actions dans une décision, délai via STOP).
5. Vérification d'audit (`audit_actions.py`) : nouveaux candidats légaux, acceptés par le moteur.

### 2.3 Scénario d'entraînement sur états authentiques [O]

* **Cartes** : cartes officielles à plusieurs masses terrestres importantes — sélection par MESURE (`landmasses()` : au moins 2 masses ≥ 10 % de la terre [O : seuil à fixer avant]) ; candidats à vérifier : World, NorthAmerica, Britannia, Japan, FourIslands, ArchipelagoSea, Hawaii, Oceania, Iceland, Caribbean (liste de noms du moteur, **non mesurée**). Partage dev / réservé avant tout regard.
* **États de départ authentiques** : parties complètes réelles (bots + nations par défaut, `overtime`, et `public_ffa` sur au moins une grande carte) jouées par les agents existants (v5, dagger3, PPO, mélange) ; quand un **déclencheur observable** est atteint — p. ex. plus de terre neutre accessible par terre sur ma masse, ≥ 1 port, or ≥ coût d'un navire — on prend un **instantané exact** du moteur (`snapshot`/`restore`, déjà utilisés et vérifiés en fidélité par `counterfactual_at.py`). Ajouter l'export disque de l'instantané avec sa provenance (carte, graine, tick, agent, sha256). **Aucune modification d'état** (pas d'or injecté, pas d'unités créées).
* **Stratification** (pour l'analyse, pas pour l'avantage) : danger naval naturel (navires adverses présents ou non), rapport de troupes avec le propriétaire cible, distance par l'eau, or.
* **Épisode** : depuis l'instantané, le spécialiste joue avec l'espace d'actions COMPLET pendant H décisions (H fixé d'après la durée mesurée des traversées [E : ordre de 100–200 décisions]) ; le reste du monde joue normalement. Initialisation : meilleur BC/DAgger + pénalité KL vers la référence (recette `ppo2.py --kl-ref`) pour ne pas désapprendre le reste.
* **Récompense** (tout mesuré par l'adaptateur sur l'état du moteur) :
  * principale : tuiles **tenues** à l'horizon sur des masses terrestres autres que ma masse d'origine, normalisées par la taille de ces masses, et seulement pour les masses ≥ seuil (évite les îlots) ;
  * partielles : façonnage **à potentiel** (Φ = part tenue des masses cibles ; Ng et al. 1999 : ne change pas la politique optimale) ; − troupes perdues en mer (transports coulés, mesurées) ;
  * garde-fous : − perte de territoire sur la masse d'origine ; mort = fin d'épisode avec la pire valeur ;
  * **rien** pour lancer un transport, construire ou déplacer un navire de guerre, ni pour une « escorte » : l'escorte doit émerger parce qu'elle augmente les transports arrivés.
* **Anti reward-hacking** [O] : compteurs surveillés à chaque itération — transports lancés puis annulés (boucles), envois vers masses minuscules, débarquements sans tuiles tenues après M décisions, part des troupes envoyées en mer, navires construits jamais déplacés, alliances/dons avec le propriétaire de la cible, territoire d'origine. Toute dérive > seuil fixé d'avance → arrêt et analyse. Inspection visuelle (visualiseur) de 5 épisodes tirés au hasard par itération.

### 2.4 Mesurer si l'escorte est APPRISE [O]

Définition opérationnelle (mesurée, pas codée dans la politique) : un transport est **escorté** si ≥ 1 de mes navires de guerre est à ≤ 130 tuiles de lui pendant ≥ 50 % de son trajet [seuils à fixer avant]. **Danger** : ≥ 1 navire de guerre adverse à ≤ 130 tuiles de la route au départ ou pendant le trajet.

1. **Utilité causale de l'escorte dans le moteur** (contrôle préalable, mesure seulement) : depuis les mêmes instantanés dangereux, deux branches scriptées — transport seul vs transport précédé de navires déplacés sur la route — ; taux d'arrivée avec/sans (McNemar apparié). Si l'escorte n'aide pas, on ne doit pas s'attendre à ce qu'elle soit apprise (et on le consigne).
2. **Comportement conditionnel** de la politique au fil de l'entraînement : P(escorte | danger) − P(escorte | pas de danger) ; P(lancer sans escorte | danger) ; P(attendre/renoncer | danger sans navire disponible). Une escorte apprise est **contingente** au danger ; une hausse uniforme (navires partout) est du « spam » et ne compte pas.
3. **Résultat** : taux d'arrivée et de naufrage par strate (danger × escorte), appariement sur distance/troupes/carte ou régression logistique avec interaction escorte × danger ; IC de Wilson par cellule, bootstrap par partie.
4. Références au même protocole : dagger3, v5, v4 « naval », politique aléatoire sur les actions navales.

### 2.5 Critères d'échec / d'arrêt [O]

* Instrumentation incapable de distinguer arrivé / coulé avec ≥ 95 % d'accord sur un échantillon vérifié à la main → pas d'entraînement.
* Situations dangereuses < 5 % des transports dans les états authentiques → scénario sans signal (changer de cartes/phase, pas d'état fabriqué).
* Après le budget B fixé d'avance [E : ≈ 200 k décisions ≈ 4 h à ≈ 13 décisions/s mesurées pour PPO sur 4 environnements (journal)], aucune hausse de P(escorte | danger) − P(escorte | pas de danger) avec IC excluant 0 → arrêt, analyse.
* Régression sur parties complètes appariées (survie, territoire) au-delà de la marge fixée → arrêt.
* KL vers la référence au-delà du seuil, effondrement de l'entropie, ou un détecteur anti-hacking déclenché → arrêt.

### 2.6 Validation sur parties complètes [O]

* Intégration : (a) bascule spécialiste au déclencheur observable via le mécanisme `switch:` d'`eval_big` (déjà utilisé) ; (b) puis distillation dans le généraliste (DAgger sur les états d'invasion), seule forme finale acceptable.
* Comparaisons appariées (mêmes graines), décodage échantillonné : généraliste seul vs généraliste + spécialiste vs distillé ; cartes à continents de dev puis **réservées** ; au moins une configuration `public_ffa`.
* Métriques : victoires, part de territoire, tuiles tenues hors masse d'origine, transports arrivés/coulés, taux d'escorte sous danger, survie. Puissance : voir §1.6 point 5 ; aucune capacité déclarée « maîtrisée » sans le niveau (d) de la règle d'intégrité §6.

### 2.7 Ordre d'exécution proposé

1. Instrumentation transports + mesure de base (2.2-1/2) — **sans entraînement**, peu de calcul.
2. V4 (jetons navals) + candidats d'escorte (2.2-3/4) + audit d'actions.
3. Contrôle causal de l'escorte dans le moteur (2.4-1).
4. Collecte multi-vues commune → ablation §1.6 (indépendante de l'invasion, partage la collecte).
5. Spécialiste d'invasion (2.3) puis validation (2.6).

---

## ÉTAT D'AVANCEMENT (2026-12-02, chantier « profil v4 + suivi naval », sans entraînement ni collecte)

### Fait [F] (code + tests ; détails et coûts : `docs/OBS_LIMITS.md` § Profil v4)
* **Suivi des transports (§2.2-1)**, lecture seule, `adapter/views4.mts boatTrack` + commande `boat_track` ; activé par `OFSI_NAVAL_TRACK=1` (défaut en v4). Par transport propre : départ (tick, position, cible, troupes, navires de guerre adverses/propres à ≤ 130 tuiles du départ et de la cible), issue `arrive` / `coule` (`wasDestroyedByEnemy`, destructeur) / `annule` (retraite vue) / `capture` / `autre`, et compteurs du moteur (`stats.boats.trans`) pour mesurer les transports non vus. Journalisé de façon ADDITIVE : clé `naval_transports` par partie dans `eval_big` (+ `transports` dans les lignes de `--trace-decisions`) ; `python ofsi/rl2/obs_v4.py naval <fichier>` agrège. Vérifié sur Iceland (professeur v5, 150 décisions) : 3 arrivés et 2 annulés (annulation forcée par le test), cohérents avec le compteur moteur (5 « arrivés ou retours ») ; **issue « coulé » non exercée** (aucun navire adverse dans ces parties).
* **Profil v4 opt-in** (`OFSI_OBS=v4`) : V1 (grille v3 exacte + 19 canaux sur le même réseau de cellules, masque `onmap`, coordonnées de carte), V2 régionale 32×32, V3 locale 64×64 tuiles (front visible le plus dense, sinon 1er candidat `boat`), V4 jetons navals (32, amis ET ennemis, propriétaire lié au jeton joueur) + 6 colonnes `boat` (distance départ→cible, navires de guerre à portée de la cible et du segment). Seulement ce qu'un humain voit (pas de troupes embarquées adverses, pas de santé, pas de routes adverses).
* **Contrat de checkpoint** : champs `arch` v4 vérifiés à la construction (refus v3→v4 et v4→v3, refus d'un contrat modifié) ; `ofsi/rl2/obs_v4.py warm` démarre un v4 depuis un v3 : poids neufs de la 1re conv et des colonnes `boat` à zéro, jetons V2/V3/naval **fermés** (`v4_gate`) → logits identiques au bit (testé). Ouverture : `model.set_views(reg=True, loc=True, naval=True)` (ou `--open` du démarrage) ; la sortie change alors (attendu, à réentraîner).
* **Non-régression** : diff_engine `--snaphash` identique (adaptateur, Iceland:20, 80 décisions) ; parties v3 code de référence vs code courant identiques au bit (observations + sorties, 120 décisions) ; snapshot complet du moteur identique v3 vs v4 à chaque décision ; `audit_obs_limits.py` en v3 inchangé à l'octet.
* Tests : `OFSI_FRACS=fine python ofsi/rl2/test_obs_v4.py [--bench 60]` (identité, gardes, contenu des vues, suivi, micro-banc) et `OFSI_OBS=v4 python ofsi/rl2/test_obs_v4.py naval --map Iceland --seed difIcel --n 150 --cancel 2`.

### Reste à faire [O]
1. **Mesure de base naval** (§2.2-2) : rejouer/relancer des parties de sélection avec `OFSI_NAVAL_TRACK=1` (aucun effet sur le jeu, vérifié) → taux arrivé/coulé/annulé par agent, fréquence des départs « dangereux » ; vérifier à la main quelques « coulé » au visualiseur (critère §2.5 : accord ≥ 95 %).
2. Collecte multi-vues commune puis ablation §1.6 (les shards actuels n'ont pas les vues v4).
3. Vraie longueur de route (pathfinding mis en cache par composante) si la distance euclidienne s'avère insuffisante ; trames des unités alliées.
4. ~~Escorte : espace d'actions~~ (fait le 2026-12-03, voir ci-dessous), puis contrôle causal §2.4-1.

### Proposition d'espace d'actions pour l'escorte (design du 2026-12-02 ; IMPLÉMENTÉE le 2026-12-03 avec les écarts listés dans la section suivante)
* Nouveau domaine de candidats `warship_dst` (≈ 16) : point d'eau le plus proche de la côte cible de chacun des k premiers candidats `boat`, points d'eau au milieu du segment départ→cible (même composante d'eau), en plus des 8 points actuels près de mes côtes ; légalité = celle du moteur (`move_warship` vers une eau de la composante du navire).
* Nouveau type `MOVE_WARSHIPS_N` dans la hiérarchie existante type → pointeur → paramètre : pointeur = destination `warship_dst`, paramètre = nombre de navires (1, 2, 4, tous) pris parmi les PLUS PROCHES de la destination (sélection déterministe, observable). Pas de nouveau mécanisme de décodeur ; `MOVE_WARSHIPS` actuel conservé pour la compatibilité des checkpoints (nouveau type = nouvelle sortie de `type_head` → démarrage à chaud comme pour v4 : logit initial masqué).
* Aucun couplage automatique transport↔escorte : la politique ordonne déplacement puis transport (même décision ou décisions suivantes). Vérification : `audit_actions.py` (légal, accepté par le moteur, unités effectivement déplacées).

---

## ÉTAT D'AVANCEMENT (2026-12-03, chantier « escorte exprimable + issue coulé exercée », code + tests, SANS entraînement ni collecte)

### Fait [F]
* **Escorte EXPRIMABLE, aucune règle de comportement** — profil `OFSI_OBS=v4` + **`OFSI_ESCORT=1`** seulement (refus explicite de `OFSI_ESCORT=1` sans v4 ; v2/v3 et v4 sans escorte inchangés, voir non-régression).
  * Type **`MOVE_WARSHIPS_N`** ajouté EN FIN de `space.TYPES` (indice 32 ; les 32 indices existants inchangés) et domaine de candidats **`warship_dst`** (16) ajouté EN FIN de la banque (offsets existants inchangés ; NB 352 → 368).
  * Candidats (`adapter/escort.mts warshipDst`, commande NOUVELLE `warship_dst`, lecture seule, recalculés à chaque décision dès que j'ai ≥ 1 navire de guerre) : par ordre de priorité, (3) position et (4) côte cible de chacun de MES transports actifs (au plus 3), puis pour les `ESC_KBOAT = 6` premiers candidats `boat` VUS par la politique : (0) eau la plus proche de la côte cible (rayon ≤ 8) et (1) eau la plus proche du milieu du segment départ (`src` choisi par le moteur) → cible (rayon ≤ 16), puis (2) jusqu'à 4 points près de mes côtes ; dédoublonnés, 16 au plus. Caractéristiques (13 colonnes) : position, nature one-hot, rang du candidat d'origine, nombre de navires déplaçables, distance du plus proche, navires de guerre adverses et propres à portée de la destination (positions VISIBLES, vue v4).
  * **Légalité exacte = celle du moteur** (`MoveWarshipExecution.init`) : chaque destination porte la liste des navires que le moteur accepterait de déplacer (`hasWaterComponent(navire, composante(destination))`), triée par distance puis id ; masque = liste non vide.
  * Décodage (`space.decode`) : intent officiel `move_warship` ; paramètre = part f = `FRACS[param]` de cette liste, N = min(k, max(1, ⌈f·k⌉)) navires **les plus proches** (sélection déterministe et observable). **Écart avec le design** : pas d'ensemble {1, 2, 4, tous} mais la grille de fractions existante (aucun nouveau mécanisme de décodeur, la tête de paramètre n'a pas de masque) ; en profil `fine`, 19 des 24 niveaux donnent N = 1 pour une flotte ≤ 5 (biais du prior à connaître avant apprentissage).
  * `MOVE_WARSHIPS` (tous les navires) conservé. Aucun lien automatique transport↔escorte.
  * Journalisation : `action_ledger` (acceptée = positions des navires changées, même critère FAIBLE que `MOVE_WARSHIPS` : dans une 1re version de la partie de test où le pilote aléatoire combinait parfois `MOVE_WARSHIPS` et `MOVE_WARSHIPS_N` dans la même décision, il a compté 46/46 « acceptées » alors que 17 seulement avaient la patrouille demandée à la fin du pas, voir reste à faire 3 et 4), trace `--trace-decisions` d'`eval_big` (domaine `warship_dst`, fraction, intent) ; `profile_identity` enregistre déjà `OFSI_ESCORT` (toutes les variables `OFSI_*`).
* **Contrat de checkpoint escorte** : champ `arch.escort` (type, domaine, tailles) vérifié à la construction ; refus : v3 et v4 sans escorte dans un processus escorte (message → `obs_v4.py warm`), escorte dans un processus v4 sans escorte ou v3 ; `arch_from_state` reconnaît l'escorte (sortie de `type_head` de 33). **Démarrage à chaud** `OFSI_OBS=v4 OFSI_ESCORT=1 python ofsi/rl2/obs_v4.py warm --src <v3 ou v4 sans escorte> --out … [--esc-bias -1e4]` : poids copiés, lignes ajoutées (`type_emb`, `type_head`, `dom_emb`) neuves, ligne du nouveau type dans `type_head` à poids nuls et biais −1e4 (type FERMÉ : exp(−1e4) = 0 en float32) ; `--esc-bias 0` l'ouvre (sortie changée, à réentraîner).
* **Issue « coulé » EXERCÉE** — Scenario Forge, famille **`naval_instrumentation`** (`ofsi/rl2/neural_lab/forge_naval.py`, spec `scenarios/naval_escorte_v1.json`) : FourIslands compacte, 2 joueurs pilotés, 0 bot, nations désactivées, overrides officiels de TEST `infiniteGold` + `instantBuild` (comme `audit_actions.py`, interdits pour entraînement/évaluation). Slot 1 = adversaire piloté par le harnais ; slot 0 = **pilote d'instrumentation scripté DÉCLARÉ** (le validateur l'interdit hors `purpose = test_instrumentation` : aucune conclusion sur une politique). Toutes les actions des deux slots sont choisies dans les MASQUES puis décodées par `space.decode` (0 hors masque, 0 échec de décodage). Bifurcation par snapshot exact (empreinte vérifiée après restore) ; 5 bras appariés, 3 graines (`nav-esc-v1-000..002`) :

| Bras (3 graines) | Issues du suivi | Destructeur | Compteur moteur |
|---|---|---|---|
| `seul` (transport vers la côte gardée) | coulé ×3 | l'adversaire ×3 | perdus = 1 ×3 |
| `sans_danger` (transport vers une 3e île, loin du navire adverse) | arrivé ×3 | — | arrivés = 1 ×3 |
| `escorte` (3 navires, `MOVE_WARSHIPS_N` toute la flotte vers la côte cible, 6 décisions, transport) | arrivé ×2, coulé ×1 | l'adversaire (1) | cohérent |
| `embuscade` (adversaire poste sa flotte par `MOVE_WARSHIPS_N` près de ma côte de départ, 25 décisions) | coulé ×2, **non vu ×1** | l'adversaire ×2 | perdus = 1 ×3 |
| `interception` (idem, 10 décisions : navire adverse encore en route) | coulé ×3 | l'adversaire ×3 | perdus = 1 ×3 |

  Ce sont des TESTS scriptés (pilote déclaré, 3 graines, overrides) : **aucune** statistique d'utilité de l'escorte n'en découle (contrôle causal §2.4-1 toujours à faire sur états authentiques).
* **Cas où le suivi se trompe (consignés)** : (a) **transport coulé avant la 1re observation** (< 1 décision = 20 ticks en mer : `embuscade`, graine 002) → jamais vu, aucune issue, seulement `non_vus_estimes` = 1 ; (b) **danger en route non mesuré** : les covariables `hostile_ws_depart/cible` ne regardent que le point de départ et la cible au départ → les 3 transports coulés par `interception` ont 0/0 et `naval_summary` les range dans `issues_sans_danger` (une 1re version du bras `sans_danger` où l'adversaire « éloignait » son navire a aussi été coulée : ses 8 points de patrouille restent à portée de la route) ; (c) après `restore`, le suivi de l'adaptateur repart à zéro (lié à l'objet partie) : bifurquer AVANT tout transport ; (d) aucune erreur de classification arrivé/coulé observée dans ces 15 bras (cohérence avec les compteurs du moteur vérifiée), ce qui ne remplace pas le critère §2.5 (accord ≥ 95 % vérifié à la main sur parties réelles).
* **Non-régression / identité** (`ofsi/rl2/test_escort.py ident`, Britannia 20 bots, graine `escident1`, 80 décisions, mêmes actions dans les 5 voies) : code + adaptateur de RÉFÉRENCE (f4df795, `OFSI_DAEMON=osi_ref/daemon.mts`) vs code courant, en v3 et en v4 sans escorte : observations ET masques identiques au bit (hash de tous les tableaux), intents décodés identiques, sorties du réseau identiques au bit ; voie v4+escorte : toutes les entrées v4 (parties existantes de la banque et des masques) identiques à la voie v4, sorties du checkpoint escorte (démarré à chaud puis rechargé) identiques au bit sur les anciens types, probabilité du type ajouté = 0 ; empreinte du snapshot COMPLET du moteur identique dans les 5 voies à chaque décision (13/13 PASS). NB : le réseau v3 ne construit pas de navires de guerre, donc 0/80 décisions de cette voie avaient des destinations d'escorte : l'exercice de l'escorte est fait par les tests `game` et `naval`. Partie de test `game` (FourIslands compacte, 10 bots, overrides de test, pilote aléatoire LÉGAL à biais naval, 70 décisions) : 0 échec de décodage sur 190 actions, masque d'escorte contre-vérifié sur l'état du moteur à chaque décision (67 décisions où le type était légal), **28/28 `MOVE_WARSHIPS_N` acceptés exactement** (tuile de patrouille des N navires choisis = destination, autres inchangés ; N observés de 1 à 52), registre et trace OK.
* Tests : `OFSI_FRACS=fine nice -n 19 python ofsi/rl2/test_escort.py [ckpt|game|naval|ident|all]` (détail dans l'en-tête du fichier).

### Compatibilité des checkpoints
* v2/v3/v4 sans escorte : rien ne change (mêmes `TYPES`, `DOM`, tailles ; les nouveaux chemins sont tous derrière `S.ESCORT`).
* v4 + escorte = **nouvelle architecture vérifiée** (`arch.escort`) : jamais chargée ailleurs, et inversement.
* Démarrage à chaud v3 → v4+escorte et v4 → v4+escorte (type fermé) : décodage glouton **identique au bit** (actions, logp, entropie, valeur, logits ; probabilité du type ajouté exactement 0) MÊME quand `MOVE_WARSHIPS_N` est légal (64 états de validation, destinations aléatoires) ; évaluation forcée (teacher forcing, avec et sans gradient = chemin BC/PPO) des actions échantillonnées par la référence **identique au bit**. **Échantillonnage libre NON identique tirage à tirage** : `torch.multinomial` consomme un tirage par catégorie, les catégories ajoutées (1 type, 16 destinations) décalent le flux RNG (vérifié) ; les distributions, elles, sont identiques. Seul cas d'écart du décodage glouton : un état où STOP est interdit et tous les autres types masqués (phase d'apparition) ; impossible en jeu (aucun candidat d'escorte pendant l'apparition), exclu du test et documenté.

### Reste à faire [O] (escorte)
1. Contrôle causal §2.4-1 sur **états authentiques** (pas d'overrides) : bras appariés transport seul / transport précédé de `MOVE_WARSHIPS_N`.
2. Covariable de danger **le long de la route** dans `boatTrack` (segment départ→cible, comme les colonnes `boat` v4) et à chaque observation, pas seulement au départ ; issue des transports non vus (compteurs moteur par partie seulement).
3. `action_ledger` : critère d'acceptation exact des déplacements (tuile de patrouille, commande `warships_info`) au lieu du changement de position.
4. `MOVE_WARSHIPS` et `MOVE_WARSHIPS_N` dans la même décision : le dernier ordre écrase le premier pour les navires communs (sémantique du moteur) ; à signaler au moment de l'apprentissage (ou masque mutuel, à décider avant entraînement).
5. Destinations dérivées des seuls 6 premiers candidats `boat`, qui tournent (cache 8 décisions, décalage dépendant du tick) : dans les 3 graines (`destination.meme_candidat` = faux), la destination choisie avant le transport n'était pas dérivée de la tuile alors visée (le pilote a pris la destination légale la plus proche, à ≈ 50–70 tuiles de la cible, sous la portée de 130), et la tuile cible du transport a elle-même changé pendant l'attente ; mesurer si cela gêne avant d'élargir le domaine.
6. Collecte en profil escorte (les shards v3/v4 ont NT = 32 ; `pack/unpack` gère 33 × 368, testé sur un état).

---

## Reproduire le sondage

```
OFSI_OBS=v3 OFSI_FRACS=fine nice -n 19 .venv/bin/python ofsi/rl2/probe_vision.py <racine> runs/bc_v5_dagger3/ckpt_latest.pt "data/val_common_v3/shard_*.npz" data/val_common_v3/meta_901.json benchmarks/probe_vision_val1200.json 1200
python ofsi/rl2/naval_inventory.py <racine>
```
Graines fixes (échantillon `default_rng(0)`, partition test `default_rng(1)`, validation interne `default_rng(2)`, réseau aléatoire `torch.manual_seed(0)`). `data/` et `runs/` du dépôt principal lus seulement.
