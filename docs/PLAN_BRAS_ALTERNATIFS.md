# Plan d'implementation minimal des bras alternatifs A..J (STR-068/069/070)

**Statut : PLAN, rien n'est lance ni implemente.** Redige par un sous-agent en lecture seule (aucun entrainement, aucune evaluation, aucun code d'entrainement modifie). A relire et arbitrer par l'agent principal (STR-061). Sources externes : `docs/RESEARCH_REGISTRY.md` v2 (comparaison/idee seulement, STR-052).

**Integrite (STR-062/070)** : toutes les durees et couts ci-dessous sont des **ESTIMATIONS** derivees de mesures deja publiees dans `docs/JOURNAL.md` (citees) ou de simples calculs ; aucune n'est une mesure nouvelle. Aucun gain n'est annonce. Chaque bras se termine par une comparaison appariee sur suite verrouillee ; un resultat non significatif = incertain, pas egalite.

## 0. Points d'ancrage dans le code existant (lus pour ce plan)

| Module | Ce qu'il fournit deja | Reutilise par |
|---|---|---|
| `ofsi/rl2/model.py` `PolicyV2` | encodeur a jetons (soi, joueurs, unites, attaques, grille 8×8) → transformer → `ctx` ; tete `value` ; decodeur autoregressif type → pointeur (banque de candidats `NB`=312, domaines `S.DOM`) → fraction (`S.FRACS`), `M_SUB`=3 actions/decision, masques exacts ; `act(o, actions=...)` renvoie `logp` (somme sur le tuple), `entropy`, `value`, `ptr_scores`, `param_logits` ; `value_of` | tous |
| `ofsi/rl2/space.py` | `TYPES` (32 types), `PARAM_TYPES`, `NO_PTR`, `build_obs` (observation + `type_mask`, `ptr_mask`) | tous |
| `ofsi/rl2/ppo2.py` | PPO synchrone : collecte `T` pas × `N` envs, GAE, ratio ecrete, ancre KL k3 vers reference gelee (`--kl-ref`, STR-019/025), BC auxiliaire (`--bc-coef`), echauffement de la valeur, curriculum `Curriculum`/`RealCurriculum`, auto-jeu `--selfplay-opp`, checkpoints verifies | A, B, C, D, H |
| `ofsi/rl2/vecenv2.py`, `vecenv2_proc.py` | env vectorise (threads / un processus par moteur, barriere synchrone a chaque pas), `potential`, `shaped_reward`, graines par espace de noms (STR-042) | A, B, C, D |
| `ofsi/rl2/env2.py` `Session`, `env2_multi.py` `MultiSession` | session moteur, candidats a TTL, `observe/apply`, `e.snapshot()/restore()` ; k agents dans un meme moteur | C, F, G, J |
| `ofsi/rl2/vecselfplay.py` `VecSelfPlay2` | apprenant (siege 0) contre UN adversaire neuronal gele + bots | C |
| `ofsi/rl2/league.py`, `duel.py` | agents heterogenes, `IsolatedRNG`, Bradley-Terry + IC bootstrap, `promote` (Wilson + McNemar de non-regression), duels a sieges echanges | C, evaluation |
| `ofsi/rl2/planner.py` `Planner`/`HierPlanner`, `counterfactual.py` `alternatives/play_from`, `counterfactual_at.py` `fidelity_gate/obs_hash` | recherche sur snapshots EXACTS, validation de restaurabilite, `PlannerAbort`, compteur de cout (decisions simulees), portes de fidelite | F, G, J |
| `ofsi/rl2/pretrain.py` `Data`, `WorldHead`, `world_losses` | BC filtree, SSL « modele du monde leger » (deltas a 1/5/20 decisions, victoire, retour), split PAR EPISODE, `--dagger-uniform`, `--ema`, `--loser-weight` | E, I, J |
| shards `data/*/*.npz` (cles lues : `self, players, units, atts, bank, grid, masques, types, ptrs, params, frac, src, x_types/x_ptrs/x_params/x_frac, reward, ret, ep, step, win, last`) | transitions completes avec recompense, issue, action REELLEMENT executee (`x_*`) et provenance (`src`) | E, I (IQL/CQL), J |
| `ofsi/rl2/oppmodel.py` | prediction par adversaire a h=5/20 (split par episode, baseline de persistance) | E, J |
| `ofsi/rl2/eval_big.py`, `eval2.py`, `eval_planner.py`, `compare_paired.py`, `compare_eval.mcnemar` | evaluation representative, identite du code/profil, McNemar exact apparie, reprise partielle | H0 (harnais commun) |
| `ofsi/rl2/action_ledger.py` | proposees / executees / acceptees / efficaces par type | garde-fou « intents fantomes » de tous les bras |

