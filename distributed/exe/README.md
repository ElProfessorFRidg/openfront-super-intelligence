# OpenFront SI — EXE Windows et Linux (catégorie 01 de la roadmap)

Sept livrables (**Lite**, Setup, Full Setup, Connect, Manager, Worker, Updater), **un seul code** (`distributed/exe`, bibliothèque standard Python), construits par PyInstaller **sur chaque plateforme** (pas de compilation croisée) :

| EXE | Commande par défaut | Rôle |
|---|---|---|
| **`OFSI-Lite`** (~13 Mo) | `install` | **Amorceur minimal** : utilise ce qui existe en local (EXE déjà installés, dossier/clé USB/partage `--source`, `bundle/` voisin, runtime sain) et ne télécharge **que le manquant** depuis une release signée (`--url`, `lite.json` pré-configuré à côté de l'EXE, ou `OFSI_RELEASE_URL`). `--check` montre le plan (local / local-source / download), `--components exes,runtime`, `--yes` obligatoire en non interactif. |
| `OFSI-Connect` | `connect` | Diagnostic réseau en lecture seule : routes autorisées (proxy explicite / `HTTPS_PROXY` / proxy système Windows / direct), DNS, TCP, TLS, `/healthz`, horloge, jeton. Codes stables (`NET_PROXY_407`, `NET_TLS_UNTRUSTED`…), `--json`. |
| `OFSI-Setup` | `setup` | Inventaire borné (Python, Node, moteur, GPU, RAM, disque), `--check`, `--repair` (refait **seulement** l'étape du runtime défectueuse), configuration/enrôlement local, migration v1.4 sur place avec sauvegarde et `--rollback-migration`, `install` (A/B), `runtime install/verify/repair` (CPU ou CUDA, en ligne ou hors ligne). |
| `OFSI-Manager` | `gui` | Interface locale `127.0.0.1` (jeton aléatoire) + `status`, `logs`, `diagnose`, `export-support` (ZIP expurgé), `autostart`, `uninstall`. Fermer l'interface n'arrête rien. |
| `OFSI-Worker` | `supervise` | Superviseur + **service Windows SCM** (`service install/start/stop/uninstall/refresh`), profils `eco/balanced/high` : lance le worker existant (embarqué : `worker-run`), verrou « un seul superviseur », relance avec backoff, arrêt gracieux, pas de relance sur erreur fatale, détection de boucle de crash. |
| `OFSI-Updater` | `update` | Mise à jour A/B : manifeste signé Ed25519, SHA-256, plateforme/protocole, pas de downgrade silencieux, auto-test, activation atomique, rollback automatique et `rollback`. **Source distante** (`--url`) avec canaux stable/beta/canary, index signé anti-rejeu, déploiement progressif, halt/révocation/épinglage/report, téléchargement reprenable à débit limité. |
| **Full Setup** (`OFSI-Full-Setup-<cpu\|cuXXX>-<plateforme>.zip`) | — | `OFSI-Setup` + bundle signé (roues Python verrouillées, Node, npm, moteur, cache npm) : installation du runtime **sans aucun téléchargement**. Construit par `python -m distributed.exe.build --full-setup cpu`. |

Tous les EXE comprennent toutes les commandes : `connect setup status start stop pause resume logs diagnose export-support autostart gui update rollback uninstall version`. Toutes acceptent `--json`.

## Codes de sortie
`0` ok · `1` erreur interne · `2` usage · `10` diagnostic réseau en échec · `11` prérequis manquants · `12` configuration absente · `13` déjà en cours · `14` signature/empreinte invalide (updater).
Le superviseur (`supervise`) rend `0` arrêt normal, `2` erreur fatale du worker, `3` déjà en cours, `4` boucle de crash.

## Assistant guidé (double-clic)
Lancer **OFSI-Setup** ou **OFSI-Lite** sans argument (ou `wizard`) : l'assistant pose les questions dans l'ordre — dossier, **adresse du serveur** (testée tout de suite avec les diagnostics de Connect : DNS, proxy, TLS ; en cas d'échec il explique, propose un proxy, une autre adresse ou de réessayer), **nom du PC**, **jeton d'enrôlement** (saisie masquée, stocké protégé), clé publique et adresse des mises à jour (facultatives), profil, GPU, démarrage automatique (manuel / ouverture de session / avant login), installation des EXE et du runtime (téléchargement ou bundle hors ligne) — puis crée `worker.json`, installe, démarre le worker et **vérifie l'enrôlement dans le journal** (réussi / jeton refusé / serveur injoignable). Une installation existante est détectée (identité et checkpoints conservés, configuration sauvegardée). Installation scriptée pour un parc : `wizard --answers reponses.json` (mêmes questions, sans interaction).

## Utilisation
```bash
ofsi connect --url https://coordinateur.exemple --json          # diagnostic (lecture seule)
ofsi setup --check                                               # prêt pour le calcul réel ? (pas de faux succès)
ofsi setup --url https://coordinateur.exemple --name PC1 --token-file jeton.txt --yes
ofsi start            # superviseur en arrière-plan (visible dans `status`) ; --foreground pour une console
ofsi pause / resume / stop [--wait 120] [--force] / status / logs -f
ofsi autostart login|boot|manual|off [--dry-run] [--yes]        # boot = administrateur + consentement
ofsi update --manifest m.json --package p.zip --drain           # public_key lu dans worker.json
ofsi export-support --out support.zip                            # secrets masqués
OFSI-Lite --url https://releases.exemple/ofsi --public-key <hex> --yes     # tout télécharger (EXE signés + runtime) ; réutilise le local
OFSI-Lite --source E:\ofsi --bundle E:\ofsi\bundle --yes                      # tout depuis une clé USB, sans réseau
python -m distributed.exe.build --release-key sk.hex                       # produit release/<plateforme>/{stable.json, manifeste, paquet}
ofsi install                                                     # copie les EXE dans <home>/app-versions/<v> + lanceurs <home>/bin (A/B)
ofsi runtime variant                                             # CPU ou CUDA selon GPU/pilote (matrice documentée, validée par un vrai calcul GPU)
ofsi runtime install [--variant cpu|cu128|cu126|cu121] [--bundle dossier] [--allow-unsigned]   # venv + torch + Node + npm + moteur ; renseigne runtime_root
ofsi runtime verify | repair                                     # état par étape ; réparation ciblée
ofsi runtime bundle-build --variant cpu --out bundle --secret-key-file sk.hex                 # construit un bundle hors ligne signé
ofsi update --url https://releases.exemple/ofsi --channel stable [--check]                  # mise à jour distante signée
ofsi service install --yes && ofsi service start                 # Windows : service avant ouverture de session (administrateur)
ofsi profile eco|balanced|high                                   # priorité + threads (Extreme = catégorie 04)
```
Dossier d'installation : `--home`, sinon `OFSI_HOME`, sinon le dossier courant s'il contient `worker.json` (installation 1.4 réutilisée sur place), sinon `%LOCALAPPDATA%\OFSI` / `~/.local/share/ofsi`.

## Garanties (vérifiées par `distributed/tests/test_exe.py`)
- Jamais de TLS désactivé ; proxy explicite = seule route ; aucun scan de proxys ; jeton/mot de passe jamais affichés ni journalisés (`redact`).
- Setup/Updater ne touchent jamais `worker-data` (identité, jeton, checkpoints) ; configuration sauvegardée avant toute modification ; pas de double enrôlement.
- Démarrage avant ouverture de session : refusé sans `--yes` et sans droits administrateur.
- Mise à jour : signature invalide, hash faux, plateforme/protocole incompatible, zip-slip, fichier hors manifeste, auto-test en échec ⇒ refus, rien d'activé.

## Service Windows : contraintes constatées en CI réelle
- Un service ne peut pas être un EXE *onefile* : le SCM s'attache au bootloader parent, pas au Python (erreur 1053). `OFSI-Worker` est donc construit en **onedir** sous Windows (`OFSI-Worker\OFSI-Worker.exe` + `_internal`), et `service install` en copie le dossier dans `<home>\service\` (chemin stable, ACL : écriture réservée à SYSTEM/Administrateurs). Après une mise à jour des EXE : `service stop` puis `service refresh`.
- Journal du service (aucune console sous le SCM) : `<home>\supervisor\service.log`.

## Performances (mesurées ou par construction)
- Démarrage d'un EXE : ~0,65 s (onefile, Linux) ; imports paresseux par commande (seule la commande demandée charge ses modules).
- Transferts : reprise par `Range`, SHA-256 calculé en flux, débit limitable, téléchargements indépendants en parallèle, jamais de re-téléchargement d'un fichier déjà valide ; vérification d'un bundle en parallèle.
- Installation idempotente : une étape déjà saine n'est pas refaite ; la réparation ne touche que la pièce défectueuse.
- Profils : `OMP/MKL/OPENBLAS_NUM_THREADS` fixés selon le profil (évite la sur-souscription CPU), priorité abaissée seulement pour `eco`. Aucun profil ne relève la priorité au-dessus de la normale.
- Constat réel : le moteur exige npm ≥ 12.1 (Node 24.22.3 embarque npm 11) ; l'installateur épingle npm 12.2.3 (sha512 vérifié).

## Limites connues (honnêtes)
- **Windows** : testé en CI (`.github/workflows/exe.yml`, `windows-latest` : tests, build, Full Setup hors ligne **réel**, cycle de vie du service SCM : install, démarrage RUNNING, superviseur détecté, arrêt gracieux, désinstallation), jamais sur un PC Windows vierge réel ni derrière un vrai proxy d'entreprise sous compte de service (la CI vérifie seulement que Connect s'exécute et diagnostique correctement sous le compte SYSTEM) : à valider sur la matrice du plan (§10). L'EXE Windows n'existe qu'après ce build.
- **EXE non signés** sauf si le secret `WINDOWS_CERT_PFX_B64` est fourni à la CI (Authenticode). Sinon SmartScreen/antivirus peuvent avertir ; vérifier `SHA256SUMS.txt`/attestation. Aucune désactivation de SmartScreen.
- Matrice CUDA (`runtime.CUDA_MATRIX`) = point de départ **non validé sur GPU réels** ici : le choix est confirmé par un vrai calcul GPU après installation, sinon repli CPU explicite (`runtime install --variant cpu`). Pas d'AMD/DirectML/ROCm.
- Machines **sans Python** : le runtime a besoin d'un Python 3.10+ ; sinon fournir un Python autonome (`runtime bundle-build --python-archive <archive>` ou `python_url` + `python_sha256` dans `worker.json`, empreinte obligatoire). Non testé avec une vraie archive python-build-standalone (accès GitHub restreint ici).
- Les bundles CUDA sont volumineux (plusieurs Go) : produits à la demande (`--full-setup cu128`), pas en CI par défaut.
- GUI : fenêtre native légère `gui --native` (tkinter : état, profil, démarrer/pause/reprendre/arrêt propre, journal) + page web locale `gui`. Pas de WPF/WinUI ni d'icône de notification (tray) ; la fenêtre native n'est exercée automatiquement que sous Windows (Linux CI sans affichage).
- Secrets : le jeton d'enrôlement est stocké **protégé** (DPAPI sous Windows, `--machine-scope` pour un service ; base64 + fichier 0600 sous Linux, donc sans chiffrement) ; le jeton du worker, lui, reste dans `worker-data/state.json` (ACL du dossier).
- Rollout : pourcentage et `halt` décidés côté serveur ; **disjoncteur local** (une version qui échoue n'est pas réessayée). L'arrêt automatique du déploiement sur taux d'échec *global* exige un retour télémétrique vers le coordinateur (catégorie 03), non implémenté.
- Intégrité de Node : SHA-256 de `SHASUMS256.txt` récupéré en TLS (pas la signature GPG de Node).
- Les EXE embarquent Python mais le **runtime d'entraînement** reste un runtime isolé installé par Setup (jamais global), comme prévu par le plan.
- Pas d'attestation de provenance sur les PR (seulement sur push) ; SBOM = composants embarqués et bundle, pas une analyse de licences.
