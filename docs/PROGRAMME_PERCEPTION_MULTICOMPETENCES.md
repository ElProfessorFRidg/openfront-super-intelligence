# Programme perception riche et intelligence multi-compétences (STR-089 / STR-090) — lot 1

Date : 2026-12-05. Sous-agent Opus, worktree isolé, branche `perception-v5-programme` (issue de `main-vl3jm6@70763ea`), **non poussée**.
Matrice machine : `reports/programme_perception/matrice.json`. Prototype : profil pré-apparition **sv5** (`OFSI_SPAWNVIEW=v5`, OPT-IN).

Étiquettes : **MESURÉ** (exécuté ici, fichier cité) · **VÉRIFIÉ** (code lu à la ligne citée ou test relancé ici) · **RAPPORTÉ** (document du dépôt, non refait) · **ESTIMÉ** (planification, non mesuré) · **HYPOTHÈSE**.
Niveaux de compétence (skill d'intégrité §6) : a exécutable · b utilisée · c utilisée utilement (effet mesuré) · d maîtrise. **Aucune ligne de la matrice n'atteint d ; aucun gain n'est revendiqué dans ce lot.**

---

## 0. Résumé

1. **Rien de nouveau n'est entraîné.** Aucun checkpoint au profil v4, v4+escorte ou sv5 n'existe (VÉRIFIÉ : aucun script `perf/` ne lance `OFSI_OBS=v4`). Les seuls modèles entraînés sont des généralistes v3 (it3 `c36498f1…`, it2b `611f4274…`, PPO u782 `52ebc4e4…`). Aucun spécialiste, aucune tête experte, aucun routeur n'a été entraîné (PROOF_MATRIX §21, VÉRIFIÉ au code).
2. **Découverte de ce lot (MESURÉ)** : au tick où le pipeline actuel décide l'apparition (tick 1), **aucun joueur n'est encore visible** ; les 100 bots apparaissent au tick 2 et les nations aux ticks 3–5 (NorthAmerica-100 : 0 → 100 bots → 70 → 71 nations ; fin de la phase d'apparition au tick 202 si l'agent n'apparaît pas). L'agent décide donc au moment le plus pauvre en information, avant même que la carte des voisins existe ; même une perception parfaite au tick 1 ne verrait que la carte statique.
3. **Prototype sv5 livré (couverture TECHNIQUE seulement)** : carte statique non vide avant apparition, relief/côtes/lacs/océan, connectivité maritime par masse terrestre, et pour chaque candidat : terre et territoires visibles par type (NATION / BOT / HUMAN) dans 5 fenêtres (25–400 tuiles), joueurs visibles par fenêtre, plus proche voisin visible par type, distance **par chemin terrestre** au territoire visible le plus proche, aire neutre accessible par chemin terrestre (profondeurs 25–200), aire **non disputée** (plus proche de moi que de tout territoire visible), répartition directionnelle, parts **inconnues** (annoncés mais pas encore apparus) distinctes de zéro. Tests : oracle indépendant, fuite, permutation, non-régression v2/v3/v4 — tous PASS (§4.3). Coût : 0,4–1,3 s par partie (une fois), < 1 % du temps d'une partie (MESURÉ §4.4).
4. **Retards/écarts signalés** (§3) : PROOF_MATRIX en retard sur l'escorte (dit « non exprimable » alors que `MOVE_WARSHIPS_N` existe et est testé) ; v4 présenté comme base géographique alors qu'il est **nul à l'apparition** ; identité de l'attaquant jetée ; une seule vue locale ; décodeur sans attention candidat↔région.
5. **Priorités** (§6) : H6 est terminé (NON CONFIRMÉE, PPO pire qu'it2b, Holm p = 0,013, RAPPORTÉ) ; E1/E3 tourne depuis 21:25 UTC. Recommandation : **laisser E1/E3 au moins jusqu'à son point de futilité** (≈ 28 heures-travailleur ESTIMÉ), exécuter en parallèle les lots perception **sans CPU lourd** (intégration modèle opt-in, stockage, jetons positionnés/multi-front), puis arbitrer **E2 (90–130 h ESTIMÉ) vs pilote perception (≈ 225 heures-CPU ESTIMÉ)** — décision du propriétaire, recommandation argumentée : pilote perception avant E2.

---

## 1. Méthode et sources

Relu : notes STR-009, 011, 030, 045, 054, 069, 075, 076, 087, 088, 089, 090 (branche `review/strategy-notes`) ; `docs/PROOF_MATRIX.md` (2026-12-03), `JOURNAL.md`, `PLAN_VISION_ET_INVASION.md`, `NEURAL_LAB_PLAN.md`, `NEURAL_LAB_RERUN.md`, `E1E3_PREPARATION.md`, `PREREGISTRATION_E1E3.md`, `PREREGISTRATION_E2.md`, `ACADEMIE_PROFESSEURS.md` ; code `ofsi/rl2/{space,model,env2,teacher_v5,spawn_decode}.py`, `adapter/{views4,escort,state2,daemon}.mts`, moteur (`NationExecution.ts`, `SpawnExecution.ts`, `TribeSpawner.ts`, `GameRunner.ts`, lecture seule). Chaque cellule de la matrice porte un niveau V (vérifié ici) / R (rapporté) / A (absent après recherche). La PROOF_MATRIX n'a **pas** été recopiée : chaque statut a été confronté au code ; les écarts sont listés au §3.

Contraintes respectées : aucune modification de `/home/user/openfront-super-intelligence` (moteur utilisé via une ferme de liens symboliques en lecture seule dans le worktree, `vendor/` et `tools/` ignorés par git) ; aucune partie complète ; `nice -n 15`, un seul processus moteur à la fois ; aucun checkpoint, politique PPO ou bras H6/E1/E2/E3 touché.

---

## 2. Matrice par compétence (résumé ; détail, références et niveaux : `matrice.json`)

| Compétence | Proposé | Code | Test tech. | Données | Modèle entraîné | Éval. locale | Parties complètes | Intégré | Gain | Blocage → test de déblocage |
|---|---|---|---|---|---|---|---|---|---|---|
| Spawn (choix) | 011, 045, 088A, 089/090 | OUI (banque 3 valeurs, `space.py:144`) | OUI (12/12 + 12/12 relancés) | états v5 (règle masse+tirage) | généralistes it3/it2b/u782 | 750 états : argmax, entropie 0,9995 (R) | share e07 p = 0,039 EXPLORATOIRE ; **E1/E3 en cours** | OUI (argmax) | aucun confirmé | tête aveugle à la géographie → verdict E1/E3 puis rollouts STR-045 |
| Perception pré-spawn | 011, 045, 054, 089/090 | **sv5 (ce lot), opt-in** ; avant : rien | OUI (§4.3) | NON | NON | NON | NON | NON | — | encodeur sv5 + données + étiquettes → bras C (§7) |
| Expansion neutre | 009, 030, 069 | PARTIEL : **aucune direction exprimable** (`space.py:251`) | exécutable (R) | imitation v5 | généraliste | NON | indirect | OUI | aucun mesuré | scénario Forge « deux directions » |
| Attaque terrestre / cibles / quantités | 002, 030, 057 | OUI ; jetons joueurs **sans position** (`space.py:84-91`) | OUI (R) | imitation + DAgger | généraliste | causal local −2,35 (R) | généraliste | OUI | professeur v5 > v2 survie p = 8,8e-5 (heuristique, pas réseau) | sonde de position des joueurs → jetons positionnés |
| Défense / récupération / multi-front | 030, 054, 069, 088C | PARTIEL : 1 vue locale (`env2.py:28-36`), attaquant anonyme (`space.py:120`) | E2 33/33+14/14 (R) | Forge menace/réserve | NON | diagnostic (R) | E2 non lancé | — | **négatif** « réserve avant la mort » 0,949 vs 0,952 | fixture « deux fronts » → vues locales K ≥ 2 |
| Naval / invasion / escorte | 030, 075D, PLAN_VISION | OUI action (escorte opt-in) / PARTIEL perception | 16/16, 13/13, 27/27 (R) | **0 escorte chez v5 et e08** | NON (v4/escorte jamais entraînés) | NON | descriptif (6 919 BOAT, 1 834 acceptations proxy) | NON (opt-in) | aucun | Specialist Lab INVASION, préférences par rollouts |
| Économie / commerce | 030, 069, 087 | OUI actions ; flux adverses absents | OUI (R) | imitation | généraliste | descriptif | profil de règles **négatif** | OUI | négatif (règles) | évaluateur academy + rollouts |
| Diplomatie | 030, 069, 075 | OUI actions ; pas de graphe | OUI (R) | imitation (sur-demande d'alliances) | modèle adverse non branché | Brier 0,169 → 0,055 (R) | tendance négative | NON | aucun | fixture « alliances inversées » |
| Structures / A/H/MIRV/SAM | 002, 088B | OUI actions ; banque nucléaire construite pour Atom seulement (`env2.py:89`) | OUI (R) | aucun agent n'émet SAM/H/MIRV | NON | mécanisme : SAM vs MIRV **rejeté** (R) | E2 non lancé | OUI | négatif (mécanisme) | verdict E2 |
| Adaptation adversaire | 010, 056, 069, 075 | PARTIEL (`oppmodel.py`, `adapt.py`) | PARTIEL | modèle adverse | modèle adverse seulement | prédiction | auto-jeu ancien non reproductible | NON | aucun | ablation mémoire courte |
| Fin de partie / domination | 055, 069, 087, 088C | PARTIEL (seuil de victoire dans `self`) | OUI (R) | 24 rejeux | NON | 15/46 v5, 19/50 it3 ont dépassé 40 % puis perdu (R) | E2 « hold » non lancé | — | aucun | verdict E2 ; calibration de la valeur |
| Perception post-spawn | 031, 054, 089/090 | PARTIEL (v4 opt-in) | OUI (27/27 R ; non-régression refaite ici) | **NON** (shards v3 inutilisables) | **NON** | ancien BC seulement (R) | NON | NON | coût ~2–2,6× (micro-banc, R) | bras B (§7) |
| Décodeur / attention | 054, 069, 075, 089/090 | **NON** : requête = `ctx` seul (`model.py:155`), banque = MLP sans attention (`model.py:135-137`), pointeur = q·k (`model.py:172`) | — | — | NON (capacité 6,8 M sans gain, R) | goulot `ctx` 128 (R) | NON | NON | aucun | bras E (§7) |
| Specialist Lab / experts | 009, 030, 069, 075 | squelettes (`academy/`, `neural_lab/forge*.py`) | OUI squelettes (R) | NON | **NON** | NON | NON | NON | profils de règles spécialisés neutres/nuisibles | pilote 1–2 spécialistes (§7, P4) |
| Neural Lab | 071/072, 090 | OUI | OUI (R) | pilote | N.A. | e07 Europe (R) | N.A. | N.A. | défaut n_start corrigé (pas une compétence) | sondes sur it2b/it3/u782 |

Lecture honnête : la couverture **technique** (niveau a) est large ; l'usage (b) existe pour les types imités de v5 (11 types sur 30, RAPPORTÉ) ; l'usage utile (c) n'est mesuré que pour le dimensionnement des troupes du **professeur** ; aucune compétence d'un **réseau** n'est démontrée au-delà de l'imitation.

---

## 3. Retards et écarts trouvés en vérifiant (à corriger dans PROOF_MATRIX/JOURNAL par la session parente)

1. **Escorte** : PROOF_MATRIX §16/§20 (base 23ee51b) dit « escorte NON exprimable / non implémentée ». Faux depuis le 2026-12-03 : `MOVE_WARSHIPS_N` + domaine `warship_dst` (`space.py:21-29, 173, 259`, `adapter/escort.mts:14`), tests ckpt 16/16 et ident 13/13 (JOURNAL). Le bon statut est **a (exécutable, opt-in)**, jamais b/c : aucun réseau entraîné avec, aucun professeur ne l'utilise.
2. **v4 et l'apparition** : PROOF_MATRIX §12 range « obs v4 (grille proportionnelle, vues…) » parmi les preuves de géographie/placement. À l'apparition, v4 est **nul** (`views4.mts:74` renvoie `alive:false`, `space.py:209`) et la grille v3 est nulle (`env2.py:47`, correctif STR-046) : v4 n'apporte **rien** au choix de spawn.
3. **Moment de la décision** (nouveau, MESURÉ §4.1) : tick 1, avant toute apparition adverse. Aucune note STR ne le mentionnait ; c'est une limite de **protocole**, pas seulement d'observation.
4. **Identité de l'attaquant** : fournie par `adapter/state2.mts:27` (`from`), jetée par `space.py:120` (hypothèse H-C de l'audit STR-075/076, toujours vraie).
5. **Jetons joueurs sans position** (`space.py:84-91`) et **une seule vue locale** (`env2.py:28-36`) : les liaisons joueur ↔ front ↔ géographie demandées par STR-089 n'existent ni en v3 ni en v4.
6. **Stockage** : `collect_v2.py:15` ne conserve que les clés listées (float16) ; les clés `sv5_*` ne seraient **pas** stockées par une collecte actuelle (tâche P1 ci-dessous). v4 float16 non compressé ≈ 125 Ko/décision (ESTIMÉ par calcul de forme) contre ≈ 10 Ko compressé en v3 (RAPPORTÉ).
7. **Asia** : traitée comme holdout dans ce lot (consigne). Une mesure de coût seulement a été faite par erreur sur Asia-20 (aucune issue, aucune décision) puis **retirée** de `cout_sv5.json`.

---

## 4. Prototype de perception pré-apparition sv5

### 4.1 Faits moteur qui fixent le contrat (VÉRIFIÉ au code + MESURÉ)
- Bots : `TribeSpawner` crée toutes les `SpawnExecution` à l'initialisation (`GameRunner.ts:265-268`) ; nations : `NationExecution.tick` place la nation **près de la cellule du manifeste (±25)** puis la fait « sauter » périodiquement pendant la phase d'apparition (`NationExecution.ts:150-203, 324-345`).
- Chronologie mesurée (NorthAmerica, 100 bots, profil public, sonde `result()` par tick, aucune décision) : tick 0–1 : 0 joueur ; tick 2 : 100 BOT ; tick 3 : 70 NATION ; tick 5 : 71 ; fin de phase au tick 202. Onion-20 : 3 nations et 20 bots visibles au tick 4 ; World-100 : 70 + 100 ; Europe-100 : 52 + 100 (MESURÉ, `cout_sv5.json`).
- Conséquence : un humain qui attend quelques ticks voit tous les bots et nations ; l'agent, qui décide au tick 1, ne peut rien voir. La position finale des nations peut encore bouger (sauts) jusqu'à la fin de la phase.

### 4.2 Contrat d'information (ce que sv5 lit / ne lit jamais)
- **Lit** : carte statique (terre, praticable, côte, côte océanique, relief plaine/colline/montagne, eau océanique/lac) ; territoires **déjà apparus** (tuiles possédées) et type de leur propriétaire ; tuile d'apparition des joueurs visibles (= centre du territoire affiché) ; effectifs **annoncés** par la configuration publique : nombre de bots configuré, nombre de nations de la carte. Les humains non annoncés → « inconnu ».
- **Ne lit jamais** : RNG, exécutions en attente, positions futures, joueurs non apparus, cellules du manifeste. Exception OPT-IN `OFSI_SPAWNVIEW_PRIOR=1` : canal **séparé** `prior` (cellules des nations du manifeste public, donnée statique de la carte) — **sa légitimité est une décision du propriétaire** (§9) ; désactivé par défaut, testé absent et nul.
- **Inconnu ≠ zéro** : chaque ligne candidate et le vecteur global portent la part inconnue par type (annoncés non visibles / annoncés) ; au tick 1 elle vaut 1 (rien n'est apparu), pas 0.

### 4.3 Implémentation et tests (VÉRIFIÉ, exécutés ici)
- `adapter/spawnview.mts` : `spawnView` (lignes entières par candidat, ordre conservé ; chaque ligne ne dépend que de sa tuile et de l'état visible) et `spawnRaw` (entrées autorisées brutes, pour l'oracle) ; cache statique par carte ; lecture seule. `adapter/daemon.mts` : 2 commandes **ajoutées** (`spawn_view`, `spawn_raw`), aucune commande existante modifiée.
- `ofsi/rl2/spawn_view.py` : profil `OFSI_SPAWNVIEW=v5` (défaut `off`), version `sv5.1` vérifiée à chaque appel ; clés **ajoutées** à l'observation d'apparition : `sv5_cand` [64, 72], `sv5_cmask` [64], `sv5_map` [12, 32, 32] (même réseau de cellules que grid2/views4 V1), `sv5_glob` [14]. `model.py` **non modifié** : PolicyV2 ignore ces clés.
- `ofsi/rl2/env2.py` : crochet opt-in (`:59-65`, `:133-134`). Option `OFSI_SPAWNVIEW_WAIT=k` : décision après k ticks d'apparition, candidats occupés retirés — **change la partie** (bras de protocole distinct), jamais implicite.
- `PYTHONPATH=. python ofsi/rl2/test_spawn_view.py` → **25/25 vérifications PASS, 0 échec, ≈ 25 s** (2026-12-05) :
  - contrat hors moteur (72 caractéristiques nommées ; inconnu ≠ zéro) ;
  - **oracle** : implémentation Python indépendante (BFS/étiquetage numpy) qui ne lit que `spawn_raw` ; 26 lignes candidates (dont bord de carte et eau) et trame 32×32×12 **identiques** aux entiers de l'adaptateur, au tick 0 (personne) et au tick 4 (3 nations + 20 bots ; 24 lignes avec territoires visibles dans les fenêtres et aire disputée non triviale) ;
  - **fuite** : tick 0, deux graines différentes → vues identiques ; part inconnue 1 ; `prior` absent sans opt-in ; Session réutilisée (Pangaea : apparition + 1 décision, puis Onion) → clés sv5 identiques à une Session neuve (analogue STR-046) ;
  - **permutation** : candidats permutés → lignes et caractéristiques permutées à l'identique, trame identique ;
  - **non-régression** : `OFSI_OBS` = v2, v3, v4 : `env2.py` de la base `70763ea` vs courant sv5 OFF vs sv5 ON : toutes les clés existantes (sha256 par clé) et l'**empreinte du snapshot complet du moteur** identiques à l'apparition, après apparition et après une décision ; sv5 ON n'ajoute que les 4 clés, à l'apparition seulement ;
  - **WAIT=4** : joueurs visibles [3, 20, 0] à la décision ; tuile choisie acceptée par le moteur (spawnTile identique).
- Autres tests relancés ici : `test_spawn_decode.py` 12/12 OK ; `OFSI_OBS=v3 test_str048_spawn.py` 12/12 PASS.

### 4.4 Coût (MESURÉ, machine partagée avec E1/E3, `nice 15`, `reports/programme_perception/cout_sv5.json`)
| Carte (bots) | W×H | 1er appel (statique inclus) | appel suivant (joueurs visibles) | Python | JSON |
|---|---|---|---|---|---|
| NorthAmerica (100) | 2800×1448 | 967 ms | 592 ms | 1,1 ms | 47 Ko |
| Europe (100) | 2904×1672 | 1 264 ms | 621 ms | 1,0 ms | 51 Ko |
| World (100) | 2064×1032 | 665 ms | 405 ms | 1,0 ms | 45 Ko |
| Onion (20) | 512×512 | — | 218 ms | 1,7 ms | 65 Ko |
Une fois par partie : < 1 % d'une partie NA (≈ 226 s RAPPORTÉ). Observation float32 ajoutée : 67 704 octets par état d'apparition. Mémoire adaptateur : quelques tableaux `W×H` (≈ 4 M tuiles sur NA ; ESTIMÉ < 100 Mo transitoires, non mesuré).

### 4.5 Couverture technique (MESURÉ, `reports/programme_perception/couverture_sv5.json` ; 8 graines techniques non numériques par carte ; positions seulement, AUCUNE issue)
Parmi les candidats ex æquo de masse maximale (indiscernables pour la banque historique sauf par x/y : médiane 33,5 NA, 27 Europe, 22,5 World), sv5 donne des vecteurs tous distincts et des plages larges :
- tick 1 (personne) : aire neutre accessible à 100 tuiles de chemin 0,14–0,98 (NA), distance à la côte, part de terre dans la fenêtre — **relief et accessibilité seulement** ;
- tick 5 (tous visibles) : aire non disputée à 100 tuiles 0,02–0,59 (NA), 0,05–0,80 (Europe), 0,005–0,36 (World) ; nations visibles dans la fenêtre ±200 de 0 à ≈ 18 (NA, échelle log).
**Ceci est une quantité d'information exposée, pas une compétence ni un gain** : aucune politique ne lit encore ces entrées.

### 4.6 Limites connues du prototype
Fenêtres carrées (pas des disques) ; distances terrestres en 4-voisinage sans coût de relief ; « non disputé » = Voronoï par chemin terrestre vers les territoires **visibles**, pas une prédiction d'expansion (une estimation de potentiel calibrée contre le moteur reste à faire, STR-090 §2) ; pas de passages étroits explicites (approximés par terre en fenêtre et aire accessible) ; connectivité maritime = masses ≥ 40 tuiles touchant les mêmes eaux (pas de distance maritime) ; nations qui sautent pendant la phase ; candidats occupés avec WAIT : seul le centre est testé (empreinte d'apparition non vérifiée).

---

## 5. Différé / abandonné, dépendances encore bloquantes (tâches **ouvertes**, non terminées)

Différé ou abandonné (sources dans `matrice.json`, clé `differe_abandonne`) : STR-009 (différée), STR-011 (partielle), STR-030 (différée après banque contrefactuelle STR-022), STR-045 (différée), STR-054 (différée : audit des descripteurs avant encodeur), STR-055 (différée), STR-069 (programme sans implémentation), STR-075 (simplifiée : pas de débat entre experts qui voient la même observation), STR-076 (OFAL réduit fait ; OFBP rejeté ; OFGV/OFSD différés). **Abandonné** : recherche en jeu sur snapshot moteur (information cachée). **Négatifs consignés** : profils de règles spécialisés v4, PPO u782 (H6).

| # | Tâche bloquée | Dépendance | Test de déblocage (critère) |
|---|---|---|---|
| T1 | Encodeur sv5 dans PolicyV2 (opt-in, poids neufs, porte fermée = calcul identique) | lot 1 (fait) | test d'identité bit à bit porte fermée (comme `obs_v4.warm_start`) + gradient non nul porte ouverte |
| T2 | Stockage `sv5_*` / v4 compact dans `collect_v2` | T1 | pack/unpack identique ; ≤ 40 Ko/décision compressé (seuil) |
| T3 | Jetons joueurs positionnés + identité de l'attaquant + K vues locales (profil post-spawn « v5p ») | aucune (code) | fixtures « deux fronts », « même jeton, deux géographies », « 100+ bots, menace hors top-k » : rappel des fronts/menaces ≥ 0,9 contre oracle |
| T4 | Étiquettes de valeur de spawn par rollouts (STR-045) | E1/E3 (la position compte-t-elle ?) | regret mesuré du meilleur candidat testé, IC par graine |
| T5 | Décodeur multi-contextes / attention candidat↔jetons | T1/T3 | bras E à paramètres et updates égaux |
| T6 | Spécialistes (spawn, puis invasion ou fin de partie) | T1–T4 ; signal au-delà de v5 | spécialiste > général sur états appariés et abstention correcte |
| T7 | Sondes Neural Lab sur it2b/it3/u782 | aucune (CPU léger) | permutation/ablation de grille et joueurs refaites, IC bootstrap |
| T8 | Direction d'expansion neutre | sémantique moteur à lire | scénario Forge « deux directions » |
| T9 | Correction PROOF_MATRIX (escorte, v4 au spawn) | session parente | relecture |

---

## 6. Ordre de priorité révisé (STR-087/088 vs chantier perception)

Faits : H6 terminé (u782 81/270 vs it2b 109/270, Holm p = 0,013, RAPPORTÉ) → la recette PPO v3 actuelle n'est pas une voie validée ; E1/E3 a démarré (A0 NA1, 21:25 UTC) ; E2 prêt, non lancé.

| Expérience | Coût (heures-travailleur, ESTIMÉ) | Ce qu'elle tranche | Valeur / heure (jugement argumenté) |
|---|---|---|---|
| E1/E3 (en cours) | ≈ 178 (≈ 45 h murales à 4 trav.) ; point de futilité après ≈ 28 | décodage du spawn (gratuit à déployer) ; écart post-spawn à position commune | **haute jusqu'à la futilité** : coût d'infrastructure déjà payé, puissance 0,79–0,94, et le résultat conditionne la valeur de sv5 (si la position ne compte pas à politique fixée, sv5 n'aide pas le spawn seul) |
| E2 | 90–130 | règle « hold » de v5 (signe inconnu) | moyenne : test d'une règle de professeur, ne fait pas progresser la perception ni le réseau |
| Pilote perception (§7, criblage 1 graine/bras) | ≈ 225 heures-CPU | les nouvelles entrées sont-elles apprises et utiles ? | haute **si** G1 (hors ligne, peu coûteux) passe ; sinon on économise ≈ 130 h d'évaluation |
| Lots code T1/T2/T3/T7 | ≈ 0 CPU lourd (T7 : quelques heures-CPU) | prérequis de tout le reste | maximale : à faire pendant E1/E3 |

**Recommandation** : (1) ne pas interrompre E1/E3 ; (2) T1, T2, T3, T7 maintenant (code + tests, CPU léger) ; (3) après E1/E3 (ou dès sa futilité si E1 est arrêtée), lancer la collecte riche commune puis G1 ; (4) placer E2 **après** G1, ou sur un PC autorisé si le worker du propriétaire devient disponible. Partager 4 cœurs (3 E1/E3 + 1 collecte) allongerait E1/E3 d'≈ 33 % (ESTIMÉ) : décision du propriétaire.

---

## 7. Plan chiffré et protocole pré-enregistrable

### 7.1 Lots (ESTIMÉ sauf mention ; machine 4 cœurs, 15 Go RAM, 25 Go disque libres MESURÉ)
| Lot | Contenu | CPU | GPU | RAM | Stockage | Décision de sortie |
|---|---|---|---|---|---|---|
| P0 (fait) | matrice, sv5, tests, couverture | ≈ 0,5 h-CPU (MESURÉ ≈ quelques minutes de moteur) | — | < 1 Go | < 1 Mo | — |
| P1 | T1, T2, T3, T7 (code, fixtures, oracle, sondes) | ≈ 5 h-CPU | — | < 2 Go | < 100 Mo | G0 |
| P2 | collecte riche COMMUNE (v3 + v4 + sv5 + T3) : 60 k décisions v5/DAgger (0,25 CPU-s/décision RAPPORTÉ × 2,3 coût v4 RAPPORTÉ ≈ 10 h-CPU) + 3 000 états d'apparition sv5 (≈ 1,5 s chacun ≈ 1,3 h-CPU) + étiquettes spawn par rollouts courts (4 candidats × 400 graines × horizon 200 décisions ≈ 22 h-CPU, étiquette = croissance, **proxy**) | ≈ 35 h-CPU | — | ≈ 2 Go/travailleur | ≈ 2,5 Go (v4 compressé ~40 Ko/déc., ESTIMÉ) ; ≈ 7,5 Go si float16 non compressé en RAM → chargement paresseux ou uint8 obligatoire | — |
| P3 | entraînement des bras A–E, démarrage à chaud depuis it3, 6 époques (recette it3 ≈ 7 h / 12 époques / 150 k RAPPORTÉ ; facteur v4 ×1,5–2,5 non mesuré) | ≈ 2–3,5 h murales par bras, ≈ 60 h-CPU pour 5 bras | GPU du propriétaire **non validé** (R4/R8) : diviserait ce poste | ≈ 4–8 Go (BC) | 5 × ≈ 30 Mo | G1 |
| P4 | criblage 270 paires/bras (NA, Europe × {20, 100} × 45 + World-100 × 90), ≈ 280 s/partie (NA/Europe RAPPORTÉ ; World non mesuré dans ce régime) | ≈ 21–30 h-travailleur/bras, ≈ 130 h pour 5 bras | — | ≈ 1 Go/travailleur | JSON | G2 |
| P5 | confirmation 540 paires, meilleur bras vs A (+ 2e graine d'entraînement du meilleur) | ≈ 84 h-travailleur + 3 h | — | — | — | G3 |
| P6 | spécialistes (spawn sv5 ; invasion ou fin de partie), distillation, rétention | à chiffrer après G2 | — | — | — | promotion |
**Total pilote P1–P4 ≈ 230 heures-CPU (≈ 58 h murales sur 4 cœurs)**, du même ordre qu'E1/E3 ; P5 ≈ 87 h de plus.

### 7.2 Bras (une collecte riche commune, mêmes états, même nombre d'époques/updates, même démarrage à chaud)
- **A — v3 masqué** : architecture v4+sv5 complète, toutes portes **fermées** (calcul exactement v3, `v4_gate` = 0) ; même nombre de paramètres stockés → contrôle des données et de l'entraînement.
- **B — v4** : vues v4 ouvertes (g1x, reg, loc, naval, boatx).
- **C — B + spawn géographique** : encodeur sv5 (T1) ; sous-bras C-wait (décision après 4 ticks, WAIT=4) **séparé** car il change le protocole de jeu.
- **D — C + graphe / multi-front** : T3 (jetons positionnés, attaquant identifié, K vues locales).
- **E — D + architecture** : décodeur multi-contextes et attention candidat↔jetons (T5), paramètres et updates égalisés (réduire d ou couches si nécessaire) ; analyse additionnelle **à temps de calcul égal** (victoires par heure-CPU, décisions/s).
Décodage : échantillonné (skill §4), graine de décodage `hash`, spawn **argmax et sample rapportés séparément** (leçon E1). Une graine d'entraînement par bras au criblage ; deux pour le bras promu.

### 7.3 Graines (bloc NEUF proposé, vérifié inutilisé : aucune occurrence de 93 000 001+ dans `docs/`, `reports/`)
| Sous-bloc | Usage | Règle |
|---|---|---|
| 93 000 001 – 93 000 270 | criblage G2 (sélection) | consommé par la sélection ; jamais cité comme confirmation |
| 93 100 001 – 93 100 540 | confirmation G3 | intouché jusqu'au plan G3 figé (SHA) |
| 93 500 001 – 93 504 999 | collecte et étiquettes d'entraînement | jamais évalué |
| 93 900 001 – 93 900 020 | validation technique (identités) | issues non interprétées |
Réservés et exclus : 82 000 001+ (final), 90 M (H6), 91 M (E1/E3), 92 M (E2) ; cartes GiantWorldMap, Australia, MiddleEast (finales) ; **Asia = holdout** (exclu de la collecte, du criblage et de la confirmation de ce programme). Les graines techniques non numériques `sv5-tech-*` de ce lot ne recouvrent aucun bloc.

### 7.4 Analyse et seuils GO / NO-GO (à figer dans un plan JSON avec SHA avant tout lancement)
- **G0 technique** (avant collecte) : tests T1–T3 verts ; surcoût d'observation ≤ 5 % du temps mural d'une partie (sv5 : < 1 % MESURÉ ; v4 en partie réelle : **à mesurer**, seuil ≤ ×1,5 décisions/s) ; ≤ 40 Ko/décision stockée. NO-GO → corriger le coût avant de collecter.
- **G1 apprentissage, hors ligne** (sur 93 9xx / états non entraînés, sans partie) : (i) **influence** : interventions réalistes appariées (déplacer des nations visibles vers un candidat, fermer une vue, permuter des fronts) changent la distribution du pointeur/type plus que le contrôle porte fermée (IC 95 % bootstrap de la KL excluant 0) ; (ii) **utilité prédictive** : sonde ou tête auxiliaire prédisant la croissance à 100 décisions : ΔR² ≥ 0,05 vs bras A, IC excluant 0. Échec de (i) → NO-GO parties pour ce bras (les entrées ne sont pas utilisées) → architecture (bras E) d'abord. Une KL élevée seule ne suffit pas (STR-090 §3).
- **G2 criblage** (270 paires, EXPLORATOIRE) : poursuivre un bras si Δvictoires ≥ +5 pts vs A **et** Δsurvie ≥ −3 pts **et** aucune cellule carte × bots < −15 pts ; futilité si Δvictoires ≤ 0 sur les deux critères.
- **G3 confirmation** (540 paires, bras promu vs A, McNemar exact bilatéral, Holm sur victoires et survie) : succès = rejet Holm en faveur sur un critère, l'autre ≥ −5 pts, garde-fou par carte −10 pts. Puissance EXACTE (`ofsi/rl2/power.py`, discordance 0,30) : +10 pts → 0,959 (α = 0,0125) ; +12 → 0,996 ; +8 → 0,918 (α = 0,05) ; à n = 270 seulement : +10 → 0,664 (α = 0,0125) → 270 paires ne sont qu'un criblage.
- Rapporter par carte, nombre de bots, adversaire, position (strates de densité STR-087), durée ; victoire/survie, croissance d50/100/200, rappel des menaces, regret de spawn vs meilleur candidat testé, coût (décisions/s, RAM, stockage). Résultats négatifs publiés au même niveau.

---

## 8. Ce qui n'est PAS fait (et ne doit pas être présenté comme fait)
Aucune donnée sv5/v4 collectée ; aucun modèle entraîné ; aucune politique ne lit sv5 ; aucune partie jouée avec sv5 ; aucune estimation de potentiel calibrée contre le moteur ; perception post-spawn graphe/multi-front non implémentée (T3) ; Neural Lab non étendu ; aucun spécialiste. Le prototype prouve une **couverture technique** (entrées exactes, sans fuite, sans régression) ; ni compétence tactique ni gain stratégique.

## 9. Décisions à prendre (propriétaire / session parente)
1. Ordre E1/E3 → perception P1–P4 → E2 (recommandé) ou autre ; partage des cœurs pendant E1/E3.
2. **Moment de la décision d'apparition** : garder le tick 1 (référence) et tester WAIT=k comme bras distinct ? (un humain peut attendre ; les bras existants restent au tick 1).
3. Légitimité du canal `prior` (cellules des nations du manifeste public) : autorisé comme donnée statique de carte, ou interdit ?
4. Bloc 93 M et sous-blocs (§7.3) ; maintien d'Asia en holdout pour ce programme.
5. Utilisation du GPU du propriétaire pour P3 (non validé, R4/R8).
6. Correction de PROOF_MATRIX §12/§16/§20 (escorte, v4 au spawn) dans la branche principale.

## 10. Reproduire
```
. .venv/bin/activate; export PATH=$PWD/tools/node24/node_modules/.bin:$PATH
PYTHONPATH=. python ofsi/rl2/test_spawn_view.py                    # oracle, fuite, permutation, non-régression v2/v3/v4, WAIT (≈ 30 s, Onion/Pangaea)
PYTHONPATH=. python ofsi/rl2/test_spawn_view.py --bench NorthAmerica:100,Europe:100,World:100 --bench-out reports/programme_perception/cout_sv5.json
PYTHONPATH=. OFSI_SPAWNVIEW=v5 python ofsi/rl2/sv5_coverage.py --n 8 --out reports/programme_perception/couverture_sv5.json
```
(Dans le worktree, le moteur est une ferme de liens symboliques vers `vendor/openfront-engine` du dépôt principal avec `osi/` = copie de `adapter/` ; exporter `TSX_TSCONFIG_PATH=<dépôt principal>/vendor/openfront-engine/tsconfig.json`, sinon le garde `fieldcheck` refuse de démarrer.)
