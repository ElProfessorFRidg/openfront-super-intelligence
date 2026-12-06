# Portabilité cloud ↔ PC et critères de bascule (état au 2026-11-27)

Machines : **cloud** = Xeon 2,1 GHz, 4 cœurs, 15 Go, sans GPU (AMX bf16) · **PC** = Core Ultra 7 155H (16 cœurs / 22 threads), RTX 3050 6 Go, 32 Go, Windows 11.
Ce document sépare MESURÉ (avec source) et ESTIMÉ.

## 1. Transport des checkpoints (sans perdre les acquis)
| exigence | état | preuve |
|---|---|---|
| PC → cloud : charger un checkpoint produit sur GPU | **PROUVÉ** | `runs/init_bc`, `arm_B_bc`, `arm_D_both`… (produits sous Windows/CUDA) chargés et joués sur CPU ici (évaluations 48 parties) |
| cloud → PC : charger un checkpoint produit sur CPU | NON TESTÉ sur CUDA (standard `map_location`) ; format identique, tenseurs CPU, SHA-256 | `ofsi/rl2/ckpt_check.py` : « tenseurs_sur_cuda=false » |
| intégrité de bout en bout | PROUVÉ | `.sha256` vérifié à chaque `ckpt.load` ; corruption d'1 octet détectée (test) |
| corruption par Git/Windows (fins de ligne) | PRÉVENU | `.gitattributes` : `*.pt`/`*.npz` binaires, `*.sha256` sans conversion |
| reprise d'un entraînement | PROUVÉ (même machine) | `ppo2.py --resume` : arrêt à la MAJ 2, reprise à 3–4, décisions cumulées 96 → 128, optimiseur + curriculum + `env_steps` restaurés (test réel) |
| reprise inter-machines | NON TESTÉE de bout en bout ; l'optimiseur AdamW est restauré par `load_state_dict` (déplacement automatique des états vers le dispositif des paramètres) | à valider au 1er transfert : `ckpt_check.py` puis 2 MAJ avec `--resume` |
| traçabilité | AJOUTÉE | chaque nouveau checkpoint embarque `meta` (torch, dispositif, plateforme, commit git, date) ; les anciens n'en ont pas |

**Procédure de transfert** : (1) `git push` depuis la machine source (les `ckpt_latest.pt` + `.sha256` sont versionnés) ; (2) `git pull` sur l'autre ; (3) `python ofsi/rl2/ckpt_check.py runs/<run>/ckpt_latest.pt` ; (4) `ppo2.py --name <run> --resume` (même dossier `runs/<run>`) ou `--init <ckpt>` pour repartir d'un autre run. Les checkpoints intermédiaires `ckpt_uNNNNNN.pt` sont ignorés par git (copier à la main si utile).

## 2. Les résultats ne se transportent pas au bit près
Mesuré (256 états de validation, `init_bc` et `arm_C_medium`) : fp32 (CPU) contre bf16 (comme CUDA) → |Δ log-prob| moyen 0,011–0,013 (max 0,17–0,23) ; décodage glouton identique dans 99,2–99,6 % des états. Donc une évaluation sur le GPU est **statistiquement équivalente mais pas identique** : une partie peut diverger (le jeu est chaotique, cf. journal).
**Règle** : ne jamais mélanger deux machines (ni deux types de calcul) dans une même comparaison appariée ; si l'on change de machine, ré-évaluer le champion de référence sur la nouvelle machine avant toute comparaison.

