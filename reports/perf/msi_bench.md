# Débit de MSI en évaluation (17/12, avant la version 3.3)

Machine : MSI (Core Ultra 7 155H, 22 threads, 31,7 Go RAM, RTX 3050 Laptop 6 Go), agent 3.1.
- Bridage d'énergie EcoQoS retiré par une boucle PowerShell depuis 11:52.
- L'inférence tourne encore sur GPU, chaque processus Python ayant un contexte CUDA : c'est le défaut corrigé en 3.3.

Tâches `bench_msi_*` : `eval_big`, it4, NorthAmerica, 100 bots, horizon 2 500, graines techniques 9996xxxx hors plan. Issues jamais lues. Durées données par le coordinateur, démarrage de la tâche compris.

| Parties en parallèle | Parties | Durée | Parties/h | Remarque |
|---|---|---|---|---|
| 4 | 16 | 0,32 h | ≈ 50 | — |
| 8 | 16 | 0,29 h | ≈ 55 | — |
| 12 | 24 | 0,26 h | **≈ 92** | meilleur niveau mesuré |
| 16 | 32 | — | — | **RAM libre à 0 Go** pendant tout l'essai (moniteur toutes les 30 s), charge CPU retombant à ~0 % (swap probable), 1 plantage (`crash`) ; arrêté à 16:07 UTC |

Pour comparaison, le cloud Linux (4 cœurs) fait environ 60 parties/h à 4 en parallèle sur la même charge (paquets D1 de 100 bots).

**Lecture :**
- La limite actuelle de MSI est la mémoire, pas le CPU. Chaque partie charge Python avec un contexte CUDA d'environ 1,4 Go, plus le moteur Node d'environ 0,4 à 0,5 Go.
- Avec la version 3.3 (`device_mode=cpu`, `CUDA_VISIBLE_DEVICES=-1`), le contexte CUDA disparaît. On s'attend donc à pouvoir monter plus haut, mais ce n'est pas mesuré : il faudra refaire la mesure en mode cpu (12, 16, 20).
- Réglage provisoire pour MSI : 12 en parallèle.