**Mesures publiees servant d'etalon de cout (JOURNAL, non re-mesurees ici)** : PPO d3b (4 envs CPU) dernier update 77,1 s collecte + 9,8 s apprentissage, 2,9 dec/s, 83,5 % du temps en collecte (STR-067) ; auto-jeu `sp_a` ≈ 10 dec/s a 6 moteurs, 120 192 decisions (2026-11-30) ; professeur scripte seul 36–39 dec/s a 4 moteurs (autotune 2026-11-27) ; planificateur : bras de 24 parties ≈ 13 h de mur, cout « ~100–1000× » une partie, 5,6 % de snapshots invalides avec professeur `threats` (2026-11-27) ; ligue v2 60 duels en 2 908 s ; `oppmodel` 36 s CPU. Machine de cette session (mesure `nproc`/`free`) : 4 coeurs, 15 Go RAM, pas de GPU ; GPU du proprietaire cites par STR-067 : RTX 3050 / 2060S.

**Baselines actuelles (JOURNAL 2026-12-02, 30 parties, horizon 2500)** : professeur v5 19/30 victoires ; agent neuronal autonome BC-spawn e07 12/30 ; dagger3 5/30. Graines de confirmation 82 000 001+ non consommees.

## H0. Prerequis commun : harnais d'evaluation STR-070 (avant tout bras)
- **But** : une seule commande qui evalue n'importe quel agent (`league.make_agent` : professeur, checkpoint, planificateur, futur agent d'options) sur une suite VERROUILLEE, avec manifeste d'identite (code, moteur, profil d'observation, `OFSI_FAST`, `OFSI_INFER_THREADS`, SHA du checkpoint) et sortie appariee.
- **Modules** : nouveau `ofsi/rl2/harness.py` qui reutilise `eval_big.play` / `integrity_block` / `code_identity` et `compare_eval.mcnemar` ; fichier de suite `config/suite_str070_v1.json` (cartes d'entrainement / `MAPS_HELDOUT` / cartes de validation de `realistic.py`, bots, difficultes, graines, horizon) fige et hache ; ajout d'un comptage de cout (CPU-s, decisions reelles, decisions simulees, ticks moteur) par partie.
- **Interface** : `run_suite(agent_spec, suite_path, workers) -> rapport.json` ; `paired(ref.json, cand.json) -> {b, c, p_mcnemar, bootstrap_territoire, invalides_techniques}` ; correction de Holm sur une liste de comparaisons pre-enregistree.
- **Tests** (style `test_*.py` PASS/FAIL existant) : suite identique → hash identique ; refus si l'identite differe (comme `compare_big.py`) ; une partie en erreur est comptee « invalide technique », jamais retiree ; un agent compare a lui-meme → p≈1 (controle de calibration deja pratique dans le duel `sp_a`).
- **Cout estime** : developpement faible (assemblage de code existant). Execution : une evaluation de 96 parties a horizon 2500 n'a pas de duree publiee directement → a mesurer une fois et a inscrire dans le manifeste.
- **Risque** : faible ; risque principal = derive silencieuse de la suite → hachage obligatoire.

---

## A0/A1 — PPO de reference / PPO optimise (STR-067)
- **Hypothese** : a force egale, diminuer le cout par decision utile augmente la force atteinte par heure ; aucun changement algorithmique dans A1.
- **Etat** : `ppo2.py` complet (A0). Recalculs evitables releves par STR-067 et verifies a la lecture : `ref.act(mb, actions=act)` recalcule dans chaque minibatch de chaque epoque ; `collate` refait `np.stack` + transfert a chaque minibatch de chaque epoque ; bootstrap/troncature via `model.act` complet (decodeur + RNG) alors que seule `value` est utilisee ; `actions_from` fait des `int()` scalaires par element.
- **Modifications minimales** (chacune derriere un drapeau, defaut = historique) :
  1. `--ref-cache` : calculer `ref_logp` une fois par rollout (no_grad, meme autocast) ; comparer d'abord au meme decoupage (OFSI_PACKENC peut changer l'ordre des sommes).
  2. `--pre-collate` : tenseurs du rollout collationnes une fois (CPU epingle ou GPU selon VRAM), indexation par `sel`.
  3. `model.value_only(o)` : encodeur sans banque ni decodeur ; **attention** : `act` consomme le RNG ; en mode strict conserver le flux RNG (ou declarer la variante non bit-identique).
  4. Profilage par phase (perf_counter ; evenements CUDA seulement en mesure ciblee).
