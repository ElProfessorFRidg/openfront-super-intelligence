# Télémétrie G2 (aveugle) — 2026-12-09T16:38:41+00:00

Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.

- Pipeline actif : **oui** ; uptime du conteneur : 0 min ; verdict : pas encore
- Débit depuis le contrôle précédent : 15.7 parties/h
- Note : redémarrage du conteneur vers 16:37 UTC (pipeline tué à 77/270 de g2_C) ; relance 16:38, reprise eval_resume

| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |
|---|---|---|---|---|
| ident_a1 | 10 / 10 | 0 | 0 | oui |
| ident_a2 | 10 / 10 | 0 | 0 | oui |
| g2_C | 77 / 270 | 0 | 0 | non |
| g2_A | 0 / 270 | 0 | 0 | non |

Historique complet : `reports/perception_g2_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois.
