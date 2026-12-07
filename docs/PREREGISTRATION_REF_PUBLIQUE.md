# Pré-enregistrement : comparaison avec une référence publique (josh-freeman « AlphaFront » v19b)

**Rédigé le 2026-12-07 à 16:55 UTC, AVANT toute partie d'évaluation de `ext:alphafront`.** Seule une partie de fumée (Iceland, graine textuelle `alphafront-smoke-0`, 150 décisions) a été jouée, pour vérifier l'absence d'erreur technique. Son issue n'a pas été interprétée. Ce document est figé par son commit ; toute modification ultérieure prend la forme d'un **amendement daté, ajouté avant le lancement** et jamais après avoir vu un résultat.

## 1. Question
MISSION.txt exige une comparaison statistique avec les meilleures références publiques accessibles. La référence est le réseau public josh-freeman/openfront-rl v19b (poids MIT, HF `mischievers/openfront-rl-agent`, `v19b/best_model.pt`, SHA-256 `27c58dc5…821868`). Il est exécuté dans **notre** arène par la réimplémentation en salle blanche `ext:alphafront:v19b` (branche `ext-alphafront`, PR n°6 ; spécification `docs/SPEC_ALPHAFRONT.md`). Questions posées :
- **P1** : notre professeur scripté v5 (`teacher5`) gagne-t-il plus souvent que la référence ?
- **P2** : notre meilleur élève neuronal figé, it2b (`spawngreedy:runs/_snap/spawn_it2b_last.pt`, SHA 611f4274…), gagne-t-il plus souvent que la référence ?

**Avertissement de validité.** Ce qui est mesuré, c'est « la politique v19b telle que réimplémentée et approchée dans notre moteur ». Ce n'est PAS l'agent original sur son serveur. Les divergences sont listées dans `docs/SPEC_ALPHAFRONT.md` ([D]) : voisins « wilderness » approchés, 1 action par 20 ticks au lieu de 1 par 10, cibles de construction tirées parmi nos candidats, apparition uniforme. Une victoire de nos agents ne prouvera donc PAS une supériorité sur l'agent original. Elle sera rapportée comme « supérieur à la réimplémentation OFSI de v19b ».

## 2. Conditions (figées)
- **Moteur, adaptateur, profil** : ceux de la branche `main-vl3jm6` après fusion d'`ext-alphafront`, une fois E1/E3 terminé. Le SHA de l'adaptateur et le `git_head` sont inscrits dans le manifeste de chaque bras. Les trois bras doivent avoir les mêmes, sinon le verdict est REFUSÉ. `OFSI_OBS=v3`, `OFSI_FRACS=fine`, `OFSI_SPAWNFEAT=share`.
- **Graines** : bloc neuf **94 000 001+**. Une recherche dans docs/, reports/, benchmarks/, perf/ et ofsi/ n'y trouve aucune graine (les seules occurrences de « 94 » sont des montants d'or). Le bloc est à ajouter à `PREREG_SEED_BLOCKS` sous le nom `ref_publique`. Le bloc final 82M+ et les cartes GiantWorldMap, Australia et MiddleEast ne sont **pas** utilisés.
- **Deux strates, mêmes graines pour les trois bras (appariement)** :
  - **S-ref (conditions proches de la référence)** : `--maps World --bots 2 --difficulties Easy --games 90 --horizon 2500 --seed0 94000000`. World figure parmi les cartes d'entraînement de v19b ; plains et big_plains n'existent pas dans notre moteur.
  - **S-ofsi (nos conditions habituelles, comme H6)** : `--maps Europe,NorthAmerica,Asia --bots 20,100 --games 30 --horizon 2500 --seed0 94100000`, soit 180 parties.
  - Total : **270 parties par bras**, 3 bras (`ext:alphafront:v19b`, `teacher5`, `spawngreedy:…it2b`), soit 810 parties. `ext:alphafront:v19b` utilise son mode par défaut : échantillonné, avec la graine de l'agent dérivée de la graine de partie.
- **Apparition** : libre, chaque agent choisit selon sa propre règle (la référence : uniforme parmi nos candidats). C'est la politique complète qui est comparée. Une variante à apparition imposée (`switch:`) n'est PAS dans ce plan.

