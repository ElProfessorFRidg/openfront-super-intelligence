# Télémétrie E2 (aveugle) — 2026-12-09T12:18:05+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **NON** ; uptime du conteneur : 455 min ; verdict : produit
- Débit depuis le contrôle précédent : 47.6 parties/h
- Note : E2 terminée 12:05 UTC ; verdict publié (reports/e2/verdict.json)

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ctrl | 360 / 360 | 0 | 0 | oui |
| ctrl_asia | 60 / 60 | 0 | 0 | oui |
| hold | 273 / 273 | 0 | 0 | oui |
| hold_asia | 60 / 60 | 0 | 0 | oui |
| sam | 273 / 273 | 110 | 0 | oui |
| hold_rest | 87 / 87 | 0 | 0 | oui |
| sam_rest | 87 / 87 | 0 | 0 | oui |

Historique complet : `reports/e2_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
