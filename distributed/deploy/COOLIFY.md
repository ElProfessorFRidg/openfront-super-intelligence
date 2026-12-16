# Coordinateur OpenFront SI sur le VPS Coolify — déploiement réel (2026-11-30)

Aucun secret dans ce document. Les jetons et la clé de signature sont stockés **uniquement dans Coolify** (variables de l'application
et variable partagée du projet) ; ils n'apparaissent ni dans le dépôt, ni dans les journaux, ni dans les conversations.

## 1. Ce qui a été créé (et rien d'autre)

| élément | valeur |
|---|---|
| projet Coolify (nouveau) | `OpenFront SI` (uuid `jih7cze80tjtjjpmweaikdss`), environnement `production` |
| réseau Docker dédié (nouveau) | destination `ofsi-isolated` (uuid `jexngkzybs6hpu3ht8dgmlwc`) |
| application (nouvelle) | `ofsi-coordinator` (uuid `j8w8ldsdm0wz0yx9bc2zi86m`), construite depuis `claude/keen-euler-5j6ch0`, `distributed/deploy/Dockerfile` |
| URL | **https://ofsi.57.128.183.60.sslip.io** (TLS Let's Encrypt via le proxy de Coolify, vérifié : certificat valide) |
| limites strictes | 512 Mo de RAM, **swap 0** (`memory_swap` = `memory`), 1 CPU, réservation 128 Mo |
| stockage | volume persistant `…-ofsi-coordinator-data` → `/data` (base SQLite, artefacts, instantanés quotidiens) |
| quota | artefacts **10 Go** (`OFSI_ARTIFACT_QUOTA_GB=10`), 256 Mo maximum par fichier, **marge de 15 Go de disque libre** jamais entamée (disque partagé du VPS) |
| santé | `GET /healthz` (vérification de Coolify), redémarrage automatique (`unless-stopped`) |
| tâches planifiées (désactivées, lancées à la demande) | `ofsi-selfcheck-isolated`, `ofsi-brief` |

**Non touchés** : tous les autres projets, applications et services (aucune modification, aucun redémarrage). L'application `vigo`, en mauvaise santé avant
l'intervention, n'a pas été touchée. État du VPS avant et après : RAM utilisée ≈ 4,3 Go sur 11,4 Go, disque ≈ 69 %, CPU ≈ 18 %.
Isolation réseau vérifiée depuis le conteneur : les noms internes de Coolify (`coolify`, `coolify-db`, `coolify-redis`) **ne sont pas résolubles**.

## 2. Secrets (où ils sont, comment les lire sans les révéler)

| variable | où | rôle |
|---|---|---|
| `OFSI_ADMIN_TOKEN` | variables de l'application | Claude, interface de supervision (administration) |
| `OFSI_READ_TOKEN` | variables de l'application | tableau de bord en lecture seule |
| `OFSI_SIGNING_PUBKEY` | variables de l'application | clé PUBLIQUE de vérification des versions (à mettre aussi dans `worker.json` → `public_key`) |
| `OFSI_SIGNING_KEY` | variable partagée du **projet** (non injectée dans le conteneur) | clé PRIVÉE de signature des versions |