## 3. Pourquoi / quand passer en local — chiffres
Mesures (mêmes champs `collect_s`, `train_s`, `decisions_per_s` des `metrics.jsonl`) :
| run | machine | MAJ | déc/s (médiane) | collecte (s) | entraînement (s) | % entraînement |
|---|---|---|---|---|---|---|
| arm_B_bc | PC + GPU, 8 moteurs (CPU plafonné, mode MSI) | 235 | 20,6 | 23,5 | 1,5 | 6 % |
| arm_D_both | PC + GPU, 8 moteurs | 155 | 34,1 | 13,6 | 1,4 | 9 % |
| arm_C_ssl / arm_A_random | PC + GPU, 8 moteurs | 60 / 38 | 52,2 / 51,8 | 8,4 / 8,5 | 1,4 | 14 % |
| arm_B_anchor | cloud 4 cœurs, 6 moteurs | 157 | 17,6 | 13,4 | 9,3 | 41 % |
| arm_C_medium | cloud 4 cœurs, 6 moteurs | 313 | 18,1 | 11,8 | 9,3 | 44 % |
Benchmarks PC (`benchmarks/gpu_vs_cpu.json`) : encodeur à attention (4 couches, d=256) CPU 2 619 ms/pas contre CUDA 165 ms (**15,8×**), inférence 137 → 5 ms (**27×**) ; MLP 1024 : 6,2× à l'entraînement.
**Lecture** : (a) aujourd'hui, à taille de modèle actuelle (1,41 M de paramètres), le PC donne ≈ **2–3×** de décisions/s (34–52 contre 18 déc/s) et divise l'entraînement par ≈ **6,6×** (1,4 s contre 9,3 s) ; (b) la simulation reste le poste dominant des deux côtés (collecte 56–94 % du temps), donc le gain ne dépasse pas ≈ 2–3× tant que le modèle ne grossit pas ; (c) pour un modèle plus grand (attention plus profonde, d plus large), le CPU devient inutilisable (×16 à ×27) : c'est là que le GPU est INDISPENSABLE.
**Déclencheurs de bascule (je vous préviens dès qu'un seul est vrai)** : (1) un pas d'entraînement CPU dépasse ≈ 30 s/MAJ ou l'entraînement dépasse 60 % du temps (modèle plus gros) ; (2) une campagne planifiée dépasse ≈ 3 jours de cloud pour un gain mesuré de ≥ 2× en local ; (3) besoin d'évaluer Hard/Impossible à grande échelle (≥ 200 parties/agent) ; (4) montée en taille du réseau (§21) non faisable sur CPU. **Aucun de ces seuils n'est atteint aujourd'hui** : on reste sur le cloud.
Limites des chiffres : débits PC mesurés avec un plafond de fréquence CPU variable (20–52 déc/s selon la charge) ; aucun benchmark moteur cloud « World/100 bots » comparable ; estimations ≠ mesures.

## 4. À faire au passage en local (anticipation)
- Conserver ≈ 4–6 Go pour Windows : `memguard` (0,45 Go/moteur + 3,5 Go) autorisera ≈ 40 moteurs sur 32 Go, mais la CPU sature vers 16 moteurs (532 t/s mesuré à 16, 503 à 22) : viser 12–16 moteurs ; `./ofsi.sh autotune` (à porter en PowerShell) re-mesure sur place.
- Entraînement sur CUDA en bf16 autocast + TF32 (déjà le défaut de `ppo2.py` quand `cuda` est disponible).
- Re-vérifier le champion de référence sur la nouvelle machine (règle du § 2).

## 5. Montée en taille du réseau (§21) : architecture configurable et auto-décrite
- Chaque checkpoint contient désormais `arch` (`d`, `layers`, `heads`, `ff`) ; `ckpt.build_model()` reconstruit le bon réseau, y compris pour les anciens checkpoints (architecture déduite des formes ; `heads` non déductible → 4, valeur de tous les anciens). Vérifié : sortie **identique au bit près** (écart 0,0) pour `init_bc` et `arm_C_medium` ; `ofsi/rl2/test_arch.py` 7/7 (autre architecture, entraînement réel + reprise, refus explicite d'un désaccord d'architecture).
- `ppo2.py` / `pretrain.py` : `--d-model --layers --heads --ff` pour un NOUVEAU run ; avec `--init`/`--resume` l'architecture du checkpoint fait foi (désaccord = erreur). `OFSI_ARCH` dans `./ofsi.sh train`.
- Coût MESURÉ sur le cloud (4 cœurs libres, CPU, lot 64) :
| architecture | paramètres | pas d'entraînement CPU | inférence 6 états |
|---|---|---|---|
| d=128, 4 couches (actuel) | 1,41 M | 0,36 s | 18 ms |
| d=256, 6 couches, 8 têtes | 6,80 M | 1,38 s (×3,8) | 44 ms (×2,4) |
| d=384, 8 couches, 8 têtes | 18,56 M | 3,10 s (×8,6) | 86 ms (×4,8) |
| d=512, 12 couches, 8 têtes | 45,34 M | 8,90 s (×25) | 223 ms (×12) |
  Lecture : ≤ 7 M reste praticable sur le cloud ; au-delà l'entraînement devient prohibitif sur CPU (45 M : ≈ 27 s par minibatch de 192) → c'est le déclencheur n°1 du passage au PC. Les rapports CPU/GPU pour ces tailles n'ont PAS été mesurés (seul l'encodeur à attention de `gpu_vs_cpu.json`, ×15,8 à l'entraînement) ; ne pas les extrapoler.
- Rappel (cf. § 2) : ne pas comparer deux agents évalués sur des machines différentes.

## 6. Goulot de débit identifié (mesuré 2026-11-30)
- La collecte est bornée par le COÛT DU MOTEUR OFFICIEL, pas par Python : par décision (20 ticks), Onion ≈ 14 ms, Pangaea ≈ 61 ms sur UN moteur ; json.loads + construction d'observations ≈ 0,4-0,7 ms (≈ 3 %). Débit ≈ cœurs ÷ coût moteur (4 moteurs/Pangaea : ≈ 65 déc/s).
- Passer des threads aux processus (`VecEnv2Proc`, `ppo2 --proc-env`, observations identiques) ne change rien en charge réaliste (61 contre 63 déc/s) et ralentit la collecte neuronale (29-31 contre 44-48) : désactivé par défaut. Gain seulement sur petites cartes (Onion/Easy : 274 contre 125 déc/s).
- Donc : le seul levier de débit de simulation est le NOMBRE DE CŒURS (≈ ∝ ; ×3-×4 attendu sur 16 cœurs, incertain à cause des cœurs hybrides Windows) ; le GPU accélère l'ENTRAÎNEMENT (×3,9 mesuré pour 1,41 M) et l'inférence des gros réseaux, pas les moteurs. À arbitrer par vous : tant que le facteur limitant est le NOMBRE DE PARTIES jouées (puissance statistique des évaluations, épisodes de RL), le PC apporte ≈ ×3-×4 de parties/heure, pas plus.

## 7. Puissance statistique : le vrai coût d'une conclusion (`ofsi/power.py`, `./ofsi.sh power`)
Calcul EXACT (McNemar bilatéral, α=0,05, puissance 80 %), taux de désaccord 0,40 (mesuré : 0,32 à 0,41 selon les comparaisons de cette session) — parties appariées nécessaires par agent :
| gain réel de taux de victoire à détecter | +5 pts | +8 pts | +10 pts | +15 pts | +20 pts |
|---|---|---|---|---|---|
| parties appariées | ≈ 1 294 | ≈ 510 | ≈ 330 | ≈ 150 | ≈ 86 |
Puissance de nos tests habituels : n=96 → 9 % (+5), 29 % (+10), 59 % (+15), 86 % (+20) ; n=192 → 16 %, 55 %, 90 %, 99 %. (Validé : concordance avec une simulation Monte-Carlo indépendante, 0,594 contre 0,596.)
Coût en calcul (mesuré sur le cloud) : ≈ 96 parties neuronales Medium en 1,2-2 h, ≈ 96 parties scriptées en 21 min. Pour détecter +10 pts entre DEUX agents neuronaux : 330 parties par agent ≈ 660 parties ≈ 8-13 h de cloud ; +5 pts : ≈ 2 600 parties ≈ 33-55 h. Un PC multipliant le débit de simulation par ≈ 3-4 (estimation, cf. § 6) ramènerait cela à ≈ 2-4 h et ≈ 9-18 h.
Lecture pour la décision cloud/PC : c'est ici, et pas dans la vitesse d'entraînement, que le PC change le plus de choses — il rend détectables des gains de +5 à +10 points que le cloud met des jours à départager. Toutes les conclusions « non significatif » de cette session sont compatibles avec des gains réels ≤ +10 points qui n'étaient PAS détectables avec 96 parties.

## 8. Bascule PC : pipeline representatif reprenable (mesures du 2026-11-30)
**Pourquoi maintenant (chiffres mesures sur le cloud, 4 coeurs)** : collecte professeur 13–18 decisions/s ; PPO 7–15 decisions/s (4 moteurs process) ; BC sur CPU ~5 min/epoque pour 48 k decisions. Le PPO ancre plafonne a 30 k decisions (aucun gain vs BC, p = 1) : trancher demande des millions de decisions, soit ~25–70 h sur ce cloud contre une fraction sur 16 coeurs. L'acceleration attendue sur le PC (16 coeurs/22 threads, RTX 3050) n'est PAS mesuree : le debit est domine par le moteur (cf. §6), donc ~(coeurs PC / 4) au mieux, et le GPU accelere surtout l'entrainement du reseau (BC/PPO), pas le moteur.
**Commande** : `python ofsi/pipeline_real.py --name pc1 --envs 12 --collect 300000 --ppo-decisions 3000000 --device cuda` (Windows : `python.exe -X utf8 ...`). Reprenable : relancer la meme commande saute les etapes terminees ; le PPO reprend via `--resume`.
**Checkpoints** : copier `runs/*/ckpt_latest.pt` + `.sha256` (verifies au chargement) ; profil v3 requis (`OFSI_OBS=v3`, pose par le pipeline).
