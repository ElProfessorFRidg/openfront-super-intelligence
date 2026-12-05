# Diagnostic NorthAmerica (STR-087) : pourquoi les élèves (et le professeur) gagnent peu

Date : 2026-12-05. Branche `main-vl3jm6`. Auditeur : sous-agent Opus indépendant.
**Statut : diagnostic RÉTROSPECTIF et EXPLORATOIRE.** Les graines bg78000001–270 ont déjà servi au verdict H5 ; tout ce qui suit est descriptif ou porte sur un petit rejeu de diagnostic (6 graines). Les p-valeurs (McNemar exact, Fisher exact) sont brutes, non corrigées, et ne confirment rien. Aucune causalité n'est revendiquée sans intervention ; les interventions faites ici portent sur 6 graines et ne sont que des indices.

Légende : **OBSERVÉ** = lu tel quel dans un fichier ; **CALCULÉ** = dérivé par un script versionné ; **HYPOTHÈSE** = non démontré.

Fichiers produits :
- scripts : `ofsi/rl2/diag_na_geo.py` (géographie d'apparition), `ofsi/rl2/diag_na_tableau.py` (recomptes, tableaux, statistiques), `ofsi/rl2/diag_na_replay.py` (rejeu avec apparition forcée + journal de suivi en lecture seule) ; tests `ofsi/rl2/test_diag_na.py` (10/10 : `PYTHONPATH=. python ofsi/rl2/test_diag_na.py`) ;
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
7. **Mécanismes candidats observés dans les rejeux** (6 graines, traces détaillées) : voir §6 — auto-enclavement (troupes au plafond, voisins nations, jusqu'à 47 alliances simultanées, aucune expansion pendant 100 décisions) et effondrement brutal d'un meneur à 62–64 % de la terre **sans attaque terrestre entrante** (signature compatible avec une frappe MIRV des nations, dont le moteur prévoit la riposte contre le meneur ; aucun agent ne construit de SAM).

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

RÉSERVÉ — complété après les rejeux.

## 7. Causes classées par solidité de preuve

RÉSERVÉ.

## 8. Propositions (générales, non revendiquées)

RÉSERVÉ.

## 9. Limites

RÉSERVÉ.
