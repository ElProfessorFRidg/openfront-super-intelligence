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

## 2026-12-15 — reports/e6/verdict.json
verdict : NON_CONCLUANT (pré-enregistré « NON CONFIRMÉ ») — victoires sans rupture vs `sam_pression` complet (NorthAmerica 20 + 100 bots) 0,00 pt, IC95 Newcombe [−2,69 ; +2,69], McNemar exact p = 1,0, discordantes 110/110, n = 1 080 paires ; survie +0,46 pt, IC95 [−0,55 ; +1,49], p_holm = 0,46. Règle § 3 : le professeur reste `sam_pression` complet.
outil : `ofsi/rl2/e6_verdict.py` (plan 386a743e) ; contradicteur neuf ayant tout recalculé depuis les `.partial.jsonl` (`reports/e6/contradicteur/a1-a3.py`, `pw.py`) : chiffres identiques.
objections retenues :
(1) MODÉRÉE — risque de sur-lecture du nul : puissance 0,10 / 0,28 / 0,56 / 0,82 pour 1 / 2 / 3 / 4 pts (discordance 0,204), effet détectable à 80 % ≈ 3,9 pts. Énoncé correct : « aucun effet sur les victoires au-delà d'environ ±2,7 pts ; survie non concluante », pas « la rupture est neutre ».
(2) FAIBLE — la survie, motivation d'E6, reste non tranchée (puissance 0,45 pour 1 pt) ; direction compatible avec un petit coût de la rupture (+0,93 pt à 100 bots, p = 0,33, descriptif).
(3) FAIBLE — `pipeline.log` incomplet autour des deux recyclages (sortie bufferisée par `grep -v | tee`, cause plausible non prouvée) ; unicité des parties vérifiée sur les données et les fichiers d'événements orphelins (préfixes identiques octet pour octet).
(4) FAIBLE — effet moteur de la rupture non journalisé (aucun événement d'alliance) ; preuve = registre de l'agent (1 914 ALLY_BREAK exécutées dans complet, 0 dans sans_rupture) + divergence si et seulement si rupture.
(5) MINEURE — descriptif « actions ajoutées par type » absent de verdict.json (recalculé : BOAT 39 249 / 29 887, ATTACK_PLAYER 1 474 / 1 046, BUILD_SAM 18 248 / 24 246, ALLY_BREAK 1 914 / 0, complet / sans_rupture) ; horodatages de l'amendement 1 incohérents (relance 02:27:06, commit 02:29:59, avant toute partie d'identité terminée) ; deux empreintes d'adaptateur (déjà vu en E5), constantes entre bras.
(6) MINEURE — fichiers d'événements non déterministes à l'octet (un `bombe_issue` final ±1) ; issues déterministes.
objections écartées : appariement (1 080/1 080, 0 doublon, 0 erreur, carte/bots conformes), code identique entre bras (HEAD 032f34a non modifié), configuration du bras appliquée, déterminisme, statistiques recalculées.
symptômes : plafond du professeur (les règles scriptées ne produisent plus de gain mesurable sur ce volet) ; diplomatie / survie (coût éventuel trop petit pour cette taille d'échantillon) ; progression neuronale toujours non démontrée.
proposé :
1) Distillation neuronale du professeur `sam_pression` complet (famille A/B du catalogue : BC puis DAgger depuis `runs/_snap/spawn_it3_last.pt`), évaluée contre it3 sur bloc neuf pré-enregistré — seule voie vers le critère « progression neuronale » ; ≈ 1 à 2 jours CPU ; succès = élève distillé > it3 en victoires, McNemar p ≤ 0,05 ; abandon si l'accord avec le professeur plafonne sans gain de victoires au criblage.
2) Généralisation pré-enregistrée de `sam_pression` complet sur Europe, Asia, World (Holm par carte) — ≈ 2 à 3 jours ; succès = pas de dégradation significative hors NorthAmerica.
3) Si la survie redevient prioritaire : test de non-infériorité dimensionné pour 1 pt (≈ 3 000+ paires) ou rupture conditionnée (seulement avec bateau disponible) — différé, coût élevé pour un gain attendu faible.
lancé : rien de neuf dans cette entrée ; n° 1 à pré-enregistrer maintenant que le CPU est libre (la variante du professeur est fixée : complet).

## 2026-12-17 — reports/d1/verdict.json
verdict : **IT4_MEILLEUR**. Victoires 24,35 % contre 14,26 %, +10,09 pts, IC95 Newcombe [6,76 ; 13,40], McNemar exact p = 4,6e-9 (227/118 discordantes, 1 080 paires). Survie +1,57 pt, IC [−2,37 ; 5,51], p = 0,46, non confirmé. Recalcul indépendant par un contradicteur neuf : identique.

