# OFAL-lite : scanners d'invariants hors ligne (P0, audit R&D STR-075/076)

Date : 2026-12-03. Code : `ofsi/rl2/ofal/` (scanners.py = règles pures ; run.py = lecture et rapport ; test_ofal.py = tests ; naval_track_identity.py = test d'identité du suivi naval, seul script qui lance le moteur).
Sorties : `reports/ofal_lite/*.json` (`summary.json` contient les SHA-256 de toutes les entrées lues).
Légende : **[M]** mesuré par ces scanners sur les fichiers cités ; **[F]** fait lu dans le code ou un document ; **[H]** hypothèse.

## 0. Reproduire

```
nice -n 19 python3 -m pytest -q ofsi/rl2/ofal/test_ofal.py                 # 17 tests, < 5 s, sans moteur
nice -n 19 python -m ofsi.rl2.ofal.run --out reports/ofal_lite --data-root <depot>/data   # ≈ 10 s, sans moteur, lecture seule
```

Entrées lues (lecture seule) : 58 benchmarks `benchmarks/*.json` au format `eval_big` (avec `exec_n` et `ledger`), dont sel74 (`sel74_v5_n108`, `sel74_e08_maskstop1_n108` = e08 corrigé, `sel74_e08_maskstop0_n108` = e08 ancien) ; trajectoires `reports/diag_revenus/{runs,probe_apparition}`, `reports/diag_morts/*.json` et `traces150/`, `reports/diag_composantes/runs/*.json.gz` ; shards `data/{dagger_spawn_it1, dagger_spawn_it2, dagger_v5_it1, dagger_v5_it2, spawn_v5, demos_v5}/*.npz`.
Aucune écriture dans `runs/`, `data/` ou `benchmarks/`.

## 1. Les scanners

Chaque scanner renvoie le même format JSON : `scanner, entree, regle, seuil, n_unites, n_anomalies, anomalies[], stats, limites`. Chacun a au moins un test avec défaut injecté et un témoin sans défaut (`test_ofal.py`).

| Id | Entrée | Règle | Seuil | Test (défaut injecté / témoin) |
|---|---|---|---|---|
| A (bench) | `exec_n`, `ledger`, `spawn`, `trace` d'une partie `eval_big` | identité comptable [F] `eval_big.py:131-158`, `env2.py:131-134` : `extras_apparition = exec_n − 1 (SPAWN) − Σ ledger.selectionnees_ledger − ordres de la dernière décision (si mort)` | extras > 0 | partie avec 2 extras / partie propre ; identité incohérente (< 0) signalée à part |
| A (traj) | trajectoires par décision avec `acts` | ordres autres que SPAWN/STOP à une décision `spawnPhase` | > 0 | idem |
| A+B (shard) | `.npz` de `collect_v2.py` | ligne d'apparition = masque de types {SPAWN} seul ; pour les étiquettes (`types`) et les exécutions (`x_types`) : type hors masque, SPAWN en double, pointeur hors masque de pointeurs (bits `np.packbits` gros-boutistes), ordre après STOP | > 0 | ligne avec EMBARGO_ALL_ON hors masque, pointeur hors masque, double SPAWN / ligne légale |
| B (bench) | `invalid_exec`, ledger | ordres exécutés dont le décodage a échoué (`invalid_exec`) | > 0 | |
| B (trace) | `traces150` (masque de types par décision) | type émis hors du masque, par phase | > 0 | type hors masque / type dans le masque |
| C | ledgers sel74 ; shards | types jamais émis par agent ; différences entre agents ; types légaux jamais étiquetés, types jamais légaux | — (inventaire) | agent sans un type / agents identiques |
| D | ledgers | part non attribuable = (exécutées − acceptées − rejetées)/exécutées ≥ 0,5 ; pour ATTACK_* : `efficaces > acceptees` | 0,5 | ledger fabriqué avec efficaces > acceptées / ledger cohérent |
| E | séries d'états par décision (`fin_trace`, trajectoires) | E1 : tuiles ≤ 1 ET troupes/maxTroops ≥ 0,9 ; E2 : or ≥ 500 000 pendant ≥ 10 décisions sans ordre de dépense (BUILD_/UPGRADE/NUKE_/DONATE_GOLD) ; E3 : ≥ 1 port et 0 navire de commerce pendant ≥ 10 décisions | voir règle | série 1 tuile / 95 % ; témoin 1 tuile / 50 % ; or dépensé |
| F (bench) | ledger + `fin_trace` | F1 : acceptées ≤ exécutées ≤ sélectionnées ; F2 : type vu dans la trace mais compte ledger inférieur ; F3 : unité observée sans aucun ordre accepté qui la produise | > 0 | ledger incohérent / cohérent |
| F (traj) | `trajectoire.acts` + `resultat.ledger` | comptes par type trajectoire ≠ ledger | ≠ | |
| F (shard src0) | `types` vs `x_types` sur les lignes jouées par le professeur | divergence étiquette/exécution | > 0 | |
| F (auto-embargo) | `player_feat[:, :, 17]` (= embargoedByMe) des shards | moyenne de embargoedByMe sur les joueurs listés aux décisions 1–10 | ≥ 0,9 avec ≥ 20 joueurs listés | épisode embargo total / témoin |

Test de régression sur données réelles : `test_sel74_spawn_identity` (v5 : 0 partie avec extras, e08 corrigé : 0, e08 ancien : 108).

## 2. Résultats (chiffres bruts, [M])

### A. Ordres autres que SPAWN à la décision d'apparition

- **Benchmarks (58 fichiers)** : 29/58 sans aucun extra (tous les professeurs : v2, v4, v5, v6, « hier », `switch` partant de v5, et e08 corrigé 0/108). Identité comptable : 0 incohérence sur les 58 fichiers.
- **sel74** : e08 ancien 108/108 parties avec exactement 2 extras ; e08 corrigé 0/108 ; v5 0/108.
- **NOUVEAU — benchmarks neuronaux antérieurs à MASKSTOP** (le journal qualifiait ce point de « non mesuré ») : 2 ordres parasites dans 26–28 parties sur 30 pour chaque fichier, par exemple `sel_sg_it1_e08` 26/30, `sel_sg_it1_e05` 28/30, `long_ppo_d3` 26/30, `sel_dagger2_e05` 27/30, `spawn_dagger3_sg` 28/30, `confirm_bcv5_final` 63/66, `deaths_bc_v3b` 18/18, `world_*`/`worldfull_*` 2/6. Distribution toujours {0, 2} : jamais 1 extra. Dans chaque fichier, les 2 à 4 parties propres sont celles d'indice le plus bas (première partie de chaque processus). Les TYPES des extras ne sont pas identifiables dans ces benchmarks (aucune trace d'apparition) ; dans les 26 parties vérifiées, `invalid_exec = 1` coïncide avec les parties à extras.
- **Trajectoires** : `diag_revenus/runs` 18/54 (séquence unique `SPAWN, EMBARGO_ALL_ON, ALLY_EXTEND`) ; `probe_apparition` 90/90 (même séquence) ; `traces150` 8/16 (même séquence).

