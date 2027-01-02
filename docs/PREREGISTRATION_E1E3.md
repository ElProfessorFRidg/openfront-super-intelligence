# Pré-enregistrement E1/E3 — décodage de l'apparition (E1) et compétence après apparition à position commune (E3)

STR-088 §A. Écrit le 2026-12-05, **AVANT toute partie E1/E3** (aucune graine 91 000 001+ jouée). Plan exécutable figé dans `ofsi/rl2/e1e3_verdict.py` (`PLAN`, SHA-256 du plan **`6b8f37d5620bfaab9654a28ed6e4ee6dd24be66db1b413dbab3f47e2fb93d8cf`**, affiché par `python ofsi/rl2/e1e3_verdict.py --stage final --plan-sha`). Toute modification du plan change ce SHA ; une modification après le premier lancement est interdite (sinon : nouvel identifiant, nouveau bloc de graines, et l'ancien résultat est conservé).

Légende : **MESURÉ** (hors ligne, sans partie) / **ESTIMÉ** (calcul de planification) / **HYPOTHÈSE**.

## 0. Ce qui est déjà établi HORS LIGNE (aucune partie ; détail : `docs/E1E3_PREPARATION.md`)

Sur les 270 états d'apparition de sel78 (rétrospectif) et sur les 480 états du bloc neuf (graines 91 M, **positions seulement, aucune issue**) :
- MESURÉ : l'argmax hors ligne reproduit la tuile enregistrée dans sel78 pour it3 et it2b (270/270 chacun) ; le choix de v5 est reproduit 270/270 ; les 64 candidats sont triés par indice de tuile ; les scores sont exactement équivariants par permutation (écart 0,0) ; l'observation hors candidats est **identique pour toutes les graines et toutes les cartes** : la tête d'apparition est une fonction fixe de (x/W, y/H, part de masse continentale) de chaque candidat.
- MESURÉ : la distribution apprise d'it3 n'est **pas concentrée** : masse ≈ 1 sur les ex æquo de masse maximale, entropie normalisée parmi eux ≈ 0,9995, écart médian entre les deux meilleurs scores ≈ 0,004 logit, quasi-ex æquo (< 0,1 logit) dans 100 % des états, aucune égalité exacte. **C'est l'argmax qui concentre** : sur NA (bloc 91 M, 300 graines), l'argmax place it3 en strate dense (nat_r400 > 21) dans 225/300 graines, contre 110/300 en échantillonnant la même distribution, 95/300 pour la position commune P_c et 108/300 pour v5 ; en Europe l'argmax tombe au contraire en zone peu dense (74/90 contre 23/90 en échantillonnant).
- Conséquence pour le plan : `sample` et `tie_uniform` sont deux réalisations de distributions presque identiques ; la question ouverte n'est plus « la distribution est-elle concentrée ? » (non, mesuré) mais « **décorréler l'apparition de l'argmax change-t-il les issues ?** » et « **à position identique, quel est l'écart de compétence it3 − v5 ?** ».

## 1. Hypothèses (elles peuvent être fausses)

- **H-E1 (confirmatoire).** Pour le checkpoint it3 figé, remplacer l'argmax du pointeur d'apparition par (a) un échantillonnage de la distribution apprise (`sample`) ou (b) un tirage uniforme parmi les candidats de masse maximale (`tie_uniform`, règle de v5) **augmente** les victoires et/ou la survie sur NorthAmerica (20 et 100 bots). Direction suggérée par le diagnostic rétrospectif STR-087 (standardisation : ≈ 10,4 [1,7 ; 18,9] des 17 victoires d'écart v5−it3 sur 90 parties NA attribuées descriptivement à la position ; survie : composante position −4,4, donc **aucun effet attendu sur la survie**). Le diagnostic est exploratoire et biaisé (6 rejeux choisis sur leurs issues) ; un effet nul ou négatif est possible, en particulier en Europe où l'argmax actuel place it3 en zone peu dense.
- **H-E3 (confirmatoire, bilatérale).** À position d'apparition **commune** P_c (tirée indépendamment des agents et des issues), it3 et v5 ont des taux de victoire et/ou de survie différents sur NA (« compétence après apparition »). Le diagnostic suggère un écart de survie en faveur de v5 (résidu à position comparable 17,4 [3,9 ; 29,7] sur 90 parties NA) et un écart de victoires faible (6,6 [−5,0 ; 19,5]). Bilatéral : aucun sens n'est présumé pour conclure.
- **Secondaires (estimations, aucune confirmation) :** bénéfice du choix d'apparition propre à chaque agent ; placebo A/A pour v5 ; plan d'échange 2×2 agent × position (interaction) ; croissance, territoire, coût ; couverture des densités et régions.

## 2. Checkpoint : it3 (et non PPO u782) — justification

`runs/_snap/spawn_it3_last.pt`, SHA-256 `c36498f11fa20e06bbdd732fe3489c8bf2b5a39002b49c105221864ea1bbf9c6` (fichier `.sha256` versionné ; vérifié par le pipeline). Raisons : (1) tout le diagnostic STR-087 (89/90 tuiles différentes de v5, concentration, rejeux) porte sur it3 ; E3 est explicitement « it3 vs v5 à tuile imposée » ; (2) it3 est un élève BC de v5 : la question « argmax vs distribution apprise » y est la plus nette (distribution ≈ uniforme sur les ex æquo, MESURÉ) ; (3) u782 est en cours d'évaluation H6 (verdict non rendu) et sa tête d'apparition a été modifiée par PPO (moins uniforme : entropie normalisée 0,992, écart top1–top2 0,06 ; son argmax NA est surtout en strate intermédiaire, 70/90 sur sel78) : c'est une autre question. **u782 n'entre pas dans ce plan** ; une réplication E1 (argmax vs sample) sur u782 pourra être pré-enregistrée séparément après H6, sur un autre bloc.

## 3. Bras (spécifications d'agent `ofsi/rl2/eval_e1e3.py`, module `ofsi/rl2/spawn_decode.py`)

| bras | agent | apparition | rôle |
|---|---|---|---|
| A0 | it3 | `argmax` (= legacy `spawngreedy`, identique bit à bit, vérifié) | E1 référence ; position native it3 |
| A1 | it3 | `tie_uniform` = **P_c** (sel `ofsi-spawn-v1`) | E1 traitement (b) ; E3 it3@P_c |
| A2 | it3 | `sample` (probabilités masquées ; sel `ofsi-spawn-sample-v1`, tirage indépendant de P_c) | E1 traitement (a) |
| A3 | it3 | `geo_generic` (max de `vor_terre` parmi la masse maximale) | EXPLORATOIRE, facultatif, hors familles |
| B0 | v5 | `native` (règle v5 inchangée, journal seul) | E3 position native v5 ; placebo A/A |
| B1 | v5 | `tie_uniform` = **P_c** (même tuile que A1, vérifié) | E3 v5@P_c |
| B2 | v5 | `forced` : tuile native d'it3 (= tuile de A0) | échange symétrique |
| B3 | it3 | `forced` : tuile native de v5 (= tuile de B0) | échange symétrique |

Tous les bras : graine moteur et graine de décodage (`hash`) identiques entre bras, horizon 2 500, Medium, overtime, profil v3/fine/share, drapeaux d'intégrité ON (`OFSI_DECODE_SEED=hash`, `MASKSTOP`, `PARAMMASK`, `NSTART_FIX`), adaptateur figé au commit 7bd535e (comme H6). **Séparation des générateurs** : l'agent de base est toujours appelé (même consommation de son flux) ; seul le pointeur SPAWN est remplacé ; le tirage d'apparition utilise un uniforme dérivé de SHA-256(sel | graine) sans aucun état global (tests : état RNG torch et `random` identiques après la décision d'apparition pour tous les modes ; validation : 3 parties forcées/enveloppées identiques à leur référence native sur 12 champs, voir §0 de la préparation).

**Tuiles prévues hors ligne** pour chaque bras et graine : `reports/e1e3/plan_tuiles.json` (SHA `77e5551a…510a19`) ; fichiers d'échange `reports/e1e3/forced/{it3_argmax_natif,v5_natif}.json` (SHA `e27e0e64…a45da`, `433f7ad8…fd0`). Tuile jouée ≠ tuile prévue → REFUS.

## 4. Graines (bloc NEUF)

- **NA1** : NorthAmerica × {20, 100} bots × 75 = graines **91 000 001–91 000 150** ; **NA2** : idem, **91 000 151–91 000 300** (n = 300 paires NA, 150 par nombre de bots).
- **CTRL** : Europe, Asia × {20, 100} × 45 = **91 001 001–91 001 180** (180 paires).
- Bloc disjoint de 72–75 M, 76/77 M (réservés), 78 M (H5 + diagnostic), 79–81 M, 82 M+ (finaux), 90 000 001–270 (H6) ; cartes finales GiantWorldMap/Australia/MiddleEast non utilisées. Validation technique (non une mesure) : 99 900 001–003 (Asia-20, 6 parties, déjà jouées).
- Couverture prévue (MESURÉ hors ligne sur ces graines, strates nat_r400 ≤ 6 / 7–21 / > 21 fixées dans STR-087) : NA, P_c : 80 / 125 / 95 ; sample : 74 / 116 / 110 ; v5 : 75 / 117 / 108 ; argmax : 0 / 75 / 225. Europe P_c : 19 / 71 / 0 ; Asia P_c : 41 / 49 / 0. Les positions communes couvrent donc les trois strates NA et ≥ 87 tuiles distinctes par carte.

## 5. Analyse primaire (une seule, à n complet ; `python ofsi/rl2/e1e3_verdict.py --stage final`)

**E1 (famille 1, Holm α = 0,05, 4 tests)** : sur NA (300 paires), A2 vs A0 et A1 vs A0, victoires et survie, McNemar exact bilatéral. **SUCCÈS d'un mode** = rejet Holm en sa faveur sur au moins un critère ET (i) l'autre critère NA ≥ −5 points (seuil ponctuel, pas une non-infériorité démontrée) ET (ii) garde-fou CTRL (Europe + Asia, 180 paires), pour victoires ET survie : pas de dégradation significative (McNemar exact brut p < 0,05 en défaveur du mode) ET différence ≥ −10 points. Sinon « E1 non confirmée » ; si la discordance minimale < 0,32 : « incertain » (pas une égalité).

**E3 (famille 2, séparée, Holm α = 0,05, 2 tests)** : sur NA, A1 (it3@P_c) vs B1 (v5@P_c), victoires et survie, McNemar exact bilatéral. Conclusion : écart démontré (sens rapporté) ou « aucun écart démontré — incertain ».

## 6. Secondaire (estimations, IC Newcombe ou bootstrap par graine 2 000, graine 20261205 ; AUCUNE confirmation)

Bénéfice du choix : it3 A0 − A1 ; **placebo A/A** v5 B0 − B1 (deux tirages de la même règle ; attendu ≈ 0 : contrôle de validité du forçage) ; plan 2×2 {v5, it3} × {P_v5, P_it3} (B0, B2, B3, A0) : effet position, effet agent, interaction (v5@P_v5 − v5@P_it3) − (it3@P_v5 − it3@P_it3) ; par carte × bots ; croissance (log1p tuiles aux décisions 50/100/200), part de territoire, rang ; coût de terrain moyen de la cellule d'apparition et secondes de calcul par partie ; couverture (strates, régions 3×3) par bras ; A3 (geo_generic) vs A0 si joué. Toute p-valeur secondaire est brute et étiquetée exploratoire.

## 7. Puissance (calculs EXACTS `ofsi/rl2/power.py`, dimensionnés AVANT lancement ; ESTIMÉ)

Discordances de planification tirées de sel78 NA (rétrospectif) : victoires it3/v5 0,30, it3/it2b 0,26 ; survie 0,37–0,48 ; CTRL 0,2–0,4.
- E1, un test à n = 300, α du premier pas de Holm 0,0125 : gain victoires +12 pts → puissance 0,90 (d = 0,30), 0,84 (d = 0,35), 0,71 (d = 0,45) ; +10 pts → 0,73 (d = 0,30). **Règle complète** (Holm 4 tests + garde-fous NA et CTRL), simulation 5 000 répétitions : +12 pts NA victoires pour un seul mode → P(succès de ce mode) ≈ 0,79 (d = 0,30) / 0,67 (d = 0,40) ; +10 → 0,64 ; +12 mais −8 pts de victoires CTRL → 0,49 ; effet nul partout → P(un succès quelconque) ≈ 0,013 (≤ α).
- E3, n = 300, α 0,025 (premier pas de Holm à 2) : écart +12 pts → 0,94 (d = 0,30) ; +15 → 0,995 ; +10 → 0,81. L'écart de victoires attendu (≈ 7 pts) est **sous-dimensionné** (puissance ≈ 0,4–0,5) : un non-rejet sur les victoires sera « incertain ».
- Pour mémoire, 90 graines NA (pilote) n'auraient que 0,14–0,34 de puissance pour +10/+12 pts : 90 graines sont un pilote, pas une preuve.
- Garde-fous : sous effet nul, P(différence < −5 pts) ≈ 0,04–0,09 (NA, n = 300) ; le garde-fou CTRL (non-significativité + −10 pts) échoue par hasard avec une probabilité exacte de 0,017–0,019 par critère (d = 0,2–0,4, n = 180).

## 8. Règle d'arrêt

- **Futilité E1, non contraignante** (n'augmente pas l'erreur de type I ; aucun test d'efficacité intermédiaire) : après NA1 (150 paires) pour A0, A2, A1 (`--stage futilite`), si pour A1 ET A2 les différences NA1 de victoires ET de survie sont toutes ≤ 0, E1 est arrêtée (A2 non joué sur NA2/CTRL ; verdict « E1 arrêtée pour futilité, non confirmatoire » ; argmax conservé). Sous un vrai gain de +12 pts sur un mode, P(arrêt) ≤ 0,007 (exact). E3 continue (indépendante).
- Technique : partie en erreur → rejouée à l'identique (`eval_resume`) ; > 20 % d'erreurs → arrêt du bras ; tuile imposée absente → erreur (jamais de repli silencieux). Aucune extension de n, aucun regard sur les issues en dehors de l'étape de futilité.

## 9. Règles de décision

- Si aucun mode ne réussit : **argmax conservé** pour it3 ; diagnostiquer les étiquettes et la représentation de la tête d'apparition (elle ne voit que x/W, y/H et la masse : aucune information géographique ou de densité) ; **pas de réentraînement par réflexe**.
- Si un mode réussit : candidat par défaut **pour ce checkpoint seulement**, à répliquer sur d'autres cartes/graines (jamais 82 M+ avant validation finale) avant toute généralisation ; aucune revendication de « maîtrise ».
- E3 : un écart démontré en faveur de v5 identifie un déficit de politique **après** l'apparition (à décomposer ensuite, E2/fin de partie) ; un non-rejet ne prouve pas l'égalité.
- `geo_generic` (A3) reste exploratoire quel que soit son résultat (règle ad hoc : max de `vor_terre`, choisie sans regarder d'issue ; coordonnées des nations du manifeste public ; les bots, aléatoires et invisibles au tick 1, sont ignorés).

## 10. Interdits et contrôles

Pas de modification du checkpoint, du décodage legacy (`league.py`), d'`eval_big.py`, d'`eval_resume.py` ; pas de sélection sur ces graines ; pas de changement de règle après lancement ; verdict REFUSÉ (code 7) si agent/horizon/profil/drapeaux/identité moteur/adaptateur/modules spawndec diffèrent entre bras, git sale, graine hors plan, doublon, paire absente, erreur non résolue, mode non conforme, tuile incohérente entre bras qui la partagent (A1 = B1, B2 = A0, B3 = B0) ou différente du plan hors ligne, fichier de plan dont le SHA a changé.

## 11. Limites connues

Le mode d'apparition n'est pas une variable d'environnement mais une partie de la spécification d'agent (provenance : manifeste de reprise avec SHA du checkpoint et du fichier de tuiles, `integrite.agent`, bloc `spawn_decodage`) ; `eval_resume.PERF_DEFAULTS` n'est **pas** modifié (le modifier pendant H6 aurait changé `profil.perf` du second bras H6 et provoqué un REFUS de son verdict). Une seule carte primaire (NA) ; Europe/Asia en contrôle seulement ; un checkpoint ; v5 tire au hasard avec `Random(_id)` (identifiant de partie, commun aux blocs) — inchangé, sans effet sur l'appariement. Le coût est élevé (≈ 45 h à 4 travailleurs, ESTIMÉ, §E1E3_PREPARATION).
