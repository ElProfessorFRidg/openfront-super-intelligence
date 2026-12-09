# Pré-enregistrement — pilote perception sv5 : tête d'apparition sv5 contre la même tête sans sv5 (2026-12-07, AVANT tout résultat d'entraînement et toute partie d'évaluation)

Statut : **rédigé et commité avant la fin de la collecte et avant tout entraînement complet**. Aucune partie de ce plan n'a été jouée. Le bloc 93 M est **proposé, non consommé**. Les seules parties jouées par ce lot sont (i) les branches de collecte (graines `sv5pilot-train-*`), (ii) une fumée technique (graines `sv5pilot-tech-smoke-*`), qui ne prouvent aucune force.
Références : `docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md` §7 (bras A/C, seuils G0–G3, bloc 93 M), `docs/DONNEES_SV5_PILOTE.md` (données), `ofsi/rl2/{sv5_collect,sv5_head,train_sv5_pilot,test_sv5_pilot,sv5_smoke}.py`.

## 1. Hypothèse

**H-P1 (confirmatoire, sous condition des portes G1/G2).** Pour un élève dont la politique après apparition est fixée (it2b gelé, `spawn_it2b_last.pt`, SHA-256 `611f4274…ffc38`), une tête d'apparition qui lit la perception pré-apparition sv5 (relief, côtes, accessibilité terrestre, aires neutres, connectivité maritime, au tick 1) et entraînée sur des étiquettes de valeur contrefactuelles du professeur v5, améliore le taux de victoire et/ou de survie par rapport à la **même** tête entraînée sur les **mêmes** données sans les entrées sv5. L'hypothèse peut être fausse : E1/E3 (en cours) peut montrer que la position compte peu à politique fixée ; l'étiquette est un proxy de croissance précoce sous v5, pas sous it2b.

Ce qui est isolé : **l'information sv5 au moment de l'apparition**, rien d'autre (après l'apparition, les deux bras sont exactement it2b : mêmes poids, même flux aléatoire, testé `test_sv5_pilot.py` G).

## 2. Bras (figés AVANT évaluation : chemins + SHA-256 consignés dans `reports/plan_perception_pilote.json` au moment du gel)

