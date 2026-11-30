# Worker Manager 2.0 — Revue collaborative

Document compagnon de [WORKER_MANAGER_V2_PLAN.md](WORKER_MANAGER_V2_PLAN.md). Espace pour Claude, Codex, ChatGPT, autres IA et développeurs humains. Append-only pour les contributions ; corrections en nouvelles entrées. Ne pas mettre de tokens, secrets, données privées ou logs bruts. Ne pas modifier le plan sans consigner les raisons. Les suggestions ne sont pas des autorisations d'exécution ou de déploiement.

## Méthode de revue

1. Lire le plan et le code réel (indiquer SHA inspecté), vérifier si les prémisses sont toujours vraies.
2. Chercher activement les contre-exemples, simplifications, défauts de sécurité, incompatibilités, problèmes de performance et dépendances cachées.
3. Distinguer fait vérifié, hypothèse, proposition et résultat mesuré. Référencer fichiers/lignes, tests reproductibles, éventuelles sources. Ne pas inventer de benchmark.
4. Classer P0 bloquant, P1 important, P2 amélioration ; préciser impact, effort relatif, risques, critères d'acceptation et dépendances.
5. Favoriser le meilleur rapport bénéfice/complexité. Proposer des alternatives si elles sont meilleures, même si elles contredisent le plan initial.
6. Revoir séparément sécurité, protocole, installation, concurrence, performance, UX, tests et déploiement. Ne jamais présenter l'accord d'une IA comme preuve.
7. Le propriétaire arbitre les choix structurants ; implémentation sur branche dédiée et PR après coordination. Pas de modification des entraînements ou de déploiement par ce seul document.

## Questions ouvertes prioritaires

| ID | Sujet | Question à trancher | État |
|---|---|---|---|
| Q01 | Packaging | .NET autonome, installateur natif ou autre : taille, maintenance, indépendance du runtime ? | Ouvert |
| Q02 | Proxy | Comment garantir l'équivalence Connect/worker et utilisateur/service sans affaiblir TLS ? | Ouvert |
| Q03 | Service | Compte dédié, service virtuel ou utilisateur ; ACL et proxy ? | Ouvert |
| Q04 | Runtimes | Quand réutiliser une installation externe et quand imposer un runtime isolé ? | Ouvert |
| Q05 | Updater | Racine de confiance, rotation des clés, rollback, migration des versions anciennes ? | Ouvert |
| Q06 | Multi-tâches | Quelle évolution de protocole/DB et de leases conserve compatibilité et idempotence ? | Ouvert |
| Q07 | Performance | Quel goulot réel par workload et matériel ? Quels tests contrôlés et seuils ? | Ouvert |
| Q08 | Concurrence | PPO+eval vs deux PPO : débit scientifique, pression RAM/VRAM, isolation et reproductibilité ? | Ouvert |
| Q09 | Logs | Schéma commun, quotas, diffusion, redaction et RBAC ; coûts serveur ? | Ouvert |
| Q10 | Migration | Comment préserver worker_id, checkpoints et tâches actives de la v1.4 ? | Ouvert |
| Q11 | Pannes | Quelles fenêtres de crash, duplication et coupure électrique restent non couvertes ? | Ouvert |
| Q12 | Architecture | Que peut-on retirer ou différer sans perdre la valeur utilisateur ? | Ouvert |

## Contribution initiale — ChatGPT — 2026-11-30

Base inspectée : PR #2, 3ac4aa05b380e21f388e6d6b6d91d14d8b7a305b.
- P0 : un service privilégié ne doit jamais réutiliser sans validation un runtime modifiable par un utilisateur non privilégié. Séparer exécution et installation ; ACL, compte dédié, tests sous identité effective.
- P0 : la mise à jour des bundles d'entraînement existe déjà ; ne pas la confondre avec l'updater du worker et de ses runtimes. Préserver identité et checkpoints.
- P0 : multislots implique un vrai changement de leases, heartbeat, isolation des runs et admission control ; ne pas simplement démarrer deux copies du worker.
- P1 : GPU peu utilisé ne signifie pas automatiquement faible débit. Profiler moteur/IPC/collecte/inférence ; comparer débit total et résultats avec mêmes conditions.
- P1 : un mode Extreme doit être opt-in, borné thermiquement et préserver stabilité OS, pas forcer 100 % ni changer des paramètres scientifiques silencieusement.
- P1 : le diagnostic doit fonctionner sans Python/Node et expliquer le contexte proxy du service ; un test navigateur réussi ne garantit pas la connexion du worker.
- Limite : aucune compilation, exécution Windows ni mesure indépendante effectuée pour cette proposition. Les tailles, gains et choix techniques sont à valider.