objections testées, avec la mesure (contradicteur neuf, scripts dans le scratchpad an*.py) :
- **Machine × bras (it3 en partie sur MSI, GPU bf16 probable) : NE TIENT PAS.** Cloud/cloud 602 paires +10,13 pts, p = 8,6e-6 ; paires MSI 478 +10,04 pts, p = 1,8e-4 ; interaction −0,09 pt, IC [−6,8 ; +6,6]. Il faudrait retourner 69 parties MSI d'it3 pour perdre la significativité, ce qui est invraisemblable. Avec un effet nul supposé sur toutes les paires MSI : encore +5,65 pts, p = 0,0024.
- **Affectation non aléatoire : NE TIENT PAS pour le primaire.** Toutes les graines sont dans le verdict. Cellules homogènes : 20 bots +10,93, 100 bots +9,26, z = 0,49.
- **Relances, doublons, copie canonique : NE TIENT PAS (borné).** Aucun `_dup`, aucun doublon différent. Pire cas sur les 44 graines relancées comptées : p ≤ 0,0011.
- **Plantages et lenteur MSI (données manquantes) : NE TIENT PAS.** Aucune graine ne manque. En 100 bots sur le cloud seul : +10,51 pts, p = 3,4e-4.
- **Horizon, multiplicité, indépendance : NE TIENT PAS.** 0 partie ne finit à l'horizon ; un seul primaire ; secondaire corrigé par Holm.

objections retenues (réserves obligatoires) :
1. it3 a été en partie joué sur un autre matériel, probablement GPU bf16 : ce n'est pas strictement la même politique. Les données ne montrent aucun effet sur l'écart.
2. L'audit d'équivalence promis « avec le verdict » n'était pas encore publié au moment du verdict. Les 16 tâches reprises à 13:47 sont en cours ; il sera publié en compteurs.
3. Le nombre de graines relancées (44) est **sous-estimé** : les paquets plantés la nuit ont été annulés à la resoumission. Correction écrite dans `reports/d1/publications_amendement4.json`.
4. La provenance par partie est incomplète : `engine_commit` est nul dans les parties du coordinateur, et l'empreinte de l'adaptateur diffère entre les parties et `checkpoints_sha256.txt`. L'équivalence repose sur les tests d'identité (89 parties).
5. Incohérence documentaire : 69 doublons it4 dans le journal contre 0 dans la publication. Le compteur n'existe que depuis 06:45 ; corrigé dans la publication.

ce que le résultat NE dit PAS : que les étiquettes `sam_pression` causent le gain (la recette entière diffère : données, distribution NorthAmerica, nombre de pas) ; quoi que ce soit sur d'autres cartes ou difficultés, contre le professeur, v5, des humains ou des modèles publics ; qu'it4 survit mieux ; une égalité de survie. Le niveau absolu reste bas : 24 % de victoires.

mécanisme (exploratoire) : it4 convertit davantage. Fins « un autre joueur gagne » : 440 contre 532 ; morts : 377 contre 394. L'apparition diffère entre les bras dans 713 paires sur 1 080, donc l'effet inclut le choix du spawn.

symptômes : plafond du professeur (non mesuré : it4 n'est pas comparé à `sam_pression`) ; niveau absolu bas ; la conversion en victoire progresse, la survie pas significativement.

proposé (classé) :
1) **it4 contre le professeur `sam_pression` et contre v5**, appariés, bloc neuf pré-enregistré : savoir si l'élève atteint ou dépasse son professeur. C'est le critère MISSION « battre les références ».
2) **Diagnostic hors ligne de saturation du réseau (G2, STR-089)** : capacité, perte de distillation par type d'action, sur les données de distillation. Ce n'est pas du calcul en jeu.
3) **STR-099 (tableau apparié des fins par bras)**, puis une ablation spawn contre jeu : séparer l'effet du choix d'apparition de celui du jeu après l'apparition, comme dans E3.

lancé : rien de nouveau. Les ressources servent d'abord à l'audit d'équivalence (en cours) puis à la mesure de débit de MSI (graines techniques hors plan). La proposition 1 demande un pré-enregistrement et un bloc de graines neuf, à écrire ensuite.
- **Mise à jour 14:35 de la réserve 2 (audit)** : publié. 15 identiques et 5 différentes dans chaque sens (`reports/d1/machines.md`). La divergence entre machines est **confirmée**. Elle ne change pas la conclusion, puisque l'écart est le même sur cloud/cloud seul. La réserve « it3 en partie sur un autre matériel » reste donc obligatoire, et devient un fait mesuré.

