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
