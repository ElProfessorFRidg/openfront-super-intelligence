# Protocole pré-enregistré « OpenFront Zero » (STR-081)

**Statut : PROTOCOLE PRÉ-ENREGISTRÉ, aucune expérience lancée.** Rédigé le 2026-12-03, avant tout entraînement Zero au-delà d'un test de fumée de 256 décisions (§11). **Aucun résultat de force n'est revendiqué ici** ; le seul résultat rapporté est technique (la voie s'exécute, les contrôles s'appliquent).

- Le SHA-256 de ce fichier doit être cité dans `docs/JOURNAL.md` avant la première décision d'entraînement d'un bras Z ou T (un fichier ne peut pas contenir sa propre empreinte).
- Cadre général : `docs/PROTOCOLE_COMPARAISON.md` (STR-062/070) ; cadre statistique repris de `docs/PREREGISTRATION_IT2.md` (STR-078) avec les écarts justifiés au §8 ; graines indépendantes par partie et par bloc (STR-079, `OFSI_DECODE_SEED=hash`) ; décodage corrigé (`OFSI_MASKSTOP=1`).
- Code livré avec ce protocole : `ofsi/rl2/lineage.py` (lignée et contamination), `ofsi/rl2/ppo2.py` (options `--lineage`, `--run-root`, compteurs d'intégrité), `ofsi/rl2/cputime.py`, `ofsi/rl2/test_zero_provenance.py` (15 tests), `perf/run_zero_smoke.sh` + `perf/zero_smoke_summary.py`, artefacts `reports/zero_smoke/`.

Légende : **[F]** fait vérifié (fichier, code ou commande cités) ; **[M]** mesuré dans ce travail ; **[C]** calcul reproductible ; **[E]** estimation (extrapolation de mesures citées) ; **[H]** hypothèse ou choix de conception.

---

## 1. Question et définition stricte

**Question** (STR-081) : le professeur (v5, démonstrations, DAgger, Teacher Academy) est-il nécessaire pour atteindre un niveau donné, à budget de décisions moteur égal ? Ce protocole transforme « le professeur est nécessaire » en hypothèse testable ; il ne présuppose ni qu'il l'est, ni qu'il ne l'est pas.

**Faits de départ** [F] : agent aléatoire légal 0/48 victoires, 47 morts (JOURNAL l. 151, ancienne baseline avec défaut d'apparition) ; premier PPO aléatoire sans victoire à 120 000 décisions (JOURNAL l. 208) ; `arm_A_random` interrompu à 19 456/120 000 décisions ; auto-jeu `sp_a` contre `arm_C_medium` gelé p = 0,91 (initialisation professorale) ; PPO depuis BC (`long_ppo_d3`) 8/30 contre 19/30 pour v5. Tous ces essais sont **antérieurs** aux correctifs d'observation d'apparition (`OFSI_SPAWNFEAT=share`), de décodage (`OFSI_MASKSTOP`) et de graine de décodage : **ils ne prouvent ni supériorité ni impossibilité** de l'apprentissage sans professeur, et aucun n'est réutilisé comme résultat.

**OpenFront Zero strict** (lignée `zero`) — toutes les conditions, vérifiées automatiquement quand c'est possible (§3) :
1. Poids initiaux **aléatoires** (PolicyV2 construit après `torch.manual_seed(graine)`), empreinte des poids initiaux enregistrée et **régénérable**.
2. **Aucun** poids, label, action cible, critique distillée, replay, encodeur ou jeu de données issu de v1–v6, des démonstrations, du DAgger, de la BC, de la Teacher Academy (STR-080), du planificateur sur professeur, ni d'un checkpoint qui en descend (transitivement).
3. Pas de repli stratégique expert pendant le jeu (pas de `teacher*`, pas de `switch:`, pas de planificateur sur professeur).
4. Adversaires d'entraînement : bots et nations du moteur officiel, et/ou politiques de la **même lignée Zero**. v5 n'apparaît que comme **adversaire / référence de benchmark** à l'évaluation. Si v5 (ou un descendant professoral) devient adversaire d'**entraînement**, la lignée devient `zero_tadv` (« sans imitation, avec adversaire professeur ») : variante distincte, jamais comptée comme Zero strict.
5. Restent autorisés (et déclarés communs à tous les bras) : moteur officiel non modifié, masques de légalité, observation permise (profil v3), récompense de victoire, façonnage potentiel fondé sur la condition de victoire du moteur, curriculum de configurations (`realistic.py`). « Sans professeur » ne veut pas dire « sans règles ni objectif ».

**Connaissance humaine résiduelle dans l'interface, commune à tous les bras (déclarée, non comptée comme contamination)** [F, lu dans le code] :
- grille de fractions `OFSI_FRACS=fine` : 24 niveaux géométriques 0,05 %–95 %, **dimensionnée à partir de statistiques du professeur v5** (`space.py`, commentaire de `FRAC_PROFILE`) — c'est une contamination « douce » de l'espace d'actions ; l'ablation `Z0-fracs-v1` (grille historique 5 niveaux) est prévue comme contrôle exploratoire (§2) ;
- génération et troncature des candidats par l'adaptateur (`adapter/cands.mts` : candidats `boat` triés par taille de masse terrestre, 24 maximum ; 64 candidats d'apparition ; joueurs listés « par pertinence stratégique » dans l'observation v3) ; `M_SUB = 3` sous-actions par décision ;
- audit à faire avant le palier 1 (STR-081A) : rappel des candidats (une action utile est-elle hors banque ?), STOP, apparition, budget de troupes résiduel, action conditionnelle, visibilité. Ces éléments ne sont pas détectables par le contrôle de lignée ; ils sont identiques pour Z et T et ne biaisent donc pas la comparaison Z vs T, mais ils bornent la portée du mot « Zero ».

## 2. Bras

Recette commune (Z0, Z1, T1) **figée** [H, choisie avant résultat] : `ppo2.py --real --proc-env --envs 4 --T 64 --epochs 3 --mb 192 --lr 2.5e-4 --ent 0.01 --clip 0.2 --gamma 0.997 --lam 0.95 --max-steps 2500 --shape-gamma-match --value-warmup 8 --ckpt-every 10 --bc-coef 0 --kl-ref 0`, architecture = celle de T0 (`d=128, layers=4, heads=4, ff=512`, profil v3 64 joueurs + agrégat, 24 fractions, `spawnfeat=share` ; lue dans `runs/_snap/spawn_it1_e08.pt` [F]), `OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1`, récompense `OFSI_REWARD=linear` (défaut). L'échauffement de la critique (8 mises à jour) est appliqué aux deux familles par symétrie. Aucun réglage d'hyperparamètre par bras avant le palier 1 ; toute variante (ex. T1 à lr 3e-5) est un **bras supplémentaire déclaré**, jamais un remplacement.

| Bras | Définition | Lignée | Statut |
|---|---|---|---|
| **Z0** | PPO depuis init aléatoire, sans BC ni KL, adversaires bots/nations, curriculum `--real`, critique/optimiseur/RNG neufs | zero | **prioritaire** ; voie testée par le smoke (§11) |
| **Z0@init** | réseau Z0 **non entraîné** (mêmes graines ; `ppo2 --updates 0`, empreinte = celle de l'init) | zero | référence plancher (HZ2) ; coût d'évaluation seulement |
| **Z1** | Z0 + pré-entraînement auto-supervisé (`pretrain.py` têtes `WorldHead` : deltas à 1/5/20 décisions, masques légaux, ressources, terminaison, conditionné par l'action **exécutée**) sur expériences produites **exclusivement** par l'agent aléatoire et la lignée Zero | zero | après Z0 ; exige les manifestes de lignée dans la collecte et `pretrain.py` (§12) |
| **Z2** | Z0/Z1 + curriculum d'objectifs atteignables + hindsight. HER **uniquement** dans un apprenant off-policy/conditionné par but compatible, ou comme **objectif auxiliaire séparé** (tête « P(réussite de g en H) » entraînée en supervisé sur copies relabellisées) ; **jamais** de gradient de politique PPO on-policy sur trajectoires relabellisées. Buts = propriétés observables stables vérifiées par le moteur (ex. tenir une zone d'une autre masse terrestre pendant H), pas des ordres émis ; objectif originel et vraie issue conservés ; un sous-but atteint n'est jamais une victoire | zero | addendum pré-enregistré exigé (définition des buts, apprenant, contrôles de survie passive/spam/collusion) |
| **Z3** | ligue Zero : ≥ 2 lignées Zero indépendantes, archive de checkpoints, échantillonnage d'adversaires par épisode (anciens, actuels, force proche, exploiteurs), FFA et duels séparés ; détection de cycles/oubli/collusion | zero | addendum exigé ; `VecSelfPlay2` fixe aujourd'hui l'adversaire à l'initialisation (§12) |
| **Z4** | modèle du monde appris sur expériences Zero (E0 de `PLAN_BRAS_ALTERNATIFS.md`) puis OFSO-0 sans candidats experts : candidats = échantillons de la politique Zero + STOP, étiquettes par fourches du moteur **hors ligne seulement** (pas de recherche sur snapshot en jeu : état complet et RNG = information cachée) | zero | conditionnel à E0 (battre la persistance et `WorldHead` à h = 20 sur cartes hors entraînement) ; addendum exigé |
| **T0** | BC/DAgger v5 gelé : `spawn_it1_e08` (MASKSTOP=1), remplacé par it2/it2b **seulement** si `PREREGISTRATION_IT2` rend un SUCCÈS ; choix consigné au JOURNAL avant le regard confirmatoire 1 | teacher | existant, coût d'évaluation seulement |
| **T1** | PPO depuis T0, recette commune, **sans** imitation auxiliaire ni KL | teacher | contrôle principal de l'effet de l'initialisation |
| **T1-anc** | PPO depuis T0 avec KL/BC (recette `real_v3_ppo_d3b`) | teacher | optionnel, descriptif |
| **T2** | Teacher Academy (STR-080) | teacher | **indisponible** à ce jour (inventaire non livré) |
| **Z0-fracs-v1** | Z0 avec `OFSI_FRACS=v1` (grille non dérivée de v5) | zero | optionnel, exploratoire (contamination douce de l'interface) |

v5 (`teacher5`) est évalué sur les mêmes blocs comme **référence descriptive** (D-v5), jamais comme source d'étiquettes ou d'adversaire d'entraînement d'un bras Z.

## 3. Lignée et contrôle automatique de contamination (`ofsi/rl2/lineage.py`)

**Manifestes** (schéma `ofsi-lineage-v1`) à côté de chaque artefact : `X.lineage.json` pour un fichier, `D/lineage.json` pour un jeu de données (un motif `D/shard_*.npz` désigne `D`). Champs : `kind`, `lineage` (`zero`/`zero_tadv`/`teacher`/`unknown`), `sha256` du contenu (fichier ; pour un dossier, SHA-256 de la liste triée (nom, SHA-256) des fichiers), `parents` (`ref`, `sha256`, `role` ∈ init, resume, kl_ref, bc_data, ssl_data, encoder, replay, generator, selfplay_opp, opponent), `init_fingerprint` (graine, architecture, SHA-256 des poids initiaux), code (`git HEAD`), arguments.

**Traçage transitif** (`trace`, `check_artifact`, `assert_zero`) — fail-closed :
| Défaut | Détection | Conséquence |
|---|---|---|
| ancêtre sans manifeste | `INCONNU` | lignée `unknown` → refus Zero |
| contenu modifié après manifeste / empreinte attendue par un descendant différente | `ALTERE` | refus |
| cycle de lignée | `CYCLE` (pas de boucle infinie) | refus |
| ancêtre de lignée `teacher`, racine `builtin:teacher*`/Teacher Academy | `PROFESSEUR` | lignée `teacher` |
| chemin d'artefact professoral connu (demos, dagger, agg, bc_, teacher, spawn_it*, arm_B/C/D, init_bc/ssl/both, sp_a, real_v3_ppo, academy) **même si son manifeste dit « zero »** | `PROFESSEUR` (liste de refus) | lignée `teacher` |
| racine `builtin:random_init` dont l'empreinte déclarée ne se régénère pas à la graine déclarée, ou absente | `INIT` | refus |
| checkpoint citant (champ `ref`) un parent absent du manifeste ; lignée embarquée ≠ manifeste ; checkpoint issu de `pretrain.py` (champ `pretrain`) sans données déclarées | `INCOHERENT` | refus |
| ancêtre professoral atteint **seulement** par une arête d'adversaire | `ADVERSAIRE` | lignée `zero_tadv` (non stricte) |

**Contrôle au lancement** (`check_ppo_args`, appelé par `ppo2.py --lineage zero|record` **avant** toute construction de modèle ou de moteur) : init/reprise, données BC, adversaire d'auto-jeu ; écarts protocolaires séparés des contaminations (KL > 0, BC > 0, `OFSI_MASKSTOP=0`, profil ≠ v3/fine/share). En mode `zero`, toute violation **refuse le démarrage** et écrit `lineage_refus.json`. Le run écrit `provenance.json` (rapport de lignée, empreinte d'init, espace de noms des graines moteur, MASKSTOP effectif, profil, drapeaux de performance, commit moteur, code) et un manifeste à chaque checkpoint (y compris copies datées ; manifestes orphelins supprimés). En reprise, les racines du run sont reprises du manifeste et la provenance de reprise est écrite à part.

**Avant chaque évaluation d'un bras Z** : `python -m ofsi.rl2.lineage <ckpt>` doit rendre `zero` (code 0) ; le rapport est archivé avec le JSON d'évaluation.

**Tests** (`ofsi/rl2/test_zero_provenance.py`, 15 PASS [M]) : un **témoin** (chaîne z0 → données générées par z0 → z1 (init z0 + SSL) → z2 (init z1, auto-jeu contre z1)) passe avec tous ses ancêtres transitifs ; **défauts injectés** détectés : jeu professoral à 2 niveaux sous l'artefact, manifeste menteur sur un chemin professoral, parent sans manifeste, données modifiées après coup, cycle, init aléatoire falsifiée ou sans empreinte, parent cité par le checkpoint mais absent du manifeste, checkpoint BC renommé avec manifeste « zero » forgé et empreinte cohérente avec une autre graine, adversaire professoral (→ `zero_tadv`, hérité par les descendants) ; contrôle des arguments ppo2 (témoin Z0 propre ; init BC, imitation, init sans manifeste refusées ; KL et MASKSTOP=0 = écarts) ; intégration : `ppo2 --lineage zero` contaminé s'arrête avant tout moteur ; compteur d'intégrité de collecte : témoin à 0, ordre parasite après SPAWN et pointeur hors masque détectés. Appliqué aux artefacts réels (lecture seule) [M] : `runs/_snap/spawn_it1_e08.pt` → `teacher` ; `runs/arm_A_random/ckpt_latest.pt` → `unknown` (aucun manifeste : refusé, sans être étiqueté professoral).

**Limites du contrôle** [H] : il ne voit que ce qui passe par des fichiers ; un manifeste forgé de façon cohérente sur un artefact d'un nom neutre et sans champ révélateur passerait (l'empreinte d'init prouve seulement qu'elle correspond à la graine déclarée, pas que l'entraînement est parti de ces poids — `ppo2` la calcule sur les poids réellement construits) ; la connaissance experte codée dans l'interface (§1) et dans le code (ex. heuristique ajoutée au décodeur) n'est pas détectée → revue de code de toute modification de `space.py`, `model.py`, `env2.py`, `adapter/` pendant la campagne (diff consigné à chaque palier).

## 4. Budgets, paliers et faisabilité sur 4 cœurs

**Budget** = décisions d'environnement de l'apprenant (`env_steps` de `ppo2`, décisions d'apparition comprises), **mêmes paliers pour tous les bras PPO : 120 000, 500 000, 1 000 000** (extension conditionnelle, non promise). Chaque palier est une reprise (`--resume --max-decisions N`) du même run ; la reprise réinitialise l'espace de graines moteur (`s<graine>u<update>-`) et le générateur de configurations (comportement documenté de `ppo2`), identiquement pour tous les bras. Comparaisons à **budget RL égal** (effet de l'initialisation) ; coût **total** (collecte de démonstrations, DAgger, BC, SSL, recherche, évaluations) rapporté à part en CPU-heures pour la question « coût ».

**Débit** — mesures existantes et nouvelles :
- [F] PPO `real_v3_ppo_d3b` (4 moteurs en processus, `--real`, horizon 2500) : 2,9 décisions/s, 83,5 % du temps en collecte (STR-067, cité par `PLAN_BRAS_ALTERNATIFS.md`).
- [M, audit] évaluation e08 sur sel74 : 14,8 décisions/s pour la machine (4 travailleurs, inférence seule, Medium 20/100 bots) — **borne haute** (pas d'apprentissage, cartes moyennes).
- [M, ce travail] smoke Z0 (1 moteur, machine déjà saturée par d'autres travaux, charge ≈ 6,5 sur 4 cœurs) : 256 décisions en 62,2 s de mur (4,1 déc/s), 63,5 CPU-s pour l'arbre de processus (≈ 0,25 CPU-s/décision, apprentissage compris avec epochs 2, mb 64). Non représentatif : début de partie, une mort précoce, petites populations.

**Temps mural par graine d'entraînement** (machine entière dédiée, `--envs 4`) [E] :

| palier | à 2,9 déc/s (PPO mesuré) | à 14,8 déc/s (borne haute) |
|---|---|---|
| 120 k | 11,5 h | 2,3 h |
| 500 k | 47,9 h | 9,4 h |
| 1 M | 95,8 h | 18,8 h |

Programme Z0 + T1 × 3 graines (6 runs, séquentiels : chaque run occupe les 4 cœurs) [E] : **120 k ≈ 69 h** (13,5 h au mieux) ; **500 k ≈ 287 h ≈ 12 jours** (56 h) ; **1 M ≈ 575 h ≈ 24 jours** (113 h). Z1 ajoute 3 runs (+50 %) plus collecte et SSL. Évaluations [E, d'après 5 582–6 546 s par 108 parties, audit] : ≈ 1,6–1,8 h par agent et par bloc de 108 parties ; criblage au palier 1 ≈ 5 agents (Z0, T1, T0, Z0@init, v5) ≈ 8–9 h ; confirmation ≤ 3 regards × 4–5 agents ≈ 20–27 h. **La machine est aujourd'hui partagée (pipeline it2/it2b) : diviser le débit par ≈ 2** [H].

**Ce qui est faisable honnêtement sur cette machine** [E/H] : le **palier 120 k pour Z0 et T1 (3 graines)** en 3 à 6 jours de machine partagée, plus ≈ 1 jour d'évaluation ; le palier 500 k seulement si le criblage 120 k le justifie (§9) et idéalement réparti sur plusieurs machines (coordinateur STR-077 une fois validé) ; le palier 1 M pour 2–3 bras × 3 graines **n'est pas réaliste sur 4 cœurs seuls** (3–5 semaines). Un GPU change peu : le réseau ≈ 3 % du coût d'une décision (audit). Z2–Z4 ne sont pas budgétés sur cette machine. **Mesurer le débit réel de la recette commune sur les 10 000 premières décisions du pilote Z0** et mettre à jour ce tableau (sans toucher aux hypothèses ni aux règles).

## 5. Graines (plan fixe)

| Usage | Graines | Statut |
|---|---|---|
| Développement / smoke | entraînement 79 000 001–79 999 999 (graines moteur `s79…`), évaluation `bg79000001`–`bg79999999` | jetables, **jamais** utilisées pour une décision ; consommées par ce travail : entraînement 79 000 001, 79 000 002 (test d'identité), évaluation bg79000101 |
| Entraînement Z0/Z1/T1 | `--seed` 80 100 001, 80 100 002, 80 100 003 (indice i ↔ graine i dans tous les bras : nombres aléatoires communs pour la séquence de configurations) ; graines moteur `s8010000iu<update>-p<k>-…` (chaînes, espace disjoint des `bg…`) | réservées à ce protocole |
| Criblage (paliers 120 k / 500 k) | bloc `--seed0 80000000` (bg80000001–108) | descriptif + futilité, aucun succès |
| Confirmation (palier final) | blocs `--seed0 81000000`, `81001000`, `81002000` (regards 108 / 216 / 324 paires) | confirmatoire, aucun 4ᵉ bloc |
| Interdites | 72–74 M (consommées), **75–77 M (it2/it2b)**, **≥ 82 000 001** et cartes **GiantWorldMap, Australia, MiddleEast** (confirmation finale unique du projet) | ne jamais toucher |

Avant chaque bloc : vérifier qu'il est vierge (`grep -rhoE '"_seed": "bg8[01][0-9]{6}"' benchmarks | sort -u` dans le dépôt principal) et consigner la commande au JOURNAL. Vérifié à la rédaction [F] : aucune graine `bg78…`–`bg81…` dans `benchmarks/` ni `reports/` du dépôt principal.

## 6. Évaluation

- Suite identique à `PREREGISTRATION_IT2` (comparabilité) : Europe, NorthAmerica, Asia × {20, 100} bots × Medium × 18 = **108 specs par bloc**, `overtime`, horizon **2500** décisions, `eval_big.py`, décodage **échantillonné** avec apparition gloutonne (`spawngreedy:`) **pour tous les agents neuronaux** (même règle de décodage pour Z et T), `OFSI_DECODE_SEED=hash`, `OFSI_MASKSTOP=1`, `git_dirty = false`, même moteur/adaptateur. Asia n'est jamais échantillonnée à l'entraînement (`realistic.HOLDOUT_MAPS`) ; Europe et NorthAmerica le sont (graines disjointes).
- **Entrelacement des graines d'entraînement** [H, écart justifié §8] : un bras = 3 checkpoints (graines 1–3) ; la spec d'identifiant `_id` est jouée par le checkpoint de la graine `((_id − 1) mod 3) + 1` (6 specs par graine dans chaque groupe carte × bots). Les 108 paires d'un bloc restent **indépendantes** (specs distinctes) et appariées (même spec, même indice de graine dans les deux bras), au coût d'un seul agent par bloc.
- Résultats toujours rapportés **par carte, nombre de bots, graine d'entraînement et bloc**. Non représentatif du jeu public (`public_ffa` 400 bots, Hard/Impossible) : aucune conclusion ne s'y transpose ; une évaluation descriptive World × 100 bots du palier final est optionnelle.

## 7. Métriques

| Rôle | Métrique | Définition |
|---|---|---|
| **Principale** | victoire | `win` avant l'horizon 2500 (censure = non-victoire) — seule base d'un SUCCÈS |
| **Garde-fou** | survie | `survit` à la fin ; veto uniquement (§8) |
| Secondaire | territoire durable | `part_territoire` × min(`tuiles_hist` sur les 20 derniers relevés, soit 500 décisions) / `tuiles_finales` ; 0 si mort ; 1 si victoire (descriptif, bootstrap par partie) |
| Secondaire | durée de survie | tick/décision de mort, censuré à l'horizon (descriptif) |
| Coût | CPU-heures, heures de mur | `cpu_s_tree` (processus + moteurs vivants, `cputime.py`) et `wall_s` par mise à jour ; coût total par bras (collecte, BC, SSL, évaluations) |
| Rendement | gain par heure | (taux de victoire au palier − taux de Z0@init) / CPU-h cumulées ; idem pour territoire durable ; descriptif |
| Diagnostics | apprentissage | entropie, `approx_kl`, `clipfrac`, ratio moyen, variance expliquée de la critique (`value_ev`), `invalid_exec_frac`, histogramme des types, progression/retour d'entraînement, actions acceptées/efficaces (ledger, proxy connu comme surestimé) |
| Intégrité | collecte | sous-actions hors masque (type, pointeur), ordres après SPAWN à l'apparition, logp/valeurs/avantages/récompenses non finis : **doivent rester à 0** |

## 8. Cadre statistique

**Repris tel quel de `PREREGISTRATION_IT2`** : critère principal victoire ; McNemar exact séquentiel pour la supériorité ; score de Tango calibré (facteurs 0,94/0,84/0,955/0,925) pour la non-infériorité avec **δ = 13 points** (même règle : plus petite marge à 80 % de puissance à α/4, d = 0,42, futilité incluse — les paramètres de plan étant identiques, la marge calculée est identique [C]) ; **Holm séquentiel** (graphe de Maurer-Bretz) sur la famille, α familial unilatéral **0,025** ; dépense **O'Brien-Fleming** aux regards 108/216/324 ; futilité non contraignante au regard 2 ; garde-fou survie (régression significative ⇒ NÉGATIF ; perte ponctuelle > 10 pts ⇒ NON CONCLUANT) ; règles de crash/censure/parties manquantes et refus du §10 de PREREGISTRATION_IT2 ; interdiction de toute extension post hoc ; NON CONCLUANT ≠ égalité ; une NI établie = « pas plus de 13 points sous », pas une parité.

**Famille confirmatoire F_Z** (palier final atteint par les deux bras de l'hypothèse) :

| Id | Comparaison | Type | Question |
|---|---|---|---|
| HZ1 | Z0 vs T1 | NI (δ = 13) | à budget RL égal, partir de zéro est-il au plus 13 pts sous partir de la BC ? |
| HZ2 | Z0 vs Z0@init | SUP | la voie Zero apprend-elle à gagner ? |
| HZ3 | Z1 vs Z0 | SUP | le pré-entraînement auto-supervisé Zero aide-t-il ? (retirée si Z1 n'atteint pas le palier final avant le gel) |
| HZ4 | Z0 vs T0 | NI (δ = 13) | Zero rejoint-il la BC/DAgger v5 (coût total rapporté) ? |
| D-* | T1 vs T0, Z0 vs v5, Z2–Z4 vs Z0, par carte, par graine | descriptif | hors famille, aucun succès |

**Écarts à PREREGISTRATION_IT2 et justification** :
1. *Bras à 3 checkpoints entrelacés* (§6) : l'unité scientifique est « une méthode sur 3 graines d'entraînement » ; l'entrelacement garde 108 paires indépendantes par bloc, donc les tests et bornes d'IT2 s'appliquent sans changement. L'inférence est **conditionnelle à ces 3 graines** (3 graines ne permettent pas d'estimer la variance entre graines). Règle de robustesse ajoutée : un SUCCÈS exige en plus que, au regard du rejet, l'estimation ponctuelle par graine (≈ 36·j paires) soit du bon côté (> −δ pour NI, > 0 pour SUP) pour **au moins 2 graines sur 3** et qu'**aucune** graine ne montre de régression significative (McNemar exact bilatéral 0,05 sur ses paires) ; sinon NON CONCLUANT (hétérogénéité entre graines). Cette règle ne peut que restreindre les succès.
2. *Étage de criblage* (bloc 80 M, paliers 120 k et 500 k) : descriptif et futilité seulement, aucun succès ; il ne dépense pas d'α. Le choix des hypothèses retenues (ex. HZ3 retirée) se fait sur des données **indépendantes** des blocs confirmatoires (graines disjointes), ce qui ne gonfle pas le risque conditionnel de chaque test retenu ; la famille est **figée** dans un manifeste de gel (SHA cité au JOURNAL) avant le regard confirmatoire 1.
3. *Un seul test confirmatoire par hypothèse* : au palier final atteint (1 M nominal ; 500 k si l'arrêt du §9 l'impose aux deux bras), jamais à chaque palier → pas de multiplicité entre paliers.
4. *Blocs 81 M* au lieu de 75–77 M (réservés à it2/it2b).
- [C] Puissance de HZ2 (taux de victoire de Z0@init ≈ 0, discordance ≈ taux de victoire de Z0, niveau α/4 unilatéral, taille fixe, `power.py`) : Z0 à 10 % → 0,86 à 108 paires ; Z0 à 5 % → 0,17 à 108, 0,85 à 216, 0,99 à 324. Puissances NI/SUP de HZ1/HZ3/HZ4 : celles du §7–9 de PREREGISTRATION_IT2 si la discordance est ≈ 0,42 ; à recalculer et consigner au gel avec la discordance observée au criblage (pour information ; les seuils ne changent pas).
- **Implémentation à faire avant le premier regard** (§12) : `ofsi/rl2/zero_rules.py` (PREREG_ZERO figé + empreinte, réutilise `power`/`decision_rules` sans modifier `PREREG` d'IT2), fixtures synthétiques (entrelacement, règle de robustesse, retrait d'hypothèse, refus hors plan).

## 9. Règles d'arrêt (entraînement)

1. **Technique, immédiat** : divergence (NaN : `ppo2` s'arrête sans écrire de checkpoint), compteur d'intégrité ≠ 0, contamination ou lignée ≠ `zero` (bras Z), moteur modifié, drapeau ≠ protocole → run **invalide** ; corriger, relancer à zéro avec la même graine, conserver et documenter le run invalide. Ne compte jamais comme échec de méthode.
2. **Pathologie d'apprentissage** (diagnostic, pas un verdict) : entropie < 1 nat avant 10 % du budget, `value_ev` ≤ 0 en médiane sur les 25 derniers % d'un palier, `invalid_exec_frac` > 2 × celle de T1 → arrêt pour diagnostic ; même traitement qu'en 1 si un défaut est trouvé, sinon reprise.
3. **Futilité non contraignante au palier 500 k** (criblage, bloc 80 M) : Z0 à 0 victoire **et** aucune amélioration significative (α = 0,05 unilatéral, non corrigé, descriptif) de la survie (McNemar apparié 500 k vs 120 k, mêmes specs) ni du territoire durable (bootstrap apparié) **et** diagnostics sains sur les 3 graines → Z0 peut s'arrêter à 500 k avec le verdict « ÉCHEC à 500 k de cette recette » (§10). Les autres bras continuent selon leur propre règle.
4. **Pas d'arrêt pour succès précoce** à l'entraînement ; T1 continue même s'il régresse sous T0 (c'est un contrôle).
5. **Interruption** (panne, redémarrage) : reprise `--resume` documentée ; un run arrêté avant un palier n'est jamais interprété (cas `arm_A_random`).

## 10. Interprétation : ce qui est « échec de la méthode » et ce qui est « budget insuffisant »

| Verdict | Conditions (toutes requises) | Portée |
|---|---|---|
| **DÉFAUT D'INGÉNIERIE** | §9.1 ou pathologie §9.2 expliquée par un défaut | run invalide ; aucune conclusion sur la méthode |
| **INTERROMPU** | palier non atteint | aucune conclusion |
| **BUDGET INSUFFISANT** | au dernier palier : critère principal non rejeté **et** (amélioration significative de la survie ou du territoire durable entre les deux derniers paliers **ou** pente de la progression d'entraînement sur les 25 derniers % positive, IC bootstrap par blocs de mises à jour excluant 0) **et** diagnostics sains | « non concluant ; extension dimensionnée par la puissance et le gain observé justifiable » — jamais un échec |
| **ÉCHEC DE LA MÉTHODE (dans cette configuration, à ce budget)** | palier final ou futilité §9.3 ; **3/3 graines** sans amélioration significative entre les deux derniers paliers (victoire, survie, territoire durable) ; pente non positive ; diagnostics **sains** (pas de défaut, critique informative, entropie non effondrée, intégrité 0) | « la recette Z0 telle que configurée plafonne à X sous N décisions » ; **ne prouve pas** que l'apprentissage sans professeur est impossible (autre exploration, curriculum, objectifs, ligue, modèle du monde restent ouverts : Z1–Z4) |
| **SUCCÈS / NÉGATIF / NON CONCLUANT** | règles du §8 sur la famille F_Z | portée : graines 81 M, cartes de développement ; GO éventuel pour une confirmation unique (nouveau pré-enregistrement, 82 M + cartes réservées), jamais une revendication de force générale |

Tout verdict mentionne : budget atteint, CPU-h, nombre de graines, carte/bots, et les diagnostics.

## 11. Test de fumée de la voie Z0 — exécuté [M]

Commande : `perf/run_zero_smoke.sh OUT` (≈ 80 s de mur au total sur machine chargée). Artefacts versionnés : `reports/zero_smoke/` (journal, `smoke_summary.json`, métriques, provenance, manifeste du checkpoint, contrôle de lignée, rapport de refus du témoin, évaluation et trace des 30 décisions). Checkpoints non versionnés (dossier temporaire ; SHA-256 du dernier : `reports/zero_smoke/z0_smoke_ckpt_latest.pt.sha256`). Code au moment du smoke : `e412d9b`, moteur `db8bf7c4…` non modifié (`engine_dirty = false`).

- **Entraînement** : `ppo2.py --lineage zero --init random --bc-coef 0 --kl-ref 0 --real --envs 1 --T 64 --updates 4 --epochs 2 --mb 64 --seed 79000001 --max-steps 2500 --shape-gamma-match` (un seul processus moteur). 256 décisions, 4 mises à jour, 2 décisions d'apparition, 654 sous-actions, 1 épisode terminé (défaite), 0 victoire. Débit 3,2–5,7 déc/s par mise à jour (collecte 8,4–17,1 s, apprentissage 2,9–3,8 s par mise à jour de 64 décisions) ; 4,1 déc/s de mur sur l'ensemble ; 63,5 CPU-s (arbre de processus) pour 62,2 s de mur.
- **Intégrité** : 0 sous-action hors masque (type et pointeur), **0 ordre après SPAWN** aux décisions d'apparition (MASKSTOP effectif = vrai), 0 logp/valeur/avantage/récompense non fini (logp minimal −25,1), pertes finies ; entropie 13,3–15,0 ; `approx_kl` −0,023…0,005 ; `clipfrac` 0,125 puis ≤ 0,016 ; variance expliquée de la critique −71,7 (1re mise à jour, critique aléatoire) puis 0,45 / −0,03 / 0,01 ; `invalid_exec_frac` 0,054 (ordres acceptés par le masque mais refusés à l'exécution : à suivre, ordre de grandeur non anormal pour une politique aléatoire, non comparé ici).
- **Provenance/lignée** : `provenance.json` (lignée `zero`, parents `builtin:random_init` + `builtin:official_bots`, empreinte d'init `f7bf8ce3f2b0…`, espace de graines moteur `s79000001u0-`, profil v3/fine/share, drapeaux perf) ; manifeste écrit à chaque checkpoint ; `python -m ofsi.rl2.lineage` sur le checkpoint → `zero`, 0 violation. **Témoin négatif** : même lancement avec `--init runs/bc_v5_dagger3/ckpt_latest.pt --bc-coef 0.5 --bc-data data/demos_v5/...` → **refusé** avant tout moteur (lignée `teacher`, 5 violations), aucun checkpoint écrit.
- **Évaluation courte** (`eval_big`, Europe 20 bots, 1 partie bg79000101, horizon 30) : profil enregistré `OFSI_MASKSTOP=1`, `OFSI_DECODE_SEED=hash` (graine de décodage attendue 3 531 740 497 = SHA-256 de `ofsi-decode-v1|bg79000101`), `git_dirty = false` ; décision d'apparition = `[SPAWN]` seul (tuile choisie = tuile acceptée par le moteur) ; 100 % des sous-actions tracées dans le masque ; 0 erreur ; survit à 30 décisions (sans signification).
- **Reproductibilité** : deux exécutions complètes → métriques et poids finaux **identiques bit à bit**, même empreinte d'init. **Comportement historique inchangé** : `ppo2` sans `--lineage`, ancienne version (`f33378c`) contre nouvelle, 2 mises à jour de 16 décisions (graine 79 000 002) → poids et métriques identiques. Reprise `--resume --lineage zero` vérifiée (lignée conservée, `provenance_resume_u4.json`).
- **Note DECODE_SEED** : ce drapeau ne concerne que l'évaluation. La collecte PPO tire dans **un** flux torch global (graine `--seed`) partagé par les N environnements : le défaut « même flux remis à zéro à chaque partie » corrigé par STR-074/079 ne s'y produit pas sous cette forme (fait lu dans `ppo2.py`). Les graines moteur d'entraînement sont uniques par run/graine/reprise/processus (STR-042).
- **Blocages rencontrés** : aucun bloquant. Notés : `vendor/`, `tools/`, `.venv` doivent être des liens vers le dépôt principal dans un worktree, et `TSX_TSCONFIG_PATH` doit pointer vers le chemin réel du moteur (le script le résout) ; `ppo2` écrivait toujours sous `runs/` (option `--run-root` ajoutée) ; `test_ppo_ref.py` existant écrit sous `runs/` et n'a pas été relancé ici (consigne : ne pas modifier `runs/`).

**Ce que le smoke ne montre pas** : aucune capacité, aucun apprentissage, aucun débit représentatif de la recette commune (4 moteurs, cartes grandes, parties longues).

## 12. À faire avant le palier 1 (bloquant) et avant les bras conditionnels

1. `zero_rules.py` + PREREG_ZERO figé (§8) + tests ; option additive `eval_big --only-ids` (ou équivalent) pour l'entrelacement, avec test d'identité des specs.
2. Vérifier `ppo2 --updates 0` (Z0@init) : poids = empreinte d'init, lignée `zero`.
3. Audit de l'interface (§1) : rappel des candidats, STOP, apparition, budget, visibilité ; consigner.
4. Z1 : manifestes de lignée dans la collecte (agent aléatoire/Zero → `D/lineage.json`, générateurs déclarés) et `pretrain.py --lineage` ; refus si un shard professoral est dans le motif.
5. Z3 : échantillonnage d'adversaire par épisode dans `VecSelfPlay2` ; archive avec lignée.
6. Mesure du débit réel de la recette commune (10 000 premières décisions du pilote Z0) → mise à jour du §4.
7. Addenda pré-enregistrés Z2, Z3, Z4 avant leur premier calcul.

## 13. Interdits

- Tout poids, donnée, étiquette, encodeur ou replay professoral dans un bras Z (y compris « juste pour initialiser la critique » ou un pré-entraînement SSL sur trajectoires v5, qui serait un contrôle séparé et étiqueté comme tel).
- Requalifier `zero_tadv` ou un hybride (transfert d'une tactique Zero vers le champion) en Zero strict ; les descendances hybrides sont étiquetées et ne contaminent pas la lignée pure.
- Réglage d'hyperparamètres par bras après avoir vu un résultat ; changer δ, α, les paliers, les blocs, la règle de robustesse ou la famille après le criblage sans rendre l'analyse EXPLORATOIRE.
- Déclarer l'échec de toute une famille de méthodes à partir d'un run interrompu, d'un petit budget ou d'une seule graine ; déclarer une supériorité sur un score d'entraînement, une carte, une graine ou un bloc.
- Toucher aux graines 75–77 M, ≥ 82 000 001, ou aux cartes GiantWorldMap/Australia/MiddleEast ; utiliser les parties d'évaluation pour entraîner ou sélectionner.
- Recherche sur snapshot moteur **en jeu** (information cachée) dans Z4.

## 14. Limites connues avant résultat

- Budget : le palier 1 M n'est pas atteignable sur 4 cœurs dans des délais raisonnables (§4) ; si le programme s'arrête à 120 k ou 500 k, les verdicts portent sur ce budget seulement.
- Trois graines d'entraînement : la variabilité entre graines n'est pas estimable proprement ; la règle de robustesse est une protection grossière.
- Une recette PPO unique : un échec de Z0 peut venir des hyperparamètres (choisis sans réglage pour ne pas favoriser un bras) ; T1 hérite d'une politique déjà forte et pourrait être dégradé par un lr de 2,5e-4 (d'où T1-anc descriptif).
- Suite d'évaluation non représentative du jeu public ; marge NI large (13 pts) ; discordance de planification issue d'une seule comparaison sel74.
- Contamination douce de l'interface (grille de fractions dérivée de v5, heuristiques de candidats) commune à tous les bras (§1).
- Le contrôle de lignée ne détecte ni une falsification cohérente des manifestes ni la connaissance experte ajoutée au code (§3).
