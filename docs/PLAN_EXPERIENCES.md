# Plan d'expériences ordonné (2026-11-30) — progression scientifique par heure de calcul

**Principe** : ne jamais confondre baisse de perte, réussite technique et force en partie. Seule la force en partie sur cartes/graines inédites compte. Les 16 parties
actuelles (Asia/SouthAmerica, 20/100 bots, 4 par cellule, graines de `benchmarks/holdout_*.json`) servent de **criblage exploratoire** ; elles ne prouvent rien (puissance ≈ nulle
pour des écarts de 10–20 points). Un candidat n'est « confirmé » qu'avec des cartes/graines **jamais utilisées pour choisir** (réserve : GiantWorldMap, Australia, MiddleEast + graines `seed0 ≥ 30 000 000`),
protocole pré-enregistré dans le journal AVANT lancement, et n ≥ 128 parties appariées (cf. `ofsi/power.py`).

## Faits mesurés qui orientent l'ordre
1. v3b (57 k décisions) : survie 7/16, 3 victoires ; v3c (208 k) : 5/16, 1 ; professeur 16/16, 3. Perte de validation et force en partie ne sont **pas** corrélées ici.
2. Les morts du modèle surviennent **après une forte expansion** (mediane 83 558 tuiles au maximum, décision médiane ≈ 276/600, 17 joueurs vivants) : le modèle s'étend puis est éliminé.
   Hypothèse principale (NON démontrée) : décalage de distribution (le modèle visite des états que le professeur n'a jamais montrés) + absence d'états défensifs dans les données.
3. Le professeur n'utilise que **11 types d'action** (type 0 = 67 % des décisions) : l'imitation ne peut pas inventer de nouvelles actions → pour DÉPASSER le professeur il faut un autre signal (RL/recherche).
4. Données « gagnantes seulement » (loser-weight 0) = **11 épisodes** (4 293 décisions) : très peu de situations distinctes → risque de surapprentissage élevé (voir l'ablation en cours).
5. Débit cloud : 10–20 décisions/s (4 cœurs) ; PPO 100 k décisions ≈ 2,5 h ; 300 k ≈ 8 h ; 1 M ≈ 28 h.

## Ordre proposé (valeur espérée / coût, dépendances)
| # | Expérience | Coût | Dépend de | Valeur espérée |
|---|---|---|---|---|
| 0 | Analyse des morts (qui élimine, quand, avec quelles tuiles/troupes) ; instrumenter `eval_big` avec les événements `conquest` du moteur | 1–2 h dev, 0 calcul lourd | — | **Élevée** : oriente tout le reste |
| 1 | Décodage glouton vs échantillonné sur v3b (mêmes 16 parties, appariées) | ~10 min | — | Moyenne, très bon marché |
| 2 | Ablation poids perdants {0 (en cours), 0,05, 0,1, 0,3 (= v3b)} sur les mêmes 57 k décisions, graine fixe | 3 × ~45 min CPU | — | Moyenne ; réponse au risque « bruit des perdants » |
| 3 | Qualité par décision : poids ∝ gain de territoire/survie sur les N pas suivants (au lieu de l'issue finale), seuil dynamique | dev 2 h + 45 min | 2 | Moyenne–élevée |
| 4 | **DAgger** : le modèle joue, le professeur étiquette les états visités (mélange β décroissant) ; ré-entraînement agrégé | dev 4–6 h + collecte ~2 h/itération | 1 (décodage), 0 | **Élevée** (cible directement le décalage de distribution) |
| 5 | Sélection de checkpoints par force réelle (sauvegarde de TOUTES les époques, criblage 16 parties puis 64) | 1 h dev + 10 min/époque évaluée | — | Moyenne ; remplace la perte de validation |
| 6 | PPO ancré : balayage KL ∈ {0,3 ; 1 ; 3}, BC ∈ {0 ; 0,5}, lr ∈ {1e-5 ; 3e-5 ; 1e-4}, **2 graines**, budget 100 k | ~2,5 h × 12 | 4 ou 5 (point de départ solide) | Moyenne ; ne rien conclure avant n ≥ 64 |
| 7 | Budgets PPO 300 k puis 1 M décisions du MEILLEUR réglage | 8 h puis 28 h | 6 | Élevée si 6 montre une pente |
| 8 | **Expert iteration** : recherche (planificateur sur snapshots exacts, `ofsi/rl2/planner.py`) sur la politique du modèle → distillation ; c'est la voie la plus plausible pour DÉPASSER le professeur | dev 1 j + coût élevé (planner) | 4 | Élevée (mais incertaine, coût élevé sur grandes cartes) |
| 9 | Auto-jeu avec population (adversaires neuronaux gelés + anciens champions) | élevé | 7 | À décider après 7 |

Pourquoi cet ordre : 0 et 1 coûtent presque rien et peuvent invalider d'autres idées ; 4 attaque la cause la plus probable ; 6–7 ne valent le calcul que sur une base saine ; 8–9 seulement
si un modèle atteint la parité avec le professeur (sinon on améliore un faible joueur).

## Remise en question de mes propres hypothèses
- « Plafond d'imitation » (écrit hier) était prématuré : l'écart v3b/v3c n'est pas significatif (n=16) et les deux modèles diffèrent en données ET en sélection d'époque.
- Le critère « perte de validation » sélectionne peut-être des époques moins bonnes en jeu : à tester (5).
- Le PPO à 34 k décisions n'a pas pu prouver quoi que ce soit : absence de preuve ≠ preuve d'absence.

## Évaluation à puissance croissante
Étape A criblage (16 parties, ≈ 10 min) → étape B 64 parties si l'écart de survie ≥ 15 pts ou si victoires ≥ teacher → étape C confirmation indépendante (≥ 128 parties, cartes/graines réservées, pré-enregistrement) → seulement alors une revendication dans MISSION/PROOF_MATRIX.

## Exécution distribuée (PR #2, coordinateur VPS)
Les expériences indépendantes (2, 3, 5, 6, évaluations B/C) sont parallélisables par machine. Les files d'attente sont décrites dans `experiments/queue.json` (format projet : commande, dépendances, coût estimé, ressources) ;
leur conversion en tâches du coordinateur (`distributed/examples/*.json`, scripts en liste blanche signée) reste **à faire et à valider** quand la PR #2 sera fusionnée : le schéma exact n'a été lu que dans le README, jamais exécuté ici.
Rien de ceci n'interrompt les recherches en cours sur Claude Cloud.
