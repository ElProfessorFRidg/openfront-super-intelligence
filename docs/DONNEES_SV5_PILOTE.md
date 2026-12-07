# Données du pilote perception sv5 (lot 2, STR-089/090) — format, schéma, provenance

Date : 2026-12-07. Producteur : `ofsi/rl2/sv5_collect.py` (commit `aaa1b58`, arbre propre). Tests : `ofsi/rl2/test_sv5_pilot.py`.
Étiquettes : **MESURÉ** (relu dans les fichiers) · **ESTIMÉ** · **PROXY** (quantité de substitution, pas une mesure de force).

## 1. Ce que la collecte ajoute (données manquantes identifiées par le plan, §5 T2/T4 et §7.1 P2)

| Donnée | Pourquoi elle manquait | Ici |
|---|---|---|
| Perception pré-apparition sv5 stockée (`sv5_cand`, `sv5_cmask`, `sv5_map`, `sv5_glob`) | `collect_v2.py:15` ne conserve que les clés v3 ; aucune collecte sv5 n'existait (T2) | stockée par état d'apparition, float16 + masque empaqueté |
| Étiquette du professeur v5 **gelé** au même état | déjà présente dans `data/spawn_v5` mais **sans** sv5 | `v5_idx` (indice dans le domaine `spawn`) |
| **Valeur contrefactuelle** de K candidats de la MÊME partie (T4, STR-045) | aucune étiquette de valeur d'apparition n'existait : la tête n'apprenait que « masse maximale » | K = 4 branches : apparition imposée, v5 joue 100 décisions ; parts de terre à 10/20/40/60/100 décisions, survie, joueurs restants |
| Vue **future** w5 (tick 1 + 4, joueurs apparus) des mêmes candidats | le bras de protocole « décision retardée » (C-wait, `OFSI_SPAWNVIEW_WAIT=4`) n'avait aucune donnée | `w5_cand`, `w5_glob`, `w5_occupied`, `w5_visible` — **interdite en entrée** d'une décision au tick 1 (préfixe `w5_` refusé par la tête, testé) |

