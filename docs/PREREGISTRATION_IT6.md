# Pré-enregistrement IT6 — recette d'entraînement (écrit le 2026-12-23, avant l'entraînement et avant toute partie d'it6)

## Pourquoi
it5 a appris sur 313 k décisions, faute de RAM, et sa perte de validation baissait encore à la dernière époque. S1 suggère aussi que son retard naît à l'ouverture. Hypothèse, qui peut être fausse : plus de données et plus de pas améliorent le jeu réel.

## Recette fixée (`perf/run_bc_it6.sh`)
- Imitation seule, depuis zéro. Même réseau et mêmes réglages qu'it5 : poids des perdants 1,0, EMA 0,999, patience 4, profil v3 / fine / share.
- Données : agrégat it4, collecte it5 complète (30 tâches), et les tâches it6 réussies au 23/12 vers 03:15 UTC (197 tâches), choisies sur leur seul statut. Empreintes : `reports/it6/donnees.sha256`.
- 24 époques virtuelles de 5 groupes de 60 000 décisions au plus, environ deux fois les pas d'it5. Mélange local par groupes. Validation : 5 % des épisodes.
- Checkpoint retenu : **meilleure perte de validation**, jamais choisi sur des parties.
- Une panne technique relance la même commande (reprise exacte). Aucun changement de recette après lecture d'un résultat.

## Ce qu'on pourra dire
- Données, nombre de pas et mélange changent ensemble : un écart avec it5 jugera **la recette entière**, pas l'effet du volume seul.
- La perte de validation n'est pas comparable à celle d'it5 (autres épisodes), et ne prouve aucun gain en jeu.
- L'évaluation contre v5 et it5 aura son propre pré-enregistrement, sur un bloc neuf, avant toute partie. Les blocs 85 M (S1) et 86 M (C1) ne seront pas réutilisés.
