# Validation du calcul distribue — 2026-11-29 (session Claude Cloud)

Machine de test UNIQUE : cloud Linux, Xeon 2,1 GHz, 4 coeurs, 15,7 Go, sans GPU. Chaque « ordinateur » = un PROCESSUS worker separe (dossier, jeton,
cache, versions propres). **Aucun test sur plusieurs ordinateurs reels, aucun Windows reel, aucun VPS reel, aucune publication sur GitHub reel.**

## Executes et reussis
| suite | contenu | resultat |
|---|---|---|
| `distributed.tests.test_units` | Ed25519 (2 vecteurs RFC 8032), signature de manifeste, bundle deterministe sans `runs/`, empreintes de compatibilite, extraction tar securisee, liste blanche des parametres | 5/5 OK |
| `distributed.tests.test_infra` | 3 workers + coordinateur HTTP reel, taches synthetiques (contrat identique a ppo2.py : STOP/PAUSE/checkpoint SHA-256/--resume) : 14 scenarios (§11 du README) | 15/15 OK (~88 s) ; CI GitHub Actions ubuntu-latest et windows-latest |
| `distributed.tests.test_engine` | 2 workers sur le VRAI moteur officiel (`db8bf7c4`) et le VRAI code (`ppo2.py`, `eval2.py`) | 2/2 OK (225 s) |

Detail `test_engine` (mesure) :
- version publiee en CANARI -> auto-test sur le moteur reel (reset Onion + 200 ticks, debit mesure) -> approuvee automatiquement ;
- PPO reel (2 env., T=16, 96 decisions) sur un worker PENDANT qu'une evaluation independante du professeur tourne sur l'autre ;
- 2 fragments `paired_eval` (professeur vs candidat produit par le PPO, `{"from_task"}`), un par worker, 8 parties chacun ; agregation : n=16 ;
- DETERMINISME : la partie A du fragment 0, telechargee depuis le coordinateur, est IDENTIQUE (identifiant, carte, victoire, fin, progression a 1e-6)
  a une execution directe de `eval2.py` hors systeme distribue (meme commit, meme graine) ;
- `kill -9` d'un worker pendant un PPO reel apres son 1er checkpoint -> bail expire -> l'autre worker relance `ppo2.py --resume` depuis le checkpoint
  remonte (« reprise update 1 ») -> 192 decisions atteintes (6 MAJ).
- Limite : parties tronquees a 150 decisions (toutes en timeout, 0 victoire) : on valide la MECANIQUE, pas le niveau de jeu.

## Deploiement (manuel, reussi)
- Image Docker du coordinateur : 177 Mo (variante sans git, le miroir Debian HTTP etant bloque par le proxy de la session) ; RAM au repos **22,1 Mio**.
- `docker compose --profile tls up` avec Caddy 2.10.2 (`OFSI_DOMAIN=localhost` -> CA interne), TOUT en HTTPS avec certificat verifie (`cafile`) :
  (1) premiere tentative avec la tete de la PR (sans `distributed/`) : la tache echoue comme attendu, preuve que seul le code COMMITE est deploye ;
  (2) avec le commit de ce travail : `release` (bundle 329 Kio, statut canari) -> worker SANS moteur : n'execute rien (« moteur absent », « aucune version
  approuvee ») ; worker AVEC moteur : auto-test canari reussi (12 805 ticks/s mesures) -> version approuvee automatiquement -> tache executee -> succes ;
  (3) manifeste signe par une AUTRE cle : refuse par le coordinateur (HTTP 400) ; mauvais jeton : HTTP 401.
  RAM mesuree : coordinateur 22,6 Mio, Caddy 14,4 Mio.
- Paquet worker Windows/Linux : 29 Kio.