Non collecté dans ce lot (reste ouvert) : perception post-apparition v4/v5p (jetons positionnés, identité de l'attaquant, K vues locales : T3, code inexistant) ; étiquettes de valeur à horizon long (victoire) ; rollouts d'un autre professeur que v5.

## 2. Protocole de collecte (une ligne = une partie)

1. `Session.start(cfg, graine)` avec `OFSI_SPAWNVIEW=v5` : observation de **décision** au tick 1 (v3 + sv5). Empreinte SHA-256 de toutes les clés (`obs_sha256`).
2. Professeur v5 gelé (`TeacherAgent(TeacherV5, graine_prof)`) : choix `v5_idx` (masse maximale, tirage parmi les ex æquo).
3. Candidats contrefactuels `cf_idx` = [choix v5, un autre ex æquo de masse maximale s'il existe, puis tirages uniformes distincts parmi les candidats légaux] (`random.Random("sv5pilot-cf|"+graine)`).
4. Vue future w5 sur la session de référence (4 ticks de plus), puis, pour chaque candidat : **nouvelle partie, même graine** ; vérification que l'observation de décision est bit à bit identique à l'étape 1 (`cf_same_obs`) ; nouveau professeur v5 **de même graine** (aléatoire commun entre branches) ; son ordre SPAWN est remplacé par le candidat (le reste de son flux est inchangé) ; `spawn_wait` ; v5 joue H = 100 décisions (20 ticks chacune).
5. Une partie n'est **stockée** que si toutes les branches ont la même observation de décision ET si la tuile acceptée par le moteur (`spawnTile`) est la tuile imposée ; sinon `status = rejete` dans le manifeste (conservé, jamais supprimé).

Graines : chaînes **non numériques** `sv5pilot-train-<g>` (g = 0…799) : aucun recouvrement possible avec les blocs `bg` 72 M–82 M, 90 M, 91 M, 92 M, 93 M. Graine du professeur : `sha256("sv5pilot-teacher|"+graine)[:8]`.
Cartes (entraînement seulement) : World, Europe, NorthAmerica, Africa, Britannia, Oceania, Iceland, BlackSea, Aegean, Pangaea, Caucasus, Canada ; bots 20 et 100 (cycle déterministe carte × bots, `plan_games`) ; Medium, overtime public, nations par défaut. **Asia, GiantWorldMap, Australia, MiddleEast refusées** par le code.

## 3. Schéma d'un fragment `sv5_shard_NNNN.npz` (première dimension = parties)

| Clé | Forme | Type | Contenu |
|---|---|---|---|
| `self, players, units, atts, bank, grid` | v3 | float16 | observation v3 (= `collect_v2.pack`) ; `bank[spawn]` = (x/W, y/H, part de masse) |
| `pmask, umask, amask, bmask, type_mask, ptr_mask` | bits | uint8 empaqueté | masques v3 exacts |
| `sv5_cand` | [64, 72] | float16 | caractéristiques sv5 par candidat (`spawn_view.FEATS`), même ordre que le domaine `spawn` |
| `sv5_cmask` | [64] bits | uint8 | candidat présent |
| `sv5_map` | [12, 32, 32] | float16 | trame sv5 (`spawn_view.RCH`) |
| `sv5_glob` | [14] | float16 | globaux sv5 (`spawn_view.GLOB`) ; au tick 1 : part inconnue = 1 |
| `v5_idx`, `n_cand` | [] | int16 | choix du professeur v5 ; nombre de candidats |
| `cand_tile`, `cand_mass` | [64] | int32 / float32 | tuile moteur et part de masse (float32 exact, pour les ex æquo) |
| `cf_idx`, `cf_tile`, `cf_accepted` | [K] | int16 / int32 | candidats évalués ; tuile imposée ; tuile acceptée (`spawnTile`) |
| `cf_same_obs`, `cf_end`, `cf_steps` | [K] | int8 / int16 | contrôle d'identité ; fin (0 horizon, 1 mort, 2 échec d'apparition, 3 victoire, 4 victoire d'un autre) ; décisions jouées |
| `cf_tiles`, `cf_share`, `cf_alive`, `cf_others` | [K, 5] | int32 / float32 / int8 / int32 | tuiles possédées, part de la terre totale, vivant, adversaires vivants à 10/20/40/60/100 décisions (après une fin : valeur terminale propagée) |
| `w5_cand` [64, 72], `w5_glob` [14], `w5_occupied` [64 bits], `w5_visible` [3] | | float16 / uint8 / int16 | vue FUTURE (tick 5) — **jamais une entrée au tick 1** |
| `land_total`, `game` | [] | int64 / int32 | terre totale de la carte ; indice de partie (graine) |

Lecture : `sv5_collect.unpack_sv5(np.load(f), i)` (aller-retour testé : masques exacts, flottants à 5e-4 près). Étiquette de valeur utilisée par la tête : `log10(max(part, 1e-5))` (`sv5_head.value_target`).
Fichiers annexes : `manifest.jsonl` (une ligne par partie : graine, configuration, choix, empreinte, fins, parts par horizon, statut, fragment) ; `meta.json` (provenance).

## 4. Provenance (MESURÉ, `meta.json`)
- code : `git_head = aaa1b589fcd311d858980ab7013920a85f5217f7`, `git_dirty = false` ; profil `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_SPAWNVIEW=v5`, sv5 `sv5.1` ;
- moteur : copie PRIVÉE `/home/user/engine_perception` du moteur du dépôt principal (commit `db8bf7c4195bd3e2e4fb7936889dc406b42fe44a`), adaptateur installé = `osi/` du dépôt principal + `adapter/{daemon,spawnview}.mts` du lot 1 ; `adapter_sha256 = 4e2e5b2d39b10b98bd6d35ee7c454d752dc2dd135bbaa2a1a0fb2ff09e84223f` (calcul `eval_big.code_identity`). Le vendor du dépôt principal n'a pas été modifié ;
- lancement 2026-12-07 08:37 UTC, `nice 19`, 2 travailleurs, sur une machine partagée avec l'évaluation E1/E3.
- Emplacement : `/home/user/sv5_pilot/data/` (hors dépôt ; ≈ 10–20 Ko par partie MESURÉ sur les sondes, donc < 20 Mo pour 800 parties ESTIMÉ).

## 5. Limites (à lire avant toute utilisation)
- **PROXY** : la valeur est la croissance de territoire sous v5 à 100 décisions (≈ 2 000 ticks), pas la victoire. Une bonne apparition pour la croissance précoce peut être mauvaise plus tard.
- Une seule réalisation par candidat (le moteur est déterministe à graine et ordres fixés ; la variance « à graine fixée » n'est pas échantillonnée) ; K = 4 candidats seulement par partie, dont le choix v5.
- Le professeur v5 décide après l'apparition : la valeur d'un candidat est celle **sous v5**, pas sous l'élève it2b qui jouera en partie.
- Les candidats évalués ne couvrent pas les 64 candidats : tout « regret » calculé est restreint aux K évalués.
