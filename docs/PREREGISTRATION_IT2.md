# Pré-enregistrement des décisions it2 / it2b (sel75 → sel77) — STR-078

**Statut : PRÉ-ENREGISTRÉ avant tout résultat sel75.** Rédigé le 2026-12-03. Au moment de la rédaction : aucun fichier `benchmarks/sel7[5-7]*` dans le dépôt principal ni dans ce worktree, `/tmp/ofsi_pipe_it2/` ne contient aucun marqueur `.done`, `/tmp/ofsi_pipe_it2b/` n'existe pas (vérifié par `ls`). Aucune graine consommée, aucun benchmark modifié, aucune partie jouée pour écrire ce document.

- Règles exécutables : `ofsi/rl2/decision_rules.py` ; constantes figées dans `PREREG`, empreinte **`PREREG_SHA256 = b38a4373b7657174ae70c8774b6bc9783dba75a086b6f332d17a46b6d7d2d7be`** (toute modification d'un seuil change l'empreinte ; le module rend alors toute l'analyse EXPLORATOIRE, sans succès possible).
- Calculs cités ici : `python ofsi/rl2/decision_rules.py --plan` (≈ 2 s) et `python ofsi/rl2/decision_rules.py --calibrate` (≈ 2 min, recalcule la calibration figée). Fonctions de puissance ajoutées à `ofsi/rl2/power.py` (additives ; `compare_big --mde` inchangé), aussi accessibles par `python ofsi/rl2/power.py --ni-margin 0.13 --discord 0.42 --gain 0 --alpha 0.00625 --sequential obf --looks-n 108,216,324 --ni-futility 2`.
- Tests : `PYTHONPATH=. python -m pytest -q ofsi/rl2/test_decision_rules.py` (fixtures synthétiques).
- Le SHA-256 de CE fichier doit être cité dans `docs/JOURNAL.md` avant la première partie sel75 (un fichier ne peut pas contenir sa propre empreinte).
- Cadre général : `docs/PROTOCOLE_COMPARAISON.md` ; ce document le spécialise et **prévaut** sur les critères écrits en commentaire dans `perf/run_pipeline_it2.sh` et `perf/run_pipeline_it2b.sh` (§2).

Légende : **[F]** fait vérifié (fichier/commande cités) ; **[C]** calcul reproductible (commande citée) ; **[H]** hypothèse ou choix de conception, justifié mais non mesuré.

---

## 1. Faits de départ

- [F] sel74 (graines bg74000001–108, consommées) : v5 51/108 victoires, 93/108 survivants ; e08 corrigé (MASKSTOP=1) 50/108, 83/108. Victoires : e08-seul 22, v5-seul 23, **discordance 45/108 = 0,417** (Wilson 95 % [0,328 ; 0,511]) ; survie : 11 / 21, discordance 32/108 = 0,296 (`decision_rules.py --plan`, qui relit `benchmarks/sel74_v5_n108.json` et `benchmarks/sel74_e08_maskstop1_n108.json`). Aucune censure à l'horizon 2500 sur sel74.
- [F] Discordance de victoires par carte (v5 vs e08, sel74) : Asia 12/36, Europe 22/36, NorthAmerica 11/36 ; e08 MASKSTOP=0 vs MASKSTOP=1 : 20/108 (même poids, comportement différent ; décodage commun graine 0). Le bruit de décodage pur (e08 vs e08′, P1-M1 de l'audit) **n'est pas mesuré** : indisponible.
- [F] Les critères écrits dans les scripts sont incohérents (STR-078 A) : it2 « survie ≥ 93/108 (v5) ou victoires ≥ v5 » — 93/108 est le compte **historique sel74** de v5, pas son score sur sel75 ; it2b « survie ET victoires ≥ v5 » ; `compare_big.py` ne fait ni non-infériorité, ni Holm, ni plan séquentiel, ni IC sur différences appariées.
- [F] `eval_big.decode_seed` : `OFSI_DECODE_SEED=hash` par défaut (STR-079) = SHA-256 de `ofsi-decode-v1|<graine moteur>` : flux de décodage identiques entre bras pour une même graine, distincts entre blocs 75 M / 76 M / 77 M ; la valeur effective est enregistrée dans `profil.perf` de chaque JSON (`eval_resume.PERF_DEFAULTS`).
- [F] Les blocs 75 M, 76 M, 77 M n'apparaissent dans aucun `benchmarks/*.json` de ce worktree (`grep -rhoE '"_seed": "bg7[5-9][0-9]{6}"' benchmarks` : vide). À revérifier dans le dépôt principal avant chaque bloc (§3).

## 2. Ce que ce document remplace (sans toucher aux scripts en cours)

Les scripts `perf/run_pipeline_it2.sh` / `it2b.sh` **ne sont pas modifiés** (bash lit le fichier en cours d'exécution). Leurs sorties `reports/pipeline_it2*_compare.txt` (`compare_big --mde 0.10`, survie et victoire, p bruts) restent **descriptives**. Les critères en commentaire de ces scripts (« survie ≥ 93/108 », « survie ET victoires ≥ v5 ») sont **remplacés** par les règles ci-dessous, communes à it2 et it2b. Raisons : un seuil absolu historique n'est pas une comparaison appariée ; « ≥ » en comptes bruts confond égalité et non-rejet ; deux règles différentes pour deux bras rendraient leurs conclusions incomparables.

## 3. Données (plan fixe, aucune extension)

| Élément | Valeur pré-enregistrée |
|---|---|
| Suite | Europe, NorthAmerica, Asia × 20, 100 bots × Medium × 18 parties = **108 specs par bloc**, `overtime`, horizon **2500** décisions |
| Blocs (regards) | bloc 1 : `--seed0 75000000` (bg75000001–108) ; bloc 2 : `76000000` ; bloc 3 : `77000000`. **Regards à 108 / 216 / 324 paires** cumulées. Aucun 4ᵉ bloc. |
| Bras | `v5` = `teacher5` ; `e08` = `spawngreedy:runs/_snap/spawn_it1_e08.pt` ; `it2` = `spawngreedy:runs/_snap/spawn_it2_last.pt` ; `it2b` = `spawngreedy:runs/_snap/spawn_it2b_last.pt` (chaînes exactes vérifiées par `decision_rules`) |
| Profil / drapeaux | `OFSI_OBS=v3`, `OFSI_SPAWNFEAT=share`, `OFSI_FRACS=fine`, `OFSI_MASKSTOP=1`, **`OFSI_DECODE_SEED=hash`** (graine de décodage par graine moteur), mêmes drapeaux perf pour tous les fichiers |
| Identité | même `engine_commit` et `adapter_sha256` pour tous les fichiers, `git_dirty=false` ; `git_head` différent = avertissement (vérifier `git diff --stat A B -- ofsi/rl2 adapter` sans changement de la voie d'évaluation, sinon écart déclaré) ; SHA-256 des checkpoints relus (`runs/_snap/*.pt.sha256`) et cités au JOURNAL |

Blocs 2 et 3 (non couverts par les scripts) : mêmes arguments que les scripts, `--seed0 76000000 --out benchmarks/sel76_<bras>_n108.json`, puis `77000000` / `sel77_…`. Avant chaque bloc : vérifier qu'il est vierge (`grep -rhoE '"_seed": "bg7[67][0-9]{6}"' benchmarks | sort -u` vide) et consigner la commande au JOURNAL. Un bloc n'est joué que si au moins une hypothèse confirmatoire est au statut CONTINUER ; seuls les bras nécessaires aux hypothèses encore ouvertes sont évalués (v5 et e08 sont évalués **une fois par bloc** et réutilisés).

## 4. Famille d'hypothèses

Δ_W = P(victoire cand) − P(victoire ref) avant l'horizon 2500 (censure = non-victoire), sur la distribution des specs ci-dessus ; Δ_S idem pour la survie.

| Id | Comparaison | Type | H0 → H1 | Rôle |
|---|---|---|---|---|
| H1 | it2 vs v5 | **non-infériorité** (NI) | Δ_W ≤ −δ → Δ_W > −δ | confirmatoire |
| H2 | it2b vs v5 | NI | idem | confirmatoire |
| H3 | it2 vs e08 | **supériorité** (SUP) | Δ_W ≤ 0 → Δ_W > 0 | confirmatoire |
| H4 | it2b vs e08 | SUP | idem | confirmatoire |
| D1 | it2b vs it2 | descriptif | — | **non confirmatoire** : recettes ET jeux de données différents (volume, composition, nombre de pas SGD) ; aucune conclusion causale sur « les anciens shards » |

[H] Pourquoi NI contre v5 et SUP contre e08 : l'élève imite v5 ; la question utile est « atteint-il le niveau du professeur ? » (une supériorité sur v5 n'est pas attendue et n'est **pas** testée confirmatoirement : p McNemar brut affiché, étiqueté exploratoire). Contre e08 (élève précédent), la question est « la recollecte corrigée améliore-t-elle ? » : une simple non-infériorité serait sans intérêt. Survie, part de territoire, rang, résultats par carte ou par bloc : **secondaires / descriptifs**, jamais une base de succès.

## 5. Critère principal et garde-fou

- **Principal : victoire officielle avant l'horizon** (`win`). Seul critère pouvant fonder un SUCCÈS.
- **Garde-fou : survie** (`survit`), évalué au regard où le critère principal est rejeté ; **veto seulement** (il ne crée jamais de succès, donc ne peut pas gonfler le risque α du succès) :
  - régression significative de survie : McNemar exact séquentiel (mêmes regards, O'Brien-Fleming, bilatéral 0,05, non corrigé — un garde-fou plus sensible est plus prudent) en faveur de REF → **NÉGATIF** ;
  - sinon perte ponctuelle de survie > **10 points** (Δ̂_S < −0,10) → **NON CONCLUANT** (garde-fou).
  - [C] Coût en puissance (écart de survie réel nul, discordance de survie 0,30 ≈ sel74) : P(veto ponctuel) = 0,032 à 108 paires, 0,004 à 216, 0,0005 à 324 ; le rejet du principal au regard 1 est de toute façon quasi impossible (borne O'Brien-Fleming 4,6).
- Un gain de survie **ne compense jamais** une régression de victoires (fixture `test_gain_survie_et_regression_victoire_negatif`).

## 6. Tests et intervalles sur différences appariées

- **NI (H1, H2)** : statistique du **score** pour la différence appariée (Nam 1997 ; Tango 1998), H0 : Δ_W = −δ, variance au maximum de vraisemblance contraint ; `power.tango_z` (égale au z de McNemar pour δ = 0, vérifié). Rejet au regard j si Z ≥ c_j (bornes O'Brien-Fleming normales `power.gs_bounds_normal`, vérifiées contre les valeurs publiées 3,710 / 2,511 / 1,993 à α unilatéral 0,025 et par simulation). **IC répété** (Jennison-Turnbull) par inversion du score au niveau du regard ; rejet NI ⇔ borne basse > −δ.
  - **Calibration exacte** [C] : le score est légèrement libéral pour certaines discordances (taille exacte non calibrée jusqu'à 0,0264 pour α = 0,025 à d = 1, 0,0064 pour α/4). Le niveau nominal des bornes est donc multiplié par un facteur pré-enregistré (plus grand multiple de 0,005 tel que la taille **exacte** — énumération trinomiale complète, aucune simulation — reste ≤ niveau de Holm pour toute discordance d ∈ [0,135 ; 1] sur deux grilles décalées au pas 0,01) : facteurs **0,94 / 0,84 / 0,955 / 0,925** pour α/4, α/3, α/2, α. Bornes calibrées α/4 : **4,630 / 3,178 / 2,534** ; α : 3,764 / 2,551 / 2,025. Taille exacte calibrée à d = 0,42 : 0,00585 (≤ 0,00625) et 0,0233 (≤ 0,025).
  - Hétérogénéité entre strates (cartes, bots) : pour des paires indépendantes non identiquement distribuées, la variance poolée sous H0 majore la vraie variance (Σ Δ_i² ≥ n Δ̄²) : le test reste prudent [H, argument analytique].
- **SUP (H3, H4)** : **McNemar exact séquentiel** conditionnel aux nombres de paires discordantes observés (`power.sequential_analyse`, déjà testé : risque α exact pour toute suite de D) ; niveau unilatéral L ⇔ bilatéral 2L avec rejet exigé dans le sens CAND.
- **Pourquoi pas le bootstrap pour la décision** : aléatoire (dépend d'une graine), couverture imparfaite à n ≈ 100 pour une variable à trois valeurs {−1, 0, 1}, et pas de garantie séquentielle ; le score calibré et le McNemar exact sont déterministes et leur taille est **calculée exactement**. Le bootstrap apparié (par partie, strate = bloc, graine 20261203, 2 000 tirages) n'est utilisé que pour la **part de territoire, descriptive**.
- Descriptifs toujours rapportés : comptes par bras, Wilson par bras, **Newcombe 95 %** (méthode 10) de la différence appariée, p McNemar brut, victoires par bloc (v5 peut changer de score d'un bloc à l'autre : seules les paires comptent, `test_v5_change_de_score_entre_blocs`).

## 7. Marge de non-infériorité δ = 13 points (justification numérique)

Règle pré-enregistrée (`decision_rules.choose_margin`) : **plus petite marge de la grille 0,05 … 0,20 (pas 0,01) dont la puissance du plan NI séquentiel atteint 0,80** lorsque l'écart réel est nul, au niveau de Holm le plus sévère (α/4 = 0,00625 unilatéral), à la discordance de planification **d = 0,42** (sel74 v5 vs e08), futilité du regard 2 incluse. [C] Puissances (α/4, d = 0,42, non calibré) : δ = 0,10 → 0,605 ; 0,11 → 0,708 ; **0,12 → 0,795** ; **0,13 → 0,865** ; 0,14 → 0,917. Donc **δ = 0,13**.

Avec les bornes calibrées (§6) [C] : écart réel 0 → puissance 0,860 (α/4) / 0,945 (α) à d = 0,42 ; 0,786 / 0,905 à d = 0,50 (borne haute de Wilson de la discordance sel74) ; 0,956 / 0,987 à d = 0,30. Écart réel −5 pts → 0,38 / 0,59 (d = 0,42) ; +5 pts → 0,99.

**Ce que cela veut dire** : la marge est **dictée par l'effectif disponible** (324 paires maximum, discordance élevée), pas par un jugement d'équivalence pratique. Une NI établie signifie « pas plus de 13 points de taux de victoire sous v5, au niveau de confiance familial » ; ce n'est **ni une parité, ni une égalité, ni une supériorité**. Une marge plus fine (≤ 10 pts) exigerait davantage de paires ou une discordance plus faible (non disponibles dans ce plan ; à ne pas obtenir par extension post hoc).

## 8. Multiplicité : Holm séquentiel sur {H1, H2, H3, H4}

- α **familial unilatéral = 0,025** (équivalent du 0,05 bilatéral du protocole). D1 et tous les secondaires sont hors famille.
- Procédure : **graphe de Holm en plan séquentiel** (Maurer & Bretz 2013). À tout moment, chaque hypothèse non rejetée est testée au niveau α / (nombre d'hypothèses non rejetées), **les hypothèses EN ATTENTE (bras pas encore évalué, ex. it2b) conservant leur part**. Quand une hypothèse est rejetée, son α est redistribué et les autres sont re-testées au nouveau niveau sur **leurs regards déjà observés** (bornes recalculées au nouveau niveau). Validité : contrôle fort du risque familial sous dépendance arbitraire si chaque test séquentiel est valide et **monotone en α** (vérifié numériquement : `test_monotonie_en_niveau`).
- Exemple vérifié (`test_holm_sequentiel_recyclage`) : H1 rejetée à α/4 ; H3, non rejetable seule à α/4, l'est à α/3 après recyclage.
- Un verdict pour **une seule** hypothèse (`decision_rules.verdict`, `compare_big --decision-rules`) laisse les trois autres EN ATTENTE : niveau α/4 (prudent ; le verdict de famille peut seulement l'élargir).

## 9. Plan séquentiel, arrêt, futilité

- Regards prédéclarés **108 / 216 / 324** paires, fractions d'information t = 1/3, 2/3, 1 ; dépense d'α **O'Brien-Fleming de Lan-DeMets** pour NI comme pour SUP. Le regard j utilise **exactement** les blocs 1..j, complets (sinon REFUS).
- [C] Bornes SUP (McNemar exact, plan prévisionnel avec D attendus) à α/4 : rejet si min(b, c) ≤ 7 / 30 / 52 pour D ≈ 45 / 91 / 136 (d = 0,42) ; ≤ 3 / 19 / 35 pour D ≈ 32 / 65 / 97 (d = 0,30). Les bornes réelles sont recalculées sur les D observés.
- **Efficacité** : rejet (Holm) au premier regard où la borne est franchie → arrêt de l'hypothèse (SUCCÈS si garde-fou et robustesse passent).
- **Régression (NÉGATIF)** : McNemar exact séquentiel en faveur de REF au niveau fixe bilatéral 0,0125 (= α/4 par côté, Bonferroni : les verdicts négatifs sont eux aussi contrôlés) → arrêt.
- **Futilité non contraignante au regard 2 seulement** : NI si Δ̂_W ≤ −δ ; SUP si b ≤ c (règle déjà écrite dans l'audit P2). Elle ne peut que réduire α ; verdict NON CONCLUANT « aucun gain / aucune parité démontrés ».
- Sans rejet au regard 3 : **NON CONCLUANT (fin du plan)**. Pas de 4ᵉ bloc, pas de ré-estimation de N.
- [C] Puissance SUP (plan prévisionnel, futilité non comptée) : +10 pts → 0,556 (α/4, d = 0,42) / 0,751 (α) ; 0,756 / 0,909 (d = 0,30). +15 pts → 0,946 / 0,984 (d = 0,42). **Un gain de 10 points sur e08 a moins d'une chance sur deux à trois d'être détecté au niveau α/4 si d ≈ 0,42** : un NON CONCLUANT sur H3/H4 n'est pas une preuve d'absence de gain.

## 10. Erreurs, crashs, censure, parties manquantes

- **Partie manquante** (spec absente d'un bloc, JSON partiel, bloc absent) : le regard n'est pas atteint → **REFUS** (aucune analyse partielle) ; reprendre `eval_big` (reprise par manifeste).
- **Ligne `error`** (crash/timeout) : `eval_resume` la rejoue (≤ 2 fois). Si elle persiste : la **paire** est exclue de l'analyse principale (listée nommément) ; **analyse de sensibilité obligatoire** : crash = défaite (et non-survie) du bras fautif. Un rejet ne vaut SUCCÈS que s'il tient **aussi** en sensibilité, et si le nombre de paires avec crash ≤ ⌊2 % × paires prévues⌋ (2 / 4 / 6 aux regards 1 / 2 / 3) ; sinon NON CONCLUANT (robustesse).
- **Censure** (`end = horizon`) : non-victoire pour le critère principal ; taux par bras rapporté ; > 20 % dans un bras → mention « victoire en partie complète non interprétable » (le critère principal reste celui de l'horizon). `dead` et `spawn_failed` sont des défaites, jamais exclues.
- **Graines non appariées**, spec différente pour une même graine, graine en double, bras ou agent non pré-enregistré, profil/horizon/drapeaux/moteur différents, `OFSI_DECODE_SEED ≠ hash` → **REFUS** (code 7).

## 11. Verdicts

| Verdict | Condition |
|---|---|
| **SUCCÈS** | hypothèse rejetée par le Holm séquentiel, garde-fou survie passé, robustesse (crashs, sensibilité) passée, empreinte `PREREG_SHA256` intacte. Portée : **graines de SÉLECTION 75–77 M, cartes de développement** ; GO pour une confirmation unique (82 M + GiantWorldMap/Australia/MiddleEast, nouveau pré-enregistrement). Aucune revendication de force générale. |
| **NÉGATIF** | régression significative des victoires (§9), ou rejet du principal accompagné d'une régression significative de survie. |
| **NON CONCLUANT** | fin du plan sans rejet, futilité, garde-fou ponctuel, robustesse. **Jamais une égalité.** |
| CONTINUER | regard 1 ou 2 sans borne franchie : jouer le bloc suivant. |
| EN ATTENTE | bras non encore évalué. |
| DESCRIPTIF | D1 (it2b vs it2). |
| EXPLORATOIRE | seuils différents de `PREREG` : aucune valeur confirmatoire. |

Choix pour la confirmation (pré-enregistré) : si H1 et H2 sont toutes deux SUCCÈS, le candidat est celui dont Δ̂_W contre v5 est le plus élevé au dernier regard commun (égalité → it2b, bras « propre ») ; ce choix sur graines de sélection est exposé à la malédiction du vainqueur et n'est validé que par la confirmation unique. Aucun SUCCÈS → aucune confirmation lancée sur 82 M.

## 12. Interdits

- Ajouter des paires, un bloc, des cartes ou des graines après avoir vu un résultat (extension post hoc) — `decision_rules` refuse tout regard > 3 et toute graine hors blocs 75/76/77 M.
- Modifier δ, α, les facteurs de calibration, la futilité, les seuils de crash/censure ou la famille après le premier résultat (l'empreinte change → EXPLORATOIRE).
- Requalifier un NON CONCLUANT en « égalité » ; déclarer un succès sur la survie, sur une carte, sur un bloc ou sur le score ponctuel.
- Rejouer des specs pour remplacer des défaites ; exclure une partie hors des règles du §10 ; analyser un regard incomplet.
- Utiliser les parties 75–77 M pour entraîner ou sélectionner autre chose que ce qui est écrit ici ; toucher aux graines 82 M.
- Utiliser it2 vs it2b (D1) comme preuve de l'effet des anciens shards.

## 13. Limites (connues avant résultat)

- Discordance de planification issue d'une **seule** comparaison sel74 (v5 vs e08) ; le bruit de décodage pur n'est pas mesuré. Si d réel ≈ 0,50, la puissance NI tombe à 0,79 (α/4).
- La marge de 13 points est large (§7) ; une NI ne prouve pas la parité.
- Trois cartes de développement × {20, 100} bots × Medium : pas représentatif de `public_ffa` à 400 bots ni des difficultés Hard/Impossible ; aucun résultat ne se transpose à ces configurations.
- Les fractions d'information sont fixées en paires **prévues** ; des exclusions pour crash rendent n légèrement inférieur (effet négligeable sous le seuil de 2 %).
- La validité du Holm séquentiel repose sur la monotonie en α, vérifiée numériquement sur une grille, pas démontrée pour toute table discrète.

## 14. Commandes d'analyse

```
python ofsi/rl2/decision_rules.py --look 1 --arm v5=benchmarks/sel75_v5_n108.json --arm e08=benchmarks/sel75_e08_n108.json \
       --arm it2=benchmarks/sel75_it2_n108.json [--arm it2b=benchmarks/sel75_it2b_n108.json] [--json]
python ofsi/rl2/decision_rules.py --look 2 --arm v5=benchmarks/sel75_v5_n108.json,benchmarks/sel76_v5_n108.json --arm ...
python ofsi/rl2/compare_big.py --mde 0.10 REF.json CAND.json --decision-rules it2_vs_v5      # sortie habituelle inchangée, verdict ajouté après
```
Le rapport cite : `PREREG_SHA256`, le SHA-256 de ce fichier, les identités relues dans les JSON, les comptages par bloc et par carte, b, c, D, IC répété, Newcombe, niveaux de Holm, crashs/censures, et tout écart au plan (qui rend l'analyse exploratoire).
