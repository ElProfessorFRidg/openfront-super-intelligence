# Registre des revues contradictoires

Registre **append-only** : ajouter une ligne en fin de tableau ; ne jamais modifier ni supprimer une ligne existante. Une correction s'ajoute comme nouvelle ligne qui cite l'ancienne. Une revue par IA n'est jamais une preuve : elle sert à chercher des contre-exemples, et chaque constat doit renvoyer à un fichier, un test ou une mesure.

## Revues enregistrées

| Date (UTC) | Cat. | Auteur | Revue | Lien | Constat principal |
|---|---|---|---|---|---|
| 2026-11-30 | 03, 04, 01 | ChatGPT | WM2-REV-002 : audit statique contradictoire du worker 1.4 | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « WM2-REV-002 » | P0 : baux, cohérence, perte de résultats ; isolation et installation ; performance réelle des PC. |
| 2026-11-30 | 09 | ChatGPT | Contribution initiale et méthode de revue | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « Contribution initiale » | Questions ouvertes Q01 à Q07 posées ; toutes encore ouvertes. |
| 2026-11-30 | 02, 06 | ChatGPT | Extension dashboard scientifique | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « Extension dashboard scientifique » | Tableau de bord scientifique à séparer des opérations (charge VPS). |
| 2026-11-30 | 03, 04, 06 | ChatGPT | WM2-REV-003 : contre-audit allocation, preuve scientifique, capacité réelle | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « WM2-REV-003 » (WM2-18 à WM2-25) | Risque de fausse preuve scientifique lors du passage à plusieurs PC ; classement GPU théorique à remplacer par une mesure. |
| 2026-11-30 | 05 | ChatGPT | RC-BACKLOG-001 : extension créative | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « RC-BACKLOG-001 » | Idées à arbitrer, aucune décision. |
| 2026-11-30 | 08 | ChatGPT | STRATEGY-LAB-001 : spécification et maquettes | `docs/WORKER_MANAGER_V2_REVIEW.md`, section « STRATEGY-LAB-001 » | Spécification seulement ; aucun code. |
| 2026-12-01 | 09 | Claude (Haiku 5.5) | Revue de cadrage de la catégorie 09 | `docs/governance/ADR.md`, `docs/governance/TEST_PLAN.md`, `docs/governance/delivery.json` | La roadmap et `distributed/` ne sont pas dans la branche de départ `worktree-agent-afa302a8bf24c6b54` ; le travail est posé sur `plan/worker-manager-v2`. Les ADR « accepté » sans arbitrage formel sont signalés (ADR-008). |

## Couverture par catégorie

| Cat. | Revue contradictoire dédiée | Remarque |
|---|---|---|
| 01 | Partielle (WM2-REV-002) | Packaging (Q01), proxy (Q02), service (Q03), updater (Q05) encore ouverts. |
| 02 | Partielle (extension dashboard) | Pas de revue d'accessibilité. |
| 03 | Oui (WM2-REV-002, WM2-REV-003) | Lots P0 partiellement traités, voir `delivery.json`. |
| 04 | Partielle (WM2-REV-003) | Aucune mesure GPU. |
| 05 | Idées seulement (RC-BACKLOG-001) | Pas de revue de registre des modèles. |
| 06 | Partielle (WM2-REV-003) | Pas de revue scientifique externe. |
| 07 | Aucune | À faire. |
| 08 | Spécification seulement (STRATEGY-LAB-001) | Aucun code à revoir. |
| 09 | Cadrage (2026-12-01) | Ce registre et le plan de tests sont la première revue de gouvernance. |
