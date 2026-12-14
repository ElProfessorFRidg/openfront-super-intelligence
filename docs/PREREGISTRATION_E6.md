# Pré-enregistrement E6 — ablation de la rupture d'alliance dans `sam_pression` (NorthAmerica)

**Statut : écrit le 2026-12-14 (≈ 03:10 UTC), AVANT toute partie du bloc 98 M** (bloc principal 98 000 001 – 98 001 080, identité 98 900 001 – 98 900 010 ; aucune graine 98 M n'a jamais été jouée). Plan figé dans `ofsi/rl2/e6_verdict.py` (`PLAN`, empreinte **`PLAN_SHA256 = 386a743e6a1e6168891c39b24c828a00fb009e2911fc965c9dc7b0ad02e4f7d7`**, affichée par `python ofsi/rl2/e6_verdict.py --plan`). Ce document ne sera plus modifié après le premier lancement ; toute correction sera un amendement daté.

## 1. Motivation
- E5 (bloc 97 M, `reports/e5/verdict.json`, plan 13caa3fc) : `sam_pression` (attaque + bateau + rupture d'alliance, sous le déclencheur de `sam`) bat `sam` sur les victoires en NorthAmerica, **+7,96 pts**, IC95 [+4,89 ; +11,02], p = 5,5e-7, mais **dégrade la survie de 1,57 pt** (IC95 [−2,73 ; −0,45], p = 0,0076, rejet Holm). `sam_pression` est adopté comme professeur en NorthAmerica avec cette réserve.
- Contradicteur d'E5 (`docs/CHALLENGES.md` 2026-12-14), lecture **EXPLORATOIRE** (sous-groupes définis par le comportement après traitement, donc non causaux) : le bateau est le volet le plus actif (41 577 actions, 535 parties) ; les parties où la rupture a eu lieu **sans** bateau sont associées à des défaites (discordance victoires bras/témoin 5/30 pour la rupture seule, 4/23 pour rupture + attaque sans bateau), alors que rupture + bateau est associée à des gains (104/14). La rupture peut donc être nuisible, ou nécessaire à la conquête : la direction est inconnue, d'où un test **bilatéral**.

## 2. Bras
- **Témoin** : `sam_pression` complet, exactement le bras d'E5 : `e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}`.
- **Bras** : même règle **sans rupture d'alliance** : `e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": false}`. Quand tous les voisins frontaliers sont alliés, le bras n'ajoute rien (comportement de `sam`) ; tout le reste est identique (`ofsi/rl2/teacher_e2.py`, tests 27/27, dont `t_pression_bateau_rupture`).
- Profil `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share`, démon instrumenté `perf/e2_overlay.sh` (cache propre `~/.cache/ofsi_e6_overlay`), horizon 2 500 décisions, Medium, overtime.

## 3. Hypothèse et analyse (une seule, à 1 080 paires)
- **Primaire** : victoires sans rupture vs complet, McNemar **exact bilatéral**, α = 0,05. **SANS_RUPTURE_MEILLEUR** si p ≤ 0,05 et « bras seul » > « témoin seul » ; **RUPTURE_UTILE** si p ≤ 0,05 dans l'autre sens (résultat consigné) ; sinon **NON CONFIRMÉ** (un test non significatif n'est pas une égalité). Différence en points et IC 95 % de Newcombe rapportés.
- **Secondaire** (Holm, α = 0,05) : survie sans rupture vs complet.
- **Descriptif** (aucun test) : par cellule (20, 100 bots) ; sur les graines déclenchées : actions de pression ajoutées par type, MIRV reçus, part finale.
- **Règle de décision fixée d'avance** : le professeur NorthAmerica devient « sans rupture » si et seulement si le primaire conclut SANS_RUPTURE_MEILLEUR, ou si le primaire est NON CONFIRMÉ **et** la survie est significativement meilleure sans rupture (Holm). Dans tous les autres cas le professeur reste `sam_pression` complet.
- **Choix du primaire (écart avec la proposition initiale de `docs/CHALLENGES.md`)** : la proposition du 2026-12-14 visait la survie en primaire. Calcul de puissance fait AVANT tout jeu (`ofsi/rl2/power.py`, McNemar exact, α = 0,05, 1 080 paires) : avec la discordance de survie observée en E5 (≈ 3,4 %), la puissance n'est que de 0,32 à 0,41 pour un effet de 1 pt et de 0,65 à 0,78 pour 1,5 pt ; elle serait insuffisante. Les victoires (objectif de la mission) sont donc le primaire ; la survie reste testée en secondaire.
- **Aucune analyse intermédiaire.** Le journal du pipeline n'affiche plus aucune issue (`e2_eval.py` n'imprime que graine / ok / erreur, correction de l'objection 3 d'E5) ; seule la télémétrie aveugle est consultée (`python perf/e2_telemetry.py --exp e6`).

