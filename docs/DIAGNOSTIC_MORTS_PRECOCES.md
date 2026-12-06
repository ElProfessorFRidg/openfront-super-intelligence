# Diagnostic des morts précoces : bc_v5_spawn_it1 e08 face au professeur v5 (2026-12-03)

Statut : **diagnostic**. Il repose sur des faits OBSERVÉS dans des rejeux exacts et sur des contrefactuels appariés de survie LOCALE. **Ce n'est pas une preuve de force.** L'échantillon est petit : 5 à 11 parties de sélection déjà consommées (bg72000001–030). Tous les chiffres sont des comptes bruts et aucune statistique inférentielle n'est revendiquée. Les niveaux de preuve sont étiquetés : **FAIT** (mesuré dans un rejeu fidèle), **CONTREFACTUEL** (intervention appariée, mêmes graines), **HYPOTHÈSE**.

## Résumé
1. **Reproductibilité.** Les 11 morts d'e08 sont rejouées à l'identique. Ce travail a mis au jour un défaut d'`eval_big` : le flux RNG de décodage d'une partie dépend du cache de modèle de son worker (§ 0).
2. **Mode de mort, 11 parties sur 11.** Chaque fois, une NATION plus forte attaque e08 par voie terrestre (souvent avec 2 à 10 fois ses troupes). La mort conclut une ÉROSION : le pic de territoire arrive tôt, puis e08 passe de longues périodes sous attaque. L'or n'est pas en cause : il est souvent élevé et non dépensé à la mort.
3. **Rôle de l'apparition.** `spawngreedy` concentre l'apparition sur une même région dense (Amérique centrale/golfe du Mexique, Balkans). Pourtant **v5 placé à l'apparition d'e08 survit 10 fois sur 11**. L'apparition n'explique donc pas l'essentiel. De son côté, e08 placé à l'apparition de v5 survit 8 fois sur 11, à peine plus que e08 re-tiré au sort à sa propre apparition (12 fois sur 22).
4. **À apparition égale (même graine, 11 parties), e08 diffère de v5 sur trois points.** Il construit beaucoup moins de villes (9 contre 51 émises sur les 200 premières décisions). Il garde une réserve plus basse (0,49 contre 0,68 de troupes/max en moyenne). Il attaque davantage les joueurs (252 contre 148). Résultat : il passe **3,3 fois plus de décisions sous attaque entrante** (1 731 contre 529).
5. **Contrefactuels.** Quand v5 prend la main ≈ 1 000 ticks avant la mort, il évite la mort locale dans 4 parties sur 5, contre 5 sur 15 pour les témoins (e08 re-tiré au sort). Pour id 11, une prise de main à 2 000 ticks sauve la partie : v5 survit 2 fois sur 2, les témoins 0 fois sur 3. Dans ces fenêtres, v5 n'attaque presque pas les nations, garde 60–94 % de réserve, et il n'est **plus attaqué du tout dans 2 parties** où e08 l'était dans la moitié des décisions. La partie id 9 reste perdue même avec une prise de main à 3 000 ticks.

Hypothèse la plus probable : e08 imite mal la **gestion de la menace** de v5, c'est-à-dire réserve, retenue offensive et investissement en villes. Il devient ainsi la cible la plus faible des nations voisines. Le bruit de décodage décide ensuite partie par partie : la même partie bascule entre mort et survie selon la graine de décodage.

