# D'où vient l'écart d'or entre e08 et v5 ? (2026-12-03)

Statut : **diagnostic**, comptes bruts, aucune statistique inférentielle, aucune conclusion de force. 11 parties de sélection déjà consommées (bg72000002–020 ; aucune graine ≥ 82 000 001 ; cartes Europe et NorthAmerica seulement ; aucune carte réservée). Les parties ont été choisies parce qu'e08 y meurt (voir `DIAGNOSTIC_MORTS_PRECOCES.md`). Niveaux de preuve : **FAIT** (mesuré dans un rejeu fidèle ou lu dans le code du moteur), **INFÉRÉ** (déduit d'un FAIT par un calcul ou une lecture de code, non mesuré directement), **CONTREFACTUEL** (intervention appariée, mêmes graines), **HYPOTHÈSE**.

## Résumé
1. **L'écart d'or est à ≈ 92 % du commerce maritime** (FAIT). À apparition égale (celle d'e08, 11 parties, 200 premières décisions), v5 gagne 43,0 M d'or contre 5,8 M pour e08, soit un écart de 37,2 M : commerce maritime 34,1 M (91,8 %), trains 2,6 M (7,0 %), conquêtes (inférées) 0,45 M (1,2 %), **travail 0 (identique : 3,94 M chacun)**, piraterie 0. Même résultat sur l'apparition de v5 (10 parties) : commerce 90,4 %, trains 8,2 %, conquêtes 1,5 % de l'écart.
2. **Ni les villes ni la population ne rapportent d'or** dans ce moteur (FAIT, code + vérification numérique) : le revenu « travail » est 100 or/tick pour un joueur non bot, indépendant des tuiles, des troupes et des villes. Les villes n'apportent que des troupes max (+250 000 par niveau) et des gares de train. Le manque d'or d'e08 pour construire des villes (coût 125 k, 250 k, 500 k, puis 1 M) est une **conséquence** du revenu commercial nul, pas un choix de construction.
3. **Le commerce d'e08 est nul parce que e08 n'a aucun partenaire commercial** (FAIT). Rapport « partenaires de commerce / joueurs vivants » : 0,43 pour e08, 0,98 pour v5. Nations avec lesquelles le commerce est possible : 9,9 en moyenne pour e08 (0 dans 9 parties sur 11), 53,0 pour v5. Cause directe : **e08 est sous embargo contre toutes les nations de son propre fait** (`embargoedByMe` = 100 % des nations listées dans 9 parties sur 11, dès la première décision de jeu).
4. **L'embargo vient d'un ordre parasite émis à la décision d'apparition** (FAIT, rejeux et sonde) : e08 émet `[SPAWN, EMBARGO_ALL_ON, ALLY_EXTEND]` à sa première décision, dans **90 parties sur 90** (e05, e07 et e08 × 30 parties de sélection, RNG corrigé). v5 n'émet que `[SPAWN]` (0 sur 21 rejeux). Les seuls rejeux d'e08 sans embargo sont les 4 des ids 2 et 4, rejoués avec l'ancien flux RNG « cache froid » : ils ont 48 à 50 nations avec commerce possible, et 2 d'entre eux gagnent du commerce (643 k pour l'id 2 sur l'apparition d'e08, 1 592 k pour l'id 4 sur celle de v5).
5. **Cause probable de cet ordre (INFÉRÉ par lecture de code, non testé directement)** : à l'apparition, le masque de types ne laisse que SPAWN (`space.py:149-152`) ; les 2e et 3e sous-actions (`M_SUB = 3`) sont donc tirées d'une tête de types entièrement masquée (`model.py:150-161`), avec la même graine de décodage dans chaque partie, d'où le même tirage « parasite » à chaque fois. Le professeur v5 n'émet jamais d'embargo (`teacher_v2.py:46-49`). L'ordre est ensuite exécuté tel quel par le moteur.
6. **CONTREFACTUEL** (e08 à sa propre apparition, seul l'ordre SPAWN transmis au moteur ; flux RNG du décodage inchangé ; 11 parties) : revenu par décision **2 957 → 15 489** (v5 : 20 527 sur les mêmes fenêtres, 21 823 sur celles de la partie A). L'embargo explique donc 66 à 71 % de l'écart de revenu par décision ; 29 à 34 % restent inexpliqués (n = 11, variance entre parties très grande).

Ce résultat **change la lecture des diagnostics précédents** (voir § 7) : le « sous-investissement économique » d'e08 est, dans ces 11 parties, un effet aval d'un ordre parasite à l'apparition, qui touche aussi les trois checkpoints évalués.

## 0. Méthode et fidélité
- **Lecture seule** : pilote `ofsi/rl2/diag_revenus.py`, qui appelle `eval_big.play` comme `diag_deaths.py`. Il enveloppe seulement `Session.apply` et copie, après chaque décision, des champs de l'état déjà retourné par le moteur (`adapter/state2.mts` : `goldEarned`, `tradeGold`, `trainGold`, `piracyGold` cumulés ; comptes et niveaux d'unités ; `tradingPartners` ; joueurs listés avec `canTrade`, `embargoesMe`, `embargoedByMe`, `theirRelation`, `border`). Tous les 10 décisions, il interroge le démon par les commandes existantes `result` et `replay_view` (or, tuiles, troupes, ports, villes, usines, navires de commerce de TOUS les joueurs). Aucun fichier de `vendor/`, `runs/`, `data/`, `benchmarks/` n'est modifié.
- **Parties** : les 11 ids des swap (2, 4, 5, 8, 9, 11, 12, 16, 17, 19, 20). 4 rejeux par partie, horizon 400 décisions, fenêtre d'analyse ≤ 200 décisions (comme `DIAGNOSTIC_MORTS_PRECOCES.md` § 3.3) :
  - **A** apparition d'e08 : `e08_own` (rejeu fidèle) et `v5_at_e08` (`swap_v5_at_e08spawn`) ;
  - **B** apparition de v5 : `e08_at_v5` (`swap_e08_at_v5spawn`) et `v5_own` (v5 naturel ; pas de rejeu pour l'id 16) ;
  - ids 2 et 4 (e08) : flux RNG « cache froid » des rejeux d'origine (`OFSI_RNG_LEGACY=1`, comme leurs fichiers `cold`), les autres avec le RNG corrigé.
- **Porte de fidélité : 43 rejeux sur 43** reproduisent exactement (tick, tuiles, troupes, or, unités) les états enregistrés de `reports/diag_morts` sur leur longueur commune (`diag_revenus_gate.py`, `gate.json`). Les appels supplémentaires n'ont donc rien changé aux parties. (Une première passe sans les champs d'embargo, mise de côté, donnait les mêmes états ; deux rejeux `e08_at_v5` (ids 2 et 4) avaient échoué à la porte tant que le drapeau RNG « froid » manquait, puis ont passé.)
- Le contrefactuel (§ 4) est une intervention, pas une lecture seule ; il n'a donc pas de porte de fidélité au-delà de la première décision.
- Moteur officiel : commit `db8bf7c4` (champ `integrite.code.engine_commit` des rejeux). Coût : 43 + 11 rejeux de ≈ 60 s et 90 sondes de 3 s, 2 processus à la fois.

## 1. Formule du revenu dans le moteur officiel (FAIT, code lu en lecture seule)
Fichiers : `vendor/openfront-engine/packages/engine/src/`.
| Source | Code | Formule |
|---|---|---|
| **Travail** | `execution/PlayerExecution.ts:99-105`, `configuration/EngineConfig.ts:678` | `addGold(100)` à CHAQUE tick pour un joueur non bot (50 pour un bot) × `goldMultiplier` (=1). **Aucune dépendance** aux tuiles, troupes, villes. Compté dans `goldWork`. |
| **Navires de commerce** | `execution/TradeShipExecution.ts:185-220`, `EngineConfig.ts:279` | À l'arrivée, `75 000 / (1 + exp(-0,03 (d − 300))) + 50 d` (d = tuiles parcourues) versé **au propriétaire du port source ET au propriétaire du port destination** (`addTradeGold` des deux). 17 k à 470 k par pas de décision payant observés ici. |
| **Création d'un navire** | `execution/PortExecution.ts:60-115`, `EngineConfig.ts:314` | Un port non en construction tire, tous les 10 ticks et par NIVEAU de port, 1 chance sur ≈ 100 / boost² ; le navire exige un **port d'un autre joueur sur la même masse d'eau** dont le propriétaire peut commercer (`tradingPorts`, poids = niveau × (1 + bonus de proximité + bonus d'allié)). Sans partenaire, aucun navire. |
| **Commercer** | `game/PlayerImpl.ts:1248` | `canTrade(autre) = !(autre embargue moi || j'embargue autre) && autre ≠ moi`. Le navire est supprimé si `canTrade` devient faux en route. |
| **Embargo** | `execution/EmbargoAllExecution.ts:14-35`, `AttackExecution.ts:115-121`, `NationExecution.ts:389-410` | `embargo_all start` : embargo manuel (permanent) contre tous les joueurs non bots, non coéquipiers, non alliés **à cet instant**. Attaquer un non-bot : celui-ci m'embargue pour 3 000 ticks. Une nation embargue durablement qui lui est hostile (`relation < -50`, une attaque la fait baisser de 70). |
| **Trains** | `game/TrainStation.ts:25-50`, `EngineConfig.ts:247` | 10 000 à 35 000 par arrêt (self/allié/autre), exige usines et gares (créées autour d'une usine). |
| **Conquête** | `EngineConfig.ts:429`, `game/GameImpl.ts:2015-2036` | À l'élimination d'un bot ou d'une nation, le vainqueur reçoit **tout** l'or du vaincu (la moitié pour un humain). |
| **Piraterie, dons** | `TradeShipExecution.ts:190-200`, `DonateGoldExecution.ts` | Navires capturés ; dons reçus. |
| **Troupes max** | `engine-lib/src/configuration/Config.ts:335-372` | `2 (tuiles^0,6 · 1000 + 50 000) + 250 000 × niveaux de villes`. Il n'y a **pas de variable « population »** distincte des troupes. |
- **Vérification numérique du travail** : sur les 10 836 pas de décision (43 rejeux) sans commerce, train, piraterie ni élimination d'un joueur, le gain du pas vaut exactement `100 × ticks` dans **10 828 cas** ; les 8 écarts sont tous positifs (+6 k à +129 k), sans élimination visible, 6 sur 8 avec une attaque émise (conquête partielle ou don, non tranché ; `summary.json`, `verification_formule_travail`).
- Le travail vaut donc 2 000 or par décision (20 ticks) : 396 k sur 200 décisions, **identique pour les deux agents**. Tout écart vient d'ailleurs.

## 2. Décomposition de l'écart d'or par source (FAITS d'abord)
Source : `reports/diag_revenus/decomposition.json`, `summary.json`, `summary_tables.txt`. « Gagné » = différence de compteurs cumulés du moteur (`goldEarned` toutes sources) sur la fenêtre ; travail = formule × ticks (vérifiée § 1) ; « autres » = `goldEarned − commerce − trains − piraterie − travail`.

| | e08 (apparition d'e08) | v5 (même apparition) | écart | part de l'écart |
|---|---|---|---|---|
| parties / décisions | 11 / 1 971 | 11 / 1 971 | | |
| **commerce maritime** (`tradeGold`, **mesuré**) | 0,93 M | 35,06 M | 34,12 M | **91,8 %** |
| **trains** (`trainGold`, **mesuré**) | 0,14 M | 2,76 M | 2,62 M | 7,0 % |
| piraterie (`piracyGold`, **mesuré**) | 0 | 0 | 0 | 0 |
| travail (formule, **vérifiée**) | 3,94 M | 3,94 M | 0 | 0 |
| autres (résidu, **inféré** : conquêtes + dons) | 0,81 M | 1,26 M | 0,45 M | 1,2 % |
| **total gagné** | 5,83 M | 43,01 M | 37,19 M | |
| par décision | 2 957 | 21 823 | | |
| dépensé (pertes comprises) | 4,66 M | 39,13 M | | |

- **Dépenses exactes** (solde précédent + gain − solde, attribuées à l'unité apparue) : e08 ports 2,00 M, villes 1,38 M, postes de défense 1,15 M, usine 0,13 M ; v5 villes 29,63 M, ports 2,00 M + améliorations de ports 3,25 M, usines 3,75 M, postes 0,50 M. Ces chiffres retrouvent ceux du diagnostic précédent (4,6 M contre 39,5 M, mesurés alors par chutes d'or > 20 k).
- **Apparition de v5 (B, 10 parties, 1 973 décisions)** : e08 6,33 M contre v5 22,64 M (écart 16,30 M) : commerce 1,59 M contre 16,32 M (90,4 %), trains 0,04 M contre 1,37 M (8,2 %), autres 0,76 M contre 1,00 M (1,5 %), travail identique 3,95 M. Par décision : 3 210 contre 11 473.
- **Concentration** : parties avec au moins un paiement de commerce dans la fenêtre : e08 **2 sur 11** (A) et 1 sur 10 (B) ; v5 9 sur 11 et 9 sur 10. Parties avec un revenu de train : e08 1 sur 11, v5 7 sur 11.
- **Conquêtes** (inféré) : 785 750 des 812 850 « autres » d'e08 (A) tombent au pas où un joueur est éliminé (`nOthersAlive` baisse), et 100 % pour v5. Le split conquête/don reste non mesuré. Les conquêtes d'or sont faibles pour les deux agents (≈ 0,4 k par décision pour e08, 0,6 k pour v5).
- **Villes** : e08 émet 9 ordres de ville (1,38 M dépensés), v5 56 (29,6 M). Une ville ne rapporte pas d'or ; elle accroît les troupes max et les gares. e08 ne peut en payer que quelques-unes avec 2 000 or par décision et un coût qui double.
- **Population / troupes** : troupes moyennes 449 k pour e08, 718 k pour v5 (A). Ce n'est pas une source d'or. Le lien « moins de villes → moins de troupes max → réserve plus basse » est plausible (+250 000 de troupes max par niveau de ville) mais n'est pas isolé ici.

### 2.1 Au sein du commerce : fréquence des paiements, pas montant (FAIT)
| (apparition d'e08) | e08 | v5 |
|---|---|---|
| pas de décision avec paiement de commerce | 8 | 241 |
| montant moyen par pas payant | 116 576 | 145 466 |
| navires de commerce moyens en mer | 0,63 | 7,08 |
| navires × décisions | 1 248 | 13 948 |
| or de commerce par navire-décision | 747 | 2 513 |
| décisions avec au moins un port / dont sans aucun navire | 1 102 / **995** | 1 424 / 367 |
| ports moyens (niveaux moyens) | 0,64 (0,64) | 0,89 (1,07) |
- Décomposition arithmétique de l'écart de commerce : (241 − 8) × 145 466 = 33,89 M **(effet de fréquence, 99,3 %)** + 8 × (145 466 − 116 576) = 0,23 M (effet de montant). Pour B : 15,05 M de fréquence, −0,33 M de montant.
- e08 construit des ports presque aussi souvent que v5 (13 ordres contre 15 sur la fenêtre ; décisions à port sans aucun navire : 26 % pour v5 contre 90 % pour e08). **Le goulot n'est pas la construction du port : c'est l'absence de navires**, donc de partenaires.
- Les paiements d'e08 sans navire propre en mer (plancher 289 727 dans l'id 11, A) coïncident avec des ports passant de 1 à 2 sans ordre BUILD_Port, c'est-à-dire **des ports capturés** (INFÉRÉ ; non vérifié dans le moteur).

## 3. Pourquoi e08 n'a pas de partenaire commercial (FAITS)
Moyennes sur la fenêtre (rapport = `tradingPartners` / joueurs vivants ; nations = nations listées, 52–64 par partie) :
| | e08 (A) | v5 (A) | e08 (B) | v5 (B) |
|---|---|---|---|---|
| partenaires de commerce / joueurs vivants | **0,43** | 0,98 | 0,41 | 0,98 |
| nations avec commerce possible | **9,9** | 53,0 | 9,8 | 52,5 |
| nations qui m'embarguent | 1,4 | 0,7 | 1,2 | 0,9 |
| nations en relation hostile avec moi | 1,0 | 0,5 | 0,9 | 0,7 |
| alliés | 25,5 | 36,3 | 25,7 | 37,1 |
| voisins frontaliers (nations) | 2,55 (2,49) | 2,25 (2,23) | 2,54 (2,37) | 3,08 (2,93) |
| nations vivantes | 54,7 | 54,8 | 53,9 | 54,5 |
| décisions sous attaque entrante (part) | 0,32 | 0,04 | 0,20 | 0,09 |
- **Les embargos subis ne sont pas la cause** : en moyenne 1,2–1,4 nation sur ≈ 54 embargue e08 (0,7–0,9 pour v5). En revanche e08 embargue lui-même 100 % des nations listées (`nat_embargo_par_moi` = `nat_listees`) dans 9 parties sur 11, **dès l'état qui suit la décision d'apparition**, et ne lève jamais l'embargo (aucun `EMBARGO_ALL_OFF` ni `EMBARGO_OFF` émis dans les 22 rejeux d'e08 ; un seul `EMBARGO_ALL_ON` supplémentaire, id 11). Dans ces 9 parties × 2 apparitions, le nombre de nations avec commerce possible vaut 0 sur TOUTE la fenêtre (maximum 0) ; dans les ids 2 et 4 (flux RNG « froid », sans embargo) il vaut 48 à 50 en moyenne (maximum 52).
- Les alliances n'y changent rien : l'embargo manuel d'`embargo_all` n'est pas levé par une alliance ultérieure (`AllianceRequestExecution.ts:55-60` ne lève que les embargos temporaires).
- **Source de l'embargo** : première décision d'e08 = `SPAWN, EMBARGO_ALL_ON, ALLY_EXTEND` dans 9 parties sur 11 (A) et 9 sur 11 (B) ; `SPAWN` seul dans les ids 2 et 4 (flux RNG froid). v5 : `SPAWN` seul dans 21 rejeux sur 21.
- **Sonde sur les 30 parties de sélection** (`reports/diag_revenus/probe_summary.json`, 8 premières décisions, RNG corrigé, cartes Europe, NorthAmerica et Asia) : `SPAWN, EMBARGO_ALL_ON, ALLY_EXTEND` à la décision d'apparition dans **30/30 parties pour e08, 30/30 pour e07 et 30/30 pour e05**. Les benchmarks existants (`sel_sg_it1_e08_n30`) ne le montrent pas : le ledger d'actions exclut la décision d'apparition (`types_emis` vide), donc l'ordre n'y est pas visible ; mais les 11 parties de mort rejouées à l'identique l'ont.
- **Mécanisme (INFÉRÉ)** : `space.py:149-152` ne laisse que SPAWN en phase d'apparition (STOP interdit) ; `model.py:150-161` échantillonne quand même 3 sous-actions (`M_SUB = 3`) et remplit de `NEG` toutes les entrées du masque : la 2e et la 3e sous-action sont des tirages d'une distribution uniforme sur les 32 types. La graine de décodage étant identique d'une partie à l'autre (`manual_seed(0)`), le tirage est le même partout. Pour les ids 2 et 4 (flux décalé par la construction du modèle), les sous-actions parasites sont absentes ou différentes. **Non testé directement** (il faudrait inspecter les logits de la 2e sous-action) ; la cohérence est forte (90/90 identiques, 0 pour le professeur, flux froid différent).

## 4. Contrefactuel : supprimer les ordres parasites à l'apparition (CONTREFACTUEL, `--spawn-only`)
`ofsi/rl2/diag_revenus.py --spawn-only` : e08 à sa propre apparition, mêmes graines et même décodage ; à la seule décision d'apparition, les ordres autres que SPAWN sont jetés **après** le décodage (le flux RNG ne change donc pas). Même fenêtre ≤ 200 décisions.

| par décision, fenêtre ≤ 200 | e08 d'origine | e08 sans ordres parasites | v5 (même apparition) |
|---|---|---|---|
| or gagné par décision | 2 957 | **15 489** | 20 527 |
| commerce (11 parties) | 0,93 M | 25,22 M | 34,03 M |
| trains | 0,14 M | 2,01 M | 3,33 M |
| parties avec revenu de commerce | 2/11 | **9/11** | 11/11 |
| navires de commerce moyens | 0,63 | 5,44 | 7,02 |
| partenaires de commerce / vivants | 0,43 | 0,99 | 0,99 |
| décisions à port sans navire / à port | 995 / 1 102 | 243 / 1 195 | 375 / 1 501 |
| villes construites (or dépensé) | 1,38 M | 16,25 M | 29,38 M |
| décisions sous attaque entrante (part) | 0,32 | 0,13 | 0,04 |
| fin dans la fenêtre de 400 décisions | 5 morts / 11 | 3 morts / 11 (ids 8, 19, 20) | 2 morts / 11 (ids 8, 19) |
- Les fenêtres diffèrent (e08 meurt plus tôt à l'origine) ; les valeurs par décision restent comparables. Écart v5 − e08 par décision : 18 866 à l'origine, 5 038 sans ordres parasites : **66 à 71 % de l'écart de revenu par décision disparaît** (selon que l'on prend le v5 de la fenêtre A, 21 823, ou celui de la fenêtre D, 20 527).
- Écart restant (D, 10,45 M) : commerce 8,80 M (84,3 %), trains 1,33 M (12,7 %), autres 0,32 M (3,1 %). Fréquence des paiements 186 contre 235, montant moyen 135,6 k contre 144,8 k.
- Les décomptes de survie sont **indicatifs seulement** (parties choisies parce qu'e08 y meurt : régression vers la moyenne ; trajectoires chaotiques, voir `DIAGNOSTIC_COMPOSANTES.md` § Limites). Ils ne disent rien de la force.
- Id 2 et id 4 : sans embargo à l'origine, leurs rejeux `--spawn-only` sont identiques aux rejeux d'origine (même gain), ce qui sert de contrôle : l'option ne change rien quand il n'y a pas d'ordre parasite.

## 5. Mesuré directement contre inféré
| Quantité | Statut |
|---|---|
| or, `goldEarned`, `tradeGold`, `trainGold`, `piracyGold` (cumulés) | **mesuré** (état officiel) |
| revenu par décision (Δ `goldEarned`), dépenses + pertes | **mesuré** (exact : le solde ne change que par `addGold` et `removeGold`) |
| travail (2 000 par décision) | **formule du code**, vérifiée sur 10 836 pas (99,93 %) |
| conquêtes, dons reçus | **inféré** (résidu ; coïncide avec l'élimination d'un joueur) ; split non mesuré |
| commerce reçu comme destinataire contre commerce de ses propres navires | **non séparé** : `tradeGold` cumule les deux ; seul un plancher est mesuré (paiements sans navire propre en mer) |
| ports, villes, usines, navires de commerce, niveaux | **mesuré** (comptes d'unités) |
| « routes commerciales » | **mesuré** : `tradingPartners`, nations avec `canTrade`, paiements ; pas de table de routes (le moteur n'expose pas les cibles de navires) |
| gares de train | **non mesuré** (le comptage d'usines et `trainGold` en tiennent lieu) |
| troupes, troupes max, tuiles, voisins (`border`), nations vivantes, alliés | **mesuré** (joueurs listés : 64 au plus ; résumé agrégé au-delà) |
| ports et navires des AUTRES joueurs | **mesuré** tous les 10 décisions (`replay_view`), pas de lien port-navire-destination |
| mécanisme des sous-actions parasites | **inféré** (code) |

## 6. Faits, hypothèses, limites
**Faits** (rejeux fidèles, 43/43 portes) : § 2 à 3. **Contrefactuel** : § 4.

**Hypothèses (non testées)**
- H1. L'ordre `EMBARGO_ALL_ON` à l'apparition vient de sous-actions tirées d'une tête de types entièrement masquée (§ 3). À vérifier en inspectant les logits ; un correctif possible est de forcer STOP pour toute sous-action sans type valide.
- H2. Les 29 à 34 % de l'écart de revenu non expliqués par l'embargo (§ 4) viennent de la fréquence des paiements (ports moins améliorés : niveaux 0,89 contre 1,04 ; 5,4 contre 7,0 navires) et des trains (usines 0,19 chacune mais 2,0 M contre 3,3 M). Une partie est du bruit (n = 11).
- H3. Les attaques d'e08 contre des nations provoquent des embargos temporaires et durables (code lu) ; mesuré : seulement ≈ 1 nation sur 54 est en embargo contre e08 en moyenne, donc effet faible ici.
- H4. La réserve de troupes plus basse d'e08 (0,49 contre 0,68) et les 3,3 fois plus de décisions sous attaque pourraient en partie découler du manque de villes (troupes max), donc du manque d'or (conséquence de H1). Non isolé.

**Limites**
- 11 parties choisies parce qu'e08 y meurt, 2 cartes ; 4 des 22 rejeux d'e08 (ids 2 et 4) sont sans embargo. Aucune p-valeur.
- Le contrefactuel modifie toute la trajectoire suivante ; les fenêtres diffèrent selon les morts.
- Les rejeux d'e08 ont été faits avec le RNG corrigé (sauf ids 2 et 4). Les benchmarks d'origine avaient décodé la 1re partie de chaque worker avec l'ancien flux, donc sans l'ordre parasite pour ces parties ; la proportion exacte de parties du benchmark avec embargo n'est pas connue (la décision d'apparition n'est pas dans le ledger).
- `tradeGold` mélange commerce sortant et entrant ; « fréquence » est le nombre de pas avec paiement, pas le nombre de navires arrivés (plusieurs navires peuvent arriver dans un même pas).
- v5 est déterministe ; une seule trajectoire par partie.

## 7. Conséquences pour les diagnostics précédents (INFÉRÉES, à confirmer)
- `DIAGNOSTIC_MORTS_PRECOCES.md` § 3.3 : « e08 construit 9 villes contre 51 » et « or dépensé 4,6 M contre 39,5 M » sont des effets de l'absence de revenu commercial. Les parties 2 et 4 d'e08 (sans embargo) sont les seules où le commerce existe.
- `DIAGNOSTIC_COMPOSANTES.md` : l'économie « forcée » (bras `city`, `city2`) ne pouvait presque rien ajouter (14 villes sur 2 228 décisions) : le revenu commercial manquait déjà à K1 (les 5 parties ont `EMBARGO_ALL_ON` à la décision 0).
- Les contrefactuels « v5 prend la main à K1 » : v5 hérite de l'embargo manuel d'e08 (il n'émet jamais `EMBARGO_ALL_OFF`), donc la survie locale de v5 dans ces fenêtres ne vient pas du commerce.
- Les trois checkpoints évalués (e05, e07, e08) émettent la même suite à l'apparition (30/30) : les comparaisons e05/e07/e08/v5 des benchmarks existants (13 victoires contre 19, etc.) mélangent donc le comportement du réseau et cet ordre parasite. Toute évaluation ultérieure devrait journaliser la décision d'apparition.

## 8. Suite recommandée (non faite)
1. **Test direct de H1** : une partie, logits de la 2e sous-action en phase d'apparition ; corriger (STOP forcé quand aucun type n'est valide) et ajouter un test d'identité sous un profil versionné (le changement modifie les benchmarks existants, comme le correctif RNG).
2. **Réévaluer e08 avec le correctif** (graines neuves hors de l'échantillon de sélection) avant de conclure sur la force ou sur les morts précoces : le diagnostic précédent (menace, réserve, attaques) a été mené sur un agent privé de revenus.
3. Journaliser dans l'évaluation la décision d'apparition et `tradingPartners`.

## Fichiers
- Scripts (`ofsi/rl2/`) : `diag_revenus.py` (pilote, un rejeu par appel ; `--spawn-only` pour le contrefactuel), `diag_revenus_jobs.py` (liste des rejeux, `cf` pour le contrefactuel), `run_revenus.sh` (2 processus au plus), `run_revenus_probe.sh` (sonde d'apparition), `diag_revenus_gate.py` (porte de fidélité), `diag_revenus_summary.py` (synthèse), `diag_revenus_decomp.py` (décomposition), `diag_revenus_probe_summary.py`.
- Données (`reports/diag_revenus/`) : `runs/rev_<type>_<id>.json` (54 rejeux complets : trajectoire par décision et relevés du monde ; types `e08_own`, `v5_at_e08`, `e08_at_v5`, `v5_own`, `e08_spawnonly`), `gate.json`, `summary.json`, `summary_tables.txt`, `decomposition.json`, `probe_apparition/` (90 sondes), `probe_summary.json`, `run.log`.
- Commandes (depuis la racine du worktree, `vendor/`, `tools/` et `.venv` liés au dépôt principal ; environnement de `reports/diag_morts/env.sh`) : `bash ofsi/rl2/run_revenus.sh 400`, `bash ofsi/rl2/run_revenus.sh 400 cf`, `python ofsi/rl2/diag_revenus_gate.py`, `python ofsi/rl2/diag_revenus_summary.py`, `python ofsi/rl2/diag_revenus_decomp.py`, `bash ofsi/rl2/run_revenus_probe.sh e08 spawngreedy:runs/_snap/spawn_it1_e08.pt` (et `e05`, `e07`), `python ofsi/rl2/diag_revenus_probe_summary.py`.
