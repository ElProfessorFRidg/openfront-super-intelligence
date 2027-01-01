# Matrice de preuves — MISSION.txt (état au 2026-12-03, base de code 23ee51b)

> **Mise à jour partielle du 2026-12-07** (branche de travail, aucune partie jouée) : §12, §16, §20, R7 et R9 réconciliés avec le code ; le reste de la matrice garde la base 23ee51b et est **PÉRIMÉ** d'après `python ofsi/proof_check.py` (fraîcheur calculée : fichiers `ofsi/`/`adapter/` modifiés depuis la base). Les preuves par sous-exigence sont dans `docs/str_subreq.json` (STR-083 §D). Triage des notes ouvertes : `docs/TRIAGE_STR_2026-12-07.md`.

## Mise à jour 2026-12-07 (16:20 UTC) — résultats mesurés depuis la base 23ee51b

Chaque chiffre est recopié de sa source et n'a pas été recalculé ici ; rien ne relève un statut à PASS pour une capacité d'intelligence.

| Exigence / question | Mesure (source) | Statut |
|---|---|---|
| Progression neuronale par imitation (it2, it2b, e08) vs v5, 108 paires, graines 75 M | survie v5 97 > it2b 82 > it2 = e08 76 ; victoires v5 57 > it2b 46 > e08 42 > it2 40 ; it2 vs v5 survie p = 0,0005 ; règles séquentielles H1–H4 : « continuer », aucun succès (`reports/pipeline_it2*_compare.txt`, JOURNAL 2026-12-04) | **NÉGATIF / NON DÉMONTRÉ** |
| H5 : it3 (DAgger long) > it2b, 270 paires, graines 78 M, pré-enregistré | victoires 120 vs 117/270 (p = 0,822), survie 213 vs 202 (Holm 0,630) → **NON CONFIRMÉE, incertain** (`reports/h5_verdict.json`) | **NON DÉMONTRÉ** |
| Élève vs professeur v5 (exploratoire, 78 M) | it3 vs v5 : victoires 120 vs 131 (p = 0,30) ; **survie 213 vs 237 (p brut = 0,0056)** : v5 meilleur en survie (JOURNAL 2026-12-05) | **v5 non battu** |
| H6 : PPO local u782 (200 192 décisions, CPU) > it2b, 270 paires, graines 90 M, pré-enregistré | victoires **81 vs 109/270, Holm p = 0,013, PPO PIRE** ; survie 191 vs 195 (p = 0,77) (`reports/h6_verdict.json`) | **NÉGATIF significatif** |
| Spawn vs jeu post-spawn (E1/E3, STR-087/088), graines 91 M, pré-enregistré | bras NA1, NA2, A0/A1/B0_CTRL terminés (bruts committés, **non analysés**) ; B1_CTRL, A2_CTRL en cours ; verdict unique `e1e3_verdict.py --stage final` en attente | **EN COURS** |
| Perception riche sv5 (STR-089/090), pilote hors ligne | porte G1 (prédiction) : ΔMSE +0,017 [0,008 ; 0,027] et +0,021 [0,008 ; 0,034] (2 graines) → GO ; choix d'apparition indiscernable du contrôle ; G2 (270 paires, 93 M) pré-enregistrée, non jouée (`reports/programme_perception/pilote_sv5/`) | **PARTIEL (proxy hors ligne)** |
| CUDA / calcul distribué sur PC réel | PC Windows RTX 5060 (sti2d-port23) : tâche `ppo_train` CUDA réelle exécutée via le coordinateur (r2 : 17 mises à jour ; r3 : 67 mises à jour, 60 032 décisions, checkpoint `c390e80a…`) ; échecs de profil OFSI_FRACS diagnostiqués et corrigés à distance (JOURNAL 2026-12-07) | **PARTIEL : exécution CUDA prouvée, aucune évaluation de force** |
| Références publiques | inchangé : aucun match exécuté contre un agent public (licences / dépendance LLM, `docs/RESEARCH_REGISTRY.md`) | **BLOQUÉ / NON FAIT** |
| Graines/cartes finales (82 M+, GiantWorldMap/Australia/MiddleEast) | jamais consommées | réservées |

**Lecture d'ensemble.** Au 2026-12-07, le seul gain de force confirmé du projet reste le professeur scripté v5 > v2. Aucune variante neuronale (BC, DAgger, PPO) ne bat v5. Le PPO CPU a dégradé it2b de façon significative. Les prochaines décisions dépendent du verdict E1/E3 : il dira si le déficit vient de l'apparition ou du jeu.

Légende : **PASS** = exigence satisfaite ET mesurée ; **PARTIEL** = une partie existe/est mesurée ; **NON FAIT** = aucun code ; **BLOQUÉ** = impossible avec les ressources actuelles (raison donnée). **EXPLORATOIRE** = p-value obtenue sur graines de SÉLECTION déjà consommées, sans correction de multiplicité : sert à trier, jamais à conclure.
Règles : un statut ne monte que sur une MESURE reproductible citée (fichier + commande) ; « le code existe » ne vaut jamais PASS pour une capacité d'intelligence ; un statut ne descend qu'avec sa justification (tableau « Changements de statut »). Fichier maintenu à la main ; chaque chiffre ci-dessous a été relu dans sa source (JOURNAL, rapport ou JSON de `benchmarks/`). Les comptes de victoires/survies et les McNemar exacts des comparaisons à horizon 2500 ont été **recalculés le 2026-12-03 depuis les JSON** (lecture seule, aucune partie jouée) et concordent avec le JOURNAL, sauf mention contraire dans « Contradictions ».
Commande de vérification d'une comparaison : `python ofsi/rl2/compare_big.py benchmarks/<REF>.json benchmarks/<CAND>.json [--mde 0.15]` (refuse désormais deux horizons ou deux profils différents).

---

## 0. État du jalon (honnête)

**Bannière : VALIDATION PARTIELLE — LIMITATIONS IDENTIFIÉES.** Aucun critère de supériorité de §44 n'est atteint ; « IA LOCALE VALIDÉE » ne doit pas s'afficher (`docs/validation.json` absent → la bannière de `ofsi/notify.py` reste partielle).

### 0.1 Ce qui est validé (mesuré, reproductible)
- **Moteur officiel headless** épinglé `db8bf7c4`, déterministe ; snapshot/restore à hash identique (Windows et Linux) ; 30/30 scénarios de mécaniques exécutables (`benchmarks/skills_full.json`, `benchmarks/skills_linux.json`).
- **Voie rapide à identité vérifiée sur scénarios** (`OFSI_FAST` = STR-060 + view + boat + ghost, `OFSI_TICKS` = 4 surcharges, `OFSI_FASTINF`/`OFSI_PACKENC`), ACTIVE PAR DÉFAUT depuis le 2026-12-02 (rollback exact : `OFSI_FAST=0 OFSI_FASTINF=0 OFSI_PACKENC=0`) : snapshot complet du moteur identique à chaque décision sur les parties testées (`python perf/diff_engine.py --selftest --snaphash` : 8/8 injections détectées). Gain mesuré modeste : ×1,12–1,20 déc/s et ×1,16–1,22 ticks/s pour `OFSI_TICKS` seul à 300 décisions (`perf/results_ticks/bench_h300_summary.txt`, `perf/bench_ticks.sh`). **Non couvert** : MIRV lancés par les nations, eau modifiée en configuration normale, restauration pendant un MIRV en vol (échoue aussi dans la référence), Windows.
- **Professeur v5** (scripté, troupes dynamiques déduites des règles) **> v2** en survie : 59/66 contre 39/66, McNemar exact p = 8,8e-5, pré-enregistré, graines neuves 62 000 001+ (`benchmarks/confirm_v{2,5}_n66.json`, `perf/run_t5_confirm.sh`). C'est la seule amélioration de force confirmée du projet — et c'est une heuristique, pas un réseau.
- **Défaut d'observation trouvé et corrigé, effet mesuré** : le descripteur de masse terrestre au spawn valait ≈ 4e-7 (invisible) ; avec `OFSI_SPAWNFEAT=share`, un agent ENTIÈREMENT neuronal passe de 5/30 (dagger3) à 12/30 victoires (BC-spawn e07, McNemar p = 0,039, **EXPLORATOIRE**, confondant : réentraînement avec 3 000 états de spawn en plus) (`benchmarks/long_dagger3_n30.json`, `benchmarks/sel_spawn_e07_sg_n30.json`).
- **Outillage d'intégrité** : manifeste d'évaluation schéma 2 (SHA des agents, profil, voie perf `perf`, `engine_dirty`), reprise refusée si l'identité change, `compare_big` refuse horizons/profils différents, outil de puissance McNemar EXACT (`ofsi/rl2/power.py`, 22 tests), protocole pré-enregistré (`docs/PROTOCOLE_COMPARAISON.md`, aucune expérience encore lancée avec lui).