| Bras | Spécification d'agent | Rôle |
|---|---|---|
| **C** (candidat) | `sv5head:argmax:/home/user/sv5_pilot/runs/sv5_s0/head_best.pt` | tête sv5 (graine d'entraînement 0), époque choisie par MSE de valeur en **validation** (critère fixé dans le code avant entraînement) |
| **A** (référence) | `sv5head:argmax:/home/user/sv5_pilot/runs/ctrl_s0/head_best.pt` | même architecture, mêmes paramètres, mêmes données, mêmes lots et époques ; entrées sv5 remplacées par des zéros |
| R0 (descriptif) | `spawngreedy:runs/_snap/spawn_it2b_last.pt` | élève actuel sans tête (aucun test confirmatoire contre R0) |

Recette d'entraînement figée : `train_sv5_pilot.py --epochs 80 --bs 32 --lr 1e-3 --wd 1e-4 --d 64 --layers 2 --tau 0.1 --w-val 1 --w-pol 1 --w-bc 0.1` ; graines 0 et 1 ; découpage par partie 70/15/15 (`split_of`). Pas de changement de recette après regard sur le test hors ligne ou sur une partie d'évaluation. Décodage de l'apparition : **argmax** du score de la tête (rapporté séparément : mode `value`, argmax de la valeur prédite, EXPLORATOIRE).

## 3. Portes (dans l'ordre ; un NO-GO arrête la suite et est publié comme résultat négatif)

- **G0 technique** (fait par ce lot, à relancer sur le code gelé) : `test_sv5_pilot.py` 24/24 et `test_spawn_view.py` 0 échec ; fumée `sv5_smoke.py` `technique_ok = true` (aucune erreur, tuile choisie = tuile acceptée).
- **G1 hors ligne** (sur le **test** de la collecte, jamais utilisé pour choisir) : `compare_s0.json` et `compare_s1.json` (`train_sv5_pilot.py --compare`) : différence de MSE de valeur à l'horizon 100 décisions, ctrl − sv5, IC 95 % bootstrap par partie. **GO** si l'IC exclut 0 en faveur de sv5 pour la graine 0 ET la différence est du même signe pour la graine 1. Sinon **NO-GO** : les entrées sv5 n'améliorent pas la prédiction de la croissance ; aucune partie d'évaluation n'est lancée pour ce bras. Rapport additionnel (descriptif) : R², exactitude de classement intra-partie, gain restreint aux K candidats évalués vs le choix de v5. Une perte ou une corrélation hors ligne **n'est pas** une mesure de force.
- **G2 criblage** (EXPLORATOIRE, 270 paires, graines `bg93000001`–`bg93000270`) : C vs A, mêmes graines, NorthAmerica, Europe, World × bots {20, 100} = 6 cellules × 45 parties, horizon 2 500 décisions, Medium, overtime, nations par défaut, décodage `hash`. Poursuite si Δvictoires ≥ +5 pts **et** Δsurvie ≥ −3 pts **et** aucune cellule carte × bots < −15 pts ; futilité si Δ ≤ 0 sur les deux critères. Ce bloc est consommé par la sélection : jamais cité comme confirmation.
- **G3 confirmation** (540 paires, graines `bg93100001`–`bg93100540`, mêmes cartes et cellules, 90 parties par cellule), intouché jusqu'au gel du plan JSON (SHA consigné dans un commit antérieur au lancement).

## 4. Analyse confirmatoire (G3, une seule analyse à 540 paires)

- Co-primaires : **victoire** et **survie** à l'horizon. McNemar exact bilatéral (`compare_big.mc` / `power.mcnemar_exact_p`), correction de **Holm** sur les deux, α familial = 0,05.
- **SUCCÈS** = au moins une co-primaire rejetée par Holm dans le sens C > A **et** l'autre non dégradée (différence ≥ −5 pts, seuil ponctuel, pas une non-infériorité démontrée) **et** garde-fou par carte : aucune carte < −10 pts sur la co-primaire rejetée.
- Non significatif = « incertain », pas « égal ». Un effet sur le criblage non confirmé n'est pas un gain.
- Secondaires (descriptifs, aucun test) : par carte × bots ; part des graines où C et A choisissent la **même tuile** (paires nécessairement concordantes à politique fixée) ; masse choisie ; croissance à d50/d100/d200 ; rang ; regret restreint ; R0 descriptif.

## 5. Puissance (exacte, `ofsi/rl2/power.py`, α = 0,025 = premier seuil de Holm, côté C ; calcul de planification, pas une mesure)

| Discordance supposée | +6 pts, n = 540 | +8 pts, n = 270 | +8 pts, n = 540 | +10 pts, n = 270 | +10 pts, n = 540 | n stable pour 80 % à +8 pts |
|---|---|---|---|---|---|---|
| 0,15 | 0,908 | 0,872 | 0,996 | 0,985 | 1,000 | 229 |
| 0,20 | 0,793 | 0,734 | 0,972 | 0,924 | 0,999 | 308 |
| 0,30 | 0,594 | 0,527 | 0,866 | 0,756 | 0,977 | 462 |

Commande : `python ofsi/rl2/power.py --discord D --gain 0.06,0.08,0.10 --alpha 0.025 --power 0.8 --n 270,540`. La discordance d'un changement d'apparition seule à politique fixée est **inconnue** (les paires où C et A choisissent la même tuile sont concordantes) : elle sera lue sur G2 (sans regarder le sens de l'effet pour dimensionner) ; si la discordance observée en G2 est < 0,15, G3 à 540 paires reste puissant à +8 pts, mais un effet réel plus petit que +6 pts ne sera pas détectable.

## 6. Graines et cartes (bloc 93 M, proposé dans `PROGRAMME_PERCEPTION_MULTICOMPETENCES.md` §7.3, vérifié inutilisé)

| Sous-bloc | Usage |
|---|---|
| `bg93000001`–`bg93000270` | G2 criblage (sélection) |
| `bg93100001`–`bg93100540` | G3 confirmation |
| `bg93900001`–`bg93900020` | validation technique d'identité sur le code gelé (issues non interprétées) |
| `bg93500001`–`bg93504999` | NON utilisé : la collecte de ce lot a utilisé des graines non numériques `sv5pilot-train-0…799` |

Interdits : 72 M–82 M, 76/77 M, 82 000 001+, 90 M, 91 M, 92 M ; cartes GiantWorldMap, Australia, MiddleEast (finales) ; **Asia** (carte de test/holdout : ni entraînement ni criblage ni confirmation de ce programme ; utilisation réservée à une décision du propriétaire). Les cartes d'évaluation (NA, Europe, World) figurent parmi les 12 cartes de collecte (graines disjointes) : la généralisation à des cartes inédites n'est **pas** testée ici.

## 7. Conditions d'exécution (intégrité)

- Ne lancer G2/G3 qu'**après la fin d'E1/E3** (CPU) et après fusion de la branche par le propriétaire ; l'adaptateur évalué contient `spawnview.mts` (empreinte différente de celle d'E1/E3) : installer dans le moteur utilisé pour l'évaluation, consigner `adapter_sha256`, `git_dirty = false` exigé pour chaque partie.
- Environnement : `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_SPAWNVIEW=v5` pour les **deux** bras (A lit aussi l'observation sv5 mais ses entrées sv5 sont mises à zéro dans la tête ; l'observation d'apparition, et donc la partie, ne diffèrent qu'au pointeur SPAWN).
- Pas de sélection de checkpoint sur les graines d'évaluation ; en cas d'échec technique, relance à l'identique (`eval_resume`).
- Ce document ne doit pas être modifié après le premier lancement de G2 ; toute correction est un addendum daté.

## 8. Ce que ce plan ne permet pas de conclure
Une victoire de C sur A montrerait que l'information sv5 au tick 1, exploitée par cette tête, améliore l'apparition d'it2b sur ces cartes et populations ; elle ne montrerait ni une maîtrise de l'apparition (niveau d de la skill), ni un gain contre v5, ni une généralisation à Asia ou aux cartes finales, ni un effet de la perception post-apparition (non implémentée, T3).

## Addendum 1 (2026-12-07 12:12 UTC, AVANT tout entraînement complet et toute partie d'évaluation)
Deux redémarrages du conteneur (≈ 09:00 et ≈ 12:10 UTC) ont tué la collecte ; 380 parties étaient stockées (0 rejetée, 0 erreur ; aucune donnée perdue hors parties en cours, rejouées à la reprise). Pour terminer le pilote malgré des redémarrages probables, la collecte est **arrêtée à 400 parties** (`sv5pilot-train-0…399`, cible fixée avant de regarder toute perte, toute valeur hors ligne ou toute issue) ; les graines `sv5pilot-train-400…799` restent inutilisées. Recette d'entraînement, critère de choix d'époque, portes et analyse inchangés.

## Addendum 2 (2026-12-09 12:23 UTC, AVANT toute partie du bloc 93 M : outil de décision G2 et exécution)
Rédigé après le verdict E2 et la leçon A2 d'E2 (paramètres d'un bras témoin différents de ceux du bras candidat). Aucune partie G2/G3 jouée.
1. **G0 relancé sur le code gelé** (2026-12-09) : `test_sv5_pilot.py` 0 échec, `test_spawn_view.py` 0 échec, fumée `sv5_smoke.py` `technique_ok = true` (12 parties techniques, `git_dirty = false`, `reports/perception_g2/g0_smoke.json`). Empreintes des têtes C/A et du réseau de base identiques au plan gelé. **Adaptateur évalué** : `17bafa65…` (adaptateur courant après fusion, contient `spawnview.mts`), consigné par partie ; il diffère de `4e2e5b2d…` du pilote (moteur privé), comme prévu au § 7.
2. **Règle G2 figée** (`ofsi/rl2/g2_decision.py`, selftest synthétique) : différences C − A en points sur les 270 paires. POURSUITE si Δvictoires ≥ +5 **et** Δsurvie ≥ −3 **et** aucune cellule carte × bots < −15 pts, **interprétation stricte : sur les victoires ET sur la survie**. FUTILITÉ si Δvictoires ≤ 0 et Δsurvie ≤ 0. Tout autre cas = **ZONE INTERMÉDIAIRE** : pas de poursuite automatique vers G3 ; décision documentée, sans regarder G3. p de McNemar affichés à titre descriptif seulement.
3. **Contrôles d'identité** (leçon A2) : REFUS si graine manquante, en erreur, hors plan ou en double ; agent ≠ plan ; specs, profil ou drapeaux d'exécution différents entre bras ; `git_dirty` vrai ou inconnu ; adaptateur ou moteur différents ; contenu de `ofsi/` ou `adapter/` différent entre les HEAD enregistrés.
4. **Identité technique** (bloc `bg93900001`–`bg93900010`, § 6) : le bras A est joué deux fois sur 10 graines NorthAmerica 20 bots ; résultats identiques exigés, sinon arrêt. Issues non interprétées.
5. Exécution : `perf/run_pipeline_g2.sh 4` (reprenable). Télémétrie aveugle publiée à chaque contrôle (STR-097).
