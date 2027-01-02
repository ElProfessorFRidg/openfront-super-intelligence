# Audit de performance indépendant — OpenFront SI (2026-12-02)

Base : `main-vl3jm6` @ `e7be974`. Audit en LECTURE SEULE : aucun fichier du projet ni du moteur n'a été modifié, aucune règle ni aucun comportement de simulation touché, aucun réseau. Pendant l'audit, une collecte DAgger tournait sur les 4 cœurs (`perf/run_dagger_spawn_it1.sh`). Je n'ai donc fait aucun chronométrage comparatif. Les seules exécutions sont des lectures passives de `/proc` (charge réelle de la collecte en cours) et 3 micro-sondes GC d'environ 2 s sous `nice -n 19`, avec un script placé hors du projet.

Étiquettes utilisées : **MESURÉ** (observé ici, avec la source), **LU** (constaté dans le code, fichier:ligne), **ESTIMÉ** (calcul ou hypothèse, jamais une mesure).

## 0. Résumé

1. **Le principal gisement restant n'est ni le moteur, ni l'IPC, ni Python. Il vient de l'ordonnancement.** La collecte (`collect_v2`) et le PPO avancent leurs environnements en **pas synchronisés** : chaque pas attend le moteur le plus lent. Or les parties sont très hétérogènes (cartes de 20 à 400 bots, début ou fin de partie). Sur la collecte DAgger en cours, la machine n'est occupée qu'à **58 à 61 %** (MESURÉ, deux fenêtres de 20 et 30 s). Deux moteurs sur quatre tournent à 15–25 % de CPU : ils attendent. Un modèle construit à partir des durées réelles des parties d'évaluation donne une efficacité de la barrière de **0,60 à 0,65 à 4 environnements** et de 0,53 à 0,57 à 8 (ESTIMÉ, §2.3). Les deux constats concordent. Gain ESTIMÉ en supprimant la barrière : **×1,3 à ×1,6** en décisions/s pour la collecte. Pour le PPO, le gain est du même ordre, mais certaines variantes changent l'algorithme.
2. **Un gain gratuit et immédiat :** la collecte DAgger fait l'inférence de l'élève sur CPU sans limiter les threads PyTorch. Trois threads auxiliaires consomment **3 × 15 % d'un cœur** (MESURÉ). Le journal indique que l'inférence est identique bit à bit à 1, 2 ou 4 threads (`ofsi/rl2/ppo2.py:17`). La règle du projet impose d'ailleurs `set_num_threads(1)` dans les pools PyTorch (skill d'intégrité, §5). Il suffit de lancer avec `OMP_NUM_THREADS=1`, sans changer le code.
3. **Réutiliser le calcul déjà fait** (nouvelle piste) : les campagnes d'échange d'agent (`switch:K:A|B`) et les extensions d'horizon (1000 → 2500) rejouent intégralement des préfixes de parties déjà simulés. Un point de reprise par snapshot exact économiserait ESTIMÉ 30 à 60 % du coût de ces campagnes. La fidélité est vérifiable par `snaphash`.
4. **Ce qui ne vaut pas l'effort** (je conteste ou confirme les audits précédents, chiffres à l'appui) :
   - l'évaluation `eval_big` est déjà efficace à 97 % (MESURÉ sur 2 campagnes) ;
   - le GC de V8 ne représente que 3 à 5 % du CPU (MESURÉ, micro-sonde) ;
   - un protocole binaire ou la fusion des allers-retours IPC rapporterait au plus quelques pourcents (les threads Python de transport sont à 0,4 % d'un cœur, MESURÉ) ;
   - réécrire le moteur en Rust serait **non rentable**, et des noyaux Rust ponctuels ne dépasseraient pas environ 5–8 %.

## 1. Ce qui s'exécute réellement (chaîne lue dans le code)

- **Moteur.** Chaque environnement est un processus `node --import tsx osi/daemon.mts`, avec cwd `vendor/openfront-engine` (`ofsi/client.py:21`). Le démon lit des requêtes JSON ligne par ligne et les traite dans une chaîne de promesses (`adapter/daemon.mts:47-49`). Une décision consiste à exécuter `step_state` : 20 appels à `env.stepTick`, puis `state2` et `costs` (`adapter/daemon.mts:83-92`). `stepTick` appelle `GameRunner.addTurn` puis `executeNextTick` (`adapter/env.mts:85-88`). Ce dernier exécute toutes les `Execution`, `toUpdate` par joueur et un hash tous les 10 ticks (`packages/engine/src/game/GameImpl.ts:640-700`). La présentation est neutralisée par `viewless`. Quatre noyaux sont remplacés à l'identique par `ticks.mts` (défaut ON, `adapter/daemon.mts:18-19`).
- **Python, par environnement.** Le code est dans `Session` (`ofsi/rl2/env2.py`). Après `step_state` viennent des appels `cands` facultatifs avec durée de vie en décisions : boat 8, tiles 4, upgrade 4, nuke 3, warship 6 (`env2.py:7, 41-56`), plus `grid2` toutes les 5 décisions (`env2.py:58-62`). Cela fait en moyenne environ 1,5 à 2 allers-retours par décision (ESTIMÉ d'après les durées de vie).
- **Collecte BC/DAgger.** `collect_v2.py` utilise `VecEnv2`, c'est-à-dire des **threads** dans un seul processus (`collect_v2.py:50`). La boucle principale est **séquentielle** sur les environnements : professeur, élève CPU en batch 1, `pack` (`collect_v2.py:65-78`). Elle appelle ensuite `env.step`, qui fait `pool.map` et **attend tous les environnements** (`vecenv2.py:69-72`).
- **PPO.** `ppo2.py --proc-env` utilise un processus Python par moteur (`vecenv2_proc.py`), mais le pas reste **synchronisé** (`vecenv2_proc.py:42-45`). La boucle est : T = 64 pas synchronisés → inférence en batch → apprentissage sur CPU pendant que **tous les moteurs attendent** (`ppo2.py:110-128`).
- **Évaluation.** `eval_big.py` utilise `mp.Pool(4).imap_unordered`, une partie par tâche, **sans barrière** (`eval_big.py:209-211`), avec `torch.set_num_threads(1)` (`eval_big.py:89`).

## 2. Faits mesurés pendant l'audit

### 2.1 Collecte DAgger en cours

Commande : `collect_v2 --envs 4 --teacher v5 --student … --beta 0.5`, cartes réelles, 20 à 200 bots. Échantillonnage passif de `/proc/<pid>/task/*/stat` (script `cpusample.py` dans le scratchpad, hors projet).

| fenêtre | machine occupée | moteurs (thread principal) | Python principal | 3 threads torch auxiliaires |
|---|---|---|---|---|
| 20 s | **57,9 %** de 4 CPU | 51 / 15 / 46 / 59 % | 7,6 % | 3 × 8,5 % |
| 30 s | **60,9 %** | 55 / 51 / 22 / 15 % | 15,9 % | 3 × 15,5 % |

- Les 4 threads du `ThreadPool` (json.loads, `build_obs`) sont à **0,4 %** chacun : Python « utile » n'est pas le goulot.
- Débit affiché par la collecte : **14–15 déc/s** (log `/tmp/dagger_spawn_it1.log`).
- Lecture : environ 40 % du CPU est inoccupé et, à chaque instant, un ou deux moteurs attendent la barrière. Ce n'est pas un problème de vitesse du moteur.

### 2.2 PPO réel (`runs/real_v3_ppo_d3{,b}/metrics.jsonl`)

- d3 : collecte 5 320 s et apprentissage 1 454 s, soit **21,5 %** du temps en apprentissage, moteurs à l'arrêt.
- d3b : 7 150 s et 1 413 s (**16,5 %**). Débit global **4,8 à 5,9 déc/s** avec 4 environnements ; derniers updates **≈ 3 déc/s** (64 pas synchronisés en 73–77 s, soit ≈ 1,15 s par pas).

### 2.3 Évaluations (`benchmarks/long_ppo_d3b_n30.json`, `sel_spawn_latest_sg_n30.json`)

- **Efficacité parallèle d'`eval_big`** = Σ secondes des parties / (4 × durée murale) = 5 453 / (4 × 1 402) = **0,97**, et 6 072 / (4 × 1 539) = **0,99** (MESURÉ, calcul sur les fichiers).
- **Hétérogénéité réelle** : de 13 à 925 s par partie, de 110 à 680 ms par décision (Europe en fin de partie : 450–680 ms/déc, contre environ 60 ms/déc au début d'une partie World:100).
- **Modèle de barrière (ESTIMÉ)** : on tire au hasard des « emplacements de décision » parmi ces parties, pondérés par le nombre de décisions, et on calcule E[moyenne] / E[max de n]. Résultat : 0,65 et 0,60 pour n = 4 ; 0,57 et 0,53 pour n = 8. Le modèle ignore la variance à l'intérieur d'une partie, donc il est optimiste. Il concorde avec les 58–61 % de 2.1.

### 2.4 GC de V8 (micro-sonde `gcprobe.mts`, scratchpad, moteur réel, voie par défaut, 0 agent, sous charge)

| configuration | part du CPU en GC |
|---|---|
| Europe:20, 400 ticks | 5,4 % |
| World:100, 600 ticks | 4,0 % |
| World:100 avec `--max-semi-space-size=32` | 3,0 % |

Plafond ESTIMÉ du réglage du GC : **≤ 2 %**. Non rentable ; le profil existant en fin de partie (`perf/results_view/prof_final_Europe_20_all.phases.txt`) donne d'ailleurs 1,0 à 1,5 % de GC. Limite : mesure en début et milieu de partie seulement.

## 3. Propositions, classées par rapport gain / risque

### P1 — Collecte asynchrone par épisode (gain ESTIMÉ ×1,3–1,6 ; fidélité du moteur intacte)

**Constat.**
- La barrière (`vecenv2.py:69-72`) et la section décisionnelle séquentielle (`collect_v2.py:65-78`) laissent environ 40 % du CPU inoccupé (MESURÉ).
- `VecEnv2Proc` ne sert pas les professeurs scriptés (`vecenv2_proc.py:5`), d'où l'usage des threads.

**Proposition.** Remplacer, pour `collect_v2` (et `eval2` ou `autotune` si utile), la boucle synchronisée par N processus travailleurs (N = nombre de cœurs, voire plus, cf. variante). Chaque travailleur exécute de bout en bout un épisode **pris dans une liste pré-calculée et déterministe** : (id, config, graine moteur, graine professeur, graine élève). Il écrit ses tableaux par épisode, et le processus principal les agrège par id.
- Le professeur et l'élève vivent dans le travailleur, avec `torch.set_num_threads(1)` et un RNG isolé par épisode (`NeuralAgent(..., isolate_rng=True)`, `league.py:46-51`).
- Le critère d'arrêt devient « liste d'épisodes terminée », et non plus « N décisions ». Sinon les cartes rapides seraient sur-représentées, par simple effet de vitesse.

**Effets de bord bénéfiques.** La collecte devient **reproductible indépendamment de l'ordonnancement**, ce qu'elle n'est pas aujourd'hui (LU) :
- les tirages de `cfg()` (`collect_v2.py:46-49`, RNG partagé) et `self.counter += 1` (`vecenv2.py:42`) sont appelés depuis les threads du pool (`vecenv2.py:66`) lorsque plusieurs épisodes finissent au même pas. L'ordre dépend donc de l'ordonnanceur, et des compteurs en double sont possibles (course de données non observée, mais possible au vu du code) ;
- les graines des professeurs dépendent de l'ordre de fin (`collect_v2.py:95`) ;
- les élèves partagent le RNG global de torch (`league.py:51`).

**Défaut annexe trouvé (hors performance, à corriger dans le même travail).** `collect_v2` construit `VecEnv2` sans `seed_ns` (`collect_v2.py:50`). Toutes les collectes passées et futures utilisent donc les mêmes graines moteur `w00000001, w00000002…` quel que soit `--seed`. Seul le tirage carte/bots diffère. Deux collectes, ou deux processus lancés en parallèle, rejouent la même graine sur la même configuration avec une probabilité ESTIMÉE d'environ 2,5 % par indice d'épisode (10 cartes × 4 tailles). C'est une perte de diversité, pas une erreur de simulation. Le correctif STR-042 n'a été appliqué qu'au PPO (`ppo2.py:104`).

**Estimation.**
- Plafond CPU : de 0,58–0,61 à environ 0,90–0,95 d'occupation, soit ×1,5–1,6.
- Une partie de ce gain sera perdue par la contention (4 vCPU dont la topologie physique est inconnue) et par le coût Python par processus.
- Fourchette annoncée : **×1,3–1,6 déc/s** (ESTIMÉ).
- Variante sans changer le code de simulation : lancer **deux** collectes de 4 environnements en parallèle, ce qui remplit les trous de la barrière. Coût : RAM environ +3 Go (0,7–0,9 Go par moteur MESURÉ via `%MEM`), et **seulement après** correction de `seed_ns`.

**Validation de la fidélité** (les deux voies doivent produire des épisodes identiques bit à bit) :
1. même liste de 12 épisodes, exécutée avec 1 travailleur puis avec 4 travailleurs : SHA-256 par épisode des tableaux `pack(o)`, labels, actions exécutées, récompenses, issue → égalité exacte ;
2. un épisode de la nouvelle voie comparé à un épisode de l'ancienne `VecEnv2(1)` avec la même graine : égalité exacte ;
3. `perf/diff_engine.py --snaphash` n'est pas concerné : le moteur n'est pas touché.

**Validation du gain.** Sous `flock`, machine libre, A/B entrelacés sur **la même liste d'épisodes réels** (cartes et bots de la collecte), en déc/s **et** en épisodes/heure, avec le CPU occupé relevé en parallèle.

### P1bis — `OMP_NUM_THREADS=1` pour la collecte DAgger (gratuit, immédiat)

- `collect_v2.py:57` crée `NeuralAgent(device="cpu")` sans limiter les threads. Trois threads auxiliaires mesurés à 8,5–15,5 % chacun, soit jusqu'à environ 0,45 cœur. Cela contrevient à la règle §5 du skill d'intégrité.
- Identité : `ppo2.py:17` affirme l'inférence identique bit à bit à 1, 2 et 4 threads. Pour `collect_v2`, cela reste à vérifier par le test 1 de P1 (comparaison de deux exécutions).
- Gain ESTIMÉ : 5–10 % de CPU libéré. L'effet sur la latence de la section séquentielle est incertain : l'inférence en batch 1 profite peu du multithread.

### P2 — PPO : rollouts asynchrones et recouvrement de l'apprentissage (gain ESTIMÉ ×1,2–1,5 ; change l'algorithme, A/B obligatoire)

Trois leviers, à évaluer séparément :
- **(a) Inférence dynamique** : inférer pour les environnements prêts plutôt qu'attendre tous les environnements. La politique est figée pendant le rollout, donc la loi des trajectoires est inchangée.
  - Avec T fixe par environnement, le gain se limite au lissage de la variance à l'intérieur d'une partie : faible.
  - Le vrai gain demande de **sur-souscrire** (par exemple 8 environnements × T = 32 au lieu de 4 × 64, même lot de 256) ou d'accepter des segments de longueur variable. Les segments variables biaisent vers les parties rapides : à proscrire sans pondération.
  - 8 × 32 change le compromis biais/variance de la GAE : c'est un changement d'hyperparamètre déclaré.
- **(b) Recouvrir l'apprentissage** : 16–21 % du temps mural (MESURÉ) se passe moteurs à l'arrêt. Collecter le rollout u+1 avec la politique u−1 pendant l'apprentissage de u (PPO à retard 1, logp du comportement enregistré) est un changement d'algorithme (hors politique d'un update).
  - Sur 4 cœurs, l'apprentissage CPU (4 threads) et les moteurs se concurrencent : gain réel ESTIMÉ +5–15 %, pas +20 %.
  - Sur la machine Windows (GPU, apprentissage à 3,3 % selon `PERF_AUDIT_PLAN.md`), ce levier est quasi nul.
- **(c)** Le réglage `torch.set_num_threads` pendant la collecte est déjà étudié (`OFSI_INFER_THREADS`) et ne rapporte rien. Je ne le reprends pas.

Validation :
- fidélité de la simulation : inchangée, le moteur n'est pas touché ;
- équivalence statistique : courbes d'apprentissage appariées (graines, budget en décisions), KL et clipfrac, puis évaluation de sélection à protocole égal, avec la puissance calculée **avant**. Aucun bit à bit attendu.

### P3 — Réutiliser les préfixes simulés par snapshot (gain ESTIMÉ 30–60 % sur les campagnes concernées)

- `switch:K:A|B` (`eval_big.py:128-131`) rejoue les K premières décisions de A, déjà jouées par l'évaluation « A pur » avec **les mêmes graines**. Si A est déterministe à graine égale, ce préfixe est identique.
- De même, l'extension 1000 → 2500 (journal, STR-039/041) a rejoué les 1000 premières décisions.

**Proposition.** À la décision K (ou à l'horizon de censure), enregistrer :
- `env.snapshot()` (`adapter/env.mts:90`) ;
- l'état Python complet : cache de candidats et durées de vie, `grid`/`grid_at`, `pot`, `step_i`, état RNG de l'agent (isolé), ledger, compteurs.

Reprendre ensuite depuis cet enregistrement.

**Risques.**
- La restauration pendant un MIRV en vol échoue déjà dans la référence (journal, STR-064) : il faut un repli « rejouer depuis zéro » si la restauration échoue.
- La sérialisation de l'état Python est fastidieuse et fragile : tout champ oublié casse l'identité.
- La taille des snapshots n'a pas été mesurée ici.

**Validation.** Pour chaque partie, exécution continue contre exécution reprise : `snaphash` égal à **chaque décision** après K, et mêmes actions, récompenses et issue. C'est un test négatif : omettre volontairement un champ doit être détecté.

**Rentabilité.** Seulement si ces campagnes se répètent ; sinon, ne pas l'implémenter.

### P4 — Évaluation `eval_big` : rien de substantiel

- Efficacité de 97–99 % (MESURÉ, §2.3). La queue de distribution coûte environ 3 %. Un ordonnancement « plus longue partie d'abord » (par carte et nombre de bots) le récupérerait au mieux, ce qui est **non rentable**.
- Sur-souscrire (5–6 workers pour 4 cœurs) pour recouvrir les échanges Python ↔ Node : gain ESTIMÉ ≤ 5 %, à mesurer. Les résultats ne dépendent pas de l'ordonnancement (une graine par partie).

## 4. Pistes examinées et écartées (avec justification)

- **Réécrire le moteur en Rust (ou en C++/WASM).**
  - Taille : environ 58 000 lignes TS (engine 42 134, engine-lib 4 511, engine-api 5 655, shared 5 887 ; compté avec `wc`).
  - Fidélité : il faudrait reproduire exactement PseudoRandom, DetMath, l'ordre d'itération des Map/Set JS, l'IA des nations, le pathfinding HPA* et le lissage.
  - Maintenance : chaque mise à jour du moteur officiel casserait l'équivalence.
  - Le gain par tick (ESTIMÉ ×2–5) ne compense ni des mois de travail, ni l'impossibilité de prouver l'identité au-delà des parties testées. **Non rentable.**
- **Noyaux Rust ponctuels (flood fill, clusters, TileSet).** Je confirme la conclusion STR-064 et la nuance :
  - `removeClusters` représente encore environ 10,7 % du CPU après `ticks.mts` (World) ; TileSet add/delete environ 8 % (profil `prof_final_Europe_20`) ;
  - V8 sur `Uint16Array` est déjà proche du natif, et l'état du jeu vit dans des objets JS (TileSet, Set de frontière) qu'il faudrait marshaller ;
  - plafond ESTIMÉ : **5–8 %**. Non prioritaire.
- **Protocole binaire, fusion des allers-retours, observations construites côté Node.** Les threads Python de transport sont à 0,4 % d'un cœur et Python « utile » à environ 3 % (MESURÉ ici et dans le journal). La latence de 1,5–2 allers-retours par décision est négligeable devant 20 ticks (de 60 à plus de 600 ms par décision). Gain ≤ 3 % : **non rentable**.
- **GC et drapeaux V8** : ≤ 2 % (§2.4).
- **`worker_threads` (N moteurs par processus)** : économise de la mémoire et du démarrage, pas du CPU de simulation. Utile seulement si la RAM devenait la limite de la sur-souscription (P1, variante à 8 moteurs).
- **Hash tous les 10 ticks** (`GameImpl.ts:688`) : somme sur les joueurs et leurs unités, coût négligeable ; c'est en outre un signal d'identité. À garder.
- **Moteur JS alternatif (Bun/JSC)** : rien ne garantit les mêmes résultats pour `Math.*` hors DetMath, ni le même ordre d'itération. Rejeté.

## 5. Ce que je conteste dans les conclusions précédentes

- **« Le moteur domine (≈ 85 %), il n'y a plus de levier. »** C'est vrai *dans un processus démon*, mais faux au niveau du système pour la collecte et le PPO : environ 40 % du CPU de la machine ne sert à rien pendant la collecte (MESURÉ). La loi d'Amdahl appliquée au seul démon a masqué ce temps perdu entre les processus.
- **« PPO --proc-env ≈ ×2. »** Cette mesure a été faite sur Onion, une petite carte homogène. Sur le curriculum réel hétérogène, la barrière coûte environ 35–40 % (ESTIMÉ, §2.3). `--proc-env` corrige le GIL, pas la barrière.
- **« Gain de bout en bout du Python ≈ 0 sur PPO réel. »** C'est cohérent : le problème n'est pas Python mais la synchronisation.

## 6. Plan de validation recommandé (à exécuter quand les cœurs sont libres)

1. **P1bis** : deux exécutions courtes de `collect_v2` sur la même configuration, avec `OMP_NUM_THREADS=4` puis `1`, épisodes identiques (après correction de `seed_ns` et des graines par épisode, sinon la comparaison est impossible à cause du non-déterminisme existant).
2. **P1** : test d'identité 1 travailleur contre 4 travailleurs (SHA par épisode), puis A/B sous `flock` sur une liste de 16 à 24 épisodes réels (cartes de la collecte, 20 à 200 bots), en déc/s, épisodes/h et CPU occupé.
3. **P2** : A/B PPO apparié (budget de 40 000 décisions, 2 graines minimum) en temps mural jusqu'à budget égal et sur les métriques d'apprentissage, puis sélection à protocole égal, puissance calculée **avant**.
4. **P3** : seulement si de nouvelles campagnes d'échange ou d'extension sont prévues ; test `snaphash` continu contre repris, plus le test négatif.

## 7. Limites de cet audit

- Aucune mesure de débit comparative n'a été faite : toutes les estimations de gain sont **ESTIMÉES**.
- Les deux fenêtres CPU ne couvrent qu'environ 50 s d'une seule collecte.
- Le modèle de barrière repose sur deux campagnes d'évaluation, avec des durées mesurées à 4 processus concurrents.
- La topologie physique des 4 vCPU est inconnue.
- La sonde GC ne couvre ni la fin de partie ni des agents actifs.
- Rien n'a été testé sous Windows.
