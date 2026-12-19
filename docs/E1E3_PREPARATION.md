# E1/E3 — préparation (STR-088 §A) : étape hors ligne, implémentation, validation, coûts

Date : 2026-12-05. Sous-agent Opus. Pré-enregistrement : `docs/PREREGISTRATION_E1E3.md` (plan SHA `6b8f37d5…93d8cf`). **Aucune partie E1/E3 n'a été jouée** ; le lancement complet est laissé à la session parente (après H6).
Légende : **MESURÉ** (lu/calculé, reproductible), **ESTIMÉ** (planification), **HYPOTHÈSE**.

## 1. Étape hors ligne (aucune partie) — `ofsi/rl2/e1_spawn_offline.py`

Méthode : pour chaque graine, `env2.Session.start` (réinitialisation du moteur + 1 tick de phase d'apparition, **aucune décision jouée**) → observation d'apparition exacte de l'évaluation ; scores masqués du pointeur par passe gloutonne (aucun tirage) pour it3, it2b, u782 ; choix de v5 reproduit ; descripteurs géographiques (`diag_na_geo`, cache par composante vérifié identique). Blocs : sel78 (270, rétrospectif, sert de validation) et bloc neuf E1/E3 (480 graines 91 M : **positions seulement**). Sorties : `reports/e1e3/offline_sel78.json` (+ `.rows.jsonl`), `reports/e1e3/offline_e1e3.json` (+ `.rows.jsonl`), `reports/e1e3/plan_tuiles.json`, `reports/e1e3/forced/*.json`. Reproduire : `PATH=$PWD/tools/node24/node_modules/.bin:$PATH OMP_NUM_THREADS=1 nice -n 15 env PYTHONPATH=. python ofsi/rl2/e1_spawn_offline.py --block sel78 --out reports/e1e3/offline_sel78.json` (≈ 3 min).

### 1(a) Mécanisme, ordre, permutation (MESURÉ)
- Candidats : `Session.start` tire 64 tuiles parmi `spawn_candidates(stride=10, min_tiles=40)` avec `random.Random(graine)`, puis les **trie par indice de tuile** (vérifié 750/750 états) ; mêmes candidats pour tous les agents d'une graine. Caractéristiques par candidat : (x/W, y/H, part de terre de sa masse continentale).
- v5 (`TeacherV2.act`) : `max(clé = (masse, rng.random()))`, rng = `Random(_id)` → uniforme parmi les ex æquo de masse maximale ; reproduit hors ligne **270/270** (sel78).
- Élève `spawngreedy` (`league.NeuralAgent`) : le pointeur est d'abord **échantillonné** (flux torch), puis remplacé par l'argmax des scores ; l'argmax hors ligne reproduit la tuile enregistrée dans sel78 **270/270 pour it3 et 270/270 pour it2b** (correspondance des indices correcte).
- L'observation d'apparition hors candidats (soi, joueurs, unités, grille, masques de types) est **identique dans les 750 états, toutes cartes confondues** : la grille est nulle au tick 1 et aucun joueur n'est encore apparu. La tête d'apparition est donc une **fonction fixe des seules (x/W, y/H, masse)** — elle ne voit ni densité, ni relief, ni carte.
- Permutation des emplacements (bank, masques) : scores exactement équivariants (écart max 0,0 sur 28 contrôles : 11 sel78 + 17 bloc 91 M) et même tuile choisie. Aucune égalité exacte de scores (l'ordre ne départage jamais).

### 1(b) Argmax ou distribution concentrée ? (MESURÉ) → **c'est l'argmax**
| carte (sel78) | it3 : masse sur ex æquo | entropie normalisée parmi ex æquo | écart top1–top2 (logit, méd.) | quasi-ex æquo < 0,1 | strate dense (nat_r400 > 21) : argmax / espérance sous p / v5 |
|---|---|---|---|---|---|
| NorthAmerica | 1,000 | 0,9995 | 0,003 | 100 % | **73/90** / 36 % / 26/90 |
| Europe | 1,000 | 0,9996 | 0,005 | 100 % | 0 (peu dense : **71/90** argmax contre 21/90 sample, 22/90 v5) |
| Asia | 1,000 | 0,9998 | 0,0004 | 100 % | 0 |

La distribution apprise ≈ uniforme parmi les candidats de masse maximale (imitation correcte de la règle de v5, n effectif ≈ nombre d'ex æquo : 33 NA, 26 Europe, 55 Asia) ; l'argmax d'une fonction presque plate choisit un extrême **systématique** de (x/W, y/H) : zone dense sur NA, zone peu dense en Europe. Même constat sur le bloc neuf 91 M (NA, 300 graines : argmax dense 225/300 ; sample 110 ; P_c 95 ; v5 108). it2b : même uniformité (0,9995) ; son argmax NA tombe 31/90 en strate peu dense (cohérent avec STR-087 : les distributions it2b/it3 ne sont pas assimilables). u782 (PPO) : un peu moins uniforme (0,992 ; écart top1–top2 0,06) ; argmax NA surtout intermédiaire (70/90). **Ceci n'indique rien sur l'effet de la position sur les issues** : c'est l'objet d'E1/E3.

### 1(c) Séparation des générateurs (MESURÉ, tests déterministes + 6 parties de validation)
- `spawn_decode.SpawnDecodeAgent` appelle toujours l'agent de base (même consommation), puis remplace le seul pointeur SPAWN ; l'uniforme d'apparition vient de SHA-256(sel | graine), sans état global ; les scores sont recalculés par passe gloutonne et l'état RNG torch est **vérifié inchangé**.
- Tests (`test_neural_modes_same_rng_and_legacy_argmax`, `test_teacher_rng_no_shift`) : pour native/argmax/sample/tie_uniform/geo_generic/forced, l'état RNG torch (élève) ou `random` (v5) après la décision d'apparition est identique à celui de l'agent legacy, le tirage suivant aussi ; les ordres hors SPAWN sont inchangés ; argmax = pointeur legacy.
- **Validation en partie réelle** (6 parties Asia-20, graine technique bg99900001, `nice 15`, 2 voies × 1 travailleur ; `reports/e1e3/validation/`) : (G1) legacy `spawngreedy:it3` = (G2) `spawndec:argmax` = (G5) `spawndec:forced` sur sa propre tuile, et (G3) legacy `teacher5` = (G4) `spawndec:forced` sur sa propre tuile : **identité exacte** sur 12 champs (fin, victoire, survie, tick, décisions, `tuiles_hist`, tuiles finales, rang, part, registre complet, invalides, ordres exécutés). (G6) `sample` : tuile jouée = tuile prévue hors ligne. Tuile acceptée = tuile choisie dans les 6 parties. (Il s'agit de contrôles techniques, pas d'une mesure : l'issue de ces parties n'est pas interprétée.)
- Observation de conception : avec un uniforme commun, `sample` choisissait la même tuile que `tie_uniform` sur 39/90 (NA) à 77/90 (Europe) graines sel78 → le mode `sample` a son propre sel (`ofsi-spawn-sample-v1`) pour ne pas dupliquer A1 (sur le bloc 91 M : A1 = A2 sur 9/300 graines NA seulement).

## 2. Implémentation (ce qui est prêt)
- `ofsi/rl2/spawn_decode.py` : modes `native`, `argmax`, `tie_uniform`, `sample`, `geo_generic`, `forced` ; décodage legacy et checkpoints **non modifiés** ; mode choisi par la spécification d'agent `spawndec:<mode>[:<fichier>]:<base>`.
- `ofsi/rl2/eval_e1e3.py` : `eval_big.play` inchangé + enveloppe posée localement au travailleur ; manifeste de reprise = manifeste eval_big (agent complet, SHA du checkpoint et du fichier de tuiles) + SHA des modules spawndec ; bloc `spawn_decodage` par partie ; incohérence de tuile → partie en erreur ; garde-fou de graines (91 M ; 99,9 M seulement en validation).
- **Provenance / PERF_DEFAULTS** : non modifiés, volontairement. Le mode fait partie de l'identité de l'agent (manifeste, `integrite.agent`, `spawn_decodage`) ; ajouter une clé à `eval_resume.PERF_DEFAULTS` pendant H6 aurait changé `profil.perf` du second bras H6 → REFUS de `h5_verdict` (« drapeaux différents »). Testé : `PERF_DEFAULTS` ne contient aucune clé d'apparition ; changer de mode change le manifeste (reprise refusée).
- `ofsi/rl2/e1e3_verdict.py` : plan figé, REFUS (code 7), familles Holm E1/E3, garde-fous, futilité, secondaires (A/A, 2×2, croissance, territoire, coût, couverture).
- `ofsi/rl2/e1_spawn_offline.py` : étape hors ligne, plan de tuiles, fichiers d'échange.
- `perf/run_pipeline_e1e3.sh` : reprenable, **non lancé** ; refuse de démarrer si une autre évaluation tourne (sauf `E1E3_ALLOW_CONCURRENT=1 WORKERS≤2`), si `ofsi/`/`adapter/` sont sales, si le SHA d'it3 diffère, si les tests échouent ; adaptateur figé au commit 7bd535e (recopié seulement si aucune évaluation ne tourne).
- Tests : `PYTHONPATH=. python ofsi/rl2/test_spawn_decode.py` → **12/12 OK** ; `test_diag_na.py` 11/11 et `test_h5_verdict.py` inchangés et OK.

## 3. Coûts (ESTIMÉ, temps par partie mesurés sur sel78 v5 avec 4 travailleurs + PPO concurrent : NA ≈ 226 s, Europe ≈ 337 s, Asia ≈ 32 s)
| étape | parties | heures-travailleur | ≈ heures murales à 4 travailleurs |
|---|---|---|---|
| NA1 pour A0, A2, A1 (puis futilité) | 450 | 28 | 7 |
| NA1 pour B0–B3 | 600 | 38 | 9,4 |
| NA2 (A0, A1, A2, B0–B3) | 1 050 | 66 | 16,5 |
| CTRL (A0, A1, A2, B0, B1) | 900 | 46 | 11,5 |
| **Total** | **3 000** | **≈ 178** | **≈ 45** |
| facultatif A3 (NA) | 300 | 19 | 4,7 |
| économie si arrêt pour futilité (A2 NA2+CTRL) | −330 | −19 | −4,7 |
Sur cette machine (4 cœurs), E1/E3 ne peut pas tourner en même temps que H6 sans l'allonger : lancer après H6 (ou sur un PC autorisé, avec le même adaptateur figé).

## 4. Ce qui reste / risques à traiter par la session parente
1. **H6 et `git_dirty`** : des fichiers de ce travail sont déjà suivis (commit e63d1b5) puis modifiés ici ; tant qu'ils ne sont pas commités, tout NOUVEAU processus `eval_big` (le second bras H6, it2b, démarrera à la fin du bras PPO : 56/270 parties à 15 h 45 UTC, fin ESTIMÉE vers 20 h UTC) enregistrera `git_dirty = True` → REFUS de `h5_verdict`. **Commiter ces fichiers avant le démarrage du second bras H6.**
2. Commiter le pré-enregistrement, `reports/e1e3/plan_tuiles.json`, `reports/e1e3/forced/*.json` (SHA inscrits dans le plan) **avant** tout lancement ; puis lancer `perf/run_pipeline_e1e3.sh` après H6.
3. `adapter/` évolue (E2) : `perf_provenance` hache `adapter/` → si E2 modifie `adapter/` pendant E1/E3, les reprises seront refusées (échec sûr) ; geler `adapter/` pendant E1/E3 ou exécuter E1/E3 depuis un clone figé.
4. Inconnus : effet de la position sur les issues (E1), écart de compétence à position commune (E3) ; comportement de `geo_generic` (règle ad hoc, exploratoire ; ignore les bots) ; réplication sur u782 et sur d'autres cartes (à pré-enregistrer séparément).