## 19/12 — benchmarks/d2_it4_n1080.json contre benchmarks/d2_v5_n1080.json (D2, bloc 83 M, verdict `reports/d2/verdict.json`)
verdict : **NON_CONCLUANT sur les victoires ; survie it4 PIRE (Holm)** → selon l'amendement 1, **it4 ne bat pas v5**. Victoires 258 contre 299 sur 1 080 paires (23,9 % contre 27,7 %), −3,80 pts, IC95 [−7,49 ; −0,09], McNemar exact p = 0,0500049 (> 0,05), IC90 [−6,89 ; −0,69] : l'équivalence à ±5 pts échoue. Survie 62,2 % contre 85,4 %, −23,15 pts, IC95 [−26,7 ; −19,5], p_holm = 1,4e-33.
contradicteur neuf sur les bruts (recalcul indépendant) : aucune objection bloquante. Appariement 1 080/1 080, specs et code identiques A/B, chiffres identiques au verdict, 0 partie à l'horizon.
objections retenues (à publier comme limites) :
1. Deux fins `spawn_failed` pour it4 (graines 83000578 et 83000638, 100 bots, 1 décision), non prévues par le plan, comptées défaite + mort. Sans elles, p = 0,0557 : le classement ne change pas.
2. L'IC95 exclut 0 alors que le test exact ne rejette pas (à 5e-6 près) : NE PAS lire « it4 ≈ v5 ». Lecture honnête : it4 tend à gagner moins (écart compatible avec −7,5 à 0 pt) et survit nettement moins.
3. Descriptif : l'écart de victoires est concentré à 20 bots (−6,11 pts, p brut 0,03) ; à 100 bots −1,48 (p = 0,62). Effet machine de même signe (MSI −5,0, n = 120 ; cloud −3,65, n = 960). Survie pire pour it4 dans toutes les strates.
4. Moteur exécuté non attesté partie par partie (`engine_commit` nul côté workers) ; attribution à db8bf7c4 par les tests d'identité ; symétrique A/B, donc sans biais.
5. Deux contrôles du verdict (`spec._id`, `integrite.machine`) vérifient ce que la fusion a écrit ; compensé par `graine_moteur`/`cfg_moteur` écrits par le worker.
6. Exécution : MSI perdu ~13 h, 34 paquets relancés entiers sur le cloud (règle « machine perdue », choix sur statuts seuls) ; fusion corrigée trois fois pour des erreurs réseau (jamais une erreur ne doit passer pour une tâche absente), aucune issue lue avant le verdict.
ce que le résultat NE dit PAS : que it4 égale v5 ; quoi que ce soit hors NorthAmerica Medium, contre `sam_pression` (D3), des humains ou des modèles publics.
symptômes : **diplomatie / survie** (déficit de survie de 23 pts, stable depuis it2 : le même symptôme que R2 et la ligne « Élève vs v5 » de la matrice) ; **plafond du professeur** (élève distillé de `sam_pression` sous v5 en victoires aussi) ; morts précoces probables (à mesurer).
proposé (classé) :
1) **Diagnostic de survie hors calcul sur les bruts D2** (maintenant levés de l'aveugle) : moment et cause des 350 paires « v5 survit, it4 meurt » (phase, voisinage, attaques reçues, alliances), apparition identique ou non. Coût : analyse seule. Succès : un mécanisme qui explique ≥ 50 % de l'écart ; sinon abandon de la piste.
2) **DAgger it5 pondéré sur les états de défaite d'it4** (catalogue : curriculum sur états de défaite + DAgger) : la collecte it5 tourne déjà ; ajouter un sur-échantillonnage des états précédant une mort. Pré-enregistrement D2bis sur bloc neuf, même protocole ; critère : survie non pire (Holm) et victoires ≥ v5 − 5 pts ; abandon si la survie reste pire de > 10 pts.
3) **Option hiérarchique « survie »** : module défensif de v5 (troupes dynamiques) en garde-fou au-dessus de la politique it4 quand la menace dépasse un seuil ; criblage 270 paires sur bloc neuf avant toute éval complète.
lancé : rien de nouveau tant que le diagnostic 1 (sans calcul) n'est pas fait ; la collecte DAgger it5 (keepbusy, priorité 30) continue et garde la file pleine.
- **Mise à jour 15:40 (proposition 1 faite)** : diagnostic descriptif `reports/d2/diagnostic_survie.md`. it4 meurt petit (territoire max médian 53 k contre 340 k pour v5 sur les mêmes graines), sous attaque (316/350), avec de l'or non dépensé (médiane 106 k) ; 68 villes par partie contre 184. Hypothèse (non démontrée) : sous-investissement économique, pas le choix d'apparition. La proposition 2 est précisée en ce sens.

