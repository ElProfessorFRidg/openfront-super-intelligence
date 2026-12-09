# Télémétrie G2 (aveugle) — 2026-12-09T23:31:16+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **oui** ; uptime du conteneur : 1 min ; verdict : pas encore
- Débit depuis le contrôle précédent : 30.1 parties/h
- Note : redémarrage du conteneur vers 23:29 UTC (pipeline tué pendant g2_A) ; relance 23:30, reprise eval_resume

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ident_a1 | 10 / 10 | 0 | 0 | oui |
| ident_a2 | 10 / 10 | 0 | 0 | oui |
| g2_C | 270 / 270 | 0 | 0 | oui |
| g2_A | 139 / 270 | 0 | 0 | non |

Historique complet : `reports/perception_g2_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