### B. Types émis alors que le masque les interdit

- `traces150` : 2 346 décisions, 16 violations, **toutes à l'apparition** : EMBARGO_ALL_ON exécuté 8, ALLY_EXTEND non décodable 8. Aucune violation hors apparition.
- sel74 `invalid_exec` : e08 ancien 108/108 parties ; e08 corrigé 1 partie (bg74000061, EMOJI hors de `EMOJI_IDX` : défaut connu) ; v5 0.
- **Shards** : étiquettes du professeur : 0 violation dans les 6 dossiers. Exécutions de l'élève (`x_types`) : violations seulement sur les lignes d'apparition (`dagger_spawn_it1` 37 violations sur 19 lignes ; `dagger_v5_it2` 50 sur 25 lignes, **dont 3 SPAWN en double** : un second SPAWN tiré dans les sous-actions 2–3, possible car MASKSTOP=0 tire uniformément parmi les 32 types [F] `model.py:157`). Hors apparition : 0. `dagger_v5_it1` n'a pas de `x_types` (schéma 1) : non vérifiable. `demos_v5` et `spawn_v5` : 0.
- F src0 (lignes jouées par le professeur) : exécution = étiquette sur 15 014 (`dagger_spawn_it1`), 15 052 (`dagger_v5_it2`) et 1 165 (`dagger_spawn_it2`) lignes : 0 divergence.

