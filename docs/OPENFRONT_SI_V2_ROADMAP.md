# OpenFront SI 2.0 — Plan directeur par catégories

**Statut : planification et revue uniquement.** Ce fichier est le point d'entrée de la PR de planification. Il organise les spécifications existantes sans les remplacer. Chaque catégorie doit pouvoir être examinée indépendamment et, après arbitrage, faire l'objet d'une PR d'implémentation dédiée (ou de plusieurs petits lots). Ne pas fusionner ce plan comme si les fonctionnalités étaient livrées.

Base de référence : PR #2, 3ac4aa05b380e21f388e6d6b6d91d14d8b7a305b ; aspects moteur/IA : PR #1, 1198ae6a1ace2ac2bc7f152321324748de852ede. Revalider sur les versions courantes avant implémentation.

## 01 — Exécutables Windows, installation et maintenance

**Produit :** logiciel installable et autonome sur chaque PC autorisé. Responsable proposé : équipe Windows/packaging.

> **Implémentation (lot EXE, Windows + Linux)** : `distributed/exe/` (voir son README), tests `distributed/tests/test_exe.py` et `test_exe_install.py` (59 tests), CI `.github/workflows/exe.yml`. `[x]` = livré et testé automatiquement ; `[~]` = livré avec limites listées dans `distributed/exe/README.md` (matrice CUDA non validée sur GPU réels, pas de GUI native, secrets sans DPAPI, rollout sans retour télémétrique). **Non validé sur un PC Windows vierge réel** : seule la CI `windows-latest` l'exercera (tests, build, Full Setup hors ligne réel, cycle de vie du service SCM).

- [x] Connect.exe : diagnostic proxy, DNS, TLS, authentification, VPS, erreurs explicatives ; sans Python/Node préinstallés.
- [x] Lite.exe (~13 Mo) : amorceur qui réutilise le local et ne télécharge que le manquant depuis une release signée (EXE + runtime).
- [x] Setup.exe : détection/réutilisation des Python/Node/moteur, runtime isolé (venv, torch CPU/CUDA, Node + npm épinglés, moteur au commit épinglé) avec smoke test réel, migration v1.4 sans perte d'identité, réparation ciblée par étape.
- [x] Full Setup CPU/CUDA : bundles hors ligne signés Ed25519 (roues, Node, npm, moteur, cache npm), téléchargement reprenable, matrice GPU/pilote avec repli CPU explicite. Bundle CPU réel construit et installé hors ligne ici (Linux).
- [~] Manager.exe : GUI locale (page web `127.0.0.1` + fenêtre native tkinter `--native`), logs, commandes, profils, réparation ; pas d'icône de notification (tray).
- [~] Worker.exe/superviseur : manuel visible/arrière-plan, login (tâche planifiée/systemd), **vrai service Windows SCM** avant login (consentement + admin, ACL, checkpoint avant veille), arrêt gracieux, relance bornée, un seul superviseur, profils eco/balanced/high. Service SCM validé en CI `windows-latest` (install, RUNNING, supervision, arrêt gracieux, désinstallation) ; EXE onedir requis.
- [x] Updater.exe : manifestes et index signés, canaux stable/beta/canary (opt-in), déploiement progressif, anti-rejeu, halt/révocation/épinglage/report, A/B, auto-test, rollback automatique, téléchargement reprenable à débit limité, versions conservées.
- [~] Builds Windows CI (hash, SBOM CycloneDX, avis de licences, attestation de provenance hors PR, signature Authenticode si certificat fourni) ; **restent** : tests sur Windows vierge et proxy sous compte de service réels.

Spécifications : [Worker Manager, sections 1–4 et 7](WORKER_MANAGER_V2_PLAN.md). Dépendances critiques : sécurité service/ACL, arrêt local et checkpoint fiable (voir catégorie 03 et revue). Livrable initial : diagnostic autonome + setup fonctionnel CPU/CUDA avec tests ; ne pas attendre la refonte du dashboard.

## 02 — Dashboard web, UX et temps réel

**Produit :** console VPS utilisable depuis PC et téléphone. Responsable proposé : équipe frontend/API.

> **Implémentation (lot Dashboard, refonte complète)** : interface réécrite dans `distributed/coordinator/web/` (design system `app.css`, modules ES `js/`, pages `js/pages/`), serveur temps réel `distributed/coordinator/realtime.py`, tests `test_realtime.py` (WebSocket/API, 14) et `test_ui_browser.py` (Chromium réel). `[x]` = livré et testé ; `[~]` = livré en partie (limites ci-dessous). Les pages scientifiques (modèles, comparateur, replays, données) dépendent des catégories 05–07 et ne sont **pas** créées vides.

