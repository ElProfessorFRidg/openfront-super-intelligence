# Pré-enregistrement E5 — règle « pression » ajoutée à `sam` (NorthAmerica)

**Statut : écrit le 2026-12-12 (≈ 07:10 UTC), AVANT toute partie du bloc principal 97 000 001 – 97 001 080 et des graines d'identité 97 900 001 – 97 900 010.** Seules les 40 graines techniques 97 950 001 – 97 950 040 ont été jouées (fumées de mise au point, `reports/e5/fumee_*`), et elles sont exclues de toute analyse. Plan figé dans `ofsi/rl2/e5_verdict.py` (`PLAN`, empreinte **`PLAN_SHA256 = 13caa3fc13cfd34be14620ca7f25ef6676ab31514498a73a365f09a67f1ad1b5`**, affichée par `python ofsi/rl2/e5_verdict.py --plan`). Ce document ne sera plus modifié après le premier lancement ; toute correction sera un amendement daté.

## 1. Motivation (ce qu'E4 a montré et ce que la mise au point a montré)
- E4 (bloc 96 M, `reports/e4/verdict.json`) a confirmé `sam` > v5 sur les victoires (+6,67 pts, IC95 [+3,76 ; +9,56]), mais le gain vient de l'Europe : en NorthAmerica, 74 « sam seul » contre 58 « v5 seul » (p = 0,19, descriptif). `sam` est adopté comme règle du professeur dans le domaine d'E4.
- Diagnostics hors ligne d'E4 (EXPLORATOIRES, `perf/e4_diag_*.py`, `reports/e4/diagnostic_*.json`) : en NorthAmerica, l'agent perd surtout en se faisant **dépasser sans MIRV** (54 % des défaites du témoin), en plafonnant vers 40-44 % de la terre contre un seuil de victoire ≈ 59,5 %. À part égale (≈ 0,31), l'agent qui se fera dépasser garde **77 %** de son maximum de troupes contre **28 %** quand il finira par gagner : il thésaurise au lieu de conquérir. Ces lectures sont corrélationnelles et ont servi à choisir l'hypothèse, pas à la tester.
- Mise au point de la règle sur 40 graines techniques (fumées 1 à 4, `docs/JOURNAL.md` 2026-12-12) : la version « attaque terrestre seule » n'agissait presque jamais (6 à 14 attaques pour ≈ 3 000 décisions déclenchées), car l'agent en tête n'a souvent **aucun joueur frontalier** (≈ 29 % des décisions déclenchées) ou n'a **que des alliés** comme voisins (≈ 18 %). Avec les extensions bateau et rupture d'alliance, la règle agit sur 503 décisions déclenchées sur 3 139 (16 %), dont 474 bateaux. Aucun résultat de ces fumées n'est cité comme preuve.

## 2. Règle testée (`ofsi/rl2/teacher_e2.py`, mode `sam_pression`, tests 27/27)
Sous le même déclencheur que `sam` (l'agent mène et occupe au moins 25 % de la terre hors retombées), après `sam`, et seulement si troupes / maximum ≥ **0,60** :
1. si un voisin frontalier est attaquable et qu'aucune attaque de joueur n'est déjà ordonnée : attaque du plus faible, dosage de v5 (≤ 1,67 × ses troupes, ≥ 1,22 ×, réserve de défense intacte) ;
2. sinon, s'il n'y a **aucun joueur frontalier** : bateau vers le joueur atteignable le plus faible (dosage de v5 pour les bateaux, jamais vers une terre neutre) ;
3. sinon, si **tous** les voisins frontaliers sont alliés : rupture de l'alliance avec le plus faible (l'attaque peut suivre aux décisions suivantes).
Hors déclenchement, le comportement est exactement celui de `sam` (testé).