## 0. Reproductibilité (FAIT)
- **Les 11 morts d'e08 sont reproduites à l'identique** : même décision et même tick de mort, même `tuiles_hist` complet. Le pilote `ofsi/rl2/diag_deaths.py` appelle la même fonction `eval_big.play` (voir `reports/diag_morts/summary_e08.json`, champ `fidele_a_l_eval`).
- **Défaut de reproductibilité d'`eval_big` pour les agents neuronaux.** `NeuralAgent.__init__` (`league.py:51`) exécute `torch.manual_seed(seed)` PUIS construit le modèle si celui-ci n'est pas déjà dans le cache du processus, et l'initialisation des poids consomme le RNG. La 1re partie de chaque worker (ici ids 1–4, 4 workers) est donc décodée avec un autre flux que les suivantes. Les ids 2 et 4 ne se reproduisent qu'à cache FROID, les autres qu'à cache CHAUD (option `--warm` du pilote). Le résultat d'une partie dépend ainsi de sa position dans la file des workers. **À corriger avant les prochaines évaluations**, par exemple en refaisant `manual_seed` après la construction ou en utilisant `isolate_rng`. Les évaluations publiées restent des échantillons valides, mais elles ne sont rejouables qu'en connaissant l'état du cache.
- Rejouées avec l'autre flux, les parties changent : id 2 passe de mort (d695) à **victoire**, id 4 meurt plus tôt (d373 au lieu de d512), id 19 survit jusqu'à d977 au lieu de mourir à d143. C'est un premier signe de la taille du bruit de décodage (§ 3.3).
- v5 rejoué en voie rapide (OFSI_FAST=1) donne des préfixes de `tuiles_hist` identiques à `long_v5_n30` (voie de référence) sur les 10 parties vérifiées : 2, 4, 5, 8, 9, 11, 12, 17, 19, 20. Ces rejeux sont tronqués à la mort d'e08 + 150 décisions. id 16 n'a pas été rejoué en entier.
- Les contrefactuels du § 4 sont des rejeux déterministes depuis le début : l'agent change à la décision K, sans restauration de snapshot. Ils ne dépendent donc ni d'`OFSI_FAST=0` ni de la fidélité de `restore`. Porte de fidélité : les K1−1 états enregistrés avant le changement (tick, tuiles, troupes, or, unités) doivent être égaux à ceux du rejeu fidèle. **41 portes passées sur 41.**

## 1. Quand et comment e08 meurt (FAITS, 11 parties)
Les données viennent des rejeux fidèles (`summary_e08.json`, `compare.json`). Une décision (d) vaut 20 ticks. Le « tueur » est l'attaquant principal des 15 dernières décisions.

| id | carte/bots | mort d / tick | pic tuiles (tick) | tueur (troupes, tuiles) | 1re attaque du tueur (tick) | v5 sur la même graine (long_v5) |
|---|---|---|---|---|---|---|
| 2 | Europe/20 | 695 / 14 082 | 65 875 (11 802) | NATION 3,16 M, 172 k | 11 762 | défaite par vainqueur adverse |
| 4 | Europe/20 | 512 / 10 422 | 53 002 (4 722) | NATION 1,88 M, 71 k | 10 222 | défaite par vainqueur adverse |
| 5 | Europe/20 | 150 / 3 182 | 17 670 (1 482) | NATION 1,20 M, 82 k | 2 622 | **meurt aussi** (d246) |
| 8 | Europe/100 | 103 / 2 242 | 13 142 (1 102) | NATION 265 k, 15 k | 1 122 | **meurt aussi** (d218) |
| 9 | Europe/100 | 211 / 4 402 | 30 466 (1 742) | NATION 832 k, 134 k | 4 362 | victoire |
| 11 | NorthAmerica/20 | 417 / 8 522 | 31 041 (6 202) | NATION 2,07 M (attaque d310) ; achevé sur 3 tuiles | 6 422 | défaite par vainqueur adverse |
| 12 | NorthAmerica/20 | 478 / 9 742 | 140 344 (7 802) | NATION 4,52 M, 260 k | 7 802 | victoire |
| 16 | NorthAmerica/100 | 1 257 / 25 322 | 148 147 (9 422) | NATION 1,39 M | 25 102 | défaite par vainqueur adverse |
| 17 | NorthAmerica/100 | 562 / 11 422 | 52 499 (6 162) | NATION 702 k, 24 k | 10 742 | défaite par vainqueur adverse |
| 19 | NorthAmerica/100 | 143 / 3 042 | 8 666 (1 902) | NATION 478 k, 26 k | 1 722 | victoire |
| 20 | NorthAmerica/100 | 377 / 7 722 | 18 606 (2 862) | NATION 480 k, 26 k | 1 362 | victoire |