## Bugs trouves et corriges pendant la validation
1. Montage du moteur par liens symboliques par dossier : le chargeur `tsx` resout les alias `src/*` sans suivre les liens -> modules charges deux fois ->
   erreur moteur `Cannot read properties of undefined (reading 'unitInfo')` en cours de partie (l'auto-test court passait !). Correctif : instance du moteur
   en arbre de LIENS PHYSIQUES (aucun espace disque) partagee par adaptateur.
2. Metrique surveillee `None` (aucune partie terminee) -> heartbeat en erreur 500 -> le bail aurait expire. Correctif : valeurs non numeriques ignorees.
3. Identifiants de parties entiers dans l'empreinte des fragments (`join`). Corrige.
4. Python du runtime cherche en chemin relatif quand aucun runtime n'est configure. Corrige (chemins absolus).
6. Reprise sur LA MEME machine apres une suspension : le fichier STOP restait dans le dossier du run -> la tache (synthetique comme `ppo2.py`) s'arretait aussitot avec le code 0 et etait comptee REUSSIE avec un travail tronque (14/20 pas). Trouve par la CI (intermittent : depend de la machine qui reprend). Correctif : marqueurs STOP/PAUSE supprimes avant chaque demarrage + progression finale reelle transmise ; test `test_06b` (echoue sans le correctif, passe avec).
7. Windows : lecture des checkpoints avec FILE_SHARE_DELETE (sinon `os.replace` de la tache peut echouer pendant que le worker lit le fichier) ; pas de double ecoute sur le port.
8. Windows (CI, intermittent) : `os.replace` du checkpoint par la tache echouait (WinError 5) quand le worker lisait le fichier au meme instant, MEME avec FILE_SHARE_DELETE (pas de semantique POSIX) -> taches en echec sur les PC Windows (y compris `ppo2.py`). Correctif : nouvel essai du remplacement (~10 s max) dans `ofsi/rl2/ckpt.py` et la tache synthetique ; le worker ne lit le checkpoint vivant qu'une fois (copie instantanee) puis verifie et envoie la copie. Le banc d'essai affichait l'etat du DEBUT de l'attente (« running ») au lieu de l'etat a l'echec (« failed ») : corrige.
5. Taches de test identiques fusionnees par la deduplication (comportement voulu) ; ajout de `replica` pour les repetitions volontaires.

## Production (VPS Coolify, 2026-11-30) — voir `deploy/COOLIFY.md`
- Auto-vérification isolée DANS le conteneur de production : 6/6.
- Contre la production : version signée hors du VPS, bundle reconstruit dans le conteneur et identique octet pour octet ; 2 workers ; `kill -9` d'un worker
  → reprise depuis le checkpoint ; redémarrage du coordinateur par Coolify puis redéploiement avec migration du schéma → état persistant, tâche
  interrompue reprise depuis son checkpoint et terminée. HTTPS public avec certificat valide ; isolation réseau vérifiée.
- Workers de test dans le conteneur du coordinateur, tâches synthétiques : **aucun ordinateur externe réel n'est encore connecté**.
- Tests ajoutés : promotion uniquement sur preuve (`Promotion`, 2 tests : refus pour n, p, GPU, sélection, graines réutilisées, référence périmée ; acceptation),
  profils par tâche (`test_11b`), migration de schéma (`test_schema_migration_adds_columns`). Total : 6 unitaires, 18 intégration.

## Premier ordinateur RÉEL (2026-11-30) : PC Windows 10/11, i7-10700, 16 cœurs, 31,8 Go, RTX 2060 SUPER, distribution portable CPU, réseau d'organisation
- Enrôlement, auto-test canari sur le VRAI moteur Windows (8 899 ticks/s mesurés), approbation automatique de la version `08b14d70de50` : **réussis**.
- Trouvailles : (1) le portable range Node dans `node\`, non détecté par le worker (corrigé) ; (2) le réseau refuse toute connexion directe au port 443
  (le navigateur passe par un proxy HTTP `172.26.0.254:3128` découvert par les réglages système/PAC, que `urllib` ne lit pas) : le worker détecte désormais
  le proxy du système (PowerShell `GetSystemWebProxy`) ou accepte `"proxy"` dans `worker.json` ; test `test_client_proxy_routing`.
- Reste à valider sur ce PC : une tâche réelle longue (PPO, évaluation), la pause/reprise, l'arrêt brutal, le GPU (le portable installé est la variante CPU : `torch 2.15.0+cpu`).

## Jetons permanents, révocation/réautorisation, démarrage automatique (2026-11-30)
- Jetons d'enrôlement sans expiration ni limite d'usage par défaut, stockés en clair côté coordinateur (visibles de l'administrateur seulement), listés, révocables,
  réautorisables, supprimables, avec option « + machines ». Machines : révoquer, réautoriser, liste des machines révoquées. Test `Enrollment` (3 tests) : cycle de vie complet,
  jetons limités/expirants toujours valables, **machine révoquée en pleine tâche : tâche abandonnée puis reprise depuis le checkpoint après réautorisation, le worker ne s'arrête pas**,
  deuxième instance refusée (verrou). Test unitaire : mémoire du dernier proxy et rotation des routes.
- `autostart.ps1` (tâche planifiée au démarrage de Windows, compte SYSTEM, sans limite de durée) : vérifié dans la CI Windows (création, paramètres, suppression) ; **non encore exécuté sur un PC réel**.
  Sous SYSTEM, le proxy du système n'est pas lisible : le worker réutilise le dernier proxy qui a fonctionné (mémorisé dans `worker-data\state.json` lors d'un lancement par l'utilisateur).

## Arrêt, état et journal du worker caché (2026-11-30)
- Défauts trouvés et corrigés : (1) un worker INACTIF ne recevait jamais la commande « arrêter » de l'interface (seul le battement de cœur pendant une tâche la portait) ;
  (2) un arrêt par commande ou Ctrl+C laissait le lanceur `.bat` relancer le worker 30 s plus tard ; (3) un fichier `STOP` oublié arrêtait le démarrage suivant.
- Tests `StopControl` (3) : commande d'arrêt reçue par un worker inactif ; arrêt en pleine tâche → tâche remise en file avec son checkpoint puis terminée par un autre worker ;
  fichier `STOP` et marqueurs périmés. Test CI Windows de `control.ps1` : détection « en cours / arrêté » par le verrou, `stop` sans worker, `stop` avec attente. **Non exécuté sur un PC réel.**

## Fenêtres qui clignotent au démarrage automatique (2026-11-30, constaté sur le PC réel)
- Cause : le worker tourne sous `pythonw.exe` (sans console) ; chaque programme console qu'il lançait (`nvidia-smi` à CHAQUE battement de cœur, la sonde Python, le processus de chaque tâche) ouvrait sa propre fenêtre.
- Correctif : `hidden_kwargs()` partout (CREATE_NO_WINDOW + SW_HIDE), `nvidia-smi` mis en cache 45 s, arrêt des tâches par `taskkill /T` (le CTRL_BREAK précédent échouait sans console).
  Test de contrôle du code source (aucun `subprocess` sans `hidden_kwargs`) ; test Windows `GetConsoleWindow() == 0` pour un enfant masqué. **À confirmer sur le PC : plus aucune fenêtre au démarrage.**
- Journal fichier `worker.log` dans les deux modes : mode de lancement, commande exacte de chaque tâche, progression, erreur fatale.

## Deuxième ordinateur réel et défauts révélés (2026-11-30)
- Une deuxième machine Windows (distribution CUDA, RTX 5060) a rejoint le cluster : premier cluster à deux ordinateurs réels.
- Défaut 1 — **limite de 260 caractères de Windows** : le plus long fichier du moteur fait 155 caractères ; avec `worker-data\engines\<16 hex>.tmp\` le chemin atteignait ~261 caractères
  (`FileNotFoundError WinError 3` dans `link_engine`, tâches en échec « env » sur cette machine). Correctif : instance du moteur dans `worker-data\e\<10 hex>` (≈ 15 caractères de moins),
  création/liens/copies en chemins étendus (`\\?\`), message d'erreur explicite (déplacer près de la racine ou activer les chemins longs). L'ancien dossier `engines` est nettoyé automatiquement.
- Défaut 2 — **liste blanche trop stricte** : un paramètre JSON légitime (`agent_params={"ally_mode":"threats"}`) était refusé par `_safe`. Correctif : objet JSON plat contrôlé (clés alphanumériques,
  valeurs scalaires sûres, aucun chemin ni option déguisée), passé comme UN argument (jamais par un shell). Autres paramètres : inchangés (stricts).
- Défaut 3 — **agents de versions différentes** : l'agent (`worker.py`, `runners.py`) vient du paquet ZIP et n'est pas mis à jour par les versions de code. La version de l'agent (`AGENT_VERSION` = 1.4) est maintenant
  affichée dans l'interface ; une tâche qui exige un agent récent (`agent_params`) n'est pas donnée à un ancien agent (raison explicite) au lieu d'échouer.
- Tests : 13 unitaires (chemins étendus, JSON, lint des lancements), 27 d'intégration (`AgentVersion`), tests sur le vrai moteur avec le nouveau dossier court.
