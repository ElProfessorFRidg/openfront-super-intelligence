# Diagnostic NorthAmerica (STR-087) : pourquoi les élèves (et le professeur) gagnent peu

Date : 2026-12-05. Branche `main-vl3jm6`. Auditeur : sous-agent Opus indépendant.
**Statut : diagnostic RÉTROSPECTIF et EXPLORATOIRE.** Les graines bg78000001–270 ont déjà servi au verdict H5 ; tout ce qui suit est descriptif ou porte sur un petit rejeu de diagnostic (6 graines). Les p-valeurs (McNemar exact, Fisher exact) sont brutes, non corrigées, et ne confirment rien. Aucune causalité n'est revendiquée sans intervention ; les interventions faites ici portent sur 6 graines et ne sont que des indices.

Légende : **OBSERVÉ** = lu tel quel dans un fichier ; **CALCULÉ** = dérivé par un script versionné ; **HYPOTHÈSE** = non démontré.

Fichiers produits :
- scripts : `ofsi/rl2/diag_na_geo.py` (géographie d'apparition), `ofsi/rl2/diag_na_tableau.py` (recomptes, tableaux, statistiques), `ofsi/rl2/diag_na_replay.py` (rejeu avec apparition forcée + journal de suivi en lecture seule) ; tests `ofsi/rl2/test_diag_na.py` (11/11 : `PYTHONPATH=. python ofsi/rl2/test_diag_na.py`) ;
- données : `reports/diag_northamerica/{cellules.json, analyses.json, graines_na.csv, graines_na.md, selections.md, selections.json}` ; rejeu : `reports/diag_northamerica/replay/` (`resultats.jsonl`, `trace_*.jsonl`, `suivi_*.json`, `analyse_rejeu.json`, journaux ; essais interrompus conservés dans `v0_sans_suivi/` et `v1_sans_census/`).
- Reproduire : `PYTHONPATH=. python ofsi/rl2/diag_na_tableau.py` (≈ 6 s, lecture seule) ; `PYTHONPATH=. python ofsi/rl2/diag_na_replay.py --analyse reports/diag_northamerica/replay`.

---

## 0. Réponse courte

1. **Recomptes conformes à STR-087** (aucun écart) : victoires NA v5 28/90, it2b 20/90, it3 11/90 ; NA-20 survie it3 37/45 = v5 37/45, victoires 8 contre 15 ; NA-100 survie 24/30/37, victoires 3/7/13 ; part finale moyenne NA-100 it3 13,12 % contre v5 28,62 %.
2. **Aucune censure** : 0 partie sur 810 ne finit à l'horizon 2 500. Sur NA/Europe, la partie se termine par le mécanisme d'**overtime** (seuil de victoire 80 % qui baisse de 2 points/min après 30 min de jeu) : gagner = **être le plus gros au moment où le seuil descendant rejoint le meneur** (victoires NA au tick médian ≈ 24 000–27 000). Sur Asia (25 nations), les victoires arrivent tôt (tick ≈ 7 000–9 000).
3. **Les défaites avec survie sont des « deuxièmes places »**, souvent après une **perte de domination** : rang 2 dans 15/22 (v5) et 15/29 (it3) des défaites-survie NA-20 ; tuiles finales ≈ 0,47–0,49 × leur maximum ; sur NA, **15/46 (v5) et 19/50 (it3) de ces défaites ont atteint ≥ 40 % de toute la terre** avant de la reperdre. C'est une **limite commune au professeur et aux élèves** (même motif en Europe : v5 24/49, it2b 25/37).
4. **Apparition non appariée et biaisée** : les comparaisons « appariées » ne le sont que par la graine moteur ; la tuile d'apparition diffère entre agents dans 89/90 graines NA (v5 vs it3). v5 tire au hasard parmi les candidats ex æquo de plus grande masse ; les élèves (`spawngreedy`, argmax du pointeur) **concentrent** leurs apparitions : sur NA, médiane de **35 nations par défaut à < 400 tuiles** pour it3/it2b contre **13** pour v5 ; it3 n'apparaît **jamais** dans la strate peu dense (≤ 6 nations), où v5 gagne 12/32 et **it2b 10/31**.
5. **Décomposition (standardisation directe sur les strates de densité, exploratoire)** : de l'écart de victoires v5−it3 sur NA (28 − 11 = 17), environ **10,4 [IC95 1,7 ; 18,9]** sont « expliqués » par la position d'apparition et 6,6 [−5,0 ; 19,5] restent à position comparable ; pour la **survie**, la position n'explique rien (−4,4) et l'écart est **à position comparable** : 17,4 [3,9 ; 29,7] (surtout NA-100 : +13,4 [3,6 ; 22,6]).
6. **À position identique** (32 graines NA où it2b et it3 ont la même tuile) : victoires it3 5 vs it2b 7, survie 20 vs 16 — indiscernables ; l'écart it3 < it2b sur NA passe donc surtout par l'apparition.
7. **Rejeu interventionnel (6 graines × 4 conditions, 24 parties, rejeux natifs identiques à sel78)** : en échangeant uniquement la tuile d'apparition, v5 passe de 5 victoires/6 survies à 1/4 sur les tuiles d'it3, it3 de 1/3 à 2/6 sur celles de v5 ; à tuile identique, les trajectoires des décisions 50–100 sont quasi identiques (le professeur cale comme l'élève en zone dense). Indices concordants, non significatifs (n = 6).
8. **Pourquoi un survivant (même dominant) ne gagne pas** : les nations Medium tirent des MIRV sur le meneur (règles moteur « déni de victoire ≥ 65 % » et « anti-rouleau-compresseur » par nombre de villes) ; dans les rejeux, 24/28 hausses du compteur de MIRV survenues quand l'agent mène coïncident avec une chute > 10 % de ses tuiles (ex. it3 à 64 % de la terre : 773k → 571k → 381k → 278k tuiles, finit 3e). **Aucun agent (v5 compris) ne construit de SAM.** Limite commune, effet causal sur la victoire non mesuré.

---

## 1. Provenance et vérifications

- Sources (OBSERVÉ) : `benchmarks/sel78_{v5,it2b,it3}_n270.json` ; agents `teacher5`, `spawngreedy:runs/_snap/spawn_it2b_last.pt`, `spawngreedy:runs/_snap/spawn_it3_last.pt` (SHA it3 `c36498f1…` = fichier `.sha256`) ; horizon 2 500 ; profil v3/fine/share ; drapeaux MASKSTOP/PARAMMASK/NSTART_FIX/DECODE_SEED=hash ; moteur `db8bf7c4…`, adaptateur `89aea64b…` identiques pour les trois bras.
- `diag_na_tableau.py` refuse : partie en erreur, graine dupliquée, specs non alignées (carte, bots, difficulté, overtime, `_id`), n ≠ 270. Les trois fichiers passent.
- Code : `git diff --stat 55a08c2 HEAD -- adapter ofsi/rl2` et `80e6242 HEAD` ne montrent que les nouveaux fichiers de ce diagnostic ; `vendor/openfront-engine/osi` est **identique** à `adapter/` (`diff -rq` vide) : la copie d'adaptateur documentée n'a **pas** été refaite (elle aurait supprimé momentanément des fichiers utilisés par les démons du PPO en cours).
- Rejeu : les rejeux natifs reproduisent **exactement** le JSON sel78 (fin, victoire, survie, tick, décisions, trajectoire `tuiles_hist`, tuiles finales, rang, part) — voir §6.1 ; l'enveloppe de suivi est donc sans effet sur la partie.

## 2. Recomptes (CALCULÉ, `reports/diag_northamerica/cellules.json`)

| cellule | v5 V / S | it2b V / S | it3 V / S | part moy. v5 / it2b / it3 | it3 vs v5 victoires [n11, it3 seul, v5 seul, n00] p | it3 vs v5 survie p |
|---|---|---|---|---|---|---|
| NA-20 | 15 / 37 | 13 / 30 | 8 / 37 | 0,292 / 0,240 / 0,259 | [3, 5, 12, 25] p = 0,144 | [32, 5, 5, 3] p = 1,00 |
| NA-100 | 13 / 37 | 7 / 30 | 3 / 24 | 0,286 / 0,176 / **0,131** | [3, 0, 10, 32] p = 0,0020 | [19, 5, 18, 3] p = 0,011 |
| NA total | 28 / 74 | 20 / 60 | 11 / 61 | 0,289 / 0,208 / 0,195 | [6, 5, 22, 57] p = 0,0015 | [51, 10, 23, 6] p = 0,035 |
| Europe total | 28 / 77 | 28 / 65 | 28 / 66 | | [7, 21, 21, 41] p = 1,00 | p = 0,061 |
| Asia total | 75 / 86 | 69 / 77 | 81 / 86 | | [66, 15, 9, 0] p = 0,31 | p = 1,00 |

(V = victoires, S = survivants, sur 45 par cellule de bots ; p = McNemar exact brut, exploratoire.) it2b vs v5 sur NA : victoires [4, 16, 24, 46] p = 0,27 ; survie p = 0,020. it3 vs it2b sur NA : victoires [4, 7, 16, 63] p = 0,093.

**Classes de fin (CALCULÉ, `classify`)** — NA, sur 90 : v5 : victoire 28, survie-autre-vainqueur 46 (déclin 37, stagnation 4, croissance 5), mort 16 (précoce < 300 décisions 3, tardive 13), horizon 0 ; it2b : 20 / 40 (33/2/5) / 30 (11/19) / 0 ; it3 : 11 / 50 (39/6/5) / 29 (9/20) / 0. Définitions : déclin = tuiles finales < 0,8 × maximum observé ; stagnation = finales ≤ 1,10 × tuiles aux 2/3 de l'historique ; mort précoce = < 300 décisions (≈ tick 6 200).

Lecture : (a) **mort** : problème d'it3 surtout à NA-100 (21 morts, dont 9 précoces ; v5 8 dont 1 précoce) ; (b) **victoire d'un autre malgré survie** : classe majoritaire pour TOUS les agents, y compris v5 ; (c) **censure** : inexistante ; (d) **stagnation** stricte : rare (4–6/90) — la défaite-survie typique est un **déclin final** (le perdant est grignoté en fin de partie).

## 3. Règle de victoire (OBSERVÉ dans le moteur vendored)

`packages/engine/src/execution/WinCheckExecution.ts` + `engine-lib/src/configuration/Config.ts` : FFA, vainqueur = joueur ayant le plus de tuiles dès que `tuiles × 1000 > (terre − retombées) × seuil` ; seuil 80 %, et avec `overtime` (activé dans sel78 : `spec.overtime = True`) le seuil baisse de 2 points par minute après 30 minutes (`startMinutes 30`, `dropPercentPerMinute 2`). Conséquence : sur NA/Europe aucune partie n'atteint 80 % avant l'overtime ; **la victoire revient au meneur au moment du croisement**. Le JSON ne contient ni l'identité ni la taille du vainqueur (NON OBSERVABLE dans sel78) ; le journal de suivi du rejeu (§6) les enregistre.

Remarque : la part de terre des vainqueurs (tuiles finales / tuiles terrestres du manifeste) est inférieure de 10–12 points au seuil théorique calculé depuis le tick de fin ; l'écart est compatible avec la soustraction des tuiles irradiées (nucléaire) du dénominateur, non observée dans sel78 : je n'utilise donc pas ce calcul.

## 4. Géographie d'apparition (CALCULÉ, `diag_na_geo.py`)

Descripteurs généraux (aucun ne dépend du nom de la carte) calculés sur `map16x.bin` et les coordonnées des nations par défaut du manifeste : `nat_r400` (nations à < 400 tuiles), `vor_terre` (part de la terre dans la cellule de Voronoï géodésique terrestre de l'apparition face aux nations), `d_nation`, coût moyen de conquête, part de rivage. Limites : les **bots** (positions aléatoires, non journalisées) et les traversées maritimes sont ignorés ; résolution 1/4.

Cartes : NA 71 nations par défaut (cellule médiane par nation 0,53 % de la terre ; 15 % de la terre sans nation accessible par terre = îles) ; Europe 52 (1,13 %) ; Asia 25 (2,54 %). Population de départ NA-20 = 92 joueurs, NA-100 = 172.

**Le spawn n'est pas apparié** (OBSERVÉ) : `masse` = `masse_max` pour 100 % des apparitions des trois agents (la masse = taille de la masse continentale, identique pour tout le continent) ; v5 départage au hasard (`TeacherV2.act` : `max(..., key=(masse, rng.random()))`, rng semé par l'identifiant de partie : **assignation aléatoire par rapport à la géographie**) ; les élèves prennent l'argmax du pointeur, qui se concentre :

| carte | agent | nat_r400 méd. | vor_terre méd. | spawn identique à v5 | strate ≤ 6 : n / V / S | 7–21 | > 21 |
|---|---|---|---|---|---|---|---|
| NA | v5 | 13 | 0,90 % | — | 32 / 12 / 25 | 32 / 12 / 26 | 26 / 4 / 23 |
| NA | it2b | 35 | 0,28 % | 5 | 31 / 10 / 27 | 11 / 1 / 4 | 48 / 9 / 29 |
| NA | it3 | 35 | 0,27 % | 1 | **0** | 17 / 2 / 12 | 73 / 9 / 49 |
| Europe | v5 | 11 | 0,64 % | — | 22 / 9 / 18 | 68 / 19 / 59 | 0 |
| Europe | it2b | 3 | 5,1 % | 5 | 87 / 28 / 64 | 3 / 0 / 1 | 0 |
| Europe | it3 | 3,5 | 4,9 % | 6 | 71 / 23 / 53 | 19 / 5 / 13 | 0 |
| Asia | v5 | 7 | 6,8 % | — | 42 / 36 / 42 | 48 / 39 / 44 | 0 |
| Asia | it3 | 8 | 6,0 % | 1 | 10 / 10 / 10 | 80 / 71 / 76 | 0 |

(Strates = tertiles de `nat_r400` des apparitions de v5 sur NA, choisis sur les positions et non sur les issues, mais APRÈS inspection : à pré-enregistrer pour toute confirmation.)

**Expérience naturelle v5 (assignation aléatoire de la tuile)** : NA-sel78, strate dense > 21 : 4/26 victoires contre 24/64 ailleurs (Fisher exact p = 0,047) ; survie 23/26 contre 51/64 (p = 0,38). **Réplication sur d'autres blocs déjà consommés (sel74, sel75, v5)** : dense 6/30 contre 11/42 (p = 0,59) — sel74 va dans le même sens (2/17 contre 7/19), **sel75 en sens inverse** (4/13 contre 4/23). Regroupé sel74+75+78 : 10/56 contre 35/106 (p = 0,044, mais sel78 a servi à formuler l'hypothèse). **Conclusion : l'effet de la densité sur la victoire du professeur est plausible mais faible et non répliqué de façon convaincante ; l'effet sur la survie du professeur est nul.**

**Standardisation directe** (CALCULÉ, `standardize`, bootstrap 2 000) : taux de v5 par strate appliqués à la distribution d'apparitions d'it3 :

| | v5 obs. | it3 obs. | attendu (it3 avec les taux de v5) | composante position | composante à position comparable |
|---|---|---|---|---|---|
| victoires NA-20 | 15 | 8 | 10,7 [2,1 ; 19,7] | 4,4 [−3,2 ; 11,9] | 2,7 [−7,4 ; 13,5] |
| victoires NA-100 | 13 | 3 | 6,5 [1,5 ; 13,0] | 6,5 [1,2 ; 11,3] | 3,5 [−2,4 ; 10,1] |
| victoires NA | 28 | 11 | 17,6 [8,1 ; 28,8] | **10,4 [1,7 ; 18,9]** | 6,6 [−5,0 ; 19,5] |
| survie NA-100 | 37 | 24 | 37,4 | −0,4 [−5,3 ; 5,4] | **13,4 [3,6 ; 22,6]** |
| survie NA | 74 | 61 | 78,4 | −4,4 [−11,9 ; 3,3] | **17,4 [3,9 ; 29,7]** |

Pour it2b : victoires NA 28 vs 20, composante position 4,9 [0,1 ; 9,4], politique 3,1 [−7,9 ; 14,3] ; survie : position −1,6, politique 15,6 [4,6 ; 26,1].

**À position identique** (CALCULÉ, `meme_apparition_it3_it2b`) : 32 graines NA où it2b et it3 ont la même tuile : victoires it3 5 / it2b 7 ([2, 3, 5, 22], p = 0,73), survie 20 / 16 (p = 0,48) ; Europe (22 graines) 7/6, 18/17.

**Croissance précoce** (CALCULÉ, tuiles médianes, toutes strates) : NA-100 à la décision 50/100/200 : v5 20 514 / 29 982 / 52 945 ; it3 7 172 / **7 172** / 20 026 (arrêt total entre 50 et 100). En Europe, où les élèves apparaissent dans des zones peu denses, ils croissent PLUS vite que v5 (d100 : it2b 63–83k, it3 59–71k, v5 32–34k) ; en Asia it3 ≥ v5. À strate dense égale (NA, > 21) : NA-20 v5 8,9k / 8,6k / 27k contre it3 7,8k / 9,1k / 24k (comparables ; victoires 3/14 contre 7/41) ; **NA-100 v5 15,7k / 18,3k / 37,7k contre it3 8,1k / 8,8k / 20,6k** (survie 10/12 contre 16/32 ; morts précoces 0 contre 7).

## 5. Ce que disent (et ne disent pas) les trajectoires, le registre et les traces de mort

- **Moment de la séparation victoire / défaite-survie** (AUC des tuiles, victoire vs défaite-survie, même agent) : NA v5 0,63 (d50), 0,64 (d200), 0,56 (d400), 0,42 (d600), 0,70 (d800), 0,90 (d1000) ; it3 0,49 / 0,54 / 0,55 / 0,63 / 0,74 / 0,90. **La victoire n'est pas décidée tôt** : elle se joue en milieu et fin de partie (décisions 600–1 000, ticks ≈ 12 000–20 000).
- **Première divergence substantielle** (rapport de tuiles ≥ 2, persistant jusqu'à la fin, ≥ 2 000 tuiles) it3 vs v5 sur NA : médiane décision 525 (quartiles 100–800). Dans les 22 paires « v5 gagne / it3 perd » : quand it3 **meurt**, divergence précoce (décisions 50–525, 6 cas) ; quand it3 **survit et perd**, divergence tardive (675–1 425) ou aucune (16 cas). Comme les apparitions diffèrent, la divergence précoce mêle position et politique.
- **Registre (débits par 100 décisions vivantes, ratios de sommes, PAS de quotas)**, NA, v5 / it3 : ATTACK_NEUTRAL 16,9 / 16,1 ; ATTACK_PLAYER 18,0 / 17,3 ; BOAT 9,4 / 8,6 ; BUILD_City 15,5 / 13,7 ; Port 0,41 / 0,68 ; Factory 1,7 / 2,1 ; UPGRADE 3,8 / 2,9 ; NUKE_Atom 0,73 / 0,50 ; ALLY_REQUEST 10,8 / 11,6. Dans la strate dense, les débits sont presque identiques (AN 15,8/15,9, AP 19,0/17,7, City 16,2/14,2, NUKE 0,53/0,54). Acceptation ATTACK_NEUTRAL 0,26 (v5) contre 0,18 (it3) ; efficacité des attaques sur joueurs 0,87 des deux côtés. **Les fréquences par type ne distinguent pas v5 et it3 à position comparable** : la différence, si elle existe, porte sur les quantités, cibles et moments, que le registre n'enregistre pas.
- **SAM / navires de guerre / MIRV / bombe H** : 0 construction de SAM, 0 MIRV, 0 bombe H par les trois agents (le professeur v5 n'a pas de règle pour eux) ; le seul armement émis est la bombe A. Les débits n'indiquent donc pas une sous-émission d'armes propre aux élèves ; c'est une **lacune du professeur**, héritée.
- **Morts** (fenêtre `fin_trace` des 14 dernières décisions) : attaquants **exclusivement NATION** (NA : v5 127, it2b 232, it3 276 attaques vues ; 0 bot) ; réserve (troupes/max) au début de la fenêtre médiane v5 0,84, it3 0,72 : les élèves ne meurent pas « à vide » mais submergés par des nations bien plus grosses. it3 : 24/29 morts NA en strate dense.
- **NON OBSERVABLE dans sel78** : identité/taille du vainqueur et des voisins, quantités envoyées par ordre, cibles, alliances acceptées, frappes reçues, retombées, commerce par source, phase de chaque action. D'où le rejeu.

## 6. Rejeu de diagnostic (6 graines NA, ≤ 2 travailleurs, `nice 15`, PPO non interrompu)

**Protocole.** `ofsi/rl2/diag_na_replay.py`, mêmes graines moteur, graine de décodage (`hash`), drapeaux, horizon 2 500 et profil que sel78 ; `OFSI_NAVAL_TRACK=1` (lecture seule, vérifié par `test_obs_v4`) ; traces des 500 premières décisions (`trace_*.jsonl`) ; **journal de suivi en lecture seule** toutes les 5 décisions (`suivi_*.json` : mes tuiles/troupes/or, meneur global = max des joueurs listés et du résumé des non listés, seuil de victoire réel `state.win`, attaques entrantes, voisins, alliés) et, toutes les 25 décisions, la commande daemon `census` (lecture seule : unités de TOUS les joueurs par type, compteur de MIRV lancés, tuiles irradiées). Graines (sélection stratifiée, RÉTROSPECTIVE, choisie sur les issues sel78 : 5/6 où v5 gagne et it3 perd, donc biaisée en faveur de v5) : bg78000137 et 153 (NA-100, v5 gagne, it3 meurt), 096 et 114 (NA-20, v5 gagne, it3 survit et perd), 095 (NA-20, les deux perdent), 146 (NA-100, témoin : it3 gagne). Conditions : `natif:it3`, `natif:v5`, `force:it3@v5` (it3 joue mais son ordre SPAWN est remplacé par la tuile ACCEPTÉE de v5 sur la même graine), `force:v5@it3` (inverse). Une seule intervention (la tuile) ; même RNG de décodage. 24 parties, 0 erreur. Deux lancements interrompus par moi pour ajouter le suivi puis le recensement sont conservés (`v0_sans_suivi/`, `v1_sans_census/`) ; leurs parties natives reproduisaient déjà sel78.

### 6.1 Déterminisme (OBSERVÉ)
Les **12 rejeux natifs** (6 graines × v5/it3) reproduisent **exactement** sel78 sur les 9 champs comparés (fin, victoire, survie, tick, décisions, `tuiles_hist`, tuiles finales, rang, part) : l'enveloppe de suivi + recensement n'altère pas la partie ; les interventions sont donc comparées à des références fidèles.

### 6.2 Résultats de l'intervention « tuile d'apparition » (CALCULÉ, `analyse_rejeu.json`)

| graine | bots | v5 @ tuile v5 (natif) | it3 @ tuile v5 | it3 @ tuile it3 (natif) | v5 @ tuile it3 |
|---|---|---|---|---|---|
| 095 | 20 | S r2 0,094 | **G 0,602** | M (tick 15 282) | S r5 0,011 |
| 096 | 20 | G 0,515 | S r2 0,372 | S r3 0,143 | G 0,475 |
| 114 | 20 | G 0,604 | **G 0,656** | S r2 0,383 | S r2 0,385 |
| 137 | 100 | G 0,632 | S r2 0,367 | M (tick 5 922) | S r7 **0,002** |
| 146 | 100 | G 0,492 | S r2 0,370 | G 0,522 | **M** (tick 14 422) |
| 153 | 100 | G 0,648 | S r3 0,031 | M (tick 10 582) | **M** (tick 19 362) |
| **total** | | **5 G, 6 S** | **2 G, 6 S** | **1 G, 3 S** | **1 G, 4 S** (dont 2 à ≤ 1 %) |

(G = victoire, S = survie sans victoire, M = mort ; rN = rang ; nombre = part de territoire finale.)

- **Effet de la tuile, même agent** : v5 passe de 5 G / 6 S à 1 G / 4 S (dont deux quasi éliminés) quand on le place sur la tuile d'it3 (4 paires discordantes, toutes dans le même sens ; McNemar exact p = 0,125) ; it3 passe de 1 G / 3 S à 2 G / 6 S sur la tuile de v5 (survie : 3 discordantes de même sens, p = 0,25). **Sens identique dans les deux directions** ; n = 6, aucune significativité.
- **Effet de la politique, tuile fixe** : sur les tuiles de v5, v5 5 G contre it3 2 G (discordantes 4 contre 1, p = 0,375 ; part moyenne 0,498 contre 0,400) ; sur les tuiles d'it3, 1 G contre 1 G (part 0,175 contre 0,145). La survie est identique à tuile fixe (6/6 contre 6/6 ; 3/6 contre 4/6).
- **Court terme : à tuile identique, les trajectoires précoces sont quasi identiques** (tuiles aux décisions 50 / 100) : 137 tuile dense : it3 6 560 / 6 560, v5 forcé 6 577 / 6 577 (les deux **calent** pendant ≥ 50 décisions) ; 096 tuile peu dense : v5 21 208 / 59 787, it3 forcé 21 178 / 64 194 ; 114 : 22 595 / 45 839 contre 21 510 / 36 365 ; 153 dense : 3 811 / 3 811 contre 4 305 / 4 305 ; 146 dense : 4 345 / 4 345 contre 2 785 / 2 786. **Le calage précoce en zone dense n'est pas un défaut de l'élève : le professeur cale de la même manière au même endroit.** Les écarts de politique n'apparaissent qu'à partir des décisions 200–400 et sont de signe variable : sur les tuiles de v5, it3 a autant ou plus de tuiles que v5 à la décision 200 dans 5/6 graines (moins seulement en 095) ; sur les tuiles d'it3, v5 a plus de tuiles à la décision 400 dans 4/6 graines (095, 114, 137, 153) et moins dans 2 (096, 146).
- **Fractions envoyées** : la fraction médiane d'ATTACK_PLAYER d'it3 (0,49–0,68 dans ses parties natives denses) se retrouve chez v5 placé au même endroit (0,625 en 137 et 146) : elle dépend de l'état (rapport troupes/défenseur), pas d'un défaut d'imitation. Hypothèse « l'élève sur-engage ses troupes » **non soutenue**.
- **Alliances** : it3 et v5 cumulent 41–52 alliances simultanées avant la décision 200 dans tous les rejeux (mode `threats` hérité) : commun aux deux, non discriminant. Le moteur interdit d'attaquer un allié (`PlayerImpl.canAttackPlayer` → `isFriendly`) ; dans bg78000137 (it3 natif) l'agent reste à 6 560 tuiles, troupes au plafond (479k/490k), 2 voisins nations, 47 alliés, de la décision 40 à 140 pendant que le meneur passe de 18k à 100k tuiles : **auto-enclavement plausible**, mais observé aussi chez v5 au même endroit (6 577 tuiles figées) — ce n'est donc pas ce qui distingue les agents.
- **Naval** (`naval_transports`) : transports perdus 44/327 (it3 natif), 76/493 (v5 natif), 52/490 (it3 sur tuile v5), **166/494 (v5 sur tuile it3)** : la perte navale dépend surtout de la position. Rien n'indique un défaut naval propre à l'élève.

### 6.3 Pourquoi un agent qui survit (et même domine) ne gagne pas : MIRV des nations (OBSERVÉ dans le moteur + rejeu)
- Code (`packages/engine/src/execution/nation/NationMIRVBehavior.ts`) : une nation Medium dotée d'un silo et de l'or nécessaire envisage un MIRV (hésitation 1/4) contre : (1) un joueur qui lui a envoyé un MIRV, (2) **« déni de victoire »** : tout joueur ≥ 65 % de TOUTE la terre, (3) **« anti-rouleau-compresseur »** : le joueur ayant le plus de villes s'il en a > 10 et ≥ 1,5 × le second ; la décision tient compte de la couverture SAM de la cible (`isWorthMirving`).
- Rejeu (`mirv_events`, association temporelle ; la cible n'est pas journalisée) : sur les 24 parties, **28 hausses du compteur global de MIRV surviennent alors que l'agent est le plus gros : 24 coïncident avec une chute > 10 % de ses tuiles**, de l'ordre de la hausse des tuiles irradiées ; sur 24 hausses survenues quand un autre mène, les tuiles de l'agent ne baissent pas dans 21 cas. Exemples : bg78000096 it3 natif, meneur avec 64 % de la terre (décision 775, tick ≈ 15 700) : 773k → 571k tuiles (irradiées +197k), puis 557k → 381k (+163k, déc. 1 025), 413k → 278k (+132k, déc. 1 150) ; finit 3e avec 14 %. Les autres joueurs possèdent 23 à 41 SAM ; l'agent aucun. Même motif : 146 it3 (2 frappes en tête, gagne quand même), 114 it3 (1 frappe en tête à 42 %, finit 2e), 096 v5 (4 frappes en tête, gagne), 153 v5 (1 frappe à 64 %, gagne), 114 v5 (2), 146 v5 (2) ; quand un AUTRE mène (137 v5, déc. 775), l'agent en profite (117k → 216k) et gagne. Chaque MIRV détruit ≈ 45–50 villes sur la carte (247 → 199 en 096).
- Ampleur dans les 810 parties (JSON, signature non spécifique : ≥ 1 chute de ≥ 20 % des tuiles en 25 décisions alors que l'agent tient ≥ 25 % de la terre) : NA v5 22/28 victoires et 34/46 défaites-survie ; it3 5/11 et 31/50 ; Europe v5 17/28 et 34/49 ; **Asia ≈ 0** (victoires vers le tick 7 000–9 000, avant que l'économie nucléaire des nations ne mûrisse). Défaites-survie ayant tenu ≥ 40 % de la terre puis fini ≤ 60 % de leur maximum : NA v5 9, it2b 10, it3 14 ; Europe v5 13, it2b 24, it3 17.
- **Aucun agent ne construit de SAM** (0 dans 810 parties ; le professeur v5 n'a pas de règle SAM ; l'élève hérite de cette lacune). Effet causal d'une défense SAM sur la victoire : **non mesuré**.

## 7. Causes classées par solidité de preuve

1. **Choix d'apparition des élèves (fort, observationnel + interventionnel sur 6 graines)** — l'argmax du pointeur (`spawngreedy`) concentre it3/it2b dans la zone la plus dense en nations de NorthAmerica (médiane 35 nations à < 400 tuiles contre 13 pour v5, dont l'apparition est aléatoire parmi les ex æquo). Preuves : standardisation (≈ 10 des 17 victoires d'écart v5−it3, IC large) ; à tuile identique it2b ≈ it3 ; l'intervention de tuile change l'issue dans le même sens pour les deux agents et rend les trajectoires précoces identiques ; v5 meurt ou s'effondre sur 4/6 tuiles d'it3. Portée : explique l'essentiel de l'écart it3 < it2b sur NA et du déficit de conversion d'it3 à NA-20 ; **mécanisme exact** (enclavement par nations, terre libre faible, pertes navales accrues) seulement partiellement décrit ; le descripteur `nat_r400` ne capte qu'une partie de l'effet (la standardisation sous-estime probablement l'effet de position : v5 survivait 10/10 à `nat_r400` > 30 dans sel78 mais meurt 2/6 sur les tuiles exactes d'it3).
2. **Limite commune professeur + élèves : victoire = être le plus gros au croisement du seuil d'overtime, sous frappes MIRV des nations contre le meneur, sans SAM (fort comme mécanisme, effet sur le taux de victoire non mesuré)** — moteur lu, coïncidences MIRV/chute observées dans les rejeux (24/28 événements où l'agent mène), signature fréquente dans les JSON ; explique pourquoi v5 ne gagne que ≈ 30 % sur NA (et Europe) alors qu'il survit à ≈ 82 % ; Asia (25 nations, victoire avant l'overtime) y échappe.
3. **Déficit de politique à position comparable (modéré, imprécis)** — survie NA-100 : composante « politique » 13,4 [3,6 ; 22,6] en standardisation grossière ; mais à tuile identique dans le rejeu, survie égale (6/6, 3/6 contre 4/6). Victoires à tuile v5 : 5 contre 2 (p = 0,375), alors que la croissance d'it3 y est égale ou supérieure à celle de v5 jusqu'à la décision 200 dans 5/6 graines : l'écart résiduel porterait plutôt sur la **conversion en fin de partie** (finir premier sous les frappes) que sur l'expansion. Direction plausible, ampleur indéterminée.
4. **Non soutenus / réfutés à ce niveau de preuve** : sous-émission d'un type d'action (débits par décision quasi identiques à position comparable) ; fractions excessives (dépendent de l'état, identiques chez v5 au même endroit) ; alliances (communes) ; naval propre à l'élève (pertes dictées par la position) ; censure à l'horizon (0 cas) ; cibles absentes des candidats (la sélection des 64 joueurs observés priorise la frontière commune ; non mesuré directement, peu probable) ; « le naval est la cause » (aucun indice).
5. **Non observables ou non testés** : identité du vainqueur et sa trajectoire dans sel78 (seulement dans les 24 rejeux) ; cible exacte de chaque MIRV ; commerce par source ; positions des bots ; effet d'une défense SAM ; effet d'un choix d'apparition fondé sur la géographie ; diplomatie fine (alliances acceptées par qui, ruptures).

## 8. Propositions (générales, géographie/état ; AUCUNE n'est revendiquée)

- **P1 — Apparition fondée sur l'état géographique, pas sur l'argmax d'une imitation de tirage aléatoire.** L'imitation d'un départage aléatoire produit un argmax arbitraire et concentré. Options à comparer : (a) échantillonner le pointeur d'apparition (comme v5, aléatoire parmi ex æquo) ; (b) score géographique général calculé à l'état initial (densité de nations, terre accessible avant contact `vor_terre`, coût de terrain, rivage) ; (c) apprendre l'apparition par RL/bandit sur l'issue. Mesure : nouvelles graines pré-enregistrées, comparaison appariée par graine, mêmes agents de jeu, résultats par carte (NA, Europe, Asia et cartes non vues) ; garde-fou Europe (où l'argmax actuel tombe en zone peu dense et croît vite).
- **P2 — Mesurer l'apparition séparément du jeu.** Toute comparaison « appariée » future devrait aussi proposer un bras à **tuile d'apparition imposée identique** pour tous les agents (comme `force:`), afin de séparer politique de jeu et choix d'apparition.
- **P3 — Défense anti-MIRV et gestion de la domination (professeur ET élève).** Le professeur n'a ni SAM ni gestion du seuil d'overtime. Pistes générales : construire des SAM proportionnés aux silos ennemis observés quand on mène ; éviter de déclencher la règle « anti-rouleau-compresseur » (nombre de villes ≥ 1,5 × le second) inutilement ; chronométrer la domination par rapport au seuil d'overtime. À tester d'abord sur un professeur modifié (règle explicite), une modification à la fois, apparié et pré-enregistré, puis seulement ensuite en données d'imitation.
- **P4 — Instrumentation** : ajouter au JSON d'évaluation (additif, lecture seule) le suivi meneur/seuil, le recensement MIRV/SAM/irradiation, la tuile acceptée de TOUS les agents et l'identité/type du vainqueur ; sans cela la classe « victoire d'un autre malgré survie » reste opaque.

**Prochaines expériences recommandées (toutes sur graines NEUVES, pré-enregistrées ; jamais 82 M+ ni GiantWorldMap/Australia/MiddleEast ; 78 M réservé à ce diagnostic rétrospectif) :**
1. E1 (peu coûteux, décisif pour la cause 1) : it3 avec pointeur d'apparition **échantillonné** vs `spawngreedy`, puis it3 avec apparition **imposée** = tuile de v5, sur un bloc neuf NA/Europe/Asia × 20/100 bots ; critères et taille fixés à l'avance (puissance via `ofsi/power.py`).
2. E2 (cause 2) : v5 + règle SAM/gestion de domination vs v5, apparié, bloc neuf ; mesurer victoires, survie, nombre de chutes après MIRV, part au croisement du seuil.
3. E3 : à tuile imposée identique, it3 vs v5 sur ≥ 90 graines pour quantifier la composante « politique » restante (croissance décisions 200–400, survie NA-100).

## 9. Limites

- Rétrospectif sur des graines déjà utilisées (H5) ; strates choisies après inspection ; p brutes ; nombreuses comparaisons ; aucun résultat confirmatoire.
- Le rejeu porte sur **6 graines choisies sur leurs issues** (biais de sélection : v5 gagne natif dans 5/6, régression vers la moyenne attendue) ; une intervention ne change que la tuile mais toute la suite de la partie diverge (chaos) : une seule partie par condition ne mesure pas un effet moyen.
- Descripteurs géographiques approximatifs (résolution 1/4, bots ignorés, voie terrestre seulement) ; la position exacte compte au-delà de `nat_r400`.
- Les événements MIRV sont des associations temporelles (compteur global + chute de mes tuiles + hausse des irradiées) ; la cible n'est pas journalisée ; la règle exacte déclenchée (déni de victoire, villes, riposte) n'est pas distinguée.
- Les débits du registre sont agrégés par partie (pas de phase) ; acceptation = critère d'état indirect ; efficacité d'attaque = gain de tuiles 12 décisions plus tard (grossier).
- Le PPO local a tourné en parallèle (charge ≈ 4–5,6 sur 4 cœurs) ; sans effet sur les résultats (déterminisme vérifié), seulement sur la durée.

## 10. Résumé (15 lignes)

1. Faits vérifiés : recomptes STR-087 exacts (NA victoires v5 28, it2b 20, it3 11 /90 ; NA-100 part it3 13,12 % vs v5 28,62 %) ; 0 censure à l'horizon sur 810 parties.
2. Sur NA/Europe, la victoire se décide par l'overtime : le plus gros au croisement du seuil (tick ≈ 24–27k) ; Asia finit avant (≈ 8k).
3. Défaite avec survie = 2e place le plus souvent (rang 2 : 15/22 v5, 15/29 it3 à NA-20), souvent après avoir tenu ≥ 40 % de la terre.
4. Les apparitions ne sont pas appariées : 89/90 tuiles différentes v5/it3 sur NA ; les élèves (argmax) se concentrent en zone dense (35 nations < 400 tuiles vs 13).
5. Cause 1 (forte) : position d'apparition — ≈ 10/17 victoires d'écart par standardisation ; à tuile identique it2b ≈ it3 ; rejeu : échanger la tuile déplace l'issue dans le même sens pour v5 et it3 (n = 6, p ≥ 0,125).
6. À tuile identique, croissance précoce identique (le professeur cale aussi en zone dense) : le calage précoce n'est pas un défaut d'élève.
7. Cause 2 (forte comme mécanisme, limite commune) : MIRV des nations contre le meneur ; 24/28 événements avec chute > 10 % quand l'agent mène ; aucun SAM chez aucun agent.
8. Cause 3 (modérée) : écart de politique résiduel, plutôt sur la conversion finale (à tuile v5 : 5 victoires v5 vs 2 it3) et la survie NA-100 (standardisation +13 [4 ; 23]).
9. Non soutenus : sous-émission d'un type d'action, fractions excessives, alliances, naval propre à l'élève, candidats manquants.
10. Inconnu : effet causal moyen de la tuile (n = 6), effet d'une défense SAM, cible exacte des MIRV, identité du vainqueur dans sel78.
11. Tout est rétrospectif (graines 78 M, déjà utilisées) et exploratoire ; aucune amélioration revendiquée.
12. Prochaine expérience E1 : pointeur d'apparition échantillonné et/ou tuile imposée vs argmax, graines neuves pré-enregistrées, NA/Europe/Asia.
13. E2 : professeur v5 + règle SAM/gestion de domination vs v5, apparié, graines neuves.
14. E3 : it3 vs v5 à tuile imposée identique (≥ 90 graines) pour isoler la composante politique.
15. Instrumenter les évaluations (suivi meneur/seuil, recensement MIRV/SAM, vainqueur) : sans cela « survie sans victoire » reste opaque.