### C. Couverture des types (sel74, hors apparition)

- v5 : 11 types (12 avec SPAWN) ; e08 corrigé : 18 (19) ; e08 ancien : 15.
- Émis par e08 corrigé mais jamais par v5 : CANCEL_BOAT (3), DELETE_UNIT (13), DONATE_GOLD (4), DONATE_TROOPS (1), EMBARGO_OFF (10), EMBARGO_ALL_ON (2), EMOJI (1).
- **Jamais émis par aucun des trois** : BUILD_SAM Launcher, NUKE_Hydrogen Bomb, NUKE_MIRV, BUILD_Warship, MOVE_WARSHIPS, CANCEL_ATTACK, ALLY_REJECT, ALLY_EXTEND, ALLY_BREAK, TARGET_PLAYER, EMBARGO_ON, EMBARGO_ALL_OFF.
- Comptes émis (v5) : ATTACK_NEUTRAL 17 105, ATTACK_PLAYER 16 958, BUILD_City 13 456, ALLY_REQUEST 9 782, BOAT 8 845, BUILD_Defense Post 2 736, UPGRADE 1 116, BUILD_Factory 580, BUILD_Port 333, NUKE_Atom Bomb 189, BUILD_Missile Silo 4.
  (e08 corrigé) : ATTACK_PLAYER 16 547, ATTACK_NEUTRAL 13 110, BUILD_City 10 215, ALLY_REQUEST 8 472, BOAT 6 919, BUILD_Defense Post 1 991, BUILD_Factory 385, BUILD_Port 381, UPGRADE 220, NUKE_Atom Bomb 131, DELETE_UNIT 13, EMBARGO_OFF 10, DONATE_GOLD 4, CANCEL_BOAT 3, EMBARGO_ALL_ON 2, DONATE_TROOPS 1, BUILD_Missile Silo 1, EMOJI 1.
- Acceptations (proxy du ledger, exécutées/acceptées/rejetées) : v5 BOAT 8 845/2 160/6 661, City 13 456/12 960/492, Atom 189/179/10 ; e08 corrigé Atom 131/57/73, DELETE_UNIT 13/0/13, CANCEL_BOAT 3/0/3.
- Shards : MOVE_WARSHIPS et NUKE_MIRV ne sont **jamais légaux** (masque) dans les shards DAgger ; détail par dossier dans `C_couverture_shards.json`.

### D. Acceptation ou effet non attribuable

