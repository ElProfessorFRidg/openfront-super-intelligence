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

**Produit :** coordinateur autonome, exécution distribuée correcte et récupérable, stockage et publication sûrs. Responsable proposé : équipe protocole/backend/sécurité.

### 03A — Socle technique et garde-fous P0

- [ ] Corriger en priorité les problèmes P0 documentés dans WM2-REV-002 : fencing des baux/attempts, résultat canonique, idempotence, checkpoints confirmés, isolation des runs et sécurité des runtimes.
- [ ] Contrats worker/coordinateur versionnés, migrations SQLite réversibles, compatibilité worker 1.x.
- [ ] Ordonnancement, dépendances, limites, annulation et reprise, contrôle local, audit et sauvegardes.
- [ ] Artefacts par hash, stockage/quotas, rétention, déduplication, tests pannes et reprise réseau.
- [ ] API REST + événements durables, authentification/RBAC, TLS/proxy, rate limiting, pas de secrets dans logs.
- [ ] Tests multi-machines autorisées, crash/reboot, coupures, leases expirés, ancien worker, rollback.

Spécifications : [Worker Manager](WORKER_MANAGER_V2_PLAN.md) ; [audit contradictoire WM2-REV-002](WORKER_MANAGER_V2_REVIEW.md). **Cette catégorie est numéro 03 pour le classement produit, mais ses garde-fous bloquants doivent être traités avant les fonctions d'exécution ou de mise à jour qui en dépendent.**

**Demande explicite du propriétaire (2026-12-01). Statut : proposé, non implémenté par cette contribution.** Objectif : Claude et le coordinateur exploitent les PC autorisés de façon utile, autonome et fiable, sans demander à l'utilisateur d'intervenir pour chaque panne récupérable. Distinguer une action du superviseur déterministe d'une recommandation de Claude ; aucun modèle de langage dans la boucle critique des baux. Reprendre le socle existant plutôt que créer un deuxième ordonnanceur.

**Base auditée :** PR #3 `996aa783841b70ff81ffbaf9c3a37753dd0f4bd1`, `distributed/coordinator/{planner,server,publisher,manual}.py`, `distributed/worker/runners.py`, README EXE et WM2-REV-002. Faits de lecture : le planner possède déjà placement, capacités, scoring, dépendances, règles, watchdog, retries et transitions ; le publisher a une file SQLite et pousse des JSON de résultats sur la branche dédiée `ofsi-distributed-results` (sans force push, toutes les 300 s par défaut) ; le résumé de tâche contient références d'artefacts et une queue de métriques, ce qui ne démontre PAS que les modèles binaires, données et métriques complètes sont sauvegardés durablement sur GitHub. Les EXE prévoient réparation ciblée et mises à jour signées A/B. Le journal rapporte des tâches Windows bloquées sur une version sans correctif et un retarget manuel de 16 tâches ; aucun accès live au coordinateur, aucun test exécuté ici.

### 03B — Supervision autonome du coordinateur

- [ ] **CTRL-01 :** Claude inspecte régulièrement via API autorisée (et après nouvelles versions, résultats, changements de capacité ou pannes) état des machines, ressources réellement libres, débit récent par type de tâche, tâches en cours/en attente/bloquées, dépendances, interventions, versions et file de publication. Distinguer offline, idle, pause locale, incompatible, thermique, saturation et panne ; ne jamais déduire une capacité libre d'une télémétrie périmée. Superviseur déterministe périodique/événementiel autonome même quand Claude est indisponible ; cadence configurable et anti-tempête.
- [ ] **CTRL-05 :** mode lecture seule/dry-run, mode automatique borné opt-in par propriétaire et par PC, pause d'automatisation, historique de chaque décision (raison, coûts estimés, alternatives, règles, auteur, avant/après, task_id/attempt_id). Tableau de bord « Pilotage » : capacité libre, prochaines tâches proposées/planifiées, pourquoi un PC est inactif, ETA avec incertitude, résultats attendus, dépendances, décisions automatiques et possibilité d'annulation. Le contrôle local et le retrait de consentement priment toujours.

### 03C — Planification automatique et campagnes scientifiques

