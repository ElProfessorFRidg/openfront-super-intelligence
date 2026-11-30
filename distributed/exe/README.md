# OpenFront SI — EXE Windows et Linux (catégorie 01 de la roadmap)

Cinq exécutables, **un seul code** (`distributed/exe`, bibliothèque standard Python), construits par PyInstaller **sur chaque plateforme** (pas de compilation croisée) :

| EXE | Commande par défaut | Rôle |
|---|---|---|
| `OFSI-Connect` | `connect` | Diagnostic réseau en lecture seule : routes autorisées (proxy explicite / `HTTPS_PROXY` / proxy système Windows / direct), DNS, TCP, TLS, `/healthz`, horloge, jeton. Codes stables (`NET_PROXY_407`, `NET_TLS_UNTRUSTED`…), `--json`. |
| `OFSI-Setup` | `setup` | Inventaire borné (Python, Node, moteur, GPU, RAM, disque), `--check`, `--repair`, configuration/enrôlement local, migration v1.4 sur place avec sauvegarde et `--rollback-migration`, `--install-runtime` (lance `ofsi.sh setup` / `OpenFront-SI.ps1 setup`). |
| `OFSI-Manager` | `gui` | Interface locale `127.0.0.1` (jeton aléatoire) + `status`, `logs`, `diagnose`, `export-support` (ZIP expurgé), `autostart`, `uninstall`. Fermer l'interface n'arrête rien. |
| `OFSI-Worker` | `supervise` | Superviseur : lance le worker existant (embarqué : `worker-run`), verrou « un seul superviseur », relance avec backoff, arrêt gracieux, pas de relance sur erreur fatale, détection de boucle de crash. |
| `OFSI-Updater` | `update` | Mise à jour A/B : manifeste signé Ed25519, SHA-256, plateforme/protocole, pas de downgrade silencieux, auto-test, activation atomique, rollback automatique et `rollback`. |

Tous les EXE comprennent toutes les commandes : `connect setup status start stop pause resume logs diagnose export-support autostart gui update rollback uninstall version`. Toutes acceptent `--json`.

## Codes de sortie
`0` ok · `1` erreur interne · `2` usage · `10` diagnostic réseau en échec · `11` prérequis manquants · `12` configuration absente · `13` déjà en cours · `14` signature/empreinte invalide (updater).
Le superviseur (`supervise`) rend `0` arrêt normal, `2` erreur fatale du worker, `3` déjà en cours, `4` boucle de crash.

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
```
Dossier d'installation : `--home`, sinon `OFSI_HOME`, sinon le dossier courant s'il contient `worker.json` (installation 1.4 réutilisée sur place), sinon `%LOCALAPPDATA%\OFSI` / `~/.local/share/ofsi`.

## Garanties (vérifiées par `distributed/tests/test_exe.py`)
- Jamais de TLS désactivé ; proxy explicite = seule route ; aucun scan de proxys ; jeton/mot de passe jamais affichés ni journalisés (`redact`).
- Setup/Updater ne touchent jamais `worker-data` (identité, jeton, checkpoints) ; configuration sauvegardée avant toute modification ; pas de double enrôlement.
- Démarrage avant ouverture de session : refusé sans `--yes` et sans droits administrateur.
- Mise à jour : signature invalide, hash faux, plateforme/protocole incompatible, zip-slip, fichier hors manifeste, auto-test en échec ⇒ refus, rien d'activé.

## Limites connues (honnêtes)
- **Windows** : le code est testé en CI (`.github/workflows/exe.yml`, `windows-latest`), pas sur un PC Windows vierge réel : à valider sur la matrice du plan (§10). L'EXE Windows n'existe qu'après ce build.
- **EXE non signés** (pas de certificat Authenticode) : SmartScreen/antivirus peuvent avertir ; vérifier `SHA256SUMS.txt`. Aucune désactivation de SmartScreen.
- Pas de service Windows SCM natif : mode « avant login » = tâche planifiée `SYSTEM` (repli documenté par le plan) ou unité systemd. Pas de GUI native (WPF/WinUI) : Manager = page web locale.
- `--install-runtime` s'appuie sur les scripts existants (`ofsi.sh`/`OpenFront-SI.ps1`) et nécessite le réseau ; les bundles « Full Setup » hors ligne CPU/CUDA ne sont pas produits.
- Canari, téléchargement des mises à jour depuis le coordinateur et distribution via release privée : non implémentés (l'updater consomme un manifeste + paquet locaux).
- Les EXE embarquent Python mais le **runtime d'entraînement** (Python/Node/PyTorch/moteur) reste externe, comme prévu par le plan.
- Pas de signature de build/SBOM/attestation : à ajouter en CI quand un certificat existe.
