# E2 / STR-088 §B–§C : faits moteur (SAM, MIRV, bombes), instrumentation par événement, fin de partie

Date : 2026-12-05. Branche `main-vl3jm6`. Auteur : sous-agent Opus indépendant. **Statut** : faits moteur = OBSERVÉS dans le code vendored (lecture seule, `vendor/openfront-engine/packages/…`, commit identique à celui de sel78/H6) ; test mécanique = scénario de TEST déterministe ; rejeux = RÉTROSPECTIFS sur graines 78 M déjà consommées (diagnostic, jamais confirmation) ; aucune amélioration revendiquée. Pré-enregistrement : `docs/PREREGISTRATION_E2.md`.

Légende : **OBSERVÉ** (lu dans le code ou un fichier), **MESURÉ** (compté par un script versionné), **ESTIMÉ**, **HYPOTHÈSE**. Chemins moteur relatifs à `vendor/openfront-engine/packages/`.

---

## 1. Faits moteur (OBSERVÉ)

### 1.1 SAM (lanceur de missiles sol-air)
| point | règle | fichier:ligne |
|---|---|---|
| coût | `min(3 M, (n+1) × 1,5 M)` où n = min(unités possédées en **niveaux**, unités construites **y compris améliorations**) : 1,5 M le premier, puis **3 M par SAM ou par niveau** | `engine/src/configuration/EngineConfig.ts:384-388`, `:449-468` ; `engine/src/game/PlayerImpl.ts:553-567` (unitsOwned), `:1520-1525` (upgradeUnit compte une construction) |
| construction | 300 ticks (30 s) ; instantané seulement avec `instantBuild` (scénario de test) | `engine-lib/src/configuration/Config.ts:23`, `:235-241` |
| placement | sur une tuile **à soi** ; tuile effective = 1re tuile valide dans un rayon 15 autour du point demandé (`validStructureSpawnTiles`) ; aucune contrainte de frontière | `engine/src/game/PlayerImpl.ts:1642-1647`, `:1738-1790` |
| portée | `150 − 480/(niveau+5)` : niv. 1 = 70, 2 ≈ 81,4, 3 = 90, 5 = 102, max 150 ; amélioration progressive sur 45 ticks | `engine-lib/src/configuration/Config.ts:440-447` ; `engine/src/configuration/EngineConfig.ts:710-731` |
| tirs / rechargement | file de missiles = **niveau** ; chaque tir occupe un emplacement **90 ticks** ; une amélioration ajoute un emplacement… déjà en rechargement | `engine/src/game/UnitImpl.ts:565-587`, `:745-763` ; `engine-lib/src/configuration/Config.ts:168-170` ; `engine/src/execution/SAMLauncherExecution.ts:371-383` |
| détection | unités `AtomBomb`, `HydrogenBomb`, `MIRVWarhead` à ≤ 4 × 150 tuiles, non visées par un autre SAM, d'un joueur non ami | `engine/src/execution/SAMLauncherExecution.ts:205-223`, `:265-309` |
| interception | point de la trajectoire à portée **dynamique** du SAM, à ≤ 150 tuiles du départ ou de l'arrivée (`isTargetableAt`), atteignable à vitesse 12 ; sinon interception au-dessus du point d'impact si celui-ci est à portée ; priorité H (+70 001), proximité, urgence | `SAMLauncherExecution.ts:96-194`, `:225-263` ; vitesse `EngineConfig.ts:733-735` ; portée de ciblage 150 `:706-708` |
| effet | le missile détruit la bombe à l'arrivée (`target.delete`) ; la bombe arrivée avec un missile SAM à ≤ 12 tuiles ne détone pas | `engine/src/execution/SAMMissileExecution.ts:82-111` ; `NukeExecution.ts:284-304` |
| **MIRV** | **le porteur MIRV n'est jamais interceptable** (liste blanche A, H, ogive) ; seules les ogives le sont | `SAMMissileExecution.ts:62-73` |
| capture | un SAM (comme ville, port, silo, usine) sur une tuile conquise est **capturé** (sauf poste de défense, détruit) | `engine/src/execution/PlayerExecution.ts:60-79` |

