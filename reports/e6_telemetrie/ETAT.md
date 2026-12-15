# Télémétrie E6 (aveugle) — 2026-12-15T04:35:37+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **oui** ; uptime du conteneur : 59 min ; verdict : pas encore
- Débit depuis le contrôle précédent : 60.0 parties/h
- Note : check-in 04:35 UTC ; 2e recyclage du conteneur vers 03:36 UTC, pipeline relancé à l'identique (reprise auto, identité OK)

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ident_complet_1 | 10 / 10 | 0 | 0 | oui |
| ident_complet_2 | 10 / 10 | 0 | 0 | oui |
| ident_sans_rupture_1 | 10 / 10 | 0 | 0 | oui |
| ident_sans_rupture_2 | 10 / 10 | 0 | 0 | oui |
| complet | 1080 / 1080 | 0 | 0 | oui |
| sans_rupture | 302 / 1080 | 0 | 0 | non |

Historique complet : `reports/e6_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
