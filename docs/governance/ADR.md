# Registre des décisions (ADR)

Registre append-only : une décision change de statut par une nouvelle entrée ; l'ancienne reste lisible. Statuts : **proposé** (en discussion), **accepté** (décidé et appliqué dans le code ou le dépôt), **remplacé** (voir l'entrée qui la remplace). Une décision « accepté » sans arbitrage du propriétaire consigné est signalée dans sa ligne Statut.

Format d'une entrée : identifiant, date, statut, contexte, décision, conséquences, preuves (commit, fichier ou journal).

## Décisions de base (projet)

### ADR-001 — Adversaires étudiés, aucun code copié
- Date : 2026-11-25
- Statut : accepté
- Contexte : plusieurs dépôts communautaires existent (djmango/openfront-ai, PeytonWDYM/OpenFront_Agents). Licences différentes ; l'un n'a aucun fichier LICENSE.
- Décision : étudier ces projets comme références et adversaires ; ne copier aucun code. Réutilisation possible seulement sous AGPL et après vérification.
- Conséquences : l'adaptateur moteur est écrit localement ; toute réutilisation exige une revue de licence.
- Preuves : `docs/JOURNAL.md` (tableau des sources, 2026-11-25).

### ADR-002 — Architectures comparées, aucune imposée
- Date : 2026-11-25
- Statut : accepté
- Contexte : consigne du propriétaire : les projets de référence ne dictent pas l'architecture.
- Décision : plusieurs architectures d'agents sont entraînées et comparées ; une architecture n'est retenue que si sa supériorité est mesurée, reproductible et statistiquement crédible.
- Conséquences : tout résultat doit passer par le comparateur (cat. 06) ; pas de conclusion sur une seule exécution.
- Preuves : `docs/JOURNAL.md` (en-tête de la consigne, 2026-11-25).

### ADR-003 — Node 24 portable, installation système inchangée
- Date : 2026-11-25
- Statut : accepté
- Contexte : le moteur exige Node >=24.15 <25 ; le système a Node 22.
- Décision : Node 24 installé en portable dans `tools/node24/` (archive officielle, SHA-256 vérifié) ; l'installation système n'est pas modifiée.
- Conséquences : activation par variable PATH locale ; pas d'effet sur les autres logiciels de la machine.
- Preuves : `docs/JOURNAL.md` (environnement Node, 2026-11-25).

### ADR-004 — Faits mesurés uniquement, machine indiquée
- Date : 2026-11-25
- Statut : accepté
- Contexte : besoin de séparer mesure, hypothèse et proposition dans les comptes rendus.
- Décision : chaque mesure du journal indique la machine où elle a été prise ; hypothèses et propositions ne sont pas présentées comme des mesures.
- Conséquences : le GPU non vérifié reste marqué « non disponible » tant qu'il n'est pas mesuré.
- Preuves : `docs/JOURNAL.md` (en-tête).

## Coordinateur et revue (catégorie 03)

