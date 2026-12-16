# D1 — machines autorisées à jouer des graines du plan (test d'équivalence, phase 3)

Référence : bruts d'identité du pipeline local du cloud (`reports/d1/ident_it4_1.json`, `reports/d1/ident_it3_1.json`, graines bg99900001–10).
Version exécutée par les workers : a663e9112f8f (code D1 ec91e48 + correctif du seul lanceur `ofsi/client.py`, autorisé par Aubin le 16/12), moteur db8bf7c4.
Comparaison sur `end, win, survit, steps, tick, tuiles_finales, vivants_fin` de chaque graine ; seul « identique / différent » est publié.

| machine | worker | it4 | it3 | statut D1 | date (UTC) |
|---|---|---|---|---|---|
| cloud-principal (Linux, 4 cœurs, CPU) | w_b820a1a1 | identique | en cours | en attente (it3) | 2026-12-16 22:05 |
| MSI (Windows, 22 cœurs, éval en CPU) | w_40f01106 | identique | identique | **autorisée** | 2026-12-16 22:05 |