## 3. Hypothèse et bras
- **H (primaire)** : `sam_pression` gagne plus de parties que `sam` en NorthAmerica.
- **Témoin** : `e2:{"e2_mode": "sam", "trig_share": 0.25}` (règle adoptée après E4).
- **Bras** : `e2:{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}`. Même seuil de déclenchement que le témoin (leçon A2 d'E2).
- Profil `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share`, démon instrumenté `perf/e2_overlay.sh`, horizon 2 500 décisions, Medium, overtime.

## 4. Graines, cartes, effectif
- **Bloc NEUF 97 000 001 – 97 001 080** : NorthAmerica, 20 puis 100 bots, 540 parties par cellule. **1 080 paires**, chaque graine jouée dans les deux bras (aucune imputation).
- **Identité technique** : `bg97900001`–`bg97900010` (NorthAmerica, 20 bots), témoin joué deux fois ; résultats identiques exigés, sinon arrêt.
- **Exclues** : 97 950 001 – 97 999 999 (graines techniques de mise au point). Bloc 97 M attribué (`reserved.PREREG_SEED_BLOCKS["e5_pression"]`). Interdits : 82 M, GiantWorldMap, Australia, MiddleEast, tout bloc déjà consommé.
- Europe, Asia et World ne sont **pas** testés : en Europe `sam` gagne déjà souvent (le levier MIRV suffit), et la question posée est celle de NorthAmerica.

## 5. Analyse (une seule, à 1 080 paires)
- **Primaire** : victoires `sam_pression` vs `sam`, McNemar **exact bilatéral**, α = 0,05. **SUCCÈS** si p ≤ 0,05 **et** « bras seul » > « témoin seul ». **ÉCHEC** (résultat négatif consigné) si p ≤ 0,05 dans l'autre sens. Sinon **NON CONFIRMÉ** (un test non significatif n'est pas une égalité). Différence en points et IC 95 % de Newcombe rapportés.
- **Secondaire** (Holm, α = 0,05) : survie `sam_pression` vs `sam`. La rupture d'alliance et les bateaux peuvent exposer l'agent : une perte de survie est un risque attendu, à rapporter quel que soit le primaire.
- **Descriptif** (aucun test) : par cellule (20, 100 bots) ; sur les graines déclenchées : actions de pression ajoutées par type, motifs de rejet, MIRV reçus, part finale.
- **Aucune analyse intermédiaire.** Pendant l'exécution, seule la télémétrie aveugle est consultée et publiée (`python perf/e2_telemetry.py --exp e5`).

## 6. Puissance (calculée avant toute partie, `ofsi/rl2/power.py`)
La discordance `sam_pression` contre `sam` est inconnue ; en NorthAmerica, E4 a observé 132 / 540 = 0,244 entre `sam` et v5. La pression agissant plus souvent (bateaux), une discordance plus forte est plausible. McNemar exact, α = 0,05 bilatéral, **à 1 080 paires** :
- discordance 0,25 : +4 pts 0,732 ; **+5 pts 0,901** ; +6 pts 0,975 ;
- discordance 0,30 : +4 pts 0,652 ; **+5 pts 0,840** ; +6 pts 0,946 ;
- discordance 0,35 : +4 pts 0,585 ; **+5 pts 0,780** ; +6 pts 0,909.
Un effet réel de +4 pts ou moins a de bonnes chances de ne pas être détecté.

## 7. Contrôles (REFUS du verdict, code 7, `ofsi/rl2/e5_verdict.py`)
Ceux d'E4 (graine manquante, en erreur, hors plan ou en double ; agent, horizon ou profil différents du plan ; `git_dirty` vrai ou inconnu ; adaptateur ou moteur différents ; `ofsi/` ou `adapter/` différents entre les HEAD enregistrés ; déclenchement différent entre bras ; graine non déclenchée différente du témoin), **plus**, à la suite de la contestation d'E4 : démon **exécuté** (`executed_daemon_sha256`), adaptateur et moteur propre identiques dans les métadonnées des deux bras. Selftest synthétique de 11 cas au vert. Le pipeline écrit son journal sans tampon (`PYTHONUNBUFFERED=1`), pour ne plus perdre de lignes aux recyclages du conteneur.
Limites connues reprises d'E4 : le contrôle de déterminisme ne porte que sur les graines non déclenchées ; l'identité technique compare les issues, pas les journaux d'instrumentation.

## 8. Exécution et coût
`nohup bash perf/run_pipeline_e5.sh 4 >> /tmp/e5_pipeline.log 2>&1 &` (reprenable). 2 180 parties (20 d'identité + 2 × 1 080). **ESTIMÉ** (débit d'E4 : 30 à 60 parties/h) : environ 2 jours, recyclages compris. `ofsi/` et `adapter/` ne sont plus modifiés pendant E5.

## 9. Ce que ce plan ne permet pas de conclure
Un SUCCÈS montrerait que la règle `pression` améliore `sam` en NorthAmerica à 20 et 100 bots, Medium, horizon 2 500. Il ne dirait rien de l'Europe (où elle pourrait nuire), d'Asia, de World ou des cartes finales, ne serait pas une progression **neuronale** (règle scriptée du professeur) et ne dirait rien des références publiques. Il ne dirait pas non plus lequel des trois volets (attaque, bateau, rupture) porte l'effet.