## 21/12 — benchmarks/d2bis_it5_n1080.json contre benchmarks/d2bis_v5_n1080.json (D2bis, bloc 84 M, verdict `reports/d2bis/verdict.json`)
verdict : **A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE** → selon la règle de survie (amendement 1 **de D2**, repris au §5 du plan D2bis), **it5 ne bat pas v5**. Victoires 339 contre 296 sur 1 080 paires (31,4 % contre 27,4 %), +3,98 pts, IC95 [0,20 ; 7,75], McNemar exact p = 0,0439. Survie 66,9 % contre 86,1 %, −19,26 pts, IC95 [−22,75 ; −15,71], p_holm = 3,1e-25.
contradicteur neuf sur les bruts (recalcul indépendant, script relancé : sortie identique octet pour octet) : aucune objection bloquante. Graines bg84000001–bg84001080 des deux côtés, specs, engine_commit db8bf7c4 et adapter_sha256 17bafa65 identiques, 0 erreur, 0 spawn_failed, 0 fin à l'horizon, tout sur w_b820a1a1.
objections retenues (limites à publier) :
1. **Le gain de victoires est fragile** : une seule paire discordante basculée (239/196 → 238/197) donne p = 0,055 ; borne basse de l'IC à 0,2 pt. À présenter comme limite, jamais comme acquis.
2. Le libellé du verdict cite « amendement 1 » : c'est celui de D2 (règle de survie), pas l'amendement 1 de D2bis (identité coordinateur/local). Cosmétique ; corrigé ici.
3. Le SHA du checkpoint it5 (d0533cf1…) n'est pas écrit par partie et `d2bis_verdict.py` ne teste pas `CKPT_A_SHA256` : conformité garantie seulement par l'adressage par contenu du coordinateur. À ajouter au prochain script.
4. « Apparié » surévalue le contrôle : seules 21/1 080 paires partent de la même case (phi victoires = 0,03).
5. Mécanisme probable (descriptif) : it5 apparaît dans peu de zones (25 cases 100×100 contre 97 pour v5 ; 456 parties dans deux zones) et meurt très tôt plus souvent (37 morts avant le pas 200 contre 3).
6. Le déficit de survie résiste aux redéfinitions : ≥ 1 % du territoire −20,2 pts, ≥ 5 % −19,6 pts, rang ≤ 2 −17,8 pts. Même sens dans les deux cellules (20 bots : victoires +3,3, survie −16,1 ; 100 bots : +4,6, −22,4) et dans chaque tranche de 180 graines.
ce que le résultat NE dit PAS : que it5 bat v5 ; que le gain de victoires est solide ; quoi que ce soit hors NorthAmerica Medium, contre des humains ou des modèles publics.
symptômes : **diplomatie / survie** (déficit −19 pts, en léger recul depuis −23 pour it4 mais toujours massif) ; **mauvaise géographie** (apparition concentrée, morts précoces) ; plafond du professeur levé en victoires seulement (limite).
proposé (classé) :
1) **Garde-fou de survie** (option hiérarchique « survie », catalogue) : module défensif de v5 au-dessus de la politique it5 quand la menace dépasse un seuil. Criblage 270 paires sur bloc neuf ; succès : survie non pire que v5 − 5 pts sans perte de victoires > 3 pts ; abandon si la survie reste pire de > 10 pts.
2) **Diversité d'apparition** : désactiver spawngreedy ou utiliser le choix de spawn de v5 avec la politique it5 (ablation spawn contre jeu, STR-099) pour séparer les deux effets ; criblage 270 paires.
3) **it6** : DAgger sur les graines 724–745 déjà collectées, avec sur-échantillonnage des états qui précèdent une mort ; seulement après 1) ou 2), sur bloc neuf pré-enregistré (D2ter).
lancé : rien de nouveau (it6 attend l'accord d'Aubin ; les criblages 1 et 2 demandent un pré-enregistrement).

## 22/12 — reports/s1/verdict.json (S1, criblage de deux hybrides it5 + v5, bloc 85 M, 270 graines)
verdict : **OPEN AMBIGU, GUARD ABANDON**, rien à confirmer selon la règle gelée. OPEN contre v5 : victoires +9,26 pts (63/38, p = 0,0165, Holm 0,0476), survie −7,78 pts (18/39, p = 0,0075, Holm 0,0375). GUARD contre v5 : victoires +8,89, survie −11,48. Contre it5, OPEN gagne +10,37 en victoires et +14,81 en survie.
contradicteur neuf sur les bruts : chiffres et décisions identiques, aucune objection bloquante.
objections retenues :
1. 13 paquets repris après plantage ou suspension, et non rejoués en entier (journal corrigé). Sans les paquets 04 à 07 : mêmes décisions.
2. Seuils fragiles : bootstrap OPEN AMBIGU 65 %, ABANDON 19 %, PROMETTEUR 16 % ; GUARD ABANDON 65 %.
3. Gain d'OPEN de +3,0 pts à 20 bots contre +15,6 à 100 bots (interaction p ≈ 0,09, non établie).
4. Graine de v5 = `_id`, répétée de 1 à 15 à chaque paquet ; commune aux bras.
5. `s1_verdict.py` ne contrôle pas le SHA du checkpoint (corrigé dans `c1_verdict.py`).
ce que le résultat NE dit PAS : « OPEN bat v5 » ; un progrès neuronal (31 % des décisions d'OPEN viennent de v5) ; « OPEN > GUARD » ; quoi que ce soit hors NorthAmerica Medium.
symptômes : **diplomatie / survie** (OPEN échange des défaites vivantes contre des victoires et des morts) ; **retard d'ouverture** d'it5, compatible avec le gain d'OPEN sur it5.
proposé (classé) :
1) **C1** : confirmation d'OPEN contre v5, 1 080 paires neuves. Succès : plus de victoires (p < 0,05) et survie non significativement pire. Abandon : tout autre résultat.
2) **it6** : DAgger avec les données déjà collectées, pour apprendre l'ouverture au lieu de l'emprunter à v5.
3) **OPEN avec garde-fou tardif** : criblage de 270 paires, seulement si C1 confirme le gain de victoires et la perte de survie.
lancé : C1 (`c1_eval`, 144 tâches sur le MSI).