### 0.2 Ce qui n'est PAS validé
| Point | Mesure la plus récente (source) | Lecture |
|---|---|---|
| Progression neuronale vs référence | **BC-spawn it1 e05** (époque 5/12) : **victoires 9/30 contre v5 19/30**, horizon 2500, apparié (e05 seul 1, v5 seul 11), **McNemar exact p = 0,0063, EXPLORATOIRE** (graines de sélection réutilisées, pas de correction de multiplicité, e05 évalué sur la voie rapide, `long_v5` sur la voie de référence) — `benchmarks/long_v5_n30.json` vs `benchmarks/sel_sg_it1_e05_n30.json` | e05 gagne nettement moins que v5 |
| Survie | e05 20/30 contre v5 26/30 (e05 seul 3, v5 seul 9), p = 0,146 | **non concluant** (puissance faible), pas une parité |
| Meilleur agent neuronal autonome | BC-spawn e07 et e11 : 12/30 victoires chacun contre v5 19/30 (p = 0,092 chacun, non significatif) ; survie e11 16/30 contre 26/30, p = 0,0063 (`benchmarks/sel_spawn_{e07,latest}_sg_n30.json`) | e05 (9/30) vs e07/e11 (12/30) : p = 0,375 / 0,453, non concluant ; **aucun progrès démontré depuis e07** |
| Battre v5 | aucun agent (neuronal, PPO, hybride, professeur v6) ne bat v5 ; PPO d3 8/30 (p = 0,019), PPO d3b 6/30 (p = 0,0023), dagger3 5/30 (p = 0,0013) à horizon 2500 | **critère « battre les références » non atteint** |
| Battre v5 — D2 pré-enregistré (19/12) | it4 contre v5, 1 080 paires appariées, bloc 83 M (`reports/d2/verdict.json`) : victoires 23,9 % contre 27,7 %, −3,80 pts, IC95 [−7,49 ; −0,09], p = 0,0500 (NON_CONCLUANT, équivalence ±5 pts non démontrée) ; **survie 62,2 % contre 85,4 %, −23,15 pts, p_holm = 1,4e-33** | **v5 non battu** ; critère « battre les références » toujours non atteint |
| Battre v5 — D2bis pré-enregistré (21/12) | it5 contre v5, 1 080 paires appariées, bloc 84 M (`reports/d2bis/verdict.json`) : victoires 31,4 % contre 27,4 %, +3,98 pts, IC95 [0,20 ; 7,75], p = 0,044 (fragile) ; **survie 66,9 % contre 86,1 %, −19,26 pts, p_holm = 3,1e-25** | **v5 non battu** (règle de survie) ; critère « battre les références » toujours non atteint |
| Grandes cartes | World en parties complètes : **0/18** victoires (v5, PPO d3, dagger3 ; 6 parties chacun, toutes perdues contre une NATION ; `benchmarks/worldfull_*_n6.json`) | descriptif (n = 6), plafond actuel = 2ᵉ place |
| Époque e08 de BC-spawn it1 | évaluation EN COURS (fichier partiel non versionné dans cette branche) ; entraînement interrompu après l'époque 8/12 par redémarrage du conteneur | aucun résultat ; jamais à présenter comme run terminé |
| UX / autonomie | audit UX (JOURNAL 2026-12-02) : un-clic PARTIEL, reprise après crash non démontrée, orchestrateur jamais lancé à budget réel autonome depuis le passage aux cartes réelles ; boucle actuelle pilotée par des scripts `perf/*.sh` lancés à la main | **non validé** |
| CUDA | microbenchmarks PyTorch CUDA mesurés une fois (RTX 3050 6 Go, 2026-11-25) ; aucun entraînement/évaluation du pipeline actuel sur GPU ; job CI `validate-nvidia` conditionné à une variable `OFSI_WINDOWS_GPU_RUNNER` (aucune trace d'exécution dans le JOURNAL) | **CUDA non validé sur matériel pour le produit actuel** |
| Références publiques | registre v2 : djmango/openfront-ai et Alexis-CAPON sans licence, josh-freeman/openfront-rl AGPL-3.0 (+ dossier « All Rights Reserved »), OpenFront_Agents AGPL-3.0 et piloté par LLM/compte (`docs/RESEARCH_REGISTRY.md`) | **aucun match exécuté contre un agent public** ; aucune supériorité revendiquable (§44) |
| Confirmation finale | cartes GiantWorldMap/Australia/MiddleEast et graines 82 000 001+ **jamais consommées** | normal tant qu'aucun candidat ne bat v5 en sélection |

### 0.3 Risques et blocages réels
| # | Risque / blocage | Effet | Source | Levée possible |
|---|---|---|---|---|
| R1 | Aucun réseau ne dépasse v5 ; plateau 12/30 (e07 = e11) puis e05 de l'itération suivante à 9/30 | le jalon 6 (apprentissage au-delà du professeur) reste non démontré | JOURNAL 2026-12-02 (BC-spawn final, it1 e05), STR-073 | diagnostic des morts précoces (cf. R2) avant un nouvel entraînement indifférencié |
| R2 | Morts précoces : e05 10/30, e11 14/30 morts (v5 4/30) ; Neural Lab : 38/72 morts de la politique avant bifurcation | écart de survie persistant | `benchmarks/sel_*`, `reports/neural_lab/pilot_menace_reserve_v1.json` | diagnostic contrefactuel (interrompu par le redémarrage du 2026-12-03, à relancer) |
| R3 | Puissance statistique : criblage à 30 paires = 9 % de puissance pour +10 pts, 21 % pour +15 pts (d = 0,30) ; 112 (+15 pts) à 249 (+10 pts) paires nécessaires | la plupart des « non significatif » sont NON CONCLUANTS | `docs/PROTOCOLE_COMPARAISON.md` §2, `python ofsi/rl2/power.py --discord 0.3 --gain 0.10,0.15 --n 30` | blocs de graines neufs + plan séquentiel pré-enregistré ; coûte ≈ 1–2 h par agent par tranche de 30 parties (RAPPORT_ETAT §5) |
| R4 | Calcul : 4 cœurs cloud partagés entre entraînement et évaluation ; PC du propriétaire inutilisé (worker Windows bloqué, release SIGNÉE à publier par le détenteur de la clé) | rythme d'expériences lent | RAPPORT_ETAT §5, JOURNAL 2026-11-30 (suite 8) | action du propriétaire |
| R5 | Redémarrages du conteneur : PPO d3b repris de façon non identique ; BC spawn it1 perd les époques 9–11 (`pretrain.py` sans reprise optimiseur/RNG) ; sous-agent de diagnostic perdu | perte de calcul, runs « interrompus » | JOURNAL 2026-12-02 (incident), 2026-12-03 | reprise exacte de `pretrain.py` (STR-037, différée) |
| R6 | Voie rapide activée par défaut AVANT la validation MIRV/eau/restore demandée par STR-063 ; les références à horizon 2500 (`long_v5`, `long_dagger3`, `sel_spawn_e07/latest`) ont tourné sur la voie de référence, les nouvelles évaluations (e05) sur la voie rapide | comparaison inter-voies (identité vérifiée sur scénarios seulement) | JOURNAL 2026-12-02 (STR-063/064), manifeste `benchmarks/sel_sg_it1_e05_n30.json.partial.meta.json` | réévaluer v5 sur la voie rapide (mêmes graines) ou évaluer avec `OFSI_FAST=0` |
| R7 | Angles morts de l'observation v3 : aucune unité adverse, identité de l'attaquant jetée, pas de coordonnées des joueurs, grille 4×32×32 peu utilisée (KL 0,022 si remplacée), escorte navale non exprimable **en v3** (exprimable en opt-in v4 + `OFSI_ESCORT=1`, jamais entraînée : voir §16), destinations de navires = 8 points près de MES côtes (v3) | limite structurelle de ce que le réseau peut apprendre | `docs/PLAN_VISION_ET_INVASION.md` §1, `benchmarks/probe_vision_val1200.json`, `docs/NEURAL_LAB_PLAN.md` §1 | obs v4 (opt-in, jamais entraînée) + nouvelle collecte ; escorte : entraînement et évaluation (code existant) |
| R8 | CUDA / Windows non validés pour le produit actuel ; correctif CI (CRLF + shims) en attente de confirmation par la CI Windows | ZIP CUDA non prouvé | JOURNAL 2026-12-02 (CI Windows), `.github/workflows/windows-portable.yml` | exécution du job `validate-nvidia` sur un runner GPU |
| R9 | ~~`compare_big` plante (`KeyError: 'survit'`) si un JSON contient une ligne `error`~~ **CORRIGÉ le 2026-12-07** (branche de travail, commit b0ede88) : REFUS explicite (code 8) avec les graines en erreur, `--allow-errors` exclut la PAIRE des deux côtés ; sortie identique octet par octet sans erreur | — | `ofsi/rl2/test_compare_errors.py` (PASS) | fusion dans la branche principale après E1/E3 |
| R10 | Références publiques non exécutables sous licence/contraintes (pas de licence, AGPL, LLM/compte) | §44 jalon 10 impossible en l'état | `docs/RESEARCH_REGISTRY.md`, JOURNAL 2026-11-25 (décision ouverte openfront-ai) | décision du propriétaire (option B : exécution privée sur son moteur épinglé) |
| R11 | Graines de sélection bg72…(30) et bg73…(6) consommées et réutilisées pour toutes les comparaisons | malédiction du vainqueur (déjà mesurée : 46/96 → 36/96) | `docs/PROTOCOLE_COMPARAISON.md` §8 | bloc neuf vérifié vierge pour toute extension |
| R12 | Reproductibilité partielle : la commande exacte de l'évaluation e05 it1 n'est pas versionnée dans `perf/` (le manifeste `.partial.meta.json` donne agent/SHA/horizon/seed0/specs) ; résultats bruts de la remesure perf personnelle dans `perf/out/` (ignoré par git) ; rapport d'audit perf STR-066 hors de cette branche | une preuve citée n'est pas rejouable depuis le dépôt seul | `.gitignore` l.13, JOURNAL 2026-12-02 | versionner les scripts/résumés |

---

## 1. Matrice par exigence

Colonne « Δ » : statut du 2026-11-26 → statut du 2026-12-03 (= inchangé).

| § | Exigence | Statut (Δ) | Preuve / commande | Limites | Ce qui MANQUE pour PASS |
|---|---|---|---|---|---|
| 3 | Installation et matériel | PARTIEL (=) ; Linux cloud : PASS reproductible | `./ofsi.sh setup` depuis un clone vierge puis 30/30 scénarios ; Windows : `OpenFront-SI.ps1 doctor/repair` testés ; distribution portable `portable-windows/` + CI `windows-portable.yml` (cpu, cuda) ; correctif empreintes CRLF/shims (JOURNAL 2026-12-02) | GPU : RTX 3050 mesurée le 2026-11-25 (≠ RTX 3060 de MISSION) ; pipeline actuel jamais exécuté sur GPU ; job `validate-nvidia` conditionnel ; CI Windows corrigée « à confirmer » | exécution réussie du ZIP CPU et CUDA sur matériel Windows réel (dont `validate.ps1 -RequireCuda`), `setup` testé de bout en bout, désinstallation propre testée |
| 4 | Produit et structure | PARTIEL (=) | arborescence README ; `ofsi_dashboard.sh`, `ofsi/results_board.py` (7/7 `ofsi/test_results_board.py`) | installateur non testé de bout en bout ; commandes `train/stop/setup/benchmark/evaluate` du lanceur Windows non validées | test d'installation propre + chaque commande documentée exécutée et vérifiée |
| 5 | Sources et recherche | PARTIEL (=) | moteur `db8bf7c4` ; `docs/RESEARCH_REGISTRY.md` v2 (licences constatées, leçons de méthode) ; `docs/PLAN_BRAS_ALTERNATIFS.md` | textes lus via résumés WebFetch (citations à revérifier) ; LICENSE non lues en entier ; aucun agent public exécuté | au moins une référence publique exécutée en conditions comparables (ou documentation formelle de l'impossibilité, décision propriétaire) |
| 6 | Moteur headless | PASS (=) pour la voie de RÉFÉRENCE | `adapter/scripts/selftest_snapshot.mts` hash identique ; 30/30 scénarios Windows ET Linux ; défauts corrigés : fuite de grille au spawn (STR-046, `test_engine_session_reuse_no_grid_leak` échoue sans correctif), `_LAND_CACHE` Normal/Compact, `MAP_CACHE` Compact (coordonnées des nations divisées par 2) | la voie par défaut est désormais la voie RAPIDE (voir §7/§10) ; portée historique des bugs Compact non auditée exhaustivement | — (maintenir) |
| 7 | Haute performance | PARTIEL (=) | `perf/bench_ticks.sh` → `perf/results_ticks/bench_h300_summary.txt` (OFSI_TICKS « all »/base : World:100 ×1,17 déc/s, Britannia:100 ×1,12, Europe:20 ×1,20 ; mêmes fins 3/3) ; `perf/bench_view.sh` remesuré (JOURNAL 2026-12-02 : ×1,19–1,54 à 300 décisions ; Onion 4 moteurs 134,9 → 226,4 déc/s) ; `OFSI_FASTINF` 12,8 → 8,3 ms/appel, `ofsi/rl2/test_fastinf.py` 10/10 | gains mesurés sur professeurs scriptés ; gain PPO réel ≈ 0 (moteur ≈ 85 % du temps) ; ticks du moteur = 75–86 % du CPU ; plafond adaptateur ≈ ×1,2 ; montée 1…1024 environnements non refaite sur le pipeline réel ; audit perf STR-066 = estimations non mesurées | mesure de bout en bout sur le pipeline réel (réseau + PPO), collecte asynchrone par épisode (STR-066/067, en file), montée en environnements sur PC/GPU |
| 8 | Snapshots, futurs alternatifs | **PARTIEL (PASS → PARTIEL)** | restauration + rejeu identiques (`perf/ticks_replay_diff.sh`, y compris après terrain modifié) ; `ofsi/rl2/counterfactual_at.py` à portes de fidélité (`test_cf_gates.py` 9/9) ; contrefactuel STR-004 (`traces/cf_str004_step457.json` : survie 0/6 pour les 6 alternatives) ; Scenario Forge (Neural Lab, bifurcation par snapshot, 28/28 portes passées) ; campagne d'échange d'agent à état égal (`benchmarks/switch*_n30.json`) | **restauration d'un snapshot pris pendant un MIRV en vol échoue** (référence comprise, non investigué) ; la grille Python n'était pas restaurée (STR-015, corrigé) | cas MIRV-en-vol investigué/corrigé ; test moteur de restauration de grille ; analyses de défaites à l'échelle (dizaines de défaites) |
| 9 | Benchmarks reproductibles | PARTIEL (=) | `benchmarks/` (252 fichiers, partiels inclus) ; manifeste d'éval schéma 2 + bloc `perf` + `integrite` (`test_perf_provenance.py`, `test_eval_integrity.py` 7/7, `test_eval_resume.py` 4/4) ; `compare_big` refuse horizons différents (`test_compare_horizon.py`) | anciens benchmarks sans provenance perf ; commandes parfois non versionnées (R12) ; pas de test « à chaud » longue durée ; GPU/températures non mesurés sur le cloud | environnement figé automatique + rapport complet (matériel, warmup, variabilité) produit par une seule commande |
| 10 | Fidélité, tests différentiels | PARTIEL (=, progrès) | voie rapide vs référence : `perf/diff_engine.py --snaphash` (snapshot complet à chaque décision) IDENTIQUE sur Britannia:100, Europe:20, World:100, Africa:20:compact (vérifiés personnellement) + 14 parties longues rapportées par le sous-agent ; `adapter/scripts/ticks_check.mts` ≈ 9,9 M appels `attackLogic` bit à bit (rapporté, non refait) ; empreinte du code moteur vérifiée au démarrage | MIRV/eau exercés seulement par frappes scriptées ; injection `mirv` non détectée au niveau trajectoire ; aucune trajectoire PPO comparée ; Linux/CPU seulement | identité sur MIRV lancés en jeu, eau en configuration normale, restauration pendant MIRV, Windows ; golden replays versionnés rejoués en CI |
| 11 | Inventaire des mécaniques | **PARTIEL (PASS → PARTIEL) ; registre généré : PASS** | `registry/mechanics.json`, `registry/engine_audit.json`, `registry/coverage_v2.md`, `docs/AUDIT_ACTIONS.md` (30/30 types jouables) | la matrice par mécanique disponibilité→sélection→exécution→effet→valeur (`docs/MECHANICS_MATRIX.md`, acceptée STR-002) **n'existe pas** ; professeur : 11/32 types utilisés (`benchmarks/coverage_teacher.json`) | matrice par mécanique avec mesure de compétence, affichée dans l'interface |
| 12 | Géographie, placement | PARTIEL (=) | bug du descripteur de spawn trouvé/corrigé (`OFSI_SPAWNFEAT=share`) : masse max 30/30 en glouton, y compris Asia hors entraînement (`benchmarks/spawn_share_e00_sg_n30.json`) ; obs v4 (grille proportionnelle, vues régionale/locale) opt-in, `test_obs_v4.py` 27/27 | sondes : continents/position NON décodés mieux qu'un réseau aléatoire (R² ≤ 0,36) ; World n'utilise que 16/32 lignes de grille ; « masse max » ≠ qualité locale du spawn (STR-051) ; **v4 n'est PAS une base géographique pour le spawn** : `ctx["v4"]` n'est calculé que hors phase d'apparition (`ofsi/rl2/env2.py:124`, docstring de `_v4_extend` dans `space.py`) → vues et jetons navals NULS au moment du choix ; la tête de spawn ne voit que (x/W, y/H) et la masse continentale du candidat (audit E1/E3) ; au tick 1 aucun joueur n'est visible (STR-089/090 lot 1) | spawn évalué par rollouts multi-candidats (STR-045) ; obs v4 entraînée et comparée par ablation ; généralisation sur cartes réservées |
| 13 | Troupes, expansion, combat | PARTIEL (=) | v5 (dimensionnement des troupes) > v2 en survie, p = 8,8e-5 ; Neural Lab : réaction à une attaque massive CAUSAL LOCAL mais minuscule (KL ≈ 1e-3 ; réinjection moteur négative 4/40 vs 3/40) | aucune maîtrise du réseau démontrée ; morts précoces (R2) | survie/victoire du réseau ≥ v5 sur protocole pré-enregistré ; scénarios « remonter un désavantage / gérer une avance » |
| 14 | Économie et or | PARTIEL (=) | ledgers (PROXYS, STR-035/036) ; observation `self` (or, revenus) | aucune mesure de compétence économique ; déficit de constructions non expliqué (fréquences reproduites aux états de validation) | scénarios économiques dédiés, mesures appariées |
| 15 | Constructions, améliorations | PARTIEL (=) | professeur v6 (placement intérieur déterministe) = v5 (survie 25 vs 26, victoires 10 vs 10, horizon 1000 ; `benchmarks/sel_teacher6_interior_n30.json`) | emplacements du professeur tirés au hasard (`rng.choice`) : rien à imiter ; une seule règle testée | signal de placement autre que l'imitation (valeur de tuile, recherche, RL) mesuré en parties |
| 16 | Marine et bateaux | PARTIEL (=) | suivi des transports `OFSI_NAVAL_TRACK` (arrivé/coulé/annulé, clés additives) ; inventaire naval `ofsi/rl2/naval_inventory.py` ; **escorte EXPRIMABLE en opt-in** : type `MOVE_WARSHIPS_N` + domaine `warship_dst` (`ofsi/rl2/space.py:22-27`, `adapter/escort.mts`, `OFSI_OBS=v4 OFSI_ESCORT=1`), niveau réel = **exécutable** : `test_escort.py game` rejoué le 2026-12-07 : masque d'escorte exact, 28/28 ordres acceptés par le moteur (oracle patrouille) | **0 construction et 0 déplacement de navire de guerre** chez tous les agents imités/modèles ; aucun réseau entraîné ni évalué avec l'escorte (niveau (a) exécutable seulement, ni (b) utilisé ni (c) utile) ; « accepté » = compteur de transports, aucune arrivée mesurée en partie évaluée ; ledger : ordres de déplacement écrasés n'étaient pas distingués (corrigé le 2026-12-07, `test_ledger_moves.py`) | collecte + entraînement v4+escorte, spécialiste d'invasion (plan `PLAN_VISION_ET_INVASION.md`), mesure P(escorte | danger) − P(escorte | pas de danger) sur parties pré-enregistrées |
| 17 | Commerce et logistique | PARTIEL (=) | scénarios : commerce maritime 5,08 M or, trains 510 000 (`skills_full`) | aucun agent n'utilise l'embargo utilement (profil economist : territoire −0,214 [−0,403 ; −0,024]) | scénarios de commerce et mesure de compétence |
| 18 | Diplomatie et multi-agent | PARTIEL (=) | adaptation de l'acceptation d'alliance (§30) ; profil diplomat : tendance négative | DAgger2 e05 sur-demande des alliances (28,2 % des actions exécutées vs 15,1 % pour v5, proxy du ledger) ; pas de graphe de relations appris | compétence diplomatique mesurée en parties |
| 19 | Défenses et armements virtuels | PARTIEL (=) | profil nuclear : 29/29 bombes Atom acceptées, survie 14 → 14 (p = 1) ; scénarios SAM/H/MIRV PASS | ledger e05 : aucune ligne navire de guerre/SAM/H/MIRV ; maîtrise non démontrée | scénarios d'usage pertinent + mesures appariées |
| 20 | Observations et actions | **PARTIEL (PASS → PARTIEL)** | `space.py` 32 types + pointeurs, masques exacts ; obs v3 (64 joueurs + agrégat, `test_obs_v3.py` 6/6) ; obs v4 opt-in (garde-fous `arch`, démarrage à chaud v3→v4 à sorties identiques) | défauts DÉCOUVERTS depuis le PASS : descripteur de spawn invisible (corrigé) ; grille du spawn qui fuyait (corrigé) ; aucune unité adverse observée en v3 (`adapter/state2.mts`, `me.units()` ; v4 opt-in : jetons navals visibles) ; identité de l'attaquant jetée ; destinations des navires réduites à 8 points près de mes côtes en v3 (v4+escorte : 16 destinations `warship_dst`, opt-in) ; **masques non exacts en legacy** : `ATTACK_NEUTRAL` légal sur les troupes seules (ordres nuls sans terre neutre adjacente, STR-002/085) et `DELETE_UNIT` sans cooldown ni « sur terre » — masques exacts disponibles en OPT-IN `OFSI_MASKFIX=1` (défaut OFF), vérifiés par oracle moteur (`ofsi/rl2/test_maskfix.py` : 0 écart sur 195 décisions et 49 suppressions, une carte) ; compteur `mask_viol_param` séparé (STR-082) | obs v4 (unités visibles) entraînée et validée ; escorte entraînée ; masques exacts évalués en apparié (pré-enregistrement) avant d'en faire le défaut ; contrat d'observation versionné complet (STR-047, partiel) |
| 21 | Architecture multi-compétences | PARTIEL (=) | `PolicyV2` configurable ; capacité 6,8 M n'aide pas (`benchmarks/capacity_*.json`) ; Neural Lab : goulot structurel (le décodeur ne lit qu'un vecteur `ctx` de 128) ; obs v4 ≈ 2–2,6× le CPU de v3 (micro-banc) | aucun module spécialisé comparé ; ablations d'architecture non faites | ablations (monolithique vs têtes/experts) mesurées en parties |
| 22 | Préentraînement | PARTIEL (=) | DAgger2 : e05 6/30 → e08 16/30 → e11 18/30 survivants (horizon 1000) ; BC-spawn ; données de spawn (STR-048, `test_str048_spawn.py` 12/12) | la loss ne prédit pas la force ; aucune méthode ne dépasse v5 | une méthode de préentraînement qui dépasse l'imitation, démontrée en parties |
| 23 | Modèle du monde, contrefactuels | PARTIEL (=) | `counterfactual_at.py` (portes) ; campagne d'échange : v5 ne décide que le spawn (K=1) → dagger3 passe de 5/30 à 13/30 victoires (p = 0,039, EXPLORATOIRE) ; Scenario Forge | `WorldHead` non utilisé pour planifier ; modèle action-conditionné différé (STR-021) | prédictions du modèle du monde mesurées par horizon et utilisées en planification à budget égal vs moteur exact |
| 24 | Modèle des adversaires | PARTIEL (=) | `oppmodel.py`, AUC 0,81–0,95 (`benchmarks/oppmodel*.json`) | non branché sur la politique ; un seul professeur | gain de jeu mesuré une fois branché |
| 25 | Planification / recherche | PARTIEL (=, **réserve ajoutée**) | `planner.py`/`HierPlanner`, `test_planner.py` 8/8 ; ancien résultat « professeur faible 2/24 → 9/24, p = 0,016 » | **ces résultats sont ENTACHÉS** : le planificateur restaurait `grid_at` sans `grid` (STR-015, corrigé) → à refaire avant d'être cités ; sur parties réelles : 8 changements d'action / 321 recherches, aucun effet (`benchmarks/planner_hier_b2500.json`, lui aussi entaché) | réexécution après correctif ; recherche qui ajoute de la force au meilleur agent à budget mesuré |
| 26 | Agents de référence, professeurs | PASS pour les références INTERNES figées (=) ; agents publics : NON FAIT | v5 (référence gelée), v2, aléatoire 0/48 ; difficultés officielles Easy/Medium/Hard/Impossible | professeurs spécialisés (v4) neutres ou nuisibles (`benchmarks/t4prof_*.json`) ; aucun agent public | agents publics intégrés ; professeurs par mécanique utiles |
| 27 | Curriculum adaptatif | PARTIEL (=) | `RealCurriculum` | progresse sur la SURVIE, pas la victoire (STR-055, vérifié dans `realistic.py`) ; jamais démontré utile | comparaison fixe/uniforme/adaptatif à budget égal |
| 28 | Arène, self-play | PARTIEL (=, **réserve ajoutée**) | `league_v2.json`, auto-jeu `sp_*` (p = 0,91) | résultats de ligue antérieurs à STR-010 **non reproductibles entre processus** (graine `hash()` salée) ; self-play/ligue non rebranchés sur obs v3 | ligue v3 à l'échelle avec gain mesuré |
| 29 | Apprentissage par renforcement | PARTIEL (=) | horizon 2500, 30 paires : PPO d3 8/30 (vs v5 p = 0,019 ; vs dagger3 8 vs 5, p = 0,45), PPO d3b 6/30 (p = 0,0023) (`benchmarks/long_ppo_d3{,b}_n30.json`) ; graines moteur uniques (STR-042) ; façonnage actualisé en option (STR-043, `test_shaping.py` 5/5) | un run par recette, 40 k décisions ; trois changements confondus dans d3b ; runs passés avec graines moteur dupliquées | un RL qui dépasse son initialisation ET v5, plusieurs graines d'entraînement |
| 30 | Apprentissage en temps réel | PARTIEL (=) | `ofsi/adapt.py`, 5 449 demandes d'alliance, Brier 0,169 → 0,055 en cours de partie | une seule tâche ; effet sur la victoire non mesuré | adaptation mesurée sur la force de jeu |
| 31 | Mémoire et données | PARTIEL (=) | schéma 2 (src, x_*), `dataset_check.py` ; agrégat it4 = 152 816 décisions | collectes passées : graines moteur `w00000001…` quelle que soit `--seed` (corrigé pour les futures, `collect_v2.py`) ; pas de replay buffer priorisé | stockage priorisé/dédupliqué, splits versionnés |
| 32 | Analyse des défaites | PARTIEL (=) | contrefactuel STR-004 ; campagne d'échange (écart concentré sur le spawn) ; diagnostic des 10 morts de e05 (ledger/fin_trace, non rejoués) | diagnostic contrefactuel apparié des morts précoces **interrompu** (redémarrage 2026-12-03) | correctif issu d'une analyse, réentraîné, amélioration vérifiée sans régression |
| 33 | Découverte stratégique | PARTIEL (=) | évolution v2 : 77/192 vs 83/192, p = 0,57 | aucune stratégie meilleure | — |
| 34 | Optimisation automatique | PARTIEL (=) | `ofsi/autotune.py` (nombre de moteurs) | n'optimise ni architecture ni hyperparamètres | recherche automatique d'hyperparamètres à critère reproductible |
| 35 | Ordonnanceur de ressources | PARTIEL (=) | `ofsi/scheduler.py`, `test_scheduler.py` 8/8 | non câblé ; audit STR-066 : levier = ordonnancement (barrière par pas, `vecenv2.py`) | câblage + collecte asynchrone mesurée |
| 36 | GPT facultatif | PASS (absent par choix) (=) | aucune dépendance LLM à l'exécution | les audits ChatGPT (STR) et sous-agents servent au développement, pas au produit | — |
| 37 | Tableau de bord, données réelles | PARTIEL (=) | `ofsi/results_board.py` (7/7, loopback, liste blanche, résultats négatifs en tête) ; `ofsi/test_dashboard_ui.js` 8/8 | `/api/hardware` : GPU codé en dur (audit) ; non vérifié dans un vrai navigateur ni sous Windows | tests UI des boutons + matériel mesuré |
| 38 | Observer, rejouer | PARTIEL (=) | visualiseur corrigé pour la voie rapide (`ofsi/viewer/test_viewer_fast.py`) | UI navigateur non testée ; rendu grossier | visualiseur testé sous navigateur avec unités/événements |
| 39 | Arène manuelle, UX un clic | PARTIEL (=) | `play.py`, lanceur | audit UX : « l'exigence UX de MISSION.txt n'est PAS remplie » | parcours un clic testé de bout en bout (Windows) |
| 40 | Persistance, robustesse | PARTIEL (=) | checkpoints SHA-256 ; reprise d'évaluation à manifeste (`test_eval_resume.py` 4/4) ; reprise PPO à référence archivée (`test_ppo_ref.py` 9/9) | `pretrain.py` sans reprise : 3 époques perdues au redémarrage du 2026-12-03 ; reprise PPO non identique bit à bit | reprise exacte de tous les entraînements, test de crash/reprise démontré |
| 41 | Protocole scientifique | PARTIEL (=, progrès) | `ofsi/rl2/power.py` (+ `test_power.py`, 22 PASS) ; `docs/PROTOCOLE_COMPARAISON.md` (séquentiel exact, Holm, non-infériorité) ; correction STR-073 | **aucune expérience encore conduite avec ce protocole** ; criblages à 30 paires ; non-infériorité et bootstrap apparié continu non implémentés | un pré-enregistrement JSON committé + run à `n_stable` paires + rapport §10 du protocole |
| 42 | Champion, plateaux | PARTIEL (=) | champion de fait = professeur v5 (scripté) ; plateau 12/30 mesuré (e07 = e11) | aucun champion neuronal | promotion d'un réseau sur critère statistique crédible |
| 43 | Orchestration autonome | PARTIEL (=) | `ofsi/orchestrator.py`, `test_orchestrator.py` 7/7 | les campagnes actuelles sont enchaînées à la main (`perf/*.sh`) | boucle autonome exécutée à budget réel sur cartes réelles |
| 45 | Notifications, rapport | PARTIEL (=) | `ofsi/notify.py` 15/15 ; `docs/RAPPORT_ETAT_2026-12-02.md` (rédigé à la main) | toast Windows non testé ; rapport automatique complet non vérifié | rapport généré automatiquement et vérifié |
| 46 | Livrables | PARTIEL (=) | README, DEVELOPER, JOURNAL, PROOF_MATRIX | voir lignes ci-dessus | — |
| 47 | Représentativité | PARTIEL (=) | cartes officielles (`registry/maps_official.json`, 148) ; World complet 0/18 ; sélection Europe/NorthAmerica/Asia × 20/100 bots | 200–400 bots très peu ; par cellule, l'écart e05/v5 est concentré sur NorthAmerica (victoires v5 7/10, e05 1/10, e07 1/10, e11 0/10 — comptes descriptifs recalculés depuis les JSON, aucun test) | évaluation par carte/difficulté/population sur cartes et graines inédites, dont 200–400 bots |
| 48 | Données à grande échelle | PARTIEL (=) | 152 816 décisions dans l'agrégat it4 | loin de 10⁵ parties ; contribution des modules non démontrée | volume + couverture mesurés et contribution de chaque module démontrée |
| 49 | Dashboard connecté au moteur | PARTIEL (=) | `ofsi/viewer/` (cohérence 21 vérifications) | ZIP Windows CPU/CUDA non testés sur matériel | test réel Windows CPU et CUDA |
| 50 | Grandes parties et matériel | PARTIEL ; multi-machines BLOQUÉ | voie rapide (§7) ; coordinateur en ligne | PC (worker) bloqué par la release signée ; GPU inutilisé | worker PC opérationnel, mesures World à population réaliste |

### 1.1 Nouveaux chantiers depuis le 2026-11-26 (rattachement aux exigences)
| Chantier | § | État | Preuve | Limite principale |
|---|---|---|---|---|
| Voie rapide `OFSI_FAST` (STR-060 + view + boat + ghost) | 7, 10 | activée par défaut, identité vérifiée sur scénarios | `perf/diff_engine.py --selftest --snaphash` 8/8 ; JOURNAL 2026-12-02 | MIRV/eau/restore non couverts ; viewer incompatible avec `view` (contourné, §38) |
| `OFSI_TICKS` (clusters, attack, mirv, border) | 7, 10 | activé avec `OFSI_FAST` | `perf/results_ticks/` ; `perf/ticks_replay_diff.sh` | `mirv` non détecté au niveau trajectoire ; MIRV/eau seulement scriptés |
| `OFSI_FASTINF` / `OFSI_PACKENC=1` | 7 | activés par défaut | `ofsi/rl2/test_fastinf.py` 10/10 (bit à bit) | ≈ 0 gain sur grandes cartes/PPO ; PACKENC=2 et threads d'inférence OFF (non identiques) |
| Provenance perf du manifeste (STR-063/065) | 9 | implémentée partiellement | `ofsi/rl2/test_perf_provenance.py` | natif demandé/chargé/échec non distingué |
| Observation v4 + suivi des transports + escorte | 12, 16, 20 | opt-in, jamais entraînée | `ofsi/rl2/test_obs_v4.py` 27/27 ; `ofsi/rl2/test_escort.py game` 5/5 (rejoué 2026-12-07) | nouvelle collecte nécessaire ; escorte implémentée (exécutable) mais jamais entraînée ; v4 nulle à la phase d'apparition |
| Audit de vision / plan invasion | 12, 16, 20, 21 | rapport + sondages | `docs/PLAN_VISION_ET_INVASION.md`, `benchmarks/probe_vision_val1200.json` | un checkpoint, sondes indicatives sans IC |
| Neural Lab (STR-071/072) | 21, 22, 32 | pilote livré | `docs/NEURAL_LAB_PLAN.md`, `reports/neural_lab/pilot_menace_reserve_v1.json` ; 25 tests rejoués sans moteur (34/34 avec moteur rapportés par le sous-agent) | 1 carte, 1 checkpoint ; « espace stratégique partagé » = HYPOTHÈSE ; aucune mesure de force |
| Outil de puissance exacte + protocole (STR-062/070) | 41 | outil testé, protocole proposé | `ofsi/rl2/power.py`, `docs/PROTOCOLE_COMPARAISON.md` | aucune expérience lancée avec lui |
| Correction STR-073 (horizons incohérents) | 41 | appliquée | `ofsi/rl2/test_compare_horizon.py` ; recalcul : e05 vs `long_v5` 9 vs 19, p = 0,0063 | anciennes comparaisons à `sel_v5_n30` (horizon 1000) valables seulement entre agents à horizon 1000 |
| Descripteur de spawn `share` + campagne d'échange | 12, 20, 23, 32 | mesuré | `benchmarks/switch*_n30.json`, `sel_spawn_*` | EXPLORATOIRE, confondants déclarés |
| Tableau de bord des résultats | 37 | intégré | `ofsi/test_results_board.py` 7/7 | navigateur/Windows non testés |
| Intégrité des évaluations / données de spawn | 9, 31 | intégrés | `test_eval_integrity.py` 7/7, `test_str048_spawn.py` 12/12 | aucune mesure de force |
| CI Windows (CRLF + shims) | 3 | correctif | JOURNAL 2026-12-02 | confirmation CI attendue |

### 1.2 Changements de statut (justifications)
| § | Avant | Après | Justification |
|---|---|---|---|
| 8 | PASS | PARTIEL | la preuve de 11-26 ne couvrait pas : restauration pendant un MIRV en vol (échoue, référence comprise, non investigué, JOURNAL 2026-12-02 STR-064) et grille Python non restaurée (STR-015) ; « analyse de défaites » toujours à l'échelle d'une poignée de cas |
| 11 | PASS | PARTIEL (registre PASS) | §11 exige une mesure de compétence par mécanique et sa matrice dans l'interface ; le livrable `docs/MECHANICS_MATRIX.md` accepté (STR-002) n'existe pas |
| 20 | PASS | PARTIEL | défauts découverts après le PASS : descripteur de spawn invisible (≈ 4e-7), fuite de grille au spawn, aucune unité adverse, identité de l'attaquant jetée, destinations navales réduites à 8 points (JOURNAL 2026-12-02 ; `PLAN_VISION_ET_INVASION.md` §1.1) |
| 25 | PARTIEL | PARTIEL + réserve | résultats du planificateur entachés (STR-015) : ne plus citer p = 0,016 sans cette réserve |
| 28 | PARTIEL | PARTIEL + réserve | STR-010 : reproductibilité inter-processus des anciens résultats de ligue invalide |
| 44 (bannière) | taux Easy 96 % / Medium 37–42 % / Hard 2–6 % | retirés | protocole à 12 bots sur petites cartes (bug `make_specs`, annoncé « 8/12 ») : STR-006, non comparables aux évaluations représentatives |

---

## 2. Jalons §44 (niveau atteint, sans embellissement)
0 PASS · 1 PASS (Linux cloud ; Windows PARTIEL, CUDA non validé pour le produit actuel) · 2 PASS · 3 PASS (fidélité + débit mesurés ; voie rapide à identité sur scénarios, non prouvée en général) · 4 PARTIEL (arène/références internes ; ligue non rebranchée sur v3 ; aucun agent public) · 5 PASS (réseaux fonctionnels, masques exacts ; défauts d'observation découverts et en partie corrigés, voir §20) ·
**6 NON DÉMONTRÉ** : l'apprentissage neuronal progresse à l'intérieur de sa famille (DAgger2 e05 → e11 : 6/30 → 18/30 survivants à horizon 1000 ; correction du spawn : 5/30 → 12/30 victoires, p = 0,039 EXPLORATOIRE) mais **aucun réseau ni RL ne dépasse le professeur** (meilleur : 12/30 contre v5 19/30 ; dernier évalué, e05 it1 : 9/30, p = 0,0063 EXPLORATOIRE) · 7 PARTIEL (reprise partielle ; deux redémarrages ont coûté du calcul) · 8 PARTIEL (mécaniques exécutables, maîtrise non mesurée) · 9 NON · 10 NON.

Cibles §44 (>99 % Easy, >98 % Medium, >95 % Hard en duels comparables) : **non mesurées sur le protocole représentatif actuel** (FFA, 20/100 bots, Medium seulement) ; les taux anciens sur petites cartes ne sont plus cités (voir 1.2).

## 3. Contradictions et corrections relevées entre sources (2026-12-03)
1. **e05 vs v5** : l'entrée JOURNAL « BC spawn it1 e05 » comparait à `sel_v5_n30.json` (horizon 1000, v5 10/30, « victoire 9 vs 10, p = 1 ») ; corrigée par STR-073 : référence de même horizon `long_v5_n30.json` → 19/30, p = 0,0063. Recalcul depuis les JSON : CONFIRMÉ (b = 1, c = 11). Le verdict « p = 1 » est retiré.
2. **Voies d'exécution différentes** : e05 a tourné avec `OFSI_FAST=1`, `OFSI_TICKS=1` (manifeste), `long_v5` sans provenance perf (voie de référence, avant activation) ; la comparaison est inter-voies (identité vérifiée sur scénarios seulement).
3. **Planificateur (§25)** : l'ancienne matrice citait « p = 0,016 » sans réserve alors que le JOURNAL (STR-015) déclare ces résultats ENTACHÉS (grille non restaurée).
4. **Ligue (§28)** : l'ancienne matrice citait `league_v2.json` sans la réserve STR-010 (graine dépendante de `PYTHONHASHSEED`).
5. **Bannière §44 de l'ancienne matrice** (Medium ≈ 37–42 %, Hard ≈ 2–6 %, Easy 96 %) : issue du protocole à 12 bots sur petites cartes ; le JOURNAL (STR-006, audit du 2026-12-01) la déclare non comparable.
6. **Matériel** : MISSION.txt annonce une RTX 3060 Laptop ; le JOURNAL (2026-11-25) a mesuré une **RTX 3050 6 Go** ; `docs/RAPPORT_ETAT_2026-12-02.md` évoque un PC « i7-10700, RTX 5060 » sans mesure correspondante trouvée dans le JOURNAL. Trois machines différentes ; seule la RTX 3050 a des mesures.
7. **Débit de la voie rapide** (Onion, 4 moteurs) : sous-agent 147,0 → 254,5 déc/s (+73 %), remesure personnelle 134,9 → 226,4 déc/s (+68 %). Pas contradictoires (deux mesures, charges différentes), mais les résultats bruts de la remesure sont dans `perf/out/` (ignoré par git) : non rejouables depuis le dépôt.
8. **Notes STR** : `docs/RAPPORT_ETAT_2026-12-02.md` écrit « aucune validée expérimentalement » (portée STR-001…044) ; `docs/strategy_notes_state.json` marque depuis **STR-046 `validee_experimentalement`** (test moteur différentiel). Chronologiquement cohérent ; le rapport est simplement antérieur.
9. **Rapport d'audit perf STR-066** cité par le JOURNAL (`docs/AUDIT_PERF_INDEPENDANT.md`, commit 16371d1) : **absent de cette branche** (il vit dans le worktree du sous-agent).
10. **Tests Neural Lab** : 34/34 avec moteur rapportés par le sous-agent ; 25 rejoués personnellement sans moteur. Pas une contradiction, mais seuls les 25 sont vérifiés indépendamment.
11. **(2026-12-07) Escorte** : §16/§20/R7 disaient « escorte NON exprimable » alors que `MOVE_WARSHIPS_N` existe et est testé (opt-in v4) : corrigé en « exprimable en opt-in, exécutable, jamais entraînée ». Les évaluations (toutes en v3) ne l'exprimaient effectivement pas.
12. **(2026-12-07) v4 au spawn** : §12 présentait v4 comme base géographique ; or le contexte v4 est absent pendant la phase d'apparition (vues nulles) : corrigé.
13. **(2026-12-07) Numéros de ligne** : les citations `space.py:209` (JOURNAL 2026-12-05) visent la docstring de `_v4_extend`, décalée depuis par l'ajout de `param_violation`/`MASKFIX` (contenu inchangé) ; `space.py:22-27` (escorte) est inchangé. Les preuves vérifiées par machine utilisent désormais un SYMBOLE en plus des lignes (`docs/str_subreq.json`).

## 4. Priorités déduites de la matrice (ordre proposé, non engagé)
1. R2/R1 : diagnostic apparié des morts précoces (relancer le travail perdu) avant tout nouvel entraînement ; terminer l'évaluation de e08 (étiquetée « interrompu à 8/12 »).
2. R6 : réévaluer v5 sur la voie rapide (mêmes 30 graines) pour supprimer la comparaison inter-voies, ou figer `OFSI_FAST=0` pour les comparaisons de force.
3. §41 : premier pré-enregistrement réel (bloc de graines neuf, `n_stable`, plan séquentiel) dès qu'un candidat atteint au moins la tendance de v5 en criblage.
4. §20/§16 : obs v4 entraînée avec ablations (unités adverses visibles), action d'escorte.
5. R4/R8 : release signée du worker (PC/GPU) et exécution du job `validate-nvidia` — actions du propriétaire.
6. §25/§28 : réexécuter planificateur et ligue après les correctifs STR-015/STR-010 avant de les citer.

## Mise à jour 2026-12-08 (05:30 UTC)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| E1 (décodage apparition it3) | NON CONFIRMÉE (survie +9,0 pts, Holm 0,079) | `reports/e1e3/verdict_e1e3.json` | argmax conservé |
| E3 (jeu it3 vs v5 à apparition imposée) | CONFIRMÉE, v5 meilleur (survie −12,7 pts, Holm 0,00037) | idem | déficit APRÈS apparition → E2 |
| Référence publique P1 (v5 > v19b réimpl.) | CONFIRMÉE (+37,4 pts victoires, Holm 1,6e-30) | `reports/ref_publique_verdict.json`, plan SHA d12872b4 | réimplémentation, 1,31 action masquée/décision ; écart concentré en S-ofsi (hors distribution de v19b) ; S-ref : +7,8 pts descriptif |
| Référence publique P2 (it2b > v19b réimpl.) | CONFIRMÉE (+30,4 pts, Holm 4,1e-25) | idem | mêmes réserves |
| Garde-fou « actions nulles » | défaut de conception (0 par construction) | `ofsi/ext/alphafront.py:381-392` | à remplacer par un seuil `ref_allowed_ours_not`/décision dans les plans futurs |
| Autres références publiques (djmango ppo_v11) | NON comparée | `docs/FAISABILITE_REFERENCES_PUBLIQUES.md` | runtime Rust/libtorch requis, code sans licence |

## Mise à jour 2026-12-09 (12:20 UTC) — E2 (bloc 92 M, plan 52ea9fa7, amendements A1 et A2)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| E2 primaire (`hold` > v5, victoires) | **NON CONFIRMÉE** (−1,94 pt, IC95 [−6,97 ; +3,10], p = 0,52) | `reports/e2/verdict.json`, bruts `reports/e2/{ctrl,hold,hold_rest}.json*` | résultat négatif consigné ; hétérogénéité NorthAmerica/Europe descriptive seulement |
| E2 secondaire (`sam` > `hold`, budget égal) | **CONFIRMÉE** (+7,5 pts, IC95 [+2,56 ; +12,39], Holm 0,0081) | idem + `reports/e2/{sam,sam_rest}.json*` | `sam` vs v5 NON testé (+5,6 pts descriptif) : confirmation sur bloc neuf requise avant adoption |
| E2 survie `hold` vs v5 | non rejetée (−1,11 pt, Holm 0,34) | idem | — |
| Déterminisme des bras E2 | PASS (80/80 graines non déclenchées identiques au témoin, par bras) | `pair_arm_complet` (A2) | défaut de configuration du témoin (seuil fantôme 0,40) attrapé par le vérificateur et corrigé par A2 avant lecture |
| Télémétrie de progression (STR-097) | implémentée, consultable sur 4 contrôles consécutifs | `reports/e2_telemetrie/` | aveugle par construction (présence de `error` et graine seulement) |

## Mise à jour 2026-12-10 (01:45 UTC) — Porte G2 perception (bloc 93 M, plan fea997f2, addendum 2)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| G2 tête sv5 (C) vs même tête sans sv5 (A), victoires | **ZONE INTERMÉDIAIRE** (+1,48 pt, IC95 [−4,88 ; +7,83]) | `reports/perception_g2/decision_g2.json`, bruts `g2_{C,A}.json*` | criblage exploratoire, p descriptifs ; G3 non lancé (règle figée) |
| G2 survie | C **inférieur** en descriptif (−9,63 pts, IC95 [−15,51 ; −3,76]) | idem | non confirmatoire ; pire cellule World-100 −17,8 pts |
| Identité technique / contrôles A2 | PASS (A×2 identique sur 10 graines ; aucun REFUS de `g2_decision.py`) | `reports/perception_g2/{ident_a1,ident_a2}.json`, `pipeline.log` | — |
| Perception (§ modèle du monde / apparition) | **non démontrée** : pas d'apport de sv5 à l'apparition | idem | piste en attente d'un diagnostic hors ligne et d'un plan neuf |

## Mise à jour 2026-12-12 (04:55 UTC) — E4 confirmation `sam` vs v5 (bloc 96 M, plan 34985e1d)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| Règle `sam` > v5, victoires (pré-enregistré, confirmatoire) | **CONFIRMÉ** (+6,67 pts, IC95 [+3,76 ; +9,56], p = 9,4e-6, 1 080 paires) | `reports/e4/verdict.json`, bruts `reports/e4/{ctrl,sam}.json*` | gain porté par l'Europe ; NorthAmerica non démontré (74/58, p = 0,19, descriptif) |
| Survie `sam` vs v5 | non rejeté (−0,46 pt, IC95 [−1,39 ; +0,45]) | idem | innocuité non démontrée |
| Intégrité du run (recyclages, code gelé, appariement) | PASS (contradicteur indépendant, vérifications renforcées propres) | `docs/CHALLENGES.md`, `docs/JOURNAL.md` 2026-12-12 | contrôles du script à renforcer pour les prochains plans |
| Progression neuronale / références publiques | **non concernées par E4** | — | `sam` est une règle scriptée du professeur |

## Mise à jour 2026-12-14 (02:20 UTC) — E5 règle « pression » ajoutée à `sam` (bloc 97 M, plan 13caa3fc)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| `sam_pression` > `sam`, victoires NorthAmerica (pré-enregistré, confirmatoire) | **CONFIRMÉ** (+7,96 pts, IC95 [+4,89 ; +11,02], p = 5,5e-7, 1 080 paires ; 20 bots 97/55, 100 bots 92/48) | `reports/e5/verdict.json`, bruts `reports/e5/{ctrl,pression}.json*` | NorthAmerica seulement ; Europe/Asia/World non testés |
| Survie `sam_pression` vs `sam` | **DÉGRADÉE** (−1,57 pt, IC95 [−2,73 ; −0,45], p = 0,0076, rejet Holm) | idem | coût surtout à 100 bots ; la rupture d'alliance est suspecte (exploratoire) |
| Volet responsable (attaque / bateau / rupture) | **non démontré** | `docs/CHALLENGES.md` 2026-12-14 | sous-groupes post-traitement, exploratoires |
| Intégrité du run | PASS (contradicteur neuf, recalcul indépendant identique) | `docs/CHALLENGES.md`, `reports/e5/contradicteur/` | issues visibles dans `pipeline.log` (non consulté) ; bras non rejoué en identité |
| Progression neuronale / références publiques | **non concernées par E5** | — | règle scriptée du professeur |

## Mise à jour 2026-12-15 (17:45 UTC) — E6 ablation de la rupture d'alliance dans `sam_pression` (bloc 98 M, plan 386a743e)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| Victoires sans rupture vs complet (pré-enregistré, primaire bilatéral) | **NON CONFIRMÉ** (0,00 pt, IC95 Newcombe [−2,69 ; +2,69], McNemar exact p = 1,0 ; discordantes 110/110 ; 1 080 paires) | `reports/e6/verdict.json`, bruts `reports/e6/{complet,sans_rupture}.json*` | pas une égalité : puissance 0,28 pour 2 pts, effet détectable à 80 % ≈ 3,9 pts ; seuls des effets > ±2,7 pts sont exclus (estimation, pas un test d'équivalence) |
| Survie sans rupture vs complet (secondaire, Holm) | **NON CONFIRMÉ** (+0,46 pt, IC95 [−0,55 ; +1,49], p = p_holm = 0,46) | idem | puissance 0,45 pour 1 pt : un coût de la rupture de l'ordre de celui d'E5 n'est pas exclu |
| Décision (§ 3, fixée d'avance) | professeur NorthAmerica = `sam_pression` **complet** (rupture conservée) | `docs/PREREGISTRATION_E6.md` § 3 | — |
| Intégrité du run | PASS (contradicteur neuf, recalcul indépendant identique ; divergence entre bras si et seulement si rupture : 680/680 divergent, 400/400 sans rupture identiques ; identité 2×2 déterministe ; reprises après 2 recyclages sans doublon) | `docs/CHALLENGES.md` 2026-12-15, `reports/e6/contradicteur/` | `pipeline.log` incomplet autour des recyclages (tampon), unicité établie sur les données ; effet moteur de la rupture vérifié par le registre de l'agent seulement |
| Progression neuronale / références publiques | **non concernées par E6** | — | règle scriptée du professeur |

## Mise à jour 2026-12-17 (14:00 UTC) — D1 distillation it4 vs it3 (bloc 99 M, plan d4f48028, amendements 1 à 4 ter)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| Victoires it4 vs it3 (primaire, McNemar exact bilatéral) | **IT4_MEILLEUR** : 24,35 % contre 14,26 %, +10,09 pts, IC95 Newcombe [+6,76 ; +13,40], p = 4,6e-9 ; discordantes 227/118 ; 1 080 paires | `reports/d1/verdict.json`, bruts `benchmarks/d1_{it4,it3}_n1080.json` | une seule carte (NorthAmerica), horizon 2 500, contre les bots du jeu ; rien contre le professeur ni sur d'autres cartes |
| Survie it4 vs it3 (secondaire, Holm) | **NON CONFIRMÉ** : +1,57 pt, IC95 [−2,37 ; +5,51], p = p_holm = 0,46 | idem | pas une égalité ; la survie n'est pas dégradée de façon significative, donc pas de réserve au sens du § 5 |
| Même famille de machines (amendement 2, descriptif) | 602 paires cloud/cloud : +10,13 pts victoires, discordantes 123/62, p = 8,6e-6 ; survie +1,83 pt, p = 0,54 | recalcul depuis les bruts (`integrite.machine`) | descriptif ; affectation aux machines non aléatoire |
| Par machine réelle d'it3 (amendement 4, descriptif, CONFONDU) | 20 bots : it3 sur MSI 17,6 % (it4 mêmes graines 29,7 %), sur cloud 15,2 % (24,8 %) ; 100 bots : MSI 11,2 % (18,1 %), cloud 12,5 % (23,0 %) | idem | affectation non aléatoire, et dépend des plantages en 100 bots |
| Exécution (amendement 4) | it3 : 44 graines avec un échec avant succès (2 tâches `data`), machine finale MSI 478 / cloud 602 ; it4 : 0 échec, cloud 1 080 ; doublons fusionnés différents : 0 ; `_dup` : 0 | `reports/d1/publications_amendement4.json` | périphérique exact (CPU ou GPU) des parties MSI inconnu ; contexte CUDA observé sur les parties de 11:52 |
| Audit (amendement 2, 2 × 20 graines rejouées sur l autre machine) | FAIT : 15 identiques / 5 différents dans chaque sens (MSI → cloud et cloud → MSI) | `reports/d1/machines.md` | MSI ne reproduit pas toujours le cloud (GPU bf16 probable) ; verdict inchangé (règle fixée d avance) ; écart cloud/cloud seul +10,13 pts, p = 8,6e-6 |
| Contradicteur neuf | FAIT : la conclusion tient (recalcul identique ; interaction machine × bras −0,09 pt, IC [−6,8 ; +6,6]) | `docs/CHALLENGES.md` 2026-12-17 | réserves : matériel MSI différent (GPU bf16 probable), audit publié après le verdict, nombre de relances sous-estimé, provenance par partie incomplète |
| **Progression neuronale (règle § 5)** | **DÉMONTRÉE en NorthAmerica contre it3** : it4 devient le meilleur élève mesuré | ce tableau | ne dit rien contre le professeur `sam_pression` ni contre v5, ni sur d'autres cartes ; le critère MISSION « battre les références » reste NON ATTEINT |

## Mise à jour 2026-12-23 (09:30 UTC) — élèves contre v5 : D2, D2bis, S1

Chiffres recopiés des verdicts ; aucun statut d'intelligence passe à PASS. Cadre commun : carte NorthAmerica, 20 et 100 bots.

| Exigence / question | Mesure | Preuve | Statut |
|---|---|---|---|
| D2 : élève it4 > v5 (1 080 paires, bloc 83 M) | victoires −3,80 pts, p = 0,0500 ; survie −23,15 pts, p_holm = 1,4e-33 | `docs/CHALLENGES.md`, registre des résultats négatifs | **NÉGATIF** (survie pire) |
| D2bis : élève it5 > v5 (1 080 paires, bloc 84 M) | victoires +3,98 pts, p = 0,044 (fragile) ; survie −19,26 pts, p_holm = 3,1e-25 | idem | **NÉGATIF** (survie pire) |
| S1 : criblage OPEN (v5 ouvre, puis it5), 270 paires, bloc 85 M | victoires 104 contre 79 (+9,26 pts, p_holm = 0,048) ; survie 216 contre 237 (−7,78 pts, p_holm = 0,038) | `reports/s1/verdict.json`, bruts + SHA256SUMS | **AMBIGU** : criblage, jamais une preuve de supériorité |
| S1 : criblage GUARD (garde-fou v5), 270 paires, bloc 85 M | victoires 103 contre 79 (+8,89 pts, p_holm = 0,048) ; survie 206 contre 237 (−11,48 pts, p_holm = 0,0093) | idem | **ABANDON** |
| C1 : confirmation OPEN > v5 (1 080 paires, bloc 86 M) | victoires 403 contre 293 (**+10,19 pts** [6,54 ; 13,79], p = 6,1e-8) ; survie 861 contre 936 (**−6,94 pts** [−9,49 ; −4,41], p = 1,1e-7) | `reports/c1/verdict.json`, bruts + SHA256SUMS | **VICTOIRES_MAIS_SURVIE_PIRE** : gain de victoires confirmé, v5 **non battu** selon la règle ; hybride (31 % des décisions prises par v5), pas un progrès neuronal pur |
| it6 : entraînement sur 2 613 841 décisions | en cours ; la perte de validation ne prouve aucun gain en jeu | `docs/PREREGISTRATION_IT6.md` | **EN COURS** |

OPEN prend environ 31 % de ses décisions dans v5 (règles) : même confirmé, ce ne serait pas un progrès purement neuronal. **« Battre v5 » reste NON DÉMONTRÉ.**

## Mise à jour 2026-12-25 — S2 : it6 et OPEN6

| Exigence / question | Mesure | Preuve | Statut |
|---|---|---|---|
| it6 entraîné (2 613 841 décisions, 24 époques) | val_total 1,5126, qui ne prouve rien en jeu | `reports/it6/epoques.txt` | **FAIT** |
| S2 : criblage it6 contre v5, 270 paires, bloc 87 M | victoires 81 contre 78 (p = 0,84) ; survie 181 contre 237 (−20,74 pts, p_holm = 4,9e-7) | `reports/s2/verdict.json`, bruts + SHA256SUMS | **ABANDON** |
| S2 : progrès it6 > it5 | victoires 81 contre 75 (p = 0,64) ; survie 181 contre 193 (p = 0,32) | idem | **NON DÉMONTRÉ** |
| S2 : criblage OPEN6 (v5 ouvre, puis it6) contre v5 | victoires 108 contre 78 (+11,11 pts, p_holm = 0,036) ; survie 212 contre 237 (−9,26 pts, p_holm = 0,0088) | idem | **AMBIGU** : criblage, 30,9 % des décisions viennent de v5 |

**« Battre v5 » reste NON DÉMONTRÉ.**

## Mise à jour 2026-12-26 — S3 : ablation de l'ouverture d'it6

| Exigence / affirmation | Résultat mesuré | Preuve | Statut |
|---|---|---|---|
| S3 : le gain d'ouverture vient du lieu d'apparition (270 paires, bloc 88 M) | victoires K1 109 contre K0 79 (+11,11 pts, p_holm = 0,0475) ; K300 107 ; lecture APPARITION, stabilité 79 % | `reports/s3/verdict.json`, bruts + SHA256SUMS | **CRIBLAGE** : oriente S4, aucune supériorité |
| S3 : effet du lieu sur la survie | 201 contre 191 (p_holm = 0,755) | idem | **NON DÉMONTRÉ** |
| it6 a appris la règle d'apparition de v5 | 54 graines hors ligne : 100 % de la probabilité sur les candidats de masse maximale, entropie normalisée médiane 0,998 | `ops/s4/apparition_hors_ligne.py`, `reports/s4/apparition_hors_ligne.json` | **MESURÉ** (hors ligne) |

## Mise à jour 2026-12-27 — S4 : it6 tire son apparition

| Exigence / affirmation | Résultat mesuré | Preuve | Statut |
|---|---|---|---|
| Tirer l'apparition améliore les victoires d'it6 (540 paires, bloc 89 M) | 193 contre 173 (+3,70 pts, p = 0,208) | `reports/s4/verdict.json`, bruts + SHA256SUMS | **NON DÉMONTRÉ** |
| it6 avec tirage gagne plus que v5 | 193 contre 144 (+9,07 pts, Holm 0,0025) | idem | **MESURÉ**, analyse secondaire, à confirmer sur un bloc neuf |
| it6 avec tirage survit autant que v5 | 419 contre 456 (−6,85 pts, Holm 0,0073) | idem | **FAUX** : survie inférieure |
| Un réseau bat v5 selon la règle gelée | `bat_v5` = faux | idem | **NON ATTEINT** |

## Mise à jour 2026-12-30 — R1 puis R2 : v5 à réserve de défense doublée (F)

| Exigence / affirmation | Résultat mesuré | Preuve | Statut |
|---|---|---|---|
| R1 : criblage de deux réserves plus grandes (270 paires, bloc 200 M) | F : survie +9,63 pts, victoires −0,74 pt | `reports/r1/verdict.json`, bruts + SHA256SUMS | **CRIBLAGE** : F retenu |
| R2 : F survit plus que v5 (1 260 paires, bloc 201 M, NorthAmerica Medium) | 1165 contre 1097 (+5,40 pts, IC 95 % [3,06 ; 7,75]) | `reports/r2/verdict.json`, bruts + SHA256SUMS | **CONFIRMÉ** (règle gelée) |
| F ne perd pas plus de 5 pts de victoires | 364 contre 379 (−1,19 pt, IC 95 % [−4,69 ; 2,31]) | idem | **CONFIRMÉ de peu**, sur l'ensemble seulement ; une perte plus petite reste possible |
| F gagne plus que v5 | idem | idem | **NON DÉMONTRÉ** |

F est un bot à règles : ce n'est pas une progression neuronale. **« Un réseau bat v5 » reste NON ATTEINT.**

## Mise à jour 2027-01-01 (20:10 UTC) — P1, professeur à réserve 0,30 (bloc 202 M, plan 5f592e51)
| Élément | Statut | Preuve | Réserve |
|---|---|---|---|
| Bot à règles R (réserve 0,30) > v5, NorthAmerica Medium | **CONFIRMÉE** : victoires +11,33 pts [7,05 ; 15,56], survie +7,44 pts [4,45 ; 10,46] | `reports/p1/verdict.json`, `reports/p1/bruts` | bot à règles, **pas un réseau** ; une carte, une difficulté |
| R survit plus que le professeur actuel P | **CONFIRMÉE** : +7,11 pts [4,15 ; 10,09] | idem | condition la plus fragile (35 parties) |
| R gagne plus que P | NON DÉMONTRÉ : +1,89 pt [−2,52 ; 6,28] | idem | — |
| Identité de machine pendant P1 | ENTORSE : hôte changé au paquet 44 ; contrôle refait après coup, 12/12 parties identiques entre les deux hôtes | `reports/p1/sensibilite.json`, `reports/p1/identite2/resultat.json` | même décision sans le paquet 44 et sur les paquets 0–43 |
