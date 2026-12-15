# Télémétrie E6 (aveugle) — 2026-12-15T01:35:29+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **oui** ; uptime du conteneur : 35 min ; verdict : pas encore
- Débit depuis le contrôle précédent : 59.0 parties/h
- Note : check-in 01:35 UTC ; recyclage du conteneur vers 01:00 UTC, pipeline relancé à l'identique (reprise auto, identité OK)

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ident_complet_1 | 10 / 10 | 0 | 0 | oui |
| ident_complet_2 | 10 / 10 | 0 | 0 | oui |
| ident_sans_rupture_1 | 10 / 10 | 0 | 0 | oui |
| ident_sans_rupture_2 | 10 / 10 | 0 | 0 | oui |
| complet | 1080 / 1080 | 0 | 0 | oui |
| sans_rupture | 120 / 1080 | 0 | 0 | non |

Historique complet : `reports/e6_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
