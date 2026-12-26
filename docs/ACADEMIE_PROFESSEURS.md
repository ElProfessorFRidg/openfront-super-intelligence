# Académie des professeurs (STR-080) : inventaire, architecture minimale, 3 fiches pilotes, risques

Date : 2026-12-03. Statut : **spécification et squelette testable**. Aucune partie jouée, aucun entraînement, aucun label produit, aucun professeur actif. Le moteur officiel (`vendor/openfront-engine`, commit db8bf7c4) a seulement été lu. Les professeurs v2 à v6 sont gelés et n'ont pas été modifiés.

Niveaux de preuve utilisés ici :
- **FAIT** : lu dans le code (fichier:ligne) ou mesuré dans un fichier existant du dépôt (chemin donné).
- **INFÉRÉ** : déduit d'un FAIT par lecture de code ou par calcul, sans mesure directe.
- **HYPOTHÈSE** : non testé.

Aucune phrase de ce document ne dit qu'une compétence Academy serait meilleure que v5.

Préfixes de chemins : `E/` = `vendor/openfront-engine/packages/engine/src/`, `L/` = `.../engine-lib/src/`. Les citations moteur des fiches JSON sont vérifiées par un test : le fichier existe, la plage de lignes existe et le symbole cité s'y trouve.

## 0. Résumé chiffré

| Quoi | Valeur | Source |
|---|---|---|
| Types d'action de base | 32 (30 ordres possibles, hors STOP et SPAWN) | `ofsi/rl2/space.py:20` |
| Types que v5 peut émettre, d'après son code (v2 = v5 = v6) | 11 sur 30 (12 avec SPAWN) | `coverage.static_types`, test |
| Types que v3 peut émettre, d'après son code | 22 sur 30 | idem |
| Types que v4 peut émettre (tous modules), d'après son code | 26 sur 30 | idem |
| Types qu'aucun professeur ne sait émettre | EMBARGO_OFF, EMBARGO_ALL_ON, EMBARGO_ALL_OFF | idem |
| Types émis par v5 sur sel74 (108 parties, hors apparition) | 11 sur 30 | `reports/ofal_lite/C_couverture_sel74.json` |
| Types émis par e08 corrigé sur sel74 | 18 sur 30 | idem |
| Types jamais émis ni par v5, ni par e08 corrigé, ni par e08 ancien (sel74) | 12 | idem, test |
| UPGRADE sur sel74 | v5 1 116 ; e08 corrigé 220 | idem |
| Démonstrations d'imitation (v2, `demos_real_v3`) | 11 types utilisés sur 32 ; 207 676 décisions ; 697 parties | `benchmarks/coverage_teacher.json` |
| Ajout de mécaniques à v2 par des règles écrites à la main | v3 complet : 6/24 victoires Medium contre 9/24, 12 morts contre 1. v4 « all » : survie 14 → 6 sur 18 (p = 0,021). Aucun profil v4 n'améliore v2. | `docs/JOURNAL.md:188`, `:193`, `:645-650` |
| Squelette `ofsi/rl2/academy/` | 6 modules, 6 fiches (3 générateurs, 3 évaluateurs), 74 tests passés en 0,75 s | §6 |

## 1. Inventaire : ce que les professeurs émettent et ignorent

### 1.1 Sources et méthode

