# Visualiseur en direct (ofsi/viewer)

Tableau de bord HTML/JS + petit serveur Python (127.0.0.1 uniquement) branché sur le VRAI moteur officiel OpenFront (démon Node headless, `adapter/*.mts`, moteur épinglé dans `vendor/openfront-engine`, jamais modifié).
Il affiche en direct une partie réelle jouée par un checkpoint (`NeuralAgent`, `ofsi/rl2/league.py`) ou par un professeur scripté, avec les décisions réelles de l'agent et leurs effets mesurés.

**Règle d'intégrité** : aucune donnée inventée, aucune simulation. Chaque nombre vient du moteur ; ce que le moteur n'expose pas est écrit « indisponible ». Seules les couleurs des pays (dérivées de l'identifiant) et les formes des icônes sont cosmétiques.

## Lancement

Linux / checkout natif (depuis la racine du dépôt) :

```bash
. .venv/bin/activate && export PATH=$PWD/tools/node24/node_modules/.bin:$PATH
python -m ofsi.viewer.server            # http://127.0.0.1:8780/  (--port N, --no-browser)
# ou : ofsi/viewer/visualiseur.sh
```

Windows (chemins relatifs, Python portable du ZIP si présent dans `python\`, sinon `python` du PATH) :

```bat
ofsi\viewer\VISUALISEUR.bat            :: --port 8781 pour changer de port
python.exe -X utf8 -m ofsi.viewer.server
```

Le dashboard existant (`ofsi/dashboard.py`, `portable-windows/`) n'est pas modifié ; le visualiseur est un serveur séparé (port 8780 par défaut, le dashboard utilise 8765).
`VISUALISEUR.bat` n'est pas dans `portable-windows/` (hors périmètre) : pour l'inclure dans le ZIP, copier `ofsi/viewer/` (déjà dans l'arbre `ofsi/`) et ajouter ce .bat à la racine.

Ensuite : choisir la carte, le nombre de bots, l'agent (checkpoints `runs/*/ckpt_latest.pt`, SHA-256 vérifié ; ou professeurs scriptés), le décodage (échantillonné = en politique ; glouton), l'enregistrement, puis « Lancer la partie ».

## Architecture

```
navigateur  <-HTTP->  ofsi/viewer/server.py (superviseur, n'importe PAS ofsi.rl2.space)
                          | lit arch.n_players / arch.agg du checkpoint (ofsi.rl2.ckpt, SHA-256 vérifié)
                          | fixe OFSI_OBS / OFSI_N_PLAYERS / OFSI_AGG, puis lance (ou relance si le profil change)
                          v
                      ofsi/viewer/worker.py (un processus = un profil d'observation) + live.py (boucle de jeu)
                          | OFEnvProc (ofsi/client.py) <-JSON-lignes-> adapter/daemon.mts
                          v
                      adapter/viewer.mts : commande `viewer` (op init | frame | audit | owners), LECTURE SEULE
```

* `adapter/viewer.mts` (+ un `case "viewer"` dans `adapter/daemon.mts`) lit l'état du moteur : propriété de chaque tuile (tableau complet `Uint16`, bit 15 = retombées), joueurs (tuiles, troupes, or, or cumulé, commerce navires/trains/piraterie, traître, immunité…), unités (tous types, niveau, vie, cible, construction), alliances, embargos, attaques, désignations. Les changements de tuiles viennent des mises à jour OFFICIELLES du moteur (`packedTileUpdates`, captées en enveloppant le callback du `GameRunner` sans toucher au moteur) ; événements officiels captés de même (conquête/élimination, victoire, alliances, trahison, embargos, dons, messages). Après modification : `rm -rf vendor/openfront-engine/osi && cp -r adapter vendor/openfront-engine/osi` (ou `adapter/sync_adapter.ps1`).
* Le protocole interface : `GET /api/game/snapshot` (état complet), `/terrain`, `/owners` (zlib, `Content-Encoding: deflate`), `/frames?since=N` (deltas : tuiles changées en base64+zlib, unités ajoutées/modifiées/supprimées, lignes joueurs, relations, événements, décision de l'IA et son effet), `/state`, `/audit` ; `POST /start`, `/control` (pause, lecture, vitesse, arrêt).
* Rendu : `ImageData` de la carte entière (résolution complète, World = 2 130 048 tuiles, World4000 = 8 487 200), mise à jour incrémentale par rectangle sale, `drawImage` mis à l'échelle ; frontières (zoom ≥ 4), unités et étiquettes sur un second canvas. Niveaux de détail : RENDU uniquement (certains types d'unités masqués à très faible zoom) ; les données et les règles du jeu ne sont jamais simplifiées.

## Interface

Survol (infobulle) de chaque pays et de chaque unité ; molette = zoom au curseur, glisser = déplacer, clic = sélection (onglet « Sélection », bouton « Suivre cette entité ») ; case « Suivre l'IA » (active par défaut : la caméra suit le barycentre du territoire de l'agent) ; lecture/pause, vitesses ×0,5 à ×64 et maximum (×1 = 10 ticks de jeu par seconde réelle) ; couches (bâtiments, bateaux, missiles, trains, noms). Onglets : Pays (classement, jusqu'à 150 lignes affichées), IA (décisions réelles : type, cible, fraction/troupes, intent envoyé au moteur, log-prob/valeur/entropie du réseau, effet observé sur les tuiles/troupes/or et récompense), Événements, Entités (comptes du moteur), Sélection, Mesures (FPS, temps de dessin, etc.). Bandeau : tick, phase, seuil de victoire réel du moteur (`percentageTilesOwnedToWinTenths`) et progression du meilleur joueur ; victoire affichée seulement quand le moteur la confirme.

## Enregistrement pour l'apprentissage (désactivé par défaut)

Option « Enregistrement » du formulaire (`record` = `off` | `train` | `eval`).

| mode | dossier | rôle dans le manifeste |
| --- | --- | --- |
| `train` | `data/live/<run_id>/` | `"role":"train"` |
| `eval` | `data/live_eval/<run_id>/` | `"role":"eval"`, JAMAIS lu par les scripts d'entraînement ; `record.guard` refuse (`PermissionError`) toute écriture eval → `data/live/` (chemins résolus, `..` inclus), et train → `data/live_eval/` |

Contenu : `shard_0_0000.npz` au format de `ofsi/rl2/collect_v2.py` (observations `build_obs` compactées par `pack`, actions types/ptrs/params, masques, `reward` de `ofsi/rl2/vecenv2.py`, `ret` actualisé γ=0,997, `ep`, `step`, `win`, `last`) + clés supplémentaires `logp`, `value`, `entropy`, `has_logp` ; lisible par `ofsi.rl2.pretrain.Data("data/live/<run>/shard_*.npz")` (processus lancé avec le même `OFSI_OBS`). `manifest.json` : rôle, **type de trajectoire**, profil d'observation (`obs_profile`, `n_players`, `s_dim`, `agg`), agent (chemin, SHA-256, architecture, mise à jour, git du checkpoint, git du dépôt), configuration complète de la partie (aussi la config moteur complète), graine, règle de récompense, résultat et nombre de décisions, `truncated`.

Types de trajectoire (ne jamais les mélanger) :
* `on_policy` : checkpoint, actions échantillonnées ; `logp` = log-probabilité de comportement (valide pour un ratio PPO) ;
* `off_policy_greedy` : checkpoint, décodage glouton ; `logp` n'est PAS la probabilité de comportement ;
* `off_policy_teacher` : professeur/aléatoire ; `logp` = NaN, `has_logp` = 0.

Limites : les observations sont stockées en float16 (comme `collect_v2`) : la log-prob ré-évaluée sur les observations relues diffère de celle enregistrée de ~1e-2 ; une partie = un épisode (`ep` unique par run) ; une trajectoire interrompue par « Arrêter » est écrite avec `truncated: true` ; une partie lancée depuis le visualiseur utilise UN agent contre bots/nations (comme `Session`), pas de ligue multi-agents.

## Données indisponibles dans le moteur (affichées comme telles)

* population/travailleurs par pays, production détaillée, revenu instantané : non exposés ; le « revenu observé » est la variation de l'or cumulé (`goldEarned`) sur ≥ 5 s de jeu, « indisponible » avant ;
* points de vie : seulement pour les unités qui en ont ; troupes d'une unité : seulement transports/navires concernés ;
* événements antérieurs au tick 1 : le visualiseur s'initialise juste après le reset (un tick déjà joué pour l'état initial de `Session.start`) ;
* au plus 400 événements par image ; le dépassement est compté (`eventsDropped`) ;
* `game.unitCount(type)` du moteur compte les NIVEAUX (améliorations) ; le visualiseur affiche le nombre d'unités actives et le test vérifie `somme des niveaux == unitCount`.

## Tests (voir le rapport de session pour les résultats chiffrés)

```bash
python -m ofsi.viewer.test_coherence --map Onion --bots 30 --agent teacher2 --samples 6   # (1) API vs moteur, égalité exacte
python -m ofsi.viewer.test_coherence --map World --bots 100 --samples 8 --interval 5
python -m ofsi.viewer.test_ui functional                       # (2) Playwright : canvas, survol, zoom, sélection suivie, 0 erreur JS
python -m ofsi.viewer.test_ui perf World 100                   # (3) FPS / latence de rendu (navigateur headless, sans GPU)
python -m ofsi.viewer.test_record                              # (4) relecture par pretrain.Data, log-prob ré-évaluée, récompense == VecEnv2 ; (5) mode évaluation
python -m ofsi.viewer.test_profiles                            # profils v2/v3 lus dans le checkpoint
```

Les tests utilisent `/opt/node22` + Playwright (`NODE_PATH=/opt/node22/lib/node_modules`) ; un seul moteur à la fois ; les dossiers `data/live*/` créés sont supprimés à la fin.

## Limitations connues

* Mesures de rendu faites en Chromium headless sans GPU (rendu logiciel) ; sur GPU réel elles ne peuvent qu'être meilleures, mais ce n'est pas mesuré ici.
* Un seul client de visualisation testé à la fois ; pas de rejeu arrière (seules les ~900 dernières images sont gardées pour rattraper un client en retard ; au-delà, resynchronisation complète).
* Les graines/cartes sont celles du moteur ; aucune « vitesse du jeu » du moteur n'est modifiée : la vitesse est un simple rythme d'affichage entre deux pas.
* Aucun checkpoint v3 entraîné n'existe encore dans `runs/` ; le chemin v3 est testé avec un checkpoint de TEST à poids aléatoires (dimensions uniquement).

## Verification independante (superviseur)
Rejoues par le superviseur apres le rapport du sous-agent, avec `export PYTHONPATH=$PWD` (necessaire pour lancer les scripts de test directement) :
- `ofsi/viewer/test_coherence.py` : 21 verifications, 0 echec (2 echantillons en cours de partie, rejeu des images == etat final).
- `ofsi/viewer/test_profiles.py` : 10/10.
Non reverifies par le superviseur : tests Playwright (24/24 annonces), mesures de rendu (logiciel headless, sans GPU), enregistrement (22/22). Non testes : Windows, GPU reel, 400 bots, plusieurs clients.