- [ ] **CTRL-02 :** lier backlog scientifique, journal de la PR #1, benchmarks, notes STR, expérience/queue et versions approuvées au planificateur. Proposer puis soumettre automatiquement dans le périmètre et budget préautorisés des tâches réellement utiles : collecte de parties, BC/DAgger, PPO, évaluations appariées, ablations, scénarios, traces ciblées et benchmarks moteur. Avant lancement, vérifier runner réellement supporté, code/engine/checkpoint disponibles et compatibles, hypothèse, baseline, seeds, cartes/difficulté/bots, ressources, coût, critères d'arrêt/promotion, dépendances, absence de doublon. Une tâche non supportée devient un besoin d'implémentation, pas une commande improvisée.
- [ ] **CTRL-03 :** grosses campagnes en DAG : smoke test moteur/runtime, pilote petit budget, collecte parallèle par shards/seed uniques, agrégation vérifiée, entraînement depuis entrées exactes, checkpoint, évaluation appariée, confirmation indépendante, publication. Répartir CPU-heavy moteur/collecte sur machines au débit mesuré, entraînement GPU sur matériel compatible, exploiter plusieurs slots seulement après validation 03/04. Ne pas simuler un PPO distribué en lançant plusieurs optimisations incompatibles sur le même checkpoint. Mesurer coût et gains de débit plutôt que supposer un GPU toujours préférable.
- [ ] **CTRL-04 :** replanifier à l'arrivée d'un PC ou d'un nouveau modèle/rapport, adapter taille des lots à débit et temps disponibles, réserver capacité de contrôle/évaluation et empêcher famine des tâches longues. Dédupliquer via fingerprint de configuration et IDs de campagne/shard ; réutiliser résultats compatibles, extension sur nouvelles seeds seulement. Priorité scientifique, limites globales et par machine, budget d'exploration, arrêt anticipé préenregistré, pause/drain des tâches checkpointables si bénéfice justifié. Respecter les tâches épinglées et les campagnes actives ; jamais abandonner un calcul utile pour remplir une file.
### 03D — Diagnostic et auto-réparation distante des workers autorisés

- [ ] **CTRL-06 :** classifier les erreurs stables à partir des diagnostics expurgés du worker, logs et tests sous son compte effectif : réseau/proxy/TLS/auth, disque/chemin, Python/Node/npm/tsx, moteur/configuration, version/protocole, GPU/CUDA/VRAM, RAM, timeout/lease, données ou checkpoint invalides, NaN/divergence. Distinguer panne locale, bug commun à plusieurs machines et échec scientifique. Diagnostic par API/commandes typées allowlistées, avec délai, résultat et correlation_id ; pas de shell distant généraliste, accès aux fichiers personnels ni exécution de code fourni par un modèle.
- [ ] **CTRL-07 :** chaîne de récupération automatique bornée : isoler le composant, conserver logs/checkpoints/artefacts confirmés, drain si nécessaire, tester, réparer seulement le composant fautif (cache corrompu, runtime privé, chemin OFSI, configuration moteur, version compatible, reconnexion), retester le vrai moteur, réattribuer/reprendre au dernier checkpoint valide si compatible. Reprise même seed/shard pour retry, nouvel attempt fenced, jamais deux résultats canoniques ni succès si test KO. Pour OOM : ajustement de ressources ou placement dans limites autorisées ; si le changement modifie le protocole scientifique, nouvelle configuration/expérience et pas de mélange silencieux.
- [ ] **CTRL-08 :** si bug de code confirmé par Claude, préparer correctif sur branche de travail autorisée avec tests unitaires/intégration et vraie simulation ; construire bundle versionné signé via pipeline approuvé, tester canari par OS/runtime puis rollout progressif A/B, smoke test sous compte réel et rollback automatique. Retarget explicite des tâches bloquées par ancienne version avec compatibilité prouvée, sans muter une tentative en cours ; enregistrer ancienne/nouvelle version et causalité. Le superviseur peut réparer son propre runtime si Python/Node cassés via bootstrap indépendant. Ne pas fournir clés de signature ou identifiants GitHub aux workers ; pas de mise à jour non signée.
- [ ] **CTRL-09 :** politique de retry par code d'erreur, backoff+jitter, circuit breaker et quarantaine locale/temporaire ; après échecs répétés, rechercher cause racine plutôt que relancer indéfiniment. Réattribuer le travail à un PC sain si autorisé, sans perdre les artefacts du PC en panne. Après reconnexion/reboot, réconcilier état, reprendre automatiquement sans double exécution. Ne jamais ignorer une pause locale, contourner UAC/ACL/antivirus/pare-feu/TLS, forcer reboot, réveiller un PC non autorisé ou installer pilote/logiciel nécessitant consentement. Escalader à l'utilisateur seulement si action physique/admin/secret/permission indispensable ou risque hors budget, avec cause et instruction minimale. PC éteint/déconnecté : intervention distante impossible jusqu'au retour du canal autorisé.
- [ ] **CTRL-10 :** dashboard incident : erreur originale, diagnostic et preuves, tentative de réparation, phase, version, tests, résultat, retry/rollback, historique et état « réparé vérifié » seulement après smoke test et tâche représentative réussie. Mesurer taux de récupération sans utilisateur, temps de récupération, travail perdu, retries inutiles et taux de fausse réussite.

