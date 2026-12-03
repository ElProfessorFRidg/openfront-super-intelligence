# Audit R&D indépendant — STR-075 (OFCI) et STR-076 (OFGV / OFBP / OFSD / OFAL)

**Date :** 2026-12-03. **Auteur :** sous-agent Opus (STR-061), mandat de lecture seule avec liberté de réfuter. **Base de code lue :** `main-vl3jm6` @ `649a985`.
**Calcul effectué pour cet audit :** lecture de JSON déjà publiés (`benchmarks/sel74_*.json`, `reports/maskstop_compare.txt`) et quelques appels à `ofsi/rl2/power.py` (secondes, `nice -n 19`). **Aucune partie jouée, aucun moteur lancé, aucun entraînement.** Les notes STR-075/076 ont été lues intégralement dans `/tmp/notes_new.md` ; les STR-020…029, 056…059, 069, 070 dans `origin/review/strategy-notes:docs/STRATEGY_NOTES.md` (lecture seule, sans fusion).

**Étiquettes (obligatoires sur chaque affirmation chiffrée)** : **[F]** fait vérifié dans le code ou un document, avec `fichier:ligne` · **[M]** recalculé ici depuis les JSON publiés (lecture seule) · **[I]** inférence tirée de faits · **[H]** hypothèse non testée · **[E]** estimation (calcul à partir de mesures citées, jamais une mesure) · **[L]** littérature citée de mémoire, **non revérifiée** dans cette session (aucun accès réseau utilisé).

---

## 0. Verdict par module

| Module | Verdict | Justification courte |
|---|---|---|
| **OFCI** (conseil, débat, plans, distillation) | **SIMPLIFIER** | Les faits de 075A sont exacts, mais l'architecture repose sur trois prérequis absents : des experts réellement divers (une seule source compétente d'étiquettes, v5, qui n'utilise que 11/32 types [F] `PROOF_MATRIX.md:66`), un critique calibré (la tête de valeur actuelle ne se distingue pas d'un réseau aléatoire [F] `NEURAL_LAB_PLAN.md:80`) et une marge de progression au niveau de la décision (non mesurée ; les indices existants sont négatifs). Le « débat » n'ajoute aucune information quand tous les experts voient la même observation. La « voie lente » en jeu sur snapshot moteur est une **fuite d'information cachée** (§3.3). À garder : « K candidats + classement par le moteur hors ligne, sans débat » = OFSO-0 (STR-069), **après** une mesure de marge (P3b). |
| **OFGV** (évaluation d'objectifs) | **DIFFÉRER** | Suppose des objectifs persistants (la politique n'a ni mémoire ni objectif [F] `NEURAL_LAB_PLAN.md:12`) et une Q calibrée (inexistante). MVP proposé : sonde de calibration hors ligne (P3a, < 1 h CPU). |
| **OFBP** (planification inverse) | **REJETER** (forme actuelle) ; garder une table statique | Les préconditions formelles sont connues exactement du moteur et déjà encodées dans les masques ; les chaînes sont courtes (port→navire, silo→bombe, or→ville). La difficulté est la valeur, pas la recherche de chemin. Garder une table des préconditions vérifiées comme outil de diagnostic (sous OFAL / `MECHANICS_MATRIX` jamais produite [F] `PROOF_MATRIX.md:66`). |
| **OFSD** (découverte de stratégies, QD) | **DIFFÉRER** | Redondant avec STR-056, STR-069 §3/OFSO-3 et le bras C de `PLAN_BRAS_ALTERNATIFS.md:64-74` ; les seuls essais d'auto-jeu/évolution sont nuls (`sp_a` p = 0,91 ; évolution 77/192 vs 83/192, p = 0,57 [F] `PROOF_MATRIX.md:88`) ; coût hors de portée de 4 cœurs tant qu'aucun réseau ne dépasse v5. |
| **OFAL** (laboratoire de falsification) | **SIMPLIFIER → GARDER** | Meilleur rendement par heure des cinq : une version « scanners d'invariants + registre d'hypothèses » sur les JSON existants coûte ≈ 0 simulation et aurait détecté MASKSTOP plus tôt **à condition d'inclure la décision d'apparition**, que les ledgers excluent [F] `JOURNAL.md:1289`. Rejeter la boucle autonome de budgétisation d'expériences (heuristique non validée). |

**Goulet le plus rentable (réponse à la question 3)** : la **recollecte DAgger avec décodage corrigé** ciblée sur l'écart de survie mesuré (Europe/NorthAmerica), précédée de mesures bon marché qui décident du reste (contrôle « sham » de la complémentarité, suivi naval, sonde de calibration, marge oracle). L'escorte v4 et le conseil viennent après, et seulement si ces mesures les justifient. Détails §6–§7.

---

## 1. Faits de contexte recalculés (sel74, 108 paires, horizon 2500)

Sources : `benchmarks/sel74_v5_n108.json`, `benchmarks/sel74_e08_maskstop1_n108.json` (manifeste : `OFSI_MASKSTOP=1`, `OFSI_RNG_LEGACY` vide, `engine_dirty=false`, `benchmarks/sel74_e08_maskstop1_n108.json.partial.meta.json`), `reports/maskstop_compare.txt`. Graines bg74000001–108 **consommées** (sélection) [F] `JOURNAL.md:1305`.

### 1.1 Agrégats (concordent avec le JOURNAL)
[M] v5 51/108 victoires, 93 survivants, 15 morts ; e08 corrigé 50/108, 83, 25 ; aucune censure à l'horizon (issues = `win` / `loss_winner_other` / `dead` uniquement). Victoires : discordances 22/23, p = 1,0 ; survie 11/21, p = 0,11 (`reports/maskstop_compare.txt`). **Non concluant, pas une égalité** : puissance exacte à n = 108 pour +10 pts = 0,31 (discordance 0,42) à 0,41 (0,30) [M] `power.py`.

### 1.2 Hétérogénéité par carte (descriptif, post hoc, NON pré-enregistré)
| Cellule (18 parties) | v5 victoires / survie | e08 corrigé victoires / survie |
|---|---|---|
| Asia 20 | 14 / 16 | 17 / 18 |
| Asia 100 | 12 / 16 | 17 / 18 |
| Europe 20 | 10 / 16 | 4 / 9 |
| Europe 100 | 6 / 17 | 8 / 15 |
| NorthAmerica 20 | 5 / 14 | 3 / 12 |
| NorthAmerica 100 | 4 / 14 | 1 / 11 |

