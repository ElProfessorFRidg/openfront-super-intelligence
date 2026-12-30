# Coordinateur de calcul distribué OFSI — mode d'emploi

Pour les futures sessions Claude et pour le propriétaire. Ce document décrit le code tel qu'il est sur la branche `dash-visuel-v2`
(base : `origin/plan/worker-manager-v2`, commit eff87f2, PR n°5 — le code de la production, console à distance comprise). Les routes et les paramètres sont tirés du code (`distributed/coordinator/server.py`,
`distributed/coordinator/ext_*.py`, `distributed/worker/runners.py`). En cas de doute, le code fait foi.

> **Aucun secret dans ce document.** Les jetons (`OFSI_ADMIN_TOKEN`, `OFSI_READ_TOKEN`), la clé publique de vérification (`OFSI_SIGNING_PUBKEY`)
> et la clé privée de signature (`OFSI_SIGNING_KEY`) sont stockés **uniquement dans Coolify** : les trois premiers dans les variables de l'application
> `ofsi-coordinator`, la clé privée dans une variable partagée du **projet** *OpenFront SI*, non injectée dans le conteneur.
> Ne jamais les afficher, les coller dans une conversation, un fichier ou un commit. Dans une session Claude Cloud, le jeton est injecté
> par le proxy (« network secret ») : `OFSI_COORD_TOKEN=injected`.

Documents voisins : [`distributed/README.md`](../distributed/README.md) (conception, sécurité, validation),
[`distributed/deploy/COOLIFY.md`](../distributed/deploy/COOLIFY.md) (déploiement réel), [`distributed/VALIDATION.md`](../distributed/VALIDATION.md) (tests exécutés).

---

## 1. Architecture

```
 Claude Cloud (CLI ofsi_dist.py)      Propriétaire (navigateur : console web)
            │ HTTPS + Bearer                     │ HTTPS + Bearer (jeton gardé en sessionStorage)
            ▼                                    ▼
 ┌──────────────── VPS Coolify : conteneur ofsi-coordinator (Python stdlib + SQLite WAL) ────────────────┐
 │ API JSON /api/v1/* · WebSocket /api/v1/stream · console web /  (distributed/coordinator/web/)           │
 │ planificateur (dépendances, baux, priorités, règles) · journal d'événements · artefacts SHA-256         │
 │ versions signées (Ed25519) · extensions ext_*.py · publieur GitHub (branche dédiée) · superviseur       │
 └──────────────────────────────────────────────────────────────────────────────────────────────────────────┘
            ▲ HTTPS sortant uniquement (le worker appelle le VPS ; NAT sans problème)
   PC Windows (RTX 5060, CUDA)       PC / sessions Linux        …
   worker.py : hello → claim → heartbeat (métriques, checkpoints) → complete
```

