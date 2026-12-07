# J2.0 — Audit de l'observation existante et plan de migration (STR-091 / STR-092)

Date : 2026-12-07. Sous-agent Opus, worktree isolé, branche `worktree-agent-aadc08c325b4640be` (base `perception-v5-programme@9e4d84a`), **non poussée**.
Matrice machine : `reports/j2/j2_0_matrice.json`. Code livré (opt-in) : `ofsi/rl2/obs_registry.py`, `ofsi/rl2/schemas/obs_manifest.schema.json`, `ofsi/rl2/test_obs_registry.py`.
Étiquettes : **VÉRIFIÉ** (code lu à la ligne citée, ou commande relancée ici) · **MESURÉ** (exécuté ici, fichier cité) · **RAPPORTÉ** (document du dépôt, non refait) · **ESTIMÉ** (planification).
Sources relues : STR-091 et STR-092 (`origin/review/strategy-notes:docs/STRATEGY_NOTES.md`, lignes 1301–1577 ; la branche locale `review/strategy-notes` est périmée, elle s'arrête au 1er décembre), `docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md`, `PLAN_VISION_ET_INVASION.md`, `OBS_LIMITS.md`, `PROOF_MATRIX.md`, `JOURNAL.md` (fin, `main-vl3jm6`), `TRIAGE_STR_2026-12-07.md` (`main-vl3jm6`), branches `perception-v5-programme`, `worktree-agent-a7c835fc23cdab4fe` (correctifs) et `worktree-agent-afbfa82e76a0f17a2` (pilote sv5 de l'autre sous-agent), moteur `vendor/openfront-engine` en lecture seule.
Contraintes respectées : rien écrit hors du worktree, aucun moteur lancé, aucune partie, aucune graine, aucun entraînement ; calculs légers sous `nice -n 19`.

---

## 0. Résumé (les écarts entre STR-091 et le code)

