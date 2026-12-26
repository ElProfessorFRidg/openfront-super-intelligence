# Pré-enregistrement E4 — confirmation de `sam` contre v5 (suite d'E2)

**Statut : écrit le 2026-12-10 (≈ 01:40 UTC, commit 136c392), AVANT toute partie du bloc 96 M.** (Heure corrigée après lancement : la première version indiquait par erreur ≈ 02:10 ; aucun autre changement.) Aucune graine 96 000 001+ n'a été jouée à la rédaction. Plan figé dans `ofsi/rl2/e4_verdict.py` (`PLAN`, empreinte **`PLAN_SHA256 = 34985e1d882833f72c899f469c02ee53ca0eaf4c27dcc7a193bd3609fa06bdc6`**, affichée par `python ofsi/rl2/e4_verdict.py --plan`). Ce document ne sera plus modifié après le premier lancement ; toute correction sera un amendement daté.

## 1. Motivation (ce qu'E2 a montré et n'a pas montré)
- E2 (bloc 92 M, `docs/PREREGISTRATION_E2.md`, `reports/e2/verdict.json`) a **confirmé** `sam` > `hold` à budget égal (+7,5 pts de victoires, Holm 0,0081) et n'a **pas** confirmé `hold` > v5.
- `sam` contre v5 n'était **pas** un test pré-enregistré d'E2 : +5,6 pts bruts (136 contre 116 victoires sur 360), descriptif seulement. Cet écart a été lu après coup : il est probablement surestimé (malédiction du gagnant). E4 est le test confirmatoire de cette hypothèse, sur un bloc de graines neuf.
- Règle `sam` (inchangée, `ofsi/rl2/teacher_e2.py`) : quand l'agent **mène** et occupe au moins **25 %** des terres, il cesse de dépenser pour les villes (construction et amélioration) et consacre l'or libéré aux lanceurs SAM. Sinon il joue exactement v5 (même consommation d'aléatoire, testé).

## 2. Hypothèse et bras
- **H (primaire)** : `sam` gagne plus de parties que v5.
- **Témoin** : `e2:{"e2_mode": "none", "trig_share": 0.25}` = v5 inchangé, avec un déclencheur « fantôme » au **même seuil 0,25** que le bras (leçon A2 d'E2 : un témoin lancé avec un seuil différent avait fait refuser le premier verdict d'E2).
- **Bras** : `e2:{"e2_mode": "sam", "trig_share": 0.25}`.
- Profil `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share`, démon instrumenté `perf/e2_overlay.sh` (comme E2), horizon 2 500 décisions, Medium, overtime.

## 3. Graines, cartes, effectif
- **Bloc NEUF 96 000 001 – 96 001 080** : NorthAmerica puis Europe, × 20 puis 100 bots, × 270 parties par cellule (ordre d'`eval_big.specs`). **1 080 paires**, chaque graine jouée dans **les deux bras** (aucune imputation).
- **Identité technique** : `bg96900001`–`bg96900010` (NorthAmerica, 20 bots), témoin joué deux fois ; résultats identiques exigés, sinon arrêt. Issues non interprétées.
- Bloc ajouté à `PREREG_SEED_BLOCKS` (`ofsi/rl2/reserved.py`, `e4_sam_vs_v5`). Interdits : 82 M (confirmation finale), cartes GiantWorldMap, Australia, MiddleEast ; aucun bloc déjà consommé (72–81 M, 90–95 M) ; 93 100 001–93 100 540 (G3, réservé).
- Population identique à celle d'E2 (NorthAmerica, Europe). Asia et World ne sont pas testés.

## 4. Analyse (une seule, à 1 080 paires)
- **Primaire** : victoires `sam` vs témoin, McNemar **exact bilatéral**, α = 0,05. **SUCCÈS** si p ≤ 0,05 **et** paires « sam seul » > « témoin seul ». **ÉCHEC** (résultat négatif consigné) si p ≤ 0,05 dans l'autre sens. Sinon **NON CONFIRMÉ** (un test non significatif n'est pas une égalité). Différence en points et IC 95 % de Newcombe pour paires rapportés.
- **Secondaire** (Holm, α = 0,05) : survie `sam` vs témoin.
- **Descriptif** (aucun test) : par cellule carte × bots ; sur les graines déclenchées : MIRV reçus, tuiles retirées, ogives interceptées, part finale (`e2_verdict.describe`).
- **Aucune analyse intermédiaire.** Pendant l'exécution, seule la télémétrie aveugle est consultée et publiée (`python perf/e2_telemetry.py --exp e4`, STR-097 : présence de la clé `error` et graine seulement).

## 5. Puissance (calculée avant toute partie, `ofsi/rl2/power.py`)
Discordance des victoires `sam` contre témoin observée en E2 : 94 / 360 = **0,26** (57 « sam seul », 37 « témoin seul » ; bloc 92 M, déjà consommé, utilisé ici seulement pour dimensionner). McNemar exact, α = 0,05 bilatéral :
- +5,6 pts : n = 679 pour 80 % ; **à 1 080 paires : 0,947** ;
- +5,0 pts : n = 849 pour 80 % ; à 1 080 : 0,889 ;
- +4,0 pts : n = 1 317 pour 80 % ; à 1 080 : 0,714.
(`python ofsi/rl2/power.py --discord 0.26 --gain 0.04,0.05,0.056 --alpha 0.05 --side cand --n 1080`.) Un effet réel plus petit que +4 pts a de bonnes chances de ne pas être détecté. L'effectif de 1 080 a été choisi d'abord avec un calcul plus prudent (α = 0,025 bilatéral : 0,61 / 0,83 / 0,91) ; il est conservé. Un plan séquentiel (3 regards O'Brien-Fleming) ne réduisait l'effectif moyen sous H1 que d'environ 10 % ; il est écarté au profit d'une analyse unique.

## 6. Contrôles (REFUS du verdict, code 7, `ofsi/rl2/e4_verdict.py`)
Graine manquante, en erreur, hors plan ou en double ; agent, horizon ou profil différents du plan ; `git_dirty` vrai ou inconnu dans une partie ; adaptateur ou moteur différents entre parties ; contenu de `ofsi/` ou `adapter/` différent entre les HEAD enregistrés ; graine déclenchée dans un bras et pas dans l'autre ; une graine **non déclenchée** différente du témoin sur (fin, victoire, survie, tick, décisions, tuiles_hist, tuiles finales, rang, part). Selftest synthétique des 9 cas (`--selftest`) au vert avant le lancement. Le contrôle des HEAD a été vérifié sur les données réelles d'E2 : il détecte le correctif A1 appliqué entre les bras d'E2.

## 7. Exécution et coût
`nohup bash perf/run_pipeline_e4.sh 4 >> /tmp/e4_pipeline.log 2>&1 &` (reprenable : `eval_resume`, étape terminée sautée). 2 180 parties (20 d'identité + 2 × 1 080). **ESTIMÉ** (débit de G2 : 15 à 95 parties/h, ≈ 45 en moyenne) : environ 2 jours, redémarrages du conteneur compris. `ofsi/` et `adapter/` ne sont plus modifiés pendant E4.

## 8. Ce que ce plan ne permet pas de conclure
Un SUCCÈS montrerait que la règle `sam` améliore v5 sur NorthAmerica et Europe à 20 et 100 bots, en Medium, horizon 2 500. Il ne montrerait ni un effet sur d'autres cartes (Asia, World, cartes finales), ni une progression **neuronale** (`sam` est une règle ajoutée au professeur v5), ni un gain contre les références publiques. Une adoption de `sam` comme nouveau professeur ne vaudrait que dans ce domaine.
