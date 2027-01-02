# Protocole pré-enregistré commun de comparaison d'agents (STR-062 / STR-070)

**Statut : protocole PROPOSÉ, outil implémenté et testé (`ofsi/rl2/power.py`, `ofsi/rl2/test_power.py`) ; AUCUNE expérience lancée avec ce protocole, aucun résultat de force rapporté ici.**
Les nombres de paires ci-dessous sont des **calculs de planification** (marqués CALCULÉ) sous des hypothèses de discordance et d'effet à justifier, pas des mesures.
S'applique à toute comparaison de force entre deux agents (PPO vs PPO optimisé, bras alternatifs de STR-068, OFSO, checkpoints, professeurs) sur le moteur officiel.

## 1. Principe

1. **Tout est figé AVANT la première partie** : agents (hashes), code et moteur, specs (cartes, bots, difficultés, graines, horizon), critère principal, effet minimal d'intérêt (MDE), α, puissance, plan d'extension et règle d'arrêt, traitement des censures et crashs. Le fichier de pré-enregistrement (§11) est committé et son SHA-256 cité dans `docs/JOURNAL.md` **avant** le lancement.
2. **Comparaison appariée** : chaque paire = la même spec (même `_seed`, carte, bots, difficulté, horizon) jouée par REF et par CAND (`eval_big.py` avec les mêmes arguments, puis `compare_big.py`).
3. **Critère principal binaire** : victoire officielle avant l'horizon (`win`). Test : McNemar exact bilatéral (`compare_big.mc`), H0 rejetée si p ≤ α. Les autres sorties (survie, territoire, rang) sont **secondaires/descriptives** sauf déclaration contraire dans le pré-enregistrement (et alors correction de Holm, §6).
4. **Un résultat non significatif est NON CONCLUANT, jamais une égalité.** L'égalité pratique ne se revendique que par un test de non-infériorité avec marge pré-enregistrée (§7).
5. Sélection et confirmation sont **séparées** : les graines de sélection ne sont pas un holdout ; la confirmation finale est **unique** et se fait sur cartes et graines vierges (§8).

## 2. Modèle statistique et outil

Pour n paires : b = « cand seul gagne », c = « ref seul gagne », D = b + c paires discordantes, discordance d = P(discordante), gain absolu g = p(cand seul) − p(ref seul) (fraction ; 0,10 = 10 points de taux de victoire).
`ofsi/rl2/power.py` calcule la puissance **exacte** : D ~ Bin(n, d), puis, sachant D, b ~ Bin(D, q) avec q = (d + g) / 2d ; somme exacte sur toutes les valeurs de D de P(D) × P(région de rejet du McNemar exact | D). L'approximation normale (Connor 1987) n'est affichée que pour comparaison. Vérifications (tests) : p-value identique à `compare_big.mc` pour tout b, c ≤ 60 ; seuils critiques identiques au calcul en entiers pour D ≤ 300 ; puissance identique à l'énumération multinomiale directe ; taux de faux positifs simulé ≤ α ; puissance empirique simulée ≈ puissance calculée.

```
python ofsi/rl2/power.py --discord 0.3 --gain 0.10 --alpha 0.05 --power 0.8      # taille d'échantillon exacte
python ofsi/rl2/power.py --discord 0.3 --gain 0.10,0.15 --n 30,60,120             # + puissance de n donnés
python ofsi/rl2/power.py --discord 0.3 --gain 0.10 --sequential obf --looks-n 30,120,300   # plan séquentiel
python ofsi/rl2/power.py --sequential obf --looks-n 30,120,300 --seq-obs 7:2,26:10        # ANALYSE aux regards atteints
python ofsi/rl2/power.py --wilson 12 30 ; --paired N11 N10 N01 N00 ; --holm 0.01,0.04 ; --mcnemar 14 6
python ofsi/rl2/compare_big.py REF.json CAND.json --mde 0.10                      # + puissance conditionnelle / « NON CONCLUANT »
```

