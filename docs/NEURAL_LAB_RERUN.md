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

@@TABLE_Q1@@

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