### ADR-005 — Superviseur déterministe, aucun modèle de langage dans la boucle des baux
- Date : 2026-12-01
- Statut : accepté
- Contexte : le superviseur agit sur les baux et les tâches ; une décision non reproductible serait non auditable.
- Décision : le superviseur n'utilise que l'état de la base et des règles écrites dans le code. Modes off, dry (défaut), auto (liste fermée d'actions bornées, budget horaire, pause globale, annulation). Claude lit ses sorties et peut recommander, jamais agir en cachette.
- Conséquences : comportement testable en processus ; toute nouvelle action automatique exige une entrée de liste fermée.
- Preuves : `distributed/coordinator/pilot.py` (docstring), `distributed/tests/test_coordinator03.py`, commit `ad3fd2a`.

### ADR-006 — Séparation publique et privée, politique default-deny
- Date : 2026-12-01
- Statut : accepté
- Contexte : le propriétaire indique que le dépôt GitHub est public ; toutes ses branches, PR et historiques sont donc des destinations publiques.
- Décision : default-deny. Seuls le code publiable, les rapports agrégés et les métriques explicitement autorisées par allowlist vont vers GitHub. Aucun identifiant de machine, IP privée, chemin local ni jeton.
- Conséquences : le stockage des artefacts scientifiques passe par un backend privé vérifié (ADR-007).
- Preuves : `docs/OPENFRONT_SI_V2_ROADMAP.md` (03F), `distributed/coordinator/privacy.py`, commit `ad3fd2a`.

### ADR-007 — Stockage privé Hugging Face (choix du propriétaire)
- Date : 2026-12-01
- Statut : accepté. **Non validé contre le Hub réel** : aucun compte, dépôt ni jeton n'a été créé.
- Contexte : besoin d'un stockage des checkpoints, datasets et rapports complets hors du dépôt public et hors du VPS.
- Décision : Hugging Face Hub privé comme backend principal. Avant chaque envoi, le dépôt doit être confirmé `private=True`, sinon envoi refusé. Le jeton n'existe que dans l'environnement du coordinateur. Chaîne d'ACK : envoi, retéléchargement, SHA-256 identique, puis état `verified`. Le GC du VPS ne touche qu'aux artefacts `verified`.
- Conséquences : `LocalDirBackend` sert aux tests et au staging avec le même contrat.
- Preuves : `distributed/coordinator/privstore.py`, `distributed/tests/test_coordinator03.py`, commit `ad3fd2a`.

### ADR-008 — Résultat tardif non canonique (WM-ADR-01)
- Date : proposée 2026-11-30, mise en œuvre 2026-12-01
- Statut : accepté (implémenté). Arbitrage formel du propriétaire non consigné dans le dépôt.
- Contexte : avec le modèle actuel « premier succès gagne », un worker dont le bail a expiré peut faire passer son résultat.
- Décision : bail et tentative (attempt) strictement fencés ; si un autre worker détient un bail valide, le résultat tardif est écarté (`stale_attempt`) et l'exécution saine fait foi.
- Conséquences : un worker lent peut voir son travail jeté ; la perte est tracée dans les événements.
- Preuves : `docs/WORKER_MANAGER_V2_REVIEW.md` (section 7), commit `6548e06`.

### ADR-009 — Migrations additives et instantané avant migration
- Date : 2026-12-01
- Statut : accepté
- Contexte : la base SQLite du coordinateur doit évoluer sans casser les workers 1.x.
- Décision : migrations uniquement additives (colonnes et tables). Une copie cohérente de la base est faite avant toute migration. Le retour arrière consiste à restaurer ce fichier.
- Conséquences : pas de suppression de colonne ; le schéma grossit.
- Preuves : `distributed/coordinator/store.py` (`_snapshot_before_migration`), commit `6548e06`.

### ADR-010 — WM-ADR-02 à WM-ADR-07 : propositions en attente
- Date : 2026-11-30
- Statut : proposé
- Contexte : la revue contradictoire propose des alternatives pour le spool durable, les runtimes immuables, l'updater, l'API v2, le profilage et le temps réel.
- Décision : aucune n'est arbitrée. Chacune garde son choix recommandé et son alternative dans la revue.
- Conséquences : les lots 03-D, 04-A et 05-A ne doivent pas être engagés avant arbitrage.
- Preuves : `docs/WORKER_MANAGER_V2_REVIEW.md` (section 7).

## Gouvernance et collaboration (catégorie 09)

### ADR-000 — Plan de travail séparé de la PR #2
- Date : 2026-11-30
- Statut : proposé
- Contexte : la planification ne doit pas interférer avec le calcul et la PR en cours.
- Décision : plan séparé ; propriétaire à arbitrer.
- Conséquences : aucune modification directe de la PR #2 par ce plan.
- Preuves : `docs/WORKER_MANAGER_V2_REVIEW.md` (registre ADR).

### ADR-011 — Point d'extension `ext_*.py` pour le coordinateur
- Date : 2026-12-01
- Statut : accepté
- Contexte : plusieurs catégories doivent avancer en parallèle sans modifier `server.py` à chaque fois.
- Décision : tout module `distributed/coordinator/ext_<nom>.py` peut déclarer `ROUTES`, `PAGE`, `tick(app)` et `on_complete(app, task_id, body)`. Les POST exigent le rôle admin, vérifié par le serveur.
- Conséquences : les extensions ne doivent pas contourner le contrôle de rôle ; une erreur de module est journalisée sans arrêter le serveur.
- Preuves : `distributed/coordinator/extensions.py`, commit `e3d61a4`.

### ADR-012 — Suggestions d'IA : jamais des autorisations, jamais exécutées
- Date : 2026-11-30
- Statut : accepté
- Contexte : les IA contribuent aux revues ; leurs suggestions ne doivent pas devenir des actions.
- Décision : les suggestions sont des propositions. Elles sont stockées en append-only (triggers SQL sur UPDATE et DELETE) avec le statut « proposé ». Aucun chemin de code ne les exécute.
- Conséquences : une validation humaine devra être ajoutée avant toute action ; ce registre n'en fournit pas encore l'interface.
- Preuves : `docs/WORKER_MANAGER_V2_REVIEW.md` (en-tête), `distributed/coordinator/ext_governance.py`, `distributed/tests/test_governance.py`.
