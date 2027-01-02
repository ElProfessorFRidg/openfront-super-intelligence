# Plan d'expériences (v2, 2026-11-30) — progression scientifique réelle par heure de calcul

Statut des affirmations : **[F]** fait mesuré · **[H]** hypothèse non testée · **[T]** test technique (ne prouve aucune force de jeu).
Règle : une baisse de perte (**[T]**) n'est ni une réussite technique ni un progrès stratégique ; seule la force en partie sur configurations inédites compte.

## 0. Corrections apportées au plan v1 (reconnues)
| Point | Erreur de v1 | Correction |
|---|---|---|
| Perte de validation | comparée entre v3b (0,6445), v3c (0,6235) et lw0 (0,06) | **[F]** non comparables : moyenne par lot de rapports pondérés (lots sans gagnant = 0) + jeux de validation différents. Métrique commune `ofsi/rl2/val_common.py` sur jeu fixe jamais vu |
| Balayage PPO | « 12 entraînements » | 3 KL × 2 BC × 3 lr × 2 graines = **36**. Remplacé par une **recherche adaptative à budgets progressifs** (§4) |
| 128 parties | présentées comme suffisantes | la puissance dépend de l'effet minimal et de la discordance ; table §3. 128 paires ≈ 80 % de puissance pour **+15 pts seulement** |
| Cartes | Asia/SouthAmerica = « validation » | **cartes de DÉVELOPPEMENT** (utilisées pour choisir). Confirmation finale : GiantWorldMap, Australia, MiddleEast + graines ≥ 30 000 000, jamais regardées avant |
| Self-play / expert iteration | reportés à la parité | explorations **bon marché dès maintenant** (§5, #4–#6) : elles peuvent précisément produire la parité |
| « Plafond d'imitation » | affirmé | **non établi** : écart v3b/v3c non significatif (n = 16), données et sélection différentes |
| Diversité | mesurée par types d'action | couverture des **mécaniques** et situations (§1) |

## 1. Le professeur n'est ni optimal ni représentatif des humains
**[F] Couverture des mécaniques** (207 676 décisions, 697 parties, `benchmarks/coverage_teacher.json`) : 11/32 types d'action utilisés ; **jamais** : SAM, silo, bombes atomique/H/MIRV, navires de guerre et leurs déplacements, annulations d'attaque/débarquement, suppression d'unité, rejeter/prolonger/rompre une alliance, désigner une cible, dons, 4 embargos, emoji. STOP = 66 % des décisions.
**[F] Comportement du modèle imité** : il s'étend jusqu'à 30–95 k tuiles puis est éliminé (décision médiane ≈ 276/600, 17 joueurs vivants) : surextension sans défense efficace.
**[H] À analyser (analyses concrètes, ordre de coût croissant)** :
1. *Usage par phase et par situation* : fréquence des types par tiers de partie, par carte, par nombre de bots, juste avant mort/victoire (script `coverage.py` à étendre).
2. *Causes de mort* : instrumenter `eval_big` avec les événements `conquest`/élimination du moteur (qui élimine, quand, avec combien de tuiles/troupes, nature : bot / nation / humain-agent) ; le visualiseur enregistre déjà ces événements.
3. *Biais du professeur* : prévisibilité (entropie de ses décisions à état identique, déterminisme des cibles), absence de marine/nucléaire/diplomatie, réaction aux attaques (délai avant renforts/défense), exposition économique.
4. *Bots, nations, humains* : les trois types sont distingués dans `types_depart` ; les humains ne sont **pas** disponibles (aucune donnée de parties humaines accessible ici) → **aucune prétention d'équivalence humaine** sans données/validation autorisées.

## 2. Diversifier enseignants et adversaires (à implémenter progressivement, par valeur espérée)
| Famille | Cible | Coût | Statut |
|---|---|---|---|
| Professeur « marine » (Warship + ports + MOVE_WARSHIPS) | mécanique absente | moyen (règles sur candidats existants `cands`) | à faire |
| Professeur « défense/anti-missile » (SAM, postes de défense réactifs, CANCEL) | morts par surextension | moyen | à faire |
| Professeur « économique » (villes/usines/ports, upgrades, embargos) | économie | faible | à faire |
| Professeur « diplomate » (extend/break/target/donate) | alliances | moyen | à faire |
| Professeur « nucléaire » (silo + bombes + SAM) | late game | moyen | à faire |
| Agressif / expansionniste / opportuniste (paramètres de `TeacherV2`) | comportements variés | faible (paramètres) | à faire |
| Adversaires qui changent de stratégie en cours de partie | adaptation | faible (composition) | à faire |
| Adversaires conçus pour exploiter le modèle (best-response par RL ou recherche) | robustesse | élevé | après #8 |
| Population neuronale évolutive, ligue, anciens champions | auto-jeu | élevé | `ofsi/rl2/league.py`/`evolve.py` existent : à brancher sur v3 |
| Agents publics, replays/parties humaines | références | — | **non accessibles** actuellement |
Chaque nouveau professeur est **évalué contre les autres** (matrice de confrontations appariée) avant d'être utilisé comme source de données ; on ne suppose jamais qu'il soit meilleur que l'actuel.

## 3. Puissance statistique (normale, appariée, discordance d = 40 % observée entre modèles)
n ≈ ((1,96·√d + 0,84·√(d−Δ²))/Δ)² : **Δ = 20 pts → ~76 paires ; 15 pts → ~137 ; 10 pts → ~311 ; 5 pts → ~1 250.** (approximation ; `ofsi/power.py` donne le calcul exact par effet et discordance mesurée). Seuil d'une affirmation : IC 95 % exclut zéro sur la confirmation indépendante, effet minimal d'intérêt fixé AVANT.
Étapes : **A** criblage 16 parties (cartes de dév.) → **B** 64–128 parties (dév., graines neuves) si tendance ≥ 15 pts → **C** confirmation (cartes/graines réservées, pré-enregistrement dans le journal, n selon Δ visé).

## 4. PPO : recherche adaptative au lieu d'une grille de 36
Méthode : **successive halving** (type Hyperband) sur des configurations tirées dans l'espace {KL ∈ [0,1 ; 3], BC ∈ {0 ; 0,25 ; 0,5}, lr ∈ [1e-5 ; 1e-4] log, entropie, α de récompense} : 12 configs × 25 k décisions → on garde les 4 meilleures selon la **force en partie** (criblage 16 parties, + métrique d'entraînement) → ×2 budget (50 k) → 2 meilleures → 150 k. Coût ≈ 12·25 k + 4·25 k + 2·100 k = 600 k décisions (≈ 15–20 h cloud) au lieu de 36·100 k = 3,6 M. 2 graines pour les finalistes. Aucun PPO ne démarre d'un checkpoint appelé à être remplacé (dépendance `init_from: task`).