### 1.2 Projectiles
| projectile | coût | vitesse | rayon (intérieur / extérieur) | particularités | fichier:ligne |
|---|---|---|---|---|---|
| bombe A | 750 k | 10 | 12 / 30 | 1 projectile ; interceptable | `EngineConfig.ts:363-364`, `:689-700` ; `engine-lib/…/Config.ts:419-432` |
| bombe H | 5 M | 10 | 80 / 100 | 1 projectile ; interceptable, priorisée par les SAM | idem |
| MIRV | **25 M + 15 M × MIRV déjà lancés dans la partie (tous joueurs)** | 15 (porteur) | — | porteur non interceptable ; vise une tuile **possédée** ; à 20–11 ticks de la séparation tire jusqu'à **350 cibles** sur les tuiles **du joueur visé** dans un rayon **1 500**, espacement ≥ 55 ; rompt l'alliance et relation −100 au lancement | `EngineConfig.ts:59`, `:367-376` ; `MIRVExecution.ts:43-45`, `:114-185`, `:197-238`, `:364-398`, `PlayerImpl.ts:1619-1623` |
| ogive MIRV | 0 | 22 (+0 à 4) | 12 / 18 | départ du point de séparation, attente 0–15 ticks : les ~350 ogives tombent en ≈ 15–20 ticks | `MIRVExecution.ts:285-308` ; `Config.ts:421-422` |