**Non-monotonie** : la puissance exacte d'un test discret varie en dents de scie avec n. L'outil rapporte `n_premier` (premier n atteignant la cible) et `n_stable` (à partir duquel la cible est tenue pour tout n jusqu'à `n_max_verifie`). **Le pré-enregistrement utilise `n_stable`.**
**Sens** : par défaut `--side cand` = probabilité de rejeter H0 **et** de conclure en faveur de CAND (prudent) ; `--side two` = rejet quel que soit le sens.

### Tailles exactes (CALCULÉ, α = 0,05 bilatéral, puissance 80 %, `--side cand`)

| discordance d | gain +10 pts | +15 pts | +20 pts | puissance à n = 30 / 60 / 120 pour +15 pts |
|---|---|---|---|---|
| 0,20 | 168 (normale 155) | 72 (68) | 39 (37) | 0,27 / 0,71 / 0,97 |
| 0,30 | **249** (normale 234) | **112** (103) | 61 (57) | 0,21 / 0,50 / 0,83 |
| 0,40 | 329 (normale 312) | 147 (138) | 84 (77) | 0,17 / 0,37 / 0,71 |

Le JOURNAL (STR-062) cite « ≈ 235 paires » (d = 30 %, +10 pts) : c'est l'**approximation normale** (234) ; le calcul exact donne **249** paires (≈ 75 discordantes attendues), car le McNemar exact est conservateur. Pour +15 pts : ≈ 105 (normale 103) → **112** exact. Puissance d'un criblage à 30 paires, d = 0,30 : 0,09 pour +10 pts, 0,21 pour +15 pts, 0,40 pour +20 pts : **un criblage à 30 ne peut détecter que de très gros écarts**.
La discordance d n'est pas connue d'avance : prendre la valeur observée dans des comparaisons antérieures **comparables** (même carte/horizon/famille d'agents), sinon une valeur prudente (plus d est grand, plus il faut de paires à gain égal) ; la noter dans le pré-enregistrement.

## 3. Gel des hashes (identité de la mesure)

Avant le run, enregistrer dans le pré-enregistrement (et vérifier après coup dans les JSON produits) :
- **Agents** : SHA-256 de chaque checkpoint et de tous les fichiers cités par la spec d'agent (`eval_resume.make_manifest` : `agent_sha256`, `agent_files_sha256`) ; pour un professeur, la chaîne exacte de paramètres.
- **Code / moteur** : `code_identity()` d'`eval_big.py` (`git_head`, `git_dirty` = faux exigé, `engine_commit`, `adapter_sha256`) et `perf_provenance()` d'`eval_resume.py` (drapeaux effectifs `OFSI_FAST`/`OFSI_TICKS`/…, `executed_daemon_sha256`, `engine_dirty` = faux exigé). Les deux bras tournent avec la **même** voie d'exécution.
- **Profil** : `OFSI_OBS`, `OFSI_SPAWNFEAT`, `OFSI_FRACS` (refus de `compare_big` si profils différents, sauf comparaison voulue `--allow-profile-mismatch`, à déclarer).
- **Specs** : `specs_sha256` du manifeste ; liste des graines ; horizon ; mode de décodage (échantillonné par défaut, justifié).
- **Pré-enregistrement** : SHA-256 du fichier JSON (§11) cité dans le JOURNAL avant la première partie.
Toute différence d'identité signalée par `compare_big` (« identite differente ») doit être nulle, ou expliquée et pré-déclarée ; sinon la comparaison n'est pas confirmatoire.

## 4. Strates

Plan factoriel **équilibré** fixé à l'avance (`eval_big.specs` : cartes × bots × difficultés × parties) ; chaque strate reçoit le même nombre de paires à chaque palier (pour qu'une extension n'altère pas la composition).
- **Famille de carte** : continentale (World, Europe, NorthAmerica, Africa…), archipel/îles, grandes cartes ; jamais de cartes de confirmation (§8) avant la confirmation.
- **Population** : 20 et 100 bots ; 200–400 si représentatif et supporté (configuration publique `public_ffa`).
- **Difficulté** officielle : Easy / Medium / Hard / Impossible selon l'objectif.
- **Mode** : FFA et équipes évalués **séparément** (jamais poolés).
- **NorthAmerica** « stress » : suite séparée de la suite représentative (STR-062).

**Analyse principale** : McNemar exact **poolé** sur toutes les paires de la suite pré-enregistrée (estimand = gain moyen sur la distribution de strates pré-enregistrée ; valide exactement sous H0 « aucune différence dans aucune strate »). **Par strate** : b, c, Wilson par bras, Newcombe de la différence, **descriptifs** ; une affirmation par strate n'est confirmatoire que si elle est pré-déclarée dans la famille de Holm (§6). Une hétérogénéité visible (gain dans une strate, perte dans une autre) est rapportée, jamais masquée par le poolé ; regarder le pire groupe (STR-070).

## 5. Paliers d'extension et règle d'arrêt

Paliers (STR-062) : **criblage 30 → extension 60–120 → 150–300 paires**, mais regarder les données à 30 puis décider d'étendre gonfle l'erreur de type I si l'on teste ensuite les paires cumulées au seuil nominal. Deux schémas autorisés, choisis AVANT :

**Schéma A (défaut) — plan séquentiel de groupe sur les paires cumulées.**
- Regards prédéclarés en **nombre de paires** (ex. 30, 120, 300), fractions d'information t_j = n_j / N_max prédéclarées.
- Dépense d'α de Lan-DeMets, **type O'Brien-Fleming (`obf`, défaut)** : α(t) = 2 − 2 Φ(z_{1−α/2} / √t) ; quasi rien n'est dépensé aux premiers regards, presque tout le α reste pour le regard final (conseillé quand le premier regard est petit). **Type Pocock (`pocock`)** : α(t) = α ln(1 + (e − 1) t) ; arrêt précoce plus facile, borne finale plus sévère. Le choix est écrit dans le pré-enregistrement.
- Bornes **exactes** : sous H0, sachant les nombres cumulés de discordantes D_1 ≤ … ≤ D_K, les incréments de b sont Bin(ΔD, 1/2) ; `sequential_boundaries` calcule par programmation dynamique le plus grand k_j tel que la masse H0 de {min(b_j, c_j) ≤ k_j} (chemins non arrêtés) ≤ α(t_j) − α déjà dépensé. Le risque α global est donc ≤ α **exactement pour toute suite de D observés** (vérifié par calcul et par simulation H0 avec D aléatoires dans les tests). La borne du regard j ne dépend que de D_1..D_j : on l'obtient à l'analyse avec `--seq-obs` sans connaître les D futurs.
- **Règle d'arrêt** : arrêter au premier regard où min(b, c) ≤ k_j : en faveur de CAND si b > c (supériorité **sur graines de sélection** : sert à sélectionner, pas à confirmer), en faveur de REF si c > b (régression : arrêt du bras). Sinon, continuer jusqu'au regard suivant **prédéclaré** ; au dernier regard sans rejet : « NON CONCLUANT ».
- **Futilité non contraignante** permise selon une règle écrite d'avance (ex. b ≤ c à un regard intermédiaire) : arrêter pour futilité ne peut que réduire α (les bornes d'efficacité ne sont pas modifiées). L'arrêt pour futilité conclut « non concluant / pas de gain démontré », jamais « égalité ».
- **Ré-estimation de N_max** permise **une seule fois**, au premier regard, **uniquement** à partir de la discordance observée D/n (sans regarder le signe b − c), selon une règle écrite d'avance (ex. N_max = `n_stable` de `power.py` à la discordance observée, borné à [120, 300]) : sous H0 la répartition b/c est indépendante de D, donc les bornes conditionnelles restent exactes. Les t_j sont alors recalculés avec le nouveau N_max et consignés.
- Exemple CALCULÉ (plan prévisionnel, D remplacés par leur espérance, d = 0,30, `--looks-n 30,120,300`) : `obf` — aucun rejet possible au regard 30, rejet au regard 120 si min(b,c) ≤ 8 (sur ≈ 36 discordantes), au regard 300 si ≤ 35 (sur ≈ 90) ; puissance ≈ 0,89 pour +10 pts, ≈ 1,0 pour +15 pts ; α exact dépensé 0,045. `pocock` : puissance ≈ 0,85 pour +10 pts, effectif moyen sous H1 ≈ 242 (≈ 162 pour +15 pts). Ces chiffres dépendent de l'hypothèse d = 0,30.

**Schéma B — criblage exploratoire puis test fixe sur paires NEUVES.** Le criblage à 30 (graines de sélection) sert uniquement à décider de poursuivre ; l'extension est un **nouveau** test à taille fixe `n_stable`, sur des **graines jamais jouées**, sans pooler les 30 premières paires. Plus simple, moins efficace.

Interdits : choisir la taille, l'horizon, le critère ou les strates après avoir vu b − c ; ajouter des paires « jusqu'à significativité » hors plan ; rejouer des specs pour remplacer des défaites ; réutiliser au regard suivant des graines déjà vues par l'autre bras seulement.

## 6. Multiplicité

- **Famille confirmatoire** déclarée dans le pré-enregistrement : (candidat × critère) testés à la confirmation. Correction de **Holm** (`power.holm`, `--holm`) : contrôle fort du risque familial ; on rapporte p brut et p ajusté.
- `compare_big` affiche deux McNemar (survie, victoire) : seul le **critère principal** est confirmatoire ; l'autre est descriptif sauf s'il figure dans la famille de Holm.
- Le criblage de nombreux candidats/checkpoints sur graines de sélection est **exploratoire** (malédiction du vainqueur déjà mesurée dans ce projet : 46/96 → 36/96) ; seul un candidat (ou une petite liste pré-déclarée, corrigée par Holm) passe en confirmation.
- Séquentiel + plusieurs candidats : appliquer Holm sur les p des tests finaux à α global, ou répartir α entre candidats (Bonferroni) avant de construire chaque plan séquentiel.

## 7. Intervalles et non-infériorité

- Par bras : taux de victoire avec IC 95 % de **Wilson** (et **Clopper-Pearson** exact) ; différence appariée avec IC 95 % de **Newcombe** (méthode 10, Wilson, φ corrigé), `power.newcombe_paired`.
- **Non-infériorité** (ex. variante plus rapide qui ne doit pas perdre en force, STR-067/070) : marge δ **pré-enregistrée** (ex. 5 points) ; conclusion « non inférieur » seulement si la borne basse de l'IC 95 % de Newcombe de (cand − ref) est > −δ. La taille requise se planifie avec un gain supposé nul et la marge (à calculer et consigner ; l'outil actuel ne fait pas ce calcul, à ajouter si utilisé).
- Métriques continues (part de territoire, rang) : bootstrap apparié par partie (groupé par graine si plusieurs parties par graine) ; non implémenté dans `power.py`.

