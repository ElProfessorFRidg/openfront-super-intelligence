# OFSI Neural Lab — plan, état et pilote (STR-071 / STR-072), 2026-12-02

Étiquettes de preuve : **OBSERVÉ** (constaté une fois, sans test) · **CORRÉLÉ** (association mesurée, avec contrôle) · **CAUSAL LOCAL** (intervention sur le réseau, à états fixés, avec contrôles) · **GÉNÉRALISÉ** (répliqué sur autres checkpoints / cartes / parties inédites) · **HYPOTHÈSE** (non testé).
Statuts : **[F]** fait lu dans le code · **[M]** mesuré ici · **[E]** estimé · **[O]** objectif / critère pré-enregistré.
Aucun entraînement lancé. Calculs : CPU, `nice -n 19`, un processus, pendant l'entraînement BC en cours. Checkpoints et `data/val_common_v3` lus en LECTURE SEULE ; rien n'est écrit dans `runs/`, `data/`, `benchmarks/` ; aucune règle du jeu modifiée. Aucun code externe copié (dépôt `anthropics/jacobian-lens` : méthode seulement, d'après la note STR-072 ; fichier LICENSE NON vérifié par moi, aucune réutilisation).

## 1. État de départ (lecture du code) [F]

- `PolicyV2` (`ofsi/rl2/model.py`) : encodeurs d'entités (self, 64 joueurs, 48 unités propres, 16 attaques), grille 4×32×32 → conv → 64 jetons, Transformer pré-norme d=128, 4 couches, 4 têtes, `ctx = out_norm(h)[:, 0]` (jeton self). Décodeur autorégressif (3 sous-actions) type → pointeur → fraction, valeur sur `ctx`.
- **Goulot structurel** : le décodeur ne lit le Transformer QUE par `ctx` (jeton self final). La banque de candidats (`bank_emb`) ne passe PAS par le Transformer : le choix de la cible combine `ctx` et des caractéristiques brutes de candidats. Toute « pensée » exploitable par le décodeur doit donc transiter par un seul vecteur de 128 dimensions par décision → c'est le site naturel de patching / steering / lentille.
- Jetons d'attaque entrante : `[0, troupes/max, retraite, 1, 0, 0]` — **l'identité de l'attaquant n'est pas observée** (state2 la fournit, `build_obs` la jette). Une contre-attaque ciblée sur l'attaquant ne peut venir que de corrélations indirectes (joueurs frontaliers, relation).
- Pas de mémoire récurrente : aucune représentation multi-tick n'est possible au-delà de ce que l'observation contient (pas de preuve de planification interne à chercher dans ce modèle).

## 2. Livré (module `ofsi/rl2/neural_lab/`)

| Fichier | Rôle | Vérification |
|---|---|---|
| `hooks.py` | `Recorder` opt-in : capture/édition `emb`, `L0..L3`, `final`, `value`, `q`, `type_logits`, `param_logits`, `bank_k` ; décomposition attention/MLP recalculée ; disposition des jetons (règle PACKENC reproduite) ; éditions `set_token`, `add_to_token`, `project_token`, `identity_edit` | identité bit à bit sorties + état RNG hooks OFF/ON (inference_mode et no_grad), sham à tous les sites |
| `heads.py` | décodeur du 1er sous-pas recalculé (log-probas de types sur support légal, valeur, fraction conditionnelle, pointeur) | égalité avec `PolicyV2.act` (type_probs0, valeur, param_logits teacher-forced) |
| `forge.py` + `scenarios/menace_reserve_v1.json` | Scenario Forge : DSL JSON versionné + validateur ; exécuteur `MultiSession` (politique slot 0 libre, adversaire slot 1 piloté par le harnais via intents légaux), bifurcation par snapshot, portes de fidélité, bras appariés, réinjection d'éditions dans le moteur | tests moteur : snaphash et observation identiques après restore, déterminisme de deux branches, manipulation visible, sham réinjecté = naturel |
| `probes.py`, `data.py` | sondes logistiques / ridge numpy, split par épisodes ET par cartes, IC bootstrap par groupes, labels permutés (10 permutations) ; baselines entrées brutes et réseau non entraîné | test : signal planté détecté, labels permutés au hasard |
| `patching.py` | mesures d'effet sur support légal commun, directions aléatoires de même norme, bases aléatoires | — |
| `jacobian.py` | Action Jacobian Lens : J = ∂z/∂h(l, rôle) par autograd (gradient eval, pas inference_mode), z = log-odds type vs STOP (avant masque : aucun logit sentinelle) + valeur ; moyenne sur lignes légales ; différences finies float64 ; split-half | différences finies : erreur relative ~1e-10 |
| `pilot.py` | pilote de bout en bout : `engine` → `analyse` → `lens` → `report` ; **pré-enregistrement figé dans le code (constante PREREG) et commité AVANT exécution** | — |
| `test_neural_lab.py` | tests PASS/FAIL (`--engine` pour le moteur) | voir § 4 |

Constat technique [M] : poser un hook PyTorch sur une `TransformerEncoderLayer` **désactive son chemin fusionné** (fast path) et change les sorties au niveau de l'arrondi (écart valeur ~1,6e-7) : une instrumentation naïve n'est PAS à identité. `Recorder` remplace donc temporairement la boucle de `TransformerEncoder.forward` par une boucle équivalente (aucun hook sur les couches) ; identité bit à bit vérifiée.

## 3. Faisabilité et place dans la file

- Coûts mesurés (machine chargée par le BC, indicatifs) : instance de scénario complète (mise en place légale + 3 bras × 2 graines × 20 décisions + 4 réinjections) ≈ 90 s ; lentille jacobienne ≈ 1,2 s/état (5 couches × 2 rôles) ; sondes sur 3 000 états < 1 min. Aucun GPU nécessaire. [M]
- Place dans la file CPU (proposition) : le Neural Lab ne consomme qu'un cœur à la fois et ne touche pas aux workers d'entraînement → il peut s'intercaler entre les tâches de la file (BC spawn it1 → évaluation appariée → STR-067 → OFSO-0) sans les retarder notablement ; **il ne remplace pas STR-070** (benchmark commun) : aucun résultat du lab n'est une mesure de force. Synergie OFSO : le Forge (snapshots légaux, adversaire scripté, bras appariés à RNG commun) est réutilisable tel quel pour les contrefactuels d'OFSO-0.
- SCR (STR-072 C) : **différée** — pré-requis : savoir ce qui est décodable (§ 5) et disposer de labels issus de rollouts vérifiés (le Forge en fournit le cadre).

## 4. Tests

`OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share nice -n 19 python ofsi/rl2/neural_lab/test_neural_lab.py --ckpt runs/_snap/spawn_e07.pt --engine` → **34 PASS, 0 FAIL, 0 SKIP** [M] (6 états de `val_common_v3` + une instance moteur Europe/20 bots, `OFSI_FAST=1`). Couvre : identité sorties/RNG hooks OFF/ON (inference_mode, no_grad), décomposition attention/MLP (erreur max 1,7e-6 : chemin non fusionné vs fusionné), ctx = jeton self final, sham, décodeur recalculé = `act`, patch du jeton self en dernière couche = transport de ctx, disposition PACKENC, différences finies du jacobien (erreur relative max ~5e-10, float64), sondes (signal planté AUC 0,95 ; labels permutés 0,45), DSL (6 refus attendus dont script adressé à la politique), moteur (bifurcation, snaphash et observation identiques après restore, déterminisme de deux branches, même action de la politique en S dans tous les bras, attaque visible en A et absente en C, sham réinjecté identique au naturel, aucune clé supplémentaire dans l'observation de la politique).
Le premier essai a ÉCHOUÉ 5 tests d'identité : c'est ce qui a révélé le contournement du fast path par les hooks de couche (corrigé, voir § 2). Un deuxième échec réel (attaque de l'adversaire invisible) a révélé l'annulation des attaques opposées dans le moteur → critère de bifurcation pré-traitement `policy_not_engaging_adversary` (§ 5).

## 5. Pilote menace/réserve — résultats

Rapport complet (tous résultats, y compris négatifs, tailles, IC, contrôles, provenance) : `reports/neural_lab/pilot_menace_reserve_v1.json`. Checkpoint `runs/_snap/spawn_e07.pt` (sha256 `29fcf4c3…c5ef8`, conforme au fichier .sha256), v3, fracs fine, `OFSI_SPAWNFEAT=share`, `OFSI_FAST=1` (fixé par le DSL ; le champ `env.OFSI_FAST` de la provenance vaut null car posé ensuite par l'exécuteur). Pré-enregistrement : constante `PREREG` de `pilot.py`, commit e027755 AVANT exécution. Reproduction : commandes en tête de `pilot.py` (lot 1 graines 0–23, lot 2 `--start 24 --n-total 72`).

### 5.1 Scénario et rendement [M]
- Europe, 20 bots, Medium. Adversaire = vrai joueur du moteur piloté par le harnais (apparition au candidat le plus proche ≥ 20 tuiles, expansion neutre 25 %), politique libre. Bifurcation quand l'adversaire peut légalement attaquer la politique, a ≥ 60 % de ses troupes, et que la politique ne l'attaque pas déjà ni ne le cible dans sa décision S (critère PRÉ-TRAITEMENT, identique dans tous les bras ; ajouté après un test qui a montré que des attaques opposées s'annulent dans le moteur et rendent la manipulation invisible).
- 72 graines (24 prévues ; extension à 72 décidée sur le RENDEMENT 9/24 avant toute analyse des contrastes, commit a5c3760) : **28 bifurcations, 38 morts de la politique AVANT bifurcation**, 3 sans bifurcation en 150 décisions, 3 morts de l'adversaire. Les morts précoces de la politique à côté d'un voisin proche sont elles-mêmes un signal (cohérent avec la mortalité observée du BC-spawn, journal) mais ne sont pas analysées ici. **Biais de sélection** : les instances retenues sont celles où la politique survit à un voisin proche.
- Portes de fidélité : 28/28 passées (snaphash et observation identiques après restore, déterminisme de deux branches) avec `OFSI_FAST=1` ; sham réinjecté identique au naturel : 20/20. Vérification de manipulation : 8 exclusions (attaque A invisible à S+1 : absorbée / repoussée en 20 ticks) → **20 paires valides** ; l'attaque faible B est visible dans 14/20.

### 5.2 Comportement apparié A (≈80 % des troupes de l'adversaire ; fraction réelle = niveau de grille le plus proche, 0,68) vs B (≈5 %), 1er sous-pas à S+1, n = 20 instances [M]
| Mesure | A − B moyenne [IC95 bootstrap] | signes (+/−) | p signe exact | Holm | Étiquette |
|---|---|---|---|---|---|
| valeur | +0,0025 [+0,0012 ; +0,0042] | 16/4 | 0,012 | rejet (p_adj 0,024) | CAUSAL LOCAL — **sens OPPOSÉ à H1** (la valeur monte sous attaque massive) |
| log-odds agressif vs STOP | −0,068 [−0,091 ; −0,047] | 0/20 | 2e-6 | rejet | CAUSAL LOCAL (H2, branche « moins d'agression ») |
| fraction espérée ATTACK_NEUTRAL | −0,003 [−0,005 ; −0,001] | 6/14 | 0,12 | non rejet | OBSERVÉ, non concluant |
| (exploratoire) fraction espérée ATTACK_PLAYER sur l'adversaire | −0,095 [−0,114 ; −0,075] | 0/20 | 2e-6 | — | exploratoire |
| (exploratoire) P(pointeur = adversaire \| ATTACK_PLAYER) | +0,14 [+0,03 ; +0,27] | 16/0 | 3e-5 | — | exploratoire |
| KL des types (support commun ; masques identiques 20/20) | 0,0013 [0,0007 ; 0,0021] | — | — | — | — |

Lecture : les effets sont **statistiquement nets mais minuscules** en probabilité (KL ~1e-3 ; P(ATTACK_PLAYER) −1,6 point). Sous menace massive, la politique vise un peu plus l'attaquant mais avec une fraction plus faible et attaque un peu moins au total. **Ce n'est pas une preuve de « bonne » réponse** : aucune issue de jeu n'a été montrée meilleure. Covariable non séparable : l'adversaire a envoyé ses troupes (son jeton joueur change) — voir patching par groupe.

### 5.3 Où passe le contraste (patching hors moteur, mêmes états, masques de B conservés) [M, CAUSAL LOCAL]
- Jeton self, A→B : part récupérée du contraste (médiane) — log-odds agressif : emb 0,44 · L0 0,64 · L1 0,84 · L2 0,99 · L3 1,00 ; valeur (11 paires avec |ΔV| ≥ 1e-3) : ≈ 0,96–1,0 dès emb. Patch inverse B→A symétrique. L3 = 1,00 est un contrôle d'implémentation (ctx = jeton self), pas une découverte.
- Groupes d'entrées : vecteur `self` (contient troupes entrantes/max et troupes propres) 0,44 (log-odds) / 0,96 (valeur) ; jetons `joueurs` 0,53 (log-odds) / ≈0 (valeur) ; jetons `attaques` 0,03 / 0,02 ; grille ≈ 0 ; unités 0. → la menace atteint la décision surtout par le **résumé scalaire du vecteur self** et par le changement du jeton de l'adversaire, presque pas par le jeton d'attaque entrante.
- Steering (direction moyenne h_A − h_B estimée sur 10 instances paires, testée sur 10 impaires) : dose-réponse monotone et quasi linéaire (log-odds agressif L2 : α 0,25/0,5/1/2 → −0,012/−0,024/−0,047/−0,095 ; à α=1 ≈ 70 % du contraste naturel) ; directions aléatoires de même norme : +0,004 à +0,012 (sens opposé, ~10× plus faible) ; α=0 = sham exact. → CAUSAL LOCAL sur instances tenues à l'écart (même scénario, même carte : **pas GÉNÉRALISÉ**).
- Ablation de la direction sur les états A (n=7 de test avec |ΔV| suffisant) : récupération médiane 0,06–0,41, IC incluant 0 → **non concluant**.

### 5.4 Réinjection dans le moteur réel (20 instances × 2 graines, 20 décisions) [M]
- Patch A→B (ctx entier) : première action changée 4/40 (contrôle aléatoire même norme : 3/40) ; tuiles à 20 décisions +42 [+4 ; +106] (sur ~10⁴–10⁵ tuiles) ; survie : 1 discordance. Patch B→A : 5/40 actions changées, aucun effet mesurable. **Négatif** : l'effet de la représentation de menace sur les actions échantillonnées est trop faible pour changer le jeu à cette échelle.
- A naturel vs B naturel (effet de l'attaque elle-même) : −3 196 tuiles à 5 décisions [−5 159 ; −1 806], 4 morts en A seulement (McNemar p=0,125). Puissance McNemar à 40 « paires » (optimiste : répétitions RNG non indépendantes) : 13 % pour +10 pts, 57 % pour +20 pts.

### 5.5 Sondes (data/val_common_v3, 3 000 états hors apparition, 5 cartes) [M, CORRÉLÉ]
- `dead_within_20` (issue FUTURE, jamais donnée à la politique ; 223 positifs) — AUC test par épisodes / par cartes tenues à l'écart (Asia, World) : entrées brutes 0,92 / 0,94 ; ctx final 0,95 / 0,94 ; L1 0,88 / 0,95 ; **réseau non entraîné** 0,82 / 0,86 ; labels permutés 0,50 (max sur 10 : 0,54). → le risque de mort à court terme est décodable, mais **presque autant depuis les entrées brutes** : aucune preuve que le réseau construit une représentation de risque au-delà de ses entrées ; et décodable ≠ utilisé.
- `threat` (entrée, contrôle positif) : R² ≈ 1,0 entrées brutes et emb, 0,99 en L3, 0,72–0,80 au ctx final (information partiellement comprimée par out_norm), réseau non entraîné 0,99 : la sonde fonctionne ; la compression finale est un fait observé, pas une explication.

### 5.6 Action Jacobian Lens (240 états, 40 épisodes ; J̄ estimé sur Africa/Europe/SouthAmerica, évalué sur Asia/World) [M]
- Différences finies float64 : erreur relative max 7e-10 (36 tests). Coût ≈ 1,1 s/état (5 couches × 2 rôles).
- Stabilité split-half (cosinus moyen des lignes de J̄, jeton self) : emb 0,94 · L0 0,98 · L1 0,99 · L2 0,99 · L3 1,00 ; contrôle inter-sorties 0,43–0,73 (élevé : les sorties sont déjà très alignées). Grille → ctx après la dernière couche : J ≡ 0 (structurel, attendu).
- Fidélité sur cartes tenues à l'écart (corrélation prédiction linéaire J̄·(h−μ) vs écart réel) : valeur 0,33/0,54/0,63/0,75/0,81 (emb→L3) ; log-odds ATTACK_NEUTRAL 0,46/0,68/0,84/0,92/0,92 ; J aléatoire de même norme ≈ 0 ; « lentille directe » (out_norm + têtes sur h_l) 0,28/0,43/0,82/0,93/1,0 pour la valeur. La lentille moyenne est meilleure que la lentille directe aux couches basses pour certaines sorties, moins bonne ensuite.
- **Espace stratégique partagé (STR-072 B)** — critères pré-enregistrés C1 (split-half ≥ 0,8) : OUI ; C2 (top-4 capture ≥ 3× k/d sur cartes tenues à l'écart, ≥ 3 familles, > réseau non entraîné) : OUI (capture 0,71–0,99 vs 0,03 ; non entraîné 0,69) ; C3 (ablation top-4 ≥ 2× aléatoire) : OUI (KL ×292 et ×328, valeur ×8,3 et ×6,4). **Mais je juge ces critères peu discriminants a posteriori** : (i) toutes les sorties log-odds partagent le gradient de STOP (artefact de définition) ; (ii) ablater les directions de plus grande sensibilité fait toujours plus qu'un sous-espace aléatoire. Analyses POST-HOC (étiquetées, commit 9a6a562) : logits centrés par type → rang effectif 3,2–3,4, capture tenue à l'écart 0,77–0,80 par famille (attaque, construction, diplomatie), ablation ×196–232 (KL) ; même ablation sur le réseau NON entraîné ×17–23 (KL) et ×3,7–6,3 (valeur, comparable au réseau entraîné ×5,8).
- **Conclusion** : un sous-espace de ~3–4 dimensions du jeton self (couches 1–2) contrôle conjointement les logits de TOUTES les familles d'actions, de façon stable et transférable d'un groupe de cartes à l'autre — **CAUSAL LOCAL** (un checkpoint, états enregistrés). Pour la valeur, rien ne distingue le réseau entraîné d'un réseau aléatoire. Rien ici ne montre un « raisonnement stratégique » : le goulot architectural (un seul vecteur ctx → MLP de types partagé) suffit à produire un sous-espace commun ; l'hypothèse d'espace stratégique partagé au sens de STR-072 reste **HYPOTHÈSE** (ni démontrée, ni réfutée par ce pilote).

### 5.7 Limites
Une carte (Europe), un nombre de bots (20), un checkpoint, un adversaire scripté simple et passif après la bifurcation, 20 paires ; sélection des instances où la politique survit ; covariable troupes de l'adversaire ; mesures au 1er sous-pas (les 2e/3e sous-actions ne sont pas analysées) ; IC bootstrap par états dans la lentille (plusieurs états par épisode : optimistes) ; aucune comparaison inter-checkpoints faite (dagger3, PPO) ; aucune partie complète ni victoire officielle mesurée. Aucun de ces résultats n'est une mesure de force.

## 6. Prochaines étapes proposées (ordre)
1. Même pilote sur un 2e checkpoint (bc_v5_dagger3, BC-spawn e11) et une 2e carte : condition pour passer d'un résultat CAUSAL LOCAL à GÉNÉRALISÉ (réaligner les représentations par patching/CCA, jamais par indices bruts).
2. Familles « cible faible/piège » et « invasion navale légale » dans le même DSL (le Forge les supporte avec deux nouveaux intents ; l'escorte n'est pas exprimable dans l'espace d'actions actuel, cf. PLAN_VISION_ET_INVASION).
3. Diagnostic des morts précoces (38/72 ici) : snapshots avant la mort, classification observation absente / feature non décodable / décodable non utilisée / action rejetée (STR-071C.4). La sonde `dead_within_20` suggère que l'information est dans les entrées ; la question ouverte est l'usage.
4. SCR (STR-072 C) seulement après 1–3, avec labels issus de rollouts vérifiés par le Forge.
Pas de dashboard avant que ces étapes aient produit un résultat répliqué.
