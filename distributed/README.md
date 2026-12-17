# Calcul distribué OpenFront SI — coordinateur VPS, workers, supervision par Claude

Ce dossier ajoute au projet un système de calcul distribué **sans rien remplacer** : `ofsi/`, `adapter/`, `runs/`, le tableau de bord et les
expériences en cours de la PR #1 continuent de fonctionner à l'identique. Le système **réutilise** les scripts existants (`ofsi/rl2/ppo2.py`,
`ofsi/rl2/eval2.py`, les scripts de collecte, etc.) : il les fait tourner sur d'autres machines, il ne les réécrit pas.

> **Déployé en production le 2026-11-30** sur le VPS Coolify : https://ofsi.57.128.183.60.sslip.io (projet isolé, limites strictes, quota 10 Go).
> Opérations, vérifications réelles et procédures : [`deploy/COOLIFY.md`](deploy/COOLIFY.md).
>
> **État honnête (2026-11-29).** Tout ce qui est décrit ici est implémenté et **testé sur une seule machine** : plusieurs workers sous forme de processus
> séparés, un coordinateur HTTP réel, des parties réelles sur le moteur officiel, Docker et le TLS. **Aucune validation sur plusieurs ordinateurs réels n'a été faite**,
> faute de VPS et d'ordinateurs connectés depuis cette session. La section 11 détaille ce qui a été mesuré, ce qui a été simulé et ce qui reste à valider.

---

### Piloter les tâches depuis le coordinateur

Ouvrez **File de tâches → Créer une tâche** avec le jeton d’administration. Choisissez un scénario, renseignez l’objectif, les paramètres et le mode de calcul, puis examinez les PC proposés. La vue indique le motif d’incompatibilité, l’état du worker et l’origine de la durée indicative. Le mode provisoire **Créer en pause** conserve la tâche pour une validation ultérieure.

- **Meilleur PC libre compatible** applique le classement de l’ordonnanceur aux machines disponibles. Une sélection explicite de PC limite l’attribution à ce groupe. Une machine occupée, en pause ou hors ligne doit se libérer ou se reconnecter avant de pouvoir prendre la tâche.
- **Déplacer** demande l’interruption propre de la tâche en cours. Le coordinateur libère son bail et la remet en file pour les PC sélectionnés. Si la tâche remet un checkpoint, la prochaine exécution le réutilise. **Relancer une copie** crée une nouvelle tâche à partir des paramètres de la tâche terminée.
- **Arrêter le worker** touche le processus distribué du PC sélectionné. Relancez le worker sur ce PC pour qu’il reprenne des tâches. **Mettre le PC en pause** laisse le worker connecté pour pouvoir le reprendre depuis la console.

## 1. Conclusion : est-ce faisable, et à quoi faire attention ?

**Oui, c'est faisable, avec un VPS modeste.** Le coordinateur est en bibliothèque standard Python avec SQLite. Mesuré dans Docker : **22 Mio de RAM** au repos,
une image de 177 Mo (sans git) et ~0 % de CPU. Le VPS ne fait **aucun calcul** : il coordonne et stocke des petits fichiers.

| Capacité demandée | État | Remarque |
|---|---|---|
| VPS coordinateur permanent (tâches, dépendances, événements, état des machines) | **fait, testé** | SQLite WAL et transactions atomiques ; reprise exacte après redémarrage (testé) |
| Workers autonomes (connexion, matériel, version, meilleure tâche, exécution, checkpoints, résultats, tâche suivante) | **fait, testé** (Linux) | Windows : code prévu (jonctions, liens physiques, `.bat`), **non exécuté sur un vrai Windows** |
| Rejoindre et quitter à tout moment, depuis n'importe quel réseau | **fait** | Le worker **appelle** le VPS en HTTPS sortant (aucun port à ouvrir chez vous, NAT OK) |
| Graphe dynamique des dépendances ; « PPO X attend le modèle B » | **fait, testé** | `init_from` + attente ; les autres machines prennent des tâches indépendantes pendant ce temps (testé) |
| Événements persistants, baux, heartbeats, idempotence | **fait, testé** | `kill -9` d'un worker, redémarrage du VPS, résultat tardif, double envoi : tous testés |
| Règles « les résultats modifient les priorités et les tâches suivantes » | **fait, testé** | Règles déclaratives (aucun code exécuté) + stagnation et régression détectées en direct |
| Versionnage code / moteur / modèle / obs / actions / récompenses / protocole | **fait, testé** | Empreintes calculées depuis le contenu des fichiers ; incompatibilité = refus, jamais de mélange silencieux |
| Déploiement progressif (canari), rollback, coexistence de versions | **fait, testé** | Auto-test sur le **vrai moteur** avant approbation ; révocation = retour automatique à la version précédente |
| Publication GitHub sécurisée, sans conflit | **fait, testé contre un dépôt git local** | **Pas encore testé contre GitHub** (il faut votre jeton, cf. §9) |
| Supervision par Claude Cloud | **fait** (CLI `ofsi_dist.py brief`) | Il faut autoriser le domaine du VPS dans l'environnement cloud (§6) |
| Dashboard de supervision distribuée + contrôles | **fait** | Interface du coordinateur + panneau dans `ofsi/dashboard.py` |
| Plusieurs PPO indépendants, évaluations distribuées, collecte, balayages, modèles spécialisés | **fait** | Ce sont des tâches indépendantes : c'est le cas qui rapporte le plus (§2) |
| **Un seul PPO alimenté par plusieurs machines** (acteurs distants) | **NON implémenté** | Justifié par les mesures en §2 ; conception prévue en §12 |
| Fusion de poids entraînés séparément | **interdit par conception** | Le système ne fusionne jamais de poids ; il compare par évaluation appariée |

### Points d'attention (importants)

1. **Il faut un nom de domaine** pointant vers le VPS. Le TLS Let's Encrypt automatique (Caddy) en a besoin, et l'environnement Claude Cloud
   n'accepte que des **noms d'hôte exacts**, pas une adresse IP. Un sous-domaine gratuit (DuckDNS, etc.) suffit.
