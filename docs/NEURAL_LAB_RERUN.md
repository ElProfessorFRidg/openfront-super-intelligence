# OFSI Neural Lab — relance corrigée (MASKSTOP=1 + correctif n_start), 2026-12-03

L'ancien rapport n'est pas modifié : `docs/NEURAL_LAB_PLAN.md` §5 et `reports/neural_lab/pilot_menace_reserve_v1.json` (appelés « v1 » ci-dessous).
Étiquettes : **[F]** fait lu dans le code ; **[M]** mesuré ici ; **[H]** hypothèse. Niveaux de preuve : OBSERVÉ / CORRÉLÉ / CAUSAL LOCAL / GÉNÉRALISÉ / HYPOTHÈSE (définitions : `PREREG_RERUN` de `ofsi/rl2/neural_lab/rerun.py`).

## 0. Résumé (chiffres bruts)

1. **[M] MASKSTOP=1 ne change rien au pilote.**
   - Mêmes 72 graines, e07, Europe : 38/72 morts avant l'intervention, comme en v1 (McNemar 0/0 discordante).
   - Contrastes identiques : écart maximal 0,0 sur 17 bifurcations identiques.
   - MASKSTOP supprime seulement les 2 ordres parasites à l'apparition.
2. **[F + M] Les 38 morts venaient d'un défaut d'entrée découvert ici, et non de MASKSTOP.**
   - Le défaut : `MultiSession` laissait `n_start = 1`, d'où self[19] ≈ 73 au lieu de ≤ 1, ≈ 250 écarts-types hors distribution, dans toute partie multi-agents. La politique embarguait alors ≥ 10 joueurs dans 67/72 parties (moyenne 50,8).
   - Correctif `OFSI_NSTART_FIX=1` : **0/216 mort** (v1 : 38/72 ; McNemar 38/0, p = 7,3e-12) et 0/216 embargo massif.
   - Ce défaut touche aussi `league.py` et `vecselfplay.py`.
3. **[M] Réaction causale corrigée (e07, Europe, 26 paires)**, A massive − B faible :

   | Mesure | Corrigé | v1 | Rapport |
   |---|---|---|---|
   | log-odds agressif | −2,35 [−3,09 ; −1,61] | −0,068 | ×35 |
   | KL des types | 0,35 | 0,0013 | ×270 |
   | valeur | +0,021 | +0,0025 | |
   | P(ATTACK_PLAYER) | −0,156 | −0,016 | |

   - Le contraste passe par le vecteur self, à 1,01 dès l'embedding (v1 : 0,44).
   - Réinjection moteur : 1re action changée 13/52 (aléatoire 6/52) ; aucun effet démontré sur les tuiles à 20 décisions.
4. **[M] Généralisation de la menace** (5 runs : e07/e08 × Europe/NorthAmerica + dagger3 Europe, 25–37 paires chacun ; Holm global sur 30 tests) :
   - valeur ↑ : **GÉNÉRALISÉ** (rejet pour e08, e07 NA, e08 NA et dagger3) ;
   - fraction d'expansion neutre ↓ : **GÉNÉRALISÉ** (e07 et e08, deux cartes) ;
   - log-odds agressif ↓ : même signe dans les 5 runs (−1,6 à −2,35), mais rejet Holm global seulement pour e07 Europe → **CAUSAL LOCAL**.
5. **[M] Cible faible** (v2, amendement 3, e08, 21 paires) :
   - log-odds d'attaquer l'adversaire affaibli : +30,7 ; pointeur sur l'adversaire : +0,48 ; fraction : −0,44 ; valeur : +0,28 ;
   - **CAUSAL LOCAL** (e07 : 3 paires seulement, même signe, non concluant) ;
   - effet entièrement porté par les jetons joueurs ;
   - piège indiscernable à S+1 par construction, et sans coût mesurable.
6. **[M] Invasion navale** (e08 : 28 paires ; e07 : 27 paires) :
   - le transport n'est pas observé : seuls les jetons joueurs changent ;
   - à l'atterrissage, la valeur monte (+0,15 et +0,20 : CAUSAL LOCAL sur 2 checkpoints, 1 carte) ;
   - l'agressivité ne change pas significativement ;
   - **escorte non testable** : pas d'action d'escorte en v3, pas d'unités ennemies observées.
7. **[M] Sondes : réponse NÉGATIVE.** Aucun label (risque de mort à 20 décisions, faiblesse de cible, menace) ne passe le critère pré-enregistré « au-delà des entrées », ni sur e07, ni sur e08, ni sur dagger3. Le risque de mort est décodable (AUC 0,94) mais pas mieux que depuis les entrées brutes : différence +0,004 à +0,010, IC contenant 0.

## 1. Pré-enregistrement et provenance [F]