- **Cause immédiate, dans les 11 parties :** une attaque terrestre d'une NATION, jamais d'un bot. Ses troupes dépassent nettement celles d'e08. Ce n'est ni un effondrement économique ni un manque d'or : l'or est souvent ÉLEVÉ et non dépensé à la mort (id 19 : 107 000 ; id 9 : 96 000 ; id 11 : 118 000).
- **Érosion plutôt que choc isolé.** Le pic de territoire est atteint tôt (tick 1 100 à 12 000), puis le territoire décline. Sur la fenêtre commune avec v5, e08 passe **1 310 décisions sous attaque entrante, contre 338** pour v5 sur sa propre apparition (10 parties). Dans 3 parties (9, 16, 17), le coup final vient d'une nation qui n'attaquait pas avant : une seule offensive, 2 à 34 décisions avant la mort, avec une armée nettement supérieure.
- **Provocation et envois massifs.** Dans 4 parties, e08 avait lui-même attaqué le futur tueur (id 8 : 6 décisions ; id 11 : 5 ; id 19 : 6 ; id 20 : **58**). En id 19, à d133, e08 lance un ATTACK_PLAYER avec ≈ 63 % de ses troupes (344 k → 128 k). Une attaque de 395 k arrive à d135 et le tue en 8 décisions. En id 12, à d465, un ATTACK_PLAYER vide ≈ 94 % de la réserve (2,22 M → 136 k) au moment où une nation de 4,5 M attaque : mort 13 décisions plus tard.
- **Transports : peu discriminants.** Un transport est actif dans 62 % des décisions d'e08, contre 53 % pour v5 placé à la même apparition (fenêtres communes, 11 parties). L'observation « transport actif à la mort » (9 morts sur 10 chez e05) ne distingue donc pas les deux agents. En revanche, e08 a de longs plateaux de territoire : 131 décisions à 8 596 tuiles en id 11, 386 décisions en id 16. Pendant ces plateaux il continue d'émettre ATTACK_NEUTRAL et BOAT sans effet (ledger : 81–83 % des ATTACK_NEUTRAL d'e08 sont « rejetés ou sans effet »).

## 2. Où la trajectoire diverge de v5 sur la même graine (FAITS)
- **L'apparition diffère dans les 11 parties**, à 300–1 581 tuiles de distance. La comparaison « même graine » n'est donc PAS appariée au niveau de l'état. Le critère de divergence est : e08 sous 60 % de la valeur de v5 pendant au moins 5 décisions consécutives (`compare.json`). Le territoire diverge dès les décisions 9–58 (tick 400–1 400), les troupes dès d16–87. L'or suit (e08 tombe plusieurs fois à ≈ 3 000 avant le tick 2 400), puis les villes, avec au moins 2 bâtiments économiques de retard entre les ticks 760 et 4 500.
- Exemple id 19 : au tick 2 000, e08 a 7 306 tuiles, 264 k troupes et 0 ville ; v5 a 29 959 tuiles, 1,29 M troupes et 1 ville. Au tick où e08 meurt (3 022), v5 a 29 962 tuiles et 1,45 M troupes.
- Sur les 150 premières décisions de 8 parties (`traces150_summary.json`, actions exécutées) :
  - ATTACK_NEUTRAL est disponible à presque toutes les décisions pour les deux agents. e08 l'émet à 11 % des décisions, v5 à 27 %.
  - Fraction de troupes engagée par ATTACK_PLAYER : moyenne 0,43 chez e08 (médiane 0,49 ; 30 % des envois ≥ 0,5), contre 0,25 chez v5 (médiane 0,17 ; 19 % ≥ 0,5).
  - Fraction engagée par BOAT : moyenne 0,15 chez e08 contre 0,02 chez v5.
  - BUILD_City n'est disponible que 16 fois (e08) et 22 fois (v5) ; e08 l'émet 3 fois sur 16, v5 14 fois sur 22. BUILD_Defense Post : 12 émissions chez e08, 0 chez v5.

## 3. Schéma récurrent : apparition, politique et bruit de décodage

### 3.1 L'apparition (FAITS)
`spawngreedy` prend l'argmax du pointeur. Chaque candidat n'est décrit que par (x/W, y/H, part de masse terrestre), et tous les candidats du continent principal ont la même masse. Le réseau retombe donc sur la même région pour une carte donnée (`spawn_density.json`, coordonnées des nations lues dans le manifeste officiel) :
- NorthAmerica : Amérique centrale ou golfe du Mexique (Guatemala, Honduras, Louisiane), avec la nation la plus proche à 11–93 tuiles.
- Europe : Balkans ou Ukraine (y ≥ 960, ids 2–5, 8, 9) ou steppe russo-kazakhe (y ≤ 900).
- Asie : steppe vide, à 237–380 tuiles de toute nation.

