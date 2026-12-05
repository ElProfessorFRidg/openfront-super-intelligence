# Audit du coordinateur distribué — STR-077 (077A/077C, tests de chaos locaux, contrat ResearchRequest/Result)

**Date :** 2026-12-03. **Statut :** audit statique + tests **simulés en local** (SQLite temporaire, en processus, sans réseau externe, sans moteur, sans entraînement). **Aucun accès** au VPS, à un PC worker réel ni au jeton admin ; aucune clé de signature utilisée ou inventée ; rien n'a été poussé ni déployé ; les branches du coordinateur n'ont été ni fusionnées ni modifiées.

## 0. Sources et méthode

| élément | valeur |
|---|---|
| branche contenant le coordinateur | `origin/plan/worker-manager-v2` @ `34af532` (2026-12-02 17:31 UTC) ; contient `24ad3bc` = « SHA PR #2 » cité par STR-077 (= tête de `origin/claude/keen-euler-5j6ch0`) |
| autres candidates | `origin/codex/dashboard-live` : coordinateur ANCIEN (pas de `ext_*`, `ui.html`) ; `origin/windows-portable-*` : aucun `distributed/` |
| différence 24ad3bc → 34af532 (coordinateur) | `planner.py` : `submit` (+2 l.), `_fit` (+3 l. `min_agent`), `_finish_failure` (tâche épinglée sur PC tous exclus), `_breaker`, `clear_exclusions` ; `server.py` : canari. **`_lease_ok`, `complete`, `_validate_result`, `_finish_success`, `sweep`, `worker_restarted` sont identiques** (décalage de −5 lignes pour `complete`…`_finish_success`, −11 pour `sweep`/`worker_restarted` à 24ad3bc). |
| copie de travail | `git archive origin/plan/worker-manager-v2` vers un dossier temporaire (script `distributed_research/scripts/export_coordinator.sh`) ; correctif appliqué **sur une copie**, jamais sur la branche |
| lignes citées | `fichier:ligne` à **34af532** (chemins relatifs à `distributed/`) |

Légende : **FAIT** = vérifié dans le code (et par test quand indiqué) ; **PARTIEL** = vrai avec une restriction notée ; **RÉFUTÉ** = le code ne fait pas ce qui est affirmé ; **NON VÉRIFIÉ** = non vérifiable sans le serveur ou le matériel réels.

## 1. Audit statique des affirmations de 077A / 077C