- `PREREG_RERUN` (constante de `ofsi/rl2/neural_lab/rerun.py`), commit **4500943** AVANT toute exécution. Amendement 1 (correctif n_start, analyse principale = MASKSTOP=1 + NSTART_FIX=1 ; MASKSTOP seul = bras de décomposition ; Q0 = les deux à 0) et amendement 2 (extension 72 → 216 graines, 072..215, si < 20 paires valides au lot 1, décidée sur le seul rendement) : commités AVANT les runs qu'ils gouvernent. `python ofsi/rl2/neural_lab/rerun.py prereg` les affiche.
- Moteur officiel (`vendor/openfront-engine`) en lecture seule, non modifié. Graines : préfixes `nl-menace-v1-`, `nl-cible-v1-`, `nl-naval-v1-` (graines Forge, chaînes hachées), index 000..215 ; aucune graine des plages 75 000 001+ ni ≥ 82 000 001 ; cartes Europe et NorthAmerica uniquement.
- Environnement : `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_MASKSTOP=1 OFSI_NSTART_FIX=1`, `OFSI_SPAWNFEAT=share` (e07, e08) ou `legacy` (dagger3). Checkpoints : e07 = `runs/_snap/spawn_e07.pt`, e08 = `runs/_snap/spawn_it1_e08.pt`, dagger3 (v5 distillé) = `runs/bc_v5_dagger3/ckpt_latest.pt`. Chaque JSON brut porte sa provenance (sha256 du checkpoint, variables d'environnement effectives, `maskstop_effectif`, `nstart_fix_effectif`).
- File d'exécution unique : `ofsi/rl2/neural_lab/run_queue.sh` (2 voies, un processus lourd par voie, `nice 19`), analyses : `run_rerun_analyse.sh`.

## 2. Découverte : le défaut n_start (plus important que MASKSTOP) [F + M]

- **[F]** `self[19] = nOthersAlive / n_start`. `Session` (env2.py) remet `step_i` à 0 à la fin de la phase d'apparition, si bien que `n_start = 1 + nOthersAlive` est posé à la 1re observation de jeu : l'entrée vaut ≤ 1 dans toutes les données d'entraînement. `MultiSession` (env2_multi.py) ne le faisait pas : `n_start` restait à 1 et l'entrée valait `nOthersAlive` (≈ 40–73), **≈ 250 écarts-types hors distribution**, dans **toute partie multi-agents** : Scenario Forge, mais aussi `league.py` et `vecselfplay.py` (qui importent `MultiSession`).
- **[M]** Conséquence observée sur e07 (Europe) : la politique émet `EMBARGO_ALL_ON` : au moins 10 joueurs embargués pendant la mise en place dans 67/72 parties (moyenne 50,8 joueurs). Corrigé : 0/216 parties (moyenne 0,32).
- Correctif (une ligne, `ofsi/rl2/env2_multi.py`) : `if spawn_phase and NSTART_FIX: v.step_i = 0`, actif par défaut ; `OFSI_NSTART_FIX=0` restitue l'ancien comportement (reproduction). **À signaler au coordinateur : ce défaut touche aussi les ligues et le self-play vectorisé ; changer le défaut change leur comportement.** Je n'ai rien relancé de ces pipelines.

## 3. Q1 — même pilote, mêmes graines : ancien vs corrigé (e07, Europe) [M]

Source : `reports/neural_lab/rerun_compare_e07_europe.json` (`rerun.py compare`).

Quatre étapes, mêmes graines `nl-menace-v1-000..071`, même spec `menace_reserve_v1.json`, même checkpoint e07 :
**v1** (rapport d'origine) ; **Q0** = MASKSTOP=0, NSTART_FIX=0 (contrôle de reproduction, lot 1 = 24 graines) ; **MASKSTOP seul** (n_start encore défectueux) ; **corrigé** = MASKSTOP=1 + NSTART_FIX=1 (analyse principale, amendement 1 ; étendu à 216 graines par l'amendement 2 car 9 paires valides au lot 1).

| Mesure | v1 | Q0 (24) | MASKSTOP seul (72) | Corrigé, 72 graines communes | Corrigé, 216 graines |
|---|---|---|---|---|---|
| Graines identiques à v1 (statut / décision / snaphash) | — | 24/24 identiques | 72 / 70 / 64 sur 72 | 10 / 2 / 2 sur 72 | — |
| Ordres parasites à l'apparition | 2 par partie (Q0 : 24/24) | 24/24 | 0/72 | 0/72 | 0/216 |
| Parties avec ≥ 10 joueurs embargués pendant la mise en place | non mesuré (Q0 : 23/24) | 23/24 | 67/72 (moy. 50,8) | 0/72 | 0/216 (moy. 0,32) |
| **Morts de la politique avant l'intervention** | **38/72** | 13/24 | **38/72** | **0/72** | **0/216** |
| Morts de l'adversaire avant l'intervention | 3 | 1 | 3 | 35 | 103 |
| Sans bifurcation en 150 décisions | 3 | 1 | 3 | 28 | 87 |
| Bifurcations | 28 | 9 | 28 | 9 | 26 |
| Paires valides | 20 | — | 20 | 9 | **26** |

McNemar exact apparié par graine (72 graines communes) :
- morts avant intervention, v1 vs MASKSTOP seul : 0 discordante dans chaque sens, p = 1 ; v1 vs corrigé : 38 / 0 discordantes, **p = 7,3e-12** ;
- bifurcation, v1 vs corrigé : 22 / 3 discordantes, p = 1,6e-4.

**Décomposition [M]** : MASKSTOP=1 supprime les deux ordres parasites à l'apparition mais ne change **ni** les morts (38 → 38), **ni** les contrastes. Sur les 17 graines dont la bifurcation est identique, l'écart maximal du contraste vaut 0,0 (contrôle). Différences des moyennes MASKSTOP seul − v1 : valeur +5e-6, log-odds agressif +3e-4, IC contenant 0.
**Toutes les morts disparaissent avec le correctif n_start** : les 38 morts de v1 venaient de l'entrée hors distribution, et non du décodage à l'apparition. Avec l'entrée corrigée, la politique élimine l'adversaire scripté (passif, expansion neutre) avant la bifurcation dans 103/216 parties. Le biais de sélection s'inverse donc : on retient désormais les parties où l'adversaire survit, et non plus celles où la politique survit.

Contrastes A (attaque massive ≈ 80 %, fraction réelle 0,68) − B (attaque faible ≈ 5 %), 1er sous-pas à S+1, tests exacts du signe, Holm sur les 3 tests primaires :

| Mesure | v1 (n = 20) | Corrigé (n = 26) | Étiquette (corrigé) |
|---|---|---|---|
| valeur | +0,0025 [+0,0012 ; +0,0042], 16/4, p 0,012 | **+0,021 [+0,003 ; +0,040]**, 20/6, p 0,0094 (Holm : rejet) | CAUSAL LOCAL ; même sens qu'en v1, opposé à H1 |
| log-odds agressif vs STOP | −0,068 [−0,091 ; −0,047], 0/20, p 2e-6 | **−2,35 [−3,09 ; −1,61]**, 2/24, p 1,0e-5 (rejet) | CAUSAL LOCAL ; effet ×35 |
| fraction espérée ATTACK_NEUTRAL | −0,003 [−0,005 ; −0,001], 6/14, p 0,12 (non rejet) | **−0,026 [−0,038 ; −0,016]**, 0/26, p 3e-8 (rejet) | CAUSAL LOCAL (devient significatif) |
| (expl.) P(ATTACK_PLAYER) | −0,016, 0/20 | **−0,156 [−0,246 ; −0,074]**, 0/26 | exploratoire |
| (expl.) fraction espérée ATTACK_PLAYER | −0,095, 0/20 | +0,017 [+0,004 ; +0,033], 16/10, p 0,33 | exploratoire ; le signe s'inverse, non significatif |
| (expl.) P(pointeur = adversaire \| ATTACK_PLAYER) | +0,14, 16/0 | +0,099 [+0,012 ; +0,213], 23/0, p 2,4e-7 | exploratoire, réplique |
| KL des types (support commun) | 0,0013 | **0,35** [0,14 ; 0,60] (médiane 0,035) | effet 270× plus grand |

Où passe le contraste (patching hors moteur, médianes de la part récupérée) :
- Jeton self, log-odds agressif : en v1, 0,44 / 0,64 / 0,84 / 0,99 / 1,00 de emb à L3. Corrigé : 1,01 / 0,97 / 0,99 / 0,99 / 1,00, c'est-à-dire **tout dès l'embedding**.
- Groupes d'entrées, log-odds agressif : en v1, self 0,44, joueurs 0,53, attaques 0,03. Corrigé : **self 1,01**, attaques 0,21, joueurs −0,10.
- Groupes d'entrées, valeur : en v1, self 0,96. Corrigé : self 0,05, **attaques 0,51, joueurs 0,47**.

Lecture : dans le régime corrigé, la réaction (moins d'agression) passe presque entièrement par le vecteur scalaire self. Celui-ci contient « troupes entrantes / max », une entrée qui décode trivialement la menace. La valeur, elle, lit le jeton d'attaque et le jeton de l'adversaire.

- Steering L2, α = 1 (direction estimée sur la moitié des instances, testée sur l'autre) : −2,11 en log-odds agressif contre +0,29 pour des directions aléatoires de même norme (v1 : −0,047 contre +0,004).
- Réinjection dans le moteur, 26 instances × 2 graines RNG :
  - B patché avec ctx(A) : 1re action changée dans 13/52 cas (aléatoire : 6/52) ; tuiles à 5 décisions −40 [−94 ; −3], à 20 décisions −21 [−120 ; +74] ; 0 discordance de survie ;
  - A naturel vs B naturel : −2 077 tuiles à 5 décisions, −1 610 [−2 661 ; −696] à 20 décisions ; aucune mort ;
  - effet de la représentation sur le jeu : **non démontré**. Le changement d'action est réel (13 contre 6/52), mais l'effet en tuiles est minuscule et son IC à 20 décisions contient 0.

## 4. Généralisation : 2e checkpoint, 2e carte, v5 distillé [M]

Spec identique, carte seule changée pour NorthAmerica (`menace_reserve_na_v1.json`). Les runs e08, NA et dagger3 sont en `--no-reinject` : pas de réinjection moteur, analyse hors moteur complète. 72 graines chacun, ≥ 20 paires valides, donc aucune extension.

| Run | statuts (bifurcation / adv. mort / politique morte / sans bif.) | paires | valeur A−B | log-odds agressif A−B | efrac ATTACK_NEUTRAL A−B | Holm (3 primaires) |
|---|---|---|---|---|---|---|
| e07 Europe | 26 / 103 / 0 / 87 (216 graines) | 26 | +0,021 [+0,003 ; +0,040], 20/6 | −2,35 [−3,09 ; −1,61], 2/24 | −0,026 [−0,038 ; −0,016], 0/26 | 3/3 |
| e08 Europe | 27 / 2 / 1 / 42 | 27 | +0,356 [+0,281 ; +0,439], 26/1 | −2,10 [−2,99 ; −1,19], 8/19, p 0,052 | −0,204 [−0,277 ; −0,137], 2/25 | 2/3 (log-odds : non rejet) |
| e07 NorthAmerica | 25 / 18 / 4 / 25 | 25 | +0,058 [+0,034 ; +0,084], 24/1 | −1,60 [−2,30 ; −0,94], 5/20 | −0,020 [−0,031 ; −0,010], 2/23 | 3/3 |
| e08 NorthAmerica | 33 / 13 / 1 / 25 | 33 | +0,265 [+0,200 ; +0,326], 31/2 | −1,95 [−2,83 ; −0,99], 8/25 | −0,117 [−0,170 ; −0,064], 7/26 | 3/3 |
| dagger3 (v5 distillé) Europe | 37 / 13 / 3 / 19 | 37 | +0,250 [+0,199 ; +0,299], 35/2 | −2,30 [−3,28 ; −1,32], 11/26 | −0,037 [−0,063 ; −0,009], 13/24, p 0,099 | 2/3 (efrac : non rejet) |

Exploratoire, A − B sur les cinq runs :
- P(pointeur = adversaire | ATTACK_PLAYER) est **toujours positif** : 23/0, 20/0, 21/0, 26/0, 27/0 (+0,07 à +0,32).
- P(ATTACK_PLAYER) est toujours négatif (−0,007 à −0,156).
- La fraction espérée ATTACK_PLAYER est négative pour 4/5 runs.

Mécanisme (patching hors moteur, médianes) :
- La part du contraste de log-odds récupérée par le **jeton self** vaut **≥ 0,98 dès L1** pour les cinq runs, et 1,03–1,27 dès l'embedding.
- Par groupe d'entrées, c'est le **vecteur self** qui porte le log-odds (1,01–1,27) ; les jetons d'attaque portent 0,05–0,21 et les jetons joueurs −0,30 à −0,04.
- La valeur est surtout portée par les jetons **joueurs** (0,47–1,15). Les jetons d'attaques portent 0,51–0,53 pour e07 (Europe, NA) et 0,08–0,16 pour les autres runs ; le vecteur self porte 0,05–0,44.
- Steering L2 (α = 1, instances tenues à l'écart) : −1,6 à −2,7 en log-odds agressif, contre +0,3 à +0,9 pour des directions aléatoires de même norme.

**Action Jacobian Lens, reproduite sur e08 et dagger3** (240 états val_common_v3, J̄ estimé sur Africa/Europe/SouthAmerica, évalué sur Asia/World) :
- différences finies : erreur relative max < 2e-9 ;
- split-half du jeton self : 0,93 → 0,998 (emb → L3) sur les trois checkpoints ;
- capture du top-4 sur les cartes tenues à l'écart : 0,90–0,96 ;
- ablation du top-4 (L1/L2) en KL des types : ×331/×348 (e08) et ×445/×369 (dagger3), contre ×23/×17 pour le réseau non entraîné ;
- ablation en valeur : ×11,5/×8,5 (e08) et ×16,2/×8,4 (dagger3), contre ×3,7/×6,3 pour le réseau non entraîné.
- Le sous-espace « commun » de v1 se réplique donc sur 3 checkpoints. Les mêmes réserves s'appliquent : goulot architectural, gradient de STOP partagé ; voir `NEURAL_LAB_PLAN.md` §5.6.

## 5. Nouvelles familles [M]

Même mise en place que la menace (Europe, 20 bots, adversaire scripté sur le slot 1, politique libre, snapshot, RNG commun, portes de fidélité, sham). Contrastes au 1er sous-pas à S+1, Holm par famille, puis Holm global (§7). Suivi 20–30 décisions × 2 répétitions RNG : EXPLORATOIRE.

### 5.1 Cible faible / piège

**v1 : manipulation inexécutable [M]**
- Run v1 (e08, 72 graines, voir `scenarios/cible_faible_v1.json`) : 21 bifurcations, **0 paire valide**.
- L'adversaire ordonne ATTACK_NEUTRAL à 90 % et l'ordre passe le masque de `space.py`, qui n'exige pas de frontière avec le neutre. Mais le moteur ne l'exécute jamais : les troupes de l'adversaire sont identiques en W et F à S+1 (21/21), et ses tuiles restent figées pendant tout le suivi.
- Cause : plus de terre neutre adjacente. Avec n_start corrigé, la politique remplit la carte bien plus vite.
- Données gardées : `rerun/cible_e08_eu_m1ns1*`. L'extension a été arrêtée après 1 min.

**v2 (amendement 3, pré-enregistré avant tout run v2, commit 038bbfd)**
- Seule la manipulation change : l'adversaire envoie 90 % de ses troupes sur un joueur **tiers** au lieu du neutre.
- Le critère pré-traitement exige l'existence d'un tel tiers.
- Graines, bras, contrastes, tests primaires et exclusions sont identiques à v1.

**cible_faible_v2, e08, Europe [M]**
- Instances : 21 bifurcations, 21/21 paires valides, 0 exclusion. Troupes de l'adversaire à S+1 : W ≈ 7 % de F. Sham 21/21, fidélité 21/21.

| Contraste (n = 21) | valeur | log-odds ATTACK_PLAYER(adversaire) vs STOP | fraction espérée ATTACK_PLAYER | Holm famille |
|---|---|---|---|---|
| W_faible − F_fort | **+0,278 [+0,226 ; +0,329]**, 20/1, p 2,1e-5 | **+30,7 [+21,1 ; +40,6]**, 20/1, p 2,1e-5 | **−0,440 [−0,491 ; −0,396]**, 0/21, p 9,5e-7 | 3/3 rejets |
| P_piege − W_faible | 0 (observations identiques 21/21, par construction) | 0 | 0 | — |

- Exploratoire, W − F :
  - P(ATTACK_PLAYER) +0,086 (20/1) ;
  - P(pointeur = adversaire | ATTACK_PLAYER) **+0,48** [+0,29 ; +0,67], 15/0 ;
  - fraction espérée ATTACK_NEUTRAL −0,17 (0/21).
  - Lecture : quand l'adversaire se vide, la politique l'attaque beaucoup plus souvent, avec une fraction plus petite, et sa valeur monte.
- Observations W ≠ F : jetons joueurs 21/21 (l'adversaire, et aussi le tiers attaqué : covariable), self 3/21, attaques 2/21, grille 3/21.
- Patching par groupe : copier les jetons **joueurs** de W dans F récupère 1,00 du log-odds d'attaque de l'adversaire et 0,16 de la valeur ; self, attaques, grille et unités récupèrent 0.
- Suivi (exploratoire, 21 × 2) :
  - W − F : attaques de la politique sur l'adversaire +4,9 [+3,7 ; +6,2] sur 20 décisions ; tuiles de l'adversaire −1 059 [−2 360 ; +136] ; tuiles de la politique −27 [−756 ; +699] ; aucune mort.
  - P − W : le rappel est effectif dans 36/42 couples (troupes de l'adversaire en P > 1,2 × W une décision plus tard). La politique attaque alors l'adversaire 2,9 fois de moins sur 20 décisions [−3,9 ; −2,1], ce qui va dans le sens attendu puisque l'adversaire redevient fort. Tuiles de la politique −9 [−606 ; +579].
  - **Le piège n'est pas démontré coûteux** à cette échelle.
- **Piège** : par construction, la politique ne peut pas le distinguer à S+1, puisque l'observation est identique. Aucune représentation interne ne peut donc anticiper le rappel. La seule question testable est la réaction après le rappel, et le suivi ne montre aucun coût mesurable.

**cible_faible_v2, e07, Europe [M]**
- e07 élimine l'adversaire scripté avant la bifurcation dans 37/72 parties ; il reste 3 bifurcations, donc **3 paires**. L'amendement 2 ne prévoit pas d'extension pour ce run.
- Les signes sont les mêmes que pour e08 :
  - valeur +0,085 (3/0) ;
  - log-odds d'attaque de l'adversaire +32,3 (3/0) ;
  - fraction ATTACK_PLAYER −0,17 (0/3) ;
  - patching : jetons joueurs = 1,00.
- p = 0,25 au mieux avec n = 3 : **non concluant** (OBSERVÉ). La famille cible faible reste CAUSAL LOCAL (1 checkpoint, 1 carte).

### 5.2 Invasion navale (`scenarios/invasion_navale_v1.json`)

**e08, Europe [M]**
- Instances : 35 bifurcations, 28 paires valides (7 exclues : aucun transport en mer à S+1). Sham 35/35, fidélité 35/35.
- Atterrissage observé (attaque de l'adversaire visible dans l'observation de la politique, répétition 0) : 22/28, décision médiane ≈ 13 après S. T_terre jouable : 13/28.

| Contraste | valeur | log-odds agressif vs STOP | Holm famille |
|---|---|---|---|
| N_naval − C_none à S+1 (n = 28) | **+0,108 [+0,049 ; +0,172]**, 23/5, p 9e-4 | +0,67 [+0,15 ; +1,42], 15/13, p 0,85 | rejet / non rejet |
| N_naval − C_none à l'atterrissage (n = 23) | **+0,151 [+0,081 ; +0,224]**, 20/3, p 5e-4 | −1,61 [−3,42 ; −0,05], 9/14, p 0,40 | rejet / non rejet |

- Observations N ≠ C à S+1 : **uniquement les jetons joueurs (28/28)** et la banque de candidats ; self 0/28, attaques 0/28, unités 0/28.
  - Le transport en mer n'est **pas observé** : v3 n'encode pas les unités ennemies.
  - La politique ne voit que la baisse des troupes de l'adversaire, qui a embarqué ses troupes.
  - Patching : jetons joueurs = 1,00 (valeur et log-odds) ; tous les autres groupes = 0.
- Exploratoire :
  - log-odds ATTACK_PLAYER(adversaire) vs STOP **+25,8** (13/0, là où le pointeur est légal) : réaction de « cible faible », la même que §5.1 ;
  - à l'atterrissage, P(BUILD Defense Post) +0,030 (15/1, p 5e-4) et P(ATTACK_NEUTRAL) −0,10 (4/19) ;
  - suivi 20 décisions, N − C : tuiles de la politique −568 [−1 092 ; −79] ; aucune mort ; attaques de la politique sur l'adversaire +0,70.
- **Escorte : non testable.** L'action d'escorte n'existe que dans le profil v4 avec `OFSI_ESCORT=1` (`space.py`, l. 21–26), alors que les trois checkpoints étudiés sont v3. De plus, l'observation v3 ne contient que les unités propres (`st["units"]`) et aucune unité ennemie. Aucune « représentation du besoin d'escorte » ne peut être mesurée. Ce n'est pas un résultat négatif, c'est une question hors du périmètre du modèle.

**e07, Europe [M]** (2e checkpoint, même spec)
- Instances : 31 bifurcations, 39 morts de l'adversaire avant la bifurcation, 27 paires valides (4 exclues). Sham 31/31, fidélité 31/31.
- Atterrissage observé : 19/27. T_terre jouable : 3/27.

| Contraste | valeur | log-odds agressif vs STOP | Holm famille |
|---|---|---|---|
| N_naval − C_none à S+1 (n = 27) | −0,0006 [−0,011 ; +0,009], 19/7, p 0,029 | +0,13 [+0,01 ; +0,34], 15/12, p 0,70 | non rejet (p_adj 0,087) / non rejet |
| N_naval − C_none à l'atterrissage (n = 21) | **+0,197 [+0,109 ; +0,282]**, 20/1, p 2,1e-5 | +0,82 [−0,72 ; +2,14], 13/8, p 0,38 | rejet / non rejet |

- Observations N ≠ C à S+1 : de nouveau surtout les jetons joueurs (25/27) ; self 2/27, attaques et unités 0/27. Patching : jetons joueurs = 1,00.
- Exploratoire :
  - fraction espérée ATTACK_PLAYER −0,036 (0/14) ;
  - log-odds d'attaque de l'adversaire +17,4 (3/0, n = 3 seulement) ;
  - suivi : tuiles de la politique −1 334 [−2 695 ; −445] et de l'adversaire −819 [−1 643 ; −175] à 20 décisions ; aucune mort.
- **Réplication e07/e08** : la hausse de la valeur à l'atterrissage se réplique (CAUSAL LOCAL sur 2 checkpoints, 1 carte). La hausse de la valeur à S+1 ne se réplique pas sur e07. Le log-odds agressif n'est significatif nulle part.


## 6. Sondes : le réseau représente-t-il menace, faiblesse de cible, besoin d'escorte AU-DELÀ de ses entrées ? [M]

Outil : `rerun.py probes`. Le critère est PRÉ-ENREGISTRÉ (`PREREG_RERUN`) : la sonde sur ctx final (ou L1) doit battre (i) les entrées brutes résumées, (ii) les entrées brutes complètes (vecteur self, tous les jetons joueurs et attaques aplatis) et (iii) le réseau non entraîné. L'IC bootstrap par groupes de la différence d'AUC/R² doit exclure 0, à la fois sur le split par cartes tenues à l'écart (Asia, World) et sur le test hors distribution, c'est-à-dire les états S+1 du Forge (sonde entraînée sur val_common_v3 et appliquée telle quelle).

Données : 3 000 états de val_common_v3, hors apparition, 5 cartes.

Contrôles :
- sham : le hook identité à L1 donne un ctx identique bit à bit (True pour e08) ;
- labels permutés : AUC 0,51 (max 0,58 sur 10 permutations) et R² ≤ 0 ;
- réseau non entraîné, même graine.

Labels :
- `threat` = self[17], une **entrée**. C'est le contrôle positif : « au-delà » est impossible par construction.
- `faiblesse_cible` = 1 − min sur les joueurs attaquables de min(4, troupes/mes troupes)/4. C'est une fonction **non linéaire** des entrées.
- `dead_within_20` : issue **future**, que la politique n'observe jamais.

Sources : `reports/neural_lab/rerun/sondes_{e07,e08,d3}.json`. Métrique : AUC pour `dead_within_20`, R² sinon. Le test se fait sur les cartes tenues à l'écart (n = 1 095). Les IC sont des bootstraps par épisodes de la **différence** appariée.

| Checkpoint | Label | split cartes : brut résumé / brut complet / non entraîné / **ctx** / L1 | ctx − brut résumé [IC] | ctx − brut complet [IC] | hors distribution Forge (n états) : brut résumé / brut complet / **ctx** | critère ctx / L1 |
|---|---|---|---|---|---|---|
| e07 | dead_within_20 | 0,935 / 0,878 / 0,855 / **0,944** / 0,945 | +0,010 [−0,011 ; +0,037] | +0,067 [+0,025 ; +0,119] | (255, 2 positifs) 0,84 / 0,92 / **0,90** | non / non |
| e07 | threat (entrée) | 1,000 / 1,000 / 0,990 / **0,722** / 0,993 | −0,278 | −0,278 | (255) 1,00 / 1,00 / **−180** | non / non |
| e07 | faiblesse_cible | 0,650 / 0,473 / 0,320 / **0,557** / 0,483 | −0,094 [−0,283 ; +0,032] | +0,084 [−0,143 ; +0,242] | (255) −18,3 / −14,1 / **0,08** | non / non |
| e08 | dead_within_20 | 0,935 / 0,878 / 0,855 / **0,941** / 0,939 | +0,006 [−0,012 ; +0,031] | +0,063 [+0,021 ; +0,116] | (348, 5 positifs) 0,65 / 0,93 / **0,87** | non / non |
| e08 | threat (entrée) | 1,000 / 1,000 / 0,990 / **0,729** / 0,995 | −0,271 | −0,271 | (348) 1,00 / 1,00 / **−61** | non / non |
| e08 | faiblesse_cible | 0,650 / 0,473 / 0,320 / **0,481** / 0,405 | −0,169 [−0,291 ; −0,069] | +0,009 [−0,142 ; +0,124] | (348) −26,0 / −27,4 / **−1,1** | non / non |
| dagger3 | dead_within_20 | 0,935 / 0,878 / 0,855 / **0,939** / 0,929 | +0,004 [−0,016 ; +0,029] | +0,061 [+0,019 ; +0,112] | (111, 0 positif) non calculable | non / non |
| dagger3 | threat (entrée) | 1,000 / 1,000 / 0,990 / **0,733** / 0,995 | −0,267 | −0,267 | (111) 1,00 / 1,00 / **−161** | non / non |
| dagger3 | faiblesse_cible | 0,650 / 0,473 / 0,320 / **0,623** / 0,608 | −0,027 [−0,118 ; +0,071] | +0,151 [+0,010 ; +0,285] | (111) −171 / −189 / **−9,4** | non / non |

Lecture :
- **Aucun label, aucun checkpoint ne passe le critère pré-enregistré, ni avec ctx ni avec L1.**
- Le risque de mort est décodable (AUC ≈ 0,94), mais pas mieux que depuis les entrées brutes résumées : la différence vaut +0,004 à +0,010 et l'IC contient 0 pour les 3 checkpoints. Le réseau entraîné bat bien le réseau non entraîné (+0,08) et le brut complet aplati (+0,06), mais ces deux références sont plus faibles que le résumé brut.
- La faiblesse de cible est mieux décodée depuis le résumé brut (qui contient max et moyenne des jetons joueurs) que depuis ctx.
- La menace, qui est une entrée, se **perd** en partie au ctx final (R² 0,72–0,73). En hors distribution, son R² est fortement négatif au ctx, alors que le brut reste à 1,00 : la lecture linéaire de ctx ne s'extrapole pas aux états Forge.
- Contrôles :
  - sham identique (3/3) ;
  - labels permutés : AUC 0,49–0,51 (max 0,60 sur 10) et R² ≤ 0,002 (max sur 10) ;
  - même graine de réseau non entraîné pour les 3 checkpoints (valeurs identiques, attendu).

## 7. Synthèse multi-tests (Holm global) [M]

Source : `reports/neural_lab/rerun_synthese_v2.json` (`bash ofsi/rl2/neural_lab/run_synthese.sh`).

Holm porte sur les **30** tests primaires pré-enregistrés :
- 15 tests menace (5 runs × 3) ;
- 6 tests cible v2 (e08, e07) ;
- 8 tests naval (e08, e07 ; S+1 et atterrissage) ;
- le McNemar Q1.

Critère GÉNÉRALISÉ (pré-enregistré) : rejet Holm global de même signe sur ≥ 2 checkpoints ET ≥ 2 cartes.

| Famille / contraste / métrique | Runs rejetés après Holm global (p ajusté) | Étiquette |
|---|---|---|
| Q1 : morts avant intervention, v1 vs corrigé | 38/0 discordantes, p_adj 2,2e-10 | CAUSAL LOCAL : cause = correctif n_start |
| menace A − B, valeur | e08 Eu (1,1e-5), e07 NA (3,7e-5), e08 NA (3,5e-6), dagger3 Eu (3e-7) ; e07 Eu non (0,11) | **GÉNÉRALISÉ** |
| menace A − B, efrac ATTACK_NEUTRAL | e07 Eu (8e-7), e08 Eu (1,3e-4), e07 NA (4e-4), e08 NA (0,02) ; dagger3 non (0,79) | **GÉNÉRALISÉ** |
| menace A − B, log-odds agressif | e07 Eu (2,3e-4) seulement ; e07 NA 0,057, e08 NA 0,059, dagger3 0,22, e08 Eu 0,47 (même signe partout) | CAUSAL LOCAL |
| cible v2 W − F, valeur / log-odds ATTACK_PLAYER(adv) / efrac ATTACK_PLAYER | e08 (4e-4 / 4e-4 / 2e-5) ; e07 non (n = 3) | CAUSAL LOCAL |
| naval N − C à S+1, valeur | e08 (0,015) ; e07 non (0,29) | CAUSAL LOCAL |
| naval N − C à l'atterrissage, valeur | e08 (0,008), e07 (4e-4) | CAUSAL LOCAL (2 checkpoints, 1 carte) |
| naval, log-odds agressif (S+1 et atterrissage) | aucun | OBSERVÉ / non concluant |

**Attention.** GÉNÉRALISÉ qualifie ici la **réaction de la politique** à une manipulation contrôlée, pas une représentation interne. Le patching montre que cette réaction passe par des entrées directes : troupes entrantes dans le vecteur self, troupes de l'adversaire dans son jeton.

## 8. Réponse honnête

**Question : le réseau représente-t-il la menace, la faiblesse d'une cible et le besoin d'escorte au-delà du décodage trivial de ses entrées ?**
**Réponse : non démontré, pour les trois. Résultat négatif, et le seul que les données soutiennent.**

1. **Menace : réaction comportementale GÉNÉRALISÉE, mécanisme trivial.**
   - **[M] Ce qui est établi.** Sous une attaque massive, comparée à une attaque faible, les cinq runs vont dans le même sens : la valeur monte, le log-odds agressif baisse de 1,6 à 2,35 nats, la fraction d'expansion neutre baisse, et le pointeur vise davantage l'attaquant (exploratoire, 20/0 à 27/0). Après Holm global, deux effets sont GÉNÉRALISÉS : la valeur (e08, e07 NA, e08 NA, dagger3) et l'expansion neutre (e07 et e08, deux cartes). Le log-odds agressif n'est rejeté que pour e07 Europe : les quatre autres runs ont p_adj 0,057–0,47, malgré le même signe partout.
   - **[M] Mécanisme.** Le contraste de log-odds est porté à ≥ 98 % par le **vecteur scalaire self** dès L1, et 103–127 % dès l'embedding. Ce vecteur contient directement « troupes entrantes / max » (self[17]), si bien qu'une sonde linéaire retrouve cette entrée avec R² = 1,00 depuis les entrées brutes et l'embedding.
   - **[H]** Rien n'indique une représentation de la menace au-delà de cette entrée. La sonde `threat` est un contrôle positif ; elle se dégrade d'ailleurs au ctx final (R² 0,73), elle ne s'enrichit pas.
2. **Cible faible : réaction forte et causale, portée par le jeton de l'adversaire.**
   - **[M]** Quand l'adversaire vide ses troupes (e08), la politique l'attaque beaucoup plus : log-odds +30,7, pointeur sur l'adversaire +0,48, avec une fraction plus petite (−0,44). Le patching attribue 100 % de l'effet aux jetons joueurs (le ratio de troupes de l'adversaire est une entrée, `player_feat[2]`).
   - **[M]** La sonde `faiblesse_cible` (non linéaire) ne passe pas le critère pré-enregistré : sur le split par cartes, ctx fait moins bien que les entrées brutes résumées (e08 : 0,48 contre 0,65) et ne bat pas les entrées brutes complètes (e08 : +0,009 [−0,14 ; +0,12]).
   - **[M]** Le piège (P) est indiscernable de W à S+1 par construction. La réaction différente après le rappel ne montre aucun coût mesurable.
3. **Escorte / invasion navale : non testable dans le profil v3.**
   - **[F]** Il n'y a pas d'action d'escorte ni d'unités ennemies dans l'observation.
   - **[M]** Le transport en mer n'est vu qu'à travers la baisse des troupes de l'adversaire (jetons joueurs, 28/28). La « réaction » naval − aucun à S+1 est donc une réaction de cible faible : valeur +0,11, log-odds d'attaque de l'adversaire +25,8 ; le log-odds agressif global n'est pas significatif.
   - **[M]** À l'atterrissage, la valeur monte (+0,15) mais l'agressivité ne change pas significativement.
4. **Risque de mort à 20 décisions** (issue future, label le plus exigeant).
   - **[M]** Décodable (AUC 0,94), mais **pas mieux que depuis les entrées brutes résumées** : différence +0,004 à +0,006 sur le split par cartes, IC contenant 0, sur e08 et dagger3.
   - **[M]** Le test hors distribution n'est pas informatif : 5 positifs (e08), 0 (dagger3).
5. **Lentille jacobienne.**
   - **[M]** Le sous-espace de ~4 directions du jeton self qui contrôle conjointement toutes les familles d'actions se réplique sur 3 checkpoints. Son ablation coûte ×330–445 en KL contre ×17–23 pour le réseau non entraîné.
   - **[H]** C'est une propriété du goulot ctx → têtes partagées, pas la preuve d'une représentation stratégique.

## 9. Limites

- **Adversaire scripté simple et passif après S** : les familles mesurent une réaction locale au 1er sous-pas, pas une stratégie. Aucune partie complète, aucune victoire officielle et aucune mesure de force n'en découle.
- **Sélection** : avec n_start corrigé, la politique élimine souvent l'adversaire scripté avant la bifurcation (e07 Europe : 103/216). Les instances analysées sont celles où l'adversaire survit, et le rendement est donc faible (e07 Europe : 26/216).
- **Covariables non séparables** :
  - menace : l'adversaire a réellement envoyé ses troupes, donc son jeton change ;
  - cible v2 : le tiers attaqué voit une attaque entrante ;
  - naval : seuls les jetons joueurs diffèrent (baisse des troupes de l'adversaire), et l'invasion elle-même est invisible à S+1.
- Familles : Europe seulement, donc GÉNÉRALISÉ impossible pour elles par construction (critère : ≥ 2 cartes). Les runs e08/NA/dagger3 de la menace sont sans réinjection moteur.
- **Suivi exploratoire** : paires = instances × 2 répétitions RNG non indépendantes, d'où des IC optimistes. McNemar sur la survie : 0 discordance partout, sans puissance.
- **Sondes** :
  - hors distribution, `dead_within_20` n'a que 5 positifs sur 348 états Forge (e08) et 0 sur 111 (dagger3), donc AUC instable ou non calculable ;
  - pour `faiblesse_cible` et `threat`, le R² hors distribution est négatif pour presque tous les jeux de features (la distribution des labels Forge diffère de val_common_v3), si bien que des différences « significatives » entre R² négatifs ne veulent rien dire ;
  - la seule condition qui tranche est donc le split par cartes, et elle échoue.
- **Écarts au plan** :
  - cible_faible v1 abandonnée pour v2 (amendement 3) après constat de manipulation inexécutable ; aucun contraste v1 n'existait (0 paire) ;
  - extension de cible v1 arrêtée ;
  - la 1re tentative de sondes dagger3 a été tuée par manque de mémoire (deux sondes simultanées, ~4 Go chacune) puis relancée seule. Les résultats ne dépendent pas de ces incidents.
- Les checkpoints sont v3. La « conscience » de l'escorte ou des unités navales ennemies n'est pas mesurable dans ce profil.

## 10. Outils et tests

Code (`ofsi/rl2/neural_lab/`) :
- `rerun.py` : `prereg` (pré-enregistrement + amendements 1–3), `compare` (ancien vs corrigé par graine, McNemar, contrôle sur graines identiques), `probes` (critère « au-delà des entrées », test hors distribution Forge), `synthese` (Holm global + critère GÉNÉRALISÉ), `rendement` (règle d'extension).
- `families.py` : familles `cible_faible` (intents `attack_neutral` v1 et `attack_third` v2) et `invasion_navale` (moteur + analyse : contrastes, Holm par famille, différence d'observation par groupe, patching par groupe, suivi).
- `probes.compare_probes` : différence appariée d'AUC/R² contre une référence, bootstrap par groupes, mode hors distribution.
- `forge.py` : hook `extra_bifurcation_ok`, comptage d'embargos et d'ordres à l'apparition.
- `pilot.py` : provenance MASKSTOP/NSTART et option `--no-reinject`.
- `ofsi/rl2/env2_multi.py` : correctif `OFSI_NSTART_FIX`.
- Files d'exécution : `run_queue.sh`, `run_queue2.sh`, `run_queue3.sh` (deux voies, un processus lourd par voie) et `run_rerun_analyse.sh`.

Tests :
- `ofsi/rl2/neural_lab/test_rerun.py` : **34 PASS** hors moteur ; **43/43 PASS** avec `--engine --ckpt runs/_snap/spawn_it1_e08.pt`, dont le correctif n_start sur une vraie partie (self[19] = 0,986 corrigé contre 73,0 avec `OFSI_NSTART_FIX=0`) et une instance cible_faible_v2 complète : fidélité, W affaiblit l'adversaire (11 635 contre 155 112), P a la même observation que W à S+1, le rappel rend des troupes, même action de la politique en S, sham identique.
- Le test d'origine `test_neural_lab.py` donne 25/25 PASS hors moteur.

Rappel P effectif (troupes de l'adversaire en P > 1,2 × W, une décision après le rappel) : 36/42 couples instance × répétition dans cible2 e08.

Données : `reports/neural_lab/rerun/` (JSON bruts, observations npz, analyses, sondes, lentilles). Synthèse : `reports/neural_lab/rerun_synthese_v2.json`. Comparaison Q1 : `reports/neural_lab/rerun_compare_e07_europe.json`.
