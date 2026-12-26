# Diagnostic hors ligne : perte et précision de l'imitation PAR TYPE d'action (it2, it2b, e08)

Date : 2026-12-04. Branche `main-vl3jm6`. Script : `ofsi/rl2/diag_bc_par_type.py` (tests : `ofsi/rl2/test_diag_bc_par_type.py`, 5/5). Données brutes : `reports/diag_bc_par_type/{it2,it2b,e08}.json`.
Aucun code existant, aucun `runs/`, `data/`, `benchmarks/` n'a été modifié ; aucune partie jouée (pas de moteur) ; rien commité ni envoyé.

## 0. Réponse courte

**Question** : la sous-émission en jeu de UPGRADE / BUILD_City / NUKE / ATTACK_PLAYER est-elle déjà visible hors ligne dans l'imitation sur les états de validation ?

**Réponse mesurée : en grande partie NON pour BUILD_City et ATTACK_PLAYER, PARTIELLEMENT pour UPGRADE, NON CONCLUANT pour NUKE.**

- BUILD_City et ATTACK_PLAYER : sur les états de validation (états du professeur / DAgger, donc sans dérive de l'élève), l'élève échantillonné émet ces types à **1,00 fois** la fréquence du professeur (it2 : 1,00 [0,99 ; 1,01] et 1,00 [0,99 ; 1,00] ; it2b : 1,05 et 0,95 ; e08 : 1,01 et 0,99). En jeu, le même élève émet **0,78 à 0,81** (BUILD_City) et **0,88 à 1,04** (ATTACK_PLAYER) fois le débit par pas de v5 (0,66 à 0,73 et 0,75 à 0,89 en comptes bruts). Le déficit en jeu n'est donc pas lisible dans les probabilités de type apprises hors ligne.
- UPGRADE : déficit hors ligne modeste et incertain (rapport échantillonné 0,75 [0,48 ; 1,33] it2, 0,77 [0,67 ; 1,06] it2b, 1,09 [0,35 ; 1,76] e08 ; masse prédite / fréquence du professeur 0,84, 0,84, 1,05), très loin du rapport en jeu (0,23, 0,15, 0,24 par pas). En revanche l'imitation de UPGRADE est visiblement plus faible que celle des autres types hors ligne (NLL du type 0,9 à 1,7 contre 0,10 à 0,23 pour ATTACK_PLAYER ; écart train/validation marqué : NLL 0,60 contre 1,68 pour it2, 0,73 contre 1,12 pour it2b, 0,78 contre 1,85 pour e08).
- NUKE : 13 / 43 / 31 lignes de validation seulement (quelques parties). Hors ligne l'élève ne place JAMAIS NUKE en tête (top-1 = 0 %), NLL du type 4,0 à 4,7, probabilité moyenne du bon type 0,01 à 0,05 : l'imitation de NUKE est quasi nulle, mais le rapport d'émission échantillonné est statistiquement indéterminé (0,23 à 1,23, IC95 % [0,10 ; 3,0]) et le glouton en émet 0. On ne peut donc ni confirmer ni exclure hors ligne le rapport 0,29 à 0,35 vu en jeu.
- L'écart entre « calibré hors ligne » et « sous-émet en jeu » désigne la boucle fermée (distribution d'états de l'élève, effets cumulatifs) comme lieu probable du déficit, **à confirmer** : cela n'a pas été testé directement (hypothèses en §4). Cadre de limites en §5 : validation = 30 à 35 parties de jeu seulement.

## 1. Méthode et vérifications

- **Découpage fidèle** : le script importe `pretrain.Data` (seed 0, `val_frac` 0,15, découpage par épisode) sur les mêmes motifs de données que l'entraînement. Hash de validation `val_eps_sha256` :
  - it2 (`data/agg_v5_it5/*.npz`) : `15d120ca…c8ae8bc3` **identique** à `runs/bc_v5_spawn_it2/pretrain_report.json` ; 23 136 décisions de validation (identique au rapport).
  - it2b (`data/agg_v5_it5b/*.npz`) : `9139fbff…841366` **identique** à `runs/bc_v5_spawn_it2b/pretrain_report.json` ; 22 449 décisions (identique).
  - e08 (`runs/_snap/spawn_it1_e08.pt` = `runs/bc_v5_spawn_it1/ckpt_e08.pt`, SHA `d2eb2767…`) : entraîné sur `data/agg_v5_it4/*.npz` (`perf/run_bc_spawn_it1.sh`). **Aucun `pretrain_report.json` n'existe** pour ce run (interrompu après l'époque 8) : hash non comparable (calculé : `faa97096…47378`, 152 816 décisions comme le journal). Vérification de remplacement : la NLL de validation recalculée (1,974825174) égale celle enregistrée dans le checkpoint (`pretrain.val` = 1,974825180) à 1e-8 près, ce qui n'arriverait pas avec un autre découpage.
- **Reproduction de la perte** : NLL de validation recalculée par le script (teacher forcing, `model.act(o, actions=...)`, poids EMA du checkpoint) : it2 1,763716185 (rapport : 1,763716172), it2b 1,916002367 (1,916002347), e08 1,974825175 (1,974825180). Le script reproduit donc la perte d'entraînement/validation de `pretrain.py` au chiffre près.
- **Contrôles internes** : les probabilités de type au sous-pas 0 recalculées avec les masques de `PolicyV2.act` coïncident avec `type_probs0` du modèle (écart max < 1e-7) ; type + pointeur + paramètre recalculés = `logp` du modèle (écart max 3e-5).
- **Drapeaux** : `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share`, `OFSI_PARAMMASK=1`, `OFSI_MASKSTOP=1` (défauts conservés), `PACKENC=1`, `FASTINF=1`, CPU, 3 fils. Les checkpoints sont chargés par `ckpt.load` + `ckpt.build_model` (poids = EMA 0,999). Remarque : e08 a été entraîné avant PARAMMASK/MASKSTOP ; la perte recalculée avec les défauts actuels coïncide quand même à 1e-8.
- **Trois lectures par modèle** sur TOUTES les décisions de validation : (A) teacher forcing, par type du professeur, sous-pas 0 puis sous-pas 1 et 2 (le sous-pas k n'est évalué que si aucun STOP aux sous-pas précédents, règle de `PolicyV2.act`) ; (B) fréquences prédites : masse de probabilité moyenne (= fréquence d'échantillonnage attendue sous préfixe forcé) et fréquence argmax ; (C) lecture LIBRE sans teacher forcing sur les mêmes états : `model.act(o)` échantillonné (type, pointeur, paramètre tirés, comme `NeuralAgent`) pour 2 graines (0 et 1) et glouton, nombre de décisions contenant le type pour 1000 décisions rapporté à celui du professeur. IC95 % : bootstrap par épisode (400 rééchantillonnages) ; décisions d'un épisode non indépendantes.
- Un sous-échantillon de 20 000 décisions d'entraînement (graine 1) est évalué de la même façon (écart entraînement/validation).
- **Déterminisme** : le script a été exécuté deux fois en entier (graines fixes, 3 fils) ; les JSON sont identiques (0 différence numérique hors le champ `info.n_episodes_val_de_jeu`, corrigé entre les deux exécutions : 30 / 30 / 35 parties de jeu en validation pour it2 / it2b / e08).

## 2. FAITS MESURÉS

### 2.1 Recette et données d'entraînement (lecture du code et des shards)