1. **« 19 canaux v4, 23 au total » est exact pour la seule grille monde v4 (`grid` = 4 + 19 = 23 × 32 × 32), mais ces 19 canaux ne sont pas ceux que STR-091 §3.1 propose.** Les 19 canaux v4 réels comptent 1 masque (`onmap`), 7 comptes d'unités et 3 coordonnées ; il reste 8 canaux géographiques (VÉRIFIÉ `adapter/views4.mts:12-13`, `ofsi/rl2/space.py:72-74`). Sur les 19 canaux proposés (indices 4–22), **10 sont absents, 5 équivalents (définition ou dénominateur différents) et 4 partiels**, et aucun n'est identique (§2). Les indices 4–22 de STR-091 **entrent en collision** avec les indices 4–22 du v4 réel : il faut un nouveau nom de profil, jamais « v4 ».
2. **« 64 tuiles locales » ne désigne pas 64 tuiles candidates.** C'est la vue locale v4 (V3) : un carré de 64 × 64 tuiles, échantillonné en 32 × 32 cellules × 19 canaux, réduit à 16 jetons par `conv_loc` (VÉRIFIÉ `views4.mts:93-94`, `model.py:91`, JOURNAL l. 1201). Les seuls K = 64 candidats existants sont ceux de l'apparition (domaine `spawn`, `space.py:51`).
3. **Les checkpoints actuels (it2b, it3, u782) lisent tous le profil v3** : `arch` = {n_players 64, agg True, n_fracs 24, spawnfeat share}, sans champ `obs`, `conv.0` de forme [32, 4, 3, 3], sans module v4 ni sv5 (MESURÉ à la lecture des `.pt`, SHA 611f4274 / c36498f1 / 52ebc4e4). v5 est un professeur à règles, sans réseau. **Aucun réseau ne lit v4 ni sv5.**
4. **La tête d'apparition voit au tick 1 une fonction fixe de (x/W, y/H, part de masse) par candidat** : self presque nul, aucun joueur, grille nulle (`env2.py:47,130`), aucune vue v4 (`views4.mts:74`), `ctx` qui ne dépend que du tick (§1.7).
5. **Le moteur permet cloner et restaurer de façon déterministe** (API officielle `snapshot`/`createGameRunnerFromSnapshot`), mais seulement sur le même build. 5,6 % des snapshots ne sont pas restaurables, et l'état Python doit être sauvegardé avec eux (§3.1).
6. **Adjacence légale : 4-voisinage** pour la frontière, l'attaque et l'expansion. Le moteur utilise en revanche le **8-voisinage** pour détecter les amas (annexion d'enclaves) (§3.4). G02 doit tester les deux.
7. **Coût** : un BFS plein écran (celui de sv5) coûte 83 à 271 ms (MESURÉ, `cout_sv5.json`). Le budget G0 du chip est ≈ 12 ms par décision (ESTIMÉ) : un chip naïf à chaque décision coûterait 7 à 22 fois trop. J2.1 doit donc calculer sur grille grossière, en incrémental ou à fréquence réduite (§3.3).
8. **Artefact de sous-échantillonnage v4** : les vues V1 et V2 lisent au plus 4 × 4 points par cellule. Sur NorthAmerica, une cellule V1 fait 88 × 88 tuiles, soit 16 points pour 7 744 tuiles (0,2 %) (VÉRIFIÉ `views4.mts:33,38-57,87`). Les petites nations et les passages étroits peuvent disparaître, ce qui contredit l'objectif « pas d'artefacts de majorité » de STR-091 §3. La grille v3 lit une tuile sur 4 ; la trame sv5 compte exactement.
9. **Livré ici (opt-in, défaut inchangé)** : registre versionné et haché des entrées réelles (v2, v3, v4, escorte, sv5), JSON Schema du manifeste d'observation, validation croisée TS ↔ Python et tenseurs ↔ buffers, contrôle `arch` des checkpoints. `test_obs_registry.py` : **257/257 PASS** sur 5 profils (MESURÉ).

---

## 1. Inventaire exact de l'observation existante

### 1.1 V3 — grille 4 × 32 × 32 (`grid`, profil par défaut des checkpoints)
- Calcul : `adapter/daemon.mts:152-167` (référence) et `adapter/fast.mts:127-155` (voie rapide, même sortie). `blk = ceil(max(W,H)/32)`, cellules `gw = ceil(W/blk)`, `gh = ceil(H/blk)`, coin haut-gauche, remplissage nul au-delà (`env2.py:97-98`).
- Ordre des canaux : **0 land, 1 mine, 2 ally, 3 other**. Chaque valeur est une fraction des **points échantillonnés** (un sur deux en x et en y, eau comprise au dénominateur), arrondie à 0,01 (`daemon.mts:157,165`). « other » = tout propriétaire non allié (bots compris).
- Rafraîchissement tous les 5 pas (`env2.py:95-96`). Grille **nulle en phase d'apparition** (`env2.py:47,130`, correctif STR-046).
- Réseau : `conv` 4 → 32 → 64 → d, sortie 8 × 8 = **64 jetons** + `slot_g` (`model.py:65-66,112`).

### 1.2 v4 (OPT-IN `OFSI_OBS=v4`) — liste effective
- `grid` élargie [23, 32, 32] = 4 canaux v3 + `V4_CH` sur le **même réseau de cellules** (`space.py:211`). Les canaux v4 sont rafraîchis à chaque pas et les canaux v3 tous les 5 pas : deux âges coexistent dans un même tenseur.
- `grid_reg` [19, 32, 32] : V2 régionale, carré centré sur la boîte de **ma frontière** + 50 %, côté ≥ 64 tuiles (`views4.mts:90-91`). Une seule vue.
- `grid_loc` [19, 32, 32] : V3 locale, 64 × 64 tuiles (2 tuiles par cellule), centrée par `local_center` (`env2.py:28-36` : front v3 le plus dense, sinon côte du 1er candidat `boat`, sinon centre). Une seule vue.
- `naval` [32, 16] + `nmask` (`space.py:213-219`) ; colonnes `boat` 10–15 enrichies (`space.py:196-204,220-222`).
- `V4_CH` (`views4.mts:12-13`, = `space.py:72-73`, comparé à chaque appel `env2.py:18`). Indices dans `grid` = 4 + i :

| grid | canal | calcul (`views4.mts`) |
|---|---|---|
| 4 | onmap | points dans la carte / ns² (**masque dans C**) |
| 5 | land | terre / ns² |
| 6 | shore | côte / ns² |
| 7 | mine | à moi / ns² |
| 8 | ally | alliés / ns² |
| 9 | hostile | non-moi non-allié (toute relation) / ns² |
| 10 | neutral | terre sans propriétaire / ns² |
| 11 | my_landmass | terre d'une masse où j'ai une tuile de **frontière** |
| 12 | my_water | eau d'une composante touchant mes côtes (`getWaterComponent`) |
| 13–19 | my_struct, hostile_struct, my_port, hostile_port, my_ships (guerre + transports), hostile_warship, hostile_transport | comptes `min(1, log1p(n)/log 9)` (`:60-63`), unités des alliés ignorées |
| 20–22 | map_x, map_y, scale | centre de cellule x/W, y/H ; taille de cellule / max(W,H) (`:55`) |

- Échantillonnage : `ns = min(4, ceil(cell))` points par axe (`views4.mts:33`). Quantification uint8 / 255 (`:65-68`, `env2.py:21-23`).
- En phase d'apparition : `alive:false` (`views4.mts:74`) ; vues et jetons navals **nuls** (`space.py:209-212`).
- Origines (x0, y0, cell) des vues V2/V3 décodées (`env2.py:24`) mais **non transmises au réseau** : seuls `map_x`/`map_y`/`scale` portent la position.
- Réseau : modules ajoutés, `v4_gate` par vue (`model.py:85-94,115-126`).

### 1.3 sv5 (OPT-IN `OFSI_SPAWNVIEW=v5`, apparition seulement)
- `adapter/spawnview.mts` (version `sv5.1`, `:15`), `ofsi/rl2/spawn_view.py`, crochet `env2.py:59-65,133-134`.
- Fenêtres carrées de demi-côté `R_WIN = 25, 50, 100, 200, 400` (`:16`). Profondeurs de chemin `G_DEPTH = 25, 50, 100, 200` (`:17`). BFS **4-voisinage** sur la terre praticable (`:59-68`), sans coût de relief. Distance à la côte plafonnée à 128 (`:18`), distance au territoire visible plafonnée à 400 (`:19`).
- `sv5_cand` [64, 72] (`FEATS`, `spawn_view.py:41-47`) : statique (relief, côte, masse, terre par fenêtre, connectivité maritime) ; territoires visibles par type × fenêtre ; joueurs visibles par fenêtre ; plus proche par type ; distance terrestre `geo_d` ; aire neutre accessible `acc_g*` et non disputée `unc_g*` ; quadrants E/N/O/S ; parts **inconnues** par type.
- `sv5_map` [12, 32, 32] (`RCH`, `:21`) : comptes **exacts** par cellule (`:181-190`). `sv5_glob` [14] (`spawn_view.py:48,90-94`). Canal `prior` opt-in séparé (`:191-195`).

### 1.4 Les « 64 tuiles locales »
Voir §0.2 : c'est la vue V3 de 64 × 64 tuiles. Il n'existe **aucune liste de tuiles locales** [L, 64, F_tile] au sens de STR-091 §5.2. Les domaines de tuiles de construction comptent 16 candidats chacun (`space.py:51`, caractéristiques `:132`).

### 1.5 Contexte, masques, STOP
- `self` [56] = 21 scalaires + 13 comptes d'unités + 10 drapeaux d'abordabilité, complétés jusqu'à 48 puis 8 scalaires d'agrégat (`space.py:103-110`, `S_DIM` `:61`).
- `ctx` du décodeur = sortie du jeton 0 (self) du transformer (`model.py:132`). La requête du type est `q_in(ctx + prev)` (`:156`) ; `prev` ne contient que les embeddings de type (`:151,192`). Le pointeur est un produit scalaire q·k sur la banque, sans attention candidat ↔ région (`:171-172`).
- `type_mask` [32] et `ptr_mask` [32, 352] sont exacts, issus des drapeaux du moteur (`space.py:149-182`). Masque de paramètre par type (`param_valid_table`, `space.py:35-39`, `model.py:81,183`). STOP est toujours autorisé hors apparition (`space.py:158`). Pendant l'apparition, seul SPAWN est autorisé et STOP est masqué (`:154-155`), puis STOP est forcé si aucun type n'est valide (`MASKSTOP`, `model.py:159`).
- Masques exacts ATTACK_NEUTRAL et DELETE_UNIT : opt-in `OFSI_MASKFIX` (branche `a7c835`, `space.py` + `state2.mts neutralFront`). Le masque BOAT est une heuristique (troupes > 5 000, boats < boatsMax, `space.py:164`), pas le prédicat moteur.

### 1.6 Tables de nations et de candidats
- `players` [64, 28] + `pmask` (`space.py:84-91,111-112`) : log tuiles, log troupes, ratio de troupes, tuiles/max, relation one-hot, type one-hot, 16 drapeaux de légalité. **Aucune position, aucune identité** : le slot est le rang de pertinence (`state2.mts`, tri frontière > attaque > allié > demande > nation > taille).
- `atts` [16, 6] : attaquant **anonyme** (`space.py:120`) alors que `state2.mts` fournit `from`.
- `bank` [352, 24] + `bmask` : 15 domaines à offsets fixes (`space.py:51-58`), embeddings par domaine (`model.py:75-77,134-137`).

### 1.7 Ce que voit la tête de spawn au tick 1
La décision a lieu au tick 1 (`env2.py:65`), quand **aucun joueur n'est visible** (MESURÉ, programme §4.1). Les 64 candidats sont tirés parmi `spawn_candidates(stride 10, min_tiles 40)` avec `random.Random(seed)`, puis triés (`env2.py:54-57`). Chaque ligne de banque vaut (x/W, y/H, part de masse) (`space.py:144`, SPAWNFEAT=share). `self` est presque nul : tick/40000, drapeau `spawnPhase`, le reste à 0 (`env2.py:116-121`). Pas de joueur, pas d'unité, grille nulle, pas de v4. Le `ctx` ne dépend donc que du tick, et le pointeur SPAWN est une fonction fixe des trois caractéristiques du candidat. C'est cohérent avec l'entropie 0,9995 mesurée sur it3 (RAPPORTÉ, E1/E3).

---

## 2. Correspondance avec STR-091 (détail : `j2_0_matrice.json`)

### 2.1 Les 23 canaux de §3.1
| idx | canal STR-091 | statut | existant | conflit de définition |
|---|---|---|---|---|
| 0–3 | v3 inchangés | présent | grid2 | — |
| 4 | land_fraction | équivalent | v4 land, sv5 land (exact) | à l'index 4 le v4 réel contient `onmap` |
| 5 | navigable_water_fraction | partiel | v4 my_water ; sv5 ocean/lake | v4 : seulement l'eau connectée à moi |
| 6–9 | self/ally/enemy/neutral_fraction | équivalent | v4 mine/ally/hostile/neutral ; v3 1–3 | dénominateur = points (eau comprise), pas terre observée ; « hostile » = non allié |
| 10 | nation_density | absent | sv5 nplay_* par candidat (apparition) | — |
| 11 | enemy_dominance | absent | — | identité perdue dans les rasters |
| 12–14 | frontier densities | absent | scalaire borderTiles/tiles ; `border` par joueur ; `neutralFront` (opt-in) | — |
| 15 | distance_own | absent | sv5 `geo_d` = distance au territoire d'**autrui** | sémantique différente |
| 16 | distance_enemy | partiel | sv5 `geo_d` (apparition) | coût plein écran 83–271 ms |
| 17 | reachable_neutral | partiel | sv5 acc/unc (apparition) | absent après apparition |
| 18 | expansion_potential | absent | ingrédients sv5 seulement | aucun poids calibré |
| 19 | relative_enemy_pressure | absent | totaux nationaux ; attaques anonymes | troupes non localisées par le moteur |
| 20 | chokepoint_score | absent | — | — |
| 21 | coastal_access | partiel | v4 shore ; sv5 sea_* | légalité BOAT non distinguée |
| 22 | territory_delta | absent | aucune mémoire | — |

Autres conflits : STR-091 transmet les masques hors de C (v4 a `onmap` dans C) ; il porte la transformation grille → carte en métadonnées (v4 la code en canaux `map_x`/`map_y`/`scale`) ; il demande un monde en 64 × 64 (le réel est en 32 × 32), 4 crops régionaux et 8 locaux (le réel en a 1 et 1) ; v3 est rafraîchi tous les 5 pas et v4 à chaque pas ; trois quantifications coexistent (0,01 en v3, uint8 en v4, flottant en sv5) ; les canaux v3 0–3 et v4 land/mine/ally/hostile sont des **doublons** échantillonnés différemment.

### 2.2 Signaux de §2
Les seules présences sont la puissance des nations (`players`, tuiles et troupes totales) et l'occupation par relation (avec le conflit de dénominateur). La densité des nations, la connectivité et le potentiel d'expansion sont **partiels et limités à l'apparition** (sv5). La concentration ennemie, la pression locale, la dynamique, l'index de frontières et le graphe des nations sont **absents**. Après l'apparition, **aucune direction d'expansion n'est exprimable** : ATTACK_NEUTRAL n'a pas de pointeur (`space.py:41,251`).

### 2.3 Contrat JSON et tenseurs de §5
Présents : la table des nations, les candidats (banque + sv5), les masques de légalité, le pré-spawn sans `self`. Partiels : le schéma et le registre (avant ce lot, seulement des assertions de noms de canaux), les vues avec origine (non transmise au réseau), le refus de versions (`model.py:42-58`), les buffers (l'IPC envoie les grilles en JSON ou en base64). Absents : la table des fronts, l'historique [B, T, D], les crops multiples. **Ce lot** ajoute le registre haché, le manifeste et ses buffers `.bin`, le JSON Schema et la validation croisée.

### 2.4 Tests de §9
| test | statut | existant réutilisable | manque |
|---|---|---|---|
| G01 | partiel | oracle `test_spawn_view.py` (comptes exacts) | post-apparition, fixture 3 nations |
| G02 | partiel | `test_maskfix.py` (neutralFront = AttackExecution, 0 écart sur 195 décisions, RAPPORTÉ) | index de frontières ; fixture diagonale 4 contre 8 voisins |
| G03 | partiel | acc/unc sv5 = oracle | post-apparition |
| G04 | absent | — | identité spatiale |
| G05 | partiel | `test_obs_v4.py` (RAPPORTÉ) | aller-retour de projection ; sous-échantillonnage V1/V2 |
| G06 | partiel | `test_spawn_view.py` 25/25, WAIT=4 | comparaison par graine = E1/E3 |
| G07 | absent | — | incrémental = complet |
| C01 | partiel → **ce lot** | `test_obs_registry.py` 257/257 | rejeu snapshot → observation → manifeste |
| C02 | partiel | permutation sv5, `validate_obs` | 0 voisin, tailles extrêmes, permutation des IDs |
| D01 | présent | test_maskstop, test_parammask, test_maskfix, `mask_viol_param` | masques exacts non par défaut |
| D02 | absent | — | préconditions de plan |
| R01 | partiel | hash identique après restore (JOURNAL l. 50, 68), eval_resume, diff_engine | 5,6 % de snapshots invalides |
| P01 | partiel | cout_sv5, micro-banc views4, micro-banc de ce lot | débit v4 de bout en bout, P95 |

---

## 3. Questions ouvertes tranchées au code

### 3.1 Cloner ou restaurer un état de façon déterministe : **oui, officiellement, sous conditions**
- API moteur : `GameRunner.snapshot()` (`packages/engine/src/GameRunner.ts:245`) et `createGameRunnerFromSnapshot` (`:148`). Le README `packages/engine/src/snapshot/README.md` précise : PRNG sauvegardé (4 mots d'état), continuation exacte **garantie seulement sur le build qui a écrit le snapshot**, restauration refusée sur une autre carte.
- Adaptateur : `adapter/env.mts:90-96`, commandes `snapshot`, `restore` et `snaphash` (`daemon.mts`). Preuves RAPPORTÉES : hash identique (9862040910910476) après 300 ticks rejoués (JOURNAL l. 50), et aussi à travers l'IPC (l. 68).
- Limites : `SnapshotError UnitGrid` sur 97 planifications sur 1 717 (5,6 %, JOURNAL l. 312-319), d'où la validation par restauration immédiate. L'état Python de `Session` (grille, caches de candidats) doit être sauvegardé avec le snapshot : un défaut réel a été corrigé (JOURNAL l. 756). Le RNG de décodage de la politique est séparé.
- Conséquence : OFSO-0 est faisable **hors ligne** (étiquettes contrefactuelles, portes de `counterfactual_at.py`). La recherche **en jeu** sur snapshot reste abandonnée, car elle utilise de l'information cachée (programme §5).

### 3.2 Visibilité autorisée
La règle écrite est « ce qu'un humain voit à l'écran » (`views4.mts:4-5`, `spawnview.mts:3-9`, `OBS_LIMITS.md:68-73`). Le moteur n'a **pas de brouillard de guerre** : aucune occurrence dans `vendor/openfront-engine/packages` ni `src` (VÉRIFIÉ par grep). Les territoires de tous et les troupes totales de chaque joueur sont donc observables (`state2.mts`, `p.troops()`).
Interdits : troupes à bord des transports adverses, santé des navires, routes et cibles adverses, ordres des autres, RNG, exécutions en attente, positions futures, joueurs non encore apparus.
**Décisions du propriétaire encore ouvertes** : le canal `prior` (manifeste public des nations) et WAIT=k (bras de protocole distinct).

### 3.3 Coût réel actuel de l'observation
- MESURÉ, réutilisé (`reports/programme_perception/cout_sv5.json`) : sv5 coûte 405 à 1 264 ms par appel, une fois par partie, soit < 1 % d'une partie. Mais son BFS plein écran depuis les territoires visibles coûte à lui seul 233 ms (NA), 271 ms (Europe) et 83 ms (World) au tick 4.
- RAPPORTÉ (`OBS_LIMITS.md:83-90`) : views4 1,4–1,6 ms, grid2 2–3 ms, réseau 7,9 → 15,7 ms par décision (batch 1, toutes vues v4 ouvertes). **Débit de bout en bout v4 : jamais mesuré** (prérequis G0).
- MESURÉ ici (`reports/j2/cout_registre_microbanc.json`, observations synthétiques) : taille de l'observation en float32 = 73 568 octets (v3), 141 272 (v3 + sv5 à l'apparition), 309 120 (v4). Validation 0,06–0,11 ms (P50), manifeste et buffers 0,13–0,33 ms, reconstruction 0,46–0,91 ms (P50).
- ESTIMÉ : avec ≈ 0,25 CPU-s par décision (RAPPORTÉ, programme §7.1), le budget G0 de 5 % donne ≈ 12 ms par décision pour le chip. Un BFS plein écran est donc exclu à chaque décision.

### 3.4 Adjacence légale
**4-voisinage** pour la frontière (`engine-lib/src/game/GameMapImpl.ts:310-321` isBorder, `:385-395` neighbors4) et pour l'attaque et l'expansion (`engine/src/execution/AttackExecution.ts:330,423,435`). Le **8-voisinage** sert à la détection d'amas avant annexion (`PlayerExecution.ts:1193`, `floodFillWithGen(..., true)`), la capture repassant ensuite en 4 (`:927,977`). sv5 utilise le 4-voisinage, ce qui est conforme pour l'atteignabilité. Un index d'enclaves doit en revanche modéliser l'amas en 8.

---

## 4. Plan de migration J2.1 → J2.7 (mappé sur le programme §7 et les gates)

Principe : **un nouveau profil, jamais une redéfinition**. Les profils v2, v3, v4 et sv5 restent figés. Chaque ajout est enregistré dans `obs_registry`, et son hash est stocké dans `arch` (refus en cas d'écart).

| lot | programme / gate | modules (chemins réels) | tests | artefacts | sortie | dépend de | coût |
|---|---|---|---|---|---|---|---|
| **J2.1** Géographie | P1 (T3, T8) / G0 | NOUVEAUX : `adapter/geocore.mts` (extraire `integral`/`label`/`bfsMulti` de `spawnview.mts`, sans copie), `adapter/geoindex.mts` (lecture seule : arêtes de frontière par voisin et secteur en 4-voisinage, amas en 8, composantes, distances sur grille grossière, densité de nations par image intégrale des smallID, atteignabilité neutre par composante) ; commande `geo_index` ajoutée à `daemon.mts` ; `ofsi/rl2/geo_index.py` | `test_geo_index.py` : oracle numpy G01–G04, fixture diagonale, G07 incrémental = complet, parité sur Onion/Pangaea | `reports/j2/cout_chip.json` | oracle exact ; P95 ≤ 12 ms par décision | — | ESTIMÉ 2–4 h-CPU de tests |
| **J2.2** Vision | P1 (T1, T2, T3, T5) / G0 | `space.py` (profil ajouté, nom à fixer, p. ex. `OFSI_OBS=v5p`), `model.py` (modules ajoutés, portes fermées), `obs_v4.py` (warm start généralisé), `collect_v2.py` (pack/unpack), `ckpt.py` (`obs_registry_hash`), `obs_registry.py` (étendu) | identité bit à bit porte fermée, C01/C02, G05 aller-retour, ≤ 40 Ko par décision | registres, `cout_vision.json` | débit v4 de bout en bout MESURÉ ; refus des incompatibilités | J2.1 | ESTIMÉ ≈ 5 h-CPU |
| **J2.3** Collecte | P2 / G0 → G1 | **apparition : `sv5_collect.py` de l'autre sous-agent, à ne pas dupliquer** ; post-apparition : collecte riche dérivée de `collect_v2.py` ; `dataset_check.py` | fuite par graine et carte ; liste blanche des entrées | manifestes de jeux de données | couverture mesurée, aucune fuite | J2.2, fin d'E1/E3 | ESTIMÉ ≈ 35 h-CPU |
| **J2.4** Modèle | P3, bras A–E / G1 | `pretrain.py`, `ppo2.py`, mémoire GRU (nouvelle) ; pilote apparition = `train_sv5_pilot.py` (autre sous-agent) | G1 : influence (KL contre porte fermée, IC) + ΔR² ≥ 0,05 | checkpoints + SHA, courbes | G1 passé ou NO-GO publié | J2.3 | ESTIMÉ ≈ 60 h-CPU (5 bras) |
| **J2.5** Labs | P6 (T6, T7) / G1–G2 | `neural_lab/`, `academy/`, `probe_vision.py` | D03, sondes causales | ablations | compétence entraînée, isolée puis en présence des autres | J2.4 | ESTIMÉ, à chiffrer après G2 |
| **J2.6** OFCI/OFSO | STR-069/075 / G1–G2 | `counterfactual_at.py` (étiquettes hors ligne), préconditions BOAT exactes lues dans le moteur (nouveau), arbitre simple ; `planner.py` comme base (résultat négatif conservé) | D01, D02, R01 (snapshot + état Python) | banque d'états versionnée | actions légales ; comparaison à budget égal | J2.4, R01 | ESTIMÉ ≥ 20 h-CPU d'étiquettes |
| **J2.7** Intégration | P4/P5 / G2 (270) → G3 (540) | `eval_big.py`, `compare_big.py`, `h5_verdict.py`/`e1e3_verdict.py`, `power.py`, `reserved.py`, coordinateur et dashboard | A01, R01, P01 | plans JSON gelés (SHA), dossier promotion/rollback | G3 rempli ou résultat négatif publié | J2.4–J2.6 | ESTIMÉ ≈ 130 h (P4) + 87 h (P5) |

**Ordre recommandé.**
1. J2.1 et la suite de J2.2-C01 (code, CPU léger), en parallèle d'E1/E3 et du pilote sv5. Ces lots ne touchent ni `ofsi/` ni `adapter/` du dépôt principal avant le verdict E1/E3.
2. Mesurer le débit v4 de bout en bout (G0) **avant** toute collecte v4 : c'est la principale inconnue de coût.
3. Lancer J2.3 post-apparition après la fin d'E1/E3 et la porte G1 du pilote sv5.
4. J2.4 (bras A–E, contrôle « v3 masqué »).
5. J2.5 et J2.6 en parallèle, à partir de J2.4.
6. J2.7 sur le bloc 93 M, qui reste proposé et non consommé.

Garder 150 paires au plus comme pilote, 270 comme criblage et 540 comme confirmation, ainsi que les holdouts (Asia, cartes finales, 72–82 M, 90–93 M).

**Ce qui duplique sv5 ou v4, à réutiliser au lieu de réécrire.**
- Les images intégrales, l'étiquetage et le BFS multi-sources de `spawnview.mts`, ainsi que son oracle Python `test_spawn_view.py` : à extraire dans `geocore.mts`.
- `waterComp` et `sample` de `views4.mts`, `landComp` et `borderOwners` de `fast.mts`/`cands.mts`, `neutralFront` de `state2.mts` (branche a7c835).
- `v4_gate` et `obs_v4.warm_start`, pour le démarrage à chaud à porte fermée.
- `collect_v2.pack/unpack`.
- Les canaux v4 land/mine/ally/hostile/neutral (ne pas en ajouter de quatrièmes copies : corriger plutôt le dénominateur dans un **nouveau** profil), et les canaux v3 0–3, qui doublent déjà v4.

---

## 5. Code livré (opt-in, défaut inchangé)

- `ofsi/rl2/obs_registry.py` :
  - `registry()` et `registry_hash()` (hash canonique du profil courant : v3 `c7e9c698…`, v3+sv5 `fbdf354f…`, v4 `d9a0a86a…`) ;
  - `ts_crosscheck()` (lecture statique des constantes `.mts`) ;
  - `validate_obs()` (clés, formes, dtypes, valeurs finies, bornes des trames, cohérence type_mask/ptr_mask/bmask, remplissage) ;
  - `to_manifest`/`from_manifest`/`validate_manifest` (buffers `.bin` little-endian, sha256, ordre des canaux, versions inconnues refusées) ;
  - `check_ckpt_arch()` ;
  - validateur JSON Schema sans dépendance : `jsonschema` est absent du venv et rien n'est installé dans le venv partagé. Un mot-clé non supporté lève une erreur, il n'est jamais ignoré.
- `ofsi/rl2/schemas/obs_manifest.schema.json` (Draft 2020-12, contrat **existant**).
- `ofsi/rl2/test_obs_registry.py` : **257/257 PASS** (MESURÉ ici, ≈ 1,6 s) sur 5 profils (v3, v3+sv5, v4, v4+escorte, v2). Les observations viennent du vrai `space.build_obs` et de `spawn_view.build`, sur des états synthétiques au format `state2`. Le test couvre l'aller-retour bit à bit (mémoire et fichiers), 11 refus, 9 corruptions détectées, it3 accepté en v3 et refusé ailleurs, des hashes distincts par profil, et vérifie qu'**aucun module existant n'importe le registre**.
- `python -m ofsi.rl2.obs_registry --check-ts --ckpt runs/_snap/spawn_it3_last.pt` : TS et Python synchronisés, it2b, it3 et u782 compatibles en v3/fine/share, it3 refusé en v4 (MESURÉ).
- Artefacts : `reports/j2/registre_{v3_fine_share,v3_sv5,v4_fine_share}.json`, `reports/j2/cout_registre_microbanc.json`.

## 6. Ce qui n'est PAS fait
- Aucun canal nouveau n'est calculé, aucun chip, aucune collecte, aucun entraînement.
- Le registre n'est pas branché dans `collect`, `pretrain`, `eval` ou les checkpoints : c'est l'objet de J2.2.
- Pas de test moteur dans ce lot : C01 « rejeu → manifeste » et P01 de bout en bout restent ouverts.
- Seuils de promotion STR-091 §9 : à ratifier après la baseline. Ils ne remplacent pas G2/G3 du programme.

## 7. Reproduire
```
. /home/user/openfront-super-intelligence/.venv/bin/activate
PYTHONPATH=. python ofsi/rl2/test_obs_registry.py
OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. python -m ofsi.rl2.obs_registry --check-ts --ckpt runs/_snap/spawn_it3_last.pt
```