## 8. Graines et cartes : sélection vs confirmation unique

- `eval_big` génère `_seed = "bg%08d" % (seed0 + k)` (k = 1..n, ordre cartes × bots × difficultés × parties) : `--seed0 72000000` → `bg72000001`, …
- **Sélection** : graines **72 000 001+** sur cartes de **développement** (JOURNAL : fuite de sélection acceptée, nouveau protocole). Elles sont déjà consommées pour 30 parties (`benchmarks/` : 30 graines `bg72…`, 6 graines `bg73…`, vérifié par `grep -rhoE '"_seed": "bg7[0-9]{7}"' benchmarks | sort -u` dans le dépôt principal) : **ce ne sont plus des graines vierges** ; une extension utilise un **bloc neuf** de graines de développement, vérifié inutilisé par la même commande avant le run, et inscrit dans le pré-enregistrement.
- **Confirmation finale UNIQUE** : cartes réservées **GiantWorldMap, Australia, MiddleEast** + graines **82 000 001+** (`--seed0 82000000`), **JAMAIS consommées** (vérifié : aucune graine `bg8…` ni aucune de ces trois cartes dans `benchmarks/` du dépôt principal ; GiantWorldMap n'a servi qu'à des tests d'identité du moteur, `perf/diff_engine.py`, sans comparaison d'agents ni graines 82M).
  - Un seul candidat (ou famille Holm pré-déclarée), un seul run, une seule analyse, taille fixe `n_stable` (ou plan séquentiel pré-enregistré), aucun réglage après lecture.
  - Les graines/cartes consommées sont consignées dans le JOURNAL ; une confirmation ratée **n'est pas rejouée** sur les mêmes graines ; une nouvelle confirmation exige un nouveau bloc vierge (82M + décalage déclaré) et un nouveau pré-enregistrement, et le JOURNAL mentionne le nombre de confirmations tentées.
  - Les données de confirmation ne servent jamais à entraîner ni à sélectionner.
