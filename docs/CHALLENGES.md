# Registre de contestation (skill challenger-openfront)

Chaque expérience terminée est contestée ici avant d'être citée. Le nom du fichier de résultat sert de clé.

## 2026-12-12 — reports/e4/verdict.json
verdict : MIEUX (pré-enregistré « SUCCÈS ») — victoires `sam` vs v5 +6,67 pts, IC95 [+3,76 ; +9,56], McNemar exact p = 9,4e-6, 166/94 discordantes, n = 1 080 ; survie −0,46 pt, IC95 [−1,39 ; +0,45], NS.
outil : `ofsi/rl2/e4_verdict.py` (plan figé) ; `scripts/verdict.py` du skill non applicable (format `benchmarks/*eval*.json`), chiffres recalculés indépendamment par le contradicteur.
objections retenues : (1) gain porté par l'Europe, NorthAmerica non démontré (74/58, p = 0,19) ; (2) survie : 14/23 discordantes pour le témoin, innocuité non démontrée ; (3) contrôles d'intégrité du script plus faibles qu'annoncé, mais vérifications renforcées propres ; (4) descriptifs MIRV pas exactement reproductibles.
objections écartées : appariement, doublons, erreurs, recyclages, code modifié en cours de run (toutes vérifiées propres) ; analyse a posteriori (aucune).
symptômes : plafond du professeur (le gain vient d'une règle scriptée, pas de l'élève) ; généralisation (hétérogénéité par carte).
proposé :
1) Diagnostic hors ligne, sans nouvelle partie : pourquoi `sam` aide en Europe et pas en NorthAmerica (fréquence des MIRV/missiles reçus par carte, moment du déclenchement, or consacré aux SAM) — 1 à 2 h CPU ; sortie : hypothèse testable pour un plan neuf.
2) Confirmation de généralisation pré-enregistrée sur bloc neuf : `sam` vs v5 sur Asia et World (+ NorthAmerica en primaire séparé), avec contrôles d'intégrité renforcés (déterminisme sur graines gagnées, hachage surcouche, compteurs reprise) — ≈ 2 jours ; succès = McNemar p ≤ 0,05 par famille de cartes (Holm).
3) Distillation : réentraîner l'élève neuronal sur le professeur v5+`sam` (famille A/B du catalogue) pour transformer le gain scripté en progression neuronale — gros chantier, nécessite un plan dédié.
lancé : n° 1 fait le 2026-12-12 05:10 UTC (`perf/e4_diag_carte.py`, `reports/e4/diagnostic_carte.json`) : la protection SAM est identique sur les deux cartes, mais éviter un MIRV n'améliore les victoires qu'en Europe (témoin 83,3 % vs 48,8 %) et pas en NorthAmerica (31,0 % vs 31,8 %). Conséquence pour n° 2 : tester d'abord un `sam` conditionné à une menace MIRV observée et étudier les causes de défaite en NorthAmerica, avant d'étendre à Asia/World.
suite (05:25 UTC) : causes de défaite (`perf/e4_diag_defaites.py`) — en NorthAmerica l'agent perd surtout en se faisant dépasser sans MIRV (54 % des défaites témoin) en plafonnant ≈ 40-44 % de part contre un seuil ≈ 59,5 % ; en Europe il est à quelques points du seuil (≈ 51 %). Nouvelle méthode candidate n° 1 : règle de conversion de la tête (pression offensive quand l'agent mène et stagne), NorthAmerica en primaire, bloc neuf pré-enregistré.
suite (06:10 UTC) : état avant dépassement (`perf/e4_diag_depassement.py`) — à part ≈ 0,31 égale, troupes/maximum 0,77 (défaites NA) vs 0,28 (victoires NA), même avantage de troupes : thésaurisation des troupes en tête. Méthode candidate n° 1 mise à jour : règle « pression » (attaque quand l'agent mène et que troupes/max dépasse un seuil), test `sam+pression` vs `sam` sur bloc neuf, NorthAmerica en primaire. Réserve : instantanés non synchrones.

## 2026-12-14 — reports/e5/verdict.json
verdict : MIEUX (pré-enregistré « SUCCÈS ») — victoires `sam_pression` vs `sam` (NorthAmerica 20 + 100 bots) +7,96 pts, IC95 Newcombe [+4,89 ; +11,02], McNemar exact p = 5,5e-7, discordantes 189/103, n = 1 080 paires ; **survie −1,57 pt, IC95 [−2,73 ; −0,45], p = 0,0076, rejet Holm (dégradation significative)**.
outil : `ofsi/rl2/e5_verdict.py` (plan 13caa3fc, selftest 11/11), verdict recalculé à l'identique depuis les `.partial.jsonl` ; contradicteur neuf ayant recalculé sans importer le script (`reports/e5/contradicteur/recalcul_{a,b}.py`) : chiffres identiques.
objections retenues :
(1) MATÉRIELLE — coût en survie réel, plus marqué à 100 bots (morts discordantes 3/13, p = 0,021 ; 20 bots 7/14, p = 0,19). Bilan ≈ +86 victoires contre ≈ +17 morts : le SUCCÈS ne s'énonce qu'avec ce coût.
(2) MATÉRIELLE (exploratoire, sous-groupes définis par le comportement après traitement) — le volet actif est surtout le bateau (41 577 actions dans 535 parties) ; la rupture d'alliance SANS bateau est associée à des pertes (rupture seule 5/30, rupture + attaque sans bateau 4/23 en discordance victoires bras/témoin). Les trois volets ne sont pas validés séparément.
(3) MINEURE — `reports/e5/pipeline.log` affiche l'issue de chaque partie pendant le run ; non consulté (télémétrie publiée aveugle, effectif fixe, aucun arrêt anticipé, plan inchangé). À corriger dans le prochain pipeline (journal des issues hors du log lisible).
(4) MINEURE — l'identité technique ne rejoue que le témoin ; le bras n'est pas rejoué.
(5) MINEURE — bras joués successivement, non alternés ; compensé par 236/236 non déclenchées identiques et 844/844 premières décisions déclenchées identiques.
(6) MINEURE — deux empreintes d'adaptateur (bfdb9d… dans `.meta.json`, 17bafa… dans les lignes), chacune constante entre bras : périmètres de hachage différents, non élucidé.
objections écartées : intégrité des bruts (1 080/1 080, 0 doublon, 0 erreur), métadonnées identiques, code gelé (54 HEAD tous à diff nul sur ofsi/adapter/perf depuis 2a163da), victoire « grignotée » à l'horizon (aucune partie n'atteint l'horizon ; victoire = vainqueur moteur au seuil 80 %), déclenchement identique entre bras.
symptômes : plafond du professeur (gain d'une règle scriptée, pas de l'élève) ; diplomatie / survie (la rupture d'alliance expose) ; généralisation non testée (Europe, Asia, World).
proposé :
1) Ablation pré-enregistrée sur bloc neuf : `sam_pression` sans rupture (bateau + attaque) vs `sam_pression` complet, NorthAmerica ; primaire survie (non-infériorité des victoires en secondaire) — ≈ 2 jours ; succès = survie meilleure, p ≤ 0,05, sans perte de victoires significative ; abandon si NON CONFIRMÉ sur les deux.
2) Généralisation pré-enregistrée de `sam_pression` (variante retenue par 1) sur Europe, Asia, World (Holm par carte) — ≈ 2 à 3 jours ; succès = pas de dégradation significative des victoires ni de la survie hors NorthAmerica.
3) Distillation neuronale du professeur v5 + `sam` + pression (famille A/B du catalogue) : seule voie vers le critère « progression neuronale » de MISSION.txt — gros chantier, plan dédié.
lancé : n° 1 pré-enregistré comme **E6** (`docs/PREREGISTRATION_E6.md`, plan 386a743e, bloc 98 M) et lancé le 2026-12-14 à 02:27 UTC depuis un worktree gelé (≈ 44 h) ; écart : victoires en primaire bilatéral (survie en secondaire), la survie seule étant sous-puissante (0,32 à 0,41 pour 1 pt). Corrections des objections 3 et 4 intégrées (journal sans issues, identité sur les deux bras). n° 3 (distillation neuronale) préparé en parallèle dans le dépôt principal.