- **Pondération de classes : aucune.** `pretrain.py` : `bc = -(logp * w).sum() / w.sum()` ; `logp` = somme sur les ≤ 3 sous-pas de (type + pointeur si le type en a un + paramètre si le type en a un) ; `w = 1,0` partout (`--loser-weight 1.0` : `w_ep = where(win==1, 1.0, loser_weight)` = 1 pour toute décision ; `--dagger-uniform` non utilisé ; `--outcome-unknown-weight` absent donc poids 1). Pas de perte focale, pas de poids par type. Chaque décision pèse 1 ; un type rare ne pèse que par sa fréquence.
- **Pas de sur-échantillonnage `--oversample`** (facteur max mesuré = 1,0 pour les trois jeux). MAIS les états d'apparition `spawn_v5` (3 000 états, une ligne par épisode, `SPAWN`) sont **dupliqués par liens symboliques** `spawn_x1..x5` dans `agg_v5_it5` (it2) et `agg_v5_it4` (e08) : 5 copies, présentes AUSSI en validation (validation gonflée, avertissement de `pretrain.py`). it2b : 1 copie (`spawn_v5`). Part des lignes SPAWN : it2 12 705 / 159 948 (7,9 %) au train ; e08 12 760 / 128 034 (10,0 %) ; it2b 2 556 / 88 214 (2,9 %).
- **Entraînement** (identique pour les trois : `--epochs 12 --loser-weight 1.0 --ema 0.999 --save-every-epoch --allow-unknown-provenance --patience 4`, AdamW lr 3e-4, wd 1e-4, lot 256, ≈ 625 / 345 / 500 pas par époque) : it2 et it2b ont fait 12 époques (checkpoint = `ckpt_e11`, la validation baissait encore : 1,7789 → 1,7637 et 1,9652 → 1,9160 aux deux dernières époques ; patience jamais déclenchée) ; e08 = époque 8 d'un run interrompu (val 2,032 → 1,975 aux époques 7 → 8). Aucun des trois n'a convergé au sens de la validation.
- **Composition (professeur, pour 1000 décisions, lignes d'entraînement)** et nombre d'épisodes de JEU (une ligne SPAWN = un « épisode » d'une ligne, qui dilue le tirage de validation par épisode) :

| donnée | lignes train | lignes val | épisodes (tous) | épisodes de jeu train / val | UPGRADE | BUILD_City | NUKE | ATTACK_PLAYER | ATTACK_NEUTRAL | BOAT | SPAWN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| it2 | 159948 | 23136 | 3261 | 231 / 30 | 11.5 | 91.8 | 1.4 | 184.4 | 158.9 | 70.5 | 80.9 |
| it2b | 88214 | 22449 | 3166 | 136 / 30 | 10.3 | 95.7 | 1.2 | 193.5 | 167.2 | 74.3 | 30.5 |
| e08 | 128034 | 24782 | 3220 | 185 / 35 | 7.9 | 88.6 | 1.0 | 183.0 | 157.5 | 67.2 | 101.1 |

  Lecture : dans les trois jeux, UPGRADE ≈ 0,8 à 1,2 % des décisions (908 à 1 844 décisions d'entraînement), NUKE ≈ 0,1 % (108 à 224 décisions), BUILD_City ≈ 9 à 10 %, ATTACK_PLAYER ≈ 18 à 19 %. Le professeur émet STOP au sous-pas 0 dans 37,9 à 41,1 % des décisions (SPAWN : 3 à 10 % des lignes). **La validation compte seulement 30 (it2, it2b) et 35 (e08) parties de jeu** (≈ 21 000 à 22 500 lignes de jeu) : tirage par épisode sur 3 000 apparitions + 170 à 260 parties.
- **Couverture temporelle** : tous les shards s'arrêtent à `max-steps 1000` (indice de décision max 999 ; 8 à 30 parties par collecte DAgger finissent en `timeout`). En jeu (sel75), 61 des 108 parties de v5 dépassent 1 000 pas (médiane 1 097,5 ; 16,5 % de ses décisions ont un indice ≥ 1 000) ; chez les élèves : 39 à 45 parties > 1 000 pas (12,4 à 14,2 % des décisions). **Aucune étiquette du professeur n'existe pour un indice ≥ 1 000.** Les taux d'étiquettes UPGRADE/NUKE croissent avec l'indice dans les données (pour 1000 décisions, it2, entraînement) :

| tranche de pas | n lignes train | UPGRADE | BUILD_City | NUKE_Atom Bomb | ATTACK_PLAYER | ATTACK_NEUTRAL | BOAT |
|---|---:|---:|---:|---:|---:|---:|---:|
| [0,1) | 12936 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| [1,100) | 22833 | 0.0 | 13.2 | 0.0 | 371.9 | 200.8 | 21.0 |
| [100,250) | 33870 | 1.9 | 45.1 | 0.0 | 193.6 | 145.6 | 42.2 |
| [250,500) | 46749 | 12.8 | 126.5 | 1.0 | 208.1 | 155.5 | 77.8 |
| [500,750) | 26892 | 24.2 | 165.1 | 3.8 | 112.0 | 195.6 | 121.7 |
| [750,1000) | 16668 | 31.7 | 149.6 | 4.4 | 102.8 | 202.4 | 147.5 |

- **Cartes** : les collectes DAgger (`meta_*.json`) couvrent World, Europe, NorthAmerica, Africa, Britannia, Oceania, Iceland, BlackSea, Caucasus, Canada ; l'évaluation sel75 est jouée sur Europe, NorthAmerica et **Asia**, absente de ces méta-données (la liste des cartes de `demos_v5` n'a pas été retrouvée).
- Groupes de shards (it2, lignes d'entraînement, étiquettes pour 1000 décisions) :

| groupe de shards | lignes train | UPGRADE | BUILD_City | NUKE | ATTACK_PLAYER |
|---|---:|---:|---:|---:|---:|
| dagger_spawn_it2 | 55374 | 15.0 | 108.2 | 1.8 | 198.5 |
| dagger_v5_it1 | 23521 | 17.8 | 86.6 | 2.0 | 192.6 |
| dagger_v5_it2 | 28682 | 9.8 | 106.5 | 1.1 | 202.0 |
| demos_v5 | 39666 | 7.9 | 90.6 | 1.2 | 206.3 |
| spawn_v5 | 12705 | 0.0 | 0.0 | 0.0 | 0.0 |

### 2.2 Indicateurs clés (types prioritaires, tous sous-pas confondus, validation)

« Masse prédite / fréq. prof. » = somme des probabilités prédites sur les lignes vivantes ÷ nombre d'étiquettes du type : 1 = calibré en moyenne. « Ratio échantillonné » : lecture libre, nombre de décisions de validation contenant le type émis par l'élève (graine 0) ÷ celui du professeur. « En jeu » : exécutions du ledger sel75 (108 parties) par 1000 pas de décision, rapportées à v5, puis (entre parenthèses) rapport des comptes bruts (403/2073 pour UPGRADE it2, etc.).

| ckpt | type | n val. (tous sous-pas) | NLL type | top-1 | p̄ correct | masse prédite / fréq. prof. | ratio échantillonné offline / prof. [IC95 %] | ratio glouton offline | **en jeu : élève / v5 par pas** (brut) |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| it2 | UPGRADE | 93 | 1.34 | 63.4 % | 0.498 | 0.84 | 0.75 [0.48 ; 1.33] | 0.78 | 0.23 (0.19) |
| it2 | BUILD_City | 2447 | 0.27 | 98.4 % | 0.789 | 1.02 | 1.00 [0.99 ; 1.01] | 1.01 | 0.78 (0.66) |
| it2 | NUKE_Atom Bomb | 13 | 3.96 | 0.0 % | 0.047 | 1.26 | 1.23 [0.50 ; 3.00] | 0.00 | 0.35 (0.29) |
| it2 | ATTACK_PLAYER | 4179 | 0.10 | 96.6 % | 0.925 | 1.00 | 1.00 [0.99 ; 1.00] | 1.00 | 0.88 (0.75) |
| it2b | UPGRADE | 330 | 0.92 | 75.8 % | 0.500 | 0.84 | 0.77 [0.67 ; 1.06] | 0.91 | 0.15 (0.13) |
| it2b | BUILD_City | 2451 | 0.32 | 96.5 % | 0.764 | 1.07 | 1.05 [1.00 ; 1.12] | 1.11 | 0.81 (0.73) |
| it2b | NUKE_Atom Bomb | 43 | 4.75 | 0.0 % | 0.012 | 0.44 | 0.23 [0.10 ; 1.85] | 0.00 | 0.29 (0.26) |
| it2b | ATTACK_PLAYER | 4661 | 0.23 | 89.3 % | 0.859 | 0.96 | 0.95 [0.92 ; 0.97] | 0.93 | 0.92 (0.83) |
| e08 | UPGRADE | 164 | 1.68 | 43.3 % | 0.335 | 1.05 | 1.09 [0.35 ; 1.76] | 1.26 | 0.24 (0.20) |
| e08 | BUILD_City | 2408 | 0.38 | 93.7 % | 0.733 | 1.01 | 1.01 [0.95 ; 1.09] | 1.06 | 0.79 (0.67) |
| e08 | NUKE_Atom Bomb | 31 | 4.47 | 0.0 % | 0.018 | 0.66 | 0.97 [0.56 ; 2.33] | 0.00 | 0.33 (0.28) |
| e08 | ATTACK_PLAYER | 4535 | 0.17 | 93.6 % | 0.882 | 1.00 | 0.99 [0.97 ; 1.01] | 0.99 | 1.04 (0.89) |

IC95 % au sous-pas 0 (bootstrap par épisode ; n très petit pour UPGRADE et NUKE) :

| ckpt | type | top-1 [IC95 %] | p̄ correct [IC95 %] | NLL type [IC95 %] | masse prédite / fréq. prof. [IC95 %] |
|---|---|---|---|---|---|
| it2 | UPGRADE | 0.627 [0.000 ; 0.967] | 0.428 [0.072 ; 0.642] | 1.684 [0.510 ; 4.247] | 0.845 [0.225 ; 2.338] |
| it2 | BUILD_City | 0.976 [0.961 ; 0.987] | 0.667 [0.647 ; 0.695] | 0.436 [0.398 ; 0.464] | 1.030 [0.999 ; 1.062] |
| it2 | NUKE_Atom Bomb | (aucun exemple au sous-pas 0) | | | |
| it2 | ATTACK_PLAYER | 0.966 [0.954 ; 0.976] | 0.927 [0.911 ; 0.940] | 0.103 [0.083 ; 0.129] | 0.996 [0.981 ; 1.011] |
| it2b | UPGRADE | 0.749 [0.263 ; 0.851] | 0.411 [0.176 ; 0.454] | 1.121 [0.901 ; 2.230] | 0.844 [0.739 ; 1.044] |
| it2b | BUILD_City | 0.954 [0.926 ; 0.975] | 0.665 [0.631 ; 0.699] | 0.464 [0.411 ; 0.527] | 1.077 [1.020 ; 1.168] |
| it2b | NUKE_Atom Bomb | 0.000 [0.000 ; 0.000] | 0.003 [0.003 ; 0.003] | 5.676 [5.676 ; 5.676] | 2.689 [0.751 ; 3.802] |
| it2b | ATTACK_PLAYER | 0.896 [0.869 ; 0.919] | 0.865 [0.837 ; 0.887] | 0.226 [0.185 ; 0.278] | 0.957 [0.938 ; 0.975] |
| e08 | UPGRADE | 0.394 [0.022 ; 0.701] | 0.272 [0.121 ; 0.379] | 1.851 [1.192 ; 2.964] | 0.905 [0.260 ; 1.559] |
| e08 | BUILD_City | 0.921 [0.843 ; 0.967] | 0.618 [0.578 ; 0.655] | 0.546 [0.465 ; 0.649] | 0.995 [0.932 ; 1.064] |
| e08 | NUKE_Atom Bomb | (aucun exemple au sous-pas 0) | | | |
| e08 | ATTACK_PLAYER | 0.940 [0.924 ; 0.955] | 0.887 [0.871 ; 0.902] | 0.163 [0.140 ; 0.191] | 1.006 [0.984 ; 1.030] |

### 2.3 Par type du professeur, sous-pas 0 (validation propre à chaque modèle)

« argmax = STOP » = part des lignes où l'élève place STOP en tête alors que le professeur émet ce type. « Masse prédite » = fréquence d'échantillonnage attendue (somme des probabilités). Les fréquences sont rapportées au nombre de décisions au sous-pas 0.

**it2** (23 136 lignes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 51 | 0.22 % | 0.19 % | 0.24 % | 1.684 | 62.7 % | 0.428 | 5.9 % |
| BUILD_City | 1237 | 5.35 % | 5.50 % | 8.20 % | 0.436 | 97.6 % | 0.667 | 0.1 % |
| NUKE_Atom Bomb | 0 | 0.00 % | 0.00 % | 0.00 % | – | – | – | – |
| ATTACK_PLAYER | 3819 | 16.51 % | 16.44 % | 16.75 % | 0.103 | 96.6 % | 0.927 | 1.7 % |
| ATTACK_NEUTRAL | 3569 | 15.43 % | 14.90 % | 3.58 % | 1.157 | 16.0 % | 0.348 | 70.7 % |
| BOAT | 1161 | 5.02 % | 5.11 % | 0.03 % | 1.895 | 0.3 % | 0.158 | 77.6 % |
| BUILD_Port | 18 | 0.08 % | 0.10 % | 0.06 % | 1.362 | 38.9 % | 0.332 | 0.0 % |
| BUILD_Factory | 26 | 0.11 % | 0.11 % | 0.03 % | 2.490 | 7.7 % | 0.146 | 7.7 % |
| STOP | 8784 | 37.97 % | 38.40 % | 53.45 % | 0.394 | 96.0 % | 0.703 | 96.0 % |

**it2b** (22 449 lignes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 175 | 0.78 % | 0.66 % | 1.06 % | 1.121 | 74.9 % | 0.411 | 1.7 % |
| BUILD_City | 1294 | 5.76 % | 6.21 % | 9.08 % | 0.464 | 95.4 % | 0.665 | 0.0 % |
| NUKE_Atom Bomb | 1 | 0.00 % | 0.01 % | 0.00 % | 5.676 | 0.0 % | 0.003 | 100.0 % |
| ATTACK_PLAYER | 4130 | 18.40 % | 17.60 % | 17.42 % | 0.226 | 89.6 % | 0.865 | 7.4 % |
| ATTACK_NEUTRAL | 3291 | 14.66 % | 14.12 % | 3.28 % | 1.204 | 12.4 % | 0.324 | 72.6 % |
| BOAT | 1182 | 5.27 % | 5.06 % | 0.06 % | 1.986 | 0.3 % | 0.150 | 74.5 % |
| BUILD_Port | 31 | 0.14 % | 0.20 % | 0.06 % | 2.596 | 12.9 % | 0.159 | 12.9 % |
| BUILD_Factory | 90 | 0.40 % | 0.35 % | 0.03 % | 3.117 | 2.2 % | 0.076 | 8.9 % |
| STOP | 8968 | 39.95 % | 41.73 % | 56.70 % | 0.410 | 94.5 % | 0.703 | 94.5 % |

**e08** (24 782 lignes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 94 | 0.38 % | 0.34 % | 0.52 % | 1.851 | 39.4 % | 0.272 | 6.4 % |
| BUILD_City | 1261 | 5.09 % | 5.06 % | 7.71 % | 0.546 | 92.1 % | 0.618 | 0.2 % |
| NUKE_Atom Bomb | 0 | 0.00 % | 0.01 % | 0.00 % | – | – | – | – |
| ATTACK_PLAYER | 4024 | 16.24 % | 16.33 % | 16.67 % | 0.163 | 94.0 % | 0.887 | 4.5 % |
| ATTACK_NEUTRAL | 3463 | 13.97 % | 14.33 % | 4.71 % | 1.123 | 19.0 % | 0.361 | 67.1 % |
| BOAT | 1150 | 4.64 % | 4.81 % | 0.11 % | 1.900 | 0.3 % | 0.159 | 74.1 % |
| BUILD_Port | 37 | 0.15 % | 0.17 % | 0.12 % | 1.362 | 43.2 % | 0.311 | 8.1 % |
| BUILD_Factory | 103 | 0.42 % | 0.18 % | 0.02 % | 3.447 | 1.0 % | 0.062 | 5.8 % |
| STOP | 9605 | 38.76 % | 39.06 % | 52.57 % | 0.416 | 93.3 % | 0.697 | 93.3 % |

### 2.4 Tous les sous-pas (0, 1, 2) poolés, par type (lignes vivantes)

Les sous-pas 1 et 2 portent la majorité des étiquettes NUKE (le professeur émet NUKE en 2e ou 3e action, ex. it2 : 5 au pas 1 et 8 au pas 2, aucune au pas 0).

**it2** (39 967 lignes vivantes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 93 | 0.23 % | 0.20 % | 0.23 % | 1.344 | 63.4 % | 0.498 | 9.7 % |
| BUILD_City | 2447 | 6.12 % | 6.24 % | 8.09 % | 0.273 | 98.4 % | 0.789 | 0.1 % |
| NUKE_Atom Bomb | 13 | 0.03 % | 0.04 % | 0.00 % | 3.959 | 0.0 % | 0.047 | 100.0 % |
| ATTACK_PLAYER | 4179 | 10.46 % | 10.44 % | 10.63 % | 0.104 | 96.6 % | 0.925 | 1.7 % |
| ATTACK_NEUTRAL | 3846 | 9.62 % | 9.33 % | 2.71 % | 1.098 | 20.7 % | 0.380 | 66.7 % |
| BOAT | 1747 | 4.37 % | 4.44 % | 0.03 % | 1.870 | 0.2 % | 0.165 | 78.5 % |
| BUILD_Port | 70 | 0.18 % | 0.23 % | 0.24 % | 0.740 | 74.3 % | 0.598 | 0.0 % |
| BUILD_Factory | 66 | 0.17 % | 0.17 % | 0.07 % | 1.991 | 13.6 % | 0.230 | 6.1 % |
| STOP | 22982 | 57.50 % | 57.65 % | 67.66 % | 0.179 | 98.2 % | 0.863 | 98.2 % |

**it2b** (38 729 lignes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 330 | 0.85 % | 0.72 % | 1.01 % | 0.916 | 75.8 % | 0.500 | 2.1 % |
| BUILD_City | 2451 | 6.33 % | 6.75 % | 8.85 % | 0.324 | 96.5 % | 0.764 | 0.2 % |
| NUKE_Atom Bomb | 43 | 0.11 % | 0.05 % | 0.00 % | 4.746 | 0.0 % | 0.012 | 100.0 % |
| ATTACK_PLAYER | 4661 | 12.03 % | 11.52 % | 11.39 % | 0.234 | 89.3 % | 0.859 | 8.0 % |
| ATTACK_NEUTRAL | 3499 | 9.03 % | 8.71 % | 2.37 % | 1.164 | 16.1 % | 0.345 | 69.6 % |
| BOAT | 1786 | 4.61 % | 4.37 % | 0.06 % | 1.992 | 0.4 % | 0.154 | 76.2 % |
| BUILD_Port | 101 | 0.26 % | 0.34 % | 0.25 % | 1.588 | 51.5 % | 0.383 | 10.9 % |
| BUILD_Factory | 187 | 0.48 % | 0.45 % | 0.07 % | 2.763 | 4.3 % | 0.105 | 7.5 % |
| STOP | 22285 | 57.54 % | 58.73 % | 68.65 % | 0.201 | 97.2 % | 0.853 | 97.2 % |

**e08** (42 707 lignes)

| type du professeur | n | fréq. prof. | masse prédite (échant. attendu) | fréq. argmax | NLL type | top-1 | p̄ correct | argmax = STOP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 164 | 0.38 % | 0.40 % | 0.54 % | 1.676 | 43.3 % | 0.335 | 6.1 % |
| BUILD_City | 2408 | 5.64 % | 5.67 % | 7.54 % | 0.383 | 93.7 % | 0.733 | 0.4 % |
| NUKE_Atom Bomb | 31 | 0.07 % | 0.05 % | 0.00 % | 4.470 | 0.0 % | 0.018 | 100.0 % |
| ATTACK_PLAYER | 4535 | 10.62 % | 10.62 % | 10.82 % | 0.172 | 93.6 % | 0.882 | 5.0 % |
| ATTACK_NEUTRAL | 3797 | 8.89 % | 9.08 % | 3.43 % | 1.062 | 24.2 % | 0.394 | 63.0 % |
| BOAT | 1703 | 3.99 % | 4.10 % | 0.12 % | 1.888 | 0.4 % | 0.165 | 76.0 % |
| BUILD_Port | 92 | 0.22 % | 0.26 % | 0.22 % | 1.034 | 64.1 % | 0.443 | 5.4 % |
| BUILD_Factory | 224 | 0.52 % | 0.23 % | 0.03 % | 3.212 | 2.7 % | 0.078 | 4.5 % |
| STOP | 24637 | 57.69 % | 58.00 % | 66.95 % | 0.189 | 97.1 % | 0.859 | 97.1 % |

Les tableaux par sous-pas 1 et 2 (n, NLL, top-1, p̄, confusion) sont dans les JSON (`par_type.sous_pas_1`, `sous_pas_2`). Au sous-pas 1, ATTACK_PLAYER et BUILD_City sont appris à NLL 0,12 / 0,12 (it2) ; STOP au pas 1 est prédit avec top-1 99,4 % (it2).

### 2.5 Confusion réduite au sous-pas 0 (it2b ; it2 et e08 dans les JSON `confusion_reduite_sous_pas0`)

| prof. \ argmax élève (%) | n | UPGRADE | B_City | NUKE | ATT_PLAYER | ATT_NEUTRAL | BOAT | B_Port | B_Factory | STOP | autre |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 175 | 74.9 | 16.0 | 0.0 | 0.0 | 7.4 | 0.0 | 0.0 | 0.0 | 1.7 | 0.0 |
| BUILD_City | 1294 | 1.2 | 95.4 | 0.0 | 0.9 | 1.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.6 |
| NUKE_Atom Bomb | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | 0.0 |
| ATTACK_PLAYER | 4130 | 0.0 | 1.0 | 0.0 | 89.6 | 0.0 | 0.0 | 0.0 | 0.0 | 7.4 | 1.9 |
| ATTACK_NEUTRAL | 3291 | 1.6 | 11.9 | 0.0 | 0.2 | 12.4 | 0.1 | 0.0 | 0.1 | 72.6 | 1.1 |
| BOAT | 1182 | 2.5 | 17.0 | 0.0 | 0.3 | 4.2 | 0.3 | 0.1 | 0.0 | 74.5 | 1.0 |
| BUILD_Port | 31 | 3.2 | 22.6 | 0.0 | 6.5 | 16.1 | 0.0 | 12.9 | 6.5 | 12.9 | 19.4 |
| BUILD_Factory | 90 | 2.2 | 58.9 | 0.0 | 0.0 | 20.0 | 0.0 | 4.4 | 2.2 | 8.9 | 3.3 |
| STOP | 8968 | 0.0 | 0.4 | 0.0 | 0.7 | 1.7 | 0.1 | 0.0 | 0.0 | 94.5 | 2.7 |

### 2.6 Lecture LIBRE sur les états de validation, par type (sans teacher forcing)

Pour 1000 décisions de validation : décisions contenant le type. « g0/g1 » = deux graines d'échantillonnage ; « glouton » = argmax du type, du pointeur et du paramètre. Le ratio glouton est sans intérêt pour le jeu (l'élève y échantillonne) : il sert à montrer l'effet du décodage.

| type | prof. /1000 déc. | échant. g0 /1000 | échant. g1 /1000 | glouton /1000 | ratio échant. g0 [IC95 % par épisode] | ratio échant. g1 | ratio glouton |
|---|---:|---:|---:|---:|---|---:|---:|
| **it2** (n déc. = 23136) | | | | | | | |
| UPGRADE (n prof. = 93) | 4.02 | 3.03 | 2.98 | 3.16 | 0.75 [0.48 ; 1.33] | 0.74 | 0.78 |
| BUILD_City (n prof. = 2447) | 105.77 | 105.51 | 105.72 | 107.15 | 1.00 [0.99 ; 1.01] | 1.00 | 1.01 |
| NUKE_Atom Bomb (n prof. = 13) | 0.56 | 0.69 | 0.61 | 0.00 | 1.23 [0.50 ; 3.00] | 1.08 | 0.00 |
| ATTACK_PLAYER (n prof. = 4179) | 180.63 | 179.85 | 179.89 | 180.41 | 1.00 [0.99 ; 1.00] | 1.00 | 1.00 |
| ATTACK_NEUTRAL (n prof. = 3846) | 166.23 | 155.39 | 161.18 | 45.12 | 0.93 [0.90 ; 0.97] | 0.97 | 0.27 |
| BOAT (n prof. = 1747) | 75.51 | 73.74 | 77.50 | 0.61 | 0.98 [0.93 ; 1.05] | 1.03 | 0.01 |
| BUILD_Port (n prof. = 70) | 3.03 | 3.41 | 3.80 | 3.54 | 1.13 [0.81 ; 1.56] | 1.26 | 1.17 |
| BUILD_Factory (n prof. = 66) | 2.85 | 2.98 | 2.68 | 1.56 | 1.05 [0.54 ; 1.96] | 0.94 | 0.55 |
| **it2b** (n déc. = 22449) | | | | | | | |
| UPGRADE (n prof. = 330) | 14.70 | 11.27 | 11.54 | 13.41 | 0.77 [0.67 ; 1.06] | 0.78 | 0.91 |
| BUILD_City (n prof. = 2451) | 109.18 | 114.17 | 113.06 | 121.12 | 1.05 [1.00 ; 1.12] | 1.04 | 1.11 |
| NUKE_Atom Bomb (n prof. = 43) | 1.92 | 0.45 | 0.89 | 0.00 | 0.23 [0.10 ; 1.85] | 0.47 | 0.00 |
| ATTACK_PLAYER (n prof. = 4661) | 207.63 | 196.45 | 197.78 | 193.73 | 0.95 [0.92 ; 0.97] | 0.95 | 0.93 |
| ATTACK_NEUTRAL (n prof. = 3499) | 155.86 | 145.04 | 146.73 | 39.42 | 0.93 [0.89 ; 0.97] | 0.94 | 0.25 |
| BOAT (n prof. = 1786) | 79.56 | 74.79 | 76.40 | 2.45 | 0.94 [0.89 ; 0.98] | 0.96 | 0.03 |
| BUILD_Port (n prof. = 101) | 4.50 | 5.30 | 5.52 | 4.10 | 1.18 [0.80 ; 1.86] | 1.23 | 0.91 |
| BUILD_Factory (n prof. = 187) | 8.33 | 8.15 | 7.80 | 1.16 | 0.98 [0.62 ; 1.65] | 0.94 | 0.14 |
| **e08** (n déc. = 24782) | | | | | | | |
| UPGRADE (n prof. = 164) | 6.62 | 7.18 | 7.10 | 8.35 | 1.09 [0.35 ; 1.76] | 1.07 | 1.26 |
| BUILD_City (n prof. = 2408) | 97.17 | 97.97 | 97.41 | 103.02 | 1.01 [0.95 ; 1.09] | 1.00 | 1.06 |
| NUKE_Atom Bomb (n prof. = 31) | 1.25 | 1.21 | 0.77 | 0.00 | 0.97 [0.56 ; 2.33] | 0.61 | 0.00 |
| ATTACK_PLAYER (n prof. = 4535) | 183.00 | 181.50 | 181.30 | 181.06 | 0.99 [0.97 ; 1.01] | 0.99 | 0.99 |
| ATTACK_NEUTRAL (n prof. = 3797) | 153.22 | 152.25 | 154.87 | 56.65 | 0.99 [0.96 ; 1.02] | 1.01 | 0.37 |
| BOAT (n prof. = 1703) | 68.72 | 71.87 | 71.42 | 2.38 | 1.05 [1.00 ; 1.11] | 1.04 | 0.03 |
| BUILD_Port (n prof. = 92) | 3.71 | 4.28 | 3.63 | 4.24 | 1.15 [0.83 ; 1.51] | 0.98 | 1.14 |
| BUILD_Factory (n prof. = 224) | 9.04 | 4.12 | 4.60 | 0.61 | 0.46 [0.26 ; 1.09] | 0.51 | 0.07 |

Autres mesures : au sous-pas 0, STOP est émis par le professeur dans 38,0 % (it2), 39,9 % (it2b), 38,8 % (e08) des décisions ; l'élève échantillonné : 38,9 / 38,3 %, 42,1 / 42,0 %, 39,4 / 39,0 % ; glouton : 53,5 %, 56,7 %, 52,6 %. Nombre moyen d'actions émises par décision : professeur 0,734 / 0,733 / 0,729 ; élève échantillonné 0,718 à 0,729 / 0,700 à 0,704 / 0,720 ; glouton 0,52 / 0,50 / 0,53.

### 2.7 Par tranche d'indice de décision (it2b ; autres dans les JSON `par_tranche_de_pas`)

Pour 1000 décisions : professeur / échantillonné (moyenne des 2 graines) / glouton. n par tranche petit pour UPGRADE/NUKE (validation = 30 parties).

| tranche de pas | n déc. | UPGRADE prof. / échant. / glouton | BUILD_City prof. / échant. / glouton | NUKE_Atom Bomb prof. / échant. / glouton | ATTACK_PLAYER prof. / échant. / glouton |
|---|---:|---:|---:|---:|---:|
| [0,1) | 474 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 |
| [1,100) | 2970 | 0.0 / 0.3 / 0.0 | 13.5 / 12.5 / 14.1 | 0.0 / 0.0 / 0.0 | 399.3 / 394.8 / 398.3 |
| [100,250) | 4500 | 2.4 / 3.4 / 1.8 | 54.7 / 50.2 / 55.6 | 0.0 / 0.0 / 0.0 | 217.8 / 196.0 / 192.0 |
| [250,500) | 6707 | 17.7 / 12.1 / 14.2 | 124.2 / 130.9 / 142.5 | 0.6 / 0.7 / 0.0 | 232.1 / 217.9 / 211.0 |
| [500,750) | 4536 | 40.1 / 31.9 / 39.5 | 183.9 / 191.1 / 200.2 | 6.8 / 1.3 / 0.0 | 127.6 / 123.3 / 119.7 |
| [750,1000) | 3262 | 5.5 / 4.3 / 5.8 | 152.7 / 166.3 / 172.6 | 2.5 / 1.4 / 0.0 | 110.1 / 107.1 / 105.5 |

### 2.8 Sachant que le type est légal (masque du moteur au sous-pas 0)

| ckpt | type | % décisions où le type est légal (pas 0) | prof. émet | masse élève | argmax élève |
|---|---|---:|---:|---:|---:|
| it2 | UPGRADE | 5.0 % | 4.39 % | 3.71 % | 4.74 % |
| it2 | BUILD_City | 11.9 % | 44.98 % | 46.31 % | 68.95 % |
| it2 | NUKE_Atom Bomb | 19.7 % | 0.00 % | 0.02 % | 0.00 % |
| it2 | ATTACK_PLAYER | 45.3 % | 36.46 % | 36.31 % | 37.00 % |
| it2b | UPGRADE | 6.7 % | 11.67 % | 9.85 % | 15.94 % |
| it2b | BUILD_City | 14.5 % | 39.86 % | 42.95 % | 62.82 % |
| it2b | NUKE_Atom Bomb | 22.7 % | 0.02 % | 0.05 % | 0.00 % |
| it2b | ATTACK_PLAYER | 58.9 % | 31.26 % | 29.90 % | 29.59 % |
| e08 | UPGRADE | 5.7 % | 6.69 % | 6.06 % | 9.11 % |
| e08 | BUILD_City | 11.7 % | 43.63 % | 43.40 % | 66.12 % |
| e08 | NUKE_Atom Bomb | 17.3 % | 0.00 % | 0.06 % | 0.00 % |
| e08 | ATTACK_PLAYER | 52.7 % | 30.80 % | 30.98 % | 31.61 % |

Le professeur n'émet jamais un type illégal (0 cas sur les trois validations). NUKE est légal dans 17 à 23 % des décisions (silo et or) mais le professeur n'y recourt que dans 0 à 0,02 % de ces décisions au sous-pas 0.

### 2.9 Entraînement contre validation (sous-échantillon de 20 000 décisions d'entraînement), sous-pas 0

| ckpt | type | n train (sous-éch.) | NLL train | top-1 train | p̄ train | n val | NLL val | top-1 val | p̄ val |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| it2 | UPGRADE | 126 | 0.598 | 95.2 % | 0.579 | 51 | 1.684 | 62.7 % | 0.428 |
| it2 | BUILD_City | 964 | 0.428 | 97.2 % | 0.682 | 1237 | 0.436 | 97.6 % | 0.667 |
| it2 | ATTACK_PLAYER | 3310 | 0.096 | 97.6 % | 0.927 | 3819 | 0.103 | 96.6 % | 0.927 |
| it2 | ATTACK_NEUTRAL | 2974 | 1.078 | 22.2 % | 0.382 | 3569 | 1.157 | 16.0 % | 0.348 |
| it2 | BOAT | 870 | 1.927 | 0.0 % | 0.155 | 1161 | 1.895 | 0.3 % | 0.158 |
| it2 | STOP | 7763 | 0.375 | 95.3 % | 0.715 | 8784 | 0.394 | 96.0 % | 0.703 |
| it2 | **NLL totale par décision** | 20000 | 1.623 | | | 23136 | 1.764 | | |
| it2b | UPGRADE | 116 | 0.730 | 84.5 % | 0.528 | 175 | 1.121 | 74.9 % | 0.411 |
| it2b | BUILD_City | 1015 | 0.463 | 96.6 % | 0.658 | 1294 | 0.464 | 95.4 % | 0.665 |
| it2b | ATTACK_PLAYER | 3446 | 0.204 | 90.7 % | 0.869 | 4130 | 0.226 | 89.6 % | 0.865 |
| it2b | ATTACK_NEUTRAL | 3085 | 1.111 | 20.2 % | 0.368 | 3291 | 1.204 | 12.4 % | 0.324 |
| it2b | BOAT | 961 | 1.969 | 0.3 % | 0.152 | 1182 | 1.986 | 0.3 % | 0.150 |
| it2b | STOP | 8253 | 0.384 | 96.0 % | 0.707 | 8968 | 0.410 | 94.5 % | 0.703 |
| it2b | **NLL totale par décision** | 20000 | 1.726 | | | 22449 | 1.916 | | |
| e08 | UPGRADE | 90 | 0.781 | 84.4 % | 0.494 | 94 | 1.851 | 39.4 % | 0.272 |
| e08 | BUILD_City | 897 | 0.458 | 96.3 % | 0.658 | 1261 | 0.546 | 92.1 % | 0.618 |
| e08 | ATTACK_PLAYER | 3255 | 0.146 | 94.3 % | 0.896 | 4024 | 0.163 | 94.0 % | 0.887 |
| e08 | ATTACK_NEUTRAL | 2906 | 1.078 | 21.7 % | 0.378 | 3463 | 1.123 | 19.0 % | 0.361 |
| e08 | BOAT | 888 | 1.940 | 0.2 % | 0.153 | 1150 | 1.900 | 0.3 % | 0.159 |
| e08 | STOP | 7487 | 0.396 | 95.4 % | 0.702 | 9605 | 0.416 | 93.3 % | 0.697 |
| e08 | **NLL totale par décision** | 20000 | 1.850 | | | 24782 | 1.975 | | |

Lecture : pour les types abondants (BUILD_City, ATTACK_PLAYER, STOP, BOAT) NLL entraînement ≈ NLL validation. Pour UPGRADE l'écart est net (it2 0,60 contre 1,68 ; e08 0,78 contre 1,85 ; it2b 0,73 contre 1,12), avec n = 51 à 175 en validation et 90 à 126 à l'entraînement (IC larges, voir §2.2).

### 2.10 Décomposition de la perte de validation par type du professeur (lignes (décision, sous-pas) vivantes)

NLL de la décision entière par ligne = type + pointeur + paramètre.

**it2** (perte totale par décision 1,7637 : type 0,643, pointeur 0,870, paramètre 0,251)

| type | n lignes | NLL type | NLL pointeur | NLL param. | NLL ligne | part de la perte val. |
|---|---:|---:|---:|---:|---:|---:|
| SPAWN | 2325 | -0.000 | 3.626 | -0.000 | 3.626 | 20.7 % |
| STOP | 22982 | 0.179 | -0.000 | -0.000 | 0.179 | 10.1 % |
| ATTACK_PLAYER | 4179 | 0.104 | 0.021 | 0.545 | 0.671 | 6.9 % |
| ATTACK_NEUTRAL | 3846 | 1.098 | -0.000 | 0.569 | 1.667 | 15.7 % |
| BOAT | 1747 | 1.870 | 0.277 | 0.767 | 2.915 | 12.5 % |
| BUILD_City | 2447 | 0.273 | 2.768 | -0.000 | 3.041 | 18.2 % |
| UPGRADE | 93 | 1.344 | 0.433 | -0.000 | 1.777 | 0.4 % |
| NUKE_Atom Bomb | 13 | 3.959 | 2.240 | -0.000 | 6.199 | 0.2 % |
| BUILD_Port | 70 | 0.740 | 2.576 | -0.000 | 3.317 | 0.6 % |
| BUILD_Factory | 66 | 1.991 | 2.773 | -0.000 | 4.764 | 0.8 % |

**it2b** (1,9160 : type 0,785, pointeur 0,704, paramètre 0,427)

| type | n lignes | NLL type | NLL pointeur | NLL param. | NLL ligne | part de la perte val. |
|---|---:|---:|---:|---:|---:|---:|
| SPAWN | 474 | -0.000 | 3.674 | -0.000 | 3.674 | 4.0 % |
| STOP | 22285 | 0.201 | -0.000 | -0.000 | 0.201 | 10.4 % |
| ATTACK_PLAYER | 4661 | 0.234 | 0.023 | 1.171 | 1.429 | 15.5 % |
| ATTACK_NEUTRAL | 3499 | 1.164 | -0.000 | 0.729 | 1.893 | 15.4 % |
| BOAT | 1786 | 1.992 | 0.278 | 0.884 | 3.154 | 13.1 % |
| BUILD_City | 2451 | 0.324 | 2.772 | -0.000 | 3.096 | 17.6 % |
| UPGRADE | 330 | 0.916 | 0.546 | -0.000 | 1.461 | 1.1 % |
| NUKE_Atom Bomb | 43 | 4.746 | 1.504 | -0.000 | 6.250 | 0.6 % |
| BUILD_Port | 101 | 1.588 | 2.695 | -0.000 | 4.283 | 1.0 % |
| BUILD_Factory | 187 | 2.763 | 2.789 | -0.000 | 5.551 | 2.4 % |

**e08** (1,9748 : type 0,702, pointeur 0,914, paramètre 0,359)

| type | n lignes | NLL type | NLL pointeur | NLL param. | NLL ligne | part de la perte val. |
|---|---:|---:|---:|---:|---:|---:|
| SPAWN | 2275 | -0.000 | 3.668 | -0.000 | 3.668 | 17.1 % |
| STOP | 24637 | 0.189 | -0.000 | -0.000 | 0.189 | 9.5 % |
| ATTACK_PLAYER | 4535 | 0.172 | 0.025 | 0.972 | 1.168 | 10.8 % |
| ATTACK_NEUTRAL | 3797 | 1.062 | -0.000 | 0.820 | 1.882 | 14.6 % |
| BOAT | 1703 | 1.888 | 0.294 | 0.804 | 2.986 | 10.4 % |
| BUILD_City | 2408 | 0.383 | 2.766 | -0.000 | 3.150 | 15.5 % |
| UPGRADE | 164 | 1.676 | 2.876 | -0.000 | 4.551 | 1.5 % |
| NUKE_Atom Bomb | 31 | 4.470 | 2.116 | -0.000 | 6.586 | 0.4 % |
| BUILD_Port | 92 | 1.034 | 2.611 | -0.000 | 3.645 | 0.7 % |
| BUILD_Factory | 224 | 3.212 | 2.793 | -0.000 | 6.004 | 2.7 % |

Faits notables : (i) la tuile d'apparition (SPAWN, pointeur 3,63 à 3,67 ≈ ln 40, voir le diagnostic d'apparition : ≈ 40 candidats équivalents) pèse 20,7 % (it2), 17,1 % (e08), 4,0 % (it2b) de la perte de validation, car les 5 copies gonflent la part SPAWN ; (ii) UPGRADE + NUKE ensemble = 0,6 % (it2), 1,7 % (it2b), 1,9 % (e08) de la perte de validation ; (iii) le pointeur des constructions (BUILD_City 2,77 pour les trois, BUILD_Factory 2,77 à 2,79, BUILD_Port 2,6 à 2,7) est à ≈ ln 16 = 2,77, valeur d'un tirage uniforme sur 16 candidats (le nombre réel de candidats légaux n'a pas été mesuré, donc « proche du hasard » est une lecture) ; le pointeur de UPGRADE est appris pour it2/it2b (0,43 / 0,55) mais pas pour e08 (2,88).

### 2.11 Comparaison avec le jeu (benchmarks/sel75_*_n108.json, `ledger.executees`, 108 parties)

Chiffres déjà connus, recalculés ici et normalisés par le nombre de pas de décision (les élèves jouent moins longtemps : 83 977 à 89 125 pas contre 99 155 pour v5) :

| type | v5 exéc. | v5 /1000 pas | it2 exéc. | it2 /1000 pas | it2/v5 par pas | it2b exéc. | it2b /1000 pas | it2b/v5 par pas | e08 exéc. | e08 /1000 pas | e08/v5 par pas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UPGRADE | 2073 | 20.91 | 403 | 4.80 | 0.23 | 279 | 3.13 | 0.15 | 420 | 4.98 | 0.24 |
| BUILD_City | 14602 | 147.26 | 9592 | 114.22 | 0.78 | 10592 | 118.84 | 0.81 | 9829 | 116.56 | 0.79 |
| NUKE_Atom Bomb | 484 | 4.88 | 142 | 1.69 | 0.35 | 126 | 1.41 | 0.29 | 134 | 1.59 | 0.33 |
| ATTACK_PLAYER | 17284 | 174.31 | 12879 | 153.36 | 0.88 | 14268 | 160.09 | 0.92 | 15349 | 182.01 | 1.04 |
| ATTACK_NEUTRAL | 17589 | 177.39 | 15653 | 186.40 | 1.05 | 16017 | 179.71 | 1.01 | 15843 | 187.87 | 1.06 |
| BOAT | 9199 | 92.77 | 6196 | 73.78 | 0.80 | 6706 | 75.24 | 0.81 | 6464 | 76.65 | 0.83 |
| BUILD_Port | 368 | 3.71 | 401 | 4.78 | 1.29 | 408 | 4.58 | 1.23 | 379 | 4.49 | 1.21 |
| BUILD_Factory | 932 | 9.40 | 716 | 8.53 | 0.91 | 485 | 5.44 | 0.58 | 381 | 4.52 | 0.48 |
| pas de décision (108 parties) | 99155 | | 83977 | | | 89125 | | | 84329 | | |

Calcul illustratif de l'effet de la seule durée des parties : en appliquant aux pas de chaque agent les taux par tranche d'indice du professeur dans les données d'entraînement it2 (§2.1, tranche ≥ 1 000 prise égale à [750,1000)), le débit par pas de décision attendu pour les élèves serait de 0,89 (it2), 0,94 (it2b), 0,91 (e08) fois celui de v5 pour UPGRADE ; 0,95, 0,97, 0,95 pour BUILD_City ; 0,88, 0,93, 0,89 pour NUKE ; 1,06, 1,03, 1,05 pour ATTACK_PLAYER. Le même calcul prédit pour v5 17,7 UPGRADE, 114,9 BUILD_City, 2,3 NUKE, 172,9 ATTACK_PLAYER pour 1000 pas (observé en jeu : 20,9 ; 147,3 ; 4,9 ; 174,3). La durée des parties n'explique donc qu'une petite part (≤ ≈ 12 %) du déficit UPGRADE/NUKE/BUILD_City ; c'est un calcul de plausibilité, pas un test (les parties perdues ou mortes ne suivent pas forcément le taux par indice des parties de données).

## 3. Écart « hors ligne » contre « en jeu » (synthèse chiffrée)

| type | rapport en jeu (par pas), it2 / it2b / e08 | rapport hors ligne échantillonné, it2 / it2b / e08 | l'IC95 % hors ligne contient-il le rapport en jeu ? |
|---|---|---|---|
| UPGRADE | 0,23 / 0,15 / 0,24 | 0,75 / 0,77 / 1,09 | non pour les trois (bornes basses 0,48 ; 0,67 ; 0,35) |
| BUILD_City | 0,78 / 0,81 / 0,79 | 1,00 / 1,05 / 1,01 | non (it2 [0,99 ; 1,01], it2b [1,00 ; 1,12], e08 [0,95 ; 1,09]) |
| NUKE | 0,35 / 0,29 / 0,33 | 1,23 / 0,23 / 0,97 | it2 : non (IC [0,50 ; 3,00]) ; it2b : oui ([0,10 ; 1,85]) ; e08 : non ([0,56 ; 2,33]) ; mais 13 / 43 / 31 étiquettes dans quelques parties : IC peu fiables, non concluant |
| ATTACK_PLAYER | 0,88 / 0,92 / 1,04 | 1,00 / 0,95 / 0,99 | it2 : non ([0,99 ; 1,00]) ; it2b : oui, à la borne ([0,92 ; 0,97]) ; e08 : non, dans l'autre sens ([0,97 ; 1,01] n'inclut pas 1,04) |

(Le ratio en jeu n'est pas dans le même repère que le ratio hors ligne : le premier est un débit par pas sur des parties entières, joué par l'élève dans ses propres états ; le second un taux par décision sur des états de validation du professeur / DAgger.)

## 4. HYPOTHÈSES (non testées, aucune conclusion causale)

- **H1 : dérive de distribution en boucle fermée.** Les états visités par l'élève (parties plus courtes, 26 à 32 morts contre 11 pour v5, états possiblement plus pauvres, par exemple moins d'or disponible : non mesuré) offriraient moins d'occasions légales de UPGRADE/BUILD_City/NUKE ; le débit par pas baisse même si la politique conditionnelle aux états du professeur est calibrée. Compatible avec §2.2 (calibré hors ligne pour BUILD_City/ATTACK_PLAYER) ; non testé (exige des états de jeu de l'élève avec leur légalité, donc des rejeux).
- **H2 : effets cumulatifs de décisions locales faibles.** Le pointeur des constructions est à ≈ ln 16 (§2.10) et le paramètre d'ATTACK_PLAYER a une NLL de 0,25 à 1,17 : des constructions mal placées ou des fractions de troupes mal choisies pourraient dégrader l'économie en cours de partie et réduire ensuite les occasions d'améliorer ou construire. Non testé.
- **H3 : décodage.** L'échantillonnage hors ligne reproduit l'émission de type du professeur pour BUILD_City et ATTACK_PLAYER (ratio ≈ 1), donc le décodage de type n'est vraisemblablement pas la cause pour ces deux types ; il peut jouer pour UPGRADE (−23 à −25 % hors ligne chez it2/it2b, avec IC larges). Le glouton, lui, supprime BOAT (0,01 à 0,04) et réduit ATTACK_NEUTRAL (0,25 à 0,37) : si un évaluateur glouton était utilisé quelque part, il masquerait ces types. Non pertinent pour sel75 (échantillonné).
- **H4 : généralisation faible de UPGRADE/NUKE.** UPGRADE (NLL val > NLL train, §2.9) et NUKE (top-1 = 0) sont des types rares (≈ 1 % et ≈ 0,1 % des décisions) dont la validation ne compte que 51 à 175 et 1 à 43 exemples ; la politique pourrait ne pas savoir QUAND les émettre dans des états nouveaux. Indicatif seulement.
- **H5 : couverture des données.** Aucun état d'indice ≥ 1 000 (16,5 % des décisions de v5 en jeu) et aucune partie sur Asia dans les collectes DAgger listées ; l'élève est donc hors support sur une partie des états de l'évaluation. Le calcul de durée (§2.11) en limite l'effet sur le débit UPGRADE à ≈ 12 %, mais n'exclut pas un effet sur la qualité des décisions dans ces états.
- **H6 : différence de protocole** entre collecte (horizon 1 000 décisions, bots 20 à 200, 10 cartes, difficulté Medium) et évaluation (Europe/NorthAmerica/Asia, bots 20 et 100, horizon 2 500).

## 5. Limites

1. **Validation minuscule en nombre de parties** : 30 (it2, it2b) et 35 (e08) parties de jeu ; les 3 000 apparitions diluent le tirage par épisode. Les comptes UPGRADE (51 à 175 au sous-pas 0), NUKE (0 à 1 au sous-pas 0 ; 13 à 43 tous sous-pas), BUILD_Port (18 à 37) sont petits et corrélés par partie. Les IC par épisode sont larges et supposent un bootstrap sur peu d'épisodes (30 à 35).
2. **Les validations diffèrent d'un modèle à l'autre** (découpages et données différents) : les écarts entre it2, it2b et e08 mélangent le modèle, les données d'entraînement et le jeu de validation (ex. fréquence UPGRADE du professeur en validation 4,0 / 14,7 / 6,6 pour 1000 décisions, contre 11,5 / 10,3 / 7,9 à l'entraînement). Aucune comparaison causale entre modèles.
3. **Hors ligne = états du professeur et de DAgger (mélange professeur / élève précédent, β = 0,5 pour la collecte it2 ; β des autres collectes non relu), pas les états de l'élève actuel** : ce diagnostic mesure la politique conditionnelle sur ces états, pas la politique en boucle fermée. La lecture libre ne propage pas la dérive.
4. Les étiquettes du professeur sont des étiquettes d'ACTION de v5 ; les `executees` du ledger sont des ordres émis par l'agent (hors rejet moteur) : même nom de type, pas la même quantité (par décision contre par pas, étiquettes de sous-pas contre ordres).
5. e08 : hash de validation non vérifiable (aucun rapport) ; remplacé par l'égalité de la NLL de validation à 1e-8 près. Le profil e08 a été entraîné sans PARAMMASK/MASKSTOP.
6. Aucun passage par le moteur : la légalité n'est connue que par les masques stockés dans les shards.
7. Le calcul de durée (§2.11) utilise les taux par tranche des données d'entraînement it2 (parties collectées avec une politique mixte professeur/élève précédent).

## 6. Reproduction

```
. .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OMP_NUM_THREADS=3 MKL_NUM_THREADS=3
PYTHONPATH=. python ofsi/rl2/diag_bc_par_type.py            # ~25 min CPU 3 fils pour it2, it2b, e08 ; options : --only it2b --max-val N --train-sub N --boot N --out DIR
PYTHONPATH=. python -m pytest ofsi/rl2/test_diag_bc_par_type.py -q
```
Sorties : `reports/diag_bc_par_type/{it2,it2b,e08}.json` (par type : `par_type.sous_pas_{0,1,2}`, `groupes_pooles`, `decisions_libre`, `ic95_sous_pas0`, `confusion_reduite_sous_pas0`, `par_tranche_de_pas`, `sachant_legal_pas0`, `decomposition_perte`, `train_sous_echantillon`, `stats_donnees`, `info`).