[M] McNemar exact par carte (cand = e08 corrigé, réf = v5) — survie : Europe b=1/c=10 p = 0,012 ; NorthAmerica 6/11 p = 0,33 ; Asia 4/0 p = 0,125. Victoires : Asia 10/2 p = 0,039 ; Europe 9/13 p = 0,52 ; NorthAmerica 3/8 p = 0,23. **Six tests post hoc : après Holm, aucun n'est significatif (0,012 × 6 = 0,07).** Lecture [I] : l'« égalité » agrégée masque probablement des effets de sens opposés (avantage d'e08 sur Asia, déficit de survie sur Europe 20 et NorthAmerica). C'est une piste, pas un résultat.

### 1.3 Les morts ne sont plus « précoces »
[M] Tick médian de mort : e08 corrigé 10 542 (25 morts, dont 3 avant le tick 4 000), v5 9 262 (15 morts). Tick médian de victoire : e08 corrigé 8 042, v5 10 862 (e08 gagne plus vite quand il gagne). [I] Le cadrage « morts précoces » venait surtout du défaut MASKSTOP (63 morts en ancien décodage [F] `JOURNAL.md:1311`) ; l'écart résiduel est une mortalité de **milieu de partie** sur cartes denses.

### 1.4 Ledgers agrégés (proxys, pas des effets)
[M] Par 1 000 décisions (v5 : 95 440 décisions ; e08 corrigé : 82 724) : UPGRADE 11,7 vs 2,7 ; BUILD_City 141 vs 123 ; BUILD_Defense Post 28,7 vs 24,1 ; ATTACK_PLAYER 178 vs 200 ; BOAT 92,7 vs 83,6. **BUILD_Warship et MOVE_WARSHIPS : 0 chez les DEUX agents** (aucune ligne). BOAT « accepté » (proxy) : v5 2 160/8 845 (24 %), e08 corrigé 1 834/6 919 (27 %). Suivi naval (`naval_transports`) absent des 108 parties des deux fichiers → aucune donnée arrivé/coulé. Rappel de la définition du proxy : « acceptée » = nombre de transports augmenté dans les 3 décisions suivantes [F] `PLAN_VISION_ET_INVASION.md:107` ; un débarquement simultané à un départ donne un solde nul, donc le proxy peut sous-estimer les départs [I].

### 1.5 Coût mesuré d'une évaluation
[M] e08 corrigé : 108 parties en 5 582 s de mur, 22 259 s-worker (≈ 4 workers), 82 724 décisions → **14,8 décisions/s pour la machine**, 206 s-worker/partie en moyenne. v5 : 6 546 s, 26 123 s-worker, 14,6 déc/s, 242 s-worker/partie. Ces valeurs servent d'étalon à toutes les estimations [E] ci-dessous.

---

## 2. Contraintes exactes du moteur et de l'interface (ce qui borne les idées)

| Contrainte | Fait | Source |
|---|---|---|
| Ordres par décision | ≤ 3 sous-actions (M_SUB), types distincts sauf STOP | [F] `ofsi/rl2/space.py:13`, `ofsi/rl2/model.py:155,187` |
| Préfixe autorégressif | le sous-pas k+1 ne voit que la **somme des embeddings de type** précédents, ni la cible ni la fraction | [F] `model.py:188` (déjà relevé par STR-020) |
| Masques intra-décision | calculés une fois par décision ; seuls les types déjà utilisés sont retirés ; **aucun budget or/troupes résiduel** | [F] `model.py:155` |
| Fractions | chaque sous-ordre prend une fraction des troupes **initiales** de la décision ; le moteur borne à l'exécution (`min(troops, attacker.troops())`) | [F] `space.py:246-248`, moteur `TransportShipExecution.ts:120` |
| Goulot du décodeur | le décodeur ne lit le Transformer que par `ctx` (128 dims) ; la banque de candidats ne passe pas par le Transformer | [F] `model.py:130-135`, `NEURAL_LAB_PLAN.md:10` |
| Mémoire | aucune (pas de récurrence) : un « plan » multi-décision doit être ré-injecté dans l'observation | [F] `NEURAL_LAB_PLAN.md:12` |
| MASKSTOP | sans type valide, STOP forcé (défaut 1) ; sinon tirage uniforme d'un type parasite | [F] `model.py:37,157` |
| Cadence | 1 décision = 20 ticks (1 tick en phase d'apparition) | [F] `ofsi/rl2/env2.py:39,136` |
| BOAT (interface) | masque = troupes > 2 000 ET > 5 000 ET transports < max ET ≥ 1 candidat ; **seuils 2 000/5 000 = choix d'interface, pas règles moteur** | [F] `space.py:156-159`, `env2.py:76` |
| BOAT (moteur) | légal si transports < `boatMaxNumber()` = **3**, cible non à moi et attaquable, rive atteignable par l'eau ; **aucun port requis** | [F] `vendor/openfront-engine/packages/engine/src/game/TransportShipUtils.ts:6-32`, `.../configuration/EngineConfig.ts:511-516` |
| Candidats BOAT | ≤ 24, échantillonnage 1 tuile sur 6 avec décalage selon le tick, ≤ 3 par (masse, propriétaire) ; **cache TTL 8 décisions** (candidats possiblement périmés) | [F] `adapter/cands.mts:35-57`, `env2.py:7` |
| Transport en route | aucune redirection : seule la **retraite** change la destination | [F] moteur `TransportShipExecution.ts:214-243` |
| Navires de guerre | BUILD_Warship exige port + or ; MOVE_WARSHIPS déplace **tous** les navires vers 1 de 8 points près de mes côtes ; MOVE_WARSHIPS_N (opt-in v4+escorte) : 16 destinations, N plus proches parmi ceux que le moteur accepte (même composante d'eau), **aucun lien transport↔navire** ; un navire **patrouille** autour d'une tuile (patrouille 100, ciblage 130 tuiles), il ne « suit » pas un transport | [F] `space.py:166-168,253-254`, `adapter/escort.mts:4-6,22-33`, `EngineConfig.ts:760-766` |
| Coexistence d'ordres navals | MOVE_WARSHIPS puis MOVE_WARSHIPS_N dans la même décision : le dernier écrase le premier | [F] `PLAN_VISION_ET_INVASION.md:240` |
| Observation v3 : angles morts | aucune unité adverse (`me.units()`), **identité de l'attaquant entrant jetée** alors que `state2` la fournit, joueurs sans coordonnées, grille 4×32×32 peu utilisée | [F] `adapter/state2.mts:24,27`, `space.py:115`, `PLAN_VISION_ET_INVASION.md:12-21,31-42` |
| Retour d'exécution | l'observation ne contient aucun retour « ordre accepté/rejeté » (proposé par STR-057, non implémenté) | [F] `space.py:89-179` (aucun champ) |
| v4 | opt-in, jamais entraînée ; réseau ≈ 2–2,6× le CPU de v3 (7,9 → 15,7 ms, batch 1, micro-banc sous charge) | [F] `JOURNAL.md:1201-1204` |
| Snapshot / restore | snapshot = état **complet** du moteur (≈ 599 ko sur World) ; restore recrée le runner sans possibilité de re-graine du RNG moteur | [F] `adapter/env.mts:90-96`, `adapter/daemon.mts:186-187`, `JOURNAL.md:50` |
| Fiabilité du restore | 5,6 % de snapshots non restaurables (`unit grid holds a unit…`) dans le planificateur ; 87 invalides dans HierPlanner ; échec si MIRV en vol (référence comprise) ; la grille Python n'était pas restaurée (STR-015, corrigé) ; le suivi des transports repart à zéro après restore | [F] `JOURNAL.md:312-313,319,666,756,1153`, `PLAN_VISION_ET_INVASION.md:227` |
| Coût d'une décision | ≈ 0,27 s-worker par décision réelle en partie complète (tout compris), soit ≈ 14,8 déc/s pour 4 workers ; le réseau v3 ≈ 7,9 ms → **≈ 3 % du coût** | [M] §1.5 ; [F] `JOURNAL.md:1203` ; [E] le ratio |
| Coût de la recherche | HierPlanner : 1 862 décisions simulées/partie, 778 s/partie, 8 changements d'action sur 321 recherches, aucun effet (résultat **entaché** STR-015) ; planificateur : ~100–1000× une partie | [F] `JOURNAL.md:325,666`, `PROOF_MATRIX.md:80` |
| Entraînement | BC ≈ 7 h (152 816 décisions, CPU, pas de GPU sur cette machine) ; `pretrain.py` sans reprise | [F] `JOURNAL.md:61,1205,1235,1248`, `PROOF_MATRIX.md:41` |
| Ressources | 4 cœurs partagés ; un seul chantier CPU lourd à la fois | [F] `JOURNAL.md:1167` |

**Conséquence générale [I]** : le coût marginal d'**inférence** de quelques petits experts est faible (le moteur domine) ; ce qui est cher, ce sont (a) les données pour rendre des experts différents, (b) les simulations de vérification, (c) les évaluations appariées (≈ 250–340 paires pour +10 pts, §6). Tout argument « le conseil coûte trop cher en jeu » est donc faux ; l'argument valable est « il n'y a pas encore de signal à arbitrer ».

---

## 3. Challenge de STR-075 (OFCI)

### 3.1 075A — Ce qui est fondé
Toutes les affirmations factuelles de 075A sont **exactes** (vérifiées : M_SUB et types uniques, masque BOAT, port+or pour BUILD_Warship, sémantique de MOVE_WARSHIPS_N, absence de port requis pour BOAT, v4 non entraînée, 6 919 / 1 834 BOAT, leçon MASKSTOP) — sources §2. La mise en garde « ne pas inventer une obligation de port/navire avant BOAT » est juste [F] `TransportShipUtils.ts:6-32`.

**Omission importante** : le professeur v5 — source des étiquettes — n'émet **aucun** BUILD_Warship ni MOVE_WARSHIPS sur sel74 [M] §1.4 (ni dans les données d'imitation : 0 sur 207 676 décisions [F] `PLAN_VISION_ET_INVASION.md:123`), et gagne 51/108 sans flotte. L'exemple naval de 075D vise donc une compétence **sans signal d'imitation** et dont l'utilité sur la distribution d'évaluation actuelle **n'a jamais été mesurée** (fréquence des transports en danger inconnue). Les morts e08 sont 11/11 des attaques **terrestres** de nations [F] `JOURNAL.md:1262`.

### 3.2 075B — Conseil d'experts : spéculatif
- **Source de diversité absente [F]** : une seule source compétente (v5 scripté, 11/32 types [F] `PROOF_MATRIX.md:66`) ; les professeurs spécialisés v4 étaient « neutres ou nuisibles » [F] `PROOF_MATRIX.md:81` ; les checkpoints PPO sont plus faibles (8/30, 6/30 [F] `PROOF_MATRIX.md:26`). Des experts imités sur le même professeur seraient fortement corrélés [I] — 075B le reconnaît sans proposer de source.
- **Capacité** : passer de 1,4 M à 6,8 M de paramètres n'améliore pas l'imitation à ce volume de données [F] `JOURNAL.md:454-463` (mesure sur perte de validation, pas sur la force). Le facteur limitant documenté est la donnée et la représentation, pas le nombre de modèles [I].
- **Sorties structurées / remappage d'IDs** : de l'ingénierie raisonnable mais sans objet tant qu'aucun expert n'existe.

### 3.3 075C — Proposer / critiquer / arbitrer : en partie réfuté
1. **Veto de légalité = redondant** : la légalité est déjà déterministe (masques + candidats validés par le moteur, `cands.mts:35-57`, `escort.mts:22-33`). Le vrai défaut de légalité est ailleurs : masques non mis à jour entre sous-ordres et candidats périmés (TTL 8) [F] §2 → c'est STR-020/057, implémentable sans conseil.
2. **Le « débat » n'apporte pas d'information [I]** : si tous les experts reçoivent la même observation légale (075B), une objection n'est qu'une fonction de cette observation ; un classeur unique entraîné sur les mêmes entrées et les mêmes étiquettes peut représenter la même chose. Le débat (Irving et al. 2018 [L]) sert à vérifier des affirmations devant un juge plus faible ; ici le juge final est le moteur (hors ligne) ou une valeur apprise. 075C.4 exige lui-même que « le débat apporte un gain au-delà du nombre de candidats » : **aucune expérience proposée ne peut le montrer avant que « K candidats + classement » montre une marge**.
3. **Critique calibré inexistant [F]** : la valeur d'un checkpoint entraîné « ne se distingue pas d'un réseau aléatoire » et a monté sous attaque massive (sens opposé à l'attendu) [F] `NEURAL_LAB_PLAN.md:52,80`. Un arbitre appris aujourd'hui n'aurait rien de fiable sur quoi s'appuyer.
4. **Voie lente en jeu sur snapshot = fuite d'information (RÉFUTATION)** : le snapshot est l'état **complet** du moteur (troupes embarquées adverses, état interne des nations, RNG) [F] `env.mts:90-96`. Un rollout depuis ce snapshot pendant une partie donne à la politique exécutée des informations qu'un joueur n'a pas, ce que MISSION §20 interdit (« Informations cachées exclues de la politique exécutée »). De plus le restore ne permet pas de re-graine du RNG moteur [F] → les « plusieurs graines » de 075C.5 ne varient que le décodage de la politique, pas l'aléa du monde [I]. 075C.5 prévoit « si impossible, rester sur estimations légales » : c'est **impossible avec l'interface actuelle**. Usage admissible : génération d'étiquettes **hors ligne** (professeur privilégié → élève sur observation légale ; antériorité « learning by cheating », critique asymétrique [L]), ou agent « oracle » étiqueté non comparable.
5. **Planificateur de lots / contrôleur / retour moteur (075C.6–7)** : fondé — mais c'est exactement STR-020 (préfixe + budget résiduel) et STR-057 (retour d'acceptation dans l'observation), non implémentés [F] `model.py:188`, `space.py:89-179`. Moins cher et indépendant du conseil.

### 3.4 075D — Plans multi-étapes : redondant, prématuré
Redondant avec STR-028 (options apprises), STR-057 (tactiques composées « port puis transport »), STR-069 §1/§3 (plans structurés, « Naval Bridge »), et le bras B (`PLAN_BRAS_ALTERNATIFS.md:52-62`, macros fixes B0 puis options). Antériorités : options/SMDP (Sutton, Precup, Singh 1999 [F] `RESEARCH_REGISTRY.md:102`), option-critic, FeUdal [F] `RESEARCH_REGISTRY.md:120`, HTN [L]. La machine à 10 états est de l'ingénierie sans hypothèse testable. Contraintes qui la bornent : pas de mémoire (le plan doit devenir une entrée d'observation → nouveau profil, nouvelle collecte), pas de redirection de transport, escorte = patrouille sans lien (§2).

### 3.5 075E–H — Entraînement, budget adaptatif, Studio, protocole
- Phase 0 (shadow) : bonne idée **si** des experts existent. Phase 2 (préférences contrefactuelles) = STR-022 / OFSO-0 / bras J. Phase 4 (distillation) = Expert Iteration (Anthony et al. 2017 [F] `RESEARCH_REGISTRY.md:123`).
- 075F « le gate apprend la valeur marginale du calcul » : on ne peut pas apprendre quand calculer avant d'avoir montré que le calcul lent bat le rapide (méta-raisonnement, Russell & Wefald 1991 [L]) → **REJETER pour l'instant**.
- 075G dashboard : **DIFFÉRER** (même règle que le Neural Lab : pas de dashboard avant résultat répliqué [F] `NEURAL_LAB_PLAN.md:90`).
- 075H : la liste d'ablations A–H est bonne ; le bras **B « modèle unique de capacité/calcul égal »** et **D « ranker sans critique »** doivent passer **avant** tout le reste. Le MVP proposé (3 experts + objections + arbitre + plan naval) est trop gros pour un MVP : il combine quatre inconnues.

---

## 4. Challenge de STR-076

### 4.1 OFGV — fondé dans l'intention, non réalisable aujourd'hui
- Idée centrale (comparer Q(continuer g) à Q(alternative), terminer/continuer, hystérésis) : antériorités directes — interruption d'options (Sutton et al. 1999), terminaison apprise (option-critic, « termination critic » [L]), fonctions de valeur conditionnées par un but (UVFA, Schaul et al. 2015 [L]), successor features / GPI pour évaluer beaucoup de buts à la fois (Barreto et al. 2017 [L]). La « nouveauté » revendiquée (contrat d'évaluation contrefactuelle d'un objectif) est l'étiquetage par fourche moteur déjà décrit dans STR-069 §2.
- Prérequis manquants [F] : (1) pas d'objet « objectif » dans la politique (réactive, sans mémoire) ; (2) aucune valeur calibrée ; (3) `WorldHead` a surappris (148 épisodes) [F] `PLAN_BRAS_ALTERNATIFS.md:90`. La sonde `dead_within_20` est décodable presque autant depuis les entrées brutes (AUC 0,92–0,94) que depuis `ctx` (0,95) [F] `NEURAL_LAB_PLAN.md:72` : rien ne montre encore une représentation au-delà des entrées.
- La discussion sunk-cost / oscillation / valeur d'option est juste sur le fond mais **sans objet** avant ces prérequis. **DIFFÉRER**, MVP = P3a (§7).

### 4.2 OFBP — rejeté dans sa forme
- Les préconditions **formelles** sont connues exactement (code moteur + masques, §2) : les apprendre (« graphe de préconditions appris ») est inutile, et la séparation « formel / empirique / corrélation » demandée par OFBP est précisément ce que le code donne gratuitement pour la partie formelle.
- Les chaînes réelles sont courtes : port → BUILD_Warship ; silo → bombes ; or → ville/amélioration ; troupes > seuil → attaque/BOAT. La planification inverse (STRIPS, régression de buts, GraphPlan, HTN [L] ; apprentissage de modèles d'action ARMS/LOCM [L]) n'a de levier que pour des chaînes longues.
- La partie difficile (« condition utile empiriquement ») est un problème de **valeur**, ramené à OFGV/OFSO.
- **À garder** : une table statique, versionnée et testée contre le moteur, des préconditions formelles par type (y compris seuils d'interface 2 000/5 000 et TTL des candidats), utilisée pour **diagnostiquer** « pourquoi X n'est jamais légal/choisi » — c'est la `MECHANICS_MATRIX` acceptée (STR-002) et jamais produite [F] `PROOF_MATRIX.md:66`.

### 4.3 OFSD — différé
Redondant avec STR-056 (auto-jeu, découverte par avantage), STR-069 §3/OFSO-3, bras C (ligue PFSP). Antériorités : MAP-Elites, recherche de nouveauté, PSRO, ligue AlphaStar [L] ([F] pour AlphaStar et Go-Explore `RESEARCH_REGISTRY.md:109,127`). Faits défavorables : auto-jeu `sp_a` p = 0,91, évolution v2 p = 0,57 [F] `PROOF_MATRIX.md:88` ; reproductibilité des anciennes ligues invalide (STR-010) [F] `PROOF_MATRIX.md:83`. Une archive QD demande des milliers de parties par génération [E] : hors de portée à ≈ 15 déc/s. **DIFFÉRER** jusqu'à ce qu'un réseau batte v5 en sélection.

### 4.4 OFAL — garder une version simple
- Fondé sur un fait : MASKSTOP a été trouvé par un diagnostic manuel de revenus, pas par un test ; la décision d'apparition était **exclue des ledgers** [F] `JOURNAL.md:1289`. Une recherche systématique de contradictions bon marché a un rendement élevé.
- Redondant en partie avec STR-071 (Neural Lab) et STR-012 ; antériorités : plan d'expérience bayésien, « Robot Scientist » [L].
- **Garder** : (a) scanners d'invariants sur les JSON de benchmark (toutes décisions, apparition incluse) : types émis à la 1re décision, ordres sans effet en série, « 1 tuile + réserve ≥ 90 % » (cas bg74000001 [F] `JOURNAL.md:1320`), taux d'acceptation BOAT par cause, écart ledger/compteurs moteur ; (b) registre d'hypothèses (observation, explications rivales, test discriminant, coût, résultat).
- **Rejeter pour l'instant** : priorisation automatique « importance × incertitude × discrimination / coût » (heuristique non validée), injection de défauts à grande échelle, auto-proposition de correctifs.

---

## 5. Antériorités (synthèse)

| Élément STR-075/076 | Antériorités | Déjà dans le projet |
|---|---|---|
| Experts + arbitre / gating | mélanges d'experts (Jacobs et al. 1991), MoE parcimonieux (Shazeer et al. 2017) [L] | MISSION §21 (MetaController, comparer monolithique vs experts) ; STR-029 |
| Débat / critiques croisées | Irving et al. 2018 ; débat multi-agents de LLM [L] | — (aucune preuve pour de petites politiques) |
| Plans multi-étapes, options | Sutton-Precup-Singh 1999 ; option-critic ; FeUdal [F] registre | STR-028, STR-057, STR-069, bras B |
| Évaluation d'objectifs | UVFA, HER, successor features/GPI, terminaison d'options [L] | STR-069 §1 (Q(s,o), replanification) |
| Planification par modèle / recherche distillée | Dyna, MuZero, Expert Iteration, Reanalyse [F] registre | STR-021/022, bras F/J, OFSO-0 |
| Planification inverse | STRIPS, régression de buts, GraphPlan, HTN, ARMS/LOCM [L] | — |
| Qualité-diversité / ligues | MAP-Elites, novelty search, PSRO, AlphaStar [L/F] | STR-056, bras C, OFSO-3 |
| Laboratoire de falsification | plan d'expérience bayésien, Robot Scientist [L] | STR-012, STR-071, protocole STR-070 |
| Budget de calcul adaptatif | méta-raisonnement (Russell & Wefald), ACT (Graves 2016) [L] | MISSION §25 |
| Professeur privilégié → élève légal | « learning by cheating », critique asymétrique [L] | bras F/J (étiquettes hors ligne) |

Aucune revendication de nouveauté n'est défendable pour OFCI/OFGV/OFBP/OFSD/OFAL ; au mieux une intégration spécifique au domaine (étiquettes contrefactuelles exactes du moteur officiel), comme déjà conclu pour OFSO [F] `RESEARCH_REGISTRY.md:134`.

---

## 6. Gain attendu par heure de calcul

On ne peut pas chiffrer honnêtement un gain de victoires avant expérience ; le tableau classe les leviers par **(a) lien avec le déficit mesuré, (b) preuve antérieure, (c) coût [E], (d) valeur d'information**. Étalons de coût : évaluation 206–242 s-worker/partie, ≈ 14,8 déc/s pour la machine [M] §1.5 ; BC ≈ 7 h [F].

| Levier | Cible le déficit mesuré ? | Preuve antérieure | Coût [E] (4 cœurs) | Valeur d'information | Rang |
|---|---|---|---|---|---|
| **Mesures bon marché** (sham de complémentarité, suivi naval, scanners) | indirect : décident des leviers suivants | MASKSTOP trouvé par diagnostic [F] | ≈ 1,5–2 h (une passe de 108 parties) + 0 pour les scanners | **très élevée** | **0** |
| **Recollecte DAgger corrigée** (MASKSTOP=1, RNG corrigé, nouvelles graines de collecte `c<seed>-`) | **oui** : le professeur survit mieux là où e08 meurt (Europe 20 : 16 vs 9 survivants [M]) ; DAgger est conçu pour combler l'écart élève/professeur sur les états de l'élève (Ross et al. 2011 [F] registre) | DAgger2 : 6/30 → 18/30 survivants [F] `PROOF_MATRIX.md:77` ; DAgger spawn it1 sans gain mais **collecté sous embargo parasite** (états hors distribution) [F] `JOURNAL.md:1299` → test confondu, à refaire | collecte ≈ 1–2 h + BC ≈ 7 h + évaluation 9–14 h (§7) | élevée | **1** |
| **Observation de la menace** (identité de l'attaquant, §2) dans la même collecte, bras masqué | **oui** (cause des morts : attaques terrestres de nations [F] ; e08 attaquait son futur tueur 4/11 [F] `JOURNAL.md:1262`) | Neural Lab : les jetons d'attaque ne portent presque rien (0,03) [F] `NEURAL_LAB_PLAN.md:63` (cohérent avec l'absence d'identité) | + 1 BC (≈ 7 h) + évaluation partagée | moyenne | **2** (groupé avec 1) |
| **Sonde de calibration** (OFGV-0) | non (prérequis) | `dead_within_20` AUC 0,95 vs 0,92 brut [F] | < 1 h, 1 cœur | décide OFGV | **3** |
| **Marge oracle** (« ranker sans débat », OFSO-0-lite) | oui si marge | STR-004 : 0/6 alternatives sauvent [F] `PROOF_MATRIX.md:63` ; composantes isolées : négatif [F] `JOURNAL.md:1270-1280` ; relais v5 ≈ 1 000 ticks avant la mort : 4/5 [F] `JOURNAL.md:1265` | ≈ 2–4,5 h de simulation | décide OFCI/OFSO et H-A | **4** |
| **v4 + escorte** | **non démontré** : 0 navire de guerre chez v5 et e08 [M], morts terrestres [F] | aucune (jamais entraînée) | nouvelle collecte toutes vues + ≥ 2 BC à ≈ 2–2,6× le coût réseau + spécialiste RL ≈ 4 h (200 k déc. [F] `PLAN_VISION_ET_INVASION.md:163`) | faible tant que la fréquence de danger naval est inconnue | **6** (conditionnel) |
| **OFCI complet** | inconnu | aucune | semaines de développement ; évaluation ≥ 8 bras (A–H) × 250+ paires | faible avant le rang 4 | **dernier** |

**Pourquoi la recollecte corrigée est le meilleur pari [I]** : (1) c'est le seul levier dont le signal d'apprentissage (étiquettes v5) est meilleur que l'élève précisément là où l'écart est mesuré ; (2) la dernière itération DAgger est **invalide comme test** (embargo) ; (3) coût connu, pipeline existant ; (4) plafond attendu ≈ niveau v5 en survie — elle ne fera pas dépasser v5 en victoires, mais elle supprime le principal confondant avant tout travail d'architecture. Pour **dépasser** v5, il faudra un signal au-delà de l'imitation (AWBC/IQL du bras I, ou étiquettes contrefactuelles OFSO-0) — à décider avec la marge oracle (rang 4).

**Diagnostic gratuit à faire avant (descriptif [M])** : e08 corrigé améliore 4,4× moins (UPGRADE 2,7 vs 11,7 pour 1 000 décisions). La capacité de troupes croît de 250 000 par niveau de ville [F] `JOURNAL.md:163`. Avant tout DAgger ciblé, comparer `maxTroops` à tick égal (e08 vs v5, Europe 20) dans les traces existantes : si l'écart de capacité précède les morts, l'économie de capacité est une cause candidate (hypothèse, pas une règle à coder).

---

## 7. Programme proportionné (ordre, critères GO/NO-GO, coûts)

Règles communes (toutes étapes) : protocole `docs/PROTOCOLE_COMPARAISON.md` ; pré-enregistrement JSON committé et SHA cité au JOURNAL **avant** la première partie ; deux bras sur le **même git head** (sel74 comparait 31231a7 et 09ff7fa, « non bloquant » [F] `reports/maskstop_compare.txt`), `git_dirty=false`, `engine_dirty=false`, mêmes drapeaux perf, `OFSI_MASKSTOP=1`, `OFSI_RNG_LEGACY` vide, décodage échantillonné identique (`spawngreedy:` comme e08) ; bloc de graines **neuf vérifié vierge** (commande de `PROTOCOLE_COMPARAISON.md:97`) — les blocs 72M (30), 73M (6), 74M (108) sont consommés ; 82M + GiantWorldMap/Australia/MiddleEast **intouchés** jusqu'à ce qu'un candidat batte v5 en sélection. Un seul chantier CPU lourd à la fois. Le bras v5 d'un bloc de graines est calculé **une fois** et réutilisé par tous les candidats du même bloc tant que l'identité du code ne change pas [I] (économise ≈ 45 % de chaque comparaison).

### P0 — Instrumentation (0 calcul lourd ; ≈ ½–1 jour de développement)
- Scanners d'invariants (OFAL-lite) sur `benchmarks/*.json` et traces, **décision d'apparition incluse**, sortie JSON + test PASS/FAIL. Corriger `compare_big` sur ligne `error` (R9 [F] `PROOF_MATRIX.md:45`).
- Vérifier par `perf/diff_engine.py --snaphash` que `OFSI_NAVAL_TRACK=1` est sans effet sur le jeu **en profil v3** (vérifié seulement en v4 [F] `PLAN_VISION_ET_INVASION.md:189`) et ajouter le danger **le long de la route** (défaut connu [F] `PLAN_VISION_ET_INVASION.md:238`).
- GO pour P1 : tests PASS. Aucun critère de force.

### P1 — Mesures discriminantes (≈ 1,5–2 h de mur [E] ; une passe)
Rejouer **e08 corrigé** sur les **mêmes** graines sel74 (déjà consommées : aucune nouvelle consommation) avec une **autre graine de décodage** de l'agent, suivi naval actif.
- **M1 (sham de complémentarité, pré-enregistré)** : discordance de victoires D(e08, e08′) vs D(e08, v5) = 45 [M]. **NO-GO pour l'hypothèse H-A** si D(e08, e08′) ≥ 36 (= 0,8 × 45) : la complémentarité v5/e08 serait indiscernable du bruit de décodage. Mesure aussi la discordance « sous H0 » utile au calcul de puissance.
- **M2 (hétérogénéité)** : le motif Asia+/Europe− se reproduit-il chez e08′ ? (descriptif, pas de test).
- **M3 (naval)** : fréquence des départs de transport « en danger » (navire adverse à ≤ 130 tuiles du départ, de la cible ou de la route) et taux arrivé/coulé ; rapport ledger « accepté » vs compteurs moteur. **NO-GO pour toute dépense v4/escorte** si départs en danger < 5 % des transports (seuil déjà pré-écrit [F] `PLAN_VISION_ET_INVASION.md:162`) ; sinon P5 devient éligible.
- **M4** : `maxTroops` à tick égal e08 vs v5 sur Europe 20 (descriptif, §6).

### P2 — Recollecte DAgger corrigée (pari principal ; ≈ 18–24 h de mur [E] au total)
- **Hypothèse (pré-enregistrée)** : « BC it5 (agrégat it3 + DAgger collecté avec MASKSTOP=1 et RNG corrigé) survit plus souvent que e08 corrigé avant l'horizon 2500 ». Bras principal **sans** les shards `dagger_spawn_it1` (collectés sous embargo [F] `JOURNAL.md:1299`). Même recette que bc_v5_spawn (époques, EMA, patience) ; checkpoint par époque (pas de reprise dans `pretrain.py`).
- **Collecte** : cartes de développement Europe/NorthAmerica/Asia × 20/100 Medium, graines de collecte neuves ; on **enregistre** l'identité de l'attaquant entrant (pour H-C) sans la donner au bras principal.
- **Critères** : famille de Holm {survie, victoire} (survie déclarée co-primaire parce que l'hypothèse porte sur elle — autorisé si déclaré avant [F] `PROTOCOLE_COMPARAISON.md:11`). Plan séquentiel O'Brien-Fleming, regards à **108 / 216 / 324** paires : sous l'hypothèse d = 0,30 et +10 pts, puissance prévisionnelle 0,91, α exact 0,046, effectif moyen sous H1 ≈ 254 [M] `power.py --sequential obf --looks-n 108,216,324` ; bornes effectives recalculées sur les D observés (`--seq-obs`). Futilité non contraignante : b ≤ c au regard 2 → arrêt « pas de gain démontré ».
- **Coût [E]** : collecte 1–2 h (44 parties ≈ 0,6 h d'élève à 206 s-worker/partie, plus l'étiquetage v5 non mesuré) ; BC ≈ 7 h ; évaluation jusqu'à 324 paires : candidat ≈ 4,6 h, e08 corrigé sur le nouveau bloc ≈ 4,6 h, v5 ≈ 5,4 h (une fois, réutilisable).
- **GO** : rejet en faveur du candidat sur la survie (Holm) → nouveau candidat de référence neuronal ; comparer ensuite à v5 sur le même bloc (bras déjà calculé). **NO-GO** : futilité ou non-rejet à 324 → l'imitation corrigée ne comble pas l'écart à ce volume ; **ne pas** relancer plus d'époques ; passer à P4 selon P3.

### P3 — Sondes de viabilité (hors ligne, en parallèle de rien de lourd)
- **P3a OFGV-0 / calibration (< 1 h CPU, 1 cœur [E])** : prédire victoire, mort à 50 et 200 décisions, victoire adverse, depuis (i) entrées brutes (logistique), (ii) `ctx` d'e08 (linéaire), (iii) tête de valeur d'e08 ; données `val_common_v3` + shards P2, split par épisode **et** par carte. Brier, ECE, AUC avec bootstrap par épisode. **GO OFGV** seulement si (ii) bat (i) en Brier (IC excluant 0) à 200 décisions **et** ECE ≤ 0,05 (seuil proposé, à figer avant). Sinon **NO-GO** : il manque un modèle de valeur, pas une couche d'objectifs.
- **P3b Marge oracle (≈ 2–4,5 h de simulation [E])** : 60–100 ancres prises dans les parties de référence de P2 (Europe/NorthAmerica : déclencheurs observables de menace + 30 % de quota uniforme), snapshots avec portes de fidélité (`counterfactual_at.py:25-33`, échecs comptés et exclus). Candidats : action propre d'e08, 3 autres échantillons d'e08, action de v5, STOP ; **options de niveau politique** « suivre v5 pendant 50 décisions » / « suivre e08 pendant 50 ». Continuation e08, R = 3 graines de décodage, H = 50–100 décisions ; issue : survie et tuiles à H. **Témoin obligatoire** : maximum sur des répétitions du *même* candidat (corrige le biais « max de valeurs bruitées »). Coût : 100 ancres × 8 candidats × 3 × 100 déc. = 240 k déc. simulées ≈ 4,5 h à 14,8 déc/s ; ≈ 2,3 h à H = 50 [E]. Étiquettes **hors ligne uniquement** (§3.3).
  - **GO ranker par décision** (OFSO-0 / « OFCI-lite sans débat ») si la marge au-delà du témoin est positive dans ≥ 20 % des ancres avec test des signes apparié p < 0,05 (seuils proposés).
  - **GO sélecteur de politique** (H-A) si seules les options de niveau politique montrent une marge.
  - **NO-GO conseil/débat** si aucune des deux n'en montre : aucun arbitre ne peut récupérer une marge absente.

### P4 — Conditionnel à P3
- Si P3b GO (décision) : bras J/OFSO-0 (`PLAN_BRAS_ALTERNATIFS.md:139-150`) avec, **dans l'ordre**, les contrôles : modèle unique de capacité égale ; ranker sans critique ; ensemble moyen de checkpoints existants (e07/e08/e11) sans entraînement. Le « débat » n'est testé que si le ranker simple montre un gain et qu'il existe des experts **à données différentes**.
- Si P3b GO (politique) : H-A (§8).
- Si P3a GO : prototype OFGV limité à « continuer / basculer » entre options de niveau politique (la seule notion d'objectif que l'architecture actuelle peut porter sans mémoire).

### P5 — Naval (conditionnel à P1-M3)
Contrôle causal de l'escorte sur **états authentiques** sans overrides (`PLAN_VISION_ET_INVASION.md:154`, toujours à faire [F] ligne 237) **avant** toute collecte v4 ou tout spécialiste. Pas d'imitation de l'escorte (v5 n'en fait pas).

### Coût total indicatif [E]
P0–P1 ≈ 2 h de calcul ; P2 ≈ 18–24 h ; P3 ≈ 3–5,5 h ; soit ≈ 1–1,5 jour de machine (4 cœurs) avant toute décision d'architecture. GPU : non requis (aucun sur cette machine [F] `JOURNAL.md:61`) ; le PC du propriétaire (≈ 3,9× plus rapide pour un BC [F] `JOURNAL.md:463`) raccourcirait P2 s'il devenait disponible (R4).

---

## 8. Hypothèses architecturales proposées par cet audit

**HYPOTHÈSE H-A — Sélecteur de politique à basse fréquence.** Un sélecteur appris qui choisit, toutes les 50–100 décisions et à partir de l'observation légale seulement, quelle politique complète suivre (v5 ou e08 corrigé) capte une partie de leur complémentarité. Indice [M] : sur sel74, l'oracle a posteriori « meilleur des deux par partie » gagnerait 73/108 (28 victoires communes + 22 + 23) contre 51 — **mais** une grande part de cette discordance peut être du bruit de décodage (e08 sur sa propre apparition avec une autre graine survit 12/22 [F] `JOURNAL.md:1264`). C'est un MoE au niveau des politiques, pas un conseil par décision ; coût d'inférence quasi nul. Réserve : un hybride avec un professeur scripté ne compte pas comme « modèle entraîné » au sens de MISSION §1.
*Falsification* : (1) P1-M1 (D(e08, e08′) ≥ 36 → morte sans entraînement) ; (2) P3b sans marge pour les options de niveau politique → morte ; (3) sinon, sélecteur entraîné sur les étiquettes P3b, évalué en pré-enregistré contre le meilleur des deux seuls ; non-rejet à 324 paires → abandon.

**HYPOTHÈSE H-B — Le préfixe aveugle et l'absence de budget résiduel causent du sur-engagement.** Comme le sous-ordre suivant ne voit ni la cible ni la fraction précédente et que les fractions portent sur les troupes initiales (§2), e08 engagerait des parts cumulées excessives dans les décisions multi-ordres, ce qui contribuerait à sa réserve basse (0,49 vs 0,68 [F] `JOURNAL.md:1263`) et à 0,43 vs 0,25 de troupes par attaque [F] `JOURNAL.md:1266`.
*Falsification (bon marché)* : sur 18 parties Europe 20 rejouées avec `--trace-decisions` (≈ 15 min [E]), comparer la distribution de la somme des fractions de troupes par décision (ATTACK_NEUTRAL + ATTACK_PLAYER + BOAT + DONATE_TROOPS) entre e08 et v5. Si elles ne diffèrent pas (bootstrap par partie, IC incluant 0), H-B est réfutée comme cause ; sinon seulement, ablation STR-020 (préfixe type+cible+fraction et budget résiduel) à capacité égale. Note : le bras `cap5` (qui inclut la règle de réserve de v5) n'a donné que +2 survies venant d'une seule partie [F] `JOURNAL.md:1276` — indice déjà défavorable à une explication « réserve seule ».

**HYPOTHÈSE H-C — L'identité de l'attaquant manquante empêche d'apprendre la réponse à la menace.** `state2` fournit `from` pour chaque attaque entrante [F] `adapter/state2.mts:27`, `build_obs` le jette [F] `space.py:115` ; la politique ne peut pas lier « je suis attaqué » au jeton du joueur (alliance, défense ciblée, ne pas provoquer le futur tueur).
*Falsification* : profil versionné (`arch` gardé comme pour v4) ajoutant un pointeur attaquant→jeton joueur ; **même** collecte P2, deux BC (champ ouvert / champ remplacé par celui d'un autre état — témoin d'information à capacité égale, comme A3-témoin [F] `PLAN_VISION_ET_INVASION.md:95`). Prédiction : sous patching, la contribution des jetons d'attaque au contraste de menace passe nettement au-dessus de 0,03 [F] `NEURAL_LAB_PLAN.md:63` **et** la survie Europe/NorthAmerica s'améliore vs témoin. Réfutée si l'usage reste ≈ 0 ou si la survie n'est pas meilleure à 324 paires.

---

## 9. Ce qu'il ne faut PAS faire

1. **Pas de recherche en jeu sur snapshot moteur** dans la politique exécutée (état complet + RNG non re-grainable = information cachée, MISSION §20). Uniquement des étiquettes hors ligne, ou un agent « oracle » étiqueté et jamais comparé comme égal.
2. Pas de 9 experts, de matrice d'objections, de dashboard ni de gate de calcul avant P3b.
3. Pas de réutilisation des shards `dagger_spawn_it1` (embargo) dans le bras principal ; pas de comparaison d'e08 corrigé aux benchmarks pré-MASKSTOP.
4. Pas d'escorte par imitation (v5 : 0 navire de guerre) ; pas d'overrides (`infiniteGold`, `instantBuild`) dans les données d'entraînement ou d'évaluation ; pas de navires injectés pour « créer du danger ».
5. Ne pas lire « BOAT accepté » du ledger comme une arrivée ; ne pas interpréter une égalité de victoires non significative (p = 1, puissance 0,31) comme une parité.
6. Pas de nouvelle sélection sur les graines 74M ; pas de confirmation 82M avant qu'un candidat batte v5 en sélection ; une seule confirmation par bloc.
7. Pas de récompense pour proposer, approuver, planifier, construire, escorter ou atteindre un « objectif » intermédiaire ; la victoire officielle reste l'arbitre.
8. Pas plus d'un chantier CPU lourd à la fois ; pas d'entraînement > 7 h sans sauvegarde par époque (pas de reprise dans `pretrain.py`).
9. Ne pas confondre un gain dû à plus de candidats / plus de calcul / plus de données avec un gain d'architecture : toute comparaison OFCI doit égaliser le nombre de candidats, les décisions simulées et les données.

---

## 10. Risques

| Risque | Effet | Atténuation |
|---|---|---|
| Hétérogénéité par carte (Asia vs Europe/NA) | un agrégat « égal » peut masquer une régression | rapporter par strate ; pire groupe ; strates équilibrées dans chaque bloc |
| Malédiction du vainqueur (déjà mesurée 46/96 → 36/96 [F] `PROTOCOLE_COMPARAISON.md:85`) | gains de sélection qui disparaissent | blocs neufs, confirmation unique |
| Bruit de décodage élevé (12/22 sur même apparition [F]) | discordance élevée → n grand (≈ 344 paires pour +10 pts si d = 0,42 [M]) | P1-M1 mesure cette discordance avant de dimensionner |
| Identité de code entre bras | comparaisons inter-versions (sel74 : heads différents) | même head, `git_dirty=false` exigé |
| Redémarrage du conteneur | perte d'époques (déjà arrivé [F] `JOURNAL.md:1235`) | checkpoint par époque, évaluer « interrompu à k/n » sans l'étiqueter final |
| Plafond d'imitation | P2 ne peut pas dépasser v5 durablement | décision P3b/P4 vers un signal au-delà de l'imitation (bras I ou OFSO-0) |
| Fidélité des restores (5,6 % d'échecs, MIRV) | étiquettes P3b biaisées si exclusions non aléatoires | compter et rapporter les exclusions par strate ; analyse de sensibilité |
| Contamination off-policy | mélanger démonstrations et trajectoires PPO | provenance `src`, séparation stricte (skill d'intégrité §4bis) |

---

## 11. Limites de cet audit
- Aucun chiffre de force nouveau : tout [M] est recalculé depuis des JSON déjà publiés ; les tests par carte sont **post hoc** et exploratoires.
- La littérature [L] est citée de mémoire, sans vérification en ligne dans cette session ; ne pas la citer telle quelle dans un rapport publié.
- Les coûts [E] extrapolent sel74 (≈ 14,8 déc/s, Medium, 20/100 bots) ; ils ne valent pas pour World ou 200–400 bots (non mesurés ici).
- Non vérifié ici : effet réel de `OFSI_NAVAL_TRACK` en v3 ; durée exacte d'une collecte DAgger ; temps de restauration d'un snapshot (« non mesuré » [F] `docs/AUDIT_PERF_INDEPENDANT.md:130`).
- Le rejeu STR-074 (bg74000001) était en cours au moment de l'audit ; ses résultats peuvent modifier la priorité de P0/P1.
