# Télémétrie E2 (aveugle) — 2026-12-09T09:23:01+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **oui** ; uptime du conteneur : 280 min ; verdict : pas encore
- Débit depuis le contrôle précédent : 19.3 parties/h
- Note : pipeline relancé 09:31 UTC après A2 ; hold_rest en cours (tests 33/33, 17/17, selftest True au démarrage)

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ctrl | 360 / 360 | 0 | 0 | oui |
| ctrl_asia | 60 / 60 | 0 | 0 | oui |
| hold | 273 / 273 | 0 | 0 | oui |
| hold_asia | 60 / 60 | 0 | 0 | oui |
| sam | 273 / 273 | 110 | 0 | oui |
| hold_rest | 1 / 87 | 0 | 0 | non |
| sam_rest | 0 / 87 | 0 | 0 | non |

Historique complet : `reports/e2_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