- **Tests** : `test_ppo_equiv.py` : rollout fixe enregistre → pertes, gradients, etat AdamW et checkpoint identiques OFF/ON (bit a bit si atteignable, sinon tolerance fixee AVANT) ; test negatif : un cache perime (version de reference differente) doit etre refuse.
- **Cout estime** : dev faible a moyen ; validation = 3 repetitions entrelacees OFF/ON de 10–20 mises a jour (STR-067), ≈ 1–2 h de mur par repetition au debit d3b (calcul : 20 mises a jour × ~87 s ≈ 29 min, plus warmup/eval). Plafond theorique publie : supprimer TOUT l'apprentissage ≈ 1,20× global (STR-067) → le gain d'A1 seul est borne ; le levier principal est la collecte.
- **Risque** : faible (identite verifiable) ; piege = annoncer un gain de debit hors charge identique.
- **Arret / promotion** : promotion du drapeau par defaut seulement si identite verte ET gain de bout en bout ≥ seuil pratique fixe avant mesure (STR-067 suggere ≥ 10 %) stable sur repetitions ; sinon garder le drapeau OFF et archiver la mesure.

## B — PPO hierarchique / options (SMDP)
- **Hypothese** : un controleur de haut niveau qui choisit une intention persistante (cible + budget + duree) reduit le probleme de credit temporel (≈ 400 decisions/partie d'apres le JOURNAL) et la dispersion d'actions.
- **Etape B0 (controle, sans apprentissage d'options)** : macros FIXES = familles deja codees dans `counterfactual.alternatives` (expansion, attaque du plus faible, alliance avec le plus fort, rappel, poste de defense, ville, bateau) etendues a une duree k et une condition d'arret simple ; executeur = la politique primitive actuelle (champion) contrainte par un masque de type/pointeur derive de l'option. Selection apprise par une petite tete.
- **Modifications minimales** :
  - nouveau `ofsi/rl2/options.py` : `OptionSpec(kind, ptr, frac_budget, max_k, stop_rules)`, `option_mask(obs, spec) -> (type_mask', ptr_mask')` (sous-ensemble STRICT des masques moteur : aucun contournement), `should_stop(st_prev, st, spec)` (cible eliminee/alliee, menace entrante > seuil, reserve < seuil, k atteint) ;
  - `model.py` : tete optionnelle `opt_head` sur `ctx` (choix de la famille) + pointeur reutilisant `ptr_q/ptr_k` sur la banque ; embedding d'option ajoute a `ctx` pour l'executeur (`PolicyV2.act(..., option=...)`), toujours avec une option « primitive libre » (aucune contrainte) pour l'innovation ;
  - `ppo2.py` : transitions de niveau haut avec duree `k` ; rendement SMDP `R = Σ γ^i r_i` et bootstrap `γ^k V(s')` dans la GAE (unite = decision, declaree) ; le niveau bas garde la GAE actuelle ; `logp` du niveau haut separe.
- **Tests** : `test_smdp.py` (rendements synthetiques connus, k variable, troncature) ; `test_option_mask.py` : pour 1 000 etats de shards, `option_mask ⊆ masque moteur` et option libre = masque moteur ; interruption sur menace verifiee sur un etat de trace ; ledger : intents executes/acceptes par option.
- **Cout estime** : dev moyen (le plus lourd = GAE SMDP + tests). Pilote : budget de decisions identique au bras A, ex. 120 000 decisions ≈ 3,3 h a 10 dec/s (debit `sp_a`) ou ≈ 11,5 h a 2,9 dec/s (debit d3b) — calcul, a mesurer.
- **Risque** : macros trop rigides ; options qui ne terminent jamais ; double attribution budget (le ledger STR-035/036 doit compter par option).
- **Arret / promotion** : arret si, a budget egal, la politique d'options n'atteint pas la non-infériorite contre A0 sur 96 parties appariees, ou si le taux d'intents rejetes augmente ; promotion seulement via H0 (STR-070 §6). Comparer : plate vs macros fixes (B0) vs options a terminaison apprise (B1, type option-critic) a capacite comparable.

## C — Ligue / PFSP
- **Hypothese** : un adversaire unique gele ne donne pas de signal (resultat publie : `sp_a` 44/42 duels, p=0,91) ; une population diversifiee echantillonnee par PFSP fournit des adversaires informatifs.
- **Modifications minimales** :
  - nouveau `ofsi/rl2/league_sampler.py` : archive `{nom, sha256, role (champion/historique/exploiteur/professeur), matrice de resultats}` persistee en JSON ; poids PFSP f(p) (ex. (1−p)^2 « difficile » + fraction uniforme fixe, ex. 25 %, sur anciens/faibles/forts) ; journal des tirages par episode (reproductibilite, STR-042) ;
  - `vecselfplay.py` : adversaire choisi PAR EPISODE via `cfg_fn` (aujourd'hui fixe a l'initialisation) ; `NeuralAgent._cache` deja par chemin → plafonner le nombre de modeles en memoire (RAM : `wait_ram` existant) ; optionnellement plusieurs sieges adverses neuronaux (`MultiSession(k)`) ;
  - `ppo2.py` : `--league archive.json` ; « warmdown » optionnel du LR apres changement d'adversaire (idee AlphaFront, a ablater separement) ;
  - exploiteurs : un run PPO court contre le champion SEUL (meme code), archive si `duel.py` montre une exploitation significative.
- **Tests** : sampler deterministe a graine fixe ; f(p) et fraction uniforme respectees sur 10 000 tirages ; l'holdout d'evaluation n'est jamais dans l'archive d'entrainement ; un adversaire ne voit que sa propre observation (`MultiSession` par siege).
- **Cout estime** : dev faible-moyen (briques existantes). Calcul : entrainement au debit auto-jeu (≈ 10 dec/s mesure) + evaluations de matrice : 60 duels ≈ 48 min (ligue v2) ; le JOURNAL estime ≥ 40 duels par paire pour des IC exploitables.
- **Risque** : cycles non transitifs, suradaptation a la population, cout d'evaluation quadratique en nombre d'agents.
- **Arret / promotion** : arret si deux generations successives ne montrent ni gain de duel contre le champion (binomial exact) ni gain contre bots (McNemar) ; promotion par `league.promote` + suite H0 (pas de regression contre bots).

## D — APPO / IMPALA
- **Hypothese** : supprimer la barriere synchrone de `VecEnv2Proc.step` (attente du travailleur le plus lent a chaque pas) augmente le debit utile ; V-trace corrige le decalage de politique.
- **Constat de cadrage [H]** : sur 4 coeurs, acteurs et learner se disputent les memes coeurs ; le gain attendu sur cette machine est incertain et probablement faible. Le bras n'a de sens fort qu'avec plusieurs machines (STR-067 P1, etude separee).
- **Modifications minimales** :
  - nouveau `ofsi/rl2/vecenv2_async.py` : chaque travailleur detient une copie CPU de `PolicyV2` a VERSION figee, joue T pas, renvoie `(obs, actions, logp_mu du tuple complet, value, reward, done/truncated, version, episode_id)` ; poids diffuses par fichier versionne (SHA) ; file bornee (backpressure), TTL en versions ;
  - nouveau `ofsi/rl2/vtrace.py` : ratios ρ = exp(logp_π − logp_μ) sur le TUPLE autoregressif (somme des log-probas, comme `act`), ρ̄ et c̄ documentes ; tests de reduction a GAE/retour on-policy quand π = μ ;
  - `ppo2.py --async` : variante APPO (surrogat ecrete + cibles V-trace) ; version « sans correction » seulement comme controle diagnostique.
- **Tests** : π=μ ⇒ V-trace = retour n-pas ; trajectoires perimees rejetees et comptees ; crash d'un travailleur sans perte silencieuse ; distribution du decalage de version journalisee.
- **Cout estime** : dev ELEVE (protocole, reprise, tests de robustesse) ; calcul : identique a A par decision, gain de debit inconnu.
- **Risque** : correction incorrecte sur actions composees ; biais vers les parties rapides (les longues parties arrivent plus tard) ; RAM (une copie du modele par travailleur).
- **Arret / promotion** : « debit superieur sans gain de force par heure = echec » (STR-068) ; arret si le decalage median depasse un seuil fixe avant ou si la force par heure n'est pas non-inferieure a A1.

## E — DreamerV3 adapte (modele du monde latent)
- **Hypothese** : un modele latent recurrent appris sur nos trajectoires peut fournir (a) des cibles auxiliaires qui ameliorent l'encodeur et (b) plus tard de l'imagination courte.
- **Constat publie** : le SSL de `pretrain.py` a SURAPPRIS sur 148 episodes (perte victoire 0,017 train vs 2,3–2,5 validation ; JOURNAL 2026-11-25) → la donnee est le facteur limitant.
- **Etape E0 (diagnostic offline seulement, sans imagination)** :
  - nouveau `ofsi/rl2/worldmodel.py` : RSSM (etat deterministe GRU h + latent stochastique z) sur `ctx` de l'encodeur `PolicyV2` (gele ou partage), conditionne sur l'action executee (`x_types/x_ptrs/x_params`), tetes : deltas `SELF_IDX` (comme `WorldHead`), recompense (`reward`), continuation (`last`), evenements par adversaire (reprendre les cibles d'`oppmodel.py`) ; faits exacts NON reconstruits (lecon djmango : les lire, pas les predire) ;
  - entrainement sur sequences completes, split par episode ET par carte, horizons 1/5/20 ; baselines : persistance et `WorldHead` actuel.
- **Tests** : causalite (aucune information future dans l'entree) ; split sans fuite (`val_eps_sha256` comme dans `Data`) ; calibration par horizon (ECE) ; erreur critique (mort/elimination) rapportee a part.
- **Cout estime** : GPU modeste pour E0 (taille d'un `PolicyV2`) ; CPU seul possible mais lent (non mesure). Collecte supplementaire probablement necessaire (la donnee limite).
- **Risque** : modele exploite par l'acteur (en phase imagination) ; cout learner ; faux sentiment de progres sur des pertes offline.
- **Arret / promotion** : E0 ne « reussit » que s'il bat la persistance et `WorldHead` a h=20 sur cartes hors entrainement ; l'imagination (E1) n'est autorisee qu'apres cela, avec ratio reel/imagine plafonne et rapporte. Aucune victoire synthetique n'est comptee.

## F — MCTS / MPC sur snapshots exacts
- **Faits publies** : `Planner` (H=30, 1 pas sur 8, marge 0,05) : professeur faible `none` 2/24 → 9/24 (7/0, p=0,016) ; professeur `threats` 12/24 → 13/24 (p=1,0) ; cout ~100–1000× ; 5,6 % de snapshots invalides (gardes en place).
- **Hypothese** : la recherche corrige des faiblesses d'une politique ; elle est surtout utile comme GENERATEUR D'ETIQUETTES (distillation, voir J/I), pas en jeu a chaque tick.
- **Modifications minimales** :
  - `planner.py` : politique de rollout = agent neuronal (`league.make_agent`, `IsolatedRNG`) au lieu du seul `TeacherV2` ; candidats = `alternatives()` + top-k echantillons du champion (via `ptr_scores`/`type_probs0`) + action du champion ; plusieurs graines de rollout par candidat (nombres aleatoires communs) ; budget par noeud et elimination successive (successive halving) documentee ;
  - sortie `--emit-labels` : par ancre, `(obs, candidats, scores moyens, ecarts, n_rollouts, fidelite, cout)` en shards au format de `collect_v2.pack` + champs de recherche ;
  - multi-adversaires : en premiere version, adversaires = bots/nations du moteur (deterministes par graine) ; scenarios hostiles plus tard (C/J).
- **Tests** : etat moteur identique avant/apres recherche (test existant de `planner.py`) ; marge infinie ⇒ partie bit-identique ; snapshot invalide ⇒ pas de label ; labels reproductibles a graine fixe.
- **Cout estime** : ELEVE en CPU : avec K≈8 candidats × H=30 × R rollouts, le cout par ancre ≈ 240·R decisions simulees (calcul) ; au debit professeur (36–39 dec/s a 4 moteurs, sans reseau) ≈ 6–7 s par ancre et par rollout (calcul, hors cout du reseau et des restaurations) ; avec un rollout neuronal, plus lent (debit neuronal mesure 2,9–10 dec/s).
- **Risque** : malediction du vainqueur (max de scores bruites) ; horizon court qui favorise le court terme ; biais d'anticipation.
- **Arret / promotion** : en jeu, la recherche n'est promue que si le gain par seconde CPU est documente ; en generateur d'etiquettes, critere = gain de la politique DISTILLEE (bras J/I) sur H0.

## G — MuZero / EfficientZero
- **Dependances** : E0 (modele latent calibre) et F (cibles de recherche) ; sans eux, pas de pilote.
- **Pilote minimal (si E0 et F sont positifs)** : decisions LOCALES a faible branchement (fin de partie ou invasion maritime) ; `ofsi/rl2/muzero_lite.py` : representation = encodeur `PolicyV2`, dynamique = cellule de E0, prediction = tetes `value`/decodeur existants ; recherche PUCT sur 4–12 candidats (comme F) ; cibles de visites + valeur + recompense sur deroulement reel ; « Reanalyse » des shards existants comme premier usage (cout borne).
- **Tests** : coherence latente (dynamique vs encodeur de l'observation suivante) a 1/5/20 pas ; taux de plans invalides au moteur.
- **Cout estime** : ELEVE (GPU + recherche) ; non chiffrable sans E0.
- **Risque** : derive du modele en FFA a centaines de joueurs ; branchement.
- **Arret / promotion** : n'implementer une version complete que si le pilote local bat F a budget de calcul identique.

## H — SAC discret / hybride
- **Hypothese** : un critique Q + entropie par branche exploite mieux des transitions rejouees que PPO on-policy.
- **Pilote minimal recommande [H]** : restreindre a la FRACTION (24 niveaux `OFSI_FRACS=fine`) conditionnee au type et au pointeur choisis par le champion : `ofsi/rl2/sac_param.py` avec twin Q sur `(ctx, type_emb, sel)` (memes entrees que `param_head`), esperance EXACTE sur 24 niveaux, temperature auto ; donnees = shards (offline, comme I) puis rejeu en ligne versionne.
- **Tests** : esperance exacte = somme ponderee (test numerique) ; masques respectes (fraction seulement pour `PARAM_TYPES`) ; Q hors support contrôlee (comparaison a IQL/CQL).
- **Cout estime** : faible a moyen pour le pilote « fraction » ; ELEVE pour un SAC sur tout le tuple (pointeurs de 312 candidats).
- **Risque** : surestimation de Q hors donnees ; transfert limite (la fraction n'est qu'une partie de la decision).
- **Arret / promotion** : arret si la fraction choisie n'ameliore pas, en contrefactuel exact (`counterfactual_at.py --fracs`), la progression a continuation fixe.

## I — BC / DAgger / IQL / CQL (offline puis ajustement)
- **Faits** : BC, DAgger (`--dagger-uniform`, collectes `agg_v5_it1/it2`), EMA et BC-spawn existent ; les shards contiennent `reward`, `ret`, `win`, `last`, `src`, action executee `x_*` → IQL/AWR realisable sans nouvelle collecte.
- **Modifications minimales** :
  1. I1 « AWBC Monte-Carlo » : `pretrain.py --awbc beta` : poids `clip(exp(β·(ret − V(s))), max)` sur la perte BC, `V` = tete `value` entrainee sur `ret` (split par episode inchange) ; controle = BC actuelle a pas identiques (`--steps`).
  2. I2 IQL : tetes `q_head(ctx, emb(action executee))` (comme `WorldHead` concatene `ctx` et l'embedding d'action) et `v_head` expectile τ ; cible TD `r + γ·V(s_{t+1})·(1−last)` avec l'indice suivant dans le meme `ep` ; extraction par BC ponderee par l'avantage.
  3. I3 CQL (optionnel) : penalite logsumexp sur les actions alternatives LEGALES echantillonnees du decodeur ; seulement si I2 montre des Q surestimees.
  - Ponderation par provenance (`src`) et par qualite, jamais duplication des longues parties.
- **Tests** : TD respecte les frontieres d'episode ; aucune cible sur ligne a issue inconnue (regle STR-048 deja appliquee dans `world_losses`) ; split identique (`val_eps_sha256`) ; avec β=0, AWBC = BC (identite).
- **Cout estime** : FAIBLE a moyen : donnees existantes, un entrainement de la taille d'un BC actuel (duree BC publiee non relevee ici) ; evaluation H0.
- **Risque** : plafond du professeur (v5) ; une meilleure perte offline n'implique pas plus de victoires (STR-068).
- **Arret / promotion** : promotion seulement par H0 contre BC-spawn e07 (et v5) a 96+ parties appariees ; arret si non-infériorite non atteinte contre la BC de meme budget.

## J — OFSO-0 (STR-069), version minimale
- **Hypothese** : des preferences entre plans etiquetees par fourche EXACTE du moteur, distillees dans un ranker Q(s,o), ameliorent la politique au-dela de l'imitation du professeur (Expert Iteration ; voir antecedents dans le registre v2, aucune nouveaute revendiquee).
- **Briques reutilisees** : F (`--emit-labels`, portes de fidelite `counterfactual_at`), B (`OptionSpec` comme format de plan), I (tetes Q/V et ponderation), H0.
- **Modifications minimales** :
  - `ofsi/rl2/ofso_anchor.py` : selection d'ancres = evenements (menace, stagnation, conquete quasi complete, opportunite navale, defaite imminente — detectables via `state2`) + quota uniforme ; anchors d'EVALUATION dans un split separe ;
  - labels : pour chaque ancre, 3–6 types de plans (familles de B0) + plan libre du champion ; continuation par le champion sur H decisions, R graines (CRN) ; label = score moyen + incertitude ; exclusion des snapshots non fideles ;
  - `ranker` : tete Q(s,o) (pairwise logistique sur les paires a ecart significatif) sur `ctx` + embedding de plan ; distillation : BC ponderee vers le meilleur plan quand l'ecart depasse la marge, sinon champion ;
  - inference : champion + ranker (aucune recherche en jeu), ou recherche reduite si le ranker est incertain.
- **Tests** : fuite contrefactuelle (ancres d'evaluation et leurs branches jamais dans l'entrainement) ; label reproductible ; ranker vs « toujours le champion » sur ancres tenues a l'ecart (accuracy de rang ET regret en score de rollout).
- **Cout estime** : domine par les etiquettes (voir F) : ex. 1 000 ancres × 6 plans × R=4 × H=30 ≈ 720 000 decisions simulees (calcul) → ≈ 5–6 h au debit du professeur a 4 moteurs, davantage avec rollout neuronal (estimation a mesurer). Apprentissage du ranker : faible.
- **Risque** : preferences de court terme qui ne se traduisent pas en victoires ; ranker exploitant des artefacts ; cout.
- **Arret / promotion** : OFSO-0 n'avance vers OFSO-1 que si (a) le ranker bat le champion en regret sur ancres tenues a l'ecart ET (b) la politique distillee est non inferieure puis superieure sur H0. Echec ⇒ diagnostic et simplification, pas d'empilement (STR-069 §7).

---

## Classement propose (rendement attendu / cout) — JUGEMENT, pas mesure

| Rang | Bras | Pourquoi [H] | Cout dev | Cout calcul | Dependances |
|---|---|---|---|---|---|
| 0 | H0 harnais commun | sans lui aucune comparaison STR-070 n'est valide | faible | faible (une suite a mesurer) | — |
| 1 | A1 PPO optimise (equivalence stricte) | gain borne (≤ 1,20× theorique si tout l'apprentissage disparaissait, STR-067) mais sans risque scientifique et beneficie a B/C/D | faible-moyen | faible | H0 |
| 2 | I1/I2 AWBC puis IQL | donnees deja presentes (recompense, issue, action executee, provenance) ; changements localises dans `pretrain.py` | faible | faible-moyen | H0 |
| 3 | F→J OFSO-0 (recherche distillee) | seul signal positif apparie publie au-dela d'une politique (p=0,016, mais seulement sur un professeur faible) ; transforme le cout de recherche en donnees reutilisables | moyen | ELEVE (etiquettes) | H0, F, B0 (format de plan), I (tetes Q/V) |
| 4 | C ligue PFSP | briques existantes ; l'auto-jeu a adversaire unique a echoue (p=0,91), la diversite est l'hypothese testee | faible-moyen | moyen-eleve (duels) | H0, A1 |
| 5 | B options (B0 puis B1) | adresse le credit temporel ; plus de code (GAE SMDP) | moyen | moyen | H0, A1 ; partage le format de plan avec J |
| 6 | E0 modele du monde offline | diagnostic utile pour G/OFSO-2 ; surapprentissage SSL deja constate → donnee limitante | moyen | moyen (GPU) | donnees, I (pipeline offline) |
| 7 | H SAC restreint a la fraction | petit perimetre, gain probablement local | faible-moyen | faible | I (critique), F/contrefactuels pour juger |
| 8 | D APPO/IMPALA | peu de gain attendu sur 4 coeurs ; utile surtout en multi-machines | eleve | moyen | A1, infrastructure distribuee |
| 9 | G MuZero/EfficientZero | depend d'E0 et de F positifs | eleve | eleve | E0, F |

**Graphe de reutilisation** : H0 → tous. A1 → B, C, D (tout ce qui passe par `ppo2.py`). F (`--emit-labels`) → J, G (cibles de visites), I (donnees supplementaires). B0 `OptionSpec` → J (format de plan) et OFSO-1 (options apprises). I (tetes Q/V, pipeline offline) → J (ranker), H (critique). E0 → G, OFSO-2 (modele hybride). C (`league_sampler`) → OFSO-3 (ligue) et evaluation de robustesse de tous les bras.

**Sequencement recommande** (sans lancer plusieurs bras lourds en parallele, STR-070 « ne pas demarrer tous les bras a la fois ») : H0 → A1 (equivalence) → I1 → F-labels sur un petit lot d'ancres (mesure du cout reel par etiquette) → decision go/no-go sur J ; C et B0 ensuite selon les ressources ; E0 en tache de fond GPU si un GPU est libre ; D et G seulement sur preuve.

## Regles communes de decision (STR-070, appliquees a chaque bras)
1. Pre-enregistrer dans le JOURNAL : hypothese, suite H0 (hash), budget (decisions reelles, CPU/GPU-h, decisions simulees separees), critere d'arret, comparaisons confirmatoires (Holm).
2. Pilote 1 h puis 5 h a ressources identiques ; promotion vers 24 h / 100 h seulement sur signal ; courbes a decisions officielles egales ET a temps egal.
3. Evaluation : 24–48 paires = detection de gros problemes seulement ; confirmation a 96/192/384 parties selon la puissance estimee depuis le taux de paires discordantes ; graines de confirmation jamais utilisees pour la selection.
4. Promotion : benefice statistique et pratique sur suite verrouillee, ou non-infériorite documentee avec gain de cout ; aucune regression de legalite (`invalid_exec_frac`, ledger), de reprise ou de portabilite ; champion inchange sinon.
5. Echecs et negatifs documentes ; aucun modele externe dans l'entrainement, les labels ou l'initialisation (STR-052).