## 25/12 — reports/s2/verdict.json (S2, criblage d'it6 et d'OPEN6, bloc 87 M, 270 graines)
verdict : **IT6 ABANDON, OPEN6 AMBIGU**, rien à confirmer selon la règle gelée, pas de progrès neuronal à confirmer. IT6 contre v5 : victoires +1,11 pt (52/49, p = 0,84), survie −20,74 pts (26/82, Holm 4,9e-7). IT6 contre it5 : victoires +2,22 (p = 0,64), survie −4,44 (p = 0,32). OPEN6 contre v5 : victoires +11,11 (73/43, Holm 0,036), survie −9,26 (16/41, Holm 0,0088).
contradicteur neuf sur les bruts : chiffres et décisions identiques (code écrit avant de lire le verdict), aucune objection bloquante.
objections retenues :
1. OPEN6 est à 3 paires nettes d'ABANDON (bootstrap : AMBIGU 58 %, ABANDON 37 %, PROMETTEUR 6 %).
2. Rien n'attribue le gain d'OPEN6 à it6 : OPEN avec it5 donnait déjà +9,3 / −7,8 dans S1, sur d'autres graines.
3. « Survie » = vivant à la fin, même avec un territoire infime. Avec au moins 5 % du territoire, OPEN6 est à −15,2 pts de v5 (après coup).
4. v5 prend 30,9 % des décisions d'OPEN6, dont toute l'ouverture.
5. `git_head` des bruts ne décrit pas le code exécuté ; la version signée du coordinateur fait foi.
ce que le résultat NE dit PAS : « OPEN6 bat v5 » ; « it6 = it5 » (l'incertitude reste d'environ ± 8 pts) ; que les données en plus ne servent à rien.
symptômes : **mauvaise géographie / retard d'ouverture** (territoire médian à la décision 100 : 14 092 tuiles pour it6, 13 500 pour it5, 26 348 pour v5 ; apparition différente de v5 dans 264 parties sur 270) ; **survie** (89 morts contre 33, dont 72 après la décision 300) ; pas de gain visible avec environ 8 fois plus de décisions.
proposé (classé) :
1) **S3** : ablation K = 0, 1, 100, 300 décisions de v5 avant it6, pour séparer lieu d'apparition et jeu d'ouverture. Critères dans `docs/PREREGISTRATION_S3.md`.
2) Entraînement ciblé selon S3 : tête d'apparition ou données concentrées sur les 300 premières décisions.
3) OPEN avec garde-fou tardif : seulement si C1 confirme.
lancé : S3 après l'identité technique (voir JOURNAL).

## 26/12 — reports/s3/verdict.json (S3, ablation de l'ouverture d'it6, bloc 88 M, 270 graines)
verdict : **APPARITION** (criblage ; stabilité 79 %, donc pas FRAGILE). Victoires : K0 79, K1 109, K100 93, K300 107. K1 − K0 : +11,11 pts (78/48, Holm 0,0475). K300 − K0 : +10,37 (73/45, Holm 0,0504). Survie : 191, 201, 219, 219 ; K1 − K0 : +3,70 (Holm 0,755) ; K300 − K0 : +10,37 (Holm 0,028).
contradicteur neuf sur les bruts : chiffres et lecture identiques (code écrit avant de lire le verdict), aucune objection bloquante.
objections retenues :
1. **v5 ne choisit pas mieux son lieu : il tire au hasard** parmi les candidats de la plus grande terre. C'est l'argmax d'it6 qui fait moins bien que le hasard (214 apparitions sur 270 dans une seule zone, contre 9 pour v5).
2. E1 (it3, 300 paires) avait déjà testé ce correctif sans le confirmer (+3,7 pts de victoires, Holm 0,545 ; −7,2 pts sur Europe et Asia, descriptif).
3. La survie ne suit pas la lecture : P/G = 0,36. Or le retard connu sur v5 est surtout la survie.
4. P/G est imprécis (environ 0,4 à 2,1) et les tests tiennent à une paire.
5. L'effet vient surtout des parties à 100 bots (+17,0 contre +5,2 à 20 bots ; interaction non démontrée).
6. P est probablement surestimé : prévoir plutôt 4 à 9 pts.
ce que le résultat NE dit PAS : « v5 choisit mieux son lieu » ; « l'ouverture ne compte pas » ; « K1 = K300 » ; un progrès neuronal ; quoi que ce soit contre v5 ou hors NorthAmerica Medium.
symptômes : **mauvaise géographie par défaut de décodage** (hors ligne, 54 graines : la tête d'it6 met 100 % de sa probabilité sur les candidats de masse maximale, entropie normalisée 0,998 ; `spawngreedy:` la réduit à un choix figé) ; **survie** toujours en retard.
proposé (classé) :
1) **S4** : it6 qui tire son apparition selon ses propres probabilités, contre argmax et contre v5, 540 graines neuves. Critères dans `docs/PREREGISTRATION_S4.md`.
2) Travail sur la survie après l'ouverture (collecte ciblée sur les morts tardives), quel que soit S4.
3) Apprendre un vrai choix de lieu (mieux que le hasard) : seulement avec une perception des voisins ; l'essai sv5 n'avait rien donné.
lancé : S4 après l'identité technique (voir JOURNAL).