- **NOUVEAU (défaut de définition)** : pour ATTACK_*, `efficaces` dépasse largement `acceptees` : v5 ATTACK_PLAYER 14 735 efficaces pour 4 825 acceptées, ATTACK_NEUTRAL 11 528 pour 4 286 ; e08 corrigé 14 705 pour 4 668 et 8 865 pour 2 579 ; e08 ancien 8 188 pour 3 043 et 5 329 pour 1 547. Couples (partie, type d'attaque) concernés : v5 215/216, e08 corrigé 213/216, e08 ancien 209/216.
  Cause lue dans le code [F] : `_effective` d'une attaque (`action_ledger.py:38-40, 92`) teste seulement « tuiles(t+12) > tuiles(t) », sans exiger l'acceptation et sans consommer de crédit : un même gain de tuiles rend « efficaces » tous les ordres d'attaque de la fenêtre. Le taux « efficaces » des attaques n'est donc pas une mesure d'efficacité par ordre.
- ALLY_REQUEST : 100 % non attribuable (structurel : l'acceptation n'est pas observable par ordre) ; EMBARGO_ALL_ON : 2/2 non attribuables (e08).
- Hors ledger, ordres de la dernière décision avant la mort : v5 8, e08 corrigé 23, e08 ancien 37.

### E. États absurdes

- sel74 (`fin_trace` = 14 dernières décisions des parties perdues par la mort ; v5 15 séries, e08 corrigé 25, e08 ancien 63) :
  - **E1 (1 tuile, réserve ≥ 90 %)** : e08 corrigé bg74000001 (connu), **bg74000008, bg74000015, bg74000058 (NOUVEAUX)** ; e08 ancien bg74000005 ; **v5 bg74000043 (NOUVEAU : le professeur aussi, ratio 1,0)**.
  - **Coïncidence** : bg74000015 et bg74000058 sont exactement les 2 parties où e08 corrigé émet EMBARGO_ALL_ON (journal ligne 1320). Lien causal non établi [H].
  - bg74000008 : or > 1 M à 1 tuile, troupes 101 911/102 000, 3 transports, des UPGRADE qui dépensent ≈ 498 k ; bg74000058 : or ≈ 1,0 M, UPGRADE. bg74000001 et bg74000015 : 3 transports (plafond `boatMaxNumber` = 3 : BOAT masqué [F] `space.py:157`).
  - E2 (or non dépensé) : e08 corrigé 1 série. E3 (port sans navire de commerce ≥ 10 décisions) : e08 ancien 21/63, e08 corrigé 1/25 (bg74000070), v5 0/15 — cohérent avec l'embargo parasite d'e08 ancien.
- Trajectoires : `diag_morts` 109 séries (E1 3, E2 47, E3 99), dont `rng_e08_17_s2` **65 décisions** en E1 (ratio max 0,9991) ; `diag_composantes` 105 (E1 5, E2 24, E3 105 : toutes les séries de la composante 11 à k250 passent 10 décisions en E1, ratio 0,979–0,987) ; `diag_revenus/runs` 54 (E2 25, E3 46, E1 0).

### F. Divergences ledger / observations

- F1 (incohérence interne) : 0. F2 : 0.
- F3 (unité observée sans ordre accepté qui la produise) : v5 4 (SAM Launcher 2, Missile Silo 1, Factory 1), e08 corrigé 3, e08 ancien 4. Explication la plus simple : unité capturée (ou acceptée avant la fenêtre) [H].
- Trajectoires contre ledger : `diag_morts` 0/109 divergences, `diag_composantes` 0/105 (témoin).
- **NOUVEAU — auto-embargo dans les shards DAgger** (moyenne de embargoedByMe ≥ 0,9 aux décisions 1–10) :
  - `dagger_spawn_it1` (élève spawn_e07, β = 0,5) : **0/44 épisodes**. 19/44 apparitions jouées par l'élève portent chacune 2 parasites, de séquences variées, mais **aucun** EMBARGO_ALL_ON à l'apparition ; EMBARGO_ALL_ON n'apparaît qu'en cours de partie, 2 fois (épisode 71200021 étape 892, épisode 71200042 étape 775).
  - `dagger_v5_it2` : 1/47 (épisode 61200029, 0,991) ; EMBARGO_ALL_ON à l'apparition 2 fois (61200029 et 61200012 ; ce dernier reste à 0,125). 25/47 épisodes avec parasites.
  - `dagger_v5_it1` : 0/48 (pas de `x_types`) ; `demos_v5` 0/81 ; `dagger_spawn_it2` (1 shard au moment du scan) 0/3, 0 parasite.
  - Conséquence : la prémisse « `dagger_spawn_it1` collecté sous embargo » (`JOURNAL.md:1299`, `AUDIT_R&D_STR075_076.md:166,196,239`) **n'est pas confirmée par les données**. Les apparitions jouées par l'élève contiennent bien des ordres parasites (hors masque), mais pas l'embargo total. Voir `docs/OFAL_REGISTRE.md`, R-09.

## 3. Test d'identité OFSI_NAVAL_TRACK (profil v3)

[M] `reports/ofal_lite/naval_track_identity.json` : **IDENTIQUE** sur Britannia, 20 bots, Medium, graine `ofalnav1`, 150 décisions (professeur v5, graine 1). A (suivi OFF, professeur) contre B (suivi ON, mêmes actions) : empreinte sha256 du snapshot COMPLET du moteur, hash de l'observation v3 et tick identiques à chaque décision ; décisions du professeur interrogé en B identiques à A. Témoin positif A2 (OFF, rejeu) identique à A ; témoin négatif C (un tick moteur injecté à la décision 30) détecté à la décision 30. Non-vacuité : le suivi a vu 3 transports partir (`started` 3, 149 appels) ; **aucun n'est arrivé** dans l'horizon (`done` 0) : la branche « arrivée » du suivi n'est pas couverte. Une seule partie, une carte.
Défaut corrigé en route : la première version rejouait des actions arrondies à 1e-9 (paramètre flottant du professeur) ; le témoin positif OFF/OFF divergeait alors dès la décision 3, ce qui a révélé le défaut du script (pas du moteur).
Lecture du code [F] : le suivi n'appelle que des commandes de lecture de l'adaptateur (`boat_track`, `adapter/views4.mts:141-182`, état gardé dans une WeakMap) après `step_state` (`env2.py:138`) ; il ne modifie ni les intents ni l'observation v3 (`naval_log` n'est pas lu par `build_obs`).