- Vous : Coolify → projet *OpenFront SI* → *ofsi-coordinator* → *Environment Variables* (le jeton admin sert à se connecter à l'interface).
- Claude Cloud (le jeton Coolify est un « network secret » de l'environnement) :
  `export OFSI_COORD_TOKEN="$(python3 distributed/cli/coolify_secret.py OFSI_ADMIN_TOKEN)"` (capture sans affichage).
- **Compromis assumé** : la clé privée de signature est stockée dans Coolify (même serveur que le coordinateur) pour que les sessions Claude puissent publier
  des versions. Un attaquant qui contrôlerait Coolify pourrait donc signer du code. Pour l'éviter : générer une nouvelle paire hors ligne
  (`ofsi_dist.py keygen`), remplacer `OFSI_SIGNING_PUBKEY` et `public_key` des workers, supprimer `OFSI_SIGNING_KEY` de Coolify, puis publier vous-même.

## 3. Vérifications de bout en bout RÉELLEMENT exécutées sur le VPS

Toutes les tâches sont synthétiques (`sleep` et petits fichiers) : aucun calcul lourd n'a tourné sur le VPS. Les workers de test tournaient dans le conteneur
du coordinateur (même machine) ; aucun ordinateur externe n'était encore connecté.

| vérification | résultat |
|---|---|
| auto-test isolé dans le conteneur (coordinateur temporaire + 3 workers : parallélisme, déduplication, `kill -9` + reprise depuis checkpoint, redémarrage, refus d'un « champion » déclaré par un worker) | **6/6 OK** |
| production : santé, refus sans jeton (401), version signée **reconstruite dans le conteneur depuis le commit public et identique octet pour octet** au bundle signé hors du VPS | OK |
| production : 2 workers enrôlés, tâches en parallèle, `kill -9` d'un worker pendant une tâche → bail expiré → reprise **depuis le checkpoint** par l'autre worker → terminée | OK |
| production : redémarrage du coordinateur par Coolify **puis** redéploiement avec migration du schéma de la base, avec une tâche longue interrompue | état persistant, tâche reprise depuis son checkpoint et terminée, workers de test révoqués : OK |
| HTTPS public avec certificat valide ; `/api/v1/status` sans jeton → refus | OK |
| isolation réseau | OK (noms internes de Coolify introuvables) |

## 4. Brancher des machines

Jeton d'enrôlement permanent (n'expire pas, illimité, révocable) : bouton « + Ajouter un ordinateur » de l'interface → ou `python3 distributed/cli/ofsi_dist.py enroll-token --label "PC salon" --uses 1` (avec `OFSI_COORD_URL=https://ofsi.57.128.183.60.sslip.io`).

- **Windows CPU / Windows CUDA** : distribution portable OpenFront SI (ZIP CPU ou CUDA), puis paquet worker extrait dans le même dossier
  (`python -m distributed.worker.make_package --coordinator https://ofsi.57.128.183.60.sslip.io --public-key <OFSI_SIGNING_PUBKEY>`), puis `START_WORKER.bat`.
  Le GPU est détecté automatiquement (`nvidia-smi` + `torch.cuda`) ; les tâches `"gpu": "prefer"` vont en priorité aux machines CUDA.
- **Réseau d'organisation / proxy** : le worker détecte le proxy du système sous Windows (réglages Internet, PAC, WPAD) ; sinon `"proxy": "http://hote:port"` dans `worker.json`. Un proxy qui exige une authentification (407) n'est pas pris en charge : demander à l'administrateur d'autoriser le domaine. Premier PC réel branché ainsi le 2026-11-30.
- **Claude Cloud** : une session dans l'environnement « OpenFront SI » (réseau non restreint) peut être un worker : `./ofsi.sh setup`, puis
  `python3 -m distributed.worker.worker --config worker.json` avec `runtime_root` = racine du dépôt. Une session dans l'environnement par défaut
  (réseau restreint) ne peut **pas** joindre le coordinateur, sauf si vous ajoutez `ofsi.57.128.183.60.sslip.io` aux hôtes autorisés de cet environnement.
- Les machines peuvent arriver et partir à tout moment : bail de 120 s, reprise depuis le dernier checkpoint, `PAUSE_WORKER.bat` pour libérer un PC.

## 5. Opérations courantes

| besoin | comment |
|---|---|
| état depuis une session sans accès direct (seulement Coolify) | exécuter la tâche planifiée `ofsi-brief` ; lire sa sortie |
| publier une version | signer hors du VPS (`distributed/common/bundle.py`) puis `python /app/distributed/deploy/remote_ops.py release <commit> <created> <signature>` (tâche planifiée) ; en canari : auto-test sur le premier worker équipé du moteur, puis approbation automatique |
| soumettre une expérience | fichier JSON versionné dans le dépôt public, puis `remote_ops.py submit <commit> <chemin>` ; ou `ofsi_dist.py submit` avec accès direct |
| promouvoir un champion | `POST /api/v1/promote` : refusé sans évaluation appariée fiable (voir `distributed/coordinator/promotion.py`) |
| rollback du code des tâches | `ofsi_dist.py version-ctl <id> revoke` (les tâches repartent sur la version précédente) |
| rollback du coordinateur | Coolify → *Rollback* vers l'image précédente (`list_rollback_images`) ; les données du volume sont conservées |
| sauvegarde | instantané quotidien de la base dans `/data/snapshots` (7 conservés) ; les artefacts sont adressés par contenu |
| voir ce qui bloque (tâches non terminées + raisons + interventions) | tâche planifiée avec `python /app/distributed/deploy/remote_ops.py report` ; détail d'une tâche et de son erreur : `... show <id>` |
| après un correctif : re-pointer des tâches fixées sur une ancienne version | `... retarget <ancienne> <nouvelle|latest> [préfixe]` (jamais pendant l'exécution) puis `... task <id> resume` sur la tâche en échec ; une tâche « porte » (ex. `engine_gate`) suffit à valider avant de débloquer le reste |
| auto-vérification | exécuter la tâche `ofsi-selfcheck-isolated` (n'utilise pas les données de production) |

## 6. Versions publiées (au 2026-11-30)

| version | statut | contenu |
|---|---|---|
| `0afdf43ceddf` | approuvée | version des auto-vérifications (tâches synthétiques) |
| `84a445472996` | révoquée | ancien `ofsi/rl2/ckpt.py` (remplacement du checkpoint non protégé sous Windows) ; auto-test annulé |
| `08b14d70de50` | **canari** | code courant (PR #1 + profils, scripts `eval_big`/`val_common`/`coverage`, correctif Windows des checkpoints) : approuvée automatiquement après l'auto-test sur le vrai moteur par le premier worker équipé |
