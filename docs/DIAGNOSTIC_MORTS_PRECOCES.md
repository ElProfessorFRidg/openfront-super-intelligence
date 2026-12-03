# Diagnostic des morts précoces — bc_v5_spawn_it1 e08 face au professeur v5 (2026-12-03)

Statut : **diagnostic (OBSERVÉ / contrefactuels appariés locaux), pas une preuve de force**. n petit : tous les chiffres sont des comptes bruts sur 5 à 11 parties de sélection déjà consommées (bg72000001–030) ; aucune statistique inférentielle n'est revendiquée.
Données d'entrée : `benchmarks/sel_sg_it1_e08_n30.json` (e08, décodage `spawngreedy:`, OFSI_OBS=v3, OFSI_FRACS=fine, OFSI_SPAWNFEAT=share, horizon 2500) et `benchmarks/long_v5_n30.json` (v5, mêmes specs, horizon 2500). Comparaisons auxiliaires : e05, e07, spawn_latest.
Sorties (worktree) : `reports/diag_morts/` (rejeux JSON, résumés), outils `ofsi/rl2/diag_deaths.py` (pilote de rejeu lecture seule, relais d'agents, apparition forcée), `diag_deaths_summary.py`, `diag_deaths_compare.py`, `diag_deaths_actions.py`, `diag_deaths_cf.py`, `diag_deaths_swap.py`, `diag_spawn_density.py`.
Garde-fous respectés : aucune écriture dans runs/ data/ benchmarks/ du dépôt principal, aucune règle de jeu modifiée, aucune graine ≥ 82 000 001 ni carte réservée, pas de réseau. Voie rapide par défaut (OFSI_FAST=1) partout ; la restauration de snapshot n'a PAS été utilisée (les contrefactuels sont des rejeux déterministes depuis le début avec changement d'agent à la décision K, voir § 4).

## 0. Reproductibilité (FAIT, vérifié)
- **Les 11 morts d'e08 sont reproduites à l'identique** (décision et tick de mort, `tuiles_hist` complet) en rejouant la spec avec la même fonction `eval_big.play` (`reports/diag_morts/summary_e08.json`, champ `fidele_a_l_eval`).
- **Défaut de reproductibilité trouvé dans `eval_big` (agents neuronaux)** : `NeuralAgent.__init__` fait `torch.manual_seed(seed)` PUIS construit le modèle s'il n'est pas déjà dans le cache du processus ; l'initialisation des poids consomme le RNG. La 1re partie de chaque worker (ici ids 1–4, 4 workers) est donc décodée avec un autre flux que les suivantes. Les ids 2 et 4 ne se reproduisent qu'à cache FROID, les autres qu'à cache CHAUD. Conséquence : le résultat d'une partie dépend de sa position dans la file des workers (pas seulement de la spec). À corriger (ex. `isolate_rng` ou re-seed après construction) avant toute nouvelle évaluation ; les évaluations existantes restent valides comme échantillons, mais ne sont pas rejouables sans connaître l'état du cache.
- Le même défaut montre l'**ampleur du bruit de décodage** : rejouer avec l'autre flux donne une autre partie — id 2 : mort (d695) → **victoire** ; id 4 : mort d512 → mort d373 ; id 19 : mort d143 → survit jusqu'à d977 (défaite par vainqueur adverse).
- v5 rejoué en voie rapide : préfixes de `tuiles_hist` identiques à `long_v5_n30` (voie de référence) sur les 11 parties rejouées (horizon tronqué à mort e08 + 150, sauf id 16 non rejoué en entier).

## 1. Quand et comment e08 meurt (FAITS, 11 parties)
Tableau (rejeux fidèles ; d = décision, 1 décision = 20 ticks ; « tueur » = attaquant principal des 15 dernières décisions ; source `summary_e08.json`, `compare.json`) :

| id | carte/bots | mort d / tick | pic tuiles (tick) | tueur (troupes, tuiles) | 1re attaque du tueur | v5 même graine |
|---|---|---|---|---|---|---|
| 2 | Europe/20 | 695 / 14 082 | 65 875 (11 802) | NATION 3,16 M, 172 k | 11 762 | survit (défaite autre vainqueur d1157) |
| 4 | Europe/20 | 512 / 10 422 | 53 002 (4 722) | NATION 1,88 M, 71 k | 10 222 | survit (défaite autre vainqueur) |
| 5 | Europe/20 | 150 / 3 182 | 17 670 (1 482) | NATION 1,20 M, 82 k | 2 622 | **meurt aussi** (d246) |
| 8 | Europe/100 | 103 / 2 242 | 13 142 (1 102) | NATION 265 k, 15 k | 1 122 | **meurt aussi** (d218) |
| 9 | Europe/100 | 211 / 4 402 | 30 466 (1 742) | NATION 832 k, 134 k | 4 362 | victoire |
| 11 | NorthAmerica/20 | 417 / 8 522 | 31 041 (6 202) | NATION 668 k, 75 k | 8 502 | survit (défaite autre vainqueur) |
| 12 | NorthAmerica/20 | 478 / 9 742 | 140 344 (7 802) | NATION 4,52 M, 260 k | 7 802 | victoire |
| 16 | NorthAmerica/100 | 1257 / 25 322 | 148 147 (9 422) | NATION 1,39 M | 25 102 | survit (défaite autre vainqueur) |
| 17 | NorthAmerica/100 | 562 / 11 422 | 52 499 (6 162) | NATION 702 k, 24 k | 10 742 | survit (défaite autre vainqueur) |
| 19 | NorthAmerica/100 | 143 / 3 042 | 8 666 (1 902) | NATION 478 k, 26 k | 1 722 | victoire |
| 20 | NorthAmerica/100 | 377 / 7 722 | 18 606 (2 862) | NATION 480 k, 26 k | 1 362 | victoire |

