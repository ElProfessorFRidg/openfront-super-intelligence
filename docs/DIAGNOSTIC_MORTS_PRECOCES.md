# Diagnostic des morts précoces — bc_v5_spawn_it1 e08 face au professeur v5 (2026-12-03)

**BROUILLON EN COURS** — ce fichier est complété au fil des rejeux (le diagnostic précédent a été perdu au redémarrage du conteneur).

Données : `benchmarks/sel_sg_it1_e08_n30.json` (e08, `spawngreedy:`, OFSI_OBS=v3, OFSI_FRACS=fine, OFSI_SPAWNFEAT=share, horizon 2500, graines bg72000001–030) et `benchmarks/long_v5_n30.json` (v5, mêmes specs, horizon 2500).
Sorties : `reports/diag_morts/` (rejeux JSON + résumés). Outils : `ofsi/rl2/diag_deaths*.py`, `ofsi/rl2/diag_spawn_density.py`.

## 0. Reproductibilité (FAIT)
- Les 11 morts d'e08 sont reproduites À L'IDENTIQUE (décision de mort, tick, `tuiles_hist`) par `diag_deaths.py`, qui appelle la même fonction `eval_big.play`.
- Défaut de reproductibilité découvert : le flux RNG de décodage dépend de l'état du cache de modèle du processus de travail. `NeuralAgent.__init__` fait `torch.manual_seed(0)` PUIS construit le modèle s'il n'est pas en cache (l'initialisation des poids consomme le RNG). Dans `eval_big` (4 workers), la 1re partie de chaque worker (ids 1–4) est « froide », les suivantes « chaudes ». Rejouer id 2/4 à chaud ou id 19 à froid donne une AUTRE partie (id 2 chaud : victoire ; id 4 chaud : mort plus tôt ; id 19 froid : survit jusqu'à la décision 977 puis défaite par vainqueur adverse).
- v5 (voie rapide ici, voie de référence dans long_v5) : préfixes de `tuiles_hist` identiques sur les 9 parties rejouées.