- `ofsi/rl2/realistic.py` liste aussi Asia et SouthAmerica dans `HOLDOUT_MAPS` : ce sont des cartes de **développement** (PLAN_EXPERIENCES §0) ; seules GiantWorldMap, Australia, MiddleEast sont réservées à la confirmation.

## 9. Censures, crashs, issues invalides

Issues d'`eval_big.classify_step` : `win`, `loss_winner_other`, `dead`, `spawn_failed`, `horizon` (**censure**), ou ligne `error` (crash/exception).
- **Estimand principal** = « victoire avant l'horizon H pré-enregistré » : une censure compte comme non-victoire pour ce critère, **et** le taux de censure par bras est rapporté. Aucune affirmation sur la « victoire en partie complète » tant que la censure n'est pas faible : si plus de X % (pré-enregistré, ex. 20 %) des parties d'un bras sont censurées, le critère « partie complète » est déclaré **non interprétable** ; prolonger les parties censurées par rejeu reproductible à horizon plus long (JOURNAL, file d'attente « prolongation des parties encore censurées ») avant toute conclusion de ce type. L'horizon est identique pour les deux bras.
- `spawn_failed` et `dead` sont des **défaites** (comportement de l'agent), jamais exclus.
- **Crash / timeout / incompatibilité technique** (`error`) : invalide technique, distinct d'une défaite. La partie est rejouée à l'identique (`eval_resume` écarte les lignes en erreur vers `<out>.errors.jsonl` et les rejoue) au plus R = 2 fois ; si l'erreur persiste, la **paire entière** est exclue des deux bras et listée nommément. Analyse de sensibilité obligatoire : crash persistant compté comme défaite du bras fautif. Si le taux de crash diffère entre bras ou dépasse un seuil pré-enregistré (ex. 2 %), c'est un **échec de robustesse** : pas de promotion (STR-070 §6), quelle que soit la p-value.
- **Constat (vérifié par un test ad hoc, code non modifié)** : `compare_big.py` lève `KeyError: 'survit'` si un JSON contient encore une ligne `error` ; les erreurs doivent donc être résolues (rejeu) ou les paires exclues explicitement avant la comparaison. Aucune suppression opportuniste : la liste des exclusions accompagne le résultat.

## 10. Rapport minimal (après le run)

Pré-enregistrement (SHA-256) ; identités relues dans les JSON (pas recopiées du plan) ; comptage réel des parties par strate (cartes, bots, difficultés, graines) ; b, c, D, p exact (brut et Holm), décision séquentielle par regard (`--seq-obs`), IC Wilson par bras, IC Newcombe de la différence, puissance conditionnelle `compare_big --mde`, censures/crashs/exclusions par bras, descriptifs par strate et pire groupe ; écarts au protocole (s'il y en a, déclarés comme tels et l'analyse devient exploratoire).

## 11. Modèle de pré-enregistrement (JSON)

```json
{
  "schema": "ofsi-prereg-1",
  "id": "CMP-AAAA-MM-JJ-<nom>",
  "redige_utc": "AAAA-MM-JJTHH:MM:SSZ",
  "str": ["STR-062", "STR-070"],
  "hypothese": "CAND gagne plus souvent que REF (victoire avant horizon) sur la suite de developpement",
  "type": "superiorite | non_inferiorite",
  "phase": "selection | confirmation_finale",
  "agents": {
    "ref":  {"spec": "<chemin ou chaine agent>", "sha256": "<...>", "fichiers_sha256": {"<fichier>": "<sha256>"}},
    "cand": {"spec": "<...>", "sha256": "<...>", "fichiers_sha256": {}}
  },
  "identite": {"git_head": "<sha>", "git_dirty": false, "engine_commit": "<sha>", "engine_dirty": false, "adapter_sha256": "<...>",
               "executed_daemon_sha256": "<...>", "drapeaux_perf": {"OFSI_FAST": "1", "OFSI_TICKS": "1"},
               "OFSI_OBS": "v3", "OFSI_SPAWNFEAT": "legacy", "OFSI_FRACS": "v1", "decodage": "echantillonne"},
  "suite": {"cartes": ["World", "Europe"], "bots": [20, 100], "difficultes": ["Medium"], "mode": "FFA",
            "horizon_decisions": 2500, "seed0": 0, "graines_bloc": "bg<seed0+1> .. bg<seed0+N>", "graines_verifiees_vierges": "commande + date",
            "specs_sha256": "<calcule avant le run>"},
  "critere_principal": {"nom": "victoire_avant_horizon", "test": "McNemar exact bilateral (compare_big.mc)", "alpha": 0.05, "sens_conclusion": "cand"},
  "criteres_secondaires": ["survie", "part_territoire (bootstrap apparie)", "rang"],
  "famille_holm": [["cand", "victoire_avant_horizon"]],
  "puissance": {"discordance_hypothese": 0.30, "source_discordance": "<comparaison anterieure comparable>", "mde_points": 0.10,
                "puissance_visee": 0.80, "side": "cand", "n_stable": 249, "commande": "python ofsi/rl2/power.py --discord 0.30 --gain 0.10"},
  "plan": {"schema": "A_sequentiel", "depense": "obf", "regards_paires": [30, 120, 300], "futilite_non_contraignante": "b <= c au regard 2",
           "reestimation_N": "une fois au regard 1, sur D/n seulement, N_max = n_stable(d_obs) borne a [120, 300]"},
  "non_inferiorite": {"marge_points": null},
  "censure": {"horizon_compte_comme": "non_victoire", "seuil_non_interpretable": 0.20},
  "crashs": {"rejeux_max": 2, "exclusion": "paire entiere", "sensibilite": "crash = defaite du bras fautif", "seuil_echec_robustesse": 0.02},
  "decision": {"promotion_si": "rejet en faveur de cand ET aucune regression critique ET crashs sous le seuil",
               "sinon": "champion inchange ; resultat non concluant ou negatif consigne"},
  "sha256_de_ce_fichier": "cite dans docs/JOURNAL.md avant la premiere partie"
}
```

Les valeurs de ce modèle (horizon, seuils, discordance) sont des **exemples** à remplacer et justifier ; `seed0` doit désigner un bloc vérifié vierge (sélection : cartes de développement ; confirmation : `82000000` + cartes GiantWorldMap/Australia/MiddleEast).