## 4. Anomalies nouvelles et anomalies connues

| Anomalie | Statut |
|---|---|
| e08 ancien : 2 parasites à l'apparition, 108/108 ; EMBARGO_ALL_ON à l'apparition dans les trajectoires | connue (DIAGNOSTIC_REVENUS) ; recomptée |
| 2 parasites dans 26–28/30 parties de TOUS les benchmarks neuronaux pré-MASKSTOP | **nouvelle** (mesure) |
| SPAWN en double à l'apparition (3 lignes de `dagger_v5_it2`) | **nouvelle** |
| `dagger_spawn_it1` : pas d'auto-embargo (0/44) | **nouvelle** ; contredit une prémisse |
| efficacité des attaques créditée sans acceptation | **nouvelle** (défaut de définition du ledger) |
| E1 chez v5 (bg74000043) et 3 nouveaux cas e08 corrigé (008, 015, 058) | **nouveaux** |
| 015 et 058 = les deux parties à EMBARGO_ALL_ON | **coïncidence nouvelle** (non causale à ce stade) |
| E1 prolongé dans les rejeux (`rng_e08_17_s2` 65 décisions) | **nouveau** (non relevé dans le journal) |
| EMOJI hors `EMOJI_IDX` (bg74000061) | connue |
| MOVE_WARSHIPS et MIRV jamais légaux dans les données DAgger | nouveau constat d'inventaire |

## 5. Limites

- « Acceptée » reste un proxy (crédit d'état dans 3 décisions), pas un retour du moteur. D mesure la définition du ledger, pas le moteur.
- `fin_trace` ne couvre que les 14 dernières décisions des parties perdues par la mort : E2 et E3 sont bornés à cette fenêtre, et les parties gagnées ou en temps écoulé ne sont pas scannées.
- Les types des parasites restent inconnus pour les benchmarks sans trace d'apparition.
- Les seuils E (90 %, 500 000 d'or, 10 décisions) sont des choix de cet audit, pas des constantes du jeu ; ils sont paramétrables et enregistrés dans chaque sortie.
- `dagger_spawn_it2` était en cours de collecte (1 shard) : le relancer quand la collecte sera finie.