- **Cause immédiate, 11/11** : attaque terrestre d'une NATION (jamais un bot ni un joueur humain) dont les troupes dépassent nettement les nôtres (souvent ×2 à ×10). Ce n'est jamais un effondrement économique ni l'absence d'or : à la mort l'or est souvent ÉLEVÉ et non dépensé (ex. id 19 : 107 000 d'or à la mort ; id 9 : 96 000).
- **Profil temporel** : la mort n'est pas un choc isolé mais l'aboutissement d'une **érosion** : pic de territoire atteint tôt (tick 1 100–12 000) puis déclin, avec des périodes longues sous attaque. Dans 3 cas (9, 11, 16) le tueur frappe une seule fois, 2–11 décisions avant la mort, avec une armée bien supérieure (coup unique d'une nation plus forte) ; dans les autres, le tueur attaque pendant 20–159 décisions.
- **Contre-attaque/provocation** : dans 4 parties e08 avait lui-même attaqué le futur tueur (id 8 : 6 décisions, 11 : 5, 19 : 6, 20 : **58**). id 19 : à d133 e08 lance ATTACK_PLAYER avec ≈ 63 % de ses troupes (344 k → 128 k) ; l'attaque entrante de 395 k arrive à d135 et le tue en 8 décisions.
- **Envois massifs** : à d465 (id 12), un ATTACK_PLAYER vide ≈ 94 % de la réserve (2,22 M → 136 k) au moment où une nation de 4,5 M attaque → mort 13 décisions plus tard. Sur les fenêtres communes, e08 subit 86 chutes de troupes > 60 % sans attaque entrante (envois propres) contre 27 pour v5 (10 parties ; métrique grossière, `compare.json`).
- **Transports** : un transport est actif dans 35–86 % des décisions des parties de mort (`pas_avec_transport_pct`) ; plateaux de tuiles longs (id 11 : 131 décisions à 8 596 tuiles ; id 16 : 386 décisions) : l'agent est enclavé et continue d'émettre ATTACK_NEUTRAL/BOAT sans effet (ledger : 81–83 % des ATTACK_NEUTRAL d'e08 « rejetés ou sans effet »).

## 2. Où la trajectoire diverge de v5 sur la même graine (FAITS)
- **L'apparition diffère dans 11/11 parties** (distance 300–1 581 tuiles). La comparaison « même graine » n'est donc PAS appariée au niveau de l'état : la divergence de territoire apparaît dès les décisions 9–58 (tick 400–1 400) et celle des troupes dès d16–87 (`compare.json`, critère : < 60 % de v5 pendant ≥ 5 décisions consécutives). Les écarts d'or (e08 tombe à ≈ 3 000 d'or plusieurs fois avant tick 2 400) et de villes (≥ 2 bâtiments éco de retard) viennent ensuite (tick 760–4 500).
- Exemple id 19 : tick 2 000 : e08 7 306 tuiles / 264 k troupes / 0 ville, v5 29 959 / 1,29 M / 1 ville ; au tick de la mort d'e08 (3 022), v5 a 29 962 tuiles et 1,45 M troupes.
- **Profil d'actions sur les 100 premières décisions** (10 parties, actions ÉMISES ; `actions_fenetre_100.json`) : ATTACK_NEUTRAL e08 126 vs v5 298 (≈ ×2,4 de moins), ATTACK_PLAYER 165 vs 209, BOAT 35 vs 31, ALLY_REQUEST 542 vs 549, BUILD_City 4 vs 6, BUILD_Defense Post 7 vs 0. Décisions passées sous attaque entrante (fenêtre commune) : **e08 1 310 vs v5 338** ; au tick 1 000–3 000 v5 a typiquement 2–5× plus de troupes.
- Économie sur les parties entières (ledger publié, taux par décision, NorthAmerica) : BUILD_City e08 0,017 vs v5 0,171 ; Factory 0,002 vs 0,017 ; UPGRADE 0,000 vs 0,039 (biaisé par la durée : v5 joue plus longtemps et plus riche, voir § 3).

## 3. Schéma récurrent : apparition (FAITS) et ce qu'elle n'explique pas (contrefactuel)
- **Apparition déterministe et concentrée** : `spawngreedy` prend l'argmax du pointeur ; les caractéristiques des candidats sont seulement (x/W, y/H, part de masse terrestre) et tous les candidats du continent principal ont la même masse. Le réseau tombe ainsi sur une même région par carte : NorthAmerica = Amérique centrale / golfe du Mexique (Guatemala, Honduras, Louisiane : nation la plus proche à 11–93 tuiles), Europe = Balkans (Bulgarie/Serbie, 51–203 tuiles) ou steppe russe/kazakhe, Asie = steppe vide (237–380 tuiles de toute nation). v5 tire au hasard parmi les candidats de masse maximale (`teacher_v2.py:48`) : Alaska, Yukon, Canada, Californie…
- Issues e08 par région (comptes bruts, `spawn_density.json`) : Europe, apparition Balkans (y ≥ 960) 5 morts / 6, apparition steppe (y ≤ 900) 0 mort / 4 ; Asie 10 victoires / 10 ; NorthAmerica 6 morts / 10, toutes apparitions dans la zone dense. Même tendance chez e05/e07/spawn_latest (NorthAmerica : 7, 7, 10 morts / 10).
- **Échange d'apparition (contrefactuel, `swap_summary.json`)** — même graine, apparition forcée sur le candidat de l'autre agent ; horizon de suivi = mort e08 + 200 décisions (≤ 800) ; id 16 exclu (mort d'origine à d1257 > 800) :
  - **v5 placé à l'apparition d'e08 : survit 9/10** (meurt seulement id 8, à d169 au lieu de d103 pour e08). Dans id 5 et 8, v5 meurt à SA propre apparition dans l'éval d'origine.
  - **e08 placé à l'apparition de v5 : survit 7/10** à l'horizon de suivi (2, 4, 5, 8, 11, 12, 19), meurt 3/10 (9 à d194, 17 à d518, 20 à d458).
  - Lecture : l'apparition dense **aggrave** (e08 survit plus souvent ailleurs) mais **ne suffit pas** : v5 survit presque toujours aux apparitions d'e08. Le déficit est d'abord dans la politique (expansion, gestion de la réserve), l'apparition le rend fatal plus souvent. ATTENTION biais de sélection : ces 10 parties sont choisies parce qu'e08 y est mort ; toute perturbation (même seulement du RNG) en sauve une partie (voir témoins § 4 et § 5).

## 4. Contrefactuels appariés : v5 prend la main ≈ 1 000 ticks avant la mort (`cf_summary.json`)
Méthode : rejeu déterministe depuis le début (pas de restauration de snapshot), e08 jusqu'à la décision K1 = mort − 50 (≈ 1 000 ticks avant), puis (a) **v5 pendant 50 décisions** puis e08 de nouveau (`v5_fenetre`), (b) **v5 jusqu'à la fin** (`v5_definitif`), (c) **témoins de perturbation** : e08 continue mais le RNG de décodage est ré-initialisé (graines 1, 2, 3) à K1+1. Suivi jusqu'à mort d'origine + 150 décisions (≈ 3 000 ticks) : **survie LOCALE**. Porte de fidélité : les K1−1 états enregistrés (tick, tuiles, troupes, or, unités) doivent égaler le rejeu fidèle — **25/25 portes passées**. Limites : le professeur v5 démarre en cours de partie avec un historique vide (`hist`, `last_boat`) ; un seul échantillon par bras v5 (v5 est déterministe) ; 3 témoins seulement.

| id | K1 (tick) | v5 fenêtre 50 | v5 définitif | témoins RNG (survie /3) |
|---|---|---|---|---|
| 19 NA/100 | 93 (2 042) | survit | survit | 1/3 |
| 9 Europe/100 | 161 (3 402) | meurt d201 | meurt d201 | 0/3 |
| 20 NA/100 | 327 (6 722) | meurt d524 (mort retardée de 147 déc.) | survit | 0/3 |
| 12 NA/20 | 428 (8 742) | survit | survit | **3/3** |
| 17 NA/100 | 512 (10 422) | survit | survit | 1/3 |

- Comptes bruts : v5 définitif 4/5, v5 fenêtre 3/5, témoins RNG 5/15. Hors id 12 (où n'importe quelle perturbation suffit : la mort y est un accident d'échantillonnage — un envoi de 94 % de la réserve), v5 définitif 3/4 contre témoins 2/12. **Indicatif** (n = 4–5 parties) : à 1 000 ticks de la mort, la position d'e08 est souvent encore sauvable par la politique v5, mais une fenêtre de 50 décisions ne suffit pas toujours (id 20 : e08 reperd après avoir repris la main).
- id 9 : perdu même pour v5 à 1 000 ticks (le tueur, 832 k troupes, frappe une seule fois à 2 décisions de la mort contre ≈ 100 k) — contrefactuels plus précoces : voir § 5.

## 5. Compléments en cours
(à compléter : prise de main plus précoce id 9 (K1 = 111, 61), id 11 ; témoins RNG de partie entière (graines de décodage 1, 2) ; traces de décisions sur 150 décisions — fractions et disponibilité d'ATTACK_NEUTRAL.)