Détonation (A, H, ogive) : chaque tuile du rayon est retirée à son propriétaire (`relinquish`) et marquée **retombées** (pas d'eau : `waterNukes` absent de la configuration de l'adaptateur) ; pertes de troupes par tuile (A/H : `5 × troupes / tuiles` ; ogive : jusqu'à 500 × (1 − e^(−2·excès)) au-delà de 3 % du max) ; toute structure à moins du rayon extérieur est détruite. `NukeExecution.ts:377-505` ; `EngineConfig.ts:738-755` ; `GameImpl.ts:348-357` ; `engine/src/configuration/EngineConfig.ts:175-177`. Lancement : silo prêt (non en rechargement 90 ticks, non en construction) le plus proche, **aucune limite de portée**, interdit pendant l'immunité d'apparition (`PlayerImpl.ts:1653-1703`).

### 1.3 Règle de victoire et dénominateurs
- FFA : vainqueur = plus grand nombre de tuiles dès que `tuiles × 1 000 > (terre − retombées) × seuil_dixièmes` ; seuil 800, overtime : −20 dixièmes par minute entière après 30 min (`engine/src/execution/WinCheckExecution.ts:80-160` ; `engine-lib/…/Config.ts:74`, `:81-85`, `:296-316`) ; limite dure 170 min.
- **Deux dénominateurs différents** : la victoire divise par la terre **hors retombées** ; la règle MIRV « déni de victoire » des nations divise par la terre **totale** (retombées comprises) (`NationMIRVBehavior.ts:209-212`, `:332-338`). Les retombées baissent donc le seuil effectif de victoire sans changer le seuil de déni.

### 1.4 Ciblage MIRV des nations (Medium) — `engine/src/execution/nation/NationMIRVBehavior.ts`
Appelé à chaque « tick d'attaque » de la nation (`NationExecution.ts:239-270`, ligne 263). Conditions préalables (`:260-274`) : MIRV non désactivé, **≥ 1 silo**, **or ≥ coût du MIRV** (25 M + 15 M × lancés), puis **hésitation 1/4** (`random.chance(4)` → abandon, `:193-207`). Cibles, dans l'ordre (`:276-300`) :
1. **riposte** : un joueur dont un MIRV en vol vise une tuile de cette nation (`:322-330`, `:443-456`) ;
2. **déni de victoire** : un joueur avec **tuiles × 100 ≥ terre TOTALE × 65** (Medium ; 75/55/40 en Easy/Hard/Impossible), le plus gros d'abord (`:213-227`, `:332-376`) ;
3. **anti-rouleau-compresseur** : le joueur ayant le plus de **niveaux de villes** (`unitCount` = somme des niveaux, `PlayerImpl.ts:532-552`), s'il en a **> 10** et **≥ 1,5 ×** le second (tous joueurs, bots compris, dans le classement ; cible non bot) (`:229-258`, `:378-405`) ;
4. rival frontalier (Hard/Impossible seulement, `:407-424`).
Filtre `isWorthMirving` (`:303-319`) : pas de MIRV d'**aucune** nation sur cette cible depuis **300 ticks** (`:427-435`, carte partagée `nationMirvTargets`) ; cible assez grande (≥ 0,1 × (coût MIRV / coût H) × π × 100² tuiles ≈ 15 708 tuiles au premier MIRV, plus ensuite) ; **fuite estimée ≥ 10 %** (Medium) : ogives estimées = min(350, max(1, tuiles/2 000)), 40 tuiles échantillonnées, chaque SAM tire au plus son niveau (`:35-40`, `:50-122`). Visée : centre du territoire (`:459-471`).
Les nations visent aussi le **meneur** avec des bombes A/H si sa part de la terre hors retombées > 50 % (« couronne »), ou s'il est ≥ 3 × le second et en avance de > 30 points (60 sans frontière commune) (`NationNukeBehavior.ts:66`, `:698-760` ; `NationUtils.ts:160-205`) ; en Medium, un point visé avec un SAM de la cible à ≤ 50 tuiles a un score −1 (évité) (`NationNukeBehavior.ts:1060-1071`).

### 1.5 Ce que l'agent peut réellement faire (adaptateur, `ofsi/rl2`)
| action | disponibilité (masque) | réalité / limite | fichier:ligne |
|---|---|---|---|
| `BUILD_SAM Launcher` | si or ≥ coût ; pointeur sur ≤ 16 tuiles **échantillonnées** sur mon territoire (pas de 1 tuile sur len/160, 16 premières valides) | placement contraint à l'échantillon ; aucun candidat « près des villes » | `ofsi/rl2/space.py:165-166` ; `adapter/state2.mts:75-86`, `:134-160` ; `ofsi/rl2/env2.py:76-80` |
| `UPGRADE` (SAM) | candidats = mes unités améliorables avec coût exact | OK | `adapter/state2.mts:89-98` ; `space.py:167-168` |
| `NUKE_Hydrogen Bomb`, `NUKE_MIRV` | si ≥ 1 silo et or ≥ coût du type | **la banque de cibles est construite pour la bombe A** (et seulement si or ≥ coût A), réutilisée pour H et MIRV ; cibles = les **16 premières structures ennemies non alliées dans l'ordre de `players()`**, pas les plus pertinentes ; aucune zone ni joueur choisi librement | `ofsi/rl2/env2.py:82` ; `adapter/state2.mts:100-115` ; `space.py:169-170`, `:257` |
| défense anti-MIRV | aucune autre que les SAM | le moteur n'offre pas d'action « intercepter le porteur » | §1.1 |
| observation | mes unités (types, niveaux, positions), tuiles/troupes des 64 joueurs listés + résumé, seuil et terre hors retombées | **ni les villes/SAM/silos des autres, ni les MIRV/bombes en vol, ni l'or des nations** ; la terre totale n'est observable que comme maximum de la terre hors retombées (début de partie) | `adapter/state2.mts:19-66` |
| professeur v5 | aucune règle SAM/H/MIRV ; bombe A sur le plus gros propriétaire de la banque si or > 2,5 M ; villes sans plafond (3 + tuiles/3 500) ; amélioration la moins chère dès 400 k d'or | « 0 SAM construit » est vrai, mais l'agent **possède des SAM capturés** (11–25 niveaux dans les rejeux) | `ofsi/rl2/teacher_v2.py:89-108` ; `teacher_v5.py` |

**Disponibilité ≠ effet** : un SAM construit intercepte ≤ niveau projectiles par 90 ticks dans sa zone ; contre un MIRV de 200–350 ogives il en arrête une fraction proportionnelle aux niveaux couvrant les points d'impact (§2) ; il dissuade les bombes A/H des nations Medium à ≤ 50 tuiles ; il ne dissuade un MIRV Medium que si la fuite estimée tombe sous 10 %.

---

## 2. Test mécanique déterministe (MESURÉ, scénario de test)

`ofsi/rl2/e2_mechanics.py` → `reports/e2/mecanique.json` (7,4 s). Iceland, 2 agents pilotés, 0 bot, 0 nation, `infiniteGold/infiniteTroops/instantBuild` (**scénario de test uniquement**). État S0 (cible 79 229 tuiles) sauvegardé ; chaque condition repart de S0 (`restore`). La référence jouée deux fois est **identique**.

| condition | SAM (niveaux avant tir) | ogives | interceptées | tuiles retirées à la cible |
|---|---|---|---|---|
| MIRV, sans SAM (×2, identiques) | 0 | 38 | 0 | 25 399 |
| MIRV, 1 SAM niv. 1 au point visé | 1 | 39 | 1 | 24 920 |
| MIRV, 5 SAM niv. 1 | 5 | 39 | 5 | 21 964 |
| MIRV, 5 SAM niv. 5 | 25 | 40 | 20 | 13 791 |
| MIRV, 10 SAM niv. 5 groupés | 50 | 40 | 24 | 10 576 |
| MIRV, 10 SAM niv. 5 répartis sur le territoire | 50 | 40 | 31 | 6 011 |
| bombe A / H, sans SAM | 0 | 1 | 0 | 989 / 8 239 |
| bombe A / H, 1 SAM niv. 1 à 1,4 tuile | 1 | 1 | 1 / 1 | 0 / 0 |
| bombe A / H, 1 SAM niv. 1 à **378** tuiles (hors portée, contrôle négatif) | 1 | 1 | 0 / 0 | détonées |

Lecture : **≤ 1 ogive par niveau couvrant, par MIRV** ; le rendement baisse avec le recouvrement des zones ; une bombe isolée est arrêtée par un seul SAM à portée. Sur un meneur (200–350 ogives) l'effet de quelques dizaines de niveaux est une fraction (§3).

---

## 3. Instrumentation par événement (OPT-IN, défaut désactivé)

- `adapter/nukeevents.mts` : enveloppes de méthodes du moteur qui appellent l'original **sans changer arguments ni résultat** puis **lisent** l'état (aucun aléatoire partagé, aucune écriture d'état) : `MirvExecution.tick/spawnWarheadsWithWait`, `NukeExecution.tick/detonate/cancel`, `PlayerImpl.relinquish` (comptage des tuiles retirées pendant une détonation), `SAMMissileExecution.tick` (interception attribuée au propriétaire du SAM), `WinCheckExecution.tick` (meneur, rang, échantillons, vainqueur, tous les 10 ticks).
- Événements (`<dir>/ev_<pid>.jsonl`) : `mirv_lancement` (tick, lanceur, cible avec tuiles/or/troupes/villes/SAM, point visé, silo, **drapeaux des règles** riposte / déni (part de terre totale) / rouleau (villes cible, top, second) et règle probable, **fuite estimée par la fonction du moteur** `mirvLeakShare`, contexte global : terre, retombées, seuil, meneur, second) ; `mirv_separation` (ogives) ; `mirv_bilan` (ogives, détonées, interceptées par joueur, tuiles retirées par joueur, troupes de la cible avant/après, villes avant/après, ticks du premier/dernier impact) ; `bombe_lancement`/`bombe_issue` (A/H) ; `meneur` (changement de meneur) ; `rang_agent` (changements dans le top 5 et mort) ; `echantillon` (tous les 100 ticks : agent tuiles/troupes/max/or/or gagné cumulé/rang/villes/SAM/silos/attaques entrantes et 3 plus gros attaquants, meneur, second, seuil, retombées, villes top/second) ; `vainqueur` (identité, part hors retombées, seuil, rang de l'agent).
- Activation : `OFSI_DAEMON=<…>/osi/daemon_e2.mts` **et** `OFSI_NUKE_EVENTS_DIR=<chemin ABSOLU>`. Sans la variable, `daemon_e2.mts` n'installe rien et charge `daemon.mts` inchangé ; `daemon.mts` n'importe pas l'instrumentation (test). Un chemin relatif est refusé (le démon tourne dans `vendor/openfront-engine`).
- **`vendor/openfront-engine/osi` n'a pas été modifié** (H6 l'utilise). `perf/e2_overlay.sh` crée une copie de l'adaptateur **hors de vendor** (liens symboliques vers le moteur) ; le pipeline E2 l'utilise. À synchroniser vers `vendor/…/osi` seulement après H6, si souhaité.
- Python : `ofsi/rl2/e2_events.py` (lecture, tables MIRV/bombes appariées **par identifiant d'unité**, épisodes de meneur, résumé), `ofsi/rl2/e2_eval.py` (rejeu rétrospectif avec contrôle d'identité, ou évaluation prospective E2 : graines 92 M imposées, ≤ 2 travailleurs par défaut), `ofsi/rl2/e2_endgame.py` (§C), `ofsi/rl2/e2_verdict.py` (plan figé).
- Tests : `PYTHONPATH=. python ofsi/rl2/test_e2_events.py` (32/32 : constantes des règles recopiées == moteur, faits moteur de ce document, défaut désactivé, fonctions pures, garde-fous) ; `test_teacher_e2.py` (13/13) ; `e2_verdict.py --selftest`.
- **Incident (consigné)** : un premier lancement passait un chemin relatif ; le démon a créé `vendor/openfront-engine/reports/e2/…` (3 fichiers d'événements, parties interrompues après < 1 min). Le dossier, créé uniquement par ce lancement, a été supprimé ; le garde-fou « chemin absolu » a été ajouté. Aucun fichier suivi de vendor n'a été touché (`git status` du moteur inchangé).

## 4. Rejeux instrumentés (RÉTROSPECTIFS, sel78) — identité et faits par événement

`ofsi/rl2/e2_eval.py --replay` (nice 15, ≤ 2 travailleurs, pendant H6) ; résultats `reports/e2/replay_sel78/*.jsonl`, journaux bruts `*.events/`. Parties complètes jouées par ce sous-agent : **4** (v5 natif bg78000096, bg78000125, bg78000163 ; `e2` mode none bg78000163) (plus 3 démarrages interrompus < 1 min, §3 incident ; le rejeu it3 bg78000096 prévu a été annulé avant démarrage pour économiser le calcul, voir §4.3).

### 4.1 Identité (MESURÉ)
- Les 3 rejeux v5 instrumentés reproduisent **exactement** sel78 sur les 9 champs comparés (fin, victoire, survie, tick, décisions, `tuiles_hist`, tuiles finales, rang, part) : l'instrumentation est sans effet sur la partie.
- `e2:{"e2_mode": "none"}` (TeacherV5E2) sur bg78000163 reproduit **exactement** la partie v5 de sel78 sur les mêmes 9 champs, et son **journal d'événements est identique octet pour octet** à celui du rejeu v5 (`cmp`) : le bras témoin d'E2 = v5, et l'instrumentation est elle-même déterministe.
- **Défaut trouvé par cette validation et corrigé** : en mode none, le compteur de déclenchements « fantômes » n'était pas incrémenté (retour anticipé) ; le témoin de bg78000163 affichait donc 0 déclenchement alors que v5 y mène avec ≥ 25 %. Correction : comptage avant le retour (`teacher_e2.py`), test ajouté (`test_teacher_e2.py`, 14/14). Ce compteur sert à la sélection pré-enregistrée des graines des bras : sans la correction, aucune graine n'aurait été sélectionnée (le contrôle de déterminisme du verdict ne l'aurait pas détecté).

### 4.2 MIRV reçus par v5, appariés par identifiant d'unité (MESURÉ, n = 3 parties, rétrospectif)
| graine | tick | part de la terre TOTALE | niveaux de villes agent / second | règle | SAM de l'agent (niv.) | fuite estimée (moteur) | ogives | interceptées (dont par l'agent) | tuiles retirées à l'agent | troupes agent avant → après | villes avant → après |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 096 | 13 015 | 30,9 % | 79 / 51 | rouleau-compresseur | 12 | 0,958 | 197 | 21 (11) | 108 818 | 5,09 M → 0,77 M | 79 → 62 |
| 096 | 15 125 | 32,9 % | 129 / 86 | rouleau-compresseur | 13 | 0,936 | 259 | 22 (14) | 125 436 | 10,2 M → 1,32 M | 129 → 79 |
| 096 | 16 995 | 40,7 % | 184 / 119 | rouleau-compresseur | 21 | 0,945 | 285 | 26 (20) | 146 999 | 21,3 M → 2,55 M | 184 → 132 |
| 096 | 22 627 | 43,7 % | 214 / 114 | rouleau-compresseur | 43 | 0,864 | 315 | 51 (43) | 137 859 | 56,7 M → 13,4 M | 214 → 165 |
| 163 | 17 048 | 63,4 % | 251 / 162 | rouleau-compresseur | 25 | 0,954 | 350 | 30 (25) | 215 665 | 37,0 M → 2,68 M | 251 → 137 |
| 125 | 17 681 | 56,7 % | 239 / 32 | rouleau-compresseur | 31 | 0,957 | 335 | 40 (31) | 191 936 | 63,5 M → 6,35 M | 239 → 130 |
| 125 | 19 811 | 38,3 % | 134 / 51 | rouleau-compresseur | 20 | 0,950 | 322 | 32 (20) | 146 785 | 32,8 M → 1,84 M | 134 → 78 |

Lecture : **toutes** les frappes MIRV identifiées sur l'agent relèvent de la règle **anti-rouleau-compresseur** (niveaux de villes ≥ 1,5 × le second), aucune du « déni de victoire » (part de terre totale < 65 % à chaque fois). Arithmétique complémentaire sur les 24 rejeux de suivi STR-087 (échantillonnés toutes les 5 décisions) : **aucun agent n'a atteint 65 % de la terre totale** (max 64,3 %, v5 bg78000153 ; it3 bg78000096 : 62,3 %, l'exemple « 64 % » du rapport STR-087 est 64 % de la terre **hors retombées**) ; les agents ne lancent jamais de MIRV (pas de riposte possible) et la règle « rival » n'existe pas en Medium : dans ces 24 parties, tout MIRV dirigé sur l'agent ne pouvait venir que de la règle des villes (sauf pic > 65 % entre deux échantillons, non observé). Chaque MIRV retire 109–216 k tuiles, 76–94 % des troupes et 21–46 % des niveaux de villes de l’agent. Les SAM que possède l'agent sont **capturés** (v5 n'en construit pas) et interceptent 11–43 ogives sur 197–350 (43 avec 43 niveaux : ≈ 1 ogive par niveau, comme le test mécanique).

### 4.3 Bombes A/H des nations sur l'agent (MESURÉ)
bg78000125 : 18 A et 17 H détonées, 32 A et 54 H interceptées ; bg78000096 : 12 A et 14 H détonées, **28 A et 52 H interceptées** (SAM capturés de l'agent et SAM voisins), 2 H non résolues à la fin ; bg78000163 : 12 A et 8 H détonées, 6 A et 27 H interceptées. Contre des projectiles isolés, les SAM sont donc réellement efficaces ; contre le MIRV, marginalement.

### 4.4 Comment la domination est perdue (MESURÉ, 2 parties, descriptif)
- **bg78000163 (v5, finit 2e)** : meneur de 13 710 à 19 490 (max 774 603 tuiles, 65,1 % de la terre hors retombées) ; MIRV « rouleau-compresseur » à 17 048 (troupes 37,0 M → 2,7 M ; villes 251 → 137, donc troupes max réduites) ; à 19 210, une attaque terrestre d'une NATION de 13,1 M troupes est en cours ; à 20 210 l'agent a perdu ≈ 250 k tuiles et la nation **qui a tiré le MIRV** mène, puis gagne à 21 650 avec 69,0 % hors retombées (seuil 69,0 %). Séquence : MIRV → effondrement des troupes → invasion terrestre → victoire du tireur.
- **bg78000096 (v5, gagne)** : deux épisodes de tête interrompus chacun dans les 300 s suivant un MIRV (fin à 15 200 et 17 060, nouveau meneur NATION), reconquête, 4e MIRV à 22 627 encaissé, victoire à 26 910 avec 51,4 % hors retombées (seuil 51,0 %).
- **bg78000125 (v5, finit 2e)** : meneur dès 10 310 ; **plafonne à 61,9 % de la terre hors retombées de 13 200 à 17 200** (seuil encore à 80 % : l'overtime ne commence qu'après 30 min) ; MIRV à 17 681 (villes 239 contre 32 au second) puis 19 811 ; reste meneur jusqu'à 27 990, à 43–49 % pendant la baisse du seuil, puis est dépassé par une NATION qui gagne à 28 410 avec 47,0 % hors retombées (seuil 46,0 %). Lecture (HYPOTHÈSE) : sans les deux MIRV, 61,9 % aurait franchi le seuil descendant vers 61 % (≈ 39–40 min).
- Dans les 24 rejeux de suivi (approximation, toutes les 5 décisions) : 24 épisodes de tête avec ≥ 30 % de la terre hors retombées, 15 perdus avant la fin, **tous au profit d'une NATION** (`reports/e2/fin_de_partie.json`, `leadership_suivi_rejeux`).

---

## 5. §C — Fin de partie et survie résiduelle (RÉTROSPECTIF, EXPLORATOIRE ; `ofsi/rl2/e2_endgame.py` → `reports/e2/fin_de_partie.json`)

### 5.1 Perte du leadership vs mort précoce (CALCULÉ sur sel78, 45 parties par cellule)
| cellule | agent | victoires | domination perdue (max ≥ 40 % terre, final ≤ 60 % du max) | survie autre | mort précoce (< 300 déc.) | mort tardive |
|---|---|---|---|---|---|---|
| NA-20 | v5 / it2b / it3 | 15 / 13 / 8 | 4 / 7 / 9 | 18 / 10 / 20 | 2 / 7 / 0 | 6 / 8 / 8 |
| NA-100 | v5 / it2b / it3 | 13 / 7 / 3 | 5 / 3 / 5 | 19 / 20 / 16 | 1 / 4 / **9** | 7 / 11 / 12 |
| Europe-20 | v5 / it2b / it3 | 14 / 11 / 14 | 9 / 11 / 8 | 16 / 8 / 12 | 1 / 2 / 4 | 5 / 13 / 7 |
| Europe-100 | v5 / it2b / it3 | 14 / 17 / 14 | 4 / 13 / 9 | 20 / 5 / 9 | 1 / 2 / 3 | 6 / 8 / 10 |

Deux phénomènes distincts : (a) **NA-100 : morts précoces d'it3** (9 contre 1 pour v5), liées surtout à la position d'apparition (STR-087 §4, E1/E3) ; (b) **domination perdue** commune aux trois agents (NA 9–14 sur 90, Europe 13–24 sur 90), qui relève de la fin de partie (§4.4, E2).

### 5.2 Morts : réserve et pression à état comparable
- Fenêtre `fin_trace` (14 dernières décisions, sel78, NA) : attaquants **exclusivement NATION** ; réserve (troupes/max) au début de la fenêtre, médiane : v5 0,85 (NA-20) / 0,81 (NA-100), it3 0,86 / 0,71, it2b 0,79 / 0,63 ; **troupes totales de l'attaquant le plus fort / mes troupes**, médiane : 14 à 84 × (it3 NA-100 : 21 ×, q75 57 ×). L'agent ne meurt pas « à vide » : il est submergé par une nation 20 à 80 fois plus forte.
- **État comparable** (24 rejeux de suivi STR-087 ; 25 lignes dans les 20 décisions précédant 5 morts, dont 14 appariées à des lignes de parties non mourantes à tuiles ×0,5–×2 et décision ± 100) : réserve **0,949 contre 0,952** (identique) ; troupes des voisins / mes troupes **13,6 × contre 7,2 ×** ; nations voisines 2 contre 1 ; alliés 5,5 contre 5. **Résultat négatif pour l'hypothèse « manque de réserve »** à état comparable ; la différence observée porte sur la **taille des voisins** (n très petit : 5 morts, descriptif seulement). Hypothèse non testée : choix de cibles/quantités face à des voisins plus gros ; aucun contrefactuel ici.

### 5.3 Quand et pourquoi la domination est perdue
Voir §4.4 : dans les trois parties instrumentées, 5 des 6 fins d'épisodes de tête importants de v5 suivent de moins de 300 s un MIRV « rouleau-compresseur » (la 6e, en 125, survient 8 000 ticks après le dernier MIRV, pendant la baisse du seuil) ; le mécanisme mesuré est MIRV → −76 à −94 % de troupes et −21 à −46 % de niveaux de villes → invasion terrestre d'une nation (13 M de troupes en 163) → la nation (souvent celle qui a tiré) prend la tête. Dans les 24 rejeux de suivi, 15 des 24 épisodes ≥ 30 % sont perdus, **tous au profit d'une NATION**. Le vainqueur, quand ce n'est pas l'agent, est une NATION (163 : 69,0 % hors retombées au seuil 69,0 % ; 096 : l'agent gagne à 51,4 % au seuil 51,0 % après 4 MIRV).

### 5.4 Limites (§C)
Rétrospectif sur graines consommées ; 3 parties instrumentées complètes pour v5 (+ 1 témoin e2 identique), aucune pour les élèves (rejeu it3 annulé : l'exemple it3 bg78000096 est déjà couvert arithmétiquement, 62,3 % de la terre totale < 65 %) ; état comparable grossier (pas de contrôle de la géographie) ; aucune intervention sur instantané (prévue par STR-088 §C « interventions individuelles par snapshot fidèle », non faite ici : E2 la remplace par une comparaison prospective appariée où les bras sont identiques jusqu'au déclenchement).

## 6. Ce qui reste inconnu
- L'**effet causal** de `hold` (moins de MIRV mais moins de troupes max) sur la victoire : c'est la question d'E2 (pré-enregistrée).
- La part des niveaux de villes de l'agent **capturés** (non construits) : l'instrumentation ne la distingue pas ; si elle domine, `hold` ne freine pas la règle des villes (mécanisme concurrent consigné dans le pré-enregistrement).
- La fréquence de déclenchement du bras (part de graines où l'agent mène avec ≥ 25 % de la terre) sur le bloc 92 M : non mesurée (estimée 50–70 % sur NA/Europe à partir des classes ci-dessus).
- Le comportement des élèves face à ces règles (aucune partie élève instrumentée).
