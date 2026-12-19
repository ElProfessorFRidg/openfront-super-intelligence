# Matrice des mécaniques (P0, audit R&D STR-075/076)

Date : 2026-12-03. Moteur épinglé : `vendor/openfront-engine` (commit db8bf7c4), lu en lecture seule. Cette matrice comble l'absence signalée par `PROOF_MATRIX.md:66`.
Chemins abrégés : **E/** = `vendor/openfront-engine/packages/engine/src/`, **L/** = `vendor/openfront-engine/packages/engine-lib/src/`, **space** = `ofsi/rl2/space.py` (masques lignes 144-177, décodage 240-271).

## Étiquettes (une par colonne, jamais déduites l'une de l'autre)

- **Règle** : `exact` = préconditions et effets lus dans le code épinglé (fichier:ligne cités) ; `observé` = connu seulement par des mesures ; `manquant` = ni lu ni mesuré.
- **Exercice** : `exact` = un test ou une mesure ciblée vérifie l'exécution ET l'effet moteur dans des conditions normales (sans overrides) ; `observé` = vu exécuté/accepté dans des données (ledger, audit sous overrides `infiniteGold`/`instantBuild`, rejeux), sans test ciblé de l'effet ; `manquant` = aucune preuve.
- **Usage sel74** [M] : nombre d'ordres émis hors apparition sur 108 parties (v5 / e08 corrigé), source `reports/ofal_lite/C_couverture_sel74.json` ; « acc. » = acceptés selon le proxy du ledger (crédit d'état dans 3 décisions, pas un retour du moteur).
- « Audit » = `docs/AUDIT_ACTIONS.md` (une partie Europe 20, overrides de TEST, 3 injections par type) : prouve l'exécutabilité technique, pas l'usage utile.

Rien ici ne revendique une maîtrise : au mieux, le niveau (a) « techniquement exécutable » ou (b) « utilisé » de la compétence d'intégrité §6.

## 1. Or et économie

| Mécanique | Règle moteur (préconditions → effets) | Interface (masque / action) | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Revenu passif d'or | `goldAdditionRate` E/configuration/EngineConfig.ts:678-687 (base 100 par tick, 50 pour les bots, × `goldMultiplierFor` ; appliqué à chaque tick avec la croissance des troupes, E/execution/PlayerExecution.ts:99-102) | non actionnable ; or dans l'observation (`self.gold`) | — | `docs/DIAGNOSTIC_REVENUS.md` §1 (décomposition par source sur rejeux) | exact | observé |
| Dépense (achat) | `canBuildUnitType` E/game/PlayerImpl.ts:1473-1488 : type non désactivé, or ≥ coût, joueur vivant ; débit à la construction ; `removeGold` PlayerImpl.ts:1380 | masque BUILD_* : `gold ≥ costs[k]` (space:153-154), coûts fournis par le moteur | voir §4 | ledger (débit d'or crédité à un seul achat : `test_ledger_attribution.py::test_two_purchases_one_debit`) — test du LEDGER, pas du moteur | exact | observé |
| Coûts évolutifs | E/configuration/EngineConfig.ts:350-408, `costWrapper` 449 : City min(1 M, 2ⁿ·125 k) ; Port et Factory min(1 M, 2ⁿ·125 k) (comptés ensemble) ; Defense Post min(250 k, (n+1)·50 k) ; SAM min(3 M, (n+1)·1,5 M) ; Silo 1 M ; Warship min(1 M, (n+1)·250 k) ; Atom 750 k ; Hydrogen 5 M ; MIRV base + 15 M par MIRV lancé | coûts lus par `costs` à chaque décision | — | aucun test de la formule (les coûts sont lus au moteur, pas recalculés) | exact | manquant |
| Don d'or | `canDonateGold` PlayerImpl.ts:1100 ; E/execution/DonateGoldExecution.ts:45-99 ; délai `donateCooldown` EngineConfig.ts:473 (100 ticks) | DONATE_GOLD si `gold > 0` et `canDonateGold` (space:173) ; fraction de l'or (decode) | v5 0 / e08 4 | audit (accepté, overrides) | exact | observé |

## 2. Commerce maritime, ports, trains

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Navires de commerce | génération par port : `tradeShipSpawnRate` EngineConfig.ts:314 ; E/execution/PortExecution.ts:38, 69, 93-98, 118-127 (choix d'un port partenaire) ; partenaire exige `canTrade` PlayerImpl.ts:1248 (aucun embargo dans un sens ou l'autre) ; paiement `tradeShipGold` EngineConfig.ts:279 à l'arrivée (E/execution/TradeShipExecution.ts:102, 215-216) | non actionnable directement ; contrôlé par BUILD_Port, UPGRADE (port), EMBARGO_* | — | DIAGNOSTIC_REVENUS §2-3 (fréquence des paiements, partenaires) ; scanner E3 (port sans navire) : e08 ancien 21/63 séries, e08 corrigé 1/25, v5 0/15 [M] | exact | observé |
| Embargo ciblé | E/execution/EmbargoExecution.ts:23-36 ; `addEmbargo` PlayerImpl.ts (après 1260) ; embargo temporaire `temporaryEmbargoDuration` EngineConfig.ts:505 | EMBARGO_ON si `canEmbargo` et pas déjà embargo ; EMBARGO_OFF si `embargoedByMe` (space:175) | ON 0 / 0 ; OFF 0 / 10 (10 acc.) | audit 3/3 chacun (overrides) | exact | observé |
| Embargo total | `canEmbargoAll` PlayerImpl.ts:1217 : délai `embargoAllCooldown` (EngineConfig.ts:476, 100 ticks) et au moins un joueur non bot, hors équipe, non allié ; E/execution/EmbargoAllExecution.ts:18-20 | EMBARGO_ALL_ON et _OFF si `canEmbargoAll` (space:176) | ON 0 / 2 (0 acc. attribuable) ; OFF 0 / 0 | acceptation non observable individuellement (audit) ; effet mesuré via `embargoedByMe` dans les shards (scanner F auto-embargo, `reports/ofal_lite/shards.json`) | exact | observé |
| Trains | `trainSpawnRate` EngineConfig.ts:224 ; `trainGold` 247 ; E/game/TrainStation.ts:26-48 ; E/execution/TrainStationExecution.ts:61-74 ; portée `trainStationMaxRange` L/configuration/Config.ts:202 (110) | non actionnable ; contrôlé par BUILD_Factory / City / Port (stations) | Factory v5 580 / e08 385 | DIAGNOSTIC_REVENUS §2 (revenu des trains par rejeu) | exact | observé |
| Commerce terrestre hors trains | **manquant** : aucune autre source de commerce terrestre identifiée dans cette lecture | — | — | — | manquant | manquant |

## 3. Bateaux de transport et marine

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Transport (débarquement) | E/game/TransportShipUtils.ts:6-32 : nombre de transports < `boatMaxNumber` (3), cible ni à moi ni non attaquable, rivage atteignable par l'eau ; E/execution/TransportShipExecution.ts:69-139 | BOAT si troupes > 5 000, `boats < boatsMax` et candidats `boat` (space:157) — seuils 2 000/5 000 = choix d'interface, pas du moteur | v5 8 845 (2 160 acc.) / e08 6 919 (1 834 acc., journal l. 1320) | `ofsi/test_naval.py` (invasion d'une autre masse, Onion) ; suivi des transports : `test_escort.py naval` ; identité du suivi en v3 : `reports/ofal_lite/naval_track_identity.json` (IDENTIQUE, 3 transports, 0 arrivée) | exact | exact (Onion) / observé (cartes réelles) |
| Retraite de transport | E/execution/BoatRetreatExecution.ts:21-36 : transport à moi trouvé par id → `isRetreating = true` (sinon avertissement, sans effet) | CANCEL_BOAT si j'ai un transport (space:170) ; id = n-ième transport de `st.units` | v5 0 / e08 3 (0 acc.) | audit 0/3 « rejeté ou sans effet » ; critère du ledger = baisse du nombre de transports dans la fenêtre (`action_ledger.py:75`), alors que le moteur garde le transport pendant le retour : **critère probablement inadapté** [H], voir registre R-11 | exact | manquant |
| Navire de guerre (construction) | `warshipSpawn` PlayerImpl.ts:1715 : tuile d'eau reliée à un de mes ports | BUILD_Warship si un port et `gold ≥ cost` (space:162) | 0 / 0 | audit (accepté, overrides) | exact | observé (overrides) |
| Navire de guerre (comportement) | E/execution/WarshipExecution.ts:131-250 : cible transports/navires de guerre ennemis, chasse aux navires de commerce, patrouille ; portées EngineConfig.ts:760 (100) et 764 (130) | aucune action directe (automatique) | — | `test_escort.py` (issues navales) | exact | observé |
| Déplacement de navires | E/execution/MoveWarshipExecution.ts:20-39 | MOVE_WARSHIPS si ≥ 1 navire (space:163) : tous mes navires vers une tuile `warship` ; MOVE_WARSHIPS_N seulement en v4+escorte | 0 / 0 ; **jamais légal** dans les shards DAgger [M] | `test_escort.py` (MOVE_WARSHIPS_N 28/28, overrides) ; audit | exact | observé (overrides) |

## 4. Constructions et améliorations

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Placement | `canBuild` PlayerImpl.ts:1601 ; `validStructureSpawnTiles` 1749 (ma tuile, rayon 15) ; `portSpawn` 1705 (rivage) ; durées de construction L/configuration/Config.ts:205-260 (Port 50, Silo 100, Defense Post 50, City/Factory 20 ticks) ; E/execution/ConstructionExecution.ts:70-121 | tuiles candidates fournies par le moteur (16 par type), masque `gold ≥ coût` | — | `ofsi/test_build.py` (City construite, Onion) | exact | exact (City) |
| City | +`cityTroopIncrease` 250 000 troupes max par niveau (L/…/Config.ts:162, troopCap 344-358) ; station de train | BUILD_City | v5 13 456 (12 960 acc.) / e08 10 215 (9 867 acc.) | test_build ; ledger | exact | exact |
| Port | voir §2 | BUILD_Port | 333 / 381 | audit 24/24 (overrides) ; ledger | exact | observé |
| Factory | station de train (§2) | BUILD_Factory | 580 / 385 | audit 40/42 (overrides) ; ledger | exact | observé |
| Defense Post | bonus ×5 (mag) / ×3 (coût de tuile) dans la portée `defensePostRange` 30 (EngineConfig.ts:153-157, 539-540 ; L/…/Config.ts:175) | BUILD_Defense Post | 2 736 / 1 991 | audit 36/47 (overrides) ; effet défensif : **aucune mesure** | exact | observé (construction) / manquant (effet) |
| Amélioration | `canUpgradeUnit` PlayerImpl.ts:1507 (type améliorable : Port, Silo, SAM, City, Factory — Config.ts:205-260 ; or ≥ coût) ; `upgradeUnit` 1520 ; E/execution/UpgradeStructureExecution.ts:25-48 | UPGRADE si candidat `upgrade` et `gold ≥ cost[0]` (space:159-160) | 1 116 / 220 | audit 298/300 (overrides) ; ledger (niveau augmenté, `action_ledger.py:73`) | exact | observé |
| Suppression d'unité | E/execution/DeleteUnitExecution.ts:30-73 : unité à moi et active, **sur ma tuile ET sur terre**, pas pendant l'apparition, `canDeleteUnit` (délai `deleteUnitCooldown` 300 ticks, L/…/Config.ts:279 ; PlayerImpl.ts:1206) | DELETE_UNIT pour toute unité sauf Transport/Trade Ship/Train (space:170) : **le masque ignore le délai** (exposé par `adapter/state2.mts:64`, non lu par le masque) **et la condition « sur terre »** (navires de guerre) | 0 / 13 (0 acc.) | audit 0/3 ; ledger 0/13 [M] | exact | manquant |

## 5. Troupes et attaques

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Croissance et plafond | `troopCap` L/…/Config.ts:344-358 : max = 2·(tuiles^0,6·1000 + 50 000) + 250 000·Σ niveaux de villes (≈ 102 000 à 1 tuile sans ville) ; `troopIncreaseRate` 385 : (10 + troupes^0,73/4)·(1 − troupes/max), ×0,5 pour les bots | non actionnable ; troupes et max observés | — | E1 [M] : à 1 tuile, la réserve atteint 0,98–1,0 du max (bg74000008 : 101 911/102 000) | exact | observé |
| Attaque terrestre | E/execution/AttackExecution.ts:74-138 ; `canAttackPlayer` PlayerImpl.ts:1931, `canAttack` 1942 | ATTACK_NEUTRAL si troupes > 2 000 (**sans vérifier qu'une terre neutre est adjacente**) ; ATTACK_PLAYER si troupes > 2 000 et cible frontalière, attaquable, non alliée (space:155-156) ; fraction des troupes ACTUELLES (decode) | AN 17 105 / 13 110 ; AP 16 958 / 16 547 | test_ledger_attribution (attribution) ; audit AP 82/82, AN 23/56 ; « efficaces » des attaques **non attribuable** (scanner D, registre R-12) | exact | observé |
| Retraite d'attaque | E/execution/RetreatExecution.ts:20-40 (`orderRetreat` puis `executeRetreat` après un délai) | CANCEL_ATTACK si attaque sortante non en retraite (space:169) | 0 / 0 | audit 3/3 (overrides) | exact | observé (overrides) |
| Don de troupes | `canDonateTroops` PlayerImpl.ts:1130 ; E/execution/DonateTroopExecution.ts | DONATE_TROOPS si troupes > 0 et `canDonateTroops` (space:174) | 0 / 1 | audit (accepté, overrides) | exact | observé |
| Apparition | E/execution/SpawnExecution.ts:53-103 | SPAWN seul légal en phase d'apparition (space:147-148) ; avec MASKSTOP=0, les sous-actions 2-3 sont tirées parmi les 32 types (`model.py:157`) | 1 par partie | scanner A [M] (0 extra pour v5 et e08 corrigé ; 2 extras pour e08 ancien et les benchmarks neuronaux pré-MASKSTOP) ; `test_maskstop.py` | exact | exact |

## 6. Alliances et diplomatie

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Demande / acceptation | `canSendAllianceRequest` PlayerImpl.ts:828 ; E/execution/alliance/AllianceRequestExecution.ts:27-75 (accepte une demande entrante du destinataire) ; délai `allianceRequestCooldown` EngineConfig.ts:502 (300) ; durée `allianceDuration` L/…/Config.ts:285 (3 000) | ALLY_REQUEST si `canAlly` ou demande entrante (space:171) | 9 782 / 8 472 | **acceptation non attribuable** par ordre (scanner D : 100 %) ; audit : « non observable individuellement » | exact | manquant |
| Refus | E/execution/alliance/AllianceRejectExecution.ts | ALLY_REJECT si demande entrante | 0 / 0 | aucune | exact (fichier lu) | manquant |
| Prolongation | E/execution/alliance/AllianceExtensionExecution.ts:18-56 | ALLY_EXTEND si allié (space:172) | 0 / 0 hors apparition ; 8 tentatives non décodables à l'apparition (traces150) | aucune | exact | manquant |
| Rupture | E/execution/alliance/BreakAllianceExecution.ts:22-46 ; `traitorDuration` L/…/Config.ts:108 | ALLY_BREAK si `canBreak` | 0 / 0 | audit (accepté, overrides) | exact | observé (overrides) |
| Cible désignée | `canTarget` PlayerImpl.ts:1004 ; E/execution/TargetPlayerExecution.ts:22-37 ; `targetDuration`/`targetCooldown` EngineConfig.ts:496/499 | TARGET_PLAYER si `canTarget` | 0 / 0 | non observable (audit) | exact | manquant |
| Emoji | E/execution/EmojiExecution.ts | EMOJI si `canEmoji` ; index `EMOJI_IDX[param]` | 0 / 1 (1 exception de décodage : bg74000061) | audit (non observable) | exact | manquant |

## 7. Défenses, missiles et interceptions

| Mécanique | Règle moteur | Interface | Usage sel74 | Preuve d'exercice | Règle | Exercice |
|---|---|---|---|---|---|---|
| Silo | 1 M d'or ; construction 100 ticks ; recharge `SiloCooldown` 90 (L/…/Config.ts:171) ; E/execution/MissileSiloExecution.ts:41 | BUILD_Missile Silo | 4 / 1 | audit 9/10 (overrides) | exact | observé |
| Bombe atomique | `nukeSpawn` PlayerImpl.ts:1653 (pas pendant l'immunité d'apparition ; silo prêt hors recharge) ; E/execution/NukeExecution.ts:210-267 (`silo.launch`) | NUKE_Atom Bomb si silo et or ≥ coût (space:161) ; tuiles `nuke` | 189 (179 acc.) / 131 (57 acc.) | audit (unité en vol observée) ; **effet sur la cible non mesuré** | exact | observé (lancement) / manquant (effet) |
| Bombe H | idem, 5 M | NUKE_Hydrogen Bomb ; mêmes tuiles candidates que l'Atom | 0 / 0 | audit 1/3 | exact | manquant |
| MIRV | E/execution/MIRVExecution.ts:131 ; coût croissant (+15 M par MIRV lancé) | NUKE_MIRV ; **jamais légal** dans les shards DAgger [M] | 0 / 0 | audit 0/3 ; `perf/ticks_replay_diff.sh` scripté (identité, pas usage) | exact | manquant |
| SAM | E/execution/SAMLauncherExecution.ts:271, 374-404 : intercepte Atom, Hydrogen et ogives MIRV ; recharge `SAMCooldown` 90 (L/…/Config.ts:168) | BUILD_SAM Launcher | 0 / 0 (vu en F3 : SAM observés sans ordre accepté, probablement capturés [H]) | audit 3/3 (overrides) ; interception : **aucune mesure** | exact | observé (construction) / manquant (interception) |

## 8. Ce que cette matrice ne couvre pas

- Règles lues mais non revues ligne à ligne pour cette matrice : ordre exact des exécutions dans un tick, RNG, terrain modifié (bombes à eau), conditions de victoire, horloge « doomsday » (désactivée par défaut, L/…/Config.ts:36), modes d'équipe.
- « exact » en colonne Exercice ne vaut que pour la situation testée (souvent Onion, peu de bots) ; aucun test n'établit l'usage UTILE d'une mécanique (niveau c) ni sa maîtrise (niveau d).
- Les comptes sel74 portent sur 108 parties de sélection (graines bg74000001–108 consommées) ; ils décrivent l'usage, pas la compétence.
- Écarts masque/moteur identifiés à la lecture (à tester, non corrigés ici) : DELETE_UNIT (délai et « sur terre » ignorés), ATTACK_NEUTRAL (pas de condition de terre neutre adjacente), BOAT/ATTACK (seuils 2 000/5 000 propres à l'interface), CANCEL_BOAT (critère d'acceptation du ledger).
