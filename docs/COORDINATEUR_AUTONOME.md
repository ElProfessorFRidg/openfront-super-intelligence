# Coordinateur autonome (branche `feat/coord-autonome`)

Base : la production tourne `plan/worker-manager-v2` @ `e49f9a2b` (Coolify, application `ofsi-coordinator`, vérifié le 21/12/2026 : voir `docs/JOURNAL.md`). Cette branche en part.
Tout ce qui suit est en bibliothèque standard Python + SQLite, sans nouvelle dépendance.

## 1. Ce qui est automatique maintenant

| besoin | mécanisme | où |
|---|---|---|
| distribuer chaque tâche au mieux | claim par tirage (déjà là) : dès qu'un emplacement est libre sur une machine compatible, elle prend la meilleure tâche prête (priorité d'expérience, âge, débit mesuré, adéquation GPU/CPU `device_mode`) | `planner.claim` |
| ne plus bloquer une machine par un épinglage | **contraintes de placement** (§2) ; l'épinglage nominatif expire | `constraints.py`, `sched.py` |
| pilote actif par défaut | `DEFAULT_MODE = "auto"` ; `dry` et `off` restent disponibles ; pause globale, budget horaire (6/h) et annulation inchangés | `pilot.py` |
| file « jamais vide » | **campagnes continues** versionnées dans le dépôt (§3) | `ext_continuous.py`, `distributed/campaigns/` |
| télémétrie | instantané par expérience active toutes les 5 min, publié seul (§4) | `ext_telemetry.py` |
| widget en quasi temps réel | `GET /api/v1/public/widget` (§5) | `ext_telemetry.py`, `server.py` |

## 2. Contraintes de placement

Une tâche porte un `placement` (JSON). Sans contrainte nouvelle la forme reste `{"workers": [], "best": false}` (tâches anciennes inchangées, même empreinte).

| clé | effet |
|---|---|
| `group` (+ `same_machine`, `same_version`, vrais par défaut) | **paquet apparié** : tous les membres d'une même expérience et d'un même `group` tournent sur la MÊME machine et la MÊME version. Le premier bail lie le paquet. Jamais séparé pour remplir une machine. |
| `classes` | classes de machine autorisées (`gpu`, `cpu`, `windows`, `linux`, `mac` ou étiquette posée par l'administrateur dans `kv worker.tags`) |
| `allow` / `avoid` | liste blanche (consentement, sans expiration) / machines à éviter |
| `workers` (+ `pin_timeout_s`) | **épinglage nominatif**, explicite, qui **expire** : machines visées toutes perdues depuis 30 min (réglable, `POST /api/v1/pilot/control {"pin_timeout_s": …}`) → le pilote lève l'épinglage (décision `release_pin`, annulable) ; les autres contraintes restent |
| `steal_after_s` | opt-in : tâche épinglée prête depuis ce délai alors qu'une machine compatible est libre → épinglage levé (`steal_pin`) |
| `sticky` | une tâche commencée n'est jamais rejouée sur une autre machine |

Reprise (tracée dans `decisions` et dans les événements) :
- bail perdu → `sweep()` remet la tâche en file (inchangé) ; elle va à toute machine compatible, sauf paquet/sticky lié ;
- paquet dont la machine est perdue depuis ≥ T et **aucun membre commencé** → `release_group` (lien levé) ; **un membre commencé** → alerte `group_stranded`, rien n'est déplacé ni rejoué (décision humaine : reprendre la machine ou resoumettre le paquet entier, règle « machine perdue » du protocole) ;
- aucune machine en ligne ne respecte les contraintes depuis 10 min → alerte `placement_unsatisfiable` (jamais de contrainte cassée) ;
- machine libre alors que des tâches compatibles sont prêtes depuis 2 min → alerte `idle_compatible` avec la cause (ex. « RAM libre 4 Go < 6 Go demandés : garde mémoire du PC »).
Les alertes créent un événement d'attention (page Interventions).

**Protocoles pré-enregistrés (D1, D2, D2bis)** : restent exprimables à l'identique (`placement.workers` fonctionne comme avant tant que les machines visées sont en ligne ; l'empreinte des tâches sans contrainte nouvelle est inchangée). D2bis aurait dû s'écrire `{"group": "d2b_pNN"}` (même machine pour les 2 bras) et non `{"workers": [cloud]}`.