## 5. File d'expériences ordonnée (valeur / coût / dépendances)
| # | Expérience | Coût | Dép. | Statut |
|---|---|---|---|---|
| 1 | Jeu de validation commun + `val_common` sur v3b/v3c/lw0/BC12k | 15 min + 5 min | — | **en cours** |
| 2 | e1 décodage glouton vs échantillonné | 10 min | — | **fait** (11/16 vs 7/16, p = 0,34) |
| 3 | Causes de mort (événements `conquest`) + biais du professeur (§1) | 3 h dev | — | à faire |
| 4 | **Expert iteration léger** : le planificateur (`planner.py`, snapshots exacts) améliore les décisions du modèle sur ~20 parties → comparer à modèle seul/professeur ; si ≥ modèle : distiller | dev 4 h + ~2 h calcul | 1 | exploratoire bon marché |
| 5 | **DAgger** (états visités par le modèle, étiquettes du professeur, β décroissant) | dev 5 h + 2 h/itération | 3 | à faire (réduit le décalage ; **insuffisant seul** : hérite des limites du professeur) |
| 6 | **Imitation pondérée par avantage** (poids = exp(A/β), A = gain de territoire/survie sur N pas, bonnes décisions des parties PERDUES incluses) | dev 2 h + 45 min | 1 | à faire ; remplace la pondération par l'issue |
| 7 | Poids des perdants {0,05 ; 0,1 ; 0,3} avec **données non appauvries** (0 est déjà fait, non concluant) | 3 × 45 min | 1 | à faire |
| 8 | Sélection de checkpoints par force réelle (toutes les époques sauvegardées, criblage 16 parties) | 1 h dev + 10 min/époque | 1 | à faire |
| 9 | Nouveaux professeurs spécialisés (§2) → données de mécaniques absentes | dev 1–2 j | 3 | à faire |
| 10 | PPO adaptatif (§4) depuis la meilleure base de 5–8 | ~600 k décisions | 5/6/8 | après base solide |
| 11 | PPO 300 k puis 1 M du meilleur réglage ; pente significative sinon arrêt | 8 h / 28 h | 10 | VPS/PC |
| 12 | Auto-jeu/ligue/PBT neuronal sur v3 + adversaires conçus contre le modèle | élevé | 10 | à décider sur résultats |
Les expériences **indépendantes** (1, 2, 3, 6, 7, 8, évaluations) tournent en parallèle ; **dépendantes** : 5←3, 10←{5,6,8}, 11←10, 12←10. Un résultat attendu proche **annule** une expérience dépendante (p. ex. un meilleur candidat BC rend caduc un PPO lancé depuis v3b).

## 6. Hiérarchie de références (aucune revendication humaine sans humains)
1 bots officiels · 2 professeur actuel · 3 professeurs alternatifs/spécialisés · 4 anciens champions neuronaux · 5 adversaires neuronaux indépendants · 6 agents publics (inaccessibles pour l'instant) · 7 adversaires adaptatifs inconnus · 8 humains (environnement privé autorisé uniquement). Tout résultat actuel se situe aux niveaux **1–2**.
Mesures par partie (en plus de la victoire) : survie, rang, part de territoire, trajectoire de ressources, qualité défensive (pertes évitées après une attaque), récupération depuis un état défavorable (< x % du territoire max → remontée), diversité des mécaniques utilisées, robustesse sur adversaires non vus.

## 7. Exécution distribuée (PR #2)
Voir `docs/DISTRIBUTED_REQUIREMENTS.md` : écarts mesurés entre ce dont le projet a besoin (`eval_big`, `--real`, `OFSI_OBS=v3`, `val_common`, `coverage`) et ce que le coordinateur de la PR #2 autorise aujourd'hui (liste blanche, paramètres `ppo_train`), et file `experiments/queue.json` au format des exemples de la PR #2. **Non validée contre le coordinateur** (PR non fusionnée, jamais exécuté ici).
