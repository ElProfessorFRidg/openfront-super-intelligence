# D1 — machines autorisées à jouer des graines du plan (test d'équivalence, phase 3)

Référence : bruts d'identité du pipeline local du cloud (`reports/d1/ident_it4_1.json`, `reports/d1/ident_it3_1.json`, graines bg99900001–10).
Version exécutée par les workers : a663e9112f8f (code D1 ec91e48 + correctif du seul lanceur `ofsi/client.py`, autorisé par Aubin le 16/12), moteur db8bf7c4.
Comparaison sur `end, win, survit, steps, tick, tuiles_finales, vivants_fin` de chaque graine ; seul « identique / différent » est publié.

| machine | worker | it4 | it3 | statut D1 | date (UTC) |
|---|---|---|---|---|---|
| cloud-principal (Linux, 4 cœurs, CPU) | w_b820a1a1 | identique | identique | **autorisée** | 2026-12-16 22:15 |
| MSI (Windows, 22 cœurs, éval en CPU) | w_40f01106 | identique | identique | **autorisée** | 2026-12-16 22:05 |

## Audit d'équivalence (amendement 2), publié le 2026-12-17 14:35 UTC, après le verdict
Comptage seulement (clés `end, win, survit, steps, tick, tuiles_finales, vivants_fin`), aucune issue lue :
| Sens | Identiques | Différents | Sur |
|---|---|---|---|
| 20 graines it3 jouées par MSI, rejouées sur le CPU du cloud | 15 | 5 | 20 |
| 20 graines it3 jouées par le cloud, rejouées sur MSI | 15 | 5 | 20 |
- **Lecture :** MSI et le cloud ne produisent pas toujours la même partie à graine égale (10 divergences sur 40, soit 25 %, IC binomial large). Cela confirme l'amendement 4 § 1. Sur MSI, l'inférence a au moins parfois tourné sur GPU, en bf16 avec le générateur CUDA. La politique très concentrée de `spawngreedy` explique qu'une majorité de parties restent identiques (lecture B de STR-110).
- **Règle fixée d'avance (amendements 2 à 4 ter) :** aucune exclusion, aucun rejeu, le verdict reste celui des 1 080 paires telles qu'elles ont été jouées.
- **Effet sur la conclusion :** le contradicteur mesure une interaction machine × bras de −0,09 pt, IC [−6,8 ; +6,6]. Sur les seules 602 paires cloud/cloud : +10,13 pts, p = 8,6e-6. La divergence ne crée donc pas l'écart.
- Correctif structurel : mode de calcul par tâche (`params.device=cpu` avec `CUDA_VISIBLE_DEVICES=-1`), développé et testé en local (branche `feat/instant-control`, 32f5d53), déployé après vérification.
