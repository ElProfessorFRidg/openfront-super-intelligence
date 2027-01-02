# Pré-enregistrement D1 — distillation neuronale du professeur `sam_pression` complet (écrit AVANT toute donnée D1, 2026-12-15)

## 1. Contexte (faits)
- **Professeur actuel en NorthAmerica** : `TeacherV5E2` en mode `sam_pression` complet. E5 a montré `sam_pression` > `sam` en victoires (+7,96 pts, p = 5,5e-7), avec un coût en survie de −1,57 pt. E6 n'a pas confirmé d'effet du retrait de la rupture, donc la variante complète est conservée (règle § 3 d'E6, `reports/e6/verdict.json`).
- **Meilleur élève neuronal mesuré** : it3 (`runs/_snap/spawn_it3_last.pt`, BC sur données v5). Il est nettement sous le professeur : en exploratoire sel78 NorthAmerica, it3 gagne 11/90 parties contre 28/90 pour v5. Aucun champion neuronal n'est promu. PPO a dégradé l'élève (H6).
- **Critère de MISSION.txt visé** : « progression neuronale / apprentissage réel démontré » (PROOF_MATRIX : NON DÉMONTRÉ). E4 à E6 ont amélioré le professeur scripté, pas l'élève.

## 2. Hypothèse (confirmatoire)
**H7** : ré-entraîner l'élève (recette it3 inchangée) sur un agrégat comprenant une nouvelle collecte DAgger étiquetée par le professeur `sam_pression` complet sur NorthAmerica augmente les victoires de l'élève en NorthAmerica par rapport à it3.

L'hypothèse peut être fausse. Voici pourquoi :
- les nouvelles données ne forment qu'une partie de l'agrégat ;
- la règle de pression ne se déclenche que lorsque l'agent mène ;
- l'élève it3 mène rarement en NorthAmerica.

## 3. Bras
- **Candidat it4.**
  - **Collecte** : `collect_v2.py --teacher e2 --teacher-params '{"e2_mode": "sam_pression", "trig_share": 0.25, "pression_seuil": 0.6, "pression_bateau": true, "pression_rupture": true}' --student runs/_snap/spawn_it3_last.pt --beta 0.5 --maps NorthAmerica --bots 20,100 --difficulties Medium --decisions 60000 --max-steps 2500 --overtime --envs 4 --shard 2000 --seed 715` → `data/dagger_e2na_it4`.
  - **Entraînement BC** : la recette d'it3 à l'identique (12 époques, loser-weight 1,0, EMA 0,999, patience 4), sur `demos_v5 + spawn_v5 + dagger_spawn_it2 + dagger_late_it3 + dagger_e2na_it4`.
  - **Checkpoint** : le **dernier époque** est retenu (`runs/_snap/spawn_it4_last.pt`), sans aucune sélection sur les graines d'évaluation.
- **Référence it3** : `runs/_snap/spawn_it3_last.pt`, dont l'empreinte est vérifiée par le pipeline.
- **Portée d'un succès** : il validerait la **recette entière** (données en plus, distribution NorthAmerica, étiquettes du nouveau professeur, pas SGD supplémentaires). Il ne prouverait pas l'effet causal des seules étiquettes `sam_pression`. Un contrôle à budget égal, avec des étiquettes v5 sur les mêmes états, reste une étude future sur un bloc neuf.

## 4. Évaluation, graines, effectif
- **Évaluation** : `eval_big.py`, NorthAmerica × 20 et 100 bots × 540 parties, soit **1 080 paires**.
  - Horizon 2 500, Medium, overtime, décodage `hash`.
  - Drapeaux d'intégrité MASKSTOP, PARAMMASK et NSTART_FIX activés ; profil v3 / fine / share.
- **Bloc NEUF 99 000 001 – 99 001 080** (`reserved.PREREG_SEED_BLOCKS["d1_distillation"]`, bloc 99 M).
  - Interdits : 82 M (`FINAL_SEED_BLOCK`), GiantWorldMap, Australia, MiddleEast, et tout bloc déjà consommé.
  - Graines 99 950 001 – 99 999 999 réservées aux fumées techniques.
  - La graine de collecte 715 est dans un espace de noms distinct (`c715-`) et ne recoupe pas les graines `bg`.
- **Identité technique** : chaque bras est joué deux fois sur `bg99900001`–`bg99900010` (NorthAmerica, 20 bots). Les issues doivent être identiques, sinon le pipeline s'arrête (code 8). Ces issues ne sont pas interprétées.
- **Puissance** (`ofsi/rl2/power.py`, exacte, bilatérale, α = 0,05, n = 1 080) : la discordance des victoires est inconnue.

  | Discordance | Puissance pour +3 pts | Puissance pour +5 pts |
  |---|---|---|
  | 0,20 | 0,57 | 0,95 |
  | 0,25 | 0,48 | 0,90 |
  | 0,30 | 0,42 | 0,84 |

## 5. Analyse (une seule, à 1 080 paires, `ofsi/rl2/d1_verdict.py`)
- **Plan figé** : `PLAN_SHA256 = d4f48028…` (empreinte affichée par `--plan`).
- **Primaire** : victoires it4 vs it3, McNemar **exact bilatéral**, α = 0,05.
  - **IT4_MEILLEUR** si p ≤ 0,05 et « it4 seul » > « it3 seul ».
  - **IT4_PIRE** si p ≤ 0,05 dans l'autre sens (le résultat est consigné).
  - Sinon **NON CONFIRMÉ**, qui n'est pas une égalité.
  - La différence en points et l'IC 95 % de Newcombe sont rapportés.
- **Secondaire** (Holm, α = 0,05) : survie it4 vs it3.
- **Descriptif** (aucun test) : victoires et survie par cellule (20 et 100 bots).
- **Règle de décision fixée d'avance.**
  - Si le primaire conclut IT4_MEILLEUR, it4 devient le **meilleur élève mesuré** et la matrice de preuves passe « progression neuronale » à « démontrée en NorthAmerica (contre it3) ».
    - Une réserve est ajoutée si la survie est significativement dégradée (Holm).
    - Cela n'établit rien contre le professeur, ni sur les autres cartes.
  - Dans tous les autres cas, it3 reste le meilleur élève et le critère reste NON DÉMONTRÉ.
- **REFUS** (aucun verdict) : agent, horizon, profil ou drapeaux différents du plan ; git_dirty ; identité moteur ou adaptateur différente entre bras ; graine hors plan, en double, manquante ou en erreur ; n ≠ 1 080.
- **Aucune analyse intermédiaire.**
  - Le journal du pipeline n'affiche aucune issue : la sortie d'`eval_big` est filtrée, seules les lignes de reprise et d'erreur sont gardées.
  - La progression se mesure au nombre de lignes des `.partial.jsonl`.
  - Aucune issue n'est lue avant le verdict.

## 6. Interdits
- Pas de sélection de checkpoint sur ces graines.
- Pas de changement de recette après regard sur un résultat.
- Pas d'extension du bloc de graines.
- En cas d'échec technique, l'étape est relancée à l'identique (reprise par marqueurs et `eval_resume`), jamais « réparée » d'après les résultats.
- Toute déviation fait l'objet d'un amendement daté, écrit AVANT le verdict.

## 7. Fumée technique (avant le lancement, non conservée)
- `collect_v2` a été lancé avec l'élève it3 et le professeur `sam_pression` complet : 1 environnement, NorthAmerica-20, graine de collecte 998, sortie dans le scratchpad.
- Résultat : un épisode de 1 374 décisions et un fragment `.npz` au format habituel, à environ 4 décisions/s.
- Aucune mesure n'en est tirée.
- Le démon standard est utilisé. `daemon_e2.mts` n'ajoute qu'une instrumentation en lecture seule ; le professeur ne lit que l'observation `state2`.

## Amendement 1 (2026-12-16 22:15 UTC, AVANT tout verdict ; changement d'EXÉCUTION, pas d'analyse ; aucune issue des graines du plan lue pour décider)
Décidé par Aubin le 16/12 pour finir l'évaluation plus vite : les graines restantes sont jouées via le coordinateur distribué, sur les machines qui ont réussi le test d'équivalence.
- **Raison :** accélérer l'exécution (MSI, 22 cœurs). Rien dans le plan d'analyse ne change : mêmes graines bg99000001–1080, même horizon, mêmes agents (checkpoints it4 8e9c4bdd…, it3 c36498f1…), même verdict (`d1_verdict.py`, plan d4f48028), une seule analyse à 1 080 paires.
- **Code exécuté par les workers :** version signée a663e9112f8f, qui contient le code de D1 (ec91e48 pour ofsi/ et adapter/) avec un seul écart autorisé par Aubin : `ofsi/client.py` de 4ef9eaf. Ce correctif du lanceur du moteur (tsconfig par chemin résolu, réparation des liens npm, stderr capturé) était nécessaire pour démarrer le moteur dans l'instance à liens des workers. Il ne touche pas la logique de jeu. Moteur db8bf7c4. Éval en CPU fp32 (eval_big, `torch.set_num_threads(1)`, pas de CUDA).
- **Test d'équivalence (préalable obligatoire, par machine) :** chaque machine rejoue les graines d'identité bg99900001–10 pour it4 et it3. Les issues doivent être identiques à celles du pipeline local sur `end, win, survit, steps, tick, tuiles_finales, vivants_fin`, sinon la machine est exclue de D1. Résultats dans `reports/d1/machines.md` : MSI identique (it4, it3), cloud-principal identique (it4 ; it3 en cours).
- **Paquets :** tâches `script` eval_big générées et contrôlées automatiquement par `d1coord.py`. Elles reprennent la commande du pipeline ; seuls `--bots/--games/--seed0/--out` changent. Paquets de 25 graines contigus, sans chevaucher les cellules 20 et 100 bots, avec la machine notée par graine (`integrite.machine`, `integrite.version_coord`).
- **Vérification supplémentaire :** un premier paquet rejoue via le coordinateur des graines du plan DÉJÀ jouées localement. La fusion exige qu'elles soient identiques (sinon REFUS), sans qu'aucune issue soit affichée.
- **Fusion :** `d1merge.py` télécharge les sorties et vérifie graine, cellule, agent, horizon et l'absence d'erreur. Il renumérote `spec._id = k` selon l'ordre d'eval_big et refuse toute graine présente deux fois avec des issues différentes. L'ajout au `.partial.jsonl` du bras est atomique. Le manifeste d'it3 est créé avec la fonction d'eval_big elle-même ; le manifeste d'it4 ainsi reconstruit est identique au fichier du run (auto-test). Le pipeline local finalise ensuite par reprise : il saute les graines déjà jouées, écrit les JSON finaux et calcule le verdict. En cas d'indisponibilité du coordinateur, l'éval locale reprend les graines manquantes.
- **Écart d'identité par partie :** les parties jouées par les workers portent `integrite.code` sans HEAD git (bundle hors git). Le contrôle `git_dirty` de `d1_verdict.py` porte sur le JSON final produit localement, dans le dépôt propre.

## Amendement 2 (2026-12-17 00:30 UTC, AVANT tout verdict ; en réponse à STR-106/107/108 ; aucune issue des graines du plan lue)
- **Répartition réelle (constat, pas un choix d'après des données).** it4 : k = 1 à 824 joués par le pipeline local du cloud, k = 825 à 1 080 par cloud-principal (Linux) via le coordinateur. it3 : k = 1 à 250 par cloud-principal, k = 251 à 1 080 par MSI (Windows). 250 paires ont donc leurs deux bras sur une même famille de machines (le cloud) ; 830 paires sont croisées Linux/Windows. Seule la machine qui a joué chaque partie est notée (`integrite.machine` ; parties locales sans ce champ = cloud).
- **Règle fixée d'avance en cas de divergence entre machines :** une divergence, détectée par l'audit ou autrement, ne change **ni** les graines, **ni** l'analyse. Aucune exclusion, aucun rejeu : les parties restent dans le verdict telles qu'elles ont été jouées, et la divergence est publiée avec sa borne.
- **Audit aveugle d'équivalence d'it3** (la preuve d'équivalence d'it3 sur MSI ne reposait que sur 10 parties d'identité). Les graines sont tirées par une règle fixée maintenant :
  - (i) les 20 graines de k = 1 à 250 qui ont les plus petites valeurs de `sha256("d1-audit-it3|" + _seed)` sont rejouées par MSI ;
  - (ii) les 20 graines de k = 251 à 1 080 qui ont les plus petites valeurs de `sha256("d1-audit-it3-msi|" + _seed)` sont rejouées par cloud-principal.
  - Ces parties d'audit ne sont **jamais** fusionnées dans le verdict. Seul le nombre de graines identiques sur `end, win, survit, steps, tick, tuiles_finales, vivants_fin` est publié, avec la borne correspondante (IC95 unilatéral 1 − 0,05^(1/n)).
- **Analyse secondaire descriptive (ne change pas le verdict) :** McNemar exact sur les seules paires dont les deux bras ont été joués sur une même famille de machines (les 250 paires du cloud), en plus de l'analyse principale à 1 080 paires, qui reste le verdict.
- **Aveugle et messages d'erreur (STR-106) :** le message d'erreur d'une tâche en échec peut contenir des lignes de partie d'eval_big (`[k/N] … end … rang … part`). La session ne lit jamais un `error` brut d'une tâche du plan. Elle ne lit que le statut, le code de sortie et des lignes filtrées qui excluent `^\[\d+/\d+\]` et les mots d'issue. Une option `redact_tail` côté worker est prévue pour la version suivante, après D1.

## Amendement 3 (2026-12-17 03:55 UTC, AVANT tout verdict ; écart d'exécution découvert ; aucune issue des graines du plan lue)
- **Écart constaté :** sur MSI (Windows, runtime PyTorch CUDA), l'inférence du réseau a tourné sur le **GPU (CUDA, fp32)** et non sur le CPU, contrairement à l'amendement 1 (« éval en CPU fp32 »).
  - Preuve : des tâches MSI en échec contiennent `CUDA error: out of memory` dans `model.encode` et `Categorical`. Les lignes ont été lues filtrées, sans lignes de partie.
  - Cause : `league.make_agent` choisit `cuda` s'il est disponible. Le worker masque le GPU par `CUDA_VISIBLE_DEVICES=""`, mais sous Windows une variable d'environnement vide équivaut à une variable absente, donc le GPU reste visible. Sur le cloud (Linux, sans GPU), l'inférence est restée sur le CPU.
- **Parties concernées :** toutes les parties jouées par MSI.
  - Tests d'identité bg99900001–10 (it4, it3).
  - Vérification it4 k = 1 à 25 et témoin it4 k = 26 à 69 (non fusionnés : déjà joués en local).
  - it3 k = 251 à 1 080 (fusionnées pour le verdict), et l'audit.
  - Le champ de provenance par partie n'enregistre pas le périphérique. Je considère donc toutes les parties MSI comme jouées sur GPU.
- **Preuve d'équivalence existante (GPU MSI contre CPU cloud) :** 20 parties d'identité (it4 et it3) et 69 parties it4 du plan, toutes identiques sur `end, win, survit, steps, tick, tuiles_finales, vivants_fin`. L'audit de l'amendement 2 (20 graines it3 de MSI rejouées sur le CPU du cloud) mesurera directement it3.
- **Règle (inchangée, amendement 2) :** aucune exclusion, aucun rejeu à cause de cet écart. Le verdict reste calculé sur les 1 080 paires telles qu'elles ont été jouées. L'écart et le résultat de l'audit sont publiés avec le verdict.
- **Exécution (sans effet sur l'analyse) :** avec 22 parties en parallèle, les paquets de la cellule 100 bots échouaient par manque de mémoire GPU et de RAM. Les 12 paquets MSI restants (528 graines) ont été annulés avant d'être joués, puis resoumis à l'identique avec 11 parties en parallèle. Le nombre de parties en parallèle ne change pas les parties : chaque partie est indépendante, et le témoin à 22 parties était identique à 4.
- **Correctif prévu après D1 :** masquer le GPU par `CUDA_VISIBLE_DEVICES=-1` (valeur non vide) et enregistrer le périphérique d'inférence dans chaque partie.

## Amendement 4 (2026-12-17 06:45 UTC, AVANT tout verdict ; réponse à STR-110, STR-111, STR-112 ; aucune issue des graines du plan lue)
Règles d'exécution seulement. Ni graines, ni bras, ni statistique, ni règle de décision ne changent.

**1. Correction de l'amendement 3 (STR-110).**
- Le GPU de MSI est une RTX 3050 Laptop (architecture Ampere, rapport matériel du coordinateur). Sur ce GPU, `NeuralAgent` active `autocast(bfloat16)`, et `dist.sample()` utilise le générateur CUDA, pas celui du CPU.
- Conséquence : une partie jouée sur ce GPU n'a aucune raison d'être identique à la même graine jouée sur CPU. « GPU (CUDA, fp32) » dans l'amendement 3 est donc faux pour une partie jouée sur GPU : ce serait bf16, avec un autre générateur.
- Les 89 parties MSI identiques au cloud (identité et témoin) indiquent que CES parties ont été jouées sur le CPU de MSI. L'autre lecture (politique presque déterministe) est jugée peu probable.
- Le seul fait établi pour le GPU : au moins une tâche MSI a échoué avec `CUDA error: out of memory`. « Toutes les parties MSI sur GPU » était une hypothèse prudente, pas un constat. Le périphérique de chaque partie MSI est inconnu.
- Le champ `used_gpu` du coordinateur n'est pas fiable pour MSI (il se déduit d'une chaîne vide).
- Règle inchangée : aucune exclusion, aucun rejeu. L'audit de l'amendement 2 (20 graines it3 de MSI rejouées sur le CPU du cloud) est publié avec le verdict, avec la borne 1 − 0,05^(1/n).
- Contrôle descriptif ajouté, sans effet sur le verdict : taux de victoire it3 par machine réelle (`integrite.machine`) dans la cellule 20 bots. Il est marqué « confondu » (affectation aux machines non aléatoire).
- Après D1 : masquage `CUDA_VISIBLE_DEVICES=-1`, `device="cpu"` explicite dans eval_big, et `device`, `dtype`, générateur écrits dans chaque ligne.

**2. Graines en échec (STR-111).**
- Seules les tâches `succeeded` sont fusionnées. Une graine d'une tâche échouée, annulée ou remplacée est relancée dans un nouveau paquet (nouveau suffixe), sur MSI ou le cloud.
- Au plus 3 relances. La 3e se fait seule (1 partie à la fois), sur le CPU du cloud.
- Si une graine échoue encore : le verdict principal est publié en REFUS (n ≠ 1 080), comme prévu au § 5. Il est accompagné d'une analyse de sensibilité annoncée ici : la paire est comptée « non-victoire, non-survie » pour it3, puis pour it4. Les deux bornes sont publiées.
- Avec le verdict sont publiés, par bras : le nombre de tentatives par graine et la machine finale (métadonnées du coordinateur, aucune issue).
- Toute lecture par machine dans la cellule 100 bots est marquée « confondue » : la machine réelle dépend en partie des plantages, eux-mêmes liés à la durée des parties.

**3. Copie canonique (STR-112).**
- `d1merge.py` ne lit que la sortie finale (non partielle) d'une tâche `succeeded`. Les fichiers partiels des tentatives annulées ou plantées ne sont jamais fusionnés.
- Pour chaque graine, la copie canonique est la première fusionnée (ordre des tâches terminées). Toute autre copie d'une autre tâche n'est jamais fusionnée. Elle est seulement comptée (identique ou différente) dans `doublons_<bras>.json`, sans issue.
- Le REFUS reste pour une graine en double à l'intérieur d'une même tâche.
- Avec le verdict : nombre de doublons et nombre de doublons différents, par bras. État à 06:40 UTC : it4, 69 doublons (lots de vérification et témoin contre le local), 0 différent ; it3, 0.
- Les outils hors dépôt sont publiés dans `reports/d1/outils/`, avec leurs SHA-256 (`SHA256SUMS`) : `d1merge.py` 90005e86…, `d1coord.py` e9f2b3c6….

## Amendement 4 bis (2026-12-17 07:35 UTC, AVANT tout verdict ; réponse à STR-113 ; aucune issue lue)
- **Ordre de la copie canonique.** Le § 3 de l'amendement 4 disait « ordre des tâches terminées », mais le code triait par ordre alphabétique. Le code suit maintenant le texte : à chaque passage, les tâches `succeeded` sont lues par heure de fin au coordinateur (`finished`), puis par identifiant. Les tâches déjà fusionnées restent fusionnées.
  - État à 07:35 : aucun doublon dans it3. `d1_it3_k0295_0316_w4b` a fini `cancelled`, donc seule la copie `_w8` compte pour ces graines.
- **Partie en erreur dans une tâche `succeeded`.** Elle compte comme une graine en échec (§ 2 : relance dans un nouveau paquet, au plus 3). Elle n'est jamais fusionnée et est notée dans `a_rejouer_<bras>.json`. Les autres parties de la tâche sont fusionnées. Une seule partie en erreur ne bloque donc plus tout le bras.
- **Publié avec le verdict :** `merged_<bras>.json` et, pour chaque graine, la tâche canonique (`integrite.tache_coord`, déjà dans chaque ligne). Aucune issue.
- Nouvel outil : `reports/d1/outils/d1merge.py`, SHA-256 fbdabb36…

## Amendement 4 ter (2026-12-17 12:25 UTC, AVANT tout verdict et AVANT tout `_dup` ; réponse à STR-115 ; aucune issue lue)
- La règle `_dup` du journal (10:36) gardait comme canonique la copie qui finissait la première. Or la durée d'une partie dépend de son issue : c'était une sélection liée à l'issue, sur un seul bras. Elle est remplacée par la règle suivante.
- **Dès qu'une graine est couverte par une tâche `_dup` soumise et non annulée, seule la copie `_dup` est canonique**, que la copie d'origine finisse avant ou après. La copie d'origine n'est jamais fusionnée. Elle est mise de côté (`copies_origine_dup_<bras>.jsonl`) pour un comptage identique / différent, publié avec le verdict, sans issue.
  - Si le `_dup` échoue, il est relancé (§ 2). On ne revient jamais à la copie d'origine.
- Un `_dup` n'est soumis que pour des graines pas encore fusionnées (vérifié avec `d1merge.py --dry-run` avant la soumission).
- Outil : `reports/d1/outils/d1merge.py` (fonction `dup_seeds`), SHA-256 ea1bf111…
- État à 12:25 : aucun `_dup` soumis.
