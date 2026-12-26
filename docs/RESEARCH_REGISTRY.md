# Registre de recherche externe (STR-052/059) — version 1, 2026-12-02

**Statut : NON VERIFIE.** Redige par un sous-agent de recherche (lecture web seule) a partir de resumes WebFetch (un petit modele resume la page : pas le texte brut). Tout chiffre doit etre reverifie a la source avant d'etre cite comme fait. Aucun poids, code ou donnee externe n'a ete telecharge ni utilise ; les modeles externes ne servent qu'a la comparaison (STR-052). [F] = rapporte par la source, [I] = interpretation, [S] = suggestion pour OFSI.

| Source | Ce qu'ils rapportent [F] | Echecs rapportes [F] | Licence visible | Transfert OFSI [S] |
|---|---|---|---|---|
| djmango, devlog + depot (skg.gg/pages/openfront-devlog ; github djmango/openfront-ai) | PPO LSTM 38,6 M, curriculum 100 etapes, bots puis nations ; projet clos 28/09/2026 | recompense terminale seule : win ~0 des 2 nations (v9) ; blocage etape 23 (v11) ; « safe second » (v4) ; bateaux fantomes (intents rejetes rentables) ; boucle de re-spawn ; detection de victoire cassee (username vs clientID) ; argmax gele pres du spawn → evaluation stochastique ; warm starts perdants ; 91 % du retour sur 0,19 % des decisions | aucune visible → tous droits reserves ; poids HF interdits | bande « 1 nation » avant plusieurs ; separer conversion/placement/victoire ; masks fideles ; test unitaire de detection de victoire |
| josh-freeman/openfront-rl (AlphaFront) | PPO parallele, bot Puppeteer | aucune analyse publiee | AGPL-3.0 (contaminante) | valeur comparative faible ; ne rien copier |
| Alexis-CAPON/RL-Agent-OpenFront.io | MaskablePPO, obs multi-echelle globale/locale/tactique, actions 45→225 par clusters de frontiere | win rate « vs random » sans protocole | aucune (renvoie a OpenFront) | idee : cibles par composante de frontiere ; chiffres non comparables |
| Fahim Ahmed, blog 05/08/2026 | harnais LLM : menu d'actions legales a IDs stables, revalidation | `winPercent` mal lu → passivite ; « hold while rebuilding » 58/61 holds | pas de code visible | exposer capacite de troupes et taux de croissance a l'observation ; scenario fixe (Japan), non comparable a World |
| Straka, Lisy, Schmid, arXiv:2606.23348 (+ AverageJoe) | self-play Generals 1v1, Transformer 15 M, EMA 0,999 (+65 Elo), filtre top-k |avantage| 25 % (~2x iterations/24h, +150-250 Elo budget egal), HL-Gauss | shaping : gain qui s'efface a 48 h ; plusieurs ablations a 1 run, filtre seul p=0,08 | non visible | tests peu couteux : EMA vs dernier iteree en evaluation ; 1v1 uniquement, transfert FFA non demontre |

## Idees retenues (a tester, aucune validee)
1. Bande de curriculum a 1 nation puis montee graduelle (cf. STR-055) ; mesurer conversion et victoire separement.
2. Observation exacte de la capacite de troupes / croissance (cf. STR-054) ; deja partiellement dans `self` — a auditer.
3. EMA des poids a l'evaluation et filtre d'avantage (STR-056), comme ablations isolees.
4. **Idees originales proposees par le sous-agent (non testees)** : (a) reprises de fin de partie a partir d'etats issus de NOS propres parties (1–3 nations survivantes) pour entrainer la conclusion ; (b) diagnostic contrefactuel des morts precoces par rejeu depuis K ticks plus tot avec actions alternatives masquees (recoupe STR-045/051/058) ; (c) population de nations scriptees perturbees (agressivite, alliances) en self-play, evaluation toujours sur nations non perturbees.

