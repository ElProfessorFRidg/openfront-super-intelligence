# it7 : collecte conduite par it6 seul, puis porte avant entraînement

Écrit le 27/12 à 15:04 UTC, avant qu'une seule tâche `dagger_it7` ait démarré. NorthAmerica, Medium, 20 et 100 bots.

## Pourquoi
S4 : it6 gagne plus souvent que v5 mais survit moins (−6,85 pts). Jusqu'ici la collecte était conduite par it5, et le professeur prenait une décision sur deux (β = 0,5) : les situations où it6 se met seul en danger y sont peut-être peu présentes (hypothèse).

## Mesure de départ (exploratoire, `reports/it7/ecart_prof_it6.json`)
28 000 décisions, 78 épisodes, tâches `dagger_it6_s944` à `s950`, absentes de l'entraînement d'it6. Sur ces états, it6 copie déjà très bien son professeur : fréquence de presque tous les ordres à moins de 15 % de la sienne, même cible d'attaque 99 % du temps, y compris dans les 300 dernières décisions avant une mort (17 épisodes seulement). Une simple collecte de plus du même genre a donc peu de chances d'aider.
Limite : ces états ne viennent pas de parties conduites par it6. C'est ce que la collecte it7 change.

## Collecte
Même recette que it6, sauf : élève = it6 (`5fa7af59…`), **β = 0** (l'élève conduit toujours, le professeur ne fait qu'étiqueter), graines 1201 et suivantes, sortie `data/dagger_e2na_it7_s*`.

## Porte (figée)
- Données : tâches `dagger_it7_s1201` à `s1208`, toutes les huit, 4 000 décisions tirées par tâche, même script et même graine que la référence.
- Mesure : surprise de l'élève devant les ordres du professeur (−logp par décision, moyenne simple des strates 20 et 100 bots), rapport it7 / référence, IC 95 % par bootstrap d'épisodes.
- **ENTRAINER** si rapport ≥ 1,10 et borne basse > 1. Sinon **NE_PAS_ENTRAINER** : it6 connaît déjà les réponses du professeur dans ses propres parties, et imiter davantage ne corrigerait pas la survie. On cherche alors ailleurs (professeur plus prudent, ou apprentissage sur le résultat des parties).
- Commande : `diag_ecart_prof.py --porte reports/it7/ecart_prof_it6.json reports/it7/ecart_prof_it7.json`.

## Ce que la porte ne dit pas
Elle décide d'un coût de calcul (~20 h), pas d'un progrès. Un rapport élevé peut aussi venir d'états où le professeur est lui-même plus aléatoire. Un rapport faible ne prouve pas que l'entraînement serait sans effet. Si on entraîne, la recette et l'évaluation (graines neuves, contrôle d'identité pour v5 aussi, versions du code, du moteur et de PyTorch enregistrées) seront écrites avant de lancer.
