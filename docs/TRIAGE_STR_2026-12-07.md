# Triage des notes STR ouvertes — 2026-12-07

Branche de travail : `worktree-agent-a7c835fc23cdab4fe` (basée sur `main-vl3jm6` @ cd9f45c). **Aucune partie d'évaluation lancée, aucune graine réservée consommée** (72–82 M, 90–93 M ; GiantWorldMap/Australia/MiddleEast intactes). Les tests moteur exécutés aujourd'hui utilisent des graines de test nommées (`maskfix-1`, `ledgermv-1`, `nstart-eng-1`, `maskviol-1`, `escgame1`) ou le bloc de développement 20 M (une partie de 3 décisions), sur Europe/FourIslands, avec `nice -n 19`. Le moteur principal n'a été lu qu'en lecture seule (moteur « fantôme » de liens symboliques dans le worktree, `osi/` = copie de l'adaptateur du worktree ; aucun fichier sous `vendor/` du dépôt principal n'a été écrit).

Rappels d'intégrité : « répondre » n'est pas « résolu » ; un test unitaire ou moteur valide un **correctif**, jamais une **capacité** ; « validee_experimentalement » exige une preuve expérimentale appariée (aucune n'est proposée ici).

Source des notes : blob `fe3205c7` (commit `49590d12`, `refs/notes_review/review/strategy-notes`), lu localement, jamais fusionné. État de départ : 62 notes ouvertes (23 acceptées, 21 partiellement acceptées, 18 différées).

Catégories : **(a)** applicable maintenant sans évaluation (correctif, instrumentation, test, outil, preuve) ; **(b)** exige une évaluation pré-enregistrée ; **(c)** bloquée (raison donnée) ; **(d)** à rejeter (en tout ou en partie), motifs donnés ; **dir.** = directive permanente du propriétaire (aucune action propre, statut conservé).

---

## 1. Correctifs appliqués aujourd'hui (catégorie a) et tests réellement exécutés

| # | Défaut vérifié d'abord dans le code | Correctif | Test exécuté (commande → résultat) | Commit |
|---|---|---|---|---|
| 1 | `space.py` activait `ATTACK_NEUTRAL` sur `troops > 2000` seul (STR-002/085) ; le moteur (`AttackExecution.init` → `refreshToConquer`, `toConquer.size() == 0` → `retreat()`) annule l'ordre sans terre neutre franchissable au contact | `adapter/state2.mts` : `self.neutralFront` (même test que `addNeighbors`) ; `space.py` : masque exact sous **`OFSI_MASKFIX=1` (défaut OFF, legacy strictement inchangé)** ; champ manquant → `RuntimeError` | `PYTHONPATH=. nice -n 19 python ofsi/rl2/test_maskfix.py` → `test_maskfix : OK` ; oracle moteur (attaque de 1 %, 1 tick) : neutralFront == acceptation sur **195 décisions, 0 écart** (3 positifs, 192 négatifs ; FourIslands compacte, overrides de test) | d560768 |
| 2 | `DELETE_UNIT` proposait navires en mer et ignorait le cooldown de 300 ticks (`DeleteUnitExecution.init` : territoire, terre, `canDeleteUnit`) | `delOk` par unité + `win.canDeleteUnit` sous `OFSI_MASKFIX=1` | même test → **49 tentatives, 0 écart** masque/oracle (38 navires en mer refusés, 7 structures acceptées, 4 refus de cooldown) | d560768 |
| 3 | Compteur `mask_viol_param` absent (STR-082, « non fait ») | `space.param_violation` ; compteur dans Session, MultiSession, `ppo2.integ_scan`, lignes `eval_big` (clé additive) | `python ofsi/rl2/test_mask_viol_param.py` → 2 PASS (EMOJI indice 10 → `mask_viol_param` 1 et `invalid_exec` 1) ; `test_eval_integrity.py` 7 ok (mis à jour pour la clé additive) ; `pytest test_zero_provenance.py` 15 passed | d0a830e |
| 4 | `compare_big` : `KeyError: 'survit'` sur ligne `error` (PROOF_MATRIX R9) | refus code 8 listant les graines ; `--allow-errors` exclut la **paire** des deux côtés ; code 9 si plus rien | `python ofsi/rl2/test_compare_errors.py` → PASS ; sortie **identique octet par octet** à l'ancienne version sur `sel75_v5`/`sel75_it2` et `sel78_it2b`/`sel78_it3` (`--mde 0.1`) ; `test_compare_horizon.py` PASS | b0ede88 |
| 5 | Ledger : `efficaces` (attaques) sans acceptation ; deux ordres de déplacement de navires dans une décision tous deux « acceptés » (le moteur applique le dernier) | clé additive `efficaces_acceptees` ; ordre écrasé jamais crédité (`ids_eff`) ; critère « navire encore commandé ET déplacé » (un critère « rapprochement » essayé : 10/28 faux négatifs, écarté) | `python ofsi/rl2/test_ledger_moves.py` → 154 ordres, oracle moteur (`warships_info`) 97 acceptés : **ancien critère 154 (57 faux positifs) → corrigé 101 (4 faux positifs, 0 faux négatif)**, ordres écrasés crédités 53/53 → 0/53 ; `test_escort.py game` 5/5 (MOVE_WARSHIPS_N ledger 28 = oracle 28) ; `test_ledger_attribution.py` 10 ok | f113638, b664920 |
| 6 | `realistic.HOLDOUT_MAPS` mêle cartes de développement déjà consommées (Asia, SouthAmerica) et confirmation finale ; `pipeline_real.py` évaluait **par défaut** les 3 cartes finales ; aucune garde dans `eval_big` | `ofsi/rl2/reserved.py` (constantes séparées `DEV_EVAL_MAPS`, `FINAL_RESERVED_MAPS`, bloc final 82 000 001–82 999 999, blocs pré-enregistrés informatifs) ; **`HOLDOUT_MAPS` NON modifié** (assertion d'égalité) ; `eval_big` refuse (code 10) cartes/graines finales sans `--final-confirmation` ; défaut `pipeline_real --eval-maps Asia,SouthAmerica` | `python ofsi/rl2/test_reserved.py` → 3 PASS (bornes exactes, refus avant tout moteur, dry-run sans carte finale) | 08eef47 |
| 7 | Hash du binaire natif absent quand `OFSI_NATIVE=1` sans chemin (`nat_default` calculé mais inutilisé) ; natif demandé/chargé/échec non distingué | hash du chemin par défaut, `native_requested_missing`, `native_handshake()` (commande `fastinfo` du daemon) ; ligne `eval_big` porte `native` si `OFSI_NATIVE=1` ; **manifeste par défaut inchangé** | `python ofsi/rl2/test_native_provenance.py` → 3 PASS (défaut inchangé, défaut absent/présent, reprise refusée ; handshake moteur : natif invalide → requested True, loaded False, erreur ; ligne eval_big) | d560768, a9d6aa7 |
| 8 | Test moteur dédié de self[19] absent (STR-085) | `ofsi/rl2/test_nstart_engine.py` (deux processus) | → Session **0,986** dans les deux processus ; MultiSession **0,986** corrigé, **73,0** legacy (n_start 1) ; provenance demandé/effectif distincte | 694bbf9 |
| 9 | `league.py` sans manifeste (STR-085) | `league_manifest()` (clé additive `manifeste`) | `python ofsi/rl2/test_league_manifest.py` → PASS (NSTART demandé/effectif distinct entre processus, SHA des agents) | d604a52 |
| 10 | STR-083 §D : pas de preuve par sous-exigence ni de péremption automatique | `docs/str_subreq.json` (18 sous-exigences, 8 notes) + `ofsi/proof_check.py` (schéma, fichier/lignes/**symbole**, commande+résultat, limites, preuves périmées par `git diff`, fraîcheur de PROOF_MATRIX, backlog) | `python ofsi/test_proof_check.py` → PASS (les 8 cas demandés par STR-083 + 6 gardes) ; `python ofsi/proof_check.py` → 0 erreur ; **PROOF_MATRIX PÉRIMÉE** (base 23ee51b, 216 commits, 133 fichiers ofsi/adapter modifiés) | 37379ec |
| 11 | PROOF_MATRIX §16/§20/R7 « escorte NON exprimable » ; §12 v4 présentée comme base géographique | réconciliation : escorte **exprimable en opt-in** (`space.py:22-27` `MOVE_WARSHIPS_N`, exécutable, jamais entraînée) ; v4 **nulle au spawn** (`ctx["v4"]` posé seulement hors phase d'apparition, `env2.py:124`) ; masques legacy non exacts ; R9 corrigé ; bandeau de péremption | `test_escort.py game` rejoué → 5/5 PASS (escorte : masque exact, 28/28 ordres acceptés par le moteur) | 83c3122 |

Tests de non-régression relancés : `test_perf_provenance` (2 PASS), `test_eval_resume` (ok), `test_nstart_provenance` (2 ok), `test_parammask` (OK), `test_seed_ns` (4 ok), `pytest test_decision_rules` 26, `test_h5_verdict` 6, `test_power` 22, `test_shaping` 5.

Limites communes : masques exacts **opt-in** (aucun effet de jeu mesuré) ; oracles sur une seule carte/graine (FourIslands compacte avec overrides de test `infiniteGold/instantBuild`, non représentative) ; le fait « 192/195 décisions sans terre neutre » ne vaut que pour cette mini-carte. Rien de ceci n'est un gain de force.

---

## 2. Tableau de triage (62 notes)

Preuves citées : fichier:ligne (au SHA de cette branche) ou rapport. « Vérifié » = relu dans le code ou un fichier de résultats aujourd'hui ; « JOURNAL » = repris de la réponse publiée, non re-mesuré.

| STR | État vérifié | Preuve | Décision | Prochaine action |
|---|---|---|---|---|
| 001 | v5 hérite de la sélection de cibles de v2 ; aucune règle « finir un pays » ; modules de règles écrits à la main mesurés nuisibles | JOURNAL 2026-12-03 (Academy : v3 complet 12 morts contre 1, v4 « all » survie 14→6/18, p = 0,021) | **(d) partiel** : rejet de la sous-partie « ajouter au professeur une règle écrite de finition/consolidation » ; reste (b) | conserver l'objectif comme compétence à apprendre (perception STR-090, E2) |
| 002 | masques ATTACK_NEUTRAL/DELETE_UNIT exacts livrés en opt-in et vérifiés par oracle ; audit continu des mécaniques partiel (`docs/MECHANICS_MATRIX.md`) | `adapter/state2.mts:19-23`, `ofsi/rl2/space.py:179,192`, `test_maskfix.py` ; `docs/str_subreq.json` STR-002.A–D | **(a) fait** pour les masques ; **(b)** pour leur effet | éval. appariée pré-enregistrée legacy vs MASKFIX (§3, priorité 2) ; extraire les 21 états cible_e08 comme fixtures |
| 005 | World complet évalué en descriptif (0/18, n = 6 par bras) | `benchmarks/worldfull_*_n6.json`, PROOF_MATRIX §0.2 | (b) | pilote pré-enregistré World Medium 20/100 bots, parties complètes, graines neuves |
| 006 | `RealCurriculum` progresse sur la survie, pas la victoire | `ofsi/rl2/realistic.py` (`report`) | (b) | comparaison fixe/uniforme/adaptatif à budget égal |
| 007 | eval_big rapporte victoire, survie, rang, `tuiles_hist` (pas 25), `tuiles_max_observees` ; pas de temps-jusqu'à-victoire censuré ni conversion d'avantage | `ofsi/rl2/eval_big.py` (ligne de résultat) | (a) non fait (outil hors ligne sur JSON existants possible) + (b) pour les variantes de récompense | script d'analyse hors ligne (aucune partie) sur sel75/sel78 |
| 008 | aucun prédicteur de risque calibré ; sondes Neural Lab : risque de mort AUC ≈ 0,94 mais pas mieux que les entrées brutes | `docs/NEURAL_LAB_RERUN.md` | (b) | après perception (STR-090) |
| 009 | spécialistes non entraînés ; Academy squelette (`ACTIVE_ALLOWED = False`) | `docs/ACADEMIE_PROFESSEURS.md` | (b) ; **fusion avec STR-030** (même programme) | Specialist Lab dans STR-090 |
| 011 | trace de spawn instrumentée ; v4 nulle au spawn ; au tick 1 aucun joueur visible | `ofsi/rl2/env2.py:124` ; JOURNAL 2026-12-05 (lot 1) ; `test_eval_integrity` (tuile acceptée moteur) | (b) | attendre le verdict E1/E3 ; puis perception pré-spawn |
| 013 | registre des blocs de graines centralisé aujourd'hui ; registre d'expériences = docs PREREGISTRATION_* | `ofsi/rl2/reserved.py:9-17`, `test_reserved.py` | (a) partiel fait | brancher `prereg_overlaps` dans les outils de diagnostic (diag_*) qui ont des gardes ad hoc |
| 016 | volet scientifique répondu ; volet stockage « catégorie 03 » = coordinateur (autre branche) | JOURNAL réponse STR-016 | (c) pour le stockage (branche coordinateur, décision propriétaire) | aucune ici |
| 018 | ID d'épisodes/collisions de collecte : manifeste par collecte non vérifié dans `collect_v2.py` (aucune occurrence de « manifest ») | `ofsi/rl2/collect_v2.py` (grep) ; `traces/dataset_check_agg_v5_it1.json` | (a) non fait | manifeste immuable par collecte + test de collision (aucune partie) |
| 020 | le préfixe autorégressif ne contient que les embeddings de TYPE (`prev = prev + temb`) | `ofsi/rl2/model.py:151-192` | (b) (change l'architecture ⇒ réentraînement) | après perception ; noter le lien avec l'ordre écrasé (§1 #5) |
| 021 | WorldHead sauvé dans les checkpoints SSL ; non action-conditionné ; non utilisé en planification | `ofsi/rl2/pretrain.py:266-268` | (b) | — |
| 022 | aucune collecte de préférences contrefactuelles | — | (b) | après E1/E3 |
| 023 | matrice de capacités partielle (`MECHANICS_MATRIX.md`) ; pas de scaling contrôlé | `docs/MECHANICS_MATRIX.md` | (b) | — |
| 026 | directive (liberté de méthode, intégrité d'abord) | note | dir. | — |
| 027 | acteur-learner non commencé ; seul le CPU local (4 cœurs) est disponible | PROOF_MATRIX R4 | (c) PC hors ligne / release signée absente | — |
| 028 | aucune politique hiérarchique | — | (b) | — |
| 029 | aucune ablation d'architecture | PROOF_MATRIX §21 | (b) | dans STR-090 (bras E architecture) |
| 030 | doublon programmatique de STR-009 | — | (b), fusion avec 009 | — |
| 031 | `docs/OBS_LIMITS.md` + `audit_obs_limits.py` ; masques legacy non exacts documentés aujourd'hui | `docs/OBS_LIMITS.md`, PROOF_MATRIX §20 | (b) pour la compréhension mesurée | sous-exigences à inscrire dans `str_subreq.json` |
| 032 | phase humaine | STR-034 | (c) phase humaine reportée (directive STR-034) | — |
| 033 | périmètre des essais humains | STR-034 | (c) idem | — |
| 034 | directive en vigueur | note | dir. | — |
| 035 | attribution du ledger corrigée (crédits) ; surestimation des attaques/déplacements traitée aujourd'hui | `ofsi/rl2/action_ledger.py` (`_credits`, `MOVES`, `efficaces_acceptees`), `test_ledger_attribution.py` 10 ok, `test_ledger_moves.py` | (a) fait | statut proposé §4 ; le diagnostic économique reste au backlog STR-083 §C |
| 036 | « les attaques efficaces restent indépendantes de l'acceptation » : clé `efficaces_acceptees` ajoutée ; NUKE/DONATE/CANCEL_BOAT par crédits (tests) | idem + `docs/str_subreq.json` STR-036.L | (a) fait | statut proposé §4 |
| 037 | `pretrain.py` n'a **aucune reprise** d'optimiseur/RNG (aucune occurrence de `resume`) ; sous-partie « prolonger e11 » rendue obsolète par H5 (DAgger long + 12 époques : non confirmé) | `ofsi/rl2/pretrain.py` ; `reports/h5_verdict.json` | (a) non fait (reprise exacte) ; **(d) partiel** : rejet du test « reprise e11 + quelques époques » (obsolète) | implémenter la reprise exacte de `pretrain.py` + test de crash/reprise (R5) |
| 038 | World évalué (n = 6 par bras, parties complètes et horizon) ; réponse publiée | `benchmarks/world_*_n6.json`, `benchmarks/worldfull_*_n6.json` | réponse faite ; suite = STR-005 (b) | statut proposé §4 |
| 039 | `compare_big` ventile win/dead/loss_winner_other/horizon avec tick moyen | `ofsi/rl2/compare_big.py:139` ; `test_eval_integrity` (classification des fins) | (a) fait | statut proposé §4 |
| 040 | audit PPO d3 : la voie PPO ancrée a été re-testée en pré-enregistré (H6 : PPO **pire** qu'it2b, −10,4 pts, Holm p = 0,013) | `reports/h6_verdict.json`, JOURNAL 2026-12-05 | **(d) partiel** : audit du signal de victoire de d3 obsolète (run remplacé) ; reste (b) | diagnostic du résultat négatif H6 avant tout nouveau PPO |
| 041 | horizon 2500 standard ; parties complètes World (n = 6) ; pas de mode « jusqu'à la fin » explicite vérifié | `ofsi/rl2/eval_big.py` (`--horizon`) | (a) non fait (mode explicite + troncature/terminaison) + (b) | — |
| 043 | façonnage standard `--shape-gamma-match` (test 5 passed) ; **`vecselfplay.py` ne l'expose pas** (aucune occurrence de `shape_gamma`) | `ofsi/rl2/vecenv2.py:3,23-25`, `test_shaping.py` | (a) non fait pour le self-play | propager `shape_gamma` à VecSelfPlay2 + test d'équivalence |
| 045 | spawn adaptatif : E1/E3 en cours (bras argmax / position commune / sample) | `docs/PREREGISTRATION_E1E3.md`, `reports/e1e3/pipeline/futilite.json` | (b) en cours | attendre le verdict unique `e1e3_verdict.py` |
| 047 | `spawnfeat` vérifié au chargement et dans le manifeste ; schéma d'observation non versionné globalement | `ofsi/rl2/model.py:58`, `eval_resume.make_manifest` | (a) partiel non fait | empreinte versionnée du contrat obs/action dans `arch` et le manifeste (nouvelle clé : seulement pour les nouveaux checkpoints) |
| 048 | préférence de spawn : E1/E3 mesure le décodage ; qualité des labels de spawn non traitée | `ofsi/rl2/spawn_decode.py` | (b) | après E1/E3 |
| 049 | isolement causal du spawn = objet même d'E1/E3 (position commune) | `docs/PREREGISTRATION_E1E3.md` | (b) en cours | verdict E1/E3 |
| 050 | ordre parasite à l'apparition (EMBARGO_ALL_ON) corrigé par MASKSTOP ; expansion après apparition non mesurée | `docs/DIAGNOSTIC_REVENUS.md`, `ofsi/rl2/model.py:159` | (a) partiel fait ; reste (b) | statut proposé §4 |
| 051 | qualité locale du placement : E1/E3 | idem | (b) en cours | — |
| 052 | directive (recherche externe, modèles externes seulement en comparaison) | note | dir. | — |
| 053 | voie rapide TS mesurée (×1,12–1,54) ; natif/GPU non validés | PROOF_MATRIX §7 | (c) GPU/PC indisponible ; provenance native renforcée aujourd'hui | — |
| 054 | observation spatiale relationnelle = programme perception | `docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md` | (b) | pilote perception (bloc 93 M, pré-enregistrement à écrire) |
| 055 | curriculum anti-nations non commencé | — | (b) | — |
| 056 | self-play : prérequis d'intégrité corrigés (graines ns, n_start, manifeste de ligue aujourd'hui) ; revalidation des duels non faite | `test_seed_ns.py`, `test_nstart_engine.py`, `test_league_manifest.py` | (b) | revalidation ligue/self-play (§3, priorité 3) |
| 057 | cohérence des ordres : le moteur applique le dernier ordre de déplacement d'un navire (mesuré aujourd'hui : 53/53 ordres écrasés) ; budget résiduel non représenté | `test_ledger_moves.py` ; `model.py:192` | (b) (interface/architecture) | interdire ou fusionner les ordres de déplacement redondants dans une décision = changement de décodage ⇒ évaluation |
| 058 | Atlas des régions non commencé | — | (b) | — |
| 059 | directive/programme | note | dir. | — |
| 060 | moteur réel optimisé en priorité : fait (OFSI_FAST/TICKS) ; migration non décidée | PROOF_MATRIX §7, §10 | (a) partiel fait ; reste (c) matériel | — |
| 066 | audit perf indépendant livré | `docs/AUDIT_PERF_INDEPENDANT.md` | (a) fait (audit) | statut proposé §4 |
| 067 | profilage PPO bout-en-bout : calcul, et la voie PPO est négative (H6) | PROOF_MATRIX §7 | (c) calcul + priorité ; reprendre si une voie RL est relancée | — |
| 068 | portefeuille de méthodes : plan des bras A–J | `docs/PLAN_BRAS_ALTERNATIFS.md` | (b) | — |
| 069 | OFSO : spécification, rien d'implémenté | — | (b) | — |
| 070 | protocole commun appliqué : PREREGISTRATION_IT2/IT3/H6/E1E3/E2, `decision_rules.py`, `h5_verdict.py`, `e1e3_verdict.py` | `pytest test_decision_rules` 26 passed, `test_h5_verdict` 6 passed, `test_power` 22 passed (rejoués aujourd'hui) | (a) fait | statut proposé §4 |
| 073 | horizon incohérent corrigé (refus code 6) ; diagnostic des morts livré | `ofsi/rl2/test_compare_horizon.py` (PASS aujourd'hui), `docs/DIAGNOSTIC_MORTS_PRECOCES.md` | (a) fait | statut proposé §4 |
| 075 | OFCI : audit R&D livré ; aucune implémentation | `docs/AUDIT_R&D_STR075_076.md` | (b) | — |
| 076 | idem | idem | (b) | — |
| 077 | coordinateur : 9 défauts prouvés, patch proposé non appliqué ; publication de version exige la clé de signature | `docs/AUDIT_COORDINATEUR_STR077.md`, JOURNAL 2026-12-03 | (c) décision propriétaire (patch) + clé de signature absente ; R9 (compare_big) corrigé aujourd'hui | — |
| 078 | règles de décision pré-enregistrées implémentées et appliquées (H1–H4) | `ofsi/rl2/decision_rules.py`, `pytest test_decision_rules` 26 passed | (a) fait | statut proposé §4 |
| 083 | §B corrigé (seed_ns, test rejoué 4 ok) ; §C reformulé ; **§D implémenté aujourd'hui** (registre + vérificateur + péremption) ; restent : journalisation par épisode, RNG par siège, `shape_gamma` self-play, reprise adversaire A→B | `ofsi/proof_check.py`, `docs/str_subreq.json`, `ofsi/test_proof_check.py` | (a) en grande partie fait ; reste (a) | `shape_gamma` self-play (STR-043), test de reprise A→B, journalisation par épisode |
| 084 | install Windows : branche locale, gates Windows non validées | `docs/STR-084_INSTALL_SCOPE.md` (branche `str084-install-scope`) | (c) VM/PC Windows réel requis | — |
| 085 | provenance NSTART faite ; **test moteur self[19] fait aujourd'hui** ; **manifeste league.py fait aujourd'hui** ; masque ATTACK_NEUTRAL exact (opt-in) fait ; revalidation ligue/self-play non faite | `test_nstart_engine.py`, `test_league_manifest.py`, `test_maskfix.py` | (a) fait ; reste (b) | revalidation (§3, priorité 3) |
| 086 | A/B faits ; C (contrôle à budget égal) différé ; histogramme des shards tardifs non publié | `ofsi/rl2/h5_verdict.py` | (a) non fait (histogramme, analyse de données sans partie) + (b) pour C | publier l'histogramme par indice de décision de `data/dagger_late_it3` |
| 090 | programme principal perception ; lot 1 technique livré (non fusionné) | `docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md` | (b) | après E1/E3 ; pré-enregistrer le pilote (bloc 93 M) |

Récapitulatif : (a) traité aujourd'hui en tout ou partie : 002, 013, 035, 036, 039 (vérifié), 050 (vérifié), 063 (hors liste, déjà « implémentée »), 066 (vérifié), 070 (vérifié), 073 (vérifié), 077 (R9), 078 (vérifié), 082 (hors liste), 083, 085. (a) restant faisable sans calcul : 007 (analyse), 018, 037 (reprise exacte), 041 (mode partie complète), 043/083 (`shape_gamma` self-play), 047 (empreinte de contrat), 086 (histogramme). (c) bloqué : 016 (stockage), 027, 032, 033, 053 (GPU), 067, 077, 084. (d) partiel : 001 (règle écrite au professeur), 037 (test e11), 040 (audit d3). Fusion : 009 + 030.

---

## 3. Points qui exigent une évaluation pré-enregistrée (par priorité ; coûts ESTIMÉS, non mesurés)

Base de coût : « ≈ 1–2 h par agent par tranche de 30 parties » sur les 4 cœurs (RAPPORT_ETAT §5, cité par PROOF_MATRIX R3) ; E1/E3 annoncé ≈ 178 h-travailleur. Toute nouvelle évaluation exige un bloc de graines **neuf** (aucun des blocs 72–82 M, 90–93 M) et ne démarre qu'après le verdict E1/E3 (PID 32630).

| Priorité | Point (STR) | Question | Plan minimal | Coût (parties, ESTIMÉ) |
|---|---|---|---|---|
| 1 | E1/E3 (045, 049, 051, 011) | effet du décodage du spawn | en cours, verdict unique `e1e3_verdict.py` | 0 supplémentaire |
| 2 | masques exacts (002, 085, 031) | `OFSI_MASKFIX=1` réduit-il les ordres nuls sans dégrader la force ? | même agent (it3), legacy vs MASKFIX, mêmes graines ; critère principal = taux d'ordres nuls (ledger + oracle), non-infériorité victoires (δ pré-déclarée) ; criblage puis confirmation | criblage 108 paires = 216 parties ; confirmation 270 paires = 540 parties |
| 3 | revalidation ligue/self-play après correctif n_start (085, 056, 083) | les anciens duels MultiSession tiennent-ils ? | rejouer `league.py` (manifeste désormais écrit) sur 2–3 agents × 3 cartes × 2 manches × échange de sièges | ≈ 36–72 parties (petites cartes) |
| 4 | E2 (domination, déjà pré-enregistré) | bras « hold » vs v5 | `docs/PREREGISTRATION_E2.md` | 360 paires = 720 parties |
| 5 | pilote perception (090, 054, 029) | sv5/v4 apportent-ils un gain entraîné ? | bras A–E du programme, criblage bloc 93 M (déjà proposé, à pré-enregistrer) | ≈ 230 h-CPU annoncés pour le pilote + 270–540 paires par comparaison |
| 6 | STR-086 C | couverture tardive vs volume à budget égal | deux BC à décisions/updates égaux, une évaluation appariée | 2 entraînements BC + 270 paires = 540 parties |
| 7 | World complet (005, 038, 041) | force sur la carte officielle World en parties complètes | 2 bras × 18–30 parties complètes, Medium 20/100 bots | 36–60 parties longues |
| 8 | escorte entraînée (§16, 057) | l'escorte est-elle utilisée utilement ? | collecte v4+escorte, entraînement, P(escorte\|danger) − P(escorte\|pas de danger) | dépend du pilote perception |

---

## 4. Statuts proposés (NON appliqués au tracker — à appliquer par le propriétaire)

Chaque commande porte `--hash` (empreinte actuelle de la note dans `docs/strategy_notes_state.json`) pour la garde CAS. Aucune proposition « validee_experimentalement » ni « rejetee » globale : aucune preuve expérimentale appariée nouvelle ; les rejets ci-dessous sont **partiels** et restent dans le statut « partiellement_acceptee ».

```bash
# Correctifs/outils livrés et testés (implementee != resolue)
python ofsi/notes_tracker.py set STR-035 --hash d164b11386d8e0b30ae3bbdd9d3cefbac03715447329cd703035fb60dfb51d55 --statut implementee --preuve "ofsi/rl2/action_ledger.py (credits, efficaces_acceptees, MOVES) ; test_ledger_attribution.py 10 ok ; test_ledger_moves.py (oracle moteur : faux positifs 57 -> 4 / 154) ; docs/TRIAGE_STR_2026-12-07.md" --note "attribution corrigee ; diagnostic economique = backlog STR-083 C ; acceptees reste un proxy"
python ofsi/notes_tracker.py set STR-036 --hash 390f0f9665281dc541d29ce86b17ccf78bdc973ef1cc0098dc23e21403005d28 --statut implementee --preuve "ofsi/rl2/action_ledger.py efficaces_acceptees + credits NUKE/DONATE/CANCEL_BOAT ; test_ledger_attribution.py 10 ok ; test_ledger_moves.py ; docs/str_subreq.json STR-036.L" --note "calibration : diag_types publie ; acceptees = proxy d'etat"
python ofsi/notes_tracker.py set STR-039 --hash ed8c0670e4818dacad89b9116c65654169e30397246eae7af5832ecf6237b14f --statut implementee --preuve "ofsi/rl2/compare_big.py:139 (win/dead/loss_winner_other/horizon + tick moyen) ; test_eval_integrity.py 7 ok (2026-12-07)" --note "horizons prolonges pour censures : non fait (STR-041)"
python ofsi/notes_tracker.py set STR-070 --hash 46bc85c2b66201608fc7e84ba5c99930e612584f0712d180f4d01f0f86c3ec0c --statut implementee --preuve "docs/PROTOCOLE_COMPARAISON.md ; ofsi/rl2/decision_rules.py (pytest 26 passed) ; h5_verdict.py (6 passed) ; power.py (22 passed) ; applique a H1-H6 et E1/E3" --note "harnais commun PPO/alternatives/OFSO a budget egal non execute"
python ofsi/notes_tracker.py set STR-073 --hash fc35403d4a156e28023f362d6579b82886087fe2439fa1e87446bd0c874d3a20 --statut implementee --preuve "ofsi/rl2/compare_big.py check_horizon (test_compare_horizon PASS 2026-12-07) ; docs/DIAGNOSTIC_MORTS_PRECOCES.md" --note "resultat e05/v5 reste EXPLORATOIRE"
python ofsi/notes_tracker.py set STR-078 --hash 002a9b51c3f32027fdbd215d287168d5ff873aafcaf803b3cf7b8edc5ac15788 --statut implementee --preuve "docs/PREREGISTRATION_IT2.md ; ofsi/rl2/decision_rules.py ; pytest test_decision_rules 26 passed (2026-12-07) ; verdicts H1-H4 JOURNAL 2026-12-04" --note "selecteur par carte hors episode : non fait"
python ofsi/notes_tracker.py set STR-066 --hash 12c48b611f36fd1df3e5554daf0255a99f729ead9ece6586963c44226db83108 --statut implementee --preuve "docs/AUDIT_PERF_INDEPENDANT.md" --note "audit livre ; ses estimations ne sont pas des mesures (PROOF_MATRIX §7)"
python ofsi/notes_tracker.py set STR-038 --hash 3f4afb950309693630fb687465a7e41dc0833f0dfcdb90c259bc82e79a33b77c --statut implementee --preuve "benchmarks/world_{v5,dagger2_e11,dagger3_latest}_n6.json ; benchmarks/worldfull_*_n6.json ; PROOF_MATRIX §0.2" --note "question repondue par un pilote descriptif n=6 ; evaluation World pre-enregistree = STR-005 (b)"

# Avancement partiel (statut inchange ou monte a partiellement_acceptee), preuves ajoutees
python ofsi/notes_tracker.py set STR-002 --hash 53bee3dffb9e3c72e0e1c6ae2c3df0bea356d4d91a7ef04dbc50e2bb7e666f65 --statut partiellement_acceptee --preuve "adapter/state2.mts neutralFront/delOk ; ofsi/rl2/space.py OFSI_MASKFIX (defaut OFF) ; ofsi/rl2/test_maskfix.py (oracle moteur 0 ecart) ; docs/str_subreq.json STR-002.A-D" --note "masques exacts opt-in livres ; effet non mesure (eval pre-enregistree requise)"
python ofsi/notes_tracker.py set STR-085 --hash 379b27da529a62eccb4f62a50ed450d3da4b07b66c7139fde9ffacd061f0be42 --statut partiellement_acceptee --preuve "ofsi/rl2/test_nstart_engine.py (self[19] 0,986 / 73,0) ; ofsi/rl2/league.py league_manifest + test_league_manifest.py ; test_maskfix.py ; docs/str_subreq.json STR-085.A-D" --note "reste : revalidation ligue/self-play, versionnement du schema d'observation"
python ofsi/notes_tracker.py set STR-083 --hash d8189e955ec5b5d508a17550daa0e63fba394b4e2e66ee34d8343061c95ea903 --statut partiellement_acceptee --preuve "ofsi/proof_check.py + ofsi/test_proof_check.py (8 cas STR-083) ; docs/str_subreq.json ; test_seed_ns.py 4 ok (2026-12-07)" --note "§D livre (registre + verificateur + peremption) ; restent journalisation par episode, RNG par siege, shape_gamma self-play, reprise A->B"
python ofsi/notes_tracker.py set STR-013 --hash 932b78bb95dfa79b9fd4e4613bf8d36c0b7a577e7142c8f529080a5c78427287 --statut partiellement_acceptee --preuve "ofsi/rl2/reserved.py (blocs de graines et cartes finales centralises) ; test_reserved.py" --note "registre d'experiences = PREREGISTRATION_* ; allocation adaptative non implementee"
python ofsi/notes_tracker.py set STR-050 --hash b9a38326761c303d5c3ac27478e0403906428472f85211fbabff0c0890f33162 --statut partiellement_acceptee --preuve "docs/DIAGNOSTIC_REVENUS.md (ordre parasite EMBARGO_ALL_ON a l'apparition) ; ofsi/rl2/model.py MASKSTOP" --note "expansion juste apres apparition non mesuree"

# Rejets PARTIELS argumentes (la note reste partiellement_acceptee)
python ofsi/notes_tracker.py set STR-001 --hash 9b133e5cf5764dbabafc75b9e74bcb1241885b476f4c1fd2bb16cb0b6dff144e --statut partiellement_acceptee --preuve "JOURNAL 2026-12-03 (Academy : v3 complet 12 morts vs 1 ; v4 all survie 14->6/18 p=0,021) ; docs/TRIAGE_STR_2026-12-07.md" --note "rejet de la sous-partie : regle ecrite de finition ajoutee au professeur (les compositions de regles ont nui) ; objectif conserve comme competence apprise"
python ofsi/notes_tracker.py set STR-037 --hash 82d9811e9a598b830e922dc0dd787ee6bf56f65a05d77a3e0c08712f116b7c22 --statut partiellement_acceptee --preuve "reports/h5_verdict.json (H5 non confirmee) ; ofsi/rl2/pretrain.py (aucune reprise optimiseur/RNG)" --note "rejet du test 'reprise e11 + epoques' (obsolete apres it2/it3) ; reprise exacte de pretrain.py toujours a faire"
python ofsi/notes_tracker.py set STR-040 --hash c38b597f7dcd230324a65c023bb0a9fe1fb6c65126720e4627585140b33653f1 --statut partiellement_acceptee --preuve "reports/h6_verdict.json (PPO u782 pire qu'it2b, Holm p=0,013)" --note "audit du signal de victoire de d3 obsolete (run remplace) ; diagnostic du negatif H6 a faire"
```

Notes laissées **inchangées** (aucune preuve nouvelle) : 005, 006, 007, 008, 009, 011, 016, 018, 020–023, 026–034, 041, 043, 045, 047–049, 051–060, 067–069, 075–077, 084, 086, 090.

---

## 5. Points bloqués et pourquoi

- **PC/GPU et coordinateur (027, 053 GPU, 067, 077, R4/R8)** : le PC du propriétaire est hors ligne ; publier une version de code exige la clé de signature de release, jamais fournie (JOURNAL 2026-12-03) ; le patch du coordinateur change un comportement supervisé : décision du propriétaire.
- **Windows (084)** : gates de la note (UAC réelle, service, redémarrage sans login, GPU/proxy sous compte de service) exigent une vraie machine Windows.
- **Phase humaine (032, 033)** : reportée par la directive STR-034 jusqu'au feu vert du propriétaire.
- **Toute évaluation** : E1/E3 (PID 32630) occupe les 4 cœurs et son verdict refuse toute partie si des fichiers suivis sous `ofsi/`/`adapter/` changent dans le dépôt principal : **aucune fusion de cette branche avant la fin d'E1/E3**.

## 6. Fusion de cette branche (après E1/E3)

Tous les changements de comportement sont **opt-in** (`OFSI_MASKFIX`, `--allow-errors`, `--final-confirmation`) ou **additifs** (clés `mask_viol_param`, `efficaces_acceptees`, `native`, `manifeste`) ; le manifeste perf par défaut est identique (`test_maskfix` : aucune clé `OFSI_MASKFIX` par défaut ; `test_native_provenance` : défaut inchangé). Exceptions à connaître : (1) l'empreinte `adapter_sha256` change (fichier `state2.mts` modifié) ⇒ une reprise d'évaluation partielle lancée AVANT la fusion sera refusée après (garde STR-063, voulu) ; (2) `acceptees` des types MOVE_WARSHIPS(_N) change de définition (jamais émis par v5/e08 dans les benchmarks principaux) ; (3) `eval_big` refuse désormais les cartes/graines finales sans `--final-confirmation`.