## A ne PAS faire
Importer poids/initialisation/distillation externes ; copier du code AGPL ou sans licence ; reprendre des hyperparametres comme universels ; presenter des debits non verifies en parite comme resultats ; empiler des recompenses de shaping en cours d'entrainement.

*Limites de la collecte : pas d'acces API GitHub (403), fichiers LICENSE raw en 404, debut du devlog (278 k caracteres) non restitue en detail.*

---

# Registre de recherche externe — version 2 (STR-068/069), 2026-12-02

**Statut : verification documentaire, AUCUN calcul, AUCUN code externe copie ni telecharge.** Redige par un sous-agent (modele expose sous l'alias `opus` ; version exacte non verifiable depuis la session), en lecture seule sur le web. A relire par l'agent principal avant tout usage (STR-061).

**Methode et limites de cette passe (faits) :**
- Pages lues par `WebFetch` : un petit modele RESUME la page (pas le texte brut). Les citations entre guillemets ci-dessous sont celles restituees par ce resume ; a reverifier mot a mot avant toute publication.
- SHA de commit : lus dans le flux Atom public `https://github.com/<owner>/<repo>/commits.atom` (entree la plus recente au 2026-12-02) ; fichiers lus via `raw.githubusercontent.com/<owner>/<repo>/<SHA>/...` (lien epingle au SHA).
- API GitHub REST : refusee (HTTP 403 « access not enabled for this session ») ; clonage/archives : refuses par le garde-fou du worktree isole. Donc **aucun fichier LICENSE n'a ete lu en texte integral** (seul `LICENSING.md` de josh-freeman l'a ete) ; les licences ci-dessous viennent de la barre laterale GitHub, de la liste des fichiers et du README.
- Aucun serveur de jeu OpenFront n'a ete contacte. Aucun poids, aucun jeu de donnees externe n'a ete telecharge.
- Convention : **[F]** = fait lu dans la source (via resume WebFetch) ; **[H]** = hypothese / interpretation de ce registre ; **[S]** = suggestion pour OFSI. Statut de chaque source : **« comparaison/idee seulement »** (STR-052 : poids, initialisation, distillation, labels et copie de code interdits sans verification de licence ; meme avec licence compatible, toute reprise de code serait une decision explicite separee).

## Corrections apportees a la version 1
1. **Devlog djmango** : l'URL citee par STR-068 est `https://djmango.github.io/openfront-ai/devlog.html` (lue ici, ~277 k caracteres, en 3 fenetres de 100 k ; resumes partiels). La v1 citait `skg.gg/pages/openfront-devlog` (non reverifie ici).
2. **Fahim Ahmed** : la v1 indiquait « pas de code visible » ; le depot `fahimahmedx/openfront-harness` existe (101 commits) [F].
3. **josh-freeman/openfront-rl** : licence AGPL-3.0 **confirmee** (barre laterale « AGPL-3.0 », `LICENSE` et `LICENSING.md` presents) [F] ; le depot contient en plus un dossier `proprietary/` « All Rights Reserved » (actifs, pas code) [F]. La v1 disait « aucune analyse publiee » : `rl/train.py` et `rl/env.py` decrivent un curriculum et un schema d'action (ci-dessous), sans resultats chiffres.
4. **Alexis-CAPON** : « aucune licence » est a nuancer : pas de LICENSE a la racine, mais le sous-dossier `base-game/` (copie apparente du jeu OpenFrontIO) contient `LICENSE`, `LICENSE-ASSETS`, `LICENSING.md` [F] (contenu non lu). Le code RL propre au depot : **aucune licence trouvee** [F].

## A. Depots OpenFront (5 sources)