## 27/12 — reports/s4/verdict.json (S4, it6 tire son apparition, bloc 89 M, 540 graines)
verdict : **NON_CONFIRMEE** ; `bat_v5` = faux. Test principal, victoires E − R : +3,70 pts (124/104, p = 0,208, IC [−1,78 ; 9,16]). Survie E − R : +5,56 pts (p = 0,034, non corrigé). E contre v5 : victoires +9,07 pts (136/87, Holm 0,0025), survie −6,85 pts (72/109, Holm 0,0073, IC [−11,69 ; −1,98]).
contradicteur neuf sur les bruts : chiffres et lecture identiques (recalcul sans importer le script du verdict), aucune objection bloquante.
objections retenues :
1. « Pas démontré » n'est pas « pas d'effet » : un gain allant jusqu'à environ 9 pts reste possible (puissance de 27 % pour 4 pts).
2. Le gain de survie E − R n'est pas une preuve : non prévu comme lecture positive, 0,068 avec Holm sur les deux critères, p entre 0,009 et 0,074 selon le paquet retiré.
3. « Survie » = vivant quand la partie s'arrête, même quand un autre gagne. E joue des parties plus courtes que v5 et meurt quand même plus.
4. `bat_v5` est très exigeant à n = 540 : à survie réellement égale, il ne passe qu'environ une fois sur deux. Ici l'écart observé échoue de toute façon.
5. V n'a jamais eu de contrôle d'identité, alors que c'est une tâche V (`s4b_V_p20`) que le redémarrage a coupée. Sans le paquet 20, mêmes conclusions. À corriger dans la prochaine expérience.
6. Les bruts n'enregistrent ni le commit du code (35 paquets sur 36), ni celui du moteur, ni la version de PyTorch.
ce que le résultat NE dit PAS : « le tirage n'améliore pas les victoires » ; « le tirage améliore la survie » ; « it6 bat v5 » ; quoi que ce soit hors NorthAmerica Medium.
symptômes (exploratoire) : **survie à 100 bots** : −12,2 pts contre v5 (p = 0,0009), contre −1,5 à 20 bots ; interaction p ≈ 0,03 non corrigée. L'excès de morts apparaît surtout avant la décision 500 (26 contre 9), mais 46 des 72 morts arrivent après. Le territoire d'E égale celui de v5 à la décision 300 : ce n'est pas un retard moyen d'ouverture.
conséquence gelée : l'argmax reste le décodage par défaut, on ne relance pas le même essai.
proposé (classé) :
1) **it7** : collecte conduite par it6 seul (β = 0), avec une porte avant d'entraîner. Critères dans `docs/PREREGISTRATION_IT7.md`.
2) Si la porte échoue : professeur plus prudent à 100 bots, à valider d'abord comme règle scriptée contre v5.
3) Apprentissage sur le résultat des parties (survie) à partir d'it6 : plus risqué, demande un débit que le cloud seul n'a pas.
lancé : collecte it7, graines 1201 et suivantes (abandon de l'entraînement si rapport < 1,10 ou borne basse ≤ 1).

## 27/12 — reports/it7/porte.json (porte it7, 8 collectes conduites par it6 seul)
verdict : **ENTRAINER, de justesse** : rapport 1,111 (seuil 1,10), IC [1,015 ; 1,241]. Règle appliquée telle que figée.
contradicteur neuf : calcul refait à l'identique, objection non bloquante, mais la lecture est très limitée.
objections retenues :
1. **Le passage tient à une partie sur 94** (épisode 120800006, 46 % de la hausse) : it6 y améliore 143 fois la même usine. Sans elle, 1,054 [0,997 ; 1,115] sur toutes les décisions : la porte ne passerait pas. Sur 200 autres tirages, le seuil n'est atteint que dans 40 % des cas.
2. **Rien n'annonce un gain de survie** : la hausse est dans les parties sans mort et tardives (UPGRADE, SAM). Avant les morts, la surprise monte autant que l'entropie d'it6 (différence dans [−0,057 ; +0,074] nat).
3. Il reste un petit écart réel, sans doute apprenable : environ 0,07 nat (IC [0,039 ; 0,110]).
4. La boucle d'amélioration d'un même bâtiment est un vrai défaut d'it6, à étudier à part. Effet sur les parties non mesuré.
5. `code_commit` est vide dans les metas it7.
ce que le résultat NE dit PAS : « it6 est nettement plus surpris dans ses propres parties » ; « it7 corrigera la survie ».
conséquence : la règle autorise l'entraînement, elle ne l'impose pas tout de suite. La collecte continue. Avant de dépenser ~20 h, vérifier que le professeur survit lui-même au moins aussi bien que v5 : sinon, le copier mieux ne peut pas suffire à battre v5.

## 28/12 — reports/r1/verdict.json (R1, v5 à réserve augmentée, bloc 200 M, 270 graines)
verdict : criblage, **F PROMETTEUR et retenu** : survie +9,63 pts (38/12, p = 0,0003, Holm 0,0012, IC [4,56 ; 14,84]), victoires −0,74 pt (53/55, IC [−8,28 ; 6,81]). M PROMETTEUR aussi (+3,70 / +2,59) mais fragile : +2,35 sans un certain paquet.
contradicteur neuf sur les bruts : chiffres et décision identiques (recalcul sans importer le script du verdict), aucune objection bloquante pour confirmer. Bloquante pour écrire « F est meilleur que v5 » ou « F ne coûte pas de victoires ».
objections retenues :
1. **Victoires non tranchées** : 40 % des paires discordantes, une perte de plus de 4 pts reste possible.
2. Gain probablement surestimé : v5 a été un peu malchanceux (84,8 % de survie contre environ 86,4 % sur 1 620 parties antérieures) ; prévoir plutôt environ 8 pts.
3. Puissance de R1 trop optimiste : discordances supposées 12 % et 35 %, observées 18,5 % et 40 %.
4. Journal inexact sur `r1_V_p10` (reprise des 15 parties, pas un rejeu) : corrigé. Sans ce paquet : +10,6 / −0,8.
5. Le gain n'est pas précoce : 7 morts contre 6 avant la décision 320 ; l'écart vient ensuite.
mécanisme (exploratoire) : morts d'empires de moins de 250 k tuiles 34 → 13 ; F n'est pas passif (part moyenne +4,2 pts, 12 victoires parmi les 38 parties sauvées), mais il change surtout des morts en deuxièmes places (rang 2 : 106 → 143 ; rang 1 : 83 → 81). Coût en fin de partie possible, non démontré.
ce que le résultat NE dit PAS : « F gagne plus » ; « 0,30 est le bon réglage » ; un progrès du réseau ; quoi que ce soit hors NorthAmerica Medium ou avec les règles de `sam_pression`.
proposé (classé) :
1) **R2** : confirmation, 1 260 paires neuves, survie supérieure et victoires non inférieures (marge 5 pts).
2) Si confirmé : même réserve dans `sam_pression`, puis collecte et entraînement avec ce professeur.
3) Réserve qui baisse en fin de partie (convertir les deuxièmes places) : piste neuve, criblage séparé.
lancé : R2 (critères dans `docs/PREREGISTRATION_R2.md`).

