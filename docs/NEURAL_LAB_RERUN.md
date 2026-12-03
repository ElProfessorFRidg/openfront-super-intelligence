# OFSI Neural Lab — relance corrigée (MASKSTOP=1 + correctif n_start), 2026-12-03

L'ancien rapport n'est pas modifié : `docs/NEURAL_LAB_PLAN.md` §5 et `reports/neural_lab/pilot_menace_reserve_v1.json` (appelés « v1 » ci-dessous).
Étiquettes : **[F]** fait lu dans le code ; **[M]** mesuré ici ; **[H]** hypothèse. Niveaux de preuve : OBSERVÉ / CORRÉLÉ / CAUSAL LOCAL / GÉNÉRALISÉ / HYPOTHÈSE (définitions : `PREREG_RERUN` de `ofsi/rl2/neural_lab/rerun.py`).

## 0. Résumé (chiffres bruts)

@@RESUME@@

## 1. Pré-enregistrement et provenance [F]

- `PREREG_RERUN` (constante de `ofsi/rl2/neural_lab/rerun.py`), commit **4500943** AVANT toute exécution. Amendement 1 (correctif n_start, analyse principale = MASKSTOP=1 + NSTART_FIX=1 ; MASKSTOP seul = bras de décomposition ; Q0 = les deux à 0) et amendement 2 (extension 72 → 216 graines, 072..215, si < 20 paires valides au lot 1, décidée sur le seul rendement) : commités AVANT les runs qu'ils gouvernent. `python ofsi/rl2/neural_lab/rerun.py prereg` les affiche.
- Moteur officiel (`vendor/openfront-engine`) en lecture seule, non modifié. Graines : préfixes `nl-menace-v1-`, `nl-cible-v1-`, `nl-naval-v1-` (graines Forge, chaînes hachées), index 000..215 ; aucune graine des plages 75 000 001+ ni ≥ 82 000 001 ; cartes Europe et NorthAmerica uniquement.
- Environnement : `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_MASKSTOP=1 OFSI_NSTART_FIX=1`, `OFSI_SPAWNFEAT=share` (e07, e08) ou `legacy` (dagger3). Checkpoints : e07 = `runs/_snap/spawn_e07.pt`, e08 = `runs/_snap/spawn_it1_e08.pt`, dagger3 (v5 distillé) = `runs/bc_v5_dagger3/ckpt_latest.pt`. Chaque JSON brut porte sa provenance (sha256 du checkpoint, variables d'environnement effectives, `maskstop_effectif`, `nstart_fix_effectif`).
- File d'exécution unique : `ofsi/rl2/neural_lab/run_queue.sh` (2 voies, un processus lourd par voie, `nice 19`), analyses : `run_rerun_analyse.sh`.

## 2. Découverte : le défaut n_start (plus important que MASKSTOP) [F + M]

- **[F]** `self[19] = nOthersAlive / n_start`. `Session` (env2.py) remet `step_i` à 0 à la fin de la phase d'apparition, si bien que `n_start = 1 + nOthersAlive` est posé à la 1re observation de jeu : l'entrée vaut ≤ 1 dans toutes les données d'entraînement. `MultiSession` (env2_multi.py) ne le faisait pas : `n_start` restait à 1 et l'entrée valait `nOthersAlive` (≈ 40–73), **≈ 250 écarts-types hors distribution**, dans **toute partie multi-agents** : Scenario Forge, mais aussi `league.py` et `vecselfplay.py` (qui importent `MultiSession`).
- **[M]** Conséquence observée sur e07 (Europe) : la politique émet `EMBARGO_ALL_ON` et finit par embarguer ≈ 54 joueurs dans 67/72 parties (moyenne 50,8 ; ≥ 10 joueurs). Corrigé : 0/216 parties (moyenne 0,32).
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

@@GENERALISATION@@

## 5. Nouvelles familles [M]

@@FAMILLES@@

## 6. Sondes : le réseau représente-t-il menace, faiblesse de cible, besoin d'escorte AU-DELÀ de ses entrées ? [M]

@@SONDES@@

## 7. Synthèse multi-tests (Holm global) [M]

@@SYNTHESE@@

## 8. Réponse honnête

@@REPONSE@@

## 9. Limites

@@LIMITES@@

## 10. Outils et tests

@@OUTILS@@