v5 tire au hasard parmi les candidats de masse maximale (`teacher_v2.py:48`) : Alaska, Yukon, Canada, Californie, etc.

Issues d'e08 selon la région d'apparition (comptes bruts) :
- Europe : 5 morts sur 6 parties en Balkans/Ukraine, 0 mort sur 4 en steppe.
- Asie : 10 victoires sur 10.
- NorthAmerica : 6 morts sur 10, toutes les apparitions étant dans la zone dense.

Les autres checkpoints montrent le même tableau en NorthAmerica : e05 7 morts sur 10, e07 7 sur 10, spawn_latest 10 sur 10. Corrélation seulement à ce stade.

### 3.2 Échange d'apparition (CONTREFACTUEL, `swap_summary.json`, `rng_summary.json`)
Même graine moteur. L'ordre d'apparition est redirigé vers le candidat le plus proche de l'apparition de l'autre agent, et l'apparition acceptée par le moteur est vérifiée identique à la cible (22 sur 22). Survie évaluée à l'horizon commun : mort d'origine d'e08 + 200 décisions, plafonné à 800.

| condition | survie à l'horizon commun |
|---|---|
| e08 d'origine (sa propre apparition, flux RNG de l'éval) | 0/11 (sélectionnées pour cela) |
| **e08, sa propre apparition, autre graine de décodage (1, 2)** | **12/22** (0/2 pour id 16 et id 20) |
| e08 placé à l'apparition de v5 | 8/11 (meurt : 9, 17, 20) |
| **v5 placé à l'apparition d'e08** | **10/11** (meurt : id 8, à d169) |

Lecture : à apparition égale, v5 survit presque toujours. Déplacer e08 aide peu par rapport à un simple nouveau tirage du décodage (8 sur 11 contre 12 sur 22, n petit). **L'apparition dense n'est donc pas la cause principale.** Elle est surtout un terrain où la faiblesse de la politique se paie plus souvent. Biais de sélection : ces parties ont été choisies parce qu'e08 y est mort, donc toute perturbation en sauve une partie (régression vers la moyenne). Les témoins RNG servent à contrôler ce biais.

### 3.3 À apparition égale : ce qui distingue e08 de v5 (FAIT, `same_spawn_summary.json`)
Comparaison d'e08 (rejeu fidèle) et de v5 placé à la même apparition, même graine, sur les 200 premières décisions (1 990 décisions au total, 11 parties) :