### 03E — Publication automatique durable des résultats, modèles et rapports

- [ ] **CTRL-11 :** étendre le Publisher unique existant, pas de credentials GitHub sur les PC. Chaîne worker → upload hashé au VPS → validation canonique de l'attempt → file durable → publication → ACK distant vérifié. Publier automatiquement après fin d'une tâche/campagne ou checkpoint jalon : JSON de résultats, paramètres/protocole, métriques complètes ou agrégées avec artefact brut référencé, benchmarks, traces utiles, modèles/checkpoints pertinents, rapports de pannes et expériences négatives. Éviter de pousser des gigaoctets ou un commit par heartbeat. Distinguer local, uploadé, confirmé, publié, vérifié et en échec.
- [ ] **CTRL-12 :** modèle/dataset/trace binaire : contenu adressé SHA-256, format/version, taille, parent, commit code/moteur, config, seeds, runtime, provenance, dépendances et emplacement récupérable. Choix du propriétaire : Hugging Face Hub PRIVÉ pour les artefacts scientifiques, voir CTRL-17–20. GitHub public ne reçoit que les données explicitement publiables ; les Releases et branches du dépôt public ne sont pas privées. Git LFS public ne protège pas la confidentialité. Pas de checkpoint volumineux dans l'historique Git ordinaire. Politique de sélection/expiration explicite : champions, meilleurs checkpoints, checkpoints de reprise confirmés et résultats scientifiques conservés selon budget ; ne jamais supprimer la seule copie d'un résultat référencé. Vérifier récupération sur une autre machine et chargement sûr du modèle. La publication des résultats ne vaut pas promotion scientifique.
- [ ] **CTRL-13 :** conserver branche append-only dédiée `ofsi-distributed-results` pour rapports/manifestes explicitement publics uniquement ; les rapports internes vont dans le stockage privé. Jamais force push ni écrasement ; sérialiser publisher manuel/automatique, dédupliquer par attempt/hash, file persistante et retries bornés, conflits mis en quarantaine. Valider chemins absolus/traversal/symlinks, secrets expurgés y compris arguments Git et credentials encodés ; scopes minimaux, GitHub App/token côté serveur avec rotation, vérifier SHA distant/manifestes et restaurabilité avant ACK et GC. Respecter quotas VPS/GitHub, reprise réseau, upload en flux, sauvegarde DB et réconciliation au redémarrage. Échec GitHub n'arrête pas le calcul sain, mais alerte si backlog/disque critique.
- [ ] **CTRL-14 :** Claude consomme les nouveaux rapports automatiquement via accès autorisé, analyse résultats, erreurs et modèles, enregistre conclusions argumentées dans JOURNAL/PROOF_MATRIX/benchmark index de sa branche de travail autorisée seulement après filtrage de publication publique, avec références non sensibles, statut et preuve. Les détails confidentiels restent dans les rapports privés. Rapport périodique compact (deltas importants, gains/régressions, nouvelles tâches proposées et coûts) ; ChatGPT peut auditer les données publiées et demander des traces/tests complémentaires dans STRATEGY_NOTES. Ne pas modifier main, PR d'un autre agent ou approuver/fusionner automatiquement un changement ; les résultats peuvent être publiés même si aucune amélioration, sans promotion trompeuse.

