# Faisabilité : confronter nos agents aux références publiques (djmango/openfront-ai, josh-freeman/openfront-rl)

Statut : **étude de faisabilité en lecture seule**, 2026-12-07. Aucune partie jouée, aucun entraînement, aucun `npm install`, aucun téléchargement (ni poids, ni manifeste, ni historique git). Rien n'a été modifié sous `ofsi/`, `adapter/` ni `vendor/`. Tous les chiffres d'effort sont **ESTIMÉS** ; tous les autres chiffres sont **LUS** dans les fichiers cités (chemin:ligne). Une information non lue est marquée **NON VÉRIFIÉ**.

Sources lues :
- `/home/user/ext_refs/openfront-ai` (djmango), HEAD `4745363` (2026-09-28), clone peu profond (1 commit), sous-module `openfront/` **vide**. Abrégé `OA/` ci-dessous.
- `/home/user/ext_refs/openfront-rl` (josh-freeman, « AlphaFront »), HEAD `1ba66fb` (2026-04-10), clone peu profond, seule branche `main`. Abrégé `OR/`.
- Notre dépôt : `vendor/openfront-engine` HEAD `db8bf7c4` (2026-11-25, « Store experiments… (#6500) »), clone de **1 seul commit** (`git rev-list --count HEAD` = 1).

---

## 0. Résumé

| | djmango `ppo_v11` | josh-freeman `best_model.pt` / `v19b` |
|---|---|---|
| Observation | Très riche : latent AE gelé (32 canaux, 1/8 et 1/16) + 6 plans structures + 3 ego + 1 défense + 57 plans transitoires, crop local 64×64×5, 28 ou 30 features × 128 joueurs, 32 jetons d'unités × 12, 11 ou 12 scalaires, contexte récurrent 14 flottants | 96 flottants (16 scalaires + 16 « voisins » × 5), dont des pseudo-voisins « wilderness » |
| Actions | 21 types, pointeur joueur (128), pointeur région 8×8 tuiles (fine/grossier), pointeur unité (32), 7 constructions, 5 nukes, quantité | MultiDiscrete [17 types, 16 cibles, 5 fractions] ; tuiles choisies par une **heuristique** côté serveur (avec `Math.random`) |
| Réseau | 38,6 M paramètres, tours conv + transformer joueurs + LSTM 512 (Rust/tch) | MLP (taille déduite des poids ; v19 : 512,512,256) |
| Inférence publique | **Rust `oftrain` + libtorch** uniquement pour v11 ; l'export ONNX/Python du dépôt est un autre réseau (6,4 M, sans LSTM) | Python/PyTorch (`rl/play.py`), observation produite par le serveur TS du fork |
| Moteur visé | Port **Rust natif** du moteur, parité visée avec TS `58c536b7` (fork djmango) | Fork TS du moteur (état ≈ avril 2026) |
| Licence du code | **Aucune** (pas de LICENSE) | AGPL-3.0 |
| Voie (a) | Très coûteuse, fidélité invérifiable | Faisable, coût modéré, fidélité partielle (heuristiques à réimplémenter) |

Recommandation (détails §6) : **voie (a) pour josh-freeman seulement**, en réimplémentation propre, après la fin de l'évaluation en cours, sur une branche séparée ; **voie (c) pour djmango** tant qu'un contrôle bon marché du schéma des poids (manifeste + en-tête safetensors) n'a pas été fait.

---

## 1. Les deux agents

### 1.1 djmango — `ppo_v11`

**Ce que le dépôt annonce** (lu dans les fichiers ; poids non téléchargés) :
- `OA/README.md:18-24` : 38,6 M paramètres ; « 99 grid channels (100 on the fine grid), 28 player features, 57 transient planes, 11 scalars, 5 local planes, 32 unit slots » ; 21 types d'action, 7 constructions, 5 nukes, « continuous quantity head » ; LSTM hidden 512, state 1024, BPTT 24 ; encodeurs gelés `ae_v32_nostatic` à 1/8 (fin, 32 canaux) et 1/16 (grossier, 32 canaux) ; « update 2561, stage 26 ». `OA/README.md:27-28` : chiffres « read from the published manifest.json ».
- **Incohérence** : la fiche du modèle `OA/docs/hf/openfront-rl/README.md:29-31` dit « Update 2486 », « Curriculum stage 23 », « 16.2M » pas. On ne sait pas lequel correspond au `latest.safetensors` actuellement publié (**NON VÉRIFIÉ**).

**Observation exacte (code à HEAD)** :
- Constantes : `OA/rust/ofcore/src/feat.rs:8-27` : `REGION=8`, `MAX_SLOTS=128`, `N_STATIC=6`, `N_TRANSIENT=57`, `P_FEAT=30`, `N_SCALARS=12`, `N_ACTIONS=21`, `N_BUILD=7`, `N_NUKE=5`, `MAX_UNITS=32`, `U_FEAT=12`, `GW_MAX=250`, `GH_MAX=150`. `OA/rust/oftrain/src/policy.rs:21-29` : `LATENT_C=32`, `C_GRID = 32+6+3+1+57 = 99`, `C_GRID_FINE=100`, `N_LOCAL=5`, `LOCAL=64`.
- **Le schéma à HEAD n'est pas celui annoncé pour v11** : `feat.rs:13-17` commente « V11 neighbor pack: +7 columns … Duo F: +2 » (→ 30) et « Duo G: +1 » (→ 12 scalaires). Le README (28 / 11) correspond donc à un état antérieur du code. De plus la sémantique d'au moins deux colonnes a changé : `feat.rs:911-913` (`f[19]` « Was unused doomsday … Duo needs an explicit teammate bit ») et `feat.rs:967-969` (scalaire 10 « Was unused doomsday_enabled »). Conséquence : **même avec leur code, il faudrait retrouver le commit exact de v11** (historique absent du clone peu profond).
- Features joueur (HEAD, `feat.rs:887-940`) : vivant, log troupes/or/tuiles (`log_norm`), traître, allié, embargo contre moi, soi, attaque entre nous (log, signe), demandes d'alliance in/out (/4), pression d'attaque sortante/entrante, fraction en retraite, expiration d'alliance (/3000 ticks), marqué comme cible, revenus troupes/or, [19] (voir ci-dessus), doomsday (/3000), puis « neighbor pack » : longueur de frontière commune, part terre/eau de la frontière, magnitude moyenne, relation ∈ [-1,1], me cible, frontière > 0, [28-29] légalité don / alliance (Duo F).
- Scalaires (HEAD, `feat.rs:956-972`) : tick/15000, phase de spawn, vivant, log troupes, log or, vivants/128, attaques/8, slot/128, revenus, part d'équipe (Duo).
- Plans transitoires : offsets `feat.rs:100-120` (navires de guerre, transports + destinations, navires marchands + destinations, nukes + impact + verrou SAM, construction, missiles SAM, ogives MIRV, trains, recharges silo/SAM, gares, fronts d'attaque source/retraite), chacun scindé moi/allié/ennemi (`OA/DESIGN.md:244-257`).
- Spatial : encodeur AE (`OA/webbot_export/ae_encoder.py:29-56`) = embedding propriétaire (128 slots × 8) + 3 canaux terrain → convolutions stride 2 → 32 canaux à 1/8 (ou 1/16). Les identifiants de propriétaire sont ré-étiquetés en slots statiques par partie (`feat.rs:586-598`, `make_lut` : tri des smallID, slot 0 = personne). Foveation : flux grossier 1/16 sur toute la carte + flux fin 1/8 limité au territoire et à la bande frontière, `FOVEATE_SIZE=48` (`policy.rs:43`, `OA/DESIGN.md:293-312`). Crop local brut 64×64 (moi/allié/ennemi/terre + bonus de défense) (`OA/DESIGN.md:168-170, 258-262`).
- Budget de grille : 150×250 cellules à 1/8 (`feat.rs:26-27`), soit ≤ 1200×2000 tuiles. Nos cartes Normal dépassent souvent ce budget (World 2064×1032, Europe 2904×1672, lus dans `vendor/openfront-engine/resources/maps/*/manifest.json`) ; `OA/DESIGN.md:366-368` évoque un sous-échantillonnage vers le budget « Compact ». Comportement exact sur une carte Normal : **NON VÉRIFIÉ**.

**Actions** : `feat.rs:32-52` (noop, attack, expand, boat, build, launch_nuke, alliance_request/reject, break_alliance, donate_gold/troops, embargo, retreat, spawn, upgrade_structure, move_warship, cancel_boat, delete_unit, embargo_stop, target_player, alliance_extension). Têtes factorisées (`OA/DESIGN.md:53-79`) : type → joueur → région (l'adaptateur « snappe » vers la meilleure tuile légale de la région, `OA/rust/ofcore/src/translate.rs:1`) → unité → quantité. Masques de légalité par tête (`feat.rs:575-582`). Cadence : `decision_ticks = 15` dans tout le calendrier v10 (`OA/rust/ofcore/src/curriculum.rs:1964-1971`), une action par décision (DESIGN dit « ~10 ticks », `OA/DESIGN.md:332` : le code fait foi).

**Contexte récurrent** `action-outcome-v1`, 14 flottants (`policy.rs:62-79`) : action précédente, joueur, type de cible, construction, nuke, succès, gaspillage, id/y/x de cible, quantité, âge d'engagement, « had action ». Il faut donc aussi reproduire la **sémantique de succès/gaspillage** de leur boucle d'entraînement (`OA/rust/oftrain/src/vecenv.rs`, non lu en détail).

**Architecture** (HEAD, `policy.rs:46-65`) : `HIDDEN=768`, `GC=384`, `PC=160`, `UC=128`, `BLOCKS=6`, `LC=64`, transformer joueurs 2 couches 4 têtes, LSTM 512, contexte embarqué 128. Que ces valeurs soient celles de `ppo_v11` : **NON VÉRIFIÉ** (le manifeste le dirait).

**Code nécessaire à l'inférence de v11** :
- Seule voie existante : Rust `oftrain` (`--watch`, `OA/rust/oftrain/src/watch.rs`) avec `tch = "0.24"` (libtorch) (`OA/rust/oftrain/Cargo.toml`), moteur natif Rust (`OA/rust/engine`, ~80 k lignes de Rust au total dans `rust/`), featurisation `ofcore`, encodage GPU dans `oftrain/src/ae.rs`.
- L'export Python/ONNX (`OA/webbot_export/policy.py:35-36` « ~6.4M-param feedforward policy », hidden 512, gc 256, 4 blocs, pas de LSTM ni de jetons d'unités) charge les poids en **mode strict** (`OA/webbot_export/safetensors.py:68-100, 130`). Il ne peut donc pas charger un réseau 38,6 M avec LSTM : **déduit du code, non testé**.
- Le jeu en ligne (`OA/scripts/play_live.sh:2, 115-136`) passe par un répertoire `src/client/webbot/` qui n'existe que sur un commit du **fork** djmango du moteur, absent du clone.
- Pas de dépendance Python d'inférence pour v11 dans le dépôt (le « Python RL stack » a été retiré : `OA/DESIGN.md:288-291`, `OA/DESIGN.md:343-344`).

### 1.2 josh-freeman — AlphaFront (`best_model.pt`, `v19b/best_model.pt`)

**Observation** (96 flottants) — `OR/rl/env.py:81-107` (spécification en commentaire) et `OR/rl/env.py:172-214` (calcul) ; identique dans `OR/rl/vec_env.py:135-172` et `OR/rl/play.py:137-171` :
- 0 tuiles/(W×H) ; 1 troupes/1e5 ; 2 or/1e6 ; 3 `territoryPct` (= tuiles/(W×H), `OR/rl/env_server.ts:663`) ; 4 attaques entrantes/10 ; 5 sortantes/10 ; 6 nb d'unités/20 ; 7 nb de voisins/16 ; 8-10 a un silo/port/SAM ; 11 navires de guerre/5 ; 12 nukes/5 ; 13 tick/1e5 ; 14 dernier résultat de construction (1/0/-1) ; 15 dernière action « réussie ».
- 16 voisins × 5 : tuiles/(W×H), troupes/1e5, relation/3, voisin terrestre (0/1), distance (L1 minimale entre les tuiles frontière de l'adversaire et les centroïdes des composantes de ma frontière, / (W+H)) (`OR/rl/env_server.ts:493-511`).
- Les « voisins » = tous les joueurs vivants **plus des pseudo-joueurs `wilderness_*`** : composantes connexes de terre neutre adjacentes à ma frontière, taille estimée par 3 couches de BFS, recalculées tous les 10 ticks (`OR/rl/env_server.ts:356-432`, `:218`). Tri : voisins terrestres d'abord, puis tuiles décroissantes (`OR/rl/env_server.ts:513-516`).
- Masques : 17 types (`OR/rl/env_server.ts:628-646`), dont la constructibilité testée par `canBuild` sur **une tuile frontière tirée par `Math.random`** (`:574-598`) ; masques cible terre/mer (`:611-622`). En mode serveur, `play.py` recalcule des masques de cible différents (`OR/rl/play.py:183-193`).

**Actions** : `OR/rl/env.py:15-33` (17 types : noop, attack, boat_attack, retreat, 7 constructions, 3 nukes, move_warship, upgrade, delete_unit) ; `MultiDiscrete([17, 16, 5])` (`:112-114`) ; fraction = (b+1)×0,2 ∈ {0,2 … 1,0}, bornée à ≥ 0,1 côté serveur (`OR/rl/env_server.ts:882`). La **tuile** n'est jamais choisie par le réseau : heuristiques serveur (`OR/rl/env_server.ts:794-865`, quantiles de distance à l'ennemi + `Math.random`), cible d'attaque = tuile frontière la plus proche, bateau/nuke/navire vers la tuile frontière « du milieu » de la cible (`:911-1068`), retraite = dernière attaque, upgrade = première unité améliorable, delete = dernière unité. Les exécutions sont injectées **directement** (`game.addExecution(new AttackExecution(...))`), pas via des intents validés. Apparition : aléatoire par le moteur (`SpawnExecution` sans tuile, `:1169`).

**Architecture** : `OR/rl/train.py:64-87` : MLP ReLU + 3 têtes linéaires + valeur ; `play.py:35-43` déduit les tailles cachées des poids. v19 : `--hidden-sizes 512,512,256` (`OR/train_v19.slurm:39`). Cadence d'entraînement : 10 ticks/pas (`OR/rl/env.py:67`).

**Code nécessaire à l'inférence** : `rl/play.py` (Python : `torch`, `numpy`, `gymnasium` via `env.py`) + `rl/env_server.ts` (Node `tsx`, dépend du moteur TS du fork) ; ou `--mode server` + `rl/bot-rl.mjs` (Puppeteer sur le client web, 3 734 lignes, observation recalculée côté navigateur).

**Points de fragilité** :
- v19 a été entraîné sur la branche `v19-potential-shaping` (`OR/train_v19.slurm:26`), **absente** du clone ; ses options (`--opponents`) n'existent pas dans le `train.py` de `main` (`OR/rl/train.py:748-781`). Le code de `main` peut donc différer de celui qui a produit `v19b`.
- `OR/rl/log_training_obs.py:29` charge un modèle avec `obs_dim=80` (= 16 + 16×4, sans la distance) alors que `play.py` impose 96 : la dimension d'entrée de chaque fichier `.pt` est **à lire sur `backbone.0.weight`** avant tout usage.
- Fichiers `.pt` = pickle : `play.py:30` utilise déjà `torch.load(..., weights_only=True)`. Règle pour nous : ne charger qu'avec `weights_only=True`, dans un répertoire isolé et vide (§4).

---

## 2. Versions du moteur

| | Version | Ce qui est vérifiable |
|---|---|---|
| Nous | `db8bf7c4`, 2026-11-25 (#6500). Moteur réorganisé en paquets (`vendor/openfront-engine/packages/engine/src`) | Commit lu ; 1 seul commit dans le clone, donc **aucun `git log` comparatif possible** |
| djmango | Sous-module pointé sur `58c536b7a3c5…` (`OA/openfront.commit:1`) **du fork** `djmango/OpenFrontIO` (`OA/.gitmodules`). Oracle de parité « gelé » `0c4c7d7993c9` (`OA/scripts/ensure_parity_openfront.sh:7`), 107 commits avant `58c536b7` (`OA/docs/bot-ai-parity-rate/README.md:44-48`). Entraînement sur le **port Rust** (`native-engine` par défaut, `OA/rust/oftrain/Cargo.toml`) | `58c536b7` **absent** de notre clone (`git cat-file` échoue). Le port Rust n'est qu'approximativement conforme : le dépôt documente des écarts de parité (ordre des voisins, `OA/docs/bot-ai-parity-rate/README.md:28-48`) et une « parity ladder » (`OA/docs/PARITY_PLAYBOOK.md`) |
| josh-freeman | Fork TS dans `OR/src` ; dernier commit 2026-04-10 | Comparaison de fichiers possible (ci-dessous) |

Comparaison statique `OR/src/core` vs notre `packages/engine/src` (noms de fichiers relatifs) : 99 fichiers communs, **9 seulement identiques** ; 37 fichiers seulement chez eux (dont `configuration/DefaultConfig.ts`, `Schemas.ts`, `game/GameMap.ts` : déplacés ailleurs chez nous, non suivis), 26 seulement chez nous (dont `execution/DoomsdayClockExecution.ts`, `execution/SpawnTimerExecution.ts`, `execution/nation/*` nouveaux comportements de nations, `snapshot/*`). Plus gros écarts en lignes de diff : `NationStructureBehavior.ts` 1 759, `GameImpl.ts` 1 450, `NationNukeBehavior.ts` 1 355, `PlayerExecution.ts` 1 296, `AiAttackBehavior.ts` 1 248, `PlayerImpl.ts` 1 215, `AttackExecution.ts` 358. Une partie de ces lignes vient des changements de chemins d'import ; **la part sémantique (règles, valeurs de config, IA des nations) n'a pas été mesurée**.

djmango : `OA/bridge/play.ts:19-22` importe `DoomsdayClockExecution` et `SpawnTimerExecution`, présents chez nous et absents du fork josh-freeman : leur moteur est plus proche du nôtre que celui de josh-freeman. Écart réel `58c536b7` → `db8bf7c4` : **NON VÉRIFIÉ** (il faudrait récupérer les deux historiques, ce qui est un téléchargement).

Conséquence commune : les deux politiques ont été entraînées contre des IA de nations/bots **différentes** de celles de notre moteur ; tout résultat dans notre arène mesure aussi ce décalage de distribution, ce qui doit être écrit dans le rapport.

---

## 3. Voies d'intégration

Rappel de notre interface (lue) : `make_agent(spec, seed)` (`ofsi/rl2/league.py:91-100`) ; un agent expose `act(obs, st, costs, cands)` et renvoie au plus `S.M_SUB = 3` triplets `(type, pointeur_banque, indice_fraction)` (`ofsi/rl2/space.py:13-19, 51`, `ofsi/rl2/league.py:57-78`) ; `eval_big.play` crée `Session(20, horizon+50)` → **une décision tous les 20 ticks** (`ofsi/rl2/eval_big.py:96`, `ofsi/rl2/env2.py:39`) ; l'agent ne reçoit pas la session (`eval_big.py:140`). Les intents sont construits par `S.decode` à partir des candidats (`ofsi/rl2/env2.py:129-137`).

### 3(a) Construire leur observation sur NOTRE moteur, piloter leur politique dans NOTRE arène (`ext:`)

**Ce que l'adaptateur expose déjà** :

| Besoin | Disponible ? | Où |
|---|---|---|
| Mes tuiles, troupes, or, troupes max, unités par type, tick, W, H | oui | `adapter/state2.mts:20-35`, `st["map"]` |
| Mes attaques sortantes / entrantes (troupes, retraite) | oui (les **miennes** seulement) | `adapter/state2.mts:26-27` |
| Liste des joueurs : tuiles, troupes, relation, type, allié, traître, frontière commune, embargos, demandes, légalités diplomatiques | oui, **plafonnée** à 24 ou 64 (`maxPlayers`, `adapter/state2.mts:45`, `ofsi/client.py:60`) et triée par notre pertinence | `adapter/state2.mts:40-60` |
| Candidats légaux : tuiles de construction (16/type), bateau (24), nuke (16), unités, attaques, spawn (64) | oui | `ofsi/rl2/space.py:51`, `adapter/cands.mts`, `adapter/state2.mts:77-160` |
| Carte de propriété pleine résolution + terrain (bit terre, rivage, océan, magnitude) + retombées | oui **dans le démon**, via `viewer` (`init`/`owners`) | `adapter/viewer.mts:17, 103-108, 149` ; mais **désactivé avec `OFSI_FAST=view`** (`adapter/daemon.mts:189`) et non transmis à l'agent |
| Unités de tous les joueurs (propriétaire, tuile, niveau, troupes, santé, tuile cible, drapeaux) | oui, dans le flux `viewer frame` | `adapter/viewer.mts:79-80` |
| Grilles grossières moi/allié/ennemi, vues v4, unités navales visibles | oui | `adapter/views4.mts`, `adapter/daemon.mts:151-169` |

**Ce qui manque** :
- *josh-freeman* : (1) les pseudo-voisins `wilderness` (composantes de terre neutre adjacentes, taille BFS-3) et (2) la distance frontière-adversaire → centroïdes : calculables en Python à partir de `viewer owners` + terrain, mais l'agent n'a pas accès à la session ; (3) liste **complète** des joueurs vivants (pas de plafond) ; (4) `hasCoast` (dérivable du terrain) ; (5) `lastBuildResult` / `lastActionSucceeded` : à tenir dans l'état de l'agent ext (sémantique « dispatché », pas « accepté par le moteur ») ; (6) un **exécuteur** qui traduit leurs sorties vers nos candidats : attaque de joueur → `ATTACK_PLAYER` (le moteur choisit la tuile de départ, eux la tuile frontière la plus proche) ; attaque d'une composante `wilderness` précise → **non exprimable** (notre `ATTACK_NEUTRAL` n'a pas de pointeur, `space.py:41`) ; construction → choisir parmi nos 16 candidats avec une réimplémentation de leur heuristique de quantiles ; bateau/nuke/navire « vers la tuile frontière du milieu » → candidat le plus proche ; fractions 0,2…1,0 → notre grille v1 {0,05, 0,15, 0,30, 0,50, 0,80} (`space.py:15`) ne contient ni 0,4 ni 0,6 ni 1,0 (profil `fine` plus proche, jusqu'à 0,95) ; (7) cadence : eux 10 ticks et 1 action ; nous 20 ticks et ≤ 3 actions → soit 1 action/20 ticks (moitié moins de décisions), soit rendre `decide_every` paramétrable par bras (modification de `eval_big`).
- *djmango* : à peu près tout le reste : attaques de **tous** les joueurs avec tuile source ; demandes d'alliance sortantes, expiration d'alliance, cibles marquées, revenus troupes/or par joueur, doomsday ; bit de bonus de défense par tuile ; recharges silo/SAM, gares actives, destinations des navires marchands ; masques de légalité par (action, joueur), par région 8×8, par unité ; traduction région → tuile (leur `translate.rs`) ; contexte `action-outcome-v1` ; encodeur AE et politique 38,6 M réécrits en PyTorch ; slots statiques par partie ; foveation. Et un moyen de **valider** l'équivalence : sans exécuter leur binaire, aucune sortie de référence.

**Modifications de NOTRE code nécessaires** (interdites tant que l'évaluation tourne ; à faire sur une branche ensuite) : un préfixe `ext:` dans `make_agent` ; un accès de l'agent à des requêtes supplémentaires du démon (au minimum `viewer owners`/`init` sans `OFSI_FAST=view`, ou une commande dédiée en lecture seule) ; éventuellement `decide_every` par bras. L'adaptateur Node n'a besoin d'aucune règle de jeu nouvelle : uniquement des lectures.

**Effort et risque** (ESTIMÉ) :
- josh-freeman : 3 à 6 jours-personne (encodage 96 floats + wilderness/distance + exécuteur + tests unitaires sur états synthétiques + pilote). Risque de fidélité **moyen** : le réseau est simple, mais une part du comportement est dans l'exécuteur heuristique, réimplémenté par nous et contraint par nos candidats ; le bras doit s'appeler « AlphaFront-réimpl. OFSI », pas « AlphaFront ».
- djmango : 4 à 8 semaines-personne, risque de fidélité **élevé et non mesurable** (schéma v11 inconnu à HEAD, ~3 500 lignes de `policy.rs`, sémantique de légalité/snapping/contexte, encodage AE, pas de sortie de référence). Un écart silencieux d'une colonne ou d'un ordre de slots rend le résultat ininterprétable.

### 3(b) Faire jouer NOTRE agent dans LEUR moteur

- josh-freeman : leur serveur n'expose que l'observation 96 floats et des actions de haut niveau ; il faudrait porter `state2`/`cands`/`views4` sur leur fork (≈ avril 2026, API différente : 90/99 fichiers communs modifiés) → modification d'un programme AGPL ; et le résultat mesurerait une autre version des règles et des nations. Effort ESTIMÉ 1 à 3 semaines ; valeur faible (ce n'est pas le jeu que nous visons).
- djmango : il faudrait réimplémenter notre observation sur leur moteur Rust ou sur leur pont Node (`OA/bridge/`) au commit `58c536b7` du fork (non cloné), sans licence. Effort ESTIMÉ plusieurs semaines ; juridiquement bloqué (§4).
- Avantage unique de (b) : leur agent joue « chez lui » (pas de biais d'adaptation contre eux). Inconvénient : le moteur n'est pas le nôtre, donc le résultat ne dit rien de notre cible.

### 3(c) Ne rien intégrer

Coût nul. On perd une référence externe ; on peut néanmoins citer leurs résultats **déclarés** (non reproduits, non comparables : autres cartes, autres adversaires, autre moteur).

| Voie | josh-freeman | djmango |
|---|---|---|
| (a) | 3-6 j (ESTIMÉ), fidélité moyenne, faisable sans copier | 4-8 sem. (ESTIMÉ), fidélité non vérifiable |
| (b) | 1-3 sem. (ESTIMÉ), mesure un autre jeu | bloqué (licence) + plusieurs semaines |
| (c) | 0 | 0 |

---

## 4. Licences : ce qui reste possible sans copier

Faits lus : `OA/` n'a **aucun** fichier de licence (ni `LICENSE`, ni champ dans `pyproject.toml`) ; seule la fiche HF dit « MIT, matching djmango/openfront-ai » (`OA/docs/hf/openfront-rl/README.md:2, 110-112`). `OR/LICENSE` = AGPL-3.0 ; `OR/rl/push_to_hf.py:46` écrit `license: mit` dans la fiche HF des poids. Notre `vendor/openfront-engine/LICENSE` est lui-même AGPL-3.0 (le moteur officiel) : la contrainte « pas de code AGPL » vise donc le code des tiers, pas le moteur vendorisé déjà présent.

Ce qui reste faisable (avis technique, **pas un avis juridique**) :
1. **Poids MIT** : utilisables, avec attribution (fiche + licence MIT reproduites dans un `NOTICE` à côté des poids si on les versionne ; sinon ne pas les versionner et noter leur SHA-256).
2. **Réimplémentation propre** de l'encodage d'observation et de l'exécuteur à partir de la **spécification** (liste des features, normalisations, ordre, sémantique des actions), écrite avec notre propre code. Les faits (diviser les troupes par 1e5, 16 voisins triés terre d'abord) ne sont pas protégés ; le texte du code l'est. Pratique proposée : une personne rédige la spécification (ce document + une annexe), une autre code sans ouvrir `env_server.ts`/`env.py` ; pas de copier-coller, pas de traduction ligne à ligne. Pour djmango, la spécification publique (`DESIGN.md`, README, fiche HF) est **insuffisante** pour reproduire v11 au bit près : il faudrait lire `feat.rs`/`policy.rs`/`translate.rs` en détail, et réécrire un réseau dont les clés de poids doivent correspondre exactement ; le risque d'œuvre dérivée d'un code sans licence est alors réel → à éviter sans accord écrit de l'auteur.
3. **Exécution locale non modifiée d'un programme AGPL séparé** (josh-freeman) : l'AGPL n'impose rien à qui exécute le programme sans le modifier ni l'offrir sur un réseau. Un pont par processus séparé (JSON sur stdin/stdout ou HTTP) n'importe pas de code AGPL dans notre dépôt. Mais (i) il faudrait `npm install` dans leur dépôt (interdit en ce moment, et chaîne d'approvisionnement à isoler), (ii) ce programme pilote **son propre moteur**, pas le nôtre : c'est la voie (b), pas (a).
4. **Code djmango** : sans licence, ni copie, ni modification, ni redistribution ; même l'exécution locale de leurs binaires mérite un avis juridique (**NON VÉRIFIÉ**). Une demande de licence à l'auteur est l'option propre si l'on veut davantage.
5. **Sécurité des fichiers `.pt`** (josh-freeman : `best_model.pt`, `v19b/best_model.pt`) : pickle → `torch.load(path, map_location="cpu", weights_only=True)` uniquement, dans un répertoire neuf et vide, interpréteur lancé avec `python -I` depuis un autre répertoire ; refuser tout fichier qui échoue en `weights_only=True`. Les `.safetensors` (djmango) ne contiennent pas de code, mais leur métadonnée JSON reste une donnée non fiable.

---

## 5. Protocole d'évaluation équitable proposé

Cadre : `docs/PROTOCOLE_COMPARAISON.md` et la compétence d'intégrité (comparaison appariée, McNemar exact, Wilson, pré-enregistrement, puissance).

1. **Bras** : REF = notre champion courant (spec exacte, SHA-256 du checkpoint) ; EXT = `ext:alphafront:<sha>` (réimplémentation). Même git head, même machine, même `OFSI_OBS`, même horizon, mêmes options `OFSI_FAST`, `eval_big.py` lancé avec des arguments identiques puis `compare_big.py`.
2. **Mêmes parties** : même liste de specs (carte, bots, difficulté, `overtime`, `_seed`) pour les deux bras ; même règle de graine de décodage (`decode_seed`, mode `hash`, `ofsi/rl2/eval_big.py:187-193`) ; politiques **échantillonnées** (josh-freeman échantillonne déjà, `OR/rl/play.py:85-87`).
3. **Graines** : un bloc **neuf**, jamais 76 M, 77 M, ni ≥ 82 000 001 (ce qui exclut aussi 92 M et 93 M). Un grep de `docs/`, `perf/`, `benchmarks/`, `ofsi/`, `scripts/` ne trouve aucune trace des blocs 66 M, 67 M, 68 M, 69 M, 70 M, 71 M (ni de 63 M, 64 M) ; proposition : `--seed0 66000000`, **à confirmer dans le registre** avant usage (le grep n'est pas un registre). Un bloc distinct (ex. 67 M) sert au pilote, jamais réutilisé pour la confirmation.
4. **Cartes** : jamais GiantWorldMap, Australia, MiddleEast. Strate principale : cartes officielles représentatives (World, Europe, NorthAmerica, SouthAmerica, Asia, Africa), Medium, nombres de bots pré-déclarés. Strate de **contrôle de port** (descriptive, pas confirmatoire) : cartes de test du fork josh-freeman présentes aussi chez nous (`plains`, `big_plains`, `ocean_and_land`, `half_land_half_ocean` dans `vendor/openfront-engine/tests/testdata/maps`), Easy : si la réimplémentation y échoue grossièrement, le port est suspect avant toute conclusion de force.
5. **Apparitions appariées** : deux analyses pré-déclarées. (i) *Bout en bout* : chaque bras choisit son apparition (AlphaFront n'a pas de tête de spawn : on lui donne une règle fixe déclarée, ex. tirage uniforme parmi nos candidats `spawn` avec la graine de décodage). (ii) *Apparition contrôlée* : même apparition pour les deux bras via le mécanisme existant `switch:1:<agent_spawn>|<agent>` (`ofsi/rl2/eval_big.py:130-133`, `ofsi/rl2/eval_resume.py:89-93`) avec le même agent de spawn déterministe dans les deux bras ; vérifier sur le pilote que la tuile acceptée (`integrite.spawn_tile_accepted`) est identique paire par paire.
6. **Critère principal** : victoire officielle avant l'horizon ; McNemar exact bilatéral (`compare_big.mc`), α = 0,05. Secondaires (descriptifs sauf Holm) : survie, part de territoire (bootstrap apparié), rang. Wilson par bras, Newcombe pour la différence.
7. **Puissance** : `ofsi/rl2/power.py` ; d'après `docs/PROTOCOLE_COMPARAISON.md:40`, ≈ 112 paires pour +15 points et ≈ 249 pour +10 points (d = 0,30). Taille fixée avant le lancement.
8. **Intégrité** : pré-enregistrement JSON commité (SHA cité au JOURNAL) avant la première partie ; relire les sorties et compter (cartes, bots, graines) ; consigner `invalid_exec` du bras EXT (un taux élevé signale un défaut de traduction, pas une faiblesse stratégique) ; aucune partie de ce bloc ne sert ensuite à régler l'exécuteur ext.
9. **Calendrier** : rien avant la fin de l'évaluation en cours (machine occupée, arbre figé).

---

## 6. Recommandation

**Voie retenue : (a) pour josh-freeman, (c) pour djmango (révisable).**

- Pourquoi josh-freeman : spécification courte et entièrement lisible, réseau trivial, poids MIT, chargement `weights_only=True` déjà prévu par l'auteur ; la majorité des entrées existe déjà dans `state2` ; ce qui manque (wilderness, distance, liste complète des joueurs) se calcule en lecture seule depuis la carte de propriété que le démon sait déjà produire. Valeur : une référence externe **faible mais indépendante**, utile comme borne basse et comme test de notre arène. Effort ESTIMÉ 3-6 jours-personne.
- Pourquoi pas djmango maintenant : inférence publique uniquement en Rust+libtorch, schéma de poids v11 différent du code à HEAD, code sans licence, aucune sortie de référence ; effort ESTIMÉ 4-8 semaines pour un résultat dont la fidélité serait indémontrable.

**Premiers pas concrets** (après la fin de l'évaluation en cours, sur une branche dédiée) :
1. Dans un répertoire isolé hors dépôt, télécharger `best_model.pt` et `v19b/best_model.pt` ; `torch.load(weights_only=True)` ; noter SHA-256, clés, forme de `backbone.0.weight` (80 ou 96 entrées ?), tailles cachées. Ne rien versionner à ce stade.
2. Rédiger l'annexe de spécification (features 0-15, 5 features × 16 voisins, wilderness, tri, masques, exécuteur) **sans code** ; la faire relire.
3. Implémenter `ofsi/ext/alphafront.py` (code original) + une requête de démon en lecture seule pour la carte de propriété (ou réutiliser `viewer owners` hors `OFSI_FAST=view`) + préfixe `ext:` dans `make_agent` ; tests unitaires sur états synthétiques (tri, wilderness, distance, normalisations, masques).
4. Pilote sur cartes de contrôle (Easy, bloc de graines pilote) : vérifier `invalid_exec`, distribution des types d'action, absence de crash ; aucune conclusion de force.
5. Pré-enregistrer puis lancer la comparaison appariée du §5.
6. Pour djmango, contrôle bon marché avant toute décision : télécharger **seulement** `ppo_v11/manifest.json` et lire l'en-tête JSON de `latest.safetensors` (noms et formes des tenseurs, sans charger les poids) pour trancher 28/11 vs 30/12 et les dimensions réelles. Si l'on veut aller plus loin : demander une licence à l'auteur.

---

## 7. Ce qui n'est PAS vérifié

- Contenu réel des poids : aucun fichier HF téléchargé (ni `.pt`, ni `.safetensors`, ni `manifest.json`, ni `latest.state.json`). Dimension d'entrée de `best_model.pt` et de `v19b/best_model.pt`, tailles cachées, présence de métadonnées.
- Quelle mise à jour de `ppo_v11` est publiée (2561/étape 26 selon le README, 2486/étape 23 selon la fiche).
- Schéma exact de `ppo_v11` (28/11 annoncés vs 30/12 dans le code à HEAD ; valeurs `HIDDEN`, `GC`, `BLOCKS`… à l'époque de v11) ; commit du code correspondant.
- Incompatibilité de `webbot_export` avec v11 : déduite du code (chargement strict, autre architecture), non testée.
- Comportement de djmango sur une carte Normal plus grande que le budget 150×250 cellules.
- Différences de règles entre `58c536b7` (fork djmango) et `db8bf7c4` ; part sémantique des différences avec le fork josh-freeman (seule une comparaison de fichiers a été faite).
- Code exact de la branche `v19-potential-shaping` (absente du clone).
- Fidélité de l'observation recalculée par `bot-rl.mjs` (non lu en détail) par rapport à `env_server.ts`.
- `vecenv.rs` (sémantique succès/gaspillage du contexte récurrent djmango) : non lu en détail.
- Statut juridique de l'exécution locale du code djmango sans licence ; ce document n'est pas un avis juridique.
- Disponibilité du bloc de graines 66 M : seulement l'absence de trace par grep.
- Que `switch:1:…` place bien la décision d'apparition sur l'agent A (à vérifier sur le pilote).
- Tous les efforts (jours/semaines) sont des estimations.

---

## Addendum 2026-12-07 16:40 UTC : vérification directe des poids josh-freeman (relecteur principal)

- Téléchargés dans `/home/user/ext_refs/weights_josh/` (hors dépôt), depuis HF `mischievers/openfront-rl-agent` (licence MIT).
  - `best_model.pt` : SHA-256 `318595890c88c67d5b3bfd933e18f8b8615a88c188e84f7326af372ce7b820b1`, 1 820 277 octets.
  - `v19b/best_model.pt` : SHA-256 `27c58dc5395db5d91a4fa9bb7ce5f75ddd0262b0f6a50cdb816ba42918821868`, 1 820 437 octets.
- Les deux se chargent avec `torch.load(..., weights_only=True)` (aucun objet pickle arbitraire). Ce sont des state_dict bruts aux formes **identiques** :
  - `backbone` : Linear(96→512), Linear(512→512), Linear(512→256) ;
  - `action_type_head` : 17 sorties ;
  - `target_head` : 16 sorties (= max_neighbors) ;
  - `troop_head` : **5** sorties (5 niveaux de troupes, et non 3) ;
  - `value_head` : 1 sortie.
- `v19b/state.json` : update 1300, 21 299 200 pas, 6 604 épisodes, obs_dim 96, max_neighbors 16, hidden [512, 512, 256], difficulté **Easy**, 2 adversaires. Cartes d'entraînement : plains, big_plains, world, giantworldmap, ocean_and_land, half_land_half_ocean.
- **Conséquences pour le protocole :**
  1. Le niveau d'entraînement de cette référence est Easy avec 2 adversaires. La comparer seulement dans nos conditions (20/100 bots, nations) la placerait hors de sa distribution. Il faut au moins une strate « conditions de la référence » (Easy, 2 adversaires, plains/big_plains) en plus de nos conditions.
  2. GiantWorldMap a servi à leur entraînement. Elle reste une carte de confirmation réservée chez nous : ne pas l'utiliser.
  3. Toujours non vérifié : la sémantique exacte des 17 actions et des 96 entrées. Elle doit être rédigée depuis leur code (AGPL : on lit pour spécifier, on ne copie pas), puis testée sur des états connus avant tout match.