## 30/12 — reports/r2/verdict.json (R2, confirmation : v5 à réserve doublée F contre v5, bloc 201 M, 1 260 paires)
verdict : **CONFIRMEE** selon la règle gelée. Survie +5,40 pts [3,06 ; 7,75] (148/80, p = 7,9e-6) ; victoires −1,19 pt [−4,69 ; 2,31] (246/261, p = 0,53), non-infériorité à 5 pts passée **de peu**.
contradicteur neuf sur les bruts : recalcul identique sans importer le script du verdict, aucune objection bloquante. Wald, Tango et bootstrap (par paires et par paquets, borne −4,84) donnent la même décision. Gel, appariement, machine, version et apparitions vérifiés.
objections retenues :
1. **Marge étroite** : 4 à 5 parties de plus perdues et la décision devenait SURVIE_SEULE. Une perte de 2 à 4 pts de victoires reste possible.
2. La non-infériorité ne vaut que pour l'ensemble : à 20 bots seuls (−6,67) ou à 100 bots seuls (−5,60), la borne échoue. La survie, elle, est stable (+5,6 et +5,2).
3. Les morts évitées deviennent surtout des défaites en vie : sur 148, 47 victoires et 81 deuxièmes places. Quand les deux survivent, F gagne 199 fois contre 234 : coût de conversion possible, **non démontré**.
4. L'avantage se crée avant la décision 900 (63 morts contre 137) ; après, 32 contre 26. Ne pas dire que F protège en fin de partie.
5. R1 surestimait le gain : citer +5,4, pas +9,6.
6. `r2_descriptif.py` a été enregistré alors que presque toutes les parties étaient jouées : l'absence de lecture est une déclaration, pas une preuve. Sans effet sur le verdict.
ce que le résultat NE dit PAS : « F gagne plus », « F gagne autant », « sans coût en victoires », « F est meilleur que v5 » sans préciser « en survie », « 0,30 est le bon réglage » ; rien sur `sam_pression`, une autre carte, une autre difficulté ou le réseau.
conséquence gelée : F devient une référence scriptée à battre, en plus de v5. Prochaine étape : la même réserve dans le professeur d'it7.
proposé (classé) :
1) **P1** : professeur d'it7 avec réserve 0,30, contre le professeur actuel et contre v5.
2) Réserve qui baisse quand l'agent mène, pour convertir les deuxièmes places : criblage séparé, si P1 montre un coût en victoires.
3) Entraînement it7 avec le professeur retenu.