### 03F — Hugging Face privé et séparation stricte public/privé (choix du propriétaire, 2026-12-01)

**Contrainte bloquante : le dépôt GitHub OpenFront SI est public selon le propriétaire.** Traiter toutes ses branches, PR, releases, historiques Git/LFS et artefacts CI potentiellement accessibles comme des destinations publiques, jamais comme un coffre privé. Ne pas modifier la visibilité du dépôt. Vérifier la visibilité effective via API avant tout envoi ; en cas d'inconnu ou de changement inattendu, bloquer la publication. Le stockage privé n'autorise pas par lui-même la publication de données non nécessaires.

- [ ] **CTRL-17 :** Hugging Face Hub comme backend d'artefacts privé, avec dépôts modèles/datasets privés (p. ex. `openfront-si-models`, `openfront-si-data`) et éventuellement bucket privé pour checkpoints temporaires si l'API et les quotas le permettent. Créer/configurer uniquement après authentification et autorisation du propriétaire ; vérifier par API `private=true` avant chaque publication et refuser si différent. Quota gratuit documenté de 100 Go privés au niveau du compte/organisation, partagé entre types de dépôts, non par dépôt ; revalider au déploiement. Aucun abonnement, dépassement payant ou bascule en public sans accord explicite. Documentation officielle : https://huggingface.co/docs/hub/storage-limits ; https://huggingface.co/docs/hub/security-tokens ; https://huggingface.co/docs/hub/storage-buckets .
- [ ] **CTRL-18 :** politique default-deny : GitHub public reçoit code publiable, rapports agrégés et métriques/benchmarks explicitement autorisés par politique d'allowlist, sans identifiant de machine, IP/URL privées, chemin local, jeton, log brut, données personnelles ou détail stratégique non autorisé. Hugging Face privé reçoit checkpoints/poids, datasets, replays/ledgers/traces détaillés, métriques brutes, rapports internes et manifestes complets expurgés des secrets. Même les noms/URLs/hash de fichiers privés peuvent divulguer des métadonnées : publier sur GitHub seulement un identifiant opaque et les références explicitement autorisées, jamais URL signée ni token. Aucun lien privé transformé en lien public de téléchargement. Scanner les fichiers avant envoi (y compris JSON imbriqué, archives, logs, erreurs, CI et métadonnées), mettre en quarantaine les cas douteux. Prévoir audit de ce qui a déjà été publié, signaler au propriétaire et révoquer/faire tourner tout secret réellement exposé ; suppression Git ne garantit pas effacement des clones. Pas de nettoyage historique automatique ni de modification de visibilité.
- [ ] **CTRL-19 :** connecteur `huggingface_hub` épinglé, upload/download reprenables selon capacités vérifiées, retry idempotent et manifeste privé versionné avec SHA-256, taille, révision/identité exacte du fichier, format sûr, parent et provenance. Token HF à portée minimale limité aux dépôts privés, injecté exclusivement côté serveur via secret Coolify/CI autorisée, jamais dans GitHub, worker, argv/log ou rapport ; séparer lecture et écriture si possible. Workers récupèrent depuis le coordinateur via API authentifiée, sans token HF. L'accès Claude/ChatGPT aux données privées nécessite une connexion et des droits explicitement configurés ; sinon fournir un export expurgé approuvé ou demander une preuve ciblée, ne jamais prétendre avoir consulté le stockage privé. Vérifier intégrité et récupération indépendante avant ACK durable et nettoyage local ; conserver dernier checkpoint de reprise, champions et résultats référencés.
- [ ] **CTRL-20 :** quota central HF + VPS, affichage dans dashboard Données (utilisé, disponible, réservé, upload en cours, âge et priorité), seuils configurables indicatifs 70/85/95 %, estimation avant soumission de grosses campagnes, rétention/pins et déduplication par hash. Pour dépôts Git HF, supprimer un fichier du dernier commit ne libère pas nécessairement son historique ; préférer stockage adapté aux données éphémères, ne pas réécrire l'historique automatiquement ni casser les références. À saturation, suspendre uniquement les envois/collectes qui aggravent le quota, conserver les résultats locaux confirmés dans la limite disque, proposer nettoyage sûr ou autre stockage privé autorisé ; jamais rendre un dépôt public pour gagner de la place. Tests staging : dépôt cible rendu public/visibilité inconnue (envoi refusé), token expiré, tentative d'injection de secret dans rapport GitHub, quota dépassé, upload interrompu/ACK perdu, artefact corrompu, récupération sur second worker, GC concurrent, échec HF sans fuite via fallback GitHub. Critères : zéro fuite publique, zéro dépassement payant, zéro perte de checkpoint confirmé et aucune publication déclarée réussie avant preuve de récupération.