## 4. Graines, cartes, effectif
- **Bloc NEUF 98 000 001 – 98 001 080** : NorthAmerica, 20 puis 100 bots, 540 parties par cellule. **1 080 paires**, chaque graine jouée dans les deux bras.
- **Identité technique** : `bg98900001`–`bg98900010` (NorthAmerica, 20 bots), **chaque bras joué deux fois** (correction de l'objection 4 d'E5) ; issues identiques exigées, sinon arrêt.
- **Exclues** : 98 950 001 – 98 999 999 (réservées aux fumées techniques ; aucune n'est prévue). Bloc 98 M attribué (`reserved.PREREG_SEED_BLOCKS["e6_sans_rupture"]`). Interdits : 82 M, GiantWorldMap, Australia, MiddleEast, tout bloc déjà consommé.

## 5. Puissance (avant toute partie, `ofsi/rl2/power.py`, 1 080 paires, α = 0,05)
La discordance de victoires entre les deux variantes est inconnue ; elle devrait être inférieure à celle d'E5 (292 / 1 080 = 0,27), la rupture n'agissant que dans une partie des graines déclenchées.
- discordance 0,15 : +3 pts 0,698 ; +4 pts 0,917 ; +5 pts 0,988 ;
- discordance 0,25 : +3 pts 0,482 ; +4 pts 0,732 ; +5 pts 0,901.
Un effet de 2 pts ou moins a de bonnes chances de ne pas être détecté.

## 6. Contrôles (REFUS du verdict, code 7)
Tous ceux d'E5 (graine manquante, en erreur, hors plan ou en double ; agent, horizon ou profil différents ; `git_dirty` vrai ou inconnu ; adaptateur ou moteur différents ; `ofsi/` ou `adapter/` différents entre les HEAD enregistrés ; déclenchement différent entre bras ; graine non déclenchée différente ; démon exécuté, adaptateur et moteur propre identiques dans les métadonnées des deux bras). Selftest synthétique de 11 cas au vert.

## 7. Exécution
Le pipeline tourne depuis un **worktree git gelé** (`/home/user/ofsi_e6`, commit du pré-enregistrement), pour que le dépôt principal puisse évoluer pendant le run sans toucher au code exécuté ; `reports/e6` y est un lien vers `reports/e6` du dépôt principal (hors `ofsi/` et `adapter/`). Moteur, environnement Python et Node partagés en lecture (liens). Le contrôle « HEAD enregistrés » du verdict porte sur le commit du worktree.
`nohup bash perf/run_pipeline_e6.sh 4 >> /tmp/e6_pipeline.log 2>&1 &` (depuis le worktree, reprenable). 2 200 parties (40 d'identité + 2 × 1 080). **ESTIMÉ** (débit d'E5 ≈ 50 parties/h) : ≈ 44 h, recyclages compris.

## 8. Ce que ce plan ne permet pas de conclure
Seulement l'effet du volet « rupture » dans `sam_pression` en NorthAmerica, 20 et 100 bots, Medium, horizon 2 500. Rien sur l'Europe, Asia, World ou les cartes finales ; rien sur les volets bateau et attaque pris isolément ; pas de progression **neuronale** (règle scriptée du professeur) ; rien sur les références publiques.

## Amendement 1 — 2026-12-14 02:35 UTC (avant toute partie jouée du plan)
- **Horodatage** : l'en-tête indique « ≈ 03:10 UTC » par erreur ; le plan a été écrit puis commité à **02:24:08 UTC** (commit 032f34a, poussé avant tout lancement). Aucune autre modification.
- **Lancement 1 avorté (technique)** à 02:25 UTC : les 10 premières parties d'identité (`bg98900001-10`, témoin) ont toutes échoué AVANT de jouer avec « tsconfig du moteur non appliquee (useDefineForClassFields) », car le moteur est atteint par un lien symbolique depuis le worktree et `tsx` exige le chemin réel de la tsconfig (même cause que la note de `ofsi/rl2/test_escort.py`). 0 partie jouée, aucune issue produite. Fichiers déplacés tels quels dans `reports/e6_echec_lancement_1/` (trace), pas réutilisés.
- **Relance** à 02:31 UTC avec la seule variable d'environnement `TSX_TSCONFIG_PATH=/home/user/openfront-super-intelligence/vendor/openfront-engine/tsconfig.json` (chemin réel de la même tsconfig, moteur inchangé db8bf7c4) ; code, plan, graines et bras inchangés. Toute relance ultérieure (recyclage) doit passer cette même variable.