2. **Stockage du VPS** : ce sont les checkpoints qui pèsent. Un `ckpt_latest.pt` fait **17 Mo** (poids et état de l'optimiseur), un bundle de code **250 Kio**,
   les métriques sont négligeables. Avec le quota par défaut de **5 Go** (`OFSI_ARTIFACT_QUOTA_GB`), on garde environ 290 checkpoints.
   Le ramasse-miettes supprime d'abord les artefacts non épinglés et non référencés. Les champions sont épinglés automatiquement, et le dernier checkpoint
   de chaque tâche en cours ou réussie est protégé. Si le quota est plein, l'envoi est refusé avec un code 507 et un événement « intervention requise » :
   le worker garde son fichier et réessaie, rien n'est perdu.
3. **Stockage des ordinateurs** : chaque worker a besoin du runtime OpenFront, déjà présent dans la distribution portable : moteur ~1,5–2 Go, Node ~0,2 Go,
   PyTorch CPU ~0,7 Go ou CUDA ~3–5 Go (mesuré ici : 5,3 Go pour torch CUDA PyPI). Il faut aussi ~0,3 Mo par version de code (3 versions gardées par défaut)
   et un cache d'artefacts limité par `cache_gb` (10 Go par défaut). L'instance du moteur par version est faite de **liens physiques** et ne coûte pas d'espace.
4. **Le dépôt GitHub pèse déjà 280 Mo** à cause des checkpoints commités. La publication automatique écrit donc sur une **branche orpheline dédiée**
   (`ofsi-distributed-results`), qui ne contient que des JSON de résultats, avec les **empreintes** des checkpoints et non les checkpoints eux-mêmes.
5. **Le gain réel dépend du nombre de cœurs, pas du GPU** (mesuré dans `docs/PORTABILITY.md` §6) : la simulation par le moteur officiel représente 56–94 %
   du temps. Une machine à 16 cœurs apporte environ ×3–4 de parties par heure par rapport au cloud. Le GPU accélère l'entraînement (×3,9) et les gros réseaux.
6. **Règle d'appariement du projet** (fp32 CPU et bf16 GPU divergent sur ~0,5 % des décisions) : chaque fragment d'évaluation appariée joue **les deux agents
   sur les mêmes parties et sur la même machine**, en CPU par défaut. Des fragments répartis sur plusieurs machines restent agrégeables, car l'appariement
   se fait partie par partie (§7).

## 2. Ce qui rapporte vraiment : la puissance statistique

D'après le journal du projet, le vrai goulot scientifique est le **nombre de parties évaluées**. Il faut ≈ 330 parties appariées pour détecter +10 points
et ≈ 1 300 pour +5 points ; 96 parties n'ont que 29 % de puissance pour +10 points. Toutes les conclusions « non significatif » de la session sont
compatibles avec de petits gains réels. Les évaluations appariées sont **parfaitement parallélisables** : c'est le premier usage du système (`examples/paired_eval_shards.json`).
Viennent ensuite les entraînements indépendants (balayages, réplications avec graines différentes, modèles spécialisés) et la collecte de données.

**Pourquoi pas un PPO unique alimenté par plusieurs PC (pour l'instant).** PPO exige des trajectoires fraîches : une politique en retard d'au plus une mise à jour.
Une mise à jour dure ~20 s ici. Il faudrait diffuser les poids (5,6 Mo en fp32) à chaque acteur toutes les 20 s, et remonter les trajectoires
(observations v2/v3, plusieurs Mo par lot) à travers des connexions domestiques. Cela suppose aussi de modifier profondément `ppo2.py`, qui évolue
en parallèle dans la PR #1. Le gain attendu est plus faible que celui de K entraînements ou K fragments d'évaluation indépendants, qui ont le même débit
total sans aucune contrainte de fraîcheur. Ce n'est donc pas implémenté ; la conception est décrite en §12, pour le jour où un entraînement unique deviendrait le goulot mesuré.

## 3. Architecture

```
            Claude Cloud (recherche, decisions)            Vous (navigateur)
                  │ HTTPS : CLI ofsi_dist.py                     │ HTTPS : interface de supervision
                  ▼                                              ▼
   ┌────────────────────────── VPS (Docker Compose / Coolify) ───────────────────────────┐
   │ Caddy (TLS Let's Encrypt) ──► coordinateur (Python stdlib, SQLite WAL)               │
   │   taches + graphe de dependances · baux/heartbeats · journal d'evenements persistant │
   │   artefacts adresses par contenu (SHA-256, quota + ramasse-miettes) · versions       │
   │   signees · regles pilotees par les resultats · publieur GitHub (branche dediee)     │
   └──────────────────────────────────────────────────────────────────────────────────────┘
        ▲ HTTPS sortant uniquement (NAT OK)        ▲                         │ git push (ajouts seulement)
        │                                          │                         ▼
   PC Windows (portable)                     PC Linux                 GitHub : branche ofsi-distributed-results
   START_WORKER.bat                          start_worker.sh          (Claude integre les resultats utiles a la PR #1)
   versions/<commit>/ (bundle signe)  +  engines/<empreinte>/ (moteur epingle en liens physiques)  +  cache/<sha256>
```

### Choix techniques (étudiés, pas imposés)

| Option | Verdict pour ce projet |
|---|---|
| **Ray** | Le nœud principal demande des Go de RAM et un réseau plat entre nœuds ; inadapté à des PC domestiques derrière NAT qui vont et viennent. |
| **Celery + Redis/RabbitMQ** | File de messages sans graphe de dépendances scientifique, sans baux avec checkpoints, ni attribution selon le matériel ; deux services de plus sur le VPS. |
| **Temporal / Prefect / Dagster** | Excellents orchestrateurs, mais un serveur lourd (Postgres, 1–2 Go de RAM) ; workflows statiques plutôt qu'un planificateur qui réévalue les priorités. |
| **BOINC** (calcul bénévole) | Le bon modèle (tirage HTTPS sortant, redondance, signatures), mais lourd à déployer et pensé pour des applications figées. |
| **HTCondor / Nomad / Kubernetes** | Grappes administrées ; trop de complexité pour 1 VPS + quelques PC. |
| **Retenu : coordinateur sur mesure, stdlib + SQLite** | Le modèle de BOINC (le worker tire les tâches en HTTPS, ce qui traverse le NAT), les baux et heartbeats de SQS/Kubernetes, un journal d'événements persistant, des artefacts adressés par contenu comme dans git, des signatures de code façon TUF/Sigstore réduites à Ed25519. ~2 000 lignes, aucune dépendance, 22 Mio de RAM. |

## 4. Déployer le coordinateur sur le VPS

**Prérequis** : Docker et Docker Compose, ports 80/443 ouverts, un **nom de domaine** pointant vers l'IP du VPS. Prévoir ≥ 512 Mo de RAM et
≥ 1 Go de disque, plus le quota d'artefacts choisi.

```bash
# 1. Sur VOTRE machine (pas sur le VPS) : cle de signature des versions. Gardez le fichier prive hors du depot (gestionnaire de mots de passe, etc.)
python3 distributed/cli/ofsi_dist.py keygen ~/.ofsi_signing_key        # affiche la cle PUBLIQUE

# 2. Sur le VPS
git clone https://github.com/ElProfessorFRidg/openfront-super-intelligence.git && cd openfront-super-intelligence   # (ou copier seulement distributed/)
cd distributed/deploy && cp .env.example .env
python3 -c "import secrets;print(secrets.token_urlsafe(32))"           # -> OFSI_ADMIN_TOKEN dans .env
#    editer .env : OFSI_DOMAIN, OFSI_ADMIN_TOKEN, OFSI_SIGNING_PUBKEY (cle publique), OFSI_ARTIFACT_QUOTA_GB (taille du disque !)
docker compose --profile tls up -d --build
curl https://VOTRE-DOMAINE/healthz                                       # {"ok": true, ...}
```

- **Coolify** : créer une ressource « Docker Compose » à partir de `distributed/deploy/docker-compose.yml`, **sans** le profil `tls` (Coolify gère le TLS),
  déclarer le domaine sur le service `coordinator`, port 8787, et renseigner les variables de `.env.example`.
- **Sauvegarde** : le volume Docker `ofsi-data` contient tout (`coordinator.sqlite3`, `artifacts/`, `bundles/`). Une copie de ce volume suffit.
- **Interface** : `https://VOTRE-DOMAINE/`, puis saisir le jeton admin (ou `OFSI_READ_TOKEN` pour une lecture seule).
- **Pare-feu** : seuls 80 et 443 doivent être ouverts. Le port 8787 n'est pas publié (`expose` seulement).

## 5. Publier une version du code (Claude ou vous)

```bash
export OFSI_COORD_URL=https://VOTRE-DOMAINE OFSI_COORD_TOKEN=<jeton admin>
python3 distributed/cli/ofsi_dist.py release --key ~/.ofsi_signing_key --commit HEAD      # canari : auto-test sur le vrai moteur, puis approuvee
python3 distributed/cli/ofsi_dist.py version-ctl <id> revoke                              # rollback : les taches repartent sur la version precedente
python3 distributed/cli/ofsi_dist.py version-ctl <id> equiv '{"model":["<ancienne empreinte>"]}'   # migration VALIDEE (sinon : incompatible)
```

- Le bundle est un `git archive` **du commit** (code uniquement : ~250 Kio). Il ne contient jamais de modification non commitée (vérifié).
- Le worker vérifie la **signature Ed25519** du manifeste avec la clé publique de sa config, puis le **SHA-256** du bundle. Un VPS compromis ne peut donc
  faire exécuter aucun code non signé (testé : clé différente → refus, rien n'est extrait).
- Les **cœurs de compatibilité** (`engine`, `adapter`, `actions`, `obs`, `model`, `reward`, `training`, `eval`, `deps`) sont des empreintes du contenu.
  Une tâche déclare ce dont elle a besoin (`compat_need` : `checkpoint`, `resume` ou `eval_compare`). Un checkpoint produit par une version n'est repris
  que par une version compatible (testé : un modèle modifié n'est jamais chargé avec un ancien checkpoint).
- **Jamais de `git pull`** : chaque version est extraite dans `versions/<commit>/`, plusieurs versions coexistent, et une tâche en cours garde sa version.

## 6. Connecter Claude Cloud

Ce que Claude doit pouvoir faire : interroger le VPS (`brief`, `tasks`, `events --attention`, `metrics`), soumettre des expériences, changer les priorités,
publier des versions.

1. **Réseau** : l'environnement Claude Cloud filtre les connexions sortantes. Il faut ajouter **le nom d'hôte exact** du VPS (ex. `ofsi.exemple.fr`) aux hôtes
   autorisés de l'environnement. Dans une session, Claude peut le proposer lui-même (`update_environment`) : vous n'avez qu'à approuver.
2. **Jeton** : ne le collez pas dans le chat. Claude demande un « network secret » (formulaire sécurisé). Le proxy l'injecte alors dans l'en-tête
   `Authorization: Bearer ...` de chaque requête vers ce domaine. Dans la session, `OFSI_COORD_TOKEN=injected` suffit.
3. **Clé de signature** : pour que Claude publie lui-même des versions, il lui faut la clé privée. Le plus sûr est de **la garder chez vous** et de publier
   vous-même (`release`). Sinon, une seconde clé dédiée, que vous pourrez révoquer en changeant `public_key` sur les workers.
4. **Routine de supervision** : à chaque session, Claude lance `python3 distributed/cli/ofsi_dist.py brief`, qui affiche les machines (et pourquoi
   elles sont inactives), les blocages, les interventions requises et les derniers résultats, puis il agit. Les événements « intervention requise » restent
   en attente jusqu'à acquittement (`ack`) : rien n'est perdu entre deux sessions. Le VPS continue les tâches déjà autorisées quand Claude est absent.
   Option : une **tâche planifiée** Claude (par ex. toutes les 6 h) qui ouvre une session pour relire `brief` et décider. Elle n'est **pas** créée sans votre accord.

## 7. Ajouter un ordinateur

**Jeton d'enrôlement** : dans l'interface, bouton **« + Ajouter un ordinateur »** (ou `ofsi_dist.py enroll-token --label "mes PC"`). Il **n'expire pas** et peut servir pour
**autant de machines que vous voulez** (options `--ttl-h` et `--uses` pour le limiter). Il se **réaffiche, se copie, se révoque et se réautorise** depuis la section
« Jetons d'enrôlement » ; « + machines » révoque aussi les ordinateurs qui s'en sont servi (leurs tâches repartent ailleurs). Chaque machine reçoit ensuite **son propre
jeton**, révocable seul (bouton « révoquer » de la machine) et réautorisable depuis « Machines révoquées ». Un worker révoqué **ne s'arrête pas** : il abandonne sa tâche
et reprend tout seul dès qu'il est réautorisé. **Risque assumé** : un jeton permanent qui fuite permet d'enrôler des machines (elles n'exécutent que du code signé, mais pourraient
fournir de faux résultats) : révoquez-le au moindre doute ; la promotion d'un champion exige de toute façon une évaluation appariée fiable.

**Windows (portable)**
1. Extraire la distribution portable OpenFront SI (ZIP CPU ou CUDA, workflow `windows-portable.yml`).
2. Extraire **dans le même dossier** le paquet worker (`python -m distributed.worker.make_package --coordinator https://VOTRE-DOMAINE --public-key <clé publique>`,
   qui produit `ofsi-worker.zip`, 29 Kio).
3. Double-cliquer `START_WORKER.bat` ; au premier lancement, coller l'adresse et le jeton `enr_...`. Le worker redémarre tout seul après une erreur.
   `PAUSE_WORKER.bat`, `RESUME_WORKER.bat`, `STOP_WORKER.bat`. **`INSTALL_AUTOSTART.bat`** : démarrage automatique **au démarrage de Windows pour tous les utilisateurs** (tâche planifiée nommée `OpenFrontSI-Worker` sous le compte SYSTEM, sans limite de durée ; droits administrateur demandés, sinon lanceur dans le dossier Démarrage pour votre compte seulement). Dans les deux cas, lancé via `pythonw.exe` (sans console) : aucune fenêtre ne s'affiche, mais la tâche/le lanceur reste honnêtement nommé et visible dans le Planificateur de tâches ou le dossier Démarrage, pour quiconque regarde. `UNINSTALL_AUTOSTART.bat` l'annule. Un seul worker tourne par dossier.

   **Deux modes, deux comportements.** *Lancement manuel* (`START_WORKER.bat`) : une fenêtre avec le journal en direct. *Démarrage avec Windows* : rien de visible, tout se
   pilote à la demande :

   | besoin | comment |
   |---|---|
   | voir le journal du worker caché, en direct | `LOGS_WORKER.bat` (fermer la fenêtre : le worker continue) |
   | savoir s'il tourne, depuis quand, démarrage automatique installé ? | `STATUS_WORKER.bat` |
   | l'arrêter proprement (tâche sauvegardée puis reprise sur un autre PC) | `STOP_WORKER.bat`, ou bouton **« arrêter »** de la machine dans l'interface ; arrêt forcé proposé si la tâche met trop de temps |
   | le mettre en pause sans l'arrêter | `PAUSE_WORKER.bat` / `RESUME_WORKER.bat` ou bouton « pause » |
   | l'empêcher de redémarrer avec Windows | `UNINSTALL_AUTOSTART.bat` (un simple arrêt le laisse repartir au prochain démarrage), ou bouton **« Désactiver le démarrage auto »** de l'interface |

   **Pilotage depuis l'interface (agent ≥ 1.5)** — chaque carte de machine affiche l'état du démarrage automatique (activé tous utilisateurs / ce compte / désactivé / erreur) et propose :
   *Mettre en pause / Reprendre* (le worker reste vivant et joignable : réversible à distance, c'est le bon « interrupteur »), *Redémarrer le worker* (arrêt propre puis relance par le lanceur après ~30 s),
   *Arrêter le worker*, *Activer / Désactiver le démarrage auto*, *Annuler la demande*, *Limites*, *Révoquer / Réautoriser*. API : `POST /api/v1/workers/<id>/control`
   `{"action": "pause|resume|restart|stop|autostart_on|autostart_off|autostart_cancel|revoke|allow|limits|canary|rename"}` (`rename` : `value` = nouveau nom affiché, 60 caractères max ; l'identifiant et le jeton ne changent pas).
   **Canal de contrôle instantané (agent ≥ 3.3)** — le worker garde en permanence une requête `POST /api/v1/worker/wait` ouverte (long-polling ≤ 25 s, thread à part,
   même jeton et même proxy que le reste) : console à distance, activation de la console, pause/arrêt/redémarrage et ordres sur sa tâche (annulation, suspension) arrivent en ~0,1 s
   au lieu de 15–45 s ; la sortie d'une commande longue remonte en continu (`POST /api/v1/worker/rcmd/progress`). Repli automatique : coordinateur ancien (404), proxy qui coupe,
   ou `OFSI_INSTANT_CONTROL=0` côté serveur → heartbeat habituel. Une attente par PC, `OFSI_WAIT_MAX` (200) au total. Désactivable sur un PC : `"instant_control": false` dans worker.json.
   Windows : le worker retire aussi le bridage d'énergie EcoQoS de lui-même et des processus de ses tâches (`"disable_ecoqos": false` pour le garder).
   Tableau de bord unique (`coordinator/web/`, l'ancienne console `console.js`/`ui.html` est retirée) : menu « ⋯ » de chaque machine (pause, redémarrage, arrêt, démarrage auto, limites, **renommer**, **mode canari**, révocation) ;
   Administration → **Interventions** (liste des alertes avec acquittement unitaire ou global), **Expériences** (pause, **priorité**, **annulation**) ; tiroir d'une tâche → **Version du code…** (re-pointer une tâche non en cours après un correctif, ou « dernière approuvée »).
   Le démarrage automatique est un **état voulu durable** : le coordinateur le redemande à chaque appel du worker tant que l'état rapporté diffère (PC hors ligne = appliqué à sa reconnexion) ;
   le worker l'applique via `autostart.ps1` (`-NoStart` / `-Remove -KeepRunning`, il ne se tue pas lui-même), relit l'état et le rapporte ; un échec (typiquement : droits administrateur
   absents pour la tâche SYSTEM) annule la demande et lève une alerte dans l'interface. **Limite assumée** : un worker *arrêté* (processus terminé) ne peut pas être relancé à distance — rien n'écoute
   sur le PC ; il repart au prochain démarrage de Windows (si l'autostart est actif) ou à la main. Pour « éteindre » un PC en gardant la main depuis l'interface, utiliser la **pause**.

   **Dossier d'installation** : Windows limite les chemins à 260 caractères et le moteur contient des fichiers très profonds. Extraire la distribution **près de la racine** (ex. `C:\\OFSI`) et non dans `Téléchargements\\...` évite
   tout risque ; le worker raccourcit déjà son propre dossier (`worker-data\\e\\<10 hex>`) et utilise les chemins étendus, et dit explicitement quoi faire si ça échoue quand même.
   **Mise à jour de l'agent (automatique)** : l'agent (`worker.py`, `runners.py`, `common/`…) se met à jour **depuis une version du code signée et approuvée**,
   exactement comme le code des tâches (signature Ed25519 + SHA-256 vérifiées par le worker). Le coordinateur lit l'`AGENT_VERSION` contenu dans chaque bundle approuvé ;
   une machine plus ancienne est mise à jour : agent ≥ 1.7 → commande `agent_update` (seulement sans tâche en cours), le worker prépare le nouvel agent, **le valide
   (import)**, sauvegarde les fichiers remplacés (`worker-data/agent_backup/`), les remplace, redémarre et confirme ; agents plus anciens (1.4 à 1.6) → **tâche `script`**
   réservée à la machine (`distributed/worker/self_update.py`, liste blanche), après laquelle la machine est mise en pause, redémarrée par son lanceur puis reprise
   automatiquement. **Retour arrière automatique** : si le nouvel agent échoue 3 fois au démarrage avant d'avoir joint le coordinateur, l'ancien est restauré.
   Jamais pendant un calcul ; au plus 3 essais par version et par machine, 20 min entre deux ; les lanceurs en cours (`START_WORKER*.bat`) ne sont jamais réécrits ;
   une installation par les EXE n'est pas touchée (elle a OFSI-Updater). Interface : page **Machines** → carte « Mises à jour du worker » (réglage automatique,
   état par machine, « Mettre à jour maintenant ») et menu « ⋯ » d'un PC. API : `GET /api/v1/x/agent`, `POST /api/v1/x/agent/settings {"auto": bool}`,
   `POST /api/v1/x/agent/update {"worker": id}` ; côté worker `POST /api/v1/worker/agent/report`. Condition : un worker lancé hors de son lanceur
   (`START_WORKER.bat`, démarrage automatique, service) ne se relance pas tout seul après la mise à jour ; il est repris au bout de 10 min avec une intervention.

   **Aucune fenêtre qui clignote** : un processus sans console (`pythonw.exe`) qui lance un programme console ouvre une fenêtre pour chacun. Tout lancement du worker
   (`nvidia-smi`, sonde Python, proxy, processus des tâches, arrêt forcé) passe donc par `hidden_kwargs()` (`CREATE_NO_WINDOW` + `SW_HIDE`) ; un test contrôle le code source
   pour qu'aucun lancement ne puisse l'oublier. **Journal** : `worker-data\worker.log` dans les deux modes (console + fichier, rotation à 5 Mo) avec le mode de lancement,
   **chaque commande lancée** (programme, arguments, profil), la progression toutes les 30 s et les erreurs fatales ; une ligne par tâche dans `worker-data\logs\<tâche>.log`.

   Un arrêt demandé (fichier, bouton ou Ctrl+C) crée `worker-data\STOPPED` : le lanceur ne relance donc pas le worker. Les marqueurs `STOP`/`STOPPED` d'un arrêt précédent sont ignorés au démarrage.

**Linux** : `git clone` puis `./ofsi.sh setup` (runtime), extraire le paquet à la racine, puis `./start_worker.sh`.

**Limiter son ordinateur** : `worker-data/limits.json` (pris en compte sans redémarrer), par exemple
`{"max_cores": 4, "use_gpu": false, "active_hours": "22-8", "min_free_ram_gb": 3, "max_task_hours": 6}`. Sous `min_free_ram_gb` de RAM libre, la tâche
est suspendue proprement et votre PC reste utilisable. En **pause**, la tâche sauvegarde son checkpoint et **continue sur une autre machine** (testé).

## 8. Soumettre des expériences (Claude)

Format : `examples/*.json`. Les champs clés d'une tâche sont :

| champ | rôle |
|---|---|
| `kind` | `ppo_train`, `eval`, `paired_eval`, `script` (liste blanche signée `allowed_scripts.json`), `selftest`, `synthetic` (tests) |
| `params` | arguments **en liste blanche** vers les scripts du projet ; aucun chemin absolu ni `..` |
| `deps` | dépendances dures (une dépendance en échec **bloque** la tâche et demande une intervention) |
| `init_from` | `{"task": B}` : **attend** le checkpoint final de B ; `{"sha": ...}` : checkpoint donné ; `fallback` + `max_wait_s` : repli explicite seulement |
| `params.agent*` | `"teacher"`, `"random"`, `{"sha": ...}` ou `{"from_task": B}` (dépendance ajoutée automatiquement) |
| `req` | `cores`, `ram_gb`, `gpu` (`true` = requis, `"prefer"` = ×3 sur GPU ; remplacé par `device_mode` s'il est donné, contradiction = refus 400), `vram_gb`, `disk_gb`, `os` |
| `priority`, `value`, `est_cost` + `unit` | score d'attribution = 2^(priorité/10) × valeur / durée estimée **sur cette machine** (débit mesuré par machine) |
| `watch` | `{"metric", "patience", "min_delta", "on_stagnation": attention / suspend / cancel, "regression_drop"}` |
| `obsolete_if` | tâches dont l'exécution rend celle-ci probablement obsolète (pénalité ×0,2 tant qu'elles tournent) |
| `held` | créée en attente ; activée par une règle (`enable`) ou par Claude |
| `env` | profils du projet **en liste blanche** : `OFSI_OBS` (v2/v3), `OFSI_REWARD` (linear/log), `OFSI_N_PLAYERS`, `OFSI_AGG`, `OFSI_FRACS` (v1/fine), `OFSI_SPAWNFEAT` (legacy/share). Jamais hérités de la machine. Hérités du modèle source (`init_from` par tâche) ; un profil différent de celui du checkpoint **bloque** la tâche. Avant de lancer un `ppo_train` depuis un checkpoint, le worker compare le profil à l'`arch` du checkpoint et refuse en classe `config` (sans nouvel essai). Une tâche partant d'it2b ou d'it3 doit porter `"env": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}`. Font partie de l'empreinte de la tâche. |
| `replica` | répétition volontaire d'une tâche identique (sinon elle est **dédupliquée** : calcul redondant évité) |
| `device_mode` | mode de calcul : `cpu`, `gpu`, `cpu_puis_gpu`, `gpu_puis_cpu`, `les_deux` (voir ci-dessous). Absent = comportement historique (`req.gpu`, `params.device`) |

### Mode de calcul par tâche (`device_mode`)

| mode | machine avec GPU CUDA | machine sans GPU | quand l'utiliser |
|---|---|---|---|
| `cpu` | CPU, GPU **invisible** pour la tâche (`CUDA_VISIBLE_DEVICES=-1`, vérifié au démarrage) | CPU | **`eval` et `paired_eval` (recommandé)** : appariement en fp32, reproductible d'une machine à l'autre |
| `gpu` | GPU ; attend qu'un GPU se libère | **jamais placée** | entraînement qui n'a de sens que sur carte |
| `cpu_puis_gpu` | CPU ; GPU seulement si aucun CPU n'est libre (cœurs ou RAM) | CPU | évaluations simples où le débit compte plus que le fp32 |
| `gpu_puis_cpu` | GPU s'il est libre, sinon CPU | CPU | PPO qui profite de la carte mais peut tourner sans |
| `les_deux` | GPU **et** ses cœurs (tâche hybride), CPU seul si aucun GPU n'est libre | CPU | PPO sur la carte dont la simulation occupe des cœurs, pendant que les cœurs restants font des évaluations CPU |

- **Placement** : une machine n'est éligible que si son matériel permet le mode (`gpu` exige un GPU CUDA utilisable : détecté, `use_gpu` actif, PyTorch CUDA)
  et un agent worker ≥ 3.3 (un agent plus ancien ignorerait le masquage : il ne reçoit jamais de tâche à `device_mode` ; l'agent 3.2 de
  `plan/worker-manager-v2` ne connaît pas `device_mode`).
- **Tâches sans `device_mode`** (toutes les évaluations existantes) : le worker ≥ 3.3 masque lui aussi le GPU par `CUDA_VISIBLE_DEVICES=-1`
  (l'ancienne valeur vide était sans effet sous Windows : des évaluations « CPU » tournaient en bf16 sur la carte). Un agent < 3.3 sur un PC
  **Windows à CUDA** ne reçoit plus d'`eval`/`paired_eval` (ni de tâche dont le GPU serait masqué) **tant qu'une mise à jour vers 3.3 lui est
  proposée** (version approuvée contenant l'agent 3.3, mise à jour automatique active, essais non épuisés) : la mise à jour lui arrive dès qu'il
  est sans tâche. Sinon, comportement historique (jamais de machine bloquée sans tâche ni mise à jour).
- **Variable `OFSI_DEVICE`** (seul nom, `common/device_mode.py: ENV`) : posée par le worker pour le processus de la tâche, `cpu` quand le GPU est
  masqué, `gpu` en mode `gpu`, absente sinon. Lue par `ofsi/rl2/devsel.py` : `league.NeuralAgent` la suit (hors worker : inchangé, CUDA si
  disponible) ; `eval_big.py` s'arrête avec le code 13, avant toute partie et sans créer de contexte CUDA, si un GPU reste visible en `cpu`
  (ou absent en `gpu`), et écrit pour chaque partie un champ additif `calcul` = {device, dtype fp32|bf16, générateur}.
- **Admission multi-emplacements** (`slots` > 1), pools séparés : pool GPU = une tâche par GPU (ou partage si toutes déclarent `vram_gb`) ; pool CPU = cœurs + RAM.
  Une tâche placée sur le GPU consomme le GPU et sa RAM, pas de cœurs, sauf `les_deux`, qui consomme aussi ses cœurs. Exemple testé : 8 cœurs, 1 GPU,
  `les_deux` (2 cœurs, sur le GPU) + deux évaluations CPU (3 cœurs chacune) tournent ensemble ; une tâche `gpu` de plus attend la fin de la première.
  En mono-emplacement (défaut de la flotte), la machine est libre au moment de l'attribution : `cpu_puis_gpu` y tourne donc sur CPU.
- **Vérification au démarrage** : avant le script, le worker lance une sonde avec l'environnement exact de la tâche (`torch.cuda.is_available()`).
  En mode `cpu`, un GPU encore visible fait échouer la tâche en classe `config` (sans nouvel essai, sans jouer) ; en mode `gpu`, un GPU invisible aussi.
- **Périphérique effectif** (`cpu` ou `cuda:<nom du GPU>`) : remonté dans chaque heartbeat, dans le résultat (`result.device`), dans les métadonnées
  des checkpoints, et affiché dans l'interface (liste et fiche des tâches) et dans `ofsi_dist.py tasks` (`mode@périphérique`, `*` = mode dérivé historique).
- **Promotion** : un fragment apparié avec `device_mode` autre que `cpu`, ou exécuté sur GPU, est refusé.
- **Bug Windows corrigé** : le masquage historique était `CUDA_VISIBLE_DEVICES=""` ; sous Windows une variable vide vaut une variable absente, et des
  évaluations « CPU » ont tourné sur le GPU d'un PC Windows. Avec `device_mode`, la valeur est **non vide** (`-1`), en mono comme en multi-emplacements.
  **Les tâches sans `device_mode` gardent volontairement l'ancien environnement** (compatibilité exigée pendant l'évaluation D1, vérifiée par
  `tests/test_device_mode.py::LegacyCompat`) : pour une évaluation CPU fiable sous Windows, soumettre avec `"device_mode": "cpu"`.
- Exemples : `examples/device_modes.json` (un par mode), `ofsi_dist.py device-modes`, `ofsi_dist.py submit spec.json --device-mode cpu`
  (appliqué aux tâches qui n'en ont pas). Valeur inconnue ou contradictoire (ex. `cpu` avec `params.device=cuda`) : refus HTTP 400.

Les règles d'expérience (`rules`) se déclenchent sur `task_succeeded` ou `task_failed`, avec des conditions sur le résultat
(`{"path": "result.p", "op": "<", "value": 0.05}`). Actions possibles : `set_priority`, `set_value`, `enable`, `cancel`, `suspend`, `attention`.

**Promotion d'un champion** : un worker ne peut **pas** déclarer de champion (champ ignoré, événement `champion_claim_ignored`). Seul `POST /api/v1/promote`
promeut, et seulement si le groupe d'évaluations appariées remplit toutes ces conditions :
- n ≥ 192 parties appariées, sur au moins 2 fragments tous terminés ;
- le candidat gagne plus de paires discordantes, avec McNemar exact p < 0,05 ;
- une seule version de code, tous les fragments en CPU fp32 ;
- des fragments `role: "confirmation"` sur des graines **jamais** utilisées en sélection ;
- la référence est le champion courant.

Le checkpoint promu est épinglé et la promotion est publiée. `GET /api/v1/promotion-check/<expérience>/<clé>` explique un refus. Code : `coordinator/promotion.py`.

Chaque attribution est **journalisée avec sa justification** (événement `decision` : score, raisons, alternatives écartées, tâches inéligibles et pourquoi),
visible dans l'interface et via `ofsi_dist.py events --type decision`.

## 9. Publication GitHub

- **Seul le coordinateur publie.** Les workers n'ont aucun identifiant GitHub. Il faut un jeton *fine-grained* **limité à ce dépôt**, avec la seule permission
  *Contents: Read and write*, dans `OFSI_GITHUB_TOKEN`. Il est transmis par en-tête HTTP à chaque commande, jamais écrit sur disque.
  Conseil : protéger `main` et `main-vl3jm6` par une règle de branche, pour que même ce jeton ne puisse pas y écrire.
- **Branche orpheline dédiée** `ofsi-distributed-results`, avec un clone superficiel côté VPS (petit).
  Chemins **uniques** : `results/<expérience>/<tâche>/<succeeded|failed>_<result_id>.json`. Ajouts seulement : un fichier existant n'est jamais réécrit
  (événement `publish_conflict`), jamais de `--force`, et en cas de refus du push on fait un rebase (trivial, puisqu'il n'y a que des ajouts) puis un nouvel essai.
- Contenu publié : configuration complète, commit et empreintes de compatibilité, SHA-256 du checkpoint d'entrée et de sortie, machine (CPU, cœurs, RAM, GPU,
  version de torch, **sans nom d'utilisateur ni adresse**), résultat **positif ou négatif**, erreur, fin des métriques.
- **Intégration à la PR #1** : Claude relit cette branche et le VPS, puis reporte les résultats utiles dans la PR #1 (journal, matrice de preuves)
  avec une analyse. La publication automatique n'écrit **jamais** sur la branche de la PR, ce qui évite les conflits avec le travail en cours.

## 10. Sécurité et robustesse

| Menace ou panne | Mécanisme | Testé |
|---|---|---|
| Extinction brutale d'un PC | bail de 120 s ; la tâche repart du dernier checkpoint remonté sur une autre machine | oui (`kill -9`, synthétique **et** PPO réel) |
| Coupure Internet du worker | la tâche continue ; heartbeats et résultat renvoyés plus tard ; résultat persistant dans `outbox/` | oui (via redémarrage du VPS) |
| Redémarrage du VPS | état SQLite persistant ; les workers réessaient avec un recul exponentiel | oui |
| Interruption de Claude Cloud | aucun effet sur l'exécution ; interventions conservées jusqu'à acquittement | par construction |
| Plantage d'un entraînement | nouvel essai (`max_attempts`), puis échec définitif, blocage des dépendantes et intervention | oui |
| Saturation mémoire | classée `oom` ; machine exclue pour cette tâche, RAM requise ×1,5 ; garde de RAM libre côté worker | oui (simulée) |
| Checkpoint corrompu | SHA-256 vérifié à l'envoi (rejet), au téléchargement et au chargement (`ofsi/rl2/ckpt.py`) | oui (envoi) |
| Échec d'une mise à jour | version canari, auto-test sur le vrai moteur, puis révocation automatique en cas d'échec | oui (succès du canari) |
| Résultat tardif ou exécution dupliquée | `result_id` idempotent ; un résultat tardif est accepté s'il est le premier, et l'autre exécution est annulée | oui |
| Worker malveillant | jeton propre et révocable ; il ne voit que ses baux ; aucune API d'administration ; artefacts immuables adressés par contenu | oui |
| VPS compromis | ne peut pas faire exécuter de code non signé ; les paramètres passent par une liste blanche, sans chemin absolu ni `..` | oui |
| Écrasement de résultats validés | artefacts immuables ; champions épinglés ; publication en ajouts seulement | oui |
| Fuite du jeton admin | changer `OFSI_ADMIN_TOKEN` puis redémarrer ; jetons workers révocables individuellement | — |

Les communications passent en **HTTPS** (Caddy/Let's Encrypt). Les jetons sont stockés **hachés** côté VPS. Limites de taille sur le JSON (4 Mo)
et les artefacts (`OFSI_MAX_ARTIFACT_MB`). L'interface conserve le jeton dans `sessionStorage` uniquement.

## 11. Validation : ce qui a été réellement exécuté

Commandes : `python -m unittest distributed.tests.test_infra -v` et `python -m unittest distributed.tests.test_engine -v`.
**Tous ces tests sont SIMULÉS sur une seule machine** (cloud Linux, 4 cœurs, sans GPU) : chaque « ordinateur » est un processus worker séparé
avec son propre dossier, son jeton et son cache.

| Exigence (§13 de la demande) | Test | Résultat |
|---|---|---|
| plusieurs workers simultanés ; reprise automatique de nouvelles tâches | `test_01` (3 workers, 6 tâches) | PASS |
| dépendances entre entraînements (X attend B, indépendants en parallèle) | `test_02` | PASS |
| synchronisation des checkpoints, reprise après extinction | `test_03` (synthétique), `test_engine.test_2` (**PPO réel**, `--resume` sur l'autre machine) | voir le journal ci-dessous |
| erreurs, plantages, OOM, dépendances invalidées | `test_04` | PASS |
| modification des priorités en cours de travail | `test_05` | PASS |
| suspension, reprise, pause utilisateur, déplacement de tâche | `test_06` | PASS |
| évolution des versions, compatibilité, rollback, migration | `test_07` | PASS |
| idempotence, résultats tardifs, double exécution | `test_08` | PASS |
| intégrité des artefacts, permissions, révocation | `test_09` | PASS |
| version mal signée refusée | `test_10` | PASS |
| réduction du calcul inutile (stagnation, règles, doublons) | `test_11` | PASS |
| publication GitHub (ajouts seulement, conflits) | `test_12` — **dépôt git distant local**, pas GitHub | PASS |
| redémarrage du VPS | `test_13` | PASS |
| agrégation d'évaluations appariées fragmentées | `test_14` + `test_engine.test_1` (parties **réelles**) | voir le journal |
| canari sur le **vrai moteur**, pipeline réel PPO → évaluations appariées sur 2 workers, **déterminisme** (mêmes parties qu'une exécution directe de `eval2.py`) | `test_engine.test_1` | voir le journal |
| Docker Compose + TLS Caddy + CLI + worker en HTTPS | manuel (cf. journal) | fonctionne (22 Mio de RAM) |
| communication Claude Cloud ↔ VPS | CLI exécutée depuis la session cloud vers un coordinateur **local** | **pas de VPS réel** |
| **plusieurs ordinateurs réels, Windows réel, GitHub réel** | — | **NON FAIT** : exige votre VPS, vos PC et votre jeton |

Les résultats chiffrés et les bugs trouvés pendant la validation sont consignés dans `docs/JOURNAL.md` (entrée du 2026-11-29).

## 12. Limites et suites prévues

- **PPO unique multi-machines** (acteurs distants) : non implémenté (§2). Conception prévue : une tâche « learner » sur la machine GPU, K tâches « actor »
  regroupées (*gang scheduling*), des poids versionnés diffusés comme artefacts, et des trajectoires étiquetées par version de politique.
  Les lots dont le retard dépasse une mise à jour seraient rejetés (ou corrigés par V-trace si l'on passe à IMPALA). À faire seulement si la mesure montre
  qu'un entraînement unique est devenu le goulot.
- **Mise à jour automatique de l'agent worker lui-même** : non implémentée. Le code des **tâches** suit automatiquement les versions ; l'agent (~60 Kio,
  très stable) se met à jour en ré-extrayant le paquet.
- **Windows réel** : le code gère les jonctions, les liens physiques, `CTRL_BREAK` et l'API mémoire Win32, mais n'a pas été exécuté sur un vrai Windows.
  Le workflow `distributed.yml` lance les tests d'infrastructure sur `windows-latest` (voir le statut de la PR).
- **Évaluation du risque d'obsolescence** : heuristique déclarée par Claude (`obsolete_if`), pas une prédiction apprise.
- Le débit « estimé » par défaut sert seulement à classer les tâches tant qu'aucune mesure n'existe sur la machine ; il est remplacé par le débit **mesuré**
  dès la première tâche terminée.

## 13. Informations à me fournir

1. Le **nom de domaine** (ou sous-domaine) du VPS, et confirmer que les ports 80/443 sont ouverts. Indiquez aussi si vous utilisez Coolify.
2. La **taille du disque libre** du VPS, pour fixer `OFSI_ARTIFACT_QUOTA_GB`.
3. Après déploiement : me donner le jeton admin **via le formulaire sécurisé** (network secret) que je vous proposerai, jamais dans le chat.
4. Où garder la **clé de signature** : chez vous seulement (vous lancez `release`), ou une clé dédiée pour Claude.
5. Facultatif : un **jeton GitHub fine-grained** (ce dépôt seulement, Contents: Read and write) dans `.env`, pour la publication automatique.
6. La liste des ordinateurs (CPU, RAM, GPU, Windows/Linux) et leurs plages horaires, pour régler les `limits` et les priorités.