### A1. djmango/openfront-ai (+ DESIGN.md + devlog)
- **Existence / commit consulte [F]** : depot public, 923 commits ; HEAD = `474536340480659c53d9a9e497b08fa1fefb9589` (2026-09-29T02:58:24Z, « docs: action-rich clips for ppo_v11, plus a GPU-less render path ») ; coherent avec le SHA `47453634` deja note dans JOURNAL. Sous-module `openfront` epingle a `79834ec`. DESIGN.md lu au meme SHA.
- **Licence constatee [F]** : **aucune licence trouvee** (pas de fichier LICENSE a la racine, barre laterale sans licence, aucune mention dans README, DESIGN.md ni dans les portions lues du devlog). Consequence [H] : droits reserves par defaut → aucune reutilisation de code, poids (Hugging Face) ou donnees.
- **Faits utiles [F]** :
  - PPO sur toute la surface d'action ; politique recurrente (LSTM, cache 512 / etat 1024, BPTT 24, rollout 48) ; **38,6 M parametres** (ppo_v11) ; encodeurs spatiaux auto-encodes GELES (`ae_v32_nostatic`, 1/8 et 1/16) ; jetons d'entites (joueurs/unites/attaques) ; decodeur autoregressif type → joueur → tuile (pointeur sur la grille latente, « snappe » vers la meilleure tuile legale) → unite → quantite {5,10,25,50,100} %.
  - Principe : les faits exacts (diplomatie, scalaires, masques) **contournent** l'auto-encodeur ; « a one-bit fact reconstructed at 95% is strictly worse than reading the bit ». Auto-encodeur unifie : F1 0,67 (alliances), 0,81 (ordre des troupes) → abandonne.
  - Curriculum gate par taux de victoire glissant (fenetre 40 ; seuils par etape 0,9/0,8/0,75/0,65/0,55 → 0,3) ; v10 : echelle de 100 etapes Easy→Impossible. README : « the agent clears the easy tiers comfortably and stops where several nations share the map » ; v11 : etape 26/100, 16,8 M pas d'env, bloque a l'etape 23 (taux glissant 0,15–0,45 contre un seuil ~0,8).
  - V9 recompense terminale seule : etapes bots franchies, ajout de 2 nations → victoire ~0 sans retour. Audit de l'etape 0 : terme terminal = « 91% of the return » sur « 0.19% » des decisions ; une politique aleatoire gagnait l'etape 0.
  - Echecs : « safe second » (v4 : victoire glissante 0,28 → 0 sur ~120 mises a jour, placement 0,72–0,84) ; **bateaux fantomes** (43–78 % des decisions = intents de bateau rejetes silencieusement ; meme motif pour expansion/construction/nucleaire) ; boucle de re-spawn ; detection de victoire cassee (username vs clientID) ; seuil de victoire strict `> 80` ; effondrement d'entropie (~7 → <0,05 en 2–5 mises a jour) ; explosion de la perte de valeur ; demarrages a chaud heritant de mauvaises habitudes ; cle de configuration ignoree pendant des semaines.
  - Cartes maritimes (mode equipe) : « never solved water maps » (run G : 12/139 parties sur eau) ; bateaux souvent annules (~30–40 %), presque aucun port.
  - Budgets : v10 4×A40 (etape 27 en ~12 h) ; v11 4×A100 80 Go puis 1×H100 (~7–8 mises a jour/h) ; duo 1×RTX 3070 8 Go ; portage CUDA 727 110 ticks/s a 1024 envs sur RTX 5080 (l'auteur : debit, pas resultat).
  - Lecons declarees : rendre la victoire atteignable avant de la rendre precieuse ; la representation limite avant la recompense ; ne pas empiler du faconnage ; verifier que chaque cle de configuration est lue ; une action dont l'echec ressemble a un no-op devient un « ticket de loterie gratuit ».
- **Limites [H]** : autre commit moteur (correctifs propres), protocole non comparable (curriculum maison, mode equipe), chiffres non reproduits ; devlog lu par resumes partiels.
- **Transfert [S]** : (i) l'audit des intents rejetes est deja couvert par `action_ledger.py` et `invalid_exec_frac` (`ppo2.py`) → metrique obligatoire de tout bras ; (ii) faire contourner toute compression par les faits exacts (E/G/OFSO) ; (iii) ne pas juger un bras sur le taux glissant d'entrainement (STR-070 §6).
- **Statut : comparaison/idee seulement.**

### A2. josh-freeman/openfront-rl (« AlphaFront »)
- **Existence / commit [F]** : public, 3 663 commits (jeu complet + dossier `rl/`) ; HEAD = `1ba66fb1da2adb16cd59ce3d9805a4f4da78dbdf` (2026-04-10T12:07:17Z, « Merge pull request #13 from josh-freeman/multiagent »).
- **Licence constatee [F]** : **AGPL-3.0** (barre laterale « AGPL-3.0 », `LICENSE`, `LICENSE-ASSETS`, `LICENSING.md`) ; `LICENSING.md` : AGPL « applies ONLY to code » ; actifs CC BY-SA 4.0 ; `/proprietary` « All Rights Reserved », « NOT licensed for use, modification, or redistribution ». [H] Reprendre du code imposerait l'AGPL a l'ensemble distribue : decision hors de ce registre.
- **Faits utiles [F]** (`rl/train.py`, `rl/env.py` au SHA ci-dessus) : PPO (clip 0,2, GAE λ 0,95, γ 0,99, Adam 3e-4, 4 epoques, minibatch 256, entropie 0,03 ; 512 pas × 4 envs × 4 agents RL par partie = 8 192 transitions/mise a jour) ; observation plate de 96 dimensions (16 globales + 16 voisins × 5) ; MLP 256-256-128 ; action MultiDiscrete [17 types, 16 voisins, 5 niveaux de troupes] ; **pas de selection heuristique de tuiles** dans les fichiers lus (cible = index de voisin) ; masques fournis en info mais **non imposes par `step`** ; recompense calculee cote serveur TS (non lue) ; faconnage potentiel desactive par defaut.
  - **Curriculum conditionne par la force [F]** : 10 etapes (difficulte, nations 0→4, cartes, pas max, seuil) ; passage quand la fenetre de 20 parties atteint le seuil (0,70 par defaut), sans regression ; « victoire » de curriculum = les agents RL ont elimine tous les joueurs non-RL a un moment de la partie.
  - **Reduction du LR [F]** : recuit lineaire optionnel ; **apres chaque transition de curriculum, LR ramene a 30 % puis remonte a 100 % en 50 mises a jour**.
  - Multi-agent : 4 agents RL partageant la politique courante ; aucune ligue ni archive.
- **Limites [H]** : aucun resultat chiffre dans les pages lues ; critere de victoire de curriculum different de la victoire officielle ; masques non imposes ; comparaison seulement apres parite de regles/versions (STR-068).
- **Transfert [S]** : (i) « warmdown » du LR apres changement de distribution (etape de curriculum, nouvel adversaire de ligue) = ablation peu couteuse pour A/C ; (ii) gate sur un evenement intermediaire (elimination des nations) rejoint STR-055.
- **Statut : comparaison/idee seulement ; AUCUN code repris (AGPL).**

### A3. PeytonWDYM/OpenFront_Agents
- **Existence / commit [F]** : public, fork de `openfrontio/OpenFrontIO`, 4 906 commits ; HEAD = `334ee54b15db310b099759497819ea548e938f28` (2026-09-30T12:35:41Z, merge PR #18) — identique au SHA `334ee54b` du JOURNAL.
- **Licence constatee [F]** : fichier `LICENSE` present ; barre laterale sans nom ; le README : « OpenFront source code is licensed under the GNU Affero General Public License v3.0 ». Texte du LICENSE non lu → **AGPL-3.0 declaree par le README, non confirmee sur le fichier**.
- **Faits utiles [F]** : lobbies locaux prives avec joueurs LLM (`gpt-6-luna`, « low reasoning »), fil Codex persistant par joueur ; observation « live map images and a small state summary » ; decision toutes les 10 s, plus tot sur evenement urgent ; contexte 150 000 jetons. **Aucun resultat chiffre.**
- **Limites [H]** : agent LLM dependant d'un service externe ; aucune metrique ; observation par images.
- **Transfert [S]** : cadence evenementielle (deja dans `HierPlanner`, niveau tactique declenche par menace) ; eventuel adversaire d'EVALUATION seulement.
- **Statut : comparaison/idee seulement.**

### A4. Alexis-CAPON/Reinforcement-Learning-Agent-OpenFront.io
- **Existence / commit [F]** : public, 8 commits ; HEAD = `485742352f0aa9bfa64659a74e4988262b8d822a` (2025-12-15T19:12:24Z, « phase6 »).
- **Licence constatee [F]** : **aucune licence trouvee pour le code RL** (pas de LICENSE racine ; README : « Please respect the original game's licensing terms ») ; `base-game/` contient des fichiers de licence non lus.
- **Faits utiles [F]** : MaskablePPO (Stable-Baselines3 / sb3-contrib) ; observation possession / force / distance au plus proche ennemi-neutre, empilement de 4 etats, vues globale 128×128 / locale / tactique 64×64, attention spatiale et par canal, flood-fill de jusqu'a 5 clusters de territoire ; actions 45 (9 directions × 5 intensites) puis 225 (5 clusters × 9 × 5) ; recompense ponderee (territoire ×10, population ×5, survie ×1, eliminations ×50, mort ×−100) ; « win rate vs random » 60 → 92 % (256×256), 70–78 % (1024×1024) **sans protocole** ; libelles de phases contradictoires.
- **Limites [H]** : adversaire aleatoire, protocole absent, faconnage lourd → NON comparable.
- **Transfert [S]** : cibles par composante de frontiere = idee de parametrage d'options (B/J).
- **Statut : comparaison/idee seulement.**

### A5. fahimahmedx/openfront-harness
- **Existence / commit [F]** : public, 101 commits ; HEAD = `8dc6da70e55b953f01b654a7169c3336e1a97786` (2026-08-09T18:23:33Z, « fix the replay scaling the troop count by 10x ») ; sous-module OpenFrontIO a `dcc18d5231af6253b0e991bf04a4c764982fe262`.
- **Licence constatee [F]** : **pas de fichier LICENSE a la racine** ; le README declare le harnais « distributed under compatible AGPL terms » et renvoie aux licences du sous-module. [H] Intention AGPL non materialisee par un fichier racine : ne rien copier.
- **Faits utiles [F]** : « A deterministic, inspectable harness in which one LLM plays a fixed OpenFront match on Japan » contre 3 nations Medium, via OpenRouter ; menu d'IDs d'actions legales deterministe, une seule ID, `hold` = no-op explicite, sortie invalide → 1 reessai puis `hold`, 5 echecs → abandon ; menu toutes les 100 ticks ; hachages d'etat/observation/menu/tuiles par decision ; changer le scenario = nouvelle version de benchmark. Aucun taux de victoire sur la page ; `writeup.md` non lu.
- **Limites [H]** : scenario unique, agent LLM.
- **Transfert [S]** : discipline de benchmark versionne (hachages par decision) comme EXIGENCE de format du harnais commun STR-070 (deja partiellement dans `eval_big.py` : `integrity_block`, `code_identity`).
- **Statut : comparaison/idee seulement.**

## B. Articles scientifiques (STR-068)
Licence : les pages arXiv n'affichent (dans le resume) qu'un lien « view license » dont le type n'a pas ete lu ; pages Nature/Elsevier inaccessibles (redirection d'authentification). **Une licence d'article ne couvre pas un code publie a part ; seules des idees sont utilisees ; aucune implementation de reference n'a ete lue ni copiee.**

| Ref | Existence verifiee [F] | Idee utile [F/H] | Limite pour OFSI [H] | Bras |
|---|---|---|---|---|
| PPO — Schulman, Wolski, Dhariwal, Radford, Klimov, arXiv:1707.06347 (v2 28/08/2017) | oui (page arXiv) | objectif substitut a ratio ecrete, plusieurs epoques sur le meme lot | on-policy : collecte dominante chez nous (STR-067) | A |
| Options — Sutton, Precup, Singh, « Between MDPs and semi-MDPs… », Artificial Intelligence 112(1–2):181–211, 1999, DOI 10.1016/S0004-3702(99)00052-1 | oui (recherche web ; page Elsevier non lue) | option = politique + condition d'arret (+ initiation) ; options sur un MDP = SMDP | n'apprend pas les options (voir option-critic) | B, J |
| IMPALA — Espeholt et al., arXiv:1802.01561 (v3 28/06/2018) | oui | acteurs/learner decouples, correction V-trace | concu pour des milliers de machines | D |
| APPO — doc RLlib `docs.ray.io/en/latest/rllib/algorithms.html` | oui (page lue) | « asynchronous variant of PPO based on the IMPALA architecture » ; surrogat ecrete + V-trace optionnel ; reseau cible (`target_network_update_freq`, `tau`) ; tampon circulaire ; « originally published under the name IMPACT » | licence Ray non indiquee sur la page lue (non verifiee) | D |
| DreamerV3 — Hafner et al., « Mastering diverse control tasks through world models », Nature 640:647–653 (2025), DOI 10.1038/s41586-025-08744-2 ; preprint arXiv:2301.04104 | oui (RePEc + recherche) ; acces ouvert/licence NON verifies | RSSM + acteur-critique en imagination, configuration unique sur >150 taches (resume) | details (symlog, free bits, normalisation des retours) non relus ici → relire le preprint avant implementation | E |
| MuZero — Schrittwieser et al., arXiv:1911.08265 (v2 21/02/2020) | oui | modele appris de recompense/politique/valeur + recherche, sans les regles | 1–2 joueurs ; FFA a centaines de joueurs non couvert | G |
| EfficientZero — Ye, Liu, Kurutach, Abbeel, Gao, arXiv:2111.00210 (NeurIPS 2021) | oui | MuZero econome (Atari 100k ≈ 2 h de jeu) | composants non detailles dans le resume : lire le texte | G |
| SAC — Haarnoja, Zhou, Abbeel, Levine, arXiv:1801.01290 (v2 08/08/2018) | oui | acteur-critique off-policy a entropie maximale | concu pour le continu ; variante discrete = autre litterature non verifiee ici | H |
| AlphaStar — Vinyals et al., « Grandmaster level in StarCraft II using multi-agent reinforcement learning », Nature 575 (2019), DOI 10.1038/s41586-019-1724-z | oui (recherche web) ; licence non verifiee | ligue : agents principaux, exploiteurs principaux, exploiteurs de ligue ; PFSP (detail via source secondaire) | budget hors de portee ; 1v1 | C |
| DAgger — Ross, Gordon, Bagnell, arXiv:1011.0686 (v3 16/03/2011) | oui | agregation des etats visites par l'eleve, labels d'oracle | plafonne par l'oracle (professeur v5) | I |
| IQL — Kostrikov, Nair, Levine, arXiv:2110.06169 | oui | jamais d'action hors donnees ; valeur par expectile ; extraction par BC ponderee par l'avantage ; bon ajustement en ligne apres offline | couverture des donnees OFSI limitee | I, H |
| CQL — Kumar, Zhou, Tucker, Levine, arXiv:2006.04779 (v3 19/08/2020) | oui | Q conservatrice par regularisation hors support | espace d'action combinatoire : regulariser via le decodeur autoregressif | I, H |

## C. Antecedents d'OFSO (STR-069) — aucune revendication de nouveaute
**[F]** = existence verifiee dans cette passe (page arXiv ou recherche web) ; **[M]** = cite de memoire, NON verifie ici.

| Composant OFSO | Antecedents | Statut |
|---|---|---|
| Monde appris + planification + apprentissage | Sutton, « Dyna, an Integrated Architecture for Learning, Planning and Reacting », AAAI 1991 pp. 160–163 (base UAlberta) ; Ha & Schmidhuber, « World Models », arXiv:1803.10122 ; DreamerV3 ; MuZero | [F] |
| Options / hierarchie apprises | Sutton-Precup-Singh 1999 ; Bacon, Harb, Precup, « The Option-Critic Architecture », arXiv:1609.05140 ; FeUdal Networks (Vezhnevets et al., 2017) | [F] ; FeUdal [M] |
| Bibliotheque de competences decouverte hors ligne | Ajay et al., « OPAL », arXiv:2010.13611 ; DIAYN (Eysenbach et al., 2018) | OPAL [F] ; DIAYN [M] |
| Encodeur relationnel / graphe | Zambaldi et al., « Relational Deep Reinforcement Learning », arXiv:1806.01830 ; Battaglia et al. 2018 | [F] ; Battaglia [M] |
| Distillation de recherche | Anthony, Tian, Barber, « Thinking Fast and Slow with Deep Learning and Tree Search » (Expert Iteration), arXiv:1705.08439 ; AlphaZero ; Schrittwieser et al., « Online and Offline RL by Planning with a Learned Model » (Reanalyse), arXiv:2104.06294 | [F] ; AlphaZero [M] |
| Recherche sur espaces d'action combinatoires | Hubert et al., « Learning and Planning in Complex Action Spaces » (Sampled MuZero), arXiv:2104.06303 ; Ontañón, NaiveMCTS / bandits combinatoires pour RTS (AIIDE 2013 ; JAIR 58:665–702, 2017) | [F] |
| Recherche multijoueur a coalitions (FFA + alliances) | Gray, Lerer, Bakhtin, Brown, « Human-Level Performance in No-Press Diplomacy via Equilibrium Search », arXiv:2010.02923 | [F] |
| Contrefactuels | Foerster et al., « COMA », arXiv:1705.08926 (base contrefactuelle) ; interne : `counterfactual.py`, `counterfactual_at.py` | [F] |
| Repartir d'etats sauvegardes (atlas) | Ecoffet et al., « Go-Explore », arXiv:1901.10995 ; Backplay (Resnick et al., 2018) | [F] ; Backplay [M] |
| Curriculum actif | Jiang, Grefenstette, Rocktäschel, « Prioritized Level Replay », arXiv:2010.03934 ; PAIRED (Dennis et al., 2020) | [F] ; PAIRED [M] |
| Replay priorise | Schaul, Quan, Antonoglou, Silver, « Prioritized Experience Replay », arXiv:1511.05952 | [F] |
| Self-play / ligue / PFSP | AlphaStar ; OpenAI Five (Berner et al., arXiv:1912.06680) | [F] |
| Critique sensible au risque (quantiles/CVaR) | RL distributionnel (Bellemare et al. 2017 ; Dabney et al. 2018) | [M] |
| Jeu de conquete proche (Generals) | Straka, Lisy, Schmid, arXiv:2606.23348 (v1 de ce registre) | [F] (v1) |

**Lecture honnete [H]** : ce qui pourrait etre propre a OFSO n'est pas un algorithme nouveau mais une **integration specifique au domaine** : (1) etiquettes contrefactuelles EXACTES par fourche du moteur officiel avec portes de fidelite (`counterfactual_at.fidelity_gate` ; snapshots invalides mesures a 5,6 % des planifications dans le JOURNAL du 2026-11-27) plutot que par modele appris ; (2) modele hybride regles exactes + residu, distinct de la voie rapide fidele ; (3) evaluation appariee FFA a grand nombre de bots. L'ensemble ressemble a Expert Iteration + Go-Explore + PLR combines : **toute publication devrait se presenter comme application/integration** sauf preuve d'un element inedit apres une recherche bibliographique systematique (NON faite ici).

## D. Regles d'usage (rappel)
Aucune source de ce registre ne fournit de poids, d'initialisation, de labels ou de donnees de distillation a OFSI. Adversaires externes admissibles en EVALUATION seulement, apres parite regles/version moteur et verification de licence (STR-052). Aucun code des depots A1–A5 n'a ete copie dans ce depot.