- **Lecture statique (FAIT)** : `ofsi/rl2/academy/coverage.py::static_types` liste les types cités dans le source d'un professeur et dans ceux de ses parents (littéraux, `build("X")`, `"NUKE_" +`). C'est une **borne supérieure** : une règle qui ne se déclenche jamais compte quand même.
- **Mesures (FAIT, fichiers existants, rien n'a été rejoué)** :
  - v5, e08 corrigé et e08 ancien : sel74, 108 parties chacun, ledgers `eval_big` ;
  - v3 : `benchmarks/eval2_teacher3.json`, 48 parties, `usage_types` ;
  - v4 : `benchmarks/t4prof_*.json`, 18 parties par profil, ledgers ;
  - v2 : `benchmarks/coverage_teacher.json`, démonstrations.

Les comptes v4 viennent du ledger (ordres sélectionnés et transmis). Les comptes v3 sont des ordres émis. Ils ne sont pas comparables entre eux : on peut seulement lire la présence ou l'absence d'un type.

### 1.2 Couverture par type (32 types)

Code : ● = le code peut l'émettre, · = non. Mesuré : nombre d'ordres, — = 0.

| Type | v2/v5/v6 code | v3 code | v4 code (module) | v5 sel74 | e08 corr. sel74 | v3 mesuré (48 p.) | v4 « all » (18 p.) |
|---|---|---|---|---|---|---|---|
| STOP | abstention implicite | idem | idem | — | — | — | — |
| ATTACK_NEUTRAL | ● | ● | ● | 17 105 | 13 110 | 4 883 | 1 362 |
| ATTACK_PLAYER | ● | ● | ● | 16 958 | 16 547 | 2 875 | 1 004 |
| BOAT | ● | ● | ● | 8 845 | 6 919 | 1 678 | 414 |
| BUILD_City | ● | ● | ● | 13 456 | 10 215 | 1 300 | 621 |
| BUILD_Port | ● | ● | ● | 333 | 381 | 107 | 49 |
| BUILD_Defense Post | ● | ● | ● | 2 736 | 1 991 | 441 | 331 |
| BUILD_Factory | ● | ● | ● | 580 | 385 | 125 | 38 |
| BUILD_SAM Launcher | · | ● | ● sam | — | — | 14 | 2 |
| BUILD_Missile Silo | ● | ● | ● silo_nuke | 4 | 1 | — | 6 |
| UPGRADE | ● | ● | ● | **1 116** | **220** | 170 | 12 |
| NUKE_Atom Bomb | ● | ● | ● | 189 | 131 | 29 | 2 |
| NUKE_Hydrogen Bomb | · | ● | ● silo_nuke | — | — | 4 | — |
| NUKE_MIRV | · | ● | ● silo_nuke | — | — | 3 | — |
| BUILD_Warship | · | ● | ● warship | — | — | 207 | 51 |
| MOVE_WARSHIPS | · | · | ● warship | — | — | — | 153 |
| CANCEL_ATTACK | · | ● | ● cancel_attack | — | — | 98 | 16 |
| CANCEL_BOAT | · | · | ● cancel_boat | — | 3 | — | 44 |
| DELETE_UNIT | · | · | ● delete | — | 13 | — | 9 |
| ALLY_REQUEST | ● | ● | ● | 9 782 | 8 472 | 1 503 | 1 579 |
| ALLY_REJECT | · | · | ● ally_reject | — | — | — | 130 |
| ALLY_EXTEND | · | ● | ● ally_extend | — | — | 234 | 599 |
| ALLY_BREAK | · | ● | ● betray | — | — | 160 | 12 |
| TARGET_PLAYER | · | ● | ● target | — | — | 380 | 229 |
| DONATE_GOLD | · | ● | · | — | 4 | 2 | — |
| DONATE_TROOPS | · | · | ● donate | — | 1 | — | 31 |
| EMBARGO_ON | · | ● | ● embargo | — | — | 223 | 118 |
| EMBARGO_OFF | · | · | · | — | 10 | — | — |
| EMBARGO_ALL_ON | · | · | · | — | 2 | — | — |
| EMBARGO_ALL_OFF | · | · | · | — | — | — | — |
| SPAWN | ● | ● | ● | (hors compte) | (hors compte) | 63 | (hors compte) |
| EMOJI | · | ● | ● emoji | — | 1 | 572 | 67 |

Note (FAIT) : les 11 types que le code de v2/v5/v6 peut émettre hors apparition sont **exactement** les 11 types que v5 émet sur sel74 (test `test_v5_emitted_within_its_code_and_injected_inconsistency`). v5 utilise donc tout son répertoire ; ce qui lui manque est ailleurs que dans la fréquence. Les types d'e08 absents du code de v5 (CANCEL_BOAT, DELETE_UNIT, DONATE_*, EMBARGO_OFF, EMBARGO_ALL_ON, EMOJI : 34 ordres en tout sur 108 parties) ne viennent donc pas de l'imitation de v5.

### 1.3 Règles codées (FAIT, lecture)

**v2** (`ofsi/rl2/teacher_v2.py`) : une décision contient au plus M_SUB = 3 ordres de types distincts (`add`, :56-58). Ordre de priorité : alliances, guerre, mer, économie, armes.

| Bloc | Règle (seuils) | Lignes |
|---|---|---|
| Apparition | candidat de plus grande masse, égalités tirées au hasard | :45-49 |
| Mémoire | `stalled` = croissance des tuiles < 1 % sur 6 décisions (historique interne) | :52 |
| Menace | `threat` = attaques entrantes non en retraite ; `spare` = troupes − 1,2 × threat | :53 |
| Alliances proactives | `ally_mode=threats` : joueurs ≥ 0,6 × mes troupes, au plus une demande par joueur toutes les 160 décisions | :61-67 |
| Acceptation | demande entrante d'un joueur plus fort | :69-72 |
| Guerre | si spare > 0,3 max ou troupes > 0,8 max : ATTACK_PLAYER vers le voisin attaquable le plus faible si troupes > 1,5 × les siennes, **sinon** ATTACK_NEUTRAL (si non bloqué ou une décision sur 4) | :74-80 |
| Mer | si bloqué, troupes > 0,5 max, ≥ 5 décisions depuis le dernier transport : BOAT vers une cible neutre ou un propriétaire ayant < 0,8 × mes troupes | :82-87 |
| Économie | une construction par décision : Defense Post si threat > 0,5 troupes ; Port si aucun et tuiles > 4 000 ; City jusqu'à 3 + tuiles/3 500 ; Factory ; Port jusqu'à 1 + tuiles/15 000 ; **UPGRADE seulement si rien d'autre, or > 400 k, cible la moins chère** | :89-104 |
| Placement | `rng.choice` parmi les tuiles légales (hasard) | :95 |
| Armes | or > 2,5 M : silo, puis Atom toutes les 3 décisions sur la cible qui a le plus de tuiles | :106-109 |

**v5** (`teacher_v5.py:26-55`) = v2 avec un **dimensionnement** des ordres d'attaque :
- réserve = max(1,3 × threat, 0,15 × max), disponible = troupes − réserve (:31-32) ;
- neutre : min(disponible, 8 500), abandonné sous 1 500 (:37-38) ;
- joueur : min(disponible, 1,67 D), **abandonné** sous 1,22 D (:42-43). Il n'y a pas de repli vers ATTACK_NEUTRAL : la règle v2 a déjà choisi l'un ou l'autre ;
- transport : min(disponible, max(8 500, 1,67 D)) (:48-49) ;
- `shared_budget=False` dans la version gelée (:23) : chaque ordre voit le même budget.

**v6** (`teacher_v6.py:16-27`) = v5, avec City et Factory placées sur une tuile intérieure de façon déterministe.

**v3** (`teacher_v3.py:24-73`) = v2 avec `ally_mode=threats` et 10 règles espacées par des minuteries `_gap` (:19-22) :

| Règle | Condition | Lignes |
|---|---|---|
| SAM | ≥ 3 villes | :36 |
| Warship | ≥ 2 ports, < 2 navires, or > 2 × coût, toutes les 40 décisions | :40 |
| H/MIRV | silo, or ≥ 1,1 × coût | :43-47 |
| CANCEL_ATTACK | menace > 0,7 × troupes et troupes < 0,4 max | :49 |
| EMBARGO_ON | réciprocité | :52-54 |
| ALLY_EXTEND | toutes les 100 décisions | :56 |
| ALLY_BREAK | si bloqué sur 12 décisions, contre un allié 2 × plus faible | :57-60 |
| TARGET_PLAYER | sur le plus grand non-allié | :62-64 |
| EMOJI | vers les nations | :66-68 |
| DONATE_GOLD | or > 3 M | :70-72 |

**v4** (`teacher_v4.py:45-131`) = v2 avec 13 modules regroupés en profils (:15-18). Fusion :
- budget d'or calculé sur la décision (:122-125) ;
- une action « urgente » ne peut évincer que ATTACK_NEUTRAL ou un BUILD/UPGRADE de v2 (`EVICTABLE`, :21, :126-129).

### 1.4 Trous de labels

1. **Types jamais démontrés (FAIT)** : 12 types n'ont été émis ni par v5 ni par e08 sur sel74, et aucun label v5 n'existe pour eux : SAM, H, MIRV, Warship, MOVE_WARSHIPS, CANCEL_ATTACK, ALLY_REJECT, ALLY_EXTEND, ALLY_BREAK, TARGET_PLAYER, EMBARGO_ON, EMBARGO_ALL_OFF. Trois types n'existent dans le code d'**aucun** professeur : EMBARGO_OFF, EMBARGO_ALL_ON, EMBARGO_ALL_OFF. Pourtant la réparation de l'embargo parasite passerait par l'un d'eux (`docs/DIAGNOSTIC_REVENUS.md:8-9`).
2. **Types démontrés seulement par des professeurs nuisibles (FAIT)** :
   - TARGET_PLAYER et ALLY_BREAK (v3, `JOURNAL.md:188-193`) ;
   - EMBARGO_ON (economist : territoire −0,214) ;
   - ALLY_REJECT (diplomat : 261 rejets, −0,172) ;
   - Warship et MOVE_WARSHIPS (naval : −0,125, 92 navires) (`JOURNAL.md:645-650`).

   Les seuls labels qui existent pour ces types sont associés à une dégradation mesurée.
3. **Absence de label pour STOP et l'abstention (FAIT)** : l'abstention est toujours implicite (fin de liste). Aucun professeur ne dit « ici, ne rien faire est le bon choix ». En imitation, une décision vide et une compétence absente se confondent.
4. **États sans label utile (FAIT, `docs/DIAGNOSTIC_RECUPERATION.md:125-128`, `:158`)** :
   - à 1 tuile, v5 émet 36 ATTACK_NEUTRAL sans effet (aucune terre neutre adjacente) et 0 ATTACK_PLAYER (règle 1,5 ×), alors qu'une ATTACK_PLAYER légale avec une conquête non vide existe à 31 décisions sur 31 à partir de la décision 351 ;
   - BOAT est masqué 74 décisions sur 74 parce que 3 transports sont en mer, et CANCEL_BOAT n'est jamais émis.

   Dans ces états, le label v5 existe mais il est **faux** : soit l'ordre est nul, soit il manque une option.
5. **Labels non markoviens (FAIT)**. Ces labels dépendent d'un état interne invisible au réseau (`visibility.py`, catalogue) :
   - historique de tuiles (`stalled`, v2:52 et v3:57) ;
   - minuteries (v2:64, :80, :82, :108 ; v3 `_gap` ; v4 `_due`) ;
   - âge des transports (v4:97) ;
   - tuiles déjà bombardées (v4:74) ;
   - placement tiré au hasard (v2:95).

   Pour l'imitation, ce bruit est irréductible.
6. **Paramètre continu (FAIT)** : v5 émet des fractions en float (`teacher_v5.py:39`, :44, :50). Le réseau n'a que la grille `FRACS`. Le label de quantité est donc arrondi par le décodeur.

### 1.5 Conflits entre modules (FAIT par lecture ; effets INFÉRÉS sauf mention)

| Conflit | Où | Conséquence |
|---|---|---|
| Plafond M_SUB = 3 servi dans l'ordre alliances > guerre > mer > économie | v2 `add` :56-58 | Une décision avec alliance + attaque + transport n'a plus de place pour l'économie. UPGRADE ne passe qu'en dernier recours (:102). Effet sur la partie non mesuré. |
| Abandon d'une attaque de joueur sans repli | v5 :42-43 | Quand la règle v2 a choisi ATTACK_PLAYER et que v5 l'abandonne, aucune expansion neutre n'est proposée à la place (stat `dropped`). |
| Deux constantes de réserve | v2 :53 (1,2 × threat, filtre d'entrée) ; v5 :31 (1,3 × threat, dimensionnement) | Deux seuils différents pour la même grandeur. |
| Le budget d'or ne couvre pas les ordres v2 entre eux | v2 (aucun budget) ; v4 :122 (seulement pour les modules) | Le masque est calculé avant l'exécution des ordres successifs (`teacher_v4.py:6`), ce qui peut produire des ordres refusés faute d'or. Fréquence non mesurée ici. |
| Demande d'alliance contre acceptation | v2 :61-72 : le même type ALLY_REQUEST sert à demander et à accepter ; `add` refuse un 2e ALLY_REQUEST | Une demande proactive dans la décision bloque l'acceptation d'une demande entrante d'un joueur plus fort. |
| Trahison contre alliances proactives | v3 ALLY_BREAK :58 contre v2 alliances :61 ; v4 betray :114 | Un module défait ce que l'autre construit. Mesure : v3 sans break ni target 15/24 contre 6/24 complet (`JOURNAL.md:193`). |
| Embargo contre commerce | v3 :52, v4 :100 contre v2 Port/Factory | L'embargo coupe `canTrade` (`E/game/PlayerImpl.ts:1248-1251`), donc les navires de commerce du port construit à côté. Mesure economist −0,214. |
| TARGET_PLAYER contre relations | v3 :62, v4 :103 | La cible baisse sa relation de −40 envers moi (`E/execution/TargetPlayerExecution.ts:35`). Effet nuisible probable (JOURNAL:188). |
| Navires de guerre sans engagement | v3 :40, v4 :78-85 | Coût de 250 k par navire, aucune règle ne les relie aux transports (`JOURNAL.md:652`, hypothèse b). |

### 1.6 Contraintes de visibilité (FAIT, `ofsi/rl2/academy/visibility.py`)

| Information utilisée par un professeur | Visible en v2 / v3 / v4 ? | Conséquence pour un label |
|---|---|---|
| Identité de l'attaquant (`incoming.from`) | non / non / non (`space.py:115`, registre R-03) | La riposte ciblée et `target` de v4 (:104) utilisent une information cachée. |
| Cible d'une attaque sortante (`outgoing.target_id`) | non (`space.py:114` : booléen seulement) | `cancel_attack` de v4 (:90-91) compare les troupes de la cible : information cachée. |
| Relation des autres envers moi (`theirRelation`) | non | Seule MA relation envers eux est encodée (`space.py:80-81`). |
| Unités ennemies navales et structures | v4 seulement | Escorte et danger de route : v4 obligatoire (`space.py:63-68`, BOATX). |
| Nombre de navires de commerce dans le monde | non | La saturation du commerce (`E/configuration/EngineConfig.ts:307-311`) n'est pas observable. |
| `goldEarned`, destination d'un transport | non | Revenu et utilité d'un transport invisibles. |
| Historique, minuteries, hasard du professeur | jamais | Les labels ne sont pas fonction de l'observation (§1.4.5). |

Le validateur (règle R4) impose qu'une fiche qui lit un champ invisible dans son profil se déclare `oracle` et `label_use = offline_oracle`. Sinon, elle doit choisir un profil enrichi légalement.

## 2. Architecture minimale réutilisable

### 2.1 Trois couches, et rien de plus

1. **Fiche** (`SkillSpec`, une donnée JSON versionnée dans `ofsi/rl2/academy/specs/`) : ce qu'une compétence a le droit d'affirmer, et comment on la teste.
2. **Professeur générateur** (`proposal.SkillTeacher.propose`) : il renvoie des **options légales classées** ou une **abstention motivée**, jamais « l'action optimale ». **Aucun n'est implémenté.**
3. **Professeur évaluateur** (une fiche de rôle `evaluator`) : il mesure l'effet d'une politique à état égal, hors ligne. Il ne propose rien et ne produit aucun label.

Délibérément absents : l'arbitre entre compétences, le budget résiduel inter-compétences et l'exécution. Ils relèveraient d'un « généraliste » candidat, dont rien ne justifie la construction à ce stade (§5).

### 2.2 Contrat SkillSpec (`skillspec.py`, schéma `ofsi-skillspec-v1`)

Champs : `id` (famille.nom), `version` (X.Y.Z), `role`, `family`, `status`, `question`, `lineage`, `zero_compatible`, `evaluator`, `actions`, `sources` (`{id, ref "E|L|R/chemin:lignes", token, fact}`), `visibility` (`profile`, `fields_used`, `oracle`, `label_use`, `markov`), `preconditions` (`exact` | `interface`), `preferences` (empiriques, `mesure` + `evidence` | `hypothese`), `states_useful`, `states_useless`, `alternatives`, `parameters` (`default` + `origin` moteur | professeur | choix | mesure), `expected_effects`, `success_criteria` (`metric`, `comparator`, `reference`, `tool`, `level`, `primary`), `cases` (`positive`, `negative`, `abstention`), `fixtures` (`reachable` | `controlled` | `unit` | `identity`), `measurable_now`, `risks`.

Règles imposées par `validate`. Chaque règle a au moins un test avec un défaut injecté :

| Règle | Contenu |
|---|---|
| R1 | Rôle générateur XOR évaluateur. Un générateur nomme un évaluateur **distinct**, enregistré, de même famille (`registry.cross_check`). |
| R2 | `lineage = teacher` et `zero_compatible = false`, toujours. |
| R3 | Une précondition `exact` cite le moteur (E/ ou L/). Une préférence empirique n'est jamais `exact`. Une préférence « mesurée » cite sa preuve. `verify_sources` vérifie le fichier, la plage de lignes et le symbole. Un moteur absent donne « non vérifié », jamais « bon ». |
| R4 | Les champs lus sont catalogués. Un champ invisible impose `oracle` + `offline_oracle`. La mémoire du professeur impose `markov = false`. Un évaluateur a le profil `evaluation_hors_ligne` et `labels = aucun`. |
| R5 | Au moins un cas positif, un négatif et un d'**abstention**. Les codes d'abstention sont les seuls motifs acceptés par `proposal.check`. |
| R6 | Les critères sont mesurables (outil nommé). Le critère principal n'est jamais la fréquence d'usage, le taux de proposition ou l'accord avec un professeur. |
| R7 | Au moins une fixture `reachable` (état atteint par le jeu normal). Les overrides (`infiniteGold`, `instantBuild`…) ne sont permis qu'en `controlled` + `allowed_for: test_only`. |
| R8 | Actions parmi les 32 types, sauf STOP et SPAWN. MOVE_WARSHIPS_N exige le profil `v4+escort`. |
| R9 | Statuts possibles : spec → draft → shadow → active → retired. `active` est refusé par le registre tant que `ACTIVE_ALLOWED = False` : la levée du verrou est une décision humaine. |

### 2.3 Interface de proposition (`proposal.py`)

`ProposalSet(skill_id, skill_version, options, abstain, abstain_reason, confidence, preconditions)`. `check` vérifie que :
- il y a soit une abstention (avec un code de la fiche), soit au moins une option, jamais les deux ;
- chaque type appartient à la fiche et est légal selon `type_mask` ;
- le pointeur est légal selon `ptr_mask`, et absent pour `NO_PTR` ;
- le paramètre n'est présent que si le type en prend un (fraction dans ]0, 1]) ;
- il n'y a pas de doublon de type, avec le préfixe déjà choisi ;
- si le préfixe est plein (3 ordres), seule l'abstention est possible ;
- la confiance est dans [0, 1] (non calibrée).

`mask_digest` fournit l'empreinte des masques pour la provenance.

### 2.4 Séparation générateur / évaluateur

- L'évaluateur mesure un **effet** (survie locale, or, issue des transports) à état égal et graines appariées, avec un **témoin A contre A** (différence nulle exacte) et un **contrôle d'outil** (retrouver un effet déjà connu). Il ne lit jamais les propositions comme critère.
- Le générateur ne peut pas être son propre évaluateur (R1). Une métrique d'accord ou de fréquence ne peut pas être principale (R6).

### 2.5 Provenance et lignée (`provenance.py`, lien avec `ofsi/rl2/lineage.py`)

Un enregistrement par proposition contient : professeur@version, `lineage = teacher`, parent `builtin:teacher_academy`, graine, tick, décision, profil d'observation, SHA-256 des masques, préfixe, options ou abstention, split, drapeaux de décodage, commit moteur, commit du code.

`check_record` refuse :
- une lignée autre que `teacher` ;
- un parent absent ;
- un split inconnu ;
- une graine d'un bloc réservé : 72-77,99 M, 80-81,99 M, ≥ 82 000 001 ;
- des drapeaux autres que `OFSI_MASKSTOP=1` et `OFSI_DECODE_SEED=hash` ;
- l'absence du commit moteur.

`builtin:teacher_academy` est une racine professorale de `lineage.TEACHER_ROOTS`, et le motif `academy` est dans `TEACHER_PATH_PATTERNS`. Les tests vérifient que `lineage_class()` vaut `teacher` et qu'un chemin `runs/academy_*` est refusé. **Aucun label Academy n'est utilisable en OpenFront Zero strict**, même de façon transitive.

## 3. Choix des trois familles pilotes

| Famille | Pourquoi elle | Écart prouvé (FAIT) | Ce qui manque |
|---|---|---|---|
| Prévention d'effondrement / réserve | 11 morts sur 11 : attaque terrestre d'une nation plus forte (`DIAGNOSTIC_MORTS_PRECOCES.md:38`). Le paquet v5 est celui qui a fait gagner la survie (`JOURNAL.md:686`). | v5 59/66 contre v2 39/66. Au point K_A, chute évitée 19/21 pour v5 contre 13/21 pour les témoins. À 1 tuile, aucune politique ne reconquiert (3/21 des deux côtés). | Une option de sortie à petit territoire ; abandon des ordres nuls. |
| Économie / améliorations | v5 1 116 UPGRADE contre 220 pour e08 (sel74). | L'écart d'or vient à 92 % du commerce, causé par l'embargo parasite (`DIAGNOSTIC_REVENUS.md:6-9`). L'écart d'UPGRADE est **peut-être** en aval du revenu : HYPOTHÈSE NON MESURÉE sur sel74 post-MASKSTOP (DIAGNOSTIC_REVENUS étudie les anciennes morts n=11 et une intervention spawn-only ; les 220 ordres persistent sans embargo parasite au spawn ; STR-083 §C). | Une règle d'amélioration fondée sur l'effet exact (+250 k de max par niveau de ville ; une chance de navire par niveau de port, seulement avec des partenaires). |
| Naval / escorte | 0 navire de guerre chez v5 (0 décision sur 207 676 démos, 0 sur sel74). Places de transport pleines à 1 tuile. | Seule preuve sur l'issue des transports : le scénario instrumenté (overrides, pilote scripté). Le profil naval v4 a nui (−0,125). | Des états authentiques avec danger visible. L'utilité de l'escorte n'est pas établie. |

## 4. Fiches pilotes (texte complet : `ofsi/rl2/academy/specs/*.json`)

Les fiches JSON font foi. Ce qui suit en est le résumé lisible. Les trois générateurs ont le statut `spec` : aucun code de proposition n'existe.

### 4.1 `reserve.engagement_sous_menace` (générateur) → évaluateur `reserve.eval_survie_locale`

- **Question** : engager des troupes (contre qui, combien), rappeler une attaque, tenter une sortie à petit territoire, ou s'abstenir ?
- **Actions** : ATTACK_PLAYER, ATTACK_NEUTRAL, CANCEL_ATTACK, ALLY_BREAK. **Profil** : v3, sans oracle. La riposte ciblée est désactivée (`riposte_enabled = false`) faute de `incoming.from`.
- **Préconditions exactes (moteur)** :

| Id | Précondition | Source |
|---|---|---|
| E1 | Cible non amie et frontalière | `E/game/PlayerImpl.ts:1931-1956` ; `E/execution/AttackExecution.ts:100-110` |
| E2 | Pas de tuile à conquérir au contact ⇒ ordre annulé, troupes rendues | `AttackExecution.ts:182-190` |
| E3 | Troupes débitées tout de suite ; croissance nulle à réserve pleine | `AttackExecution.ts:129-139` ; `L/configuration/Config.ts:344-355`, `:385-391` |
| E4 | Coût minimal à A ≥ 1,67 D, vitesse maximale à A ≥ 1,22 D | `E/configuration/EngineConfig.ts:78`, `:595-601`, `:607-609` |
| E5 | Attaquer un non-bot : embargo et relation −70, sauf si ma relation envers lui est déjà hostile | `AttackExecution.ts:112-121`, `:199-225` |
| E6 | Nation Medium en FFA : je suis candidat à `weakest` si j'ai moins de troupes qu'elle, à `hated` si elle m'est hostile et que je n'ai pas plus de 3 × ses troupes | `E/execution/nation/NationAttackBehavior.ts:519-529`, `:539-549`, `:580-582`, riposte `:383-390` |
| E7 | CANCEL_ATTACK : retour après 20 ticks, −25 % contre un joueur | `E/execution/RetreatExecution.ts:11`, `:28-37` ; `AttackExecution.ts:36`, `:288-293` |
| E8 | Sous 100 tuiles : conquête totale possible et annexion d'enclave testée à chaque tick | `AttackExecution.ts:466-469` ; `E/execution/PlayerExecution.ts:122-130` |
| E9 | ALLY_BREAK : traître pendant 300 ticks, défense × 0,5 | `L/configuration/Config.ts:105-110` |

- **Préférences empiriques** :
  - P1 mesurée : le paquet v5 ;
  - P2 mesurée : K_A ;
  - P3 mesurée : plafonner seul augmente la part de décisions sous attaque (0,38 contre 0,28) ;
  - P4 **hypothèse** : garder au moins autant de troupes que la nation voisine la plus forte réduit les attaques subies ;
  - P5 mesurée : une sortie existe à 1 tuile et v5 ne la tente pas.
- **États utiles** :
  - U1 : retenue sous menace ;
  - U2 : CANCEL_ATTACK en option ;
  - U3 : sortie à ≤ 100 tuiles, proposée **avec** l'abstention et sans score ;
  - U4 : ALLY_BREAK puis ATTACK_PLAYER quand le seul voisin est allié, coût de traître explicite.
- **États inutiles** :
  - X1 : ATTACK_NEUTRAL sans terre neutre adjacente ;
  - X2 : provoquer une nation plus forte non hostile ;
  - X3 : ALLY_BREAK hors petit territoire ;
  - X4 : rappeler une attaque neutre sans menace.
- **Cas** :
  - positifs : `sortie_petit_territoire` (id 1 après la décision 351), `retenue_sous_menace` (id 1 à K_A : 1,44 M de troupes, 632 k en attaque entrante) ;
  - négatifs : `neutre_sans_adjacence`, `provocation_nation_forte` ;
  - abstentions : `aucune_option_utile`, `adjacence_inconnue`, `identite_attaquant_invisible`, `phase_apparition`.
- **Critère principal** : survie locale à K+300 et chute évitée, au moins égales à v5 seul plus une marge pré-enregistrée, sur les mêmes états authentiques. Outil : `diag_deaths.py`, relais `relay:K1:K2:A|B`.
- **Vetos** :
  - part de décisions sous attaque ≤ référence ;
  - 0 ordre nul proposé.

  Victoire en partie complète : non-infériorité puis supériorité, cadre `PREREGISTRATION_IT2`.
- **Fixtures** :
  - F1 `reachable` : K_A, K_B et K_bas de l'id 1 et des 6 parties de `DIAGNOSTIC_RECUPERATION.md:68`, pour le diagnostic seulement (graines consommées) ;
  - F2 `reachable` : Forge `menace_reserve_v1` sur des graines 79 M ;
  - F3 `identity` : mode ombre ;
  - F4 `unit` : états synthétiques.
- **Mesurable aujourd'hui** : survie et chute par relais, part sous attaque, conquête non vide et prédicat d'enclave (`diag_recup.py`), victoires appariées.

### 4.2 `economie.amelioration_structures` (générateur) → évaluateur `economie.eval_revenu_plafond`

- **Question** : l'or doit-il servir à améliorer (quoi), à construire, ou rester en caisse ?
- **Actions** : UPGRADE, BUILD_City, BUILD_Port. **Profil** : v3, sans oracle. Le nombre de navires de commerce dans le monde n'est pas lu.
- **Préconditions exactes** :

| Id | Précondition | Source |
|---|---|---|
| E1 | Type améliorable (Port, Silo, SAM, City, Factory ; **pas** Defense Post), unité terminée, à moi, or ≥ coût | `E/game/PlayerImpl.ts:1494-1518` ; `L/configuration/Config.ts:220-248` ; `E/execution/UpgradeStructureExecution.ts:37-47` |
| E2 | Améliorer coûte **exactement** le prix d'une unité neuve du même groupe, sans tuile ni délai (une ville neuve : 20 ticks) | `PlayerImpl.ts:1520-1525`, `:553-567` ; `EngineConfig.ts:357-362`, `:389-393`, `:449-466` ; `Config.ts:243-248` |
| E3 | Un niveau de ville = +250 000 de max de troupes, comme une ville neuve | `Config.ts:162-163`, `:344-351` |
| E4 | Relever le max relance la croissance à réserve pleine | `Config.ts:385-391` |
| E5 | Un niveau de port = un tirage de navire de commerce en plus, **sans effet sans partenaire sur la même eau** | `E/execution/PortExecution.ts:87-104`, `:118-129` ; `EngineConfig.ts:242-245`, `:279-284`, `:314-331` |
| I1 (interface) | `self.units` compte les unités, pas les niveaux | `adapter/state2.mts:25` |

- **Préférences** :
  - P1 mesurée : 1 116 contre 220 ;
  - P2 mesurée : l'écart d'or vient du commerce et de l'embargo ;
  - P3 mesurée : niveaux de port 0,64 contre 1,07 ;
  - P4 et P5 hypothèses : rendement relatif ville / port.
- **Cas** :
  - positifs : `reserve_pleine_ville`, `port_avec_partenaires` ;
  - négatifs : `port_sous_embargo_total`, `poste_de_defense` ;
  - abstentions : `or_insuffisant`, `menace_prioritaire`, `phase_apparition`.
- **Critère principal** : or de commerce et de trains par décision, et max de troupes sur 100 décisions. Non-infériorité pré-enregistrée contre v5 seul, sur les mêmes états bifurqués (`diag_revenus.py`).
- **Vetos** :
  - 0 amélioration sans partenaire ;
  - décisions sous attaque ≤ référence.

  La fréquence d'usage n'est qu'un critère **descriptif**, jamais principal (le test vérifie que la validation l'accepte en secondaire seulement).
- **Fixtures** :
  - F1 : états bifurqués de `diag_revenus` (diagnostic seulement) ;
  - F2 : famille Forge `eco_upgrade` à créer, sans override, graines 79 M ;
  - F3 : ombre ;
  - F4 : unitaires.

### 4.3 `naval.transport_slots_escorte` (générateur) → évaluateur `naval.eval_issue_transports`

- **Question** : lancer, rappeler, escorter un transport, ou s'abstenir ?
- **Actions** : BOAT, CANCEL_BOAT, BUILD_Warship, MOVE_WARSHIPS, MOVE_WARSHIPS_N. **Profil** : `v4+escort`, obligatoire pour les jetons navals et le danger de route.
- **Préconditions exactes** :

| Id | Précondition | Source |
|---|---|---|
| E1 | Moins de 3 transports, cible attaquable atteignable par l'eau | `E/game/TransportShipUtils.ts:6-32` ; `EngineConfig.ts:511-516` ; `E/execution/TransportShipExecution.ts:82-95` |
| E2 | CANCEL_BOAT : retour, 75 % des troupes rendues, place libérée | `E/execution/BoatRetreatExecution.ts:21-36` ; `TransportShipExecution.ts:35`, `:225-256` |
| E3 | Un navire de guerre cible d'abord les transports, portée 130 | `E/execution/WarshipExecution.ts:338-340` ; `EngineConfig.ts:760-766` |
| E4 | Construction près d'un port sur la même eau, coût +250 k par navire | `PlayerImpl.ts:1715-1731` ; `EngineConfig.ts:352-356` |
| E5 | Pas de déplacement vers une autre eau | `E/execution/MoveWarshipExecution.ts:20-45` |
| E6 | Débarquer chez un non-bot rejette ses demandes d'alliance | `TransportShipExecution.ts:97-104` |

- **Préférences** :
  - P1 mesurée : places pleines, 0 CANCEL_BOAT ;
  - P2 mesurée : profil naval v4 nuisible ;
  - P3 mesurée **en scénario instrumenté seulement** : transport seul coulé 3/3, escorte arrivée 2/3, aucune statistique d'utilité ;
  - P4 et P5 **hypothèses**.
- **Cas** :
  - positifs : `places_pleines_petit_territoire`, `route_dangereuse_flotte_disponible` ;
  - négatifs : `flotte_sans_objet`, `autre_eau` ;
  - abstentions : `profil_sans_escorte`, `danger_inconnu`, `phase_apparition`.
- **Critère principal** : nombre de transports « arrivés » moins nombre de « coulés », à état égal, avec un IC excluant 0 pré-enregistré (suivi naval).
- **Vetos** :
  - budget d'or ;
  - places libérées utiles.
- **Fixtures** :
  - F1 `reachable` : états authentiques à chercher avec `naval_inventory.py`, sur des graines 79 M ;
  - F2 `controlled` : `naval_escorte_v1` (overrides, `test_only`, contrôle d'outil seulement) ;
  - F3 `identity` : `test_escort.py ident` + ombre ;
  - F4 `unit`.

### 4.4 Ce qui est mesurable avec les outils existants (FAIT : outils présents dans le dépôt)

| Mesure | Outil | Fiche |
|---|---|---|
| Survie / chute évitée par relais à état égal | `ofsi/rl2/diag_deaths.py` (`relay:K1:K2:A|B`), `diag_recup_summary.py` | réserve |
| Part de décisions sous attaque | `diag_composantes_summary.py` | réserve, économie |
| Conquête non vide, enclave, masque BOAT, places | `diag_recup.py` | réserve, naval |
| Or par source et par décision, maxTroops, niveaux, partenaires | `diag_revenus.py`, `diag_revenus_summary.py` | économie |
| Acceptation des ordres | `action_ledger.py` (critère faible pour les déplacements de navires) | toutes |
| Issue des transports | suivi naval (`OFSI_NAVAL_TRACK`), `ofal/naval_track_identity.py`, `test_escort.py naval` | naval |
| États contrôlés atteignables | `neural_lab/forge.py` (`menace_reserve_v1`) ; `forge_naval.py` (overrides, test seulement) | réserve, naval |
| Couverture émise / code / prévue | `academy/coverage.py` | toutes |

Ce qui **n'existe pas** et que les fiches demandent :
- le mode **ombre** (proposer sans transmettre, empreinte identique à v5 seul) ;
- la famille Forge `eco_upgrade` ;
- un inventaire d'états authentiques avec un navire adverse visible près d'un transport.

## 5. Autocritique : où l'Académie peut dégrader, quoi falsifier d'abord, et ce qui n'est PAS justifié

### 5.1 Où elle peut dégrader (FAITS d'abord)

- **Chaque composition de règles écrites à la main a nui ou n'a rien apporté** :
  - v3 complet : 12 morts contre 1 ;
  - v4 : aucun profil ne bat v2, « all » 14 → 6, avec une interaction négative ;
  - variantes de paramètres de v2 : aucune n'améliore.

  STR-030 (laboratoire de spécialistes) reste différé pour cette raison. Une fiche bien écrite ne rend pas sa règle utile : la validation ne borne que ce que la fiche **affirme**.
- **Le seul gain prouvé (v5) n'est pas décomposé** (`JOURNAL.md:689`). Aucune composante isolée ne le reproduit (`DIAGNOSTIC_COMPOSANTES.md:68`). Découper v5 en compétences pourrait casser une interaction qu'on ne comprend pas.
- **Sensibilité au bruit** : une seule attaque supprimée fait basculer une partie (id 12, `DIAGNOSTIC_COMPOSANTES.md:70`). À n = 21, des écarts de 2 à 3 parties ne se distinguent pas du hasard.
- **Les labels oracle peuvent fuir** : un champ invisible (`incoming.from`) utilisé pour labelliser apprend au réseau une fonction qu'il ne peut pas calculer. R4 l'interdit hors `offline_oracle`, mais seulement pour les champs **catalogués**.
- **Malédiction du vainqueur** : régler les paramètres des fiches (marges, seuils) sur les graines 72-74 M déjà consommées gonflerait l'effet. Les fiches réservent ces graines au diagnostic.
- **L'abstention peut devenir un trou** : une compétence qui s'abstient souvent rend la main à v5, et l'effet mesuré sera nul. C'est un résultat valide, pas un échec à corriger en forçant des propositions.

### 5.2 À falsifier d'abord, dans cet ordre (coût CPU croissant)

1. **Ordres nuls de v5 (gratuit, lecture de traces existantes)** : compter dans sel74 les ATTACK_NEUTRAL sans terre neutre adjacente, avec le prédicat de `diag_recup.py`. Si c'est rare hors des parties à 1 tuile, X1 ne vaut pas une compétence.
2. **Identité du mode ombre** (1 partie, graine 79 M) : v5 + propositions non transmises doit être identique au bit à v5 seul. Sinon, tout le reste est invalide.
3. **Réserve, relais K_A avec une seule modification** (abandon des ordres nuls + option de sortie ≤ 100 tuiles) contre v5 seul, sur les états de F1 rejoués avec des graines de décodage 79 M. Critère et marge pré-enregistrés. Résultat attendu possible : nul.
4. **Économie** : même état bifurqué, UPGRADE de ville contre BUILD_City contre abstention, sur 100 décisions. E2/E3 prédisent un max de troupes **identique** à coût égal. Un écart montrerait une erreur de lecture du moteur, ce qui vaut avant toute compétence.
5. **Naval** : seulement quand F1 existe (états authentiques avec danger visible). Avant cela, aucune expérience d'utilité de l'escorte.

### 5.3 Coût et gain

- **Coût déjà payé** : environ 1 500 lignes (code + tests + fiches), 0 partie jouée.
- **Coût d'une falsification** :
  - étape 1 : quelques secondes ;
  - étape 2 : 1 partie ;
  - étapes 3 et 4 : de l'ordre de 21 à 42 rejeux courts chacune, sur des cœurs déjà saturés par it2/it2b. Elles sont à placer après ce pipeline.
- **Gain possible** : des labels **corrects** dans des états où le label v5 est faux (ordre nul, option manquante), plus un vocabulaire de vérification réutilisable (citations vérifiées, abstention, provenance).
- **Gain non démontré** : une meilleure politique.

### 5.4 Ce qui n'est PAS justifié aujourd'hui

- Un professeur actif, ou la production de labels Academy pour l'entraînement : le verrou `ACTIVE_ALLOWED = False` est vérifié par un test.
- Des labels d'escorte ou de navires de guerre : il n'existe aucun état authentique, et la seule preuve vient d'un scénario avec overrides.
- Un « généraliste » ou arbitre entre compétences, ou des quotas de fréquence par type pour « couvrir les 32 types ». La couverture n'est pas un objectif. TARGET_PLAYER, ALLY_REJECT, EMBARGO_ON et EMOJI n'ont **aucune** fiche, car leur seul usage mesuré est nuisible ou cosmétique.
- Compter un hybride v5 + compétence comme une victoire neuronale. Il est de lignée `teacher` et exclu de Zero.
- Réutiliser les graines 72-77 M ou ≥ 80 M pour régler les fiches.
- Conclure que l'écart d'UPGRADE (1 116 contre 220) est une cause de défaite. Le lien avec le revenu est une hypothèse (STR-083 §C), non une conclusion mesurée sur sel74 corrigé.

## 6. Code, tests, reproduction

| Fichier | Rôle |
|---|---|
| `ofsi/rl2/academy/skillspec.py` | Dataclass `SkillSpec`, `validate` (R1-R8), `verify_sources` (citations), `engine_root` |
| `ofsi/rl2/academy/visibility.py` | Catalogue champ → profils v2/v3/v4 où le réseau le voit (avec source) |
| `ofsi/rl2/academy/proposal.py` | `Option`, `ProposalSet`, protocole `SkillTeacher`, `check`, `mask_digest` |
| `ofsi/rl2/academy/provenance.py` | `record`, `check_record`, `lineage_parents`, `lineage_class`, blocs de graines réservés |
| `ofsi/rl2/academy/registry.py` | `Registry` (doublons, verrou R9, `cross_check` générateur → évaluateur), `load_dir` |
| `ofsi/rl2/academy/coverage.py` | `compare` (32 types), `static_types` (lecture du code des professeurs), `consistency`, `union_never`, `from_ofal`, CLI |
| `ofsi/rl2/academy/specs/*.json` | 3 générateurs + 3 évaluateurs |
| `ofsi/rl2/academy/test_*.py` | 74 tests : témoins et défauts injectés |

Reproduction (sans moteur exécuté, moins d'une seconde) :

```
nice -n 19 python3 -m pytest -q ofsi/rl2/academy/          # 74 passed
nice -n 19 python3 -m ofsi.rl2.academy.coverage            # couverture émise / code / prévue (JSON)
```

Témoins couverts par les tests :
- les 6 fiches sont valides ;
- toutes leurs citations existent dans le moteur épinglé ;
- v5 émet 11 types et e08 corrigé 18 ; 12 types ne sont émis par personne ;
- en lecture statique : v2 = v5 = v6, v3 22, v4 26 ; 3 types absents de tout code ;
- la lignée Academy vaut `teacher` ;
- une graine 79 M est acceptée.

Défauts injectés couverts :
- une violation par règle R1-R9 ;
- citations : mauvaise ligne, plage hors du fichier, fichier ou paquet faux, moteur absent (non vérifié, jamais « bon »), citation de dépôt inventée ;
- couverture : type inconnu, compte négatif, flottant ou booléen, univers de 31 types, type émis absent du code ;
- proposition : pointeur ou type illégal, pointeur sur un type NO_PTR, doublon, préfixe plein, paramètre interdit, abstention sans motif ou avec un motif inconnu ;
- provenance : graines 74, 75, 77, 80, 81 et 82 M refusées, drapeaux, lignée, champ manquant.

## 7. Faits et hypothèses

| Énoncé | Statut |
|---|---|
| Couverture émise et lue dans le code (§1.2) | FAIT |
| Règles et seuils des professeurs (§1.3) | FAIT (lecture) |
| Effets des conflits entre modules sur la partie (§1.5) | INFÉRÉ, sauf ceux mesurés : v3 sans break ni target, profils v4 |
| Préconditions exactes des fiches | FAIT (citations vérifiées par test) |
| Une compétence de réserve, d'économie ou d'escorte améliore v5 | **HYPOTHÈSE, non testée** |
| P4 réserve (dissuasion des nations), P4/P5 économie, P4/P5 naval | HYPOTHÈSES |
| L'écart d'UPGRADE est causal | Contredit par `DIAGNOSTIC_REVENUS` (cause en amont : revenu) |