## 2026-12-30 — reports/c1/verdict.json (C1, confirmation d'OPEN contre v5, 1 080 paires, bloc 86 M)
verdict : **VICTOIRES_MAIS_SURVIE_PIRE** selon la règle gelée. Victoires +10,19 pts [6,54 ; 13,79] (260/150, p = 6,1e-8) ; survie −6,94 pts [−9,49 ; −4,41] (62/137, p = 1,1e-7). v5 **non battu**.
contradicteur neuf sur les bruts : recalcul identique, aucune erreur bloquante. 0 doublon, erreur ou censure ; aucun paquet mélangé (60 MSI, 12 cloud). Bootstrap par paquet et Bonferroni ×2 : même décision. Il faudrait que 51 des 137 morts propres à OPEN soient des survies pour la renverser.
objections retenues :
1. « Non battu » vient de la règle du projet (la survie est un veto), pas d'un manque de victoires : 102 des 137 morts propres à OPEN arrivent dans des parties que v5 perdait aussi.
2. Tout l'écart de morts apparaît après la bascule (décision 300) : 205 morts contre 130, surtout entre 601 et 1000. La cause précise n'est pas testée.
3. Cloud seul (180 paires à 100 bots) : survie −3,3 pts, p = 0,35 ; trop peu pour conclure. Paquets à tentatives multiples : gain de victoires plus faible, écart non significatif.
4. Les bruts n'enregistrent pas le checkpoint chargé : version et SHA viennent du coordinateur.
5. Sans bras it5 seul, C1 n'isole pas l'apport de l'ouverture v5.
ce que le résultat NE dit PAS : « OPEN bat v5 », « le réseau it5 bat v5 », « l'ouverture v5 cause le gain », rien sur une autre carte, une autre difficulté ou des humains.
symptôme : diplomatie / survie, entre les décisions 600 et 1000.
proposé (classé) :
1) **P1** (gelé) : une réserve plus grande a réduit les morts de v5 (R2) ; la mettre dans le professeur d'it7 vise ce défaut.
2) OPEN avec garde-fou tardif (réserve de R2 appliquée aux ordres du réseau après 600) : criblage séparé, à pré-enregistrer.
3) Entraînement it7 avec le professeur retenu par P1.

## 2027-01-01 — reports/p1/verdict.json (P1, professeur d'it7 : réserve 0,30 contre actuelle et contre v5, 900 graines × 3 bras, bloc 202 M)
verdict : **RESERVE_RETENUE** selon la règle gelée. R contre v5 : victoires +11,33 pts [7,05 ; 15,56] (248/146, p = 3,1e-7), survie +7,44 pts [4,45 ; 10,46] (130/63, p = 1,6e-6). R contre P : survie +7,11 pts [4,15 ; 10,09] (126/62, p = 3,5e-6), victoires +1,89 pt [−2,52 ; 6,28] (p = 0,43).
contradicteur neuf sur les bruts : recalcul identique sans importer le script, aucune objection bloquante. Wald, Tango, bootstrap par paires et par paquets, retrait d'un paquet (60/60), moitiés de graines : même décision. Condition la plus fragile : survie R − P, renversée si 35 parties de R se dégradent.
objections retenues :
1. **Entorse au protocole** : l'hôte du conteneur cloud a changé le 01/01 à 05:48 UTC (paquet 44 à cheval, 45 à 59 sur un autre processeur) et l'identité n'a pas été refaite comme prévu. Le verdict compare l'identifiant du worker, qui survit au redémarrage : il ne pouvait pas le voir. Sans le paquet 44 et sur les paquets 0 à 43 : même décision. Paquets 45 à 59 seuls (225 paires) : même sens, survie R − P non tranchée (+5,3 [−0,7 ; 11,4]). Identité refaite après coup (`ops/p1/p1_ident2.py`) : 12/12 parties identiques entre les deux hôtes (4 graines techniques × 3 bras) ; sensibilité dans `reports/p1/sensibilite.json`.
2. R ne gagne pas démontrablement plus que P ; le gain de victoires sur v5 vient surtout des règles de P (P − V : +9,44). La réserve apporte la survie.
3. La survie gagnée se convertit peu : sur 126 morts de P évitées, 44 victoires et 82 défaites en vie ; 30 victoires de P perdues par une mort de R.
4. L'effet se crée surtout avant la décision 600 (16 morts contre 58 et 58).
ce que le résultat NE dit PAS : « un réseau bat v5 », « R gagne plus que P », « R est non inférieur à P en victoires », « 0,30 est la meilleure réserve », qu'un élève de R héritera de sa survie ; rien sur une autre carte, une autre difficulté ou des humains.
proposé (classé) :
1) **it7r** : collecte avec R, puis BC selon une recette et une évaluation pré-enregistrées. Les anciennes étiquettes ne servent que si le ré-étiquetage est validé contre deux vraies collectes.
2) Réserve 0,30 dans l'agent hybride (ordres du réseau rabotés par la même règle) : criblage séparé, peu coûteux, sans entraînement.
3) Réserve qui baisse quand l'agent mène : seulement si la conversion en victoires reste le défaut.
lancé : validation du ré-étiquetage et collecte `dagger_it7r` ; campagne `dagger_it7` arrêtée (ancien professeur).