## 3. Campagnes continues (remplacent `ops/keepbusy`)

`distributed/campaigns/<id>.json` (schéma `ofsi-campagne-continue/1`) : recette (`{seed}` substitué), graines (`start`, `step`), `per_task`, `unit`, `cap`, `min_ready`/`max_ready`, `max_per_tick`, `allow`/`avoid`/`classes`, priorité de l'expérience.
- Prochaine graine et plafond déduits des tâches **déjà présentes** (adoption : la migration depuis keepbusy ne resoumet rien, aucun compteur à perdre).
- Plafond atteint → arrêt automatique + événement `campaign_cap_reached` (une fois) ; relever `cap` dans le fichier reprend seul.
- Soumission = action du pilote `campaign_topup` : suit mode / pause / annulation ; bornée par `max_per_tick` et le plafond (pas par le budget horaire).
- Chaque argument, sortie et script passe par le filtre du worker (`runners._safe`) AVANT soumission (un refus = rien n'est soumis), comme keepbusy.
- `GET /api/v1/x/continuous` (état), `POST /api/v1/x/continuous/<id>/enable|disable`.
- Équivalence vérifiée : `test_continuous.Equivalence` compare la ligne stockée à la tâche `dagger_it6_s749` réellement exécutée en production. `dagger_it6.json` est la recette it6 qui tournait (elle n'était pas versionnée).

**Plafond et relais avec `keepbusy` (décidé le 22/12 sur délégation d'Aubin).** Constat du 22/12 (production) : les 147 tâches `dagger_it6` avaient toutes le placement de keepbusy (`workers`), aucune celui de la campagne (`allow`) ; keepbusy avait continué bien au-delà de 300 000 décisions (1 490 000 engagées) : son plafond avait été relevé dans le conteneur de dev. Le plafond de `dagger_it6.json` est donc passé à **5 000 000 décisions** (mesure : ≈ 1 Go d'artefacts par million de décisions, 3,45 Go sur 10 Go de quota utilisés → ≈ 6,8 Go au plafond) avec un garde-fou `max_storage_pct` = 80 % du quota (et réserve du disque du VPS) : `campaign_storage_guard` suspend la campagne au lieu de remplir le serveur partagé, et elle reprend seule. Tant que keepbusy alimente la file, la campagne ne soumet rien ; **quand keepbusy s'arrête, elle prend le relais à la graine suivante** (test `test_handoff_when_the_external_tool_stops`). On peut donc arrêter keepbusy sans que les machines restent sans tâche.

**Supprimer le cron externe** (à faire par Aubin APRÈS déploiement et vérification) : créer `/home/user/ofsi-worker/keepbusy/STOP_KEEPBUSY`, retirer la tâche cron de `ops/keepbusy/keepbusy.sh`. Tant que les deux tournent, les graines sont partagées sans doublon (la campagne lit les tâches existantes) mais keepbusy peut soumettre en plus : ne pas laisser les deux.

## 4. Télémétrie publiée

Toutes les 5 min (`ext_telemetry.tick`) : `reports/<exp>/telemetrie.json` + `telemetrie.md` par expérience active, `reports/coordinateur/telemetrie.json` (global) et `reports/coordinateur/widget.json`. Fichiers REMPLACÉS à chaque instantané (historique = commits de la branche `ofsi-distributed-results`).
Contenu : tâches prêtes/en cours/réussies/échouées/annulées, avancement (décisions/parties/tâches), débit 1 h et 6 h, fin estimée UTC, machines actives (identifiant **pseudonyme** `m_xxxxxxxxxx`), interruptions `{since, until, cause}`, heure.

**Compteurs seulement.** Aucune issue de partie (win, survit, end…) n'est lue ni calculée. `privacy.Gate` bloque tout secret/chemin/adresse privée (`quarantine`) et, nouveau, toute clé ou valeur d'issue de partie (`outcome_scan`) : dans la télémétrie c'est absolu ; dans les résultats de tâches (`results/<exp>/…`) l'issue est **retenue** (statut `withheld`) tant que l'administrateur n'a pas libéré l'expérience (`POST /api/v1/x/telemetry/release-outcomes {"experiment": "...", "released": true}`).

**Publication GitHub — à configurer par le propriétaire (non fait ici)** : variables Coolify de l'application `ofsi-coordinator` : `OFSI_GITHUB_REMOTE=https://github.com/ElProfessorFRidg/openfront-super-intelligence.git`, `OFSI_GITHUB_BRANCH=ofsi-distributed-results` (défaut), `OFSI_GITHUB_TOKEN` = jeton fine-grained limité à CE dépôt, permission « Contents : lecture et écriture » (le déclenchement du workflow du widget — `repository_dispatch` — utilise la même permission). Sans elles, rien n'est publié (c'est l'état de la production : file `publish` en attente, 439 lignes le 21/12). Vérifier ensuite : `POST /api/v1/publish/flush` puis `GET /api/v1/x/telemetry` (statut `published` = ACK distant vérifié). `OFSI_PUBLISH_INTERVAL_S` (défaut 300) ne retarde pas la télémétrie : chaque instantané déclenche sa propre publication.

## 5. Widget

`GET /api/v1/public/widget` : sans jeton, lecture seule, cache 10 s (`Cache-Control: public, max-age=10, stale-while-revalidate=20`), limites par IP (mêmes que `/api/v1/public/live`), liste blanche de nombres vérifiée avant envoi (`ext_telemetry.widget_violations`) + détecteur d'issues. Activé par `OFSI_PUBLIC_WIDGET=1` ou `OFSI_PUBLIC_LIVE=1` (déjà posé en production). Aucun nom de machine.
Forme (extrait) : `{"at","t","state":"run|idle|done","now","run":{"name","done","total","rate","unit","per":"/h","eta","end"},"tasks":{…},"machines":{"online","busy","idle"},"experiments":[…],"interruptions_24h","autonomy":{"mode","paused"}}` — les champs `at/state/now/run` ont la forme de `widget/status.json`.

**Prérequis non livrable ici : le code du widget iPhone n'est pas dans le dépôt** (seuls `widget/build_status.py` et `widget/status.json`, sur `main`). Côté widget il faut : (1) lire d'abord `https://ofsi.57.128.183.60.sslip.io/api/v1/public/widget` (timeout court, 5 s) ; (2) si erreur / 404 / 429, lire `widget/status.json` comme avant ; (3) afficher « mis à jour il y a … » d'après `at` (pas l'heure du téléchargement) et traiter `state != "run"` comme « au repos » ; (4) accepter les champs inconnus. `widget/build_status.py` (PR séparée vers `main`) suit la même source et applique la règle des 2 h.

## 6. Déploiement et retour arrière (procédure écrite, testée sur une copie)

**Conditions préalables (toutes)** : tests verts ; aucune évaluation pré-enregistrée en cours (`GET /api/v1/status` → `experiments`) ; `/data` sauvegardé ET relu ; cette procédure testée. Le coordinateur n'est déployé que par ou avec l'accord du propriétaire (§9 du mode d'emploi).

0. **Relire les sauvegardes sans accès au volume** : tâche planifiée Coolify (désactivée, exécutée à la demande) `python /app/distributed/deploy/remote_ops.py snapshots` → pour chaque instantané de `/data/snapshots` : taille, âge, `PRAGMA integrity_check`, nombres de lignes ; `... remote_ops.py backup` crée `manual_<date>.sqlite3` (VACUUM INTO) et le relit aussitôt. (Coolify refuse les commandes `python -c` longues : d'où ces deux commandes.)
1. **Sauvegarde** : le coordinateur prend lui-même, à l'ouverture d'une base dont le schéma doit évoluer, un instantané cohérent `/data/snapshots/pre_migration_<date>.sqlite3` (`VACUUM INTO`, avant toute modification) et l'événement `schema_migrated`. Ce déploiement ajoute une colonne (`publish.mode`) : l'instantané sera donc pris. En plus, avant de redéployer : copie manuelle de `/data/coordinator.sqlite3` (Coolify → Stockage ou volume) et **relecture** (`sqlite3 copie "PRAGMA integrity_check; SELECT COUNT(*) FROM tasks;"`).
2. **Déployer** : Coolify, application `ofsi-coordinator`, branche suivie `plan/worker-manager-v2` (ou la branche de la PR une fois fusionnée) → *Redeploy*. Vérifier `/healthz`, `GET /api/v1/status`, `GET /api/v1/pilot` (`config.mode` = `auto`), `GET /api/v1/public/widget`.
3. **Retour arrière (a)** : Coolify → *Rollback* vers l'image précédente. L'ancien code rouvre la base migrée telle quelle (colonne et tables ajoutées ignorées) : testé par `distributed/tests/test_rollback_copy.py` avec le vrai code de production `e49f9a2b`.
4. **Retour arrière (b)** : arrêter l'application, remplacer `/data/coordinator.sqlite3` par l'instantané `pre_migration_*` (ou le dernier `coordinator_<date>.sqlite3`), supprimer `-wal` et `-shm`, relancer l'ancienne image. Testé de même (l'ancien code retrouve exactement l'état d'avant).
5. **Limite du retour arrière** : l'ancien code ne connaît pas les contraintes `group` / `classes` / `allow` / `avoid` / `sticky` : après retour, les paquets apparies ne sont plus protégés. Ne pas soumettre de paquets appariés tant que la nouvelle version n'est pas stable ; sinon resoumettre en `workers` et surveiller.
6. Après déploiement : instantané visible sur GitHub en < 10 min (si `OFSI_GITHUB_*` posées), `GET /api/v1/x/telemetry` (`status: published`), aucune machine en ligne inactive avec des tâches compatibles prêtes (`GET /api/v1/pilot` → propositions `idle_compatible` expliquées).

**État réel au 21/12/2026 18:03 UTC** : la production suit la branche **`feat/coord-autonome`** (réglage Coolify changé depuis `plan/worker-manager-v2`) et exécute le commit `735cc865` (deux déploiements : `8ca773a0` à 17:39 puis `735cc865` à 18:02). Après la fusion de la PR n°14 dans `plan/worker-manager-v2`, remettre la branche suivie sur `plan/worker-manager-v2` (Coolify → application → Git → branche) et redéployer. Retour arrière d'urgence : Coolify → Rollback vers l'image `e49f9a2b` (toujours conservée), puis remettre la branche suivie. Incident du premier déploiement : l'URL publique a répondu 502 pendant 5,5 min alors que le conteneur était sain en interne ; un `restart` Coolify l'a réglé ; si cela se reproduit, ne pas attendre : redémarrer tout de suite (les baux durent 2 min).

## 7. Ce qui reste manuel, et pourquoi

| à faire | pourquoi pas automatique |
|---|---|
| créer le jeton GitHub fine-grained (Contents RW sur ce dépôt) et poser `OFSI_GITHUB_REMOTE` / `OFSI_GITHUB_TOKEN` dans Coolify | **GitHub ne permet pas de créer un jeton par l'API** (création dans le navigateur, avec votre compte) ; le proxy de la session refuse aussi les clés de déploiement et les secrets Actions ; la variable `GITHUB_TOKEN` de la session n'est qu'un faux jeton de 14 caractères géré par ce proxy, inutilisable sur le VPS. Sans jeton réel, la télémétrie n'est pas publiée sur GitHub (l'endpoint widget fonctionne quand même, et le coordinateur le dit : événement `publish_unconfigured`). Ne poser `OFSI_GITHUB_REMOTE` QU'AVEC le jeton |
| déployer sur Coolify | décision du propriétaire ; conditions du §6 |
| arrêter le cron `keepbusy` après vérification de la campagne `dagger_it6` | à faire sur le conteneur de dev |
| modifier le widget iPhone (lire l'endpoint d'abord) | son code n'est pas dans le dépôt |
| libérer les issues d'une expérience (`release-outcomes`) quand son verdict est publié | décision scientifique du propriétaire (aveugle par défaut) |
| paquet apparié bloqué (`group_stranded`), tâche sans machine compatible (`placement_unsatisfiable`) | on ne casse jamais une contrainte pour remplir une machine : décision humaine |