| # | affirmation (STR-077) | verdict | preuve |
|---|---|---|---|
| A1 | `POST /api/v1/experiments` pour soumettre | FAIT (admin seulement) | `coordinator/server.py:455` ; écriture refusée hors rôle admin `server.py:284` ; un seul jeton admin, **aucun scope « submit limité »** |
| A2 | `GET /api/v1/tasks`, `/tasks/{id}`, `/tasks/{id}/metrics`, `/events`, `/aggregate/{id}` | FAIT | `server.py:409`, `:414`, `:410`, `:418`, `:441-442` |
| A3 | routes de campagnes et de rapports | FAIT | `coordinator/ext_campaigns.py:413-415` (`/api/v1/x/campaigns…`), `coordinator/ext_reports.py:311-312` (`/api/v1/x/reports/…`), dispatch `server.py:384-386` |
| A4 | placement par score / capacité / slots / priorité | FAIT | `planner.py:323-338` (score : priorité, valeur, durée, GPU, obsolescence, échecs, ancienneté), `:251-271` (`_fit`), `:274-277` + `common/slots.py` (slots), `:288-311` (admission multi-slots) |
| A5 | heartbeat, baux expirables | FAIT | `LEASE_S=120` `planner.py:21` ; bail posé `:417-418` ; prolongé à chaque heartbeat `:471-472` |
| A6 | checkpoints SHA-256 | FAIT | coordinateur : écriture temporaire puis vérification SHA-256 et taille avant `os.replace` `store.py:202-212` ; `artifact_confirmed` exige ligne + fichier + taille `store.py:219-224` ; worker : re-vérification au téléchargement `worker/worker.py:272-275` |
| A7 | outbox persistante | FAIT | résultat écrit dans `outbox/` **avant** envoi `worker/worker.py:476`, supprimé seulement après réponse `:342-343` |
| A8 | résultats idempotents | PARTIEL | table `results(result_id PK…)` `store.py:29` ; rejeu `planner.py:508-509`. **L'idempotence ne porte que sur `result_id`** : ni tâche, ni bail, ni contenu → défaut **B6** (prouvé) |
| A9 | `planner.sweep` remet en `ready` une tâche dont le bail expire, sauf contrôle explicite / limite de tentatives | FAIT | `planner.py:728-738` : `cancel`→`cancelled`, `suspend`→`suspended`, sinon `ready` tant que `attempts < max_attempts + 2` (marge de 2 pour coupures), puis `failed` + attention. Test témoin `Attempts.test_witness_lease_expiry_limit_is_max_plus_two` |
| A10 | `worker_restarted` libère les baux | FAIT, mais **sans limite de tentatives** | `planner.py:745-752` (appelé par `hello restarted=True` `server.py:337`, et à la révocation `server.py:491`, `:497`) ; `attempts` incrémenté mais jamais comparé à `max_attempts` → défaut **B5** (prouvé) |
| A11 | heartbeat invalide → commande `abort` sur bail perdu | FAIT | `planner.py:457-459` ; le worker tue le processus `worker/worker.py:430-432` |
| A12 | `_lease_ok` | FAIT (définition) | `planner.py:445-447` : même `lease_id`, même `lease_worker`, statut actif |
| A13 | « le code vérifie si un AUTRE worker détient le bail ; le `else` peut accepter un ancien succès si le `worker_id` est identique » | **CONFIRMÉ (bug)** | `planner.py:519` teste `lease_worker != worker_id` ; même machine sous un bail plus récent → `else` `:524-526` → `_finish_success` avec le résultat de l'ancienne tentative → défaut **B1** (prouvé) |
| A14 | `_validate_result` marque les artefacts confirmés/non, supprime un checkpoint non confirmé, tronque > 512 KiB | FAIT | `planner.py:543-559` ; `MAX_RESULT_BYTES = 512*1024` `:541` ; checkpoint non confirmé vidé `:547-549` ; artefacts `confirmed` `:550-551` ; NaN/Infini → `invalid_result` `:554-555` ; troncature `:556-558` |
| A15 | « `complete` peut ensuite appeler `_finish_success` » (résultat tronqué / invalide / artefact absent → `succeeded` ?) | **CONFIRMÉ (contrat 077C violé)** | `planner.py:527` appelle `_finish_success` sans regarder `truncated`/`invalid_result` ni les artefacts ; `_finish_success` `:565-584` pose `succeeded`. Défauts **B2, B3** (prouvés) ; **B4** = absence de notion d'artefact obligatoire (manque, prouvé) ; **B2b** : `/api/v1/aggregate` compte un fragment tronqué comme fait et déclare `complete=True` (prouvé) |
| A16 | `_finish_success` | FAIT (description) | `planner.py:565-584` : statut, débit mesuré, champion ignoré, publication, règles |
| A17 | Store SQLite WAL, files de publication | FAIT ; **durabilité réduite** | `PRAGMA journal_mode=WAL` `store.py:8` ; `synchronous=NORMAL` `store.py:67` (en WAL, une coupure de COURANT peut perdre les dernières transactions validées — comportement documenté de SQLite, **non testé ici**) ; files `publish` `store.py:33`, `enqueue_publish` `:314-316` |
| A18 | `publisher` écrit sur une branche séparée, par défaut `ofsi-distributed-results`, jamais PR1 | PARTIEL | défaut `server.py:584` (`OFSI_GITHUB_BRANCH`) ; principe `publisher.py:4`, `:13`. **Aucune garde dans le code** n'interdit de configurer `OFSI_GITHUB_BRANCH=main` ou la branche de PR : « jamais PR1 » repose sur la configuration |
| A19 | `ext_autonomy` produit rapports et propositions mais ne lance pas seul une campagne (acceptation admin) | FAIT | `coordinator/ext_autonomy.py:9-10`, `:153` ; création uniquement via `accept` `:166-174`, route `:218` (admin via `_admin`) |
| A20 | runners typés `synthetic, ppo_train, eval, paired_eval, script, selftest` | FAIT | `worker/runners.py:289` ; refus d'un autre type à la soumission `planner.py:45` |
| A21 | `script` sur liste blanche, pas de shell arbitraire | FAIT | `worker/runners.py:264-268` + `allowed_scripts.json` (dans le bundle signé) ; arguments filtrés `_safe` `runners.py:8-14` ; `Popen` en liste, sans shell `runners.py:83` |
| A22 | « `ext_agent` » parmi les sources de la boucle de recherche | PRÉCISION | `coordinator/ext_agent.py:1-9` gère la **mise à jour de l'agent worker**, pas un agent de recherche : aucune API « agent de recherche » n'existe aujourd'hui |
| A23 | version déployée / tests réels multi-PC passés | NON VÉRIFIÉ | hors de portée (aucun accès VPS/PC) ; STR-077 le dit aussi |