- [x] Navigation par pages : Accueil, Tâches (+ tiroir de détail `#/taches/<id>`), Comparateur, **Parties** (inspecteur de décisions), **Modèles** (registre des checkpoints, parent connu, champion, épinglage, téléchargement, « Évaluer »), **Données** (artefacts par type, stockage), **Versions** (code, canari, compatibilité, agents des machines, historique), Machines, Journaux, Diagnostics, Administration ; barre latérale (bureau), rail d'icônes (tablette), barre d'onglets (mobile) ; liens partageables, clavier `g`+lettre. Replays en images (carte rejouée) : non faits — les traces de décisions sont disponibles, pas les images de la carte (moteur, catégorie 07).
- [~] WebSocket navigateur ↔ VPS sur le même port (WSS derrière Caddy) : snapshot + deltas par clé, reprise par curseur avec détection de trou (`gap`), fraîcheur affichée, repli sondage automatique. **Non fait** : WSS sortant worker ↔ VPS (catégorie 03).
- [x] Journaux en direct structurés : filtres (niveau, type, tâche, machine, période, texte), pagination, pause, lien de vue, export JSONL expurgé, cause probable et conseil par type d'événement ; alertes groupées/dédupliquées (cooldown 30 min, report 1 h/24 h) et notifications navigateur.
- [~] Gestion machines et tâches : celle de la console existante (créer, pause, arrêt propre, limites, révocation, attribution). Migrer / mise à jour depuis l'interface : non fait (dépend de 03/04).
- [~] UI responsive (barre d'onglets mobile, sans défilement horizontal), thème clair/sombre/système, navigation clavier, palette de commandes (Ctrl+K), vues enregistrées, PWA installable (manifeste + service worker qui ne met jamais l'API en cache) avec bandeau hors ligne. Favoris de tâches et de machines (étoile, tri en tête, filtre) livrés. **Non fait** : notifications push serveur (Web Push) — seules les notifications locales du navigateur ouvert existent.
- [~] Tests : API/WebSocket sur coordinateur réel, navigateur réel (Chromium), **banc de charge réel** (`distributed/tests/loadtest.py`, rapport `docs/LOAD_TEST_REPORT.md` : 40 workers + 25 navigateurs WebSocket + 10 lecteurs HTTP + 8 tâches/s pendant 60 s sur une machine de test : 0 erreur, aucun événement perdu ni dupliqué, ≈ 13 % d'un cœur, 32 Mo). **Non fait** : mesure sur le VPS cible et permissions multi-rôles avancées ; aucune commande arbitraire n'est exposée (inchangé).

Spécifications : [Dashboard scientifique, sections 1–3, 6, 8–9](DASHBOARD_SCIENTIFIC_V2_PLAN.md) ; [backlog UX](RESEARCH_CENTER_FEATURE_BACKLOG.md) ; [Worker Manager, section 8](WORKER_MANAGER_V2_PLAN.md). Dépendances : API cohérente, états et événements canoniques (03), provenance (05). Une interface lecture seule peut être prototypée plus tôt ; ne pas donner des commandes fictives.

## 03 — Socle technique, coordinateur et fiabilité distribuée (P0 transversal)

**Produit :** exécution correcte et récupérable même en cas de panne. Responsable proposé : équipe protocole/backend/sécurité.

- [ ] Corriger en priorité les problèmes P0 documentés dans WM2-REV-002 : fencing des baux/attempts, résultat canonique, idempotence, checkpoints confirmés, isolation des runs et sécurité des runtimes.
- [ ] Contrats worker/coordinateur versionnés, migrations SQLite réversibles, compatibilité worker 1.x.
- [ ] Ordonnancement, dépendances, limites, annulation et reprise, contrôle local, audit et sauvegardes.
- [ ] Artefacts par hash, stockage/quotas, rétention, déduplication, tests pannes et reprise réseau.
- [ ] API REST + événements durables, authentification/RBAC, TLS/proxy, rate limiting, pas de secrets dans logs.
- [ ] Tests multi-machines autorisées, crash/reboot, coupures, leases expirés, ancien worker, rollback.

Spécifications : [Worker Manager](WORKER_MANAGER_V2_PLAN.md) ; [audit contradictoire WM2-REV-002](WORKER_MANAGER_V2_REVIEW.md). **Cette catégorie est numéro 03 pour le classement produit, mais ses garde-fous bloquants doivent être traités avant les fonctions d'exécution ou de mise à jour qui en dépendent.**

## 04 — High Performance, autotuning et calcul simultané

**Produit :** Compute Lab et profils d'exécution. Responsable proposé : équipe performance/worker.

- [ ] Eco, équilibré, High Performance, Extreme opt-in, custom/nuit ; contrôle local, thermique, RAM/VRAM, batterie et stabilité OS.
- [ ] Profilage moteur/IPC/collecte/inférence/entraînement, CPU par cœur, GPU compute, I/O ; benchmark reproductible.
- [ ] Autotune envs, threads, batchs, CPU/CUDA, AMP/compile si validés ; mesurer bénéfice réel et qualité scientifique.
- [ ] Plusieurs tâches indépendantes sur un PC : multi-slots, réservation, isolation, leases/heartbeat par tentative, arrêt propre.
- [ ] Allocation dynamique, simulateur d'ETA, cache, maintenance, comparaison débit total et coût.
- [ ] PPO distribué multi-PC : étude séparée, aucune promesse d'addition directe des ressources.

Spécifications : [Worker Manager, sections 5–6](WORKER_MANAGER_V2_PLAN.md), [Compute Lab](RESEARCH_CENTER_FEATURE_BACKLOG.md). Dépendances : socle 03, détection fiable 01, observabilité 02. Mesures avant/après à workload identique.

**Audit moteur PERF-REV-001 :** [Engine Performance V2](ENGINE_PERFORMANCE_V2_REVIEW.md) — revue du code réel de la PR #1 et du moteur officiel épinglé : mode headless exact, suppression des previews ferroviaires, index de frontières, géométrie/naval, snapshots, IPC et parallélisme. Lots P1–P9 proposés, gains à mesurer ; aucune implémentation dans cette PR.

## 05 — Research Studio, entraînements, modèles et datasets

**Produit :** laboratoire scientifique et registre de provenance. Responsable proposé : équipe ML/expériences.

- [ ] Créer PPO/BC/DAgger/collecte/évaluations selon runners effectivement pris en charge.
- [ ] Retry, reproduction, prolongation d'entraînement, warm-start, extension d'évaluation et comparaison : distinguer chaque action.
- [ ] Registre immuable modèles/checkpoints/datasets, lignage, hashes, versions, matériel, exposition réelle cartes/bots/difficultés/professeurs.
- [ ] Pipeline visuel, campagnes, presets, budgets, conditions bornées, recherche adaptative.
- [ ] Data Lab : qualité, provenance, splits, détecteur mauvais teacher et fuites, couverture, transformation versionnée.
- [ ] Import historique vérifié GitHub/VPS, export reproductible, sélection scientifique des champions.

Spécifications : [Dashboard scientifique, sections 3–4](DASHBOARD_SCIENTIFIC_V2_PLAN.md) ; [Research Studio, Model Lab et Data Lab](RESEARCH_CENTER_FEATURE_BACKLOG.md). Dépendances : 03 et provenance/versionnement avant automatisation. Priorité utilisateur : une tranche permettant de créer, suivre, prolonger et retrouver un modèle.

## 06 — Comparateur scientifique, graphiques et rapports

**Produit :** visualiser et démontrer la progression, sans faux gains. Responsable proposé : équipe statistiques/visualisation.

> **Implémentation partielle (page Comparateur de la console)** : `distributed/coordinator/web/js/pages/compare.js` + `stats.js` (statistiques testées contre des références, parité exacte avec le McNemar du coordinateur sur une grille 41×41). `[x]` livré et testé ; `[~]` partiel ; `[ ]` non fait.

- [~] Comparateur de courbes d'entraînement (jusqu'à 8 tâches, axes communs, lissage affiché, survol à valeur exacte), évaluations par protocole identique, export CSV/JSON. **Non fait** : export PNG/SVG, filtres par seeds, comparaison de checkpoints non issus d'une tâche.
- [~] Métriques tracées : celles que les workers remontent réellement (winrate, loss… selon la tâche). **Non fait** : survie, territoire, pertes, débit, couverture, Pareto qualité/coût (non remontés aujourd'hui).
- [x] IC de Wilson 95 %, n affiché, paires discordantes, différence appariée B−A avec IC, p exact de McNemar, résultats partiels signalés (fragments), protocoles différents jamais mélangés, « indisponible » au lieu de zéro. **Non fait** : stratification, protocole séquentiel adaptatif.
- [~] Heatmaps difficulté × agent (par protocole) et **carte × difficulté** par évaluation (parties réelles remontées par le worker), classement par taux avec IC, usage des types d'actions A/B. **Non fait** : ligue/tournois, historique des champions en page, rapports exportables et carnet de recherche.

Spécifications : [Dashboard scientifique, section 5](DASHBOARD_SCIENTIFIC_V2_PLAN.md), [backlog graphiques](RESEARCH_CENTER_FEATURE_BACKLOG.md), [comparateur Strategy Lab](STRATEGY_LAB_V2_PLAN.md). Dépendances : 05 pour provenance fiable ; prototypes lecture seule possibles sur benchmarks existants. Maquette : [comparateur SVG](mockups/strategy-lab/03-experiment-comparison.svg).

## 07 — Arena, replays et inspecteur d'actions

**Produit :** observation réelle des parties et décisions dans le moteur officiel, local/privé autorisé. Responsable proposé : équipe moteur/visualisation.

- [ ] Spectateur live, carte réelle, zoom, survol joueurs, unités, attaques, timeline, replays côte à côte.
- [ ] Inspecteur transports/bateaux/navires, troupes demandées et confirmées, ratios, réserves, cible, trajet réellement observé, statuts.
- [ ] Inspecteur des autres mécaniques, événements moteur corrélés, distinction proposé/transmis/accepté/rejeté/inconnu/effet observé.
- [ ] Tournois, duels et ligues, snapshots, comparaison contrefactuelle si restauration valide.
- [ ] Trace à la demande, quotas et overhead mesuré, pas de saturation du canal de contrôle.

Spécifications : [Strategy Lab, sections 2–3, 7–9](STRATEGY_LAB_V2_PLAN.md) et [Dashboard scientifique, section 7](DASHBOARD_SCIENTIFIC_V2_PLAN.md). Maquettes : [inspecteur SVG](mockups/strategy-lab/01-action-inspector.svg), [microscope SVG](mockups/strategy-lab/05-decision-branches.svg). Dépendances : instrumentation moteur et provenance, 02/03 pour streaming fiable.

## 08 — Strategy Studio, scénarios et entraînement ciblé

**Produit :** expérimenter des comportements du jeu sans réécriture manuelle à chaque essai. Responsable proposé : équipe IA/moteur.

- [ ] Variantes versionnées du professeur : finir petit voisin si utile, conquête continent/composante, invasion navale, ratios dynamiques, réserves et plusieurs fronts.
- [ ] Paramètres de défense, diplomatie, économie, choix de spawn et mécaniques du jeu ; règles/contraintes/reward distingués de poids neuronaux.
- [ ] Éditeur de scénarios, budgets réduits, handicap initial explicitement artificiel, micro-entraînement et contrôle d'oubli.
- [ ] Ablations A/B/factorielles, campagnes appariées, validation indépendante, comparaison sur grandes cartes et adversaires variés.
- [ ] Les nouvelles stratégies restent hypothèses ; pas de gain revendiqué sans résultats, ni d'automatisation publique non autorisée.

Spécifications : [Strategy Lab, sections 4–6 et 8–10](STRATEGY_LAB_V2_PLAN.md). Maquettes : [Strategy Studio](mockups/strategy-lab/02-strategy-studio.svg), [entraînement ciblé](mockups/strategy-lab/04-targeted-training.svg). Dépendances : PR #1 pour comportement/action-space, 05/06 pour validation, 07 pour observabilité avancée.

## 09 — Collaboration IA, validation et gouvernance

- [ ] Revue contradictoire par catégorie, décisions ADR, questions ouvertes et risques ; contributions attribuées, append-only.
- [ ] Suggestions d'IA, brouillons de tâches, notes, rapports et décisions humaines ; permissions explicites, aucune exécution arbitraire.
- [ ] Plan de tests transversal : sécurité, compatibilité, intégration Windows/Linux, vraie simulation moteur, tests scientifiques, charge VPS, accessibilité et rollback.
- [ ] Suivi de livraison par lot et PR : responsable, dépendances, critères d'acceptation, liens tests, état (proposé → validé), résultats négatifs conservés.

Spécifications : [Revue collaborative](WORKER_MANAGER_V2_REVIEW.md), [backlog créatif](RESEARCH_CENTER_FEATURE_BACKLOG.md). Les critiques existantes et maquettes sont conservées.

## Dépendances et ordre de développement proposé

1. Auditer et corriger les gates P0 de 03 nécessaires à chaque tranche ; en parallèle prototype 01 Connect et écrans 02/06 lecture seule.
2. Livraison 01 installateur/superviseur fiable et 02 tableau de bord opérationnel, puis 04 profils et multi-tâches (dépend de 03).
3. Livraison 05 registre/reprise/extension, 06 comparateur, intégration 02 temps réel ; certaines tâches peuvent avancer en parallèle après contrat commun.
4. 07 inspecteur/replays et 08 stratégie ciblée par petites tranches, coordination PR #1 ; 09 permanent.

Les numéros structurent le périmètre et **ne sont pas un ordre de fusion strict**. Les lots avancés peuvent être séparés en PRs de code indépendantes après validation. Chaque PR de code doit référencer catégorie/IDs, modifications, tests, migration, rollback, risques et dépendances ; conserver main, PR #1/#2 et calculs actifs inchangés durant la planification. Aucun responsable n'est assigné et aucun lot n'est déclaré implémenté par ce document.