| notion | ce qu'il faut savoir |
|---|---|
| **Coordinateur** | `python -m distributed.coordinator.server` ; état complet dans `/data/coordinator.sqlite3` (tables `workers`, `enroll`, `versions`, `experiments`, `tasks`, `artifacts`, `events`, `results`, `metrics`, `champions`, `publish`, `decisions`, `private_refs`, `kv`, plus les tables des extensions). Il ne calcule rien. Toutes les mutations passent par une transaction sous un verrou : un redémarrage reprend l'état exact. |
| **Workers** | `distributed/worker/worker.py` (version d'agent `AGENT_VERSION`, actuellement **2.9**). Chaque machine a son propre jeton `wkr_…`, obtenu par enrôlement avec un jeton `enr_…`, révocable seul. Le worker tire les tâches (claim), exécute le script du projet dans `versions/<id>/`, envoie un heartbeat (progression, métriques, checkpoint, état matériel `live`) puis le résultat (`complete`), mis en boîte d'envoi persistante tant qu'il n'est pas accepté. |
| **Versions signées** | Une version = `git archive` d'un commit (code seulement) + manifeste signé Ed25519. Le worker vérifie la signature avec la clé publique de sa config, puis le SHA-256 du bundle. Un VPS compromis ne peut donc pas faire exécuter de code non signé. Le manifeste porte des **empreintes de compatibilité** (`engine`, `adapter`, `actions`, `obs`, `model`, `reward`, `training`, `eval`, `deps`). |
| **Artefacts adressés par contenu** | Checkpoints, jeux de données, évaluations, traces : identifiés par leur SHA-256, vérifiés à l'écriture (`PUT /api/v1/artifacts/<sha>`) et à la lecture, immuables. Quota (`OFSI_ARTIFACT_QUOTA_GB`) + marge de disque libre (`OFSI_MIN_FREE_DISK_GB`) ; ramasse-miettes qui ne supprime jamais un artefact épinglé, champion, checkpoint de reprise, référencé par une tâche non terminée ou par un résultat réussi. |
| **Baux** | Une tâche attribuée a un bail de 120 s renouvelé par chaque heartbeat. Bail expiré (PC éteint, coupure) → la tâche repart en file (`ready`) depuis son **dernier checkpoint confirmé** ; marge de 2 essais de plus que `max_attempts` pour les coupures réseau. |
| **Checkpoints et reprise** | Le worker envoie `ckpt_latest.pt` dès qu'il change (au plus toutes les `ckpt_upload_every_s`) ; le coordinateur ne retient un checkpoint (`tasks.checkpoint_sha`) que s'il est réellement présent avec la bonne taille. À la reprise, le worker télécharge ce checkpoint et relance `ppo2.py --resume`. Les updates rejouées après une reprise remplacent les anciennes dans les courbes. |
| **Incidents** | Chaque échec est classé (`coordinator/incidents.py`) : `config`, `oom`, `gpu`, `disk`, `network`, `env`, `engine`, `version`, `timeout`, `data`, `diverge`, `crash`. La classe fixe la politique : nouvel essai ou non, backoff, exclusion de la machine, besoin d'une décision humaine. Disjoncteur : ≥ 3 échecs de classe machine dans l'heure → quarantaine (10 min × 2^n, 6 h max). |
| **Superviseur** | `coordinator/pilot.py`, déterministe (aucun modèle de langage), modes `off` / `dry` (propose) / `auto` (applique dans un budget horaire, annulable). |

### Profils d'environnement (important pour reprendre un checkpoint)

Variables autorisées dans `env` d'une tâche (liste blanche `distributed/common/protocol.py`, `TASK_ENV`) :
`OFSI_OBS` (v2|v3), `OFSI_REWARD` (linear|log), `OFSI_N_PLAYERS`, `OFSI_AGG` (0|1), `OFSI_FRACS` (v1|fine), `OFSI_SPAWNFEAT` (legacy|share).
Elles ne sont **jamais héritées de la machine** (le worker les retire de son environnement) ; elles sont héritées du modèle source quand
`init_from` désigne une tâche. Avant de lancer un `ppo_train` depuis un checkpoint (init ou reprise), le worker (agent ≥ 2.9) lit l'`arch` du
checkpoint et refuse avec la classe **`config`** (aucun nouvel essai) si le profil ne correspond pas.

**Une tâche partant d'it2b ou d'it3 doit porter `"env": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}`.**

Un agent < 2.9 refuse `OFSI_FRACS`/`OFSI_SPAWNFEAT` (« variable d'environnement refusee », classe `env`) : publier d'abord une version contenant
l'agent 2.9 et laisser la mise à jour automatique des workers s'appliquer (page Machines → « Mises à jour du worker ») avant de soumettre ces tâches.

---

## 2. Rôles et jetons

| rôle | jeton | droits |
|---|---|---|
| admin | `OFSI_ADMIN_TOKEN` (≥ 24 caractères) | tout |
| lecture | `OFSI_READ_TOKEN` (facultatif) | toutes les routes `GET` d'état (dont `/api/v1/x/*` en GET) ; tout `POST` → 403 « lecture seule » |
| worker | `wkr_…` (un par machine) | `/api/v1/worker/*`, `PUT`/`GET` d'artefacts, `GET` des bundles de version |
| public | aucun | `/healthz`, `/`, `/web/*`, `/manifest.webmanifest`, `/sw.js`, `/icon.svg`, `POST /api/v1/enroll` (avec jeton d'enrôlement) |

En-tête : `Authorization: Bearer <jeton>`. Échecs d'authentification limités par client (10 / min par défaut, `OFSI_AUTH_FAIL_LIMIT`) → 429.
WebSocket : le jeton passe dans le sous-protocole `bearer.<jeton>` (rôles admin et lecture seulement), origine vérifiée.

---

## 3. CLI `distributed/cli/ofsi_dist.py`

Configuration : `OFSI_COORD_URL` (ex. `https://ofsi.57.128.183.60.sslip.io`), `OFSI_COORD_TOKEN` (jeton admin ; `injected` en session Claude Cloud),
facultatif `OFSI_COORD_CA`. Toutes les commandes écrivent du JSON ou un résumé texte.

| commande | effet (route appelée) |
|---|---|
| `brief` | l'essentiel : machines (inactives et pourquoi), compte des tâches, bloquées, en attente, interventions requises, derniers résultats, stockage, versions |
| `status` / `workers` | `GET /api/v1/status` / `GET /api/v1/workers` |
| `tasks [--status s1,s2] [--experiment e]` | liste compacte (`GET /api/v1/tasks`) |
| `task <id>` | détail + 300 derniers événements de la tâche |
| `metrics <id> [--n 400]` | lignes de métriques (`GET /api/v1/tasks/<id>/metrics?n=`) |
| `events [--attention] [--after N] [--type T]` | journal |
| `submit <spec.json>` | soumet une expérience (`POST /api/v1/experiments`) |
| `task-ctl <id> <action> [valeur] [--notes why]` | `cancel`, `suspend`, `requeue`, `resume`, `priority`, `value`, `init_from` (valeur JSON), `unexclude` ; l'API accepte aussi `placement` et `version` |
| `worker-ctl <id> <action> [valeur-json]` | `pause`, `resume`, `revoke`, `allow`, `limits`, `canary`, `rename`, `stop`, `restart`, `update`, `autostart_on`, `autostart_off`, `autostart_cancel` |
| `experiment-ctl <id> <pause|resume|priority|cancel> [valeur]` | contrôle d'une expérience |
| `enroll-token [--label L] [--uses N] [--ttl-h H] [--canary]` | crée un jeton d'enrôlement (par défaut : n'expire jamais, illimité) |
| `enroll-tokens` | liste les jetons d'enrôlement **avec leur valeur** (à ne pas recopier dans une conversation) |
| `enroll-ctl <id> <revoke|allow|delete> [--machines]` | agit sur un jeton (et sur ses machines avec `--machines`) |
| `keygen <fichier>` | nouvelle paire Ed25519 (la clé privée est écrite dans le fichier, en 0600) |
| `release --key <fichier> [--commit C] [--approve] [--no-auto-approve] [--repo .] [--notes N]` | construit, signe et publie une version |
| `version-ctl <id> <approve|revoke|canary|equiv> [valeur-json]` | statut d'une version ; `equiv` déclare une migration validée |
| `upload <fichier> [--kind checkpoint|dataset|file] [--pin]` | envoie un artefact (SHA-256 calculé localement) |
| `download <sha> <dest>` | télécharge et revérifie le SHA-256 |
| `aggregate <expérience>` | agrégation McNemar des `paired_eval` |
| `ack <seq…>` / `ack --all` | acquitte des interventions |
| `publish-flush` / `gc` | force la publication GitHub / le ramasse-miettes |

Exemples :

```bash
export OFSI_COORD_URL=https://ofsi.57.128.183.60.sslip.io OFSI_COORD_TOKEN=injected
python3 distributed/cli/ofsi_dist.py brief
python3 distributed/cli/ofsi_dist.py tasks --status running,failed
python3 distributed/cli/ofsi_dist.py metrics gpu_ppo_it2b_1m --n 50
python3 distributed/cli/ofsi_dist.py task-ctl gpu_ppo_it2b_1m priority 20 --notes "GPU disponible"
python3 distributed/cli/ofsi_dist.py worker-ctl w_1234abcd limits '{"max_cores": 8, "use_gpu": true}'
python3 distributed/cli/ofsi_dist.py events --attention
python3 distributed/cli/ofsi_dist.py ack 1532 1533
```

Sans accès réseau direct au VPS (seulement l'API Coolify) : tâches planifiées Coolify `ofsi-brief` et `remote_ops.py`
(`release`, `submit`, `version`, `task`, `retarget`, `show`, `report`, `brief`) exécutées **dans** le conteneur ; voir `distributed/deploy/COOLIFY.md` §5.

---

## 4. API HTTP

Préfixe `/api/v1`. Réponses JSON ; erreurs `{"error": "..."}` (400 paramètre invalide, 401 non authentifié, 403 interdit / lecture seule,
404 introuvable, 409 conflit d'état, 413 trop gros, 429 trop d'essais, 507 stockage plein). Corps JSON limité à 4 Mo.
Colonne **jeton** : P = public, L = lecture ou admin, A = admin, W = worker.

### 4.1 Cœur (`server.py`)

| méthode | chemin | jeton | paramètres | réponse (résumé) |
|---|---|---|---|---|
| GET | `/healthz` | P | — | `{"ok": true, "t": …}` |
| GET | `/`, `/web/<fichier>` | P | — | console (HTML/JS/CSS, ETag) |
| GET | `/manifest.webmanifest`, `/sw.js`, `/icon.svg` | P | — | coquille PWA |
| GET | `/api/v1/stream` | L (sous-protocole `bearer.<jeton>`) | messages client `{"op": "resume", "after": seq}`, `{"op": "refresh"}`, `{"op": "ping", "n"}` | WebSocket : `hello` (état complet + curseur), `events`, `status` (deltas), `tick`, `pong` |
| POST | `/enroll` | P + jeton `enr_…` | `{"enroll_token", "name", "hw"}` | `{"worker_id", "token"}` (403 si jeton invalide) |
| GET | `/console` | L | — | `{"write", "presets", "requirements", "signing_pubkey", "releases_url", "public_url", "checkpoints", "models", "experiments"}` |
| GET | `/status` | L | — | `{"t", "workers": [...], "revoked_workers", "tasks": {statut: n}, "attention", "idle_workers", "experiments", "storage", "versions", "publish", "blocked", "champion", "waiting"}` |
| GET | `/workers` | L | — | `status().workers` |
| GET | `/tasks` | L | `id`, `status` (liste séparée par des virgules), `experiment`, `limit` (500) | lignes de tâches (params, req, deps, init_from, progress, result… décodés) |
| GET | `/tasks/<id>` | L | — | tâche + `events` (300 derniers) |
| GET | `/tasks/<id>/metrics` | L | `n` (400) | liste des lignes de métriques (ordre chronologique) |
| GET | `/tasks/<id>/placement` | L | `retry=1`, `copy=1` | machines candidates et raisons d'inéligibilité |
| GET | `/events` | L | `after` (seq), `limit` (≤ 2000), `attention=1`, `task`, `type`, `latest=1` | événements `{seq, t, type, severity, task_id, worker_id, experiment_id, data, attention, acked}` |
| GET | `/logs` | L | filtres combinables (niveau, texte, curseurs `before`/`after`) | journal expurgé |
| GET | `/logs/export` | L | mêmes filtres | fichier JSONL expurgé |
| GET | `/alerts` | L | — | alertes groupées et dédupliquées `{alerts: [{key, severity, title, detail, cause, advice, since, count}], counts}` |
| GET | `/diagnostics` | L | — | auto-diagnostic du coordinateur |
| GET | `/pilot` | L | — | instantané du superviseur (mode, propositions, état des machines) |
| GET | `/incidents` | L | `limit` (50) | incidents classés |
| GET | `/private-store` | L | `planned` | état du stockage privé et rapport de rétention |
| GET | `/experiments` | L | — | expériences avec compteurs |
| GET | `/versions` | L | — | versions (manifeste, `equiv`, statut) |
| GET | `/artifacts` | L | — | 500 derniers artefacts |
| GET | `/enroll-tokens` | L | — | jetons d'enrôlement (valeur incluse pour l'admin seulement) |
| GET | `/champions` | L | — | historique des champions |
| GET | `/promotion-check/<exp>/<clé>` | L | `alpha` (0,05) | `{"eligible", …raisons}` |
| GET | `/publish` | L | — | file de publication GitHub |
| GET | `/aggregate/<exp>` | L | — | agrégation McNemar par `compare_key` |
| GET | `/extensions` | L | — | pages web des extensions |
| POST | `/console/preview` | A | formulaire de tâche (`preset`, `name`, `params`, `obs`, `fracs`, `spawnfeat`, `device`, `placement`…) | aperçu de placement |
| POST | `/console/tasks` | A | idem | 201 `{"experiment", "created", "duplicates"}` |
| POST | `/experiments` | A | spécification (§6) | `{"experiment", "created", "duplicates"}` |
| POST | `/experiments/<id>/control` | A | `{"action": pause|resume|priority|cancel, "value", "why"}` | `{"ok": true}` |
| POST | `/tasks/<id>/control` | A | `{"action": placement|cancel|suspend|requeue|resume|priority|value|init_from|unexclude|version, "value", "why"}` | `{"ok": true}` |
| POST | `/tasks/<id>/copy` | A | `{"placement": {"workers": [...], "best": bool}}` | 201, nouvelle tâche (tâche d'origine terminée) |
| POST | `/workers/<id>/control` | A | `{"action": pause|resume|revoke|allow|limits|canary|rename|stop|update|restart|autostart_on|autostart_off|autostart_cancel, "value"}` | `{"ok": true}` |
| POST | `/enroll-tokens` | A | `{"label", "ttl_h", "uses", "canary"}` | `{"enroll_token"}` |
| POST | `/enroll-tokens/<id12>/control` | A | `{"action": revoke|allow|delete, "machines": bool}` | `{"ok": true}` |
| POST | `/versions` | A | `{"manifest": <manifeste signé>}` | `{"created", "upload": "/api/v1/versions/<id>/bundle"}` ; 400 si signature invalide |
| PUT | `/versions/<id>/bundle` | A | corps = bundle ; `status=approved|canary`, `auto_approve=1|0` | `{"ok", "status"}` ; canari → tâche `selftest_<id>` |
| GET | `/versions/<id>/bundle` | L ou W | — | bundle `.tar.gz` |
| POST | `/versions/<id>/control` | A | `{"action": approve|revoke|canary|equiv, "value", "why"}` | `{"ok": true}` |
| PUT | `/artifacts/<sha>` | A ou W | corps = fichier ; `kind`, `name`, `task` | 201 créé, 200 déjà présent, 400 SHA différent, 413, 507 |
| GET | `/artifacts/<sha>` | L ou W | — | contenu |
| POST | `/artifacts/<sha>/pin` | A | `{"pinned": bool}` | `{"ok": true}` |
| POST | `/events/ack` | A | `{"seqs": [..]}` ou `{"all": true}` | `{"ok": true}` |
| POST | `/promote` | A | `{"experiment", "compare_key", "alpha", "why"}` | promotion ou refus motivé |
| POST | `/pilot/control` | A | `{"mode": off|dry|auto, "paused", "budget_per_h"}` | configuration |
| POST | `/pilot/tick` | A | — | passe du superviseur |
| POST | `/pilot/decisions/<n>/undo` | A | — | annulation d'une décision |
| POST | `/private-store/sync` | A | — | synchronisation du stockage privé |
| POST | `/gc` | A | — | `{"freed": octets}` |
| POST | `/publish/audit`, `/publish/flush` | A | — | publication GitHub |
| POST | `/worker/hello` | W | `{"hw", "agent", "limits", "restarted", "autostart", "deploy"}` | `{"worker_id", "paused", "limits", "poll_s", "autostart_want"}` |
| POST | `/worker/claim` | W | `{"live", "limits", "autostart"}` | `{"task": {...} | null, "reason"}` (+ `agent_update`, `diagnose`, `live_view`…) |
| POST | `/worker/heartbeat` | W | `{"task_id", "lease_id", "progress", "metrics": [...], "checkpoint_sha", "live", "autostart"}` | `{"command", "limits", "task_command"?, …}` |
| POST | `/worker/complete` | W | `{"task_id", "lease_id", "result_id", "outcome", "result", "error", "error_class", "exit_code", "checkpoint_sha", "artifacts", "elapsed_s", "used_gpu", "requeue", "metrics_tail", "progress"}` | `{"accepted", "retry"?, "error_class"?}` (idempotent par `result_id`) |

Exemple : `GET /api/v1/tasks/gpu_ppo_it2b_1m/metrics?n=2` →
`[{"update": 41, "env_steps": 167936, "decisions_per_s": 552.3, "recent200_winrate": 0.41, "pg_loss": -0.011, "v_loss": 0.21, "entropy": 2.4, "approx_kl": 0.009, "grad_norm": 0.37, …}, …]`
(les listes et objets, comme `type_hist`, ne sont pas transmis par le worker).

### 4.2 Extensions (`ext_*.py`, préfixe `/api/v1/x/`)

GET = rôle lecture ou admin ; POST = admin (vérifié par le serveur avant l'appel).

| méthode | chemin | module | rôle |
|---|---|---|---|
| GET | `/x/training?days=7&limit=30` | ext_training | **entraînements PPO** en cours ou récents : `update`, `env_steps`, `total` (max_decisions), `frac`, `rate` (débit mesuré env_steps/wall_s sur le dernier segment sans reprise), `eta_s`, `stale`, `last` (dernières métriques), `worker` (nom, GPU, utilisation, VRAM libre), `device`, `env`, `version`, `winrate_note` |
| GET | `/x/training/<id>/series?n=3000&points=600` | ext_training | courbes en colonnes `{x: updates, t, series: {clé: [...]}, replaced_by_resume, source}` ; une update rejouée après reprise remplace l'ancienne |
| GET | `/x/machines/overview` | ext_training | par machine : `state` (occupe, libre, quarantaine, pause, arret, hors_ligne), `since_s` (en ligne depuis / hors ligne depuis), GPU (`util`, `vram_free_gb`), charge, tâches, `quarantine_left_s`, `trips`, `failures_24h` par classe |
| GET | `/x/machines/<id>/hw-history?hours=24` | ext_training | échantillons matériels pris par le coordinateur (1 par minute au plus, gardés 48 h) |
| GET | `/x/experiments/overview` | ext_training | expériences (tâches par statut, échecs par classe), `failures` (classe, conseil, décision humaine), `retrying`, `blocked`, `attention`, `policy` |
| GET | `/x/agent` | ext_agent | mises à jour des workers : dernier agent publié, état par machine |
| POST | `/x/agent/settings` | ext_agent | `{"auto": bool}` |
| POST | `/x/agent/update` | ext_agent | `{"worker": id}` : force la mise à jour d'une machine |
| GET/POST | `/x/arena/tournaments` | ext_arena | liste / crée un tournoi `{"name", "base_task": <paired_eval>, "agents": [...], "priority"}` |
| GET | `/x/arena/tournaments/<id>` | ext_arena | duels et classement (résultats réels seulement) |
| GET | `/x/autonomy/report`, `/x/autonomy/report/public`, `/x/autonomy/reports`, `/x/autonomy/proposals` | ext_autonomy | rapport périodique, résumé public filtré, propositions de campagnes |
| POST | `/x/autonomy/report`, `/x/autonomy/proposals/scan` | ext_autonomy | générer un rapport / chercher des propositions |
| GET | `/x/campaigns`, `/x/campaigns/model`, `/x/campaigns/<id>` | ext_campaigns | campagnes scientifiques en DAG |
| POST | `/x/campaigns/preview`, `/x/campaigns`, `/x/campaigns/<id>/cancel`, `/x/campaigns/tick` | ext_campaigns | valider, créer, annuler, replanifier |
| GET | `/x/compute` | ext_compute | profils, benchmarks, recommandations d'autotune, simulateur d'ETA |
| POST | `/x/compute/bench` | ext_compute | dépôt d'un benchmark |
| POST | `/x/diag/request`, `/x/diag/chain`, `/x/diag/repair` | ext_diag | diagnostics distants (liste fermée), chaîne de récupération bornée |
| GET | `/x/diag/chain`, `/x/diag/list` | ext_diag | état des diagnostics |
| GET | `/x/fleet?days=14` | ext_fleet | versions d'EXE, canaux, retours arrière |
| GET | `/x/governance` ; POST `/x/governance/suggestions` | ext_governance | suivi de livraison ; suggestions (ajout seul, jamais exécutées) |
| POST | `/x/live/<tâche>/start`, `/x/live/<tâche>/stop` ; GET `/x/live/<tâche>`, `/x/live` | ext_live | spectateur en direct d'une évaluation tracée |
| GET | `/x/sequential/evaluate` | ext_notebook | protocoles séquentiels préenregistrés |
| GET | `/x/registry`, `/x/registry/entry`, `/x/registry/lineage`, `/x/registry/actions` ; POST `/x/registry/status` | ext_registry | registre immuable des modèles et lignage |
| GET | `/x/reports/league`, `/x/reports/pareto`, `/x/reports/checkpoints`, `/x/reports/strata/<exp>/<clé>`, `/x/reports/comparison/<exp>/<clé>` | ext_reports | ligue, Pareto, rapports |
| GET | `/x/strategy` ; POST `/x/strategy/validate`, `/x/strategy/(plan|confirm|micro)` | ext_strategy | Strategy Studio |
| GET | `/x/rcmd/<pc>` | ext_rcmd | console à distance d'un PC : `{worker, name, online, agent, supported (agent ≥ 2.7), enabled, locked, kinds, remote_enable_available, pending, history}` (20 dernières commandes, la plus récente en tête) |
| POST | `/x/rcmd/<pc>` | ext_rcmd | `{"kind": powershell|cmd|sh|python, "code" (≤ 20 000 car.), "timeout" (1–900 s, 120)}` : commande mise en file, livrée au prochain contact du PC |
| POST | `/x/rcmd/<pc>/enable` | ext_rcmd | `{"on": true, "pin": "<code>"}` active la console depuis l'interface (§8 bis) ; `{"on": false}` désactive (toujours permis) |
| GET/POST | `/x/perf/<pc>` ; POST `/x/perf/<pc>/cancel` | ext_perf | mode et performances choisis depuis le tableau de bord (`profile`, `slots`, `max_cores`, `max_ram_gb`, `use_gpu`, `max_task_hours`, `night_hours`…), appliqués par le PC (agent ≥ 2.5) |
| GET | `/x/runtime/<pc>` ; POST `/x/runtime/<pc>/install`, `/x/runtime/<pc>/cancel` | ext_runtime | statut système réel et installation / réparation à distance du runtime (`{"variant", "repair"}`) |
| POST | `/worker/rcmd/result`, `/worker/runtime/progress`, `/worker/runtime/result`, `/worker/runtime/system` | ext_rcmd, ext_runtime | routes réservées aux workers |
| POST | `/worker/agent/report`, `/worker/diag/result`, `/worker/live/frame` | ext_agent, ext_diag, ext_live | routes réservées aux workers |

Le détail des paramètres de chaque extension est dans la docstring en tête de son module.

---

## 5. Types de tâches

Liste fermée (`planner.submit`) : `ppo_train`, `eval`, `paired_eval`, `script`, `selftest`, `synthetic`. Les paramètres passent par une
**liste blanche** (`runners.py`) ; aucune valeur ne peut contenir de chemin absolu ni `..`.

| type | script lancé | paramètres autorisés |
|---|---|---|
| `ppo_train` | `ofsi/rl2/ppo2.py --name dist_<id>` | `envs`, `T`, `max_decisions`, `seed`, `ckpt_every`, `lr`, `ent`, `value_warmup`, `kl_ref`, `bc_coef`, `bc_data`, `stage0`, `max_steps`, `d_model`, `layers`, `heads`, `ff`, `selfplay_opp`, `device` (cpu|cuda|auto), `updates`, `epochs`, `mb`, `clip`, `gamma`, `lam`, `bc_bs`, scénario cible `maps` (1 à 6 cartes), `difficulties` (Easy, Medium, Hard, Impossible), `bots` (1 à 4 entiers ≤ 400), `nations` (default|disabled) ; drapeaux `proc_env`, `real`. Avec `init_from` : `--init` ; reprise : `--resume`. Produit `metrics.jsonl` (update, env_steps, decisions_per_s, recent200_winrate, pg_loss, v_loss, entropy, approx_kl, grad_norm, clipfrac, wall_s…) et `ckpt_latest.pt`. |
| `eval` | `ofsi/rl2/eval2.py --agent <a>` | `agent` (`"teacher"`, `"random"`, `{"sha"}`, `{"from_task"}`), `per`, `difficulties`, `maps`, `bots`, `seed0`, `max_steps`, `only`, `envs`, `agent_params`, `trace`, `nations`, `sample` |
| `paired_eval` | `eval2.py` deux fois (A puis B, mêmes parties, même machine) | idem + `agent_a`, `agent_b`, `agent_a_params`, `agent_b_params`, `compare_key`, `role` (`confirmation` pour une promotion) ; résultat `n`, `a_wins`, `b_wins`, `a_only`, `b_only`, `p` (McNemar exact) |
| `script` | `python -u <script> <args…>` | `script` (liste blanche ci-dessous), `args` (liste), `outputs` (motifs de fichiers renvoyés), `output_kind` |
| `selftest` | `distributed/worker/selftest_task.py` | aucun ; créée automatiquement pour une version canari |
| `synthetic` | `distributed/worker/synthetic_task.py` | `steps`, `step_s`, `ckpt_every`, `fail_at`, `oom_at`, `curve`, `fail_if_init`, `champion_if_score` (tests du système) |

Liste blanche des scripts (`distributed/allowed_scripts.json`, signée avec le bundle) : `ofsi/rl2/collect_v2.py`, `ofsi/rl2/adapt_collect.py`,
`ofsi/rl2/counterfactual.py`, `ofsi/rl2/league.py`, `ofsi/rl2/duel.py`, `ofsi/rl2/eval_planner.py`, `ofsi/rl2/compare_eval.py`, `ofsi/rl2/pretrain.py`,
`ofsi/rl2/evolve.py`, `ofsi/bench_parallel.py`, `ofsi/run_skills.py`, `ofsi/repro_check.py`, `perf/scaling_probe.py`, `distributed/worker/bench.py`,
`distributed/worker/synthetic_task.py`, `ofsi/rl2/eval_big.py`, `ofsi/rl2/val_common.py`, `ofsi/rl2/coverage.py`, `distributed/worker/self_update.py`.

---

## 6. Spécification d'expérience (`submit`)

```json
{
  "experiment": {"id": "gpu_it2b", "title": "PPO CUDA depuis it2b", "hypothesis": "…", "priority": 10,
                 "rules": [{"on": "task_failed", "task": "ppo_a", "then": [{"action": "attention", "value": "ppo_a a échoué"}]}]},
  "tasks": [ { "id": "ppo_a", "kind": "ppo_train", "params": {…}, "env": {…}, "req": {…}, … } ]
}
```

| champ de tâche | rôle |
|---|---|
| `id`, `name`, `description` | identifiant (sinon `t_<hex>`), libellés |
| `kind`, `params` | §5 |
| `env` | profil (§1) — obligatoire et explicite pour reprendre it2b/it3 |
| `req` | `cores`, `ram_gb`, `gpu` (`true` requis, `"prefer"`), `vram_gb`, `disk_gb`, `os` |
| `version` | `"latest"` (défaut : dernière approuvée) ou un identifiant de version |
| `compat_need` | `checkpoint`, `resume` ou `eval_compare` : empreintes qui doivent concorder |
| `deps` | dépendances dures : une dépendance en échec **bloque** la tâche (intervention) |
| `init_from` | `{"task": "B"}` attend le checkpoint final de B ; `{"sha": "<64 hex>"}` part d'un checkpoint précis ; `"fallback": "<sha>"` + `"max_wait_s"` : repli explicite |
| `inputs` | `[{"sha", "path"}]` fichiers copiés dans la version avant lancement |
| `priority`, `value`, `est_cost`, `unit` | score = 2^(priorité/10) × valeur / durée estimée sur la machine |
| `watch` | `{"metric", "patience" (30), "min_delta" (0,01), "mode" (max), "on_stagnation" (attention|suspend|cancel), "regression_drop" (0,15)}` |
| `obsolete_if` | tâches qui rendent celle-ci probablement inutile (pénalité tant qu'elles tournent) |
| `max_attempts` | 3 par défaut |
| `held` | créée en pause ; activée par une règle `enable` ou `task-ctl resume` |
| `placement` | `{"workers": ["w_…"], "best": false}` : réserver à certains PC |
| `replica`, `unique_per_experiment` | contrôle de la déduplication (une tâche identique n'est pas recréée) |

Règles (`rules`) : `{"on": "task_succeeded"|"task_failed", "task": "<id>"|"*", "if": [{"path": "result.p", "op": "<", "value": 0.05}],
"then": [{"action": "set_priority"|"set_value"|"enable"|"cancel"|"suspend"|"attention", "target": "<id>", "value": …}], "once": true}`.

Exemple : poursuivre it2b sur le GPU du PC, puis comparer au professeur.

```json
{
  "experiment": {"id": "gpu_it2b_suite", "title": "Suite d'it2b sur RTX 5060", "priority": 15},
  "tasks": [
    {"id": "gpu_ppo_it2b_1m", "kind": "ppo_train",
     "params": {"envs": 16, "T": 64, "max_decisions": 1000000, "seed": 7, "ckpt_every": 5, "lr": "3e-5", "kl_ref": 1.0, "device": "cuda"},
     "env": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"},
     "init_from": {"sha": "<SHA-256 du checkpoint it2b>"}, "compat_need": "checkpoint",
     "req": {"cores": 8, "ram_gb": 8, "gpu": true, "vram_gb": 6}, "est_cost": 1000000, "unit": "decisions",
     "watch": {"metric": "recent200_winrate", "patience": 60, "on_stagnation": "attention"}},
    {"id": "eval_it2b_suite", "kind": "paired_eval",
     "params": {"agent_a": "teacher", "agent_b": {"from_task": "gpu_ppo_it2b_1m"}, "maps": "heldout", "per": 8, "difficulties": "Medium,Hard", "seed0": 9100000, "envs": 4},
     "env": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}, "req": {"cores": 4, "ram_gb": 4}}
  ]
}
```

Autres exemples versionnés : `distributed/examples/*.json` (`ppo_after_model_b.json`, `paired_eval_shards.json`, `sweep_lr.json`, `collect_data.json`, `smoke_synthetic.json`).

**Promotion d'un champion** : uniquement `POST /api/v1/promote`, et seulement avec une évaluation appariée fiable (n ≥ 192 paires sur ≥ 2 fragments,
McNemar exact p < 0,05, une seule version de code, CPU fp32, fragments `role: "confirmation"` sur des graines jamais utilisées en sélection).
Le taux de victoire interne d'un entraînement (`recent200_winrate`) n'est **jamais** une preuve de force.

---

## 7. Versions : publier, canari, approuver, révoquer

1. `release --key <fichier de clé privée> --commit <sha>` : `git archive` du commit (code commité seulement), manifeste avec empreintes, signature Ed25519.
   Le coordinateur vérifie la signature avec `OFSI_SIGNING_PUBKEY` (sinon 400), puis le SHA-256 du bundle.
2. Statut par défaut **canari** : une tâche `selftest_<id>` (reset d'une partie + 200 ticks sur le vrai moteur) s'exécute sur une machine équipée du moteur.
   Succès + `auto_approve` → **approuvée** ; échec → **révoquée** automatiquement. `--approve` publie directement approuvée ; `--no-auto-approve` laisse en canari.
3. `version-ctl <id> approve|revoke|canary`. **Révoquer = rollback** : les tâches non démarrées repartent sur la dernière version approuvée ; une tâche en
   cours garde sa version. Re-pointer une tâche (non en cours) : `task-ctl <id> version latest` (API) ou `remote_ops.py retarget`.
4. `version-ctl <id> equiv '{"model": ["<ancienne empreinte>"]}'` : déclare une migration **validée** (sinon un checkpoint d'une autre empreinte est refusé).
5. Les workers se mettent à jour eux-mêmes (agent) depuis la dernière version approuvée qui contient un `AGENT_VERSION` plus récent ; jamais pendant un calcul.

Clé privée : la générer hors du VPS (`keygen`). Elle est stockée dans Coolify (variable partagée du projet) pour que les sessions puissent signer ;
compromis documenté dans `COOLIFY.md` §2. Pour la changer : nouvelle paire, remplacer `OFSI_SIGNING_PUBKEY` et `public_key` des workers.

---

## 8. Console web

`https://<domaine>/`, connexion avec le jeton admin ou lecture. Thème sombre/clair, utilisable sur téléphone (barre d'onglets en bas), temps réel par WebSocket
avec repli en sondage, palette de commandes (`Ctrl K`), raccourcis `g` + lettre.

| page | contenu |
|---|---|
| Accueil | indicateurs, machines, alertes, activité, expériences |
| **Entraînements** (`g e`) | chaque `ppo_train` en cours ou récent : progression vers `max_decisions`, temps restant estimé au débit mesuré, machine et GPU (utilisation, VRAM), courbes par update (décisions/s, pg_loss, v_loss, entropie, KL, norme du gradient, **victoires internes = indicateur d'entraînement, pas une mesure de force**) et historique GPU/charge de la machine |
| Tâches | file filtrable, tiroir (résumé, métriques, journal, configuration, actions) |
| **Expériences** (`g r`) | interventions requises (avec « Marquer comme traité »), échecs définitifs par classe d'erreur et conduite à tenir, tâches bloquées / en reprise, avancement par expérience |
| Machines | **vue d'ensemble** (en ligne / hors ligne depuis, GPU et VRAM, charge, tâche, quarantaine, échecs 24 h), cartes détaillées, mises à jour du worker ; tiroir avec l'historique matériel |
| Journaux, Versions, Pilotage, Diagnostics, Administration, Comparateur, Parties, Modèles, Données, pages d'extension | inchangés |

### 8 bis. Console à distance (Machines → menu « ⋯ » d'un PC → Console à distance…)

Envoie une commande PowerShell, cmd, sh ou Python du runtime à **un** PC et en affiche la sortie. Code : `coordinator/ext_rcmd.py` (serveur),
`worker/remote_cmd.py` (PC), `web/js/pages/machines.js` (`consoleDialog`).

- **Désactivée par défaut.** Le PC doit l'autoriser : sur le PC, `OFSI-Setup remote-commands on` (`worker.json` → `"allow_remote_commands": true`).
- **Activation depuis l'interface** (agent ≥ 2.8) : possible seulement si la production l'autorise, avec deux variables Coolify de l'application :
  l'interrupteur `OFSI_RCMD_ENABLE=1` et un code secret `OFSI_RCMD_PIN` (≥ 8 caractères ; ne jamais l'écrire ailleurs que dans Coolify).
  Le formulaire « Activer » demande ce code ; 5 codes faux en 15 min bloquent l'activation ; chaque essai refusé lève une intervention.
  L'activation est appliquée au prochain contact du PC (~20 s). **Désactiver** est toujours permis.
- **Verrou local** : `OFSI-Setup remote-commands never` sur le PC interdit toute activation à distance, même avec le bon code (prioritaire).
- Exécution avec les droits du compte qui fait tourner le worker, durée bornée (`timeout`), sortie tronquée à 64 Kio. Chaque envoi et chaque résultat
  créent un événement (`remote_command_sent` avec le texte exact, `remote_command_result`) : tout est tracé. Commande non livrée en 30 min → `expired`.
- **Boutons de copie** (historique) : sur chaque commande, « Copier la commande », « Copier le résultat » (désactivé tant qu'il n'y a pas de sortie) et
  « Copier les deux » ; au-dessus de l'historique, « Copier tout l'historique » (ordre chronologique). « Copier les deux » produit un bloc texte :

  ```
  === Commande rc_… ===
  Horodatage : 07/12/2026 12:41:26 (envoi) · fin 07/12/2026 12:41:28
  PC : PC-RTX5060 (w_…)
  Type : PowerShell
  Code de sortie : 0 · durée 1.4 s
  Statut : done
  --- Commande ---
  Get-Process | Select -First 3
  --- Sortie ---
  …
  ```

  La copie utilise `navigator.clipboard.writeText` dans le gestionnaire de clic ; si le navigateur refuse, repli par sélection de texte
  (`execCommand('copy')`, sinon le texte est affiché sélectionné pour `Ctrl C`). Le bouton affiche « Copié » (ou « Sélectionné : Ctrl C »).

---

## 9. Déploiement (Coolify)

- Application `ofsi-coordinator` du projet *OpenFront SI*, construite depuis la branche configurée dans Coolify avec `distributed/deploy/Dockerfile`.
  **Au 21 décembre 2026, la production exécute `plan/worker-manager-v2` @ `e49f9a2b` (déployée le 20/12 à 09:01 UTC ; vérifié par l'API Coolify et `/healthz`) — la branche `claude/keen-euler-5j6ch0` citée plus haut dans ce mode d'emploi est dépassée (ancêtre de `plan/worker-manager-v2`) : ne pas déployer depuis elle (PR n°5, console à distance `ext_rcmd.py`, mode de calcul, débit en direct)** : déployer une branche
  qui ne contient pas ce code retirerait des fonctions de la production. Vérifier la branche suivie et `git merge-base --is-ancestor` avant tout redéploiement
  (`python -m distributed.coordinator.server`, port 8787, `/data` persistant, santé `GET /healthz`). Limites : 512 Mo de RAM, 1 CPU.
- **Autonomie (feat/coord-autonome)** : pilote `auto` par défaut, contraintes de placement, campagnes continues, télémétrie publiée toutes les 5 min, `GET /api/v1/public/widget` : voir `docs/COORDINATEUR_AUTONOME.md`. Variables ajoutées : `OFSI_PUBLIC_WIDGET` (ou `OFSI_PUBLIC_LIVE=1`), `OFSI_WIDGET_DISPATCH_MIN_S` (défaut 900), `OFSI_WIDGET_DISPATCH_EVENT` (défaut `ofsi-telemetry`).
- Variables : `OFSI_ADMIN_TOKEN`, `OFSI_READ_TOKEN`, `OFSI_SIGNING_PUBKEY`, `OFSI_ARTIFACT_QUOTA_GB`, `OFSI_MAX_ARTIFACT_MB`, `OFSI_MIN_FREE_DISK_GB`,
  facultatives `OFSI_PUBLIC_URL`, `OFSI_RELEASES_URL`, `OFSI_TRUSTED_PROXIES`, `OFSI_GITHUB_REMOTE`/`OFSI_GITHUB_BRANCH`/`OFSI_GITHUB_TOKEN`, `OFSI_PRIVATE_BACKEND`.
- Déployer une nouvelle version du coordinateur : pousser sur la branche suivie puis *Redeploy* dans Coolify. Au démarrage, si le schéma doit évoluer,
  le coordinateur copie d'abord la base (`/data/snapshots/pre_migration_<date>.sqlite3`) et lève l'événement `schema_migrated`. Les migrations n'ajoutent
  que des colonnes/tables. Les extensions créent leurs tables à la demande (`hw_samples` pour l'historique matériel).
- **Rollback** : Coolify → *Rollback* vers l'image précédente ; les données du volume sont conservées (une table ajoutée est ignorée par l'ancienne version).
  En dernier recours, restaurer l'instantané `pre_migration_*` ou l'instantané quotidien `coordinator_<date>.sqlite3` (7 conservés) avec l'ancienne image.
- Ce coordinateur ne doit **jamais** être déployé par une session sans l'accord du propriétaire.

---

## 10. Dépannage et interventions fréquentes (`brief`)

| symptôme dans `brief` / la console | cause probable | que faire |
|---|---|---|
| machine `INACTIVE : aucune version approuvee` ou `moteur absent` | pas de version approuvée compatible, ou runtime incomplet | publier/approuver une version ; réinstaller le runtime (`./ofsi.sh setup`, distribution portable) |
| machine en **quarantaine** | ≥ 3 échecs de classe machine dans l'heure | lire les échecs 24 h (page Machines) ; corriger (disque, pilote GPU, runtime) ; la quarantaine expire seule |
| tâche `failed` classe **config** | profil `env` incompatible avec le checkpoint (ex. it2b sans `OFSI_FRACS=fine`) | corriger `env` (§1) puis **relancer une copie** ; ne pas « reprendre » à l'identique |
| `variable d'environnement refusee : OFSI_FRACS` (classe env) | worker en agent < 2.9 | publier une version avec l'agent 2.9, attendre la mise à jour automatique (page Machines), puis relancer |
| tâche `blocked` : `init_from inconnue` / `modele source … pas disponible` / `profil different du modele source` | dépendance absente ou en échec, ou profil contradictoire | corriger la source ou `task-ctl <id> init_from '{"sha": …}'`, puis `task-ctl <id> resume` |
| tâche `waiting` : `attend le modele de …` | normal : attend le checkpoint final de la source | rien, ou `fallback` explicite |
| `lease_expired` à répétition | PC éteint, veille, coupure réseau | vérifier le PC ; la tâche reprend depuis le dernier checkpoint |
| `checkpoint_unconfirmed` | checkpoint déclaré mais absent ou incomplet côté coordinateur | souvent transitoire (envoi en cours) ; sinon vérifier quota / disque |
| `storage_full` / `disk_low` (507) | quota d'artefacts ou marge de disque atteints | `gc`, désépingler, augmenter le quota ; le worker garde ses fichiers et réessaie |
| classe **oom** | mémoire insuffisante | la RAM demandée est multipliée par 1,5 et la machine exclue pour cette tâche |
| classe **gpu** | erreur CUDA | machine exclue pour la tâche ; vérifier le pilote / la VRAM libre |
| classe **diverge** / **data** | NaN, checkpoint ou données invalides | décision scientifique : ne jamais relancer à l'identique |
| `version_revoked` après un canari | l'auto-test a échoué sur le vrai moteur | lire l'erreur du `selftest_<id>`, corriger, republier |
| `agent_update_failed` / retour arrière | nouvel agent invalide sur la machine | lire le rapport (page Machines → Mises à jour) ; republier un correctif |
| « aucune métrique depuis … » (page Entraînements) | tâche en cours sans heartbeat récent | vérifier la machine ; si elle est hors ligne, le bail expirera et la tâche reprendra ailleurs |
| `schema_migrated` | nouvelle version du coordinateur avec migration | rien ; l'instantané indiqué permet le retour arrière |

Acquitter une intervention traitée : `ofsi_dist.py ack <seq>` ou le bouton de la page Expériences.

---

## 11. Tests

```bash
nice -n 19 python3 -m unittest distributed.tests.test_units distributed.tests.test_coordinator03 distributed.tests.test_ckpt_profile distributed.tests.test_training_view
nice -n 19 python3 -m unittest distributed.tests.test_infra          # coordinateur HTTP + 3 workers réels, ~8 min sur une machine chargée
NODE_PATH=$(npm root -g) nice -n 19 python3 -m unittest distributed.tests.test_ui_browser distributed.tests.test_rcmd_copy_browser   # navigateur réel (Playwright)
```

Le moteur réel (`test_engine`) et `deploy/selfcheck.py` sont décrits dans `distributed/VALIDATION.md`.