| | e08 | v5 même apparition |
|---|---|---|
| BUILD_City émis | 9 | **51** (v5 > e08 dans 11 parties sur 11) |
| BUILD_Factory / UPGRADE | 1 / 0 | 8 / 7 |
| BUILD_Defense Post | 19 | 4 |
| ATTACK_PLAYER émis | **252** | 148 |
| ATTACK_NEUTRAL émis | 256 | 517 |
| BOAT émis | 61 | 49 |
| réserve moyenne troupes/max | 0,49 | **0,68** (v5 plus haut dans 9 parties sur 11) |
| troupes moyennes | 447 k | 715 k |
| or dépensé (baisses > 20 k) | 4,56 M (ports 1,97 M, villes 1,35 M, postes de défense 1,12 M) | **39,5 M** (villes 30,2 M, usines 3,7 M) |
| décisions sous attaque entrante (fenêtre commune entière) | **1 731** | 529 (v5 plus bas dans 11 parties sur 11) |
| tuiles à d100 | du même ordre (v5 n'a PAS systématiquement plus de territoire tôt) | |

Le retard d'économie est donc réel à position égale : ≈ 6 fois moins de villes émises et ≈ 9 fois moins d'or dépensé. L'origine de l'écart de revenus n'a pas été isolée. v5 accumule des navires de commerce (11–17 à d150 dans les rejeux) ; c'est un candidat plausible mais non mesuré.

### 3.4 Bruit de décodage (FAIT)
Une même partie bascule entre mort et survie selon la graine de décodage : témoins RNG 12 survies sur 22 ; id 12 sauvé par 3 témoins sur 3 tirés 1 000 ticks avant la mort. Une part des morts sont donc des **accidents d'échantillonnage** : un envoi de 94 % de la réserve (id 12), une attaque à 63 % contre une nation plus forte (id 19). La politique est échantillonnée (`sample=True`), sauf l'apparition.

## 4. Contrefactuels appariés : v5 prend la main avant la mort (`cf_summary.json`)
**Méthode.** Rejeu déterministe depuis le début. e08 joue jusqu'à la décision K1, puis trois bras sont comparés :
- (a) `v5_fenetre` : **v5 pendant 50 décisions**, puis e08 de nouveau ;
- (b) `v5_definitif` : **v5 jusqu'au bout** ;
- (c) **témoins de perturbation** : e08 continue mais son RNG de décodage est ré-initialisé à K1+1 (graines 1, 2, 3).

Le suivi s'arrête à la mort d'origine + 150 décisions (≈ 3 000 ticks). Il s'agit donc de **survie LOCALE, pas de victoire**. Limites :
- v5 démarre en cours de partie avec un historique interne vide (`hist`, `last_boat`) ;
- v5 étant déterministe, chaque bras v5 n'a qu'un échantillon ;
- il n'y a que 2 à 3 témoins par point.

K1 vaut mort − 50 décisions (≈ 1 000 ticks avant), sauf indication contraire.

| id | K1 (tick) | v5 fenêtre 50 | v5 définitif | témoins RNG (survie) |
|---|---|---|---|---|
| 19 NA/100 | 93 (2 042) | survit | survit | 1/3 |
| 20 NA/100 | 327 (6 722) | meurt d524 (mort retardée de 147 déc.) | survit | 0/3 |
| 12 NA/20 | 428 (8 742) | survit | survit | 3/3 |
| 17 NA/100 | 512 (10 422) | survit | survit | 1/3 |
| 9 Europe/100 | 161 (3 402) | meurt d201 | meurt d201 | 0/3 |
| 9 Europe/100 | 111 (2 402) | — | meurt d337 | 0/2 |
| 9 Europe/100 | 61 (1 402) | — | meurt d301 | 0/2 |
| 11 NA/20 | 367 (7 522) — déjà réduit à 3 tuiles | meurt d428 | meurt d459 | 0/3 |
| **11 NA/20** | **250 (5 182)**, ≈ 2 000 ticks avant l'effondrement | **survit** (179 k tuiles à d567) | **survit** | **0/3** |

- Comptes bruts à ≈ 1 000 ticks (5 parties) : v5 définitif 4/5, v5 fenêtre 3/5, témoins 5/15. Hors id 12, où n'importe quelle perturbation suffit : v5 définitif 3/4 contre 2/12 pour les témoins. En ajoutant id 11 à 2 000 ticks : v5 2/2 contre témoins 0/3. **Indicatif, n = 4–6 parties.**
- **Ce que v5 fait autrement dans la fenêtre** (50 décisions après K1, champ `fenetre_50_apres_K1`) :
  - id 11 (K1=250) : v5 émet 2 ATTACK_PLAYER contre 6 pour e08 et 20 ATTACK_NEUTRAL contre 6 ; sa réserve est de 0,82 contre 0,36 ; ses troupes passent de 1,22 M à 2,85 M, celles d'e08 de 1,22 M à 0,73 M. **Décisions sous attaque : 0 contre 23.**
  - id 17 : 0 ATTACK_PLAYER, réserve 0,94, **0 décision sous attaque contre 24**. e08, lui, construit 4 postes de défense et tombe de 907 k à 44 k troupes.
  - id 19 : réserve 0,83 contre 0,41 ; 9 décisions sous attaque contre 27.

  Partir du même état sans attaquer les nations ni vider la réserve suffit, dans ces parties, à ne plus être attaqué.
- id 9 est perdu tôt. v5 prenant la main à 1 402 ticks meurt aussi, plus tard (d301). Pourtant, v5 placé à la même apparition dès le début survit. Dans cette partie, l'état d'e08 est donc compromis dès le premier millier de ticks.

## 5. Hypothèses (classées) et ce qui reste non établi
1. **(la plus probable) Gestion de la menace et de la réserve.** e08 engage de grosses fractions de troupes (ATTACK_PLAYER ≈ 0,43 de moyenne, BOAT ≈ 0,15), attaque des nations et garde une réserve basse. Il devient la cible faible que les nations attaquent, ce qui crée l'érosion puis la mort. Appui : § 3.3 (3,3 fois plus de décisions sous attaque à apparition égale) et § 4 (à état égal, la politique v5 annule ou fait cesser les attaques). Non établi : quel mécanisme du moteur déclenche l'attaque d'une nation (rapport de forces, relation, frontière). Les règles des nations n'ont pas été lues ici.
2. **Sous-investissement économique** : villes, usines, améliorations. Ce point est lié au précédent, puisque villes et réserve augmentent maxTroops. Appui : § 3.3 (51 villes contre 9 ; or dépensé 39,5 M contre 4,6 M). L'effet propre de l'économie, séparé de celui de la retenue offensive, n'a pas été isolé.
3. **Bruit de décodage.** Une part des morts sont des accidents d'échantillonnage : 12 survies sur 22 en changeant seulement la graine. Une partie des écarts e08–v5 sur 30 parties est donc du bruit (cf. les p ≈ 0,07–0,11 non concluants du journal).
4. **Apparition déterministe dans des zones denses** : facteur aggravant, pas cause principale (§ 3.2). Elle explique en partie la concentration des morts en NorthAmerica, où toutes les apparitions des réseaux tombent en Amérique centrale ou dans le golfe.
5. **Transports et attaques gaspillées** (ATTACK_NEUTRAL sans effet, BOAT) : présents chez e08, mais les transports sont aussi fréquents chez v5. Rien n'indique qu'ils soient causaux.

## 6. Expérience suivante recommandée
**Contrefactuel « par composante » à apparition égale et à état égal.** Sur les mêmes points K1 (ids 11, 17, 19, 20, 12), remplacer UNE composante de la décision d'e08 par celle de v5, avec 3 témoins RNG par bras :
- (i) **fraction seule** : e08 choisit type et cible, mais la fraction d'ATTACK_PLAYER/BOAT est plafonnée au support v5. Le décodage `capped:` existe déjà (`league.py`, CAPS) et s'utilise via le relais `diag_deaths.py --agent relay:K1:K2:<e08>|capped:<ckpt>` ;
- (ii) **interdiction d'ATTACK_PLAYER contre une nation plus forte** que soi ;
- (iii) **économie seule** : forcer BUILD_City quand c'est possible.

Le critère est fixé d'avance : survie locale à mort + 150 décisions et nombre de décisions sous attaque. Si (i) ou (ii) reproduisent l'effet v5, la correction porte sur la tête de fractions et de cible (données ou perte de BC pondérée sur les états de menace, DAgger ciblé sur les fenêtres d'avant-mort). Avant cela :
- **corriger le défaut RNG d'`eval_big`** (§ 0) ;
- évaluer au moins **une fois avec le décodage `capped:`**, avec 30 parties sur les mêmes graines, ce qui est peu coûteux ;
- envisager une apparition non déterministe ou guidée par la densité de nations ; c'est secondaire d'après le § 3.2.

## Fichiers
- Pilote et analyses (`ofsi/rl2/`) :
  - `diag_deaths.py` : rejeu en lecture seule via `eval_big.play` ; options `--warm`, `--decode-seed`, `--teacher-seed`, `--spawn-at X,Y` et agent `relay:K1:K2:A|B` (B = `teacher5` ou `reseed<N>`) ;
  - `diag_deaths_summary.py`, `diag_deaths_compare.py`, `diag_deaths_actions.py`, `diag_deaths_cf.py`, `diag_deaths_swap.py`, `diag_deaths_rng.py`, `diag_deaths_samespawn.py`, `diag_deaths_traces.py`, `diag_spawn_density.py`.
- Données (`reports/diag_morts/`) :
  - rejeux : `e08_<id>_{warm,cold}.json`, `v5_<id>.json`, `cf_<id>_k<K1>_<bras>.json`, `swap_*`, `rng_e08_*`, `spawn_v5/`, `traces150/` ;
  - résumés : `summary_e08.json`, `compare.json`, `cf_summary.json`, `swap_summary.json`, `rng_summary.json`, `same_spawn_summary.json`, `traces150_summary.json`, `spawn_density.json`, `actions_fenetre_100.json` ;
  - environnement : `env.sh`.
- Coût : ≈ 150 rejeux, 2 processus à la fois. Les durées ne sont pas des mesures de performance.