**Statut :** architecture et exigences à implémenter, aucun compte, dépôt HF, secret ou transfert créé par cet ajout. Référence PR #3 au moment de la demande : `44a7655ca2b22025adb1d90809cfb6f4717922e0`. La séparation public/privé prime sur la publication automatique CTRL-11–14.

### 03G — Gates de livraison et tests reproductibles

- [ ] **CTRL-15 :** tests unitaires/fixtures puis staging : deux machines hétérogènes, file vide puis campagne CPU+GPU, doublon de soumission, version absente, seed chevauchante, arrivée/départ PC, checkpoint repris, dépendance bloquée, erreur moteur corrigée par bundle signé, worker ancien, corruption runtime, OOM, coupure réseau/panne serveur, panne publication et ACK perdu, conflit Git, quota/disque plein, refus local, rollback canari. Tester résultat tardif/fencing et arrêt local hors réseau. Injections sur environnement jetable, jamais production sans accord.
- [ ] **CTRL-16 :** validation bout en bout sur PC Windows/Linux consentants et coordinateur de staging : campagne représentative → panne récupérable → diagnostic → réparation à distance → test moteur → reprise → résultat canonique → modèle récupérable depuis Hugging Face privé via manifeste privé et référence GitHub publique expurgée. Prouver qu'aucune action utilisateur n'a été requise pour erreurs dans le périmètre, aucune perte de checkpoint confirmé, aucun doublon canonique, aucun secret exposé, aucun contournement des limites locales, aucun faux succès. Documenter les situations non récupérables et valider sur matériel GPU réel avant revendication. Comparer débit utile, temps perdu, temps de récupération, taux d'intervention et coût avec baseline. Exiger audit indépendant de code/tests/données (pas seulement le statut déclaré par Claude).

**Ordre proposé :** 03 P0 fencing/durabilité/sécurité → CTRL-01/05 lecture et dry-run + CTRL-11–13 et CTRL-17–20 publication robuste et privée → CTRL-06/07/09 réparation bornée → CTRL-02/03/04 campagnes et allocation → CTRL-08 canari/rollout et CTRL-14 rapport scientifique. CTRL-10/15/16 transversaux. Réutiliser les catégories 01–09 et les notes STR, sans créer deux sources de vérité. Les choix précis de seuils/budgets sont à mesurer ; aucune commande, tâche, réparation ou publication réelle n'a été déclenchée par cet ajout de roadmap.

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
5. 03B–03G supervision autonome : lecture/dry-run et publication fiable dès les garde-fous 03A satisfaits, puis auto-réparation et campagnes de calcul bornées selon 03G ; intégration aux catégories 04, 05 et 09.

Les numéros structurent le périmètre et **ne sont pas un ordre de fusion strict**. Les lots avancés peuvent être séparés en PRs de code indépendantes après validation. Chaque PR de code doit référencer catégorie/IDs, modifications, tests, migration, rollback, risques et dépendances ; conserver main, PR #1/#2 et calculs actifs inchangés durant la planification. Aucun responsable n'est assigné et aucun lot n'est déclaré implémenté par ce document.