## 3. Analyse (unique, après les 810 parties ; aucun regard intermédiaire)
- **Critère principal** : victoire. Pour chaque Pk, tableau apparié sur les 270 graines et **McNemar exact unilatéral** (H1 : notre agent > référence). Correction de **Holm** sur {P1, P2}, α = 0,05.
- **Secondaires, descriptifs, sans décision** : survie (McNemar bilatéral, brut) ; victoires et survie par strate et par cellule (carte × bots) ; taux d'actions nulles de la référence et compteur `ref_allowed_ours_not` (mesure du degré d'approximation) ; erreurs techniques.
- **Garde-fou technique** : si la référence a plus de 2 % de parties en erreur technique, ou si son taux d'actions nulles dépasse 50 % des décisions, le verdict sera « NON INTERPRÉTABLE (réimplémentation défaillante) » et non une victoire de nos agents.
- **Vocabulaire du verdict** : « Pk CONFIRMÉE » (Holm p < 0,05 dans le sens prévu) ; « NON CONFIRMÉE » ; « SENS CONTRAIRE » (la référence meilleure, test bilatéral exploratoire signalé). Aucune déclaration de parité.
- **Puissance** : on ne connaît pas l'écart attendu, car aucune mesure préalable n'a été faite. Le plan n'est pas dimensionné sur un effet cible. Avec 270 paires et une discordance de 0,30 (ordre de grandeur observé dans H5/H6), un écart d'environ 10 points est détectable avec une puissance d'environ 0,8 (`ofsi/rl2/power.py`, à recalculer et joindre au plan JSON avant le lancement).

## 4. Ce qui est interdit
Changer les agents, les strates, les graines ou le critère après avoir vu une partie ; relancer un bras en échec sans amendement préalable ; utiliser le résultat pour sélectionner ou ajuster un agent sur ces graines ; présenter le résultat comme une comparaison avec l'agent original non approché.

## 5. Ordre d'exécution
1. Fin d'E1/E3 et verdict.
2. Fusion des branches en attente (triage, J2.0, perception, `ext-alphafront`).
3. Ajouter `ref_publique` à `reserved.py` ; écrire `reports/plan_ref_publique.json` (paramètres ci-dessus, puissance calculée) et un vérificateur de verdict qui REFUSE tout écart au plan ; committer avant la première partie.
4. Lancer `perf/run_pipeline_ref_publique.sh` (3 bras, reprise `eval_resume`).
5. Verdict unique, journal, matrice de preuves.

## Amendement A1 (2026-12-07, 17:10 UTC, AVANT toute partie d'évaluation)
1. **Test.** McNemar exact **bilatéral** (et non unilatéral, comme indiqué au §3). Une hypothèse Pk n'est confirmée que si Holm la rejette ET que l'écart va dans le sens « candidat > référence ». C'est plus conservateur que le plan initial et cohérent avec `ofsi/rl2/power.py` et les verdicts H5/H6. Puissance exacte au premier seuil de Holm (α = 0,025), n = 270, discordance 0,30 : **0,756 pour +10 points, 0,990 pour +15 points**.
2. **Garde-fou.** Si le compteur d'actions nulles de la référence manque des résultats (`agent_diag` absent), le verdict est « NON INTERPRÉTABLE ». Les erreurs techniques de la référence sont comptées comme des défaites et entrent dans le garde-fou de 2 %. Une erreur d'un candidat provoque un REFUS et une reprise à l'identique.
3. **Artefacts figés** (branche `ext-alphafront`, commit `5979b99`, PR n°6) : `reports/plan_ref_publique.json`, vérificateur `ofsi/ext/ref_verdict.py` (15 tests synthétiques ; refus pour agent, arbre modifié, graine hors plan, partie manquante, drapeaux de perf, identité moteur, carte ou bloc interdit), pipeline `perf/run_pipeline_ref_publique.sh`. Fichiers produits : `benchmarks/ref94_{ref,v5,it2b}_{sref_n90,sofsi_n180}.json`.

## Amendement A2 (2026-12-07, 23:20 UTC, AVANT toute partie du bloc 94 M)
Constat technique, fait sur des graines du bloc de fumée 95 M (`reserved.py` : `fumee_technique_95`, aucune issue interprétée) : avec `--maps World --bots 2`, la partie compte **73 joueurs**, car les nations de la carte sont actives par défaut. La strate S-ref ne reproduisait donc pas « 2 adversaires ».
1. Dans le code de la référence (`env_server.ts:1095-1175`, `vec_env.py:55-56`, `train.py:751-753`), les adversaires sont des **nations** (`numNations`, défaut 0) et des **tribus** (bots, `numTribes`, défaut 8). La clé `opponents: 2` de `v19b/state.json` vient d'une branche absente du clone : sa sémantique exacte reste **non vérifiée**.
2. **S-ref devient : World, nations désactivées, 2 bots, Easy** (`--nations disabled`), soit 3 joueurs au départ. C'est vérifié par fumée : `types_depart = {HUMAN: 1, BOT: 2}`, 0 erreur, compteurs `agent_diag` présents. S-ofsi est inchangée (nations de la carte).
3. Code : `eval_big --nations` (la clé `nations` n'est ajoutée à la spec que si elle n'est pas « default », ce qui laisse inchangées les specs de tous les plans antérieurs). Le vérificateur compare désormais aussi `nations`, avec un test de refus dédié. Tests `ofsi/ext` : 38 réussis, 1 sauté (fumée).