## 2. Tests locaux (simulés) : résultats et défauts prouvés

Exécution (secondes, CPU léger) :

```
distributed_research/scripts/export_coordinator.sh origin/plan/worker-manager-v2 /tmp/coord            # copie, sans fusion
OFSI_COORD_SRC=/tmp/coord python -m pytest -q -rxX distributed_research/tests/                          # code actuel
distributed_research/scripts/export_coordinator.sh origin/plan/worker-manager-v2 /tmp/coordfix --patched
OFSI_COORD_PATCHED=1 OFSI_COORD_SRC=/tmp/coordfix python -m pytest -q distributed_research/tests/       # avec correctif
```

Mesuré le 2026-12-03 : code actuel **48 passed, 9 xfailed** (les 9 xfail = défauts prouvés ; un XPASS ferait échouer la suite) ; code corrigé **57 passed** ; sans `OFSI_COORD_SRC`, le module de chaos est sauté (31 passed, 2 skipped). Avec `OFSI_COORD_PATCHED=1` sur le code **actuel**, les 9 tests échouent par **assertion** (pas par erreur d'environnement).

Chaque test : défaut injecté + témoin. Fichier : `distributed_research/tests/test_coordinator_chaos.py`.

### 2.1 Défauts prouvés (preuve minimale)

| id | défaut | preuve minimale (code actuel) | gravité / atteignabilité | correctif proposé |
|---|---|---|---|---|
| **B1** | **Fencing** : un ancien bail de la **même** machine clôt une tentative plus récente | bail L1 → expiration → la même machine reçoit la tâche (L2, tentative 2) → résultat de L1 : `{'accepted': True, 'late': True}`, tâche `succeeded` avec le résultat **de la tentative 1**, puis heartbeat L2 → `abort` | **Haute** : résultat canonique d'une tentative périmée (autre checkpoint de départ, éventuellement autre version) et calcul récent jeté. Atteignable en multi-slots (un emplacement renvoie l'outbox pendant qu'un autre a repris la tâche) et en mono-slot : l'outbox est triée par `result_id` **aléatoire** (`worker.py:339`) et `claim` part même si l'envoi de l'outbox a échoué (`worker.py:517-518`) | rejeter tout résultat dont le bail n'est pas le bail actif dès qu'un bail actif existe, quel que soit le worker |
| **B2** | résultat > 512 KiB → `succeeded` avec `{"truncated": true}` à la place des données | tâche `succeeded`, `result = {"truncated": true, "bytes": 624076, "summary": ""}` | **Haute** pour l'agrégation (voir B2b) ; contrat 077C violé | `failed`, classe `data` (pas de reprise aveugle, décision humaine) ; les gros résultats doivent passer par artefacts |
| **B2b** | `/api/v1/aggregate/{exp}` compte un fragment tronqué comme fait | 2 fragments `paired_eval` (108 parties chacun), un tronqué → `n=108`, `done=2`, **`complete: True`** | **Haute** : agrégat « complet » avec la moitié des parties. (`ext_campaigns.aggregate` `:232-248` est, lui, protégé : il exige `n == games_per_shard`) | ne compter que les fragments `succeeded` avec `n` entier > 0, non tronqués, non invalides |
| **B3** | résultat contenant NaN/Infini → `succeeded` avec `{"invalid_result": …}` | tâche `succeeded` | Moyenne–haute | idem B2 |
| **B4** | aucune notion d'**artefact obligatoire** : sortie absente ou non confirmée → `succeeded` | tâche `succeeded` avec un seul artefact `eval` non confirmé alors que 2 sont attendus ; côté worker, `Script.artifacts` renvoie une liste vide si le motif ne trouve rien (`runners.py:272-277`) | Moyenne (manque fonctionnel, pas régression) | `req.required_artifacts = [{kind, min_count}]` (opt-in) vérifié à la fin |
| **B5** | redémarrage machine : remise en file **sans limite** | `max_attempts=2`, 8 cycles claim → `worker_restarted` : `status='ready', attempts=8` | Moyenne : boucle infinie si la tâche fait planter/redémarrer la machine (077C : « éviter boucles ») | même plafond que `sweep` (`max_attempts + 2`), puis `failed` + attention |
| **B6** | `result_id` réutilisé pour une autre tâche/bail → ancienne réponse renvoyée | complete(A, `r_same`) puis complete(B, `r_same`, autre contenu) → `{'accepted': True, 'idempotent_replay': True}` ; B reste `leased` | Basse en pratique (uuid4, 64 bits) mais le worker efface son outbox sur cette réponse : résultat perdu silencieusement ; contrat 077C (« idempotence liée à task/attempt/lease/digest ») | colonne `results.digest` (migration additive) ; réponse rejouée seulement si tâche, bail et contenu identiques, sinon refus (400 → `.rejected` côté worker) |
| **B7** | annulation (ou suspension) demandée puis rapport `failed` → tâche **remise en file** | `cancel` puis `failed` : `status='ready'`, `control=''` ; idem `suspend` (**B7b**) | Moyenne : annulation confondue avec panne ; atteignable si une exception survient pendant l'arrêt (`worker.py:459-460`) ou avec un agent ancien | l'intention (cancel/suspend) prime : `cancelled`/`suspended` |

### 2.2 Témoins qui passent (comportements corrects vérifiés)

- Résultat périmé d'une **autre** machine pendant qu'une tentative est active : rejeté, la tâche continue (`Fencing.test_witness_other_worker_stale_result_rejected`).
- **Ordre inverse** sur deux machines : le résultat récent est canonique, l'ancien ignoré, un seul `task_succeeded`.
- **ACK perdu** (même `result_id` renvoyé) : rejeu idempotent, une seule ligne `results`, un seul `task_succeeded`, une seule publication.
- **Panne en plein commit** : exception Python injectée après `_finish_success` → rollback complet ; **processus tué** (`os._exit`) dans la transaction de fin → au redémarrage, rien d'écrit à moitié, le renvoi est accepté une fois.
- **Tâche identique** dédupliquée à la soumission (empreinte) ; checkpoint final non confirmé jamais retenu.
- **Limites** : expiration de bail plafonnée à `max+2` ; échec déterministe plafonné à `max_attempts` avec attention.
- **Annulation vs panne** via expiration de bail ou redémarrage : `cancelled` / `suspended` correctement conservés.
- Choix documenté (non contesté ici) : résultat tardif accepté si **personne** ne détient la tâche (calcul déjà payé).

### 2.3 Constats (manques ou risques, pas des bugs du contrat actuel)

- **G1 — graines** : hors `ext_campaigns`, aucune réservation de graines ; deux tâches dont les blocs `seed0/per` se recouvrent sont acceptées (test `Seeds.test_gap_…`). `ext_campaigns.validate` calcule des blocs disjoints (`ext_campaigns.py:131-148`) mais son `aggregate` vérifie la disjonction des **plages planifiées**, pas des graines réellement jouées (`:236-240`).
- **G2 — runner `paired_eval`** : `n` = intersection des `_id` ; un `_id` dupliqué est écrasé (dict), aucune liste de specs manquantes/dupliquées n'est rapportée (`runners.py:225-259`, test `Seeds.test_gap_paired_eval_runner_…`).
- **G3 — durabilité** : `synchronous=NORMAL` (`store.py:67`). Un ACK peut précéder la persistance réelle en cas de coupure de courant ; le worker a alors effacé son outbox. Non testable sans matériel ; `synchronous=FULL` coûte un fsync par commit.
- **G4 — rapports privés orphelins** : `enqueue_private` écrit le fichier avant la validation de la transaction (`store.py:306-308`) ; après rollback, le fichier reste sans ligne `artifacts` et `gc` ne parcourt que la base (`store.py:291`) : fuite disque mineure.
- **G5 — environnement des tâches** : seules 4 variables de profil sont contrôlées (`common/protocol.py:33`) ; le worker part de `os.environ` de la machine (`worker.py:351`) et ne retire que ces 4 clés (`:360`). `OFSI_FRACS`, `OFSI_SPAWNFEAT`, `OFSI_MASKSTOP`, `OFSI_DECODE_SEED` d'une tâche **viennent donc de la machine**, sans trace dans le résultat.
- **G6 — accès des agents** : un seul jeton admin pour soumettre ; pas de scope « submit borné par budget/types » distinct de « read-results » (077D).
- **G7 — publication** : branche de publication non verrouillée dans le code (A18).

## 3. Contrat minimal ResearchRequest / ResearchResult v1 et boîte de réception (implémenté : schéma + validateur + tests, **non déployé**)

Fichiers : `distributed_research/schemas/research_request.v1.schema.json`, `research_result.v1.schema.json`, `inbox_event.v1.schema.json` (JSON Schema draft 2020-12) ; `distributed_research/contract.py` (validateur en bibliothèque standard, recoupé par `jsonschema` dans les tests quand il est installé ; test qui interdit tout mot-clé de schéma non implémenté) ; `distributed_research/inbox.py` ; exemple `distributed_research/examples/build_ofz_screening_request.py` (criblage OFZ 120 k, SHA de démonstration).

**ResearchRequest v1** (`schema: "ofsi.research_request/v1"`) : `request_id`, `idempotency_key`, `author` (déclaré, remplacé par l'identité authentifiée côté serveur), `str_ref`, `hypothesis_id`, `parent_result_id`, `question`, `rival_hypotheses`, `protocol` (id, `doc_sha256`, `confirmatory`, `lineage_required`, `forbidden_seed_ranges`), `code` (commit, `bundle_sha256`, version), `inputs` (rôle, SHA-256, lignée), `profile` (obs, fracs, MASKSTOP, décodage, RNG, backend), `scenario`, `seeds` (splits explicites), `tasks` (DAG typé : `prepare, eval_shard, paired_eval_shard, collect_shard, replay, diagnostic, ppo_train, aggregate, compare, analysis`, ressources, `required_artifacts`, `resume_policy`, tentatives), `criteria`, `budget` (plafonds + estimation), `priority`, `retry`, `required_artifacts`. Règles sémantiques : DAG acyclique et dépendances connues ; graines uniques dans et entre splits, hors plages interdites, réservées par un seul shard ; `confirmatory`/`holdout` seulement si protocole confirmatoire **et** document épinglé ; lignée `unknown`/`teacher` refusée selon le protocole ; `ppo_train` **jamais découpé en shards** ni sur des graines d'évaluation ; estimation ≤ plafond ; backend JAX ⇒ tâche `prepare` d'équivalence ; aucun champ de commande (schéma fermé). Déduplication par **empreinte de contenu** (hors identité/clé).

**ResearchResult v1** : `result_id`, `request_id`, `task_id`, `shard_id` (empreinte de spec), `attempt`, `lease_id`, statut, temps UTC, machine **pseudonymisée** (`m_<hex>`), code/runner/profil, entrées, graines attendues/terminées/manquantes, compteurs, ressources, checkpoint (confirmé ?), métriques, artefacts (SHA-256, taille, `confirmed` posé par le coordinateur, stockage, confidentialité), extrait de journal borné, `digest` (SHA-256 du JSON canonique). `classify_result` **re-dérive** le statut : `SUCCEEDED` seulement si complet (unités, graines sans manque ni doublon, artefacts obligatoires confirmés, checkpoint confirmé, pas de troncature, nombres finis, digest correct) ; sinon `PARTIAL` (unités valides partielles) ou `FAILED_VALIDATION` ; `CANCELLED` et `FAILED` déclarés restent distincts.

**Boîte de réception** (réutilise les tables du coordinateur) : curseur = `events.seq` (AUTOINCREMENT, strictement croissant, jamais réutilisé) ; les événements `research.RESULT_READY | RESULT_PARTIAL | FAILED | BLOCKED | CANCELLED | RESULT_LATE_DUPLICATE` sont des lignes ordinaires de `events` (même schéma de colonnes, visibles par le tableau de bord et `/api/v1/events?after=`). Tables ajoutées (migration additive) : `research_results` (archive de toutes les tentatives, index unique tâche/tentative/bail), `research_canonical` (un seul canonique par tâche/shard), `inbox_cursors`, `inbox_acks`. Résultat + événement dans **une** transaction ; `fetch` n'avance pas le curseur ; `ack` idempotent, mémorise un ACK hors ordre sans sauter de trou ; un curseur par consommateur ; rien n'est effacé à l'ACK ; un succès d'une tentative antérieure à la tentative active n'est jamais canonique (fencing, même machine). Connexions propres en `synchronous=FULL`.

Tests (`test_contract.py`, `test_inbox.py`, 32 tests, < 2 s) : schéma ↔ `jsonschema`, refus de commande/type inconnu, cycle, graine dupliquée entre splits/shards, plages interdites, splits protégés, provenance, PPO non découpé, budget, NaN ; résultat tronqué/NaN/graine manquante ou dupliquée/artefact manquant ou non confirmé/digest altéré ; curseur monotone, ACK perdu → relivraison, ACK hors ordre, deux consommateurs, redémarrage, panne injectée et **processus tué** entre l'écriture du résultat et celle de l'événement (rien de partiel), conflit de contenu sur un même `result_id`, greffe sur la base réelle du `Store` (si `OFSI_COORD_SRC`).

**Intégration proposée (non faite)** : (1) appliquer le correctif §6 ; (2) dans `planner.complete`, après décision, appeler `Inbox(store.db).record_result(...)` **dans la même transaction** (convertir l'enveloppe actuelle `body` + ligne `tasks` en ResearchResult, `active_attempt = attempts+1` de la tâche) ; (3) routes `GET /api/v1/x/inbox?consumer=&after=` et `POST /api/v1/x/inbox/ack` avec un jeton **lecture** par consommateur ; `POST /api/v1/x/research/requests` (preview/validate puis création des tâches) avec un scope `submit` borné (types allowlist, plafond CPU/GPU, graines `dev`), distinct de l'admin ; (4) migration SQLite réversible (snapshot existant `store.py:79-86`), canari, rollback sans perte de file.

## 4. Hors de portée sans matériel — simulé vs non validé

| sujet | statut ici |
|---|---|
| fencing, ordre inverse, ACK perdu, idempotence, limites de tentatives, annulation/pause/panne, rollback de transaction, processus tué en plein commit, résultats tronqués/NaN/artefact manquant | **simulé** en processus (SQLite local), reproductible |
| reprise inter-PC réelle (extinction brutale d'un PC A, reprise sur PC B depuis checkpoint confirmé, retour de A avec un ancien résultat) | **non validé** (aucun PC) ; la logique coordinateur correspondante est couverte par B1/témoins |
| Windows ↔ Linux (chemins, verrous de fichiers, `taskkill`, remplacement atomique de checkpoint), CPU ↔ GPU (dtype, CUDA), restauration exacte optimiseur/RNG/sampler | **non validé** |
| coupure de courant du VPS (durabilité `synchronous=NORMAL`), disque plein réel, réseau coupé pendant un upload, proxy | **non validé** (G3) |
| publication GitHub vérifiée, stockage privé, quota | **non testé ici** (les tests existants du coordinateur `test_publishing.py` passent sur dépôt local) |
| débit réel des workers, coût de transfert, file d'attente avec plusieurs PC | **non mesuré** |

Aucune disponibilité de matériel, aucune supériorité de méthode ni aucun déploiement n'est revendiqué.

## 5. Rendre répartissable le palier 120 k / 500 k de `docs/PROTOCOLE_OPENFRONT_ZERO.md`

Principe : on **répartit les évaluations et les collectes** (shards indépendants), **pas** l'entraînement PPO : un run `ppo2` par (bras, graine) reste séquentiel sur une machine (reprise `--resume --max-decisions N` au palier suivant, éventuellement sur une autre machine compatible). Aucun PPO synchrone réparti n'est promis.

1. **Correctif §6 appliqué et déployé** (B1–B7) avant toute campagne : sinon un shard peut être clos par une tentative périmée ou compté complet tronqué.
2. **Profil complet dans la tâche** (G5) : ajouter à `TASK_ENV`/`PROFILE_KEYS` `OFSI_FRACS`, `OFSI_SPAWNFEAT`, `OFSI_MASKSTOP`, `OFSI_DECODE_SEED` (valeurs en liste blanche) et **retirer** ces variables de l'environnement hérité du worker ; les inclure dans l'empreinte et dans le résultat.
3. **Recette PPO figée** : `PPOTrain.ALLOWED` ne connaît pas `--shape-gamma-match` (booléen) ni `--lineage` (`runners.py:189-193`) ; ajouter ces deux options (pas de chemin libre type `--run-root`) et une tâche `ppo_train` par (bras, graine 80 100 00i) avec `resume_policy=from_checkpoint`, `compat_need=resume`, palier = `max_decisions`. Checkpoint de palier épinglé (`/api/v1/artifacts/{sha}/pin`).
4. **Évaluation du protocole** : le runner `eval/paired_eval` appelle `eval2.py` (`runners.py:247`) alors que le protocole impose `eval_big.py` (suite 108 specs, entrelacement des 3 checkpoints par `_id`, `overtime`, horizon 2500, `spawngreedy:` + échantillonné). `eval_big.py` est déjà en liste blanche `script`, mais sans contrat de sortie : ajouter un runner typé `ofz_eval` (agents = 3 checkpoints par bras, bloc `seed0`, sous-ensemble de specs par shard) qui rapporte **par spec** (victoire, survie, territoire durable, `_id`, graine d'entraînement) et la liste des specs manquantes/dupliquées (corrige G2 pour ce runner).
5. **Shards d'évaluation** : bloc de criblage `--seed0 80000000` (108 specs) découpé en 6 shards de 18 specs (ou par carte × bots), identifiant de shard = empreinte (bras, checkpoints, bloc, specs, version) ; blocs confirmatoires 81 M **jamais** soumis par un agent sans `protocol.confirmatory=true` et manifeste de gel épinglé (§3) ; plages interdites (72–77 M, ≥ 82 000 001, cartes de confirmation finale) refusées à la validation.
6. **Collecte** (Z1 : jeux de données agent aléatoire/Zero) : un shard = un fichier `shard_*.npz` + `lineage.json`, artefacts obligatoires (`dataset`, `ledger`), déduplication par `episode/decision id`, refus d'un shard professoral dans une lignée `zero`.
7. **Agrégation vérifiée** : n'utiliser que des shards `SUCCEEDED` au sens de `classify_result` (toutes specs du bloc, aucune en double, artefacts confirmés), calcul **depuis les fichiers bruts** (pas depuis les résumés), couverture et exclusions rapportées ; McNemar/bootstrap appariés selon §8 du protocole.
8. **Compatibilité** : clé `eval` de `COMPAT_FILES` ne couvre que `eval2.py` (`common/protocol.py:22`) ; ajouter `eval_big.py`, `val_common.py`, `lineage.py` pour que deux shards d'un même bloc ne mélangent jamais deux versions d'évaluation.
9. **Collecte des résultats** : boîte de réception §3 (curseur par consommateur) ; un événement par shard + `AGGREGATE_READY` par bloc ; signal « résultat majeur » seulement à l'agrégat (077D).
10. **Coûts (estimations du protocole, non mesurées ici)** : 120 k ≈ 11,5 h/graine sur 4 cœurs ; l'évaluation ≈ 1,6–1,8 h par agent et bloc de 108 parties se répartit linéairement en shards ; l'entraînement ne se raccourcit qu'en exécutant **en parallèle des runs indépendants** (bras × graines) sur des machines différentes.

## 6. Correctif proposé (déclaré, non appliqué à la branche)

`distributed_research/patches/0001-str077-fencing-validation-restart-cancel.patch` (contre `origin/plan/worker-manager-v2` @ 34af532 ; s'applique par `patch -p1`, vérifié sur une copie fraîche). Chaque modification est précédée d'un test qui échoue sur le code actuel (§2.1).

- `coordinator/planner.py` : `complete` — fencing quel que soit le worker (B1) ; `_success_blockers` (B2/B3/B4) → échec classe `data`, et résultat tardif invalide jamais accepté ; `_finish_stop_or_failure` (B7) ; idempotence (`result_id`, tâche, bail, digest) (B6) ; `INSERT INTO results` à colonnes nommées ; `worker_restarted` plafonné à `max_attempts + 2` (B5).
- `coordinator/store.py` : migration additive `results.digest` (snapshot automatique avant migration déjà prévu par `store.py:79-86`).
- `coordinator/server.py` : `App.aggregate` ne compte que les fragments exploitables (B2b).
- `tests/test_coordinator03.py` : **deux tests existants modifiés, déclaré** — `test_completion_contract` et `test_large_result_truncated` affirmaient l'ancien contrat (NaN/tronqué → succès avec marqueur) ; ils affirment maintenant `failed` / classe `data`.

Changement de comportement à connaître : un résultat > 512 KiB ou non fini fait désormais **échouer** la tâche (attention, pas de reprise automatique) au lieu d'un faux succès ; les runners qui produisent de gros résultats doivent les mettre en artefacts.

Non-régression (copie locale, hors tests nécessitant moteur Node/OpenFront, EXE Windows, navigateur, image Docker ou test de charge) : suite du coordinateur **260 passed, 7 skipped** avec le correctif, identique à la référence sans correctif (**260 passed, 7 skipped**), les deux tests modifiés compris.

## 7. Limites de cet audit

- Les tests de chaos appellent `Planner`/`Store`/`App` **en processus** : ils ne couvrent ni la couche HTTP réelle (codes 400/500 vus par le worker), ni le worker complet. La traduction `ValueError → HTTP 400` du refus B6 côté serveur n'est pas testée ici.
- Le scénario d'atteignabilité de B1 côté worker (outbox triée aléatoirement, `claim` malgré un envoi échoué, multi-slots) est déduit de la lecture du code (`worker.py:339`, `:517-518`), pas exécuté avec un vrai worker.
- La boîte de réception repose sur l'ordre de validation unique de SQLite ; sur un SGBD multi-écrivains, `AUTOINCREMENT` ne suffit pas comme curseur.
- B4 est un **manque** (aucun runner ne déclare encore ses artefacts obligatoires) ; le correctif le rend possible en opt-in, il ne l'impose à aucune tâche existante.