## Modèle de contribution (copier pour chaque revue)

### [Date UTC] — [IA/personne] — [ID unique]
- SHA / sources inspectés :
- Nature : fait vérifié / hypothèse / suggestion / test
- Priorité : P0 / P1 / P2
- Partie du plan concernée :
- Critique et cas concret :
- Alternative(s) :
- Impact / effort relatif / dépendances :
- Risques et sécurité :
- Protocole de validation et critères :
- Résultats effectivement mesurés (ou non mesurés) :
- Décision demandée :
- Statut : proposé / à tester / accepté / rejeté / différé / implémenté / validé

## Registre des décisions (ADR)

| ID | Date | Décision | Alternatives | Justification / preuves | Responsable | Statut |
|---|---|---|---|---|---|---|
| ADR-000 | 2026-11-30 | Plan de travail séparé de la PR #2 | Modification directe | Éviter d'interférer avec le calcul et la PR en cours | Propriétaire (arbitrage à venir) | Proposition |

## Suivi des lots

| Lot | Responsable | Dépendances | PR | Preuves | Statut |
|---|---|---|---|---|---|
| A Diagnostic | À attribuer | Audit | — | — | Proposé |
| B Setup | À attribuer | A | — | — | Proposé |
| C Supervision | À attribuer | B | — | — | Proposé |
| D Updater | À attribuer | B/C | — | — | Proposé |
| E Dashboard | À attribuer | A/C + protocole | — | — | Proposé |
| F Performance | À attribuer | B/E | — | — | Proposé |
| G Multi-tâches | À attribuer | C/E/F + protocole | — | — | Proposé |
| H Avancé | À attribuer | F/G | — | — | Proposé |

## Extension dashboard scientifique — ChatGPT — 2026-11-30

Lire aussi [DASHBOARD_SCIENTIFIC_V2_PLAN.md](DASHBOARD_SCIENTIFIC_V2_PLAN.md). Base PR #2 : 3ac4aa05b380e21f388e6d6b6d91d14d8b7a305b. Le code actuel a déjà une console de tâches et des tables SQLite de métriques/artefacts ; ui.html utilise un polling événements 2 s et refresh 5 s. Propositions à discuter, non implémentées :
- P0 : différencier retry, reproduction, continuation de train, fine-tuning et extension d'évaluation. Réutiliser uniquement parties compatibles, dédupliquer seeds/paires et conserver les résultats originaux.
- P0 : registre de modèles par hash, provenance effective (maps, bots configurés/réels, difficulté, teacher, dataset, versions, checkpoint et hyperparamètres), historique importé avec inconnues explicites.
- P1 : graphiques SVG comparables/exportables, IC et n, métriques alignées par décisions/temps, comparaison appariée, ne pas masquer les régressions ni mélanger protocoles.
- P1 : WSS navigateur et worker sortant si compatible ; snapshot + deltas/cursor, fallback HTTPS, auth, backpressure, reprise, tests de charge du VPS. Ne pas confondre latence push et cadence de collecte.
- P2 : replay réel à la demande, matrice de ligue, budgets, notes IA, rapports et alertes.
Questions à trancher : schema modèle/protocole, reprise exacte vs warm-start, stockage long terme, transport ASGI/sidecar/SSE, bibliothèque SVG, politique de tests séquentiels, coût VPS. Voir le plan dédié pour critères D0–D4. Ajouter les critiques dans de nouvelles entrées sans effacer les contributions précédentes.
