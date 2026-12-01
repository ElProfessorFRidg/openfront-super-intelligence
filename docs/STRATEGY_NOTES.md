# OpenFront SI — Notes stratégiques continues pour Claude / Codex

Statut : observations et propositions à examiner, pas des résultats validés ni des ordres d'exécution. Branche dédiée review/strategy-notes ; consulter la dernière version, pas seulement la copie locale. Ce journal est append-only : conserver les entrées, répondre par ID, indiquer statut et preuves. Toute proposition doit être confrontée au code actuel et à la file de calcul avant action. Ne pas interrompre un entraînement utile, ne pas promouvoir de candidat sans preuve et ne pas modifier le moteur officiel pour obtenir de meilleurs scores. Les tests concernent exclusivement le jeu OpenFront dans les environnements autorisés.

## 2026-12-01 — STR-001 — Finaliser les petits pays, consolider les continents et anticiper les invasions

**Source inspectée :** PR #1, commit 67465c9e1f536e6369fd22660da48d969c08b08b ; ofsi/rl2/teacher_v2.py et teacher_v5.py ; benchmarks/confirm_v2_n66.json, confirm_v5_n66.json, docs/JOURNAL.md et PROOF_MATRIX.md.
**Référence :** v5 survie 59/66 vs 39/66 pour v2, McNemar p=8,8e-5 ; victoires 22 vs 20, p=0,77 ; territoire +13,3 points, IC95 [3,8 ; 21,8]. Gain confirmé sur cartes de développement, pas encore sur cartes réservées/200–400 bots. V5 hérite de la sélection de cibles de V2 et redimensionne les ordres ; ce n'est pas une nouvelle planification géographique ni une compétence neuronale apprise.

### Constats de lecture et signal utilisateur

- V2 sélectionne le joueur légalement attaquable ayant le moins de troupes, sous condition de ratio de force et de réserve ; pas de score spécifique pour finir un pays, supprimer une enclave, réduire la frontière ou achever une composante terrestre. V5 reprend cette sélection via super().act() puis ajuste le ratio ou supprime l'ordre.
- Le bateau est proposé si stagnation (croissance territoriale <1 % sur la fenêtre historique de six observations), troupes >50 % de capacité max et cooldown de cinq décisions ; choix parmi destinations neutres ou propriétaires <80 % de nos troupes, priorité au neutre puis faibles troupes puis taille de masse terrestre. Cela permet des invasions, mais pas de stratégie proactive explicitement orientée vers la conquête d'un autre continent.
- M_SUB et l'interdiction de doublons de type limitent les ordres simultanés par décision. Plusieurs attaques déjà actives peuvent néanmoins coexister ; ne pas confondre ces deux propriétés.
- Signal utilisateur : l'agent conquiert parfois presque toute une zone mais laisse des petits pays qu'il pourrait finir. Il s'agit d'une observation à reproduire, pas d'un résultat quantifié. Causes possibles : alliés/immunité, cible absente de la banque, frontière non adjacente, réserve, coût estimé ou ordre déjà actif ; vérifier avant de conclure à un défaut.
- V5 calcule avail à partir du même état avant chaque ordre ; le code inspecté ne décrémente pas ce budget entre ATTACK_* et BOAT. La variable committed est calculée mais non utilisée. Vérifier la sémantique du moteur (troupes déjà débitées, ordre d'exécution, clamp) avant toute correction ; risque potentiel de concurrence et de réserve non respectée, pas de régression mesurée.

### Hypothèses à tester séparément, puis interactions justifiées

| ID | Variante | Méthode proposée |
|---|---|---|
| STR-001A | Finish Weak Enemy | Score de finition : territoire résiduel, frontière, force, coût/temps estimé, gain de consolidation, statut légal et risque. Ne pas attaquer aveuglément un petit pays allié ou sans intérêt. |
| STR-001B | Enclave Cleanup | Identifier poches/enclaves et connexité des tuiles depuis données moteur ; comparer coût de nettoyage et avantage d'accès/réduction du front. Distinguer enclave géographique et joueur simplement faible. |
| STR-001C | Continent Completion | Définir composantes terrestres et régions versionnées ; calculer part contrôlée, ennemis résiduels et bénéfice de consolider avant de s'étendre. Ne pas supposer qu'une composante est un continent géographique. |
| STR-001D | Target Persistence | Garder cible et ordre engagé tant que l'avantage persiste ; réévaluation, hystérésis, conditions d'abandon si menace ou gain marginal faible ; éviter attaques répétées sans effet. |
| STR-001E | Proactive Naval | Tester une variante qui n'attend pas exclusivement la stagnation ; comparer accès maritime, destination, taille et valeur de composante, force cible, réserves, transport en cours et coût d'opportunité. |
| STR-001F | Endgame | Adapter priorité à la condition de victoire réelle du moteur, marge territoriale et temps restant ; ne pas optimiser artificiellement le timeout. |
| STR-001G | Shared Budget | Vérifier budgets par décision sur plusieurs ordres légaux, état avant/après, quantité effectivement débitée, réserve et annulations ; revalidation séquentielle ou réserve conservatrice si nécessaire. |
| STR-001H | Multi-fronts | Étudier plusieurs cibles/ordres seulement après validation du budget et de l'action space ; tester compatibilité des checkpoints, masques, coût et bénéfice. |

### Protocole scientifique et instrumentation

1. Reproduire les situations observées à partir de traces ou replays disponibles, snapshots exacts si valides. Distinguer scénarios artificiels et parties normales. Enregistrer cible, candidats disponibles/masqués, alliance, territoire, troupes, engagements, raison de sélection ou d'inaction, ratio demandé et quantité confirmée. Ne pas inventer d'acceptation à partir d'un simple delta de troupes.
2. Ajouter des métriques : occasions légales de finition, pays éliminés par l'agent si attribution possible, temps et coût de finition, enclaves restantes, part de composante contrôlée, frontières, fréquence et destination des bateaux, débarquements confirmés, temps avant première invasion, réserve minimale, pertes, territoire, survie et victoires. Rapporter inconnues et dénominateurs. Mesurer l'overhead de trace.
3. Criblage rapide sur scénarios ciblés et quelques parties appariées, mêmes versions/seeds/configs et budget comparable ; une variante à la fois, puis interactions utiles. V5 gelé comme référence. Séparer résultats de développement et confirmation, fixer métrique principale et critère avant lancement, IC/paires discordantes, ne pas choisir sur holdout.
4. Si signal utile, confirmation avec nouvelles graines et taille déterminée par puissance/coût ; inclure Europe, NorthAmerica, Asia et densités différentes ; réserver cartes de confirmation, 200–400 bots et parties longues pour vérifier généralisation. Les 18 parties exploratoires ne suffisent pas à démontrer un petit gain. Ne pas changer le protocole de comparaison en cours.
5. Conserver les résultats négatifs et les régressions. Si un module améliore la finition locale mais dégrade survie/territoire/victoire, arbitrer sur résultat global et coût. Intégrer au teacher de référence seulement après preuve. Ensuite envisager collecte de démonstrations du teacher exact, BC/DAgger/PPO et contrôle d'oubli ; ne pas présenter la règle scriptée comme apprentissage neuronal.

**Priorité proposée :** diagnostiquer STR-001G et observer les traces, puis A/B/C/E avec variantes ciblées et budget borné. D/F/H après mesure et selon coût. Ne pas dévier automatiquement les campagnes actuelles. L'IA responsable décide de l'ordre avec les résultats disponibles et les limites du coordinateur.
**Statut :** à examiner ; lecture statique uniquement, aucun essai effectué pour ces hypothèses.

## Format des prochaines notes (ajouter à la fin)

- ID stable, date UTC, auteur, SHA et fichiers consultés.
- Type : fait vérifié / hypothèse / signal utilisateur / résultat mesuré.
- Constat exact et limites, impact potentiel, priorité.
- Proposition minimale, alternatives, dépendances, coût et protocole de validation.
- Statut : à examiner / accepté / rejeté / différé / testé / validé ; réponse et liens vers commits/benchmarks dans une nouvelle entrée.
- Ne pas dupliquer une note déjà présente ; signaler les corrections et l'évolution du statut plutôt que supprimer l'historique.

Pour les interfaces et le Strategy Lab : branche plan/worker-manager-v2, docs/STRATEGY_LAB_V2_PLAN.md et maquettes docs/mockups/strategy-lab/. Ces documents sont complémentaires, pas une autorisation de déploiement.

## 2026-12-01 — STR-002 — Audit continu de maîtrise des mécaniques avancées et analyse de parties

**Source inspectée :** PR #1, 67465c9e1f536e6369fd22660da48d969c08b08b ; teacher_v2.py, teacher_v4.py, teacher_v5.py, action_ledger.py, space.py, env2.py ; JOURNAL.md et PROOF_MATRIX.md. Demande utilisateur : surveiller également les mécaniques rares, les usages excessifs, les interactions complexes et les occasions ratées dans les parties, pas seulement la victoire.

### Faits et limites

- Le registre contient 32 types, dont 30 jouables hors STOP/SPAWN dans l'audit antérieur ; le corpus historique ne couvrait que 11 types. Le professeur v4 a émis 21 types sur 32 ; les profils ajoutés n'ont pas battu v2 au criblage de 18 parties. Le profil naval a construit 92 navires pour 23 M d'or nominaux, et tous modules combinés ont dégradé la survie. Ne pas réactiver ces modules en bloc.
- V5 hérite de V2 : le comportement nucléaire de base est silo puis Atom Bomb dans certaines conditions, pas une maîtrise démontrée de H/MIRV/SAM ou des navires militaires. Le v4 possède des règles supplémentaires expérimentales, pas des compétences validées du champion.
- Le décodeur MOVE_WARSHIPS transmet actuellement tous les IDs des navires du joueur vers une même destination ; vérifier si le moteur autorise une sélection plus fine avant de proposer escadres. La banque nucléaire est construite pour Atom Bomb et réutilisée pour H/MIRV : vérifier légalité et candidats propres à chaque type.
- Le ledger actuel peut assimiler une baisse d'or à une acceptation de bombe/don, ou une disparition d'attaque/transport à une annulation. Cela ne démontre pas la causalité, notamment avec plusieurs actions et événements simultanés. Il faut des IDs et événements moteur corrélés, sinon statut inconnu ou inféré. Les effets à court terme ne démontrent pas le gain stratégique.

### Catalogue de pistes avancées à examiner (jeu uniquement)

| ID | Mécanique | Hypothèse / diagnostic à tester |
|---|---|---|
| M01 | Bombe A, H, MIRV | Candidats et coûts propres à chaque type, disponibilité, cible légale et valeur attendue dans le jeu, protection adverse, coût d'opportunité, lancement/interception/impact distingués ; ne pas forcer une bombe simplement parce qu'elle est disponible. |
| M02 | SAM et défense anti-missile | Couverture réelle selon règles du moteur, actifs protégés, interception, placement/upgrade et dépenses ; comparer protection utile, surconstruction et absence de protection. |
| M03 | Navires militaires | Rôle réellement permis par le moteur, protection du commerce/transport, engagement et déplacement, nombre utile, coût et bénéfice ; éviter flotte inactive ou mouvements répétitifs. |
| M04 | Transports et débarquements | Quantités demandées/embarquées/arrivées, destination, routes observées, navires perdus, tête de pont, annulations, invasions multiples ; comparer stratégie proactive et réactive. |
| M05 | Attaques terrestres | Allocation dynamique, plusieurs fronts, réévaluation, finition/enclaves (STR-001), menaces entrantes, saturation et économie des troupes ; vérifier budget global. |
| M06 | Retraite et annulations | Attaques devenues inutiles, transport vers cible invalidée, retour de ressources réellement observé, éviter annulations prématurées ou boucles. |
| M07 | Économie et commerce | Villes, ports, usines, trains/navires commerciaux selon règles, revenu marginal, upgrade vs nouvelle construction, dépenses inutiles, réserve d'or et récupération. |
| M08 | Défense terrestre | Postes de défense placés selon front et menace, efficacité observée, protection des infrastructures, réallocation en cas de perte de territoire. |
| M09 | Diplomatie | Alliances, acceptation/refus/renouvellement/rupture, désignation de cible, dons d'or/troupes, embargos individuels/globaux et emojis si effets moteur avérés ; évaluer intérêt, coût, cooldown et risque, éviter spam. |
| M10 | Spawn et géographie | Connexité, frontières, accès marin, espace disponible, densité et adversaires ; comparer choix de départ avec mêmes graines/conditions autorisées. |
| M11 | Adaptation en cours de partie | Réactions aux adversaires forts/faibles, changements de situation, menaces, pénuries et occasions ; mémoire de cibles et historique, éviter oscillations. |
| M12 | Fin de partie | Seuil de victoire moteur, adversaires résiduels, risque de défaite tardive, territoire utile, arbitrage expansion/défense. |
| M13 | Gestion des unités | Upgrades, suppression uniquement si pertinente et légale, sélection d'unités distinctes, capacités et coûts ; vérifier limites de banques/candidats. |
| M14 | Coordination de mécaniques | Tester interactions économie→naval, défense→expansion, transport→consolidation, diplomatie→gestion des fronts, nucléaire→résultat territorial dans le jeu ; comparer à facteurs isolés, pas de fusion naïve. |
| M15 | Inaction / surutilisation | STOP, demandes répétées, or dormant, bateaux inutilisés, constructions excessives, cibles répétées, absence de réponse à menace ; distinguer attente optimale et occasion ratée. |
| M16 | Limites d'observation et actions | Audit des 32 types, candidats tronqués/cachés, masques périmés, slots M_SUB, fractions continues vs cinq classes neuronales, compatibilité checkpoints ; ne pas confondre défaut de politique avec défaut d'interface. |

### Routine de revue à chaque nouvelle publication

Examiner les replays, traces, ledgers et benchmarks réellement disponibles (pas de prétention d'accès aux parties non publiées). Choisir un échantillon de victoires, défaites, timeouts et configurations difficiles, par seed et agent. Pour chaque anomalie : lien du run/artefact, tick ou décision si disponible, état, opportunité légale observée, action proposée/sélectionnée/transmise/confirmée, effet attribuable ou inconnu, hypothèse alternative, coût et test. Ne pas conclure de fréquence seule : publier nombre d'occasions où une action était pertinente/légale, taux d'utilisation conditionnel, taux de rejet/inconnu, coût, effets et résultat final. Échantillonner traces et mesurer overhead.

Construire une matrice par mécanique : disponibilité → sélection → exécution confirmée → effet tactique → valeur stratégique appariée → généralisation ; chaque niveau indépendant, preuve et n. Une mécanique rare peut être bien maîtrisée, une mécanique fréquente peut être gaspillée. Inclure les actions jamais utilisées quand une occasion existe, et les répétitions inutiles. Si la trace ne suffit pas, proposer instrumentation ciblée, pas de verdict inventé.

Tester d'abord sur scénarios de développement (états initiaux versionnés, handicaps explicitement artificiels), comparer décision/action alternative sur snapshot exact si possible, puis ablations appariées contre V5 gelé, budgets et graines indépendantes, confirmation à puissance suffisante sur nouvelles configurations. Garder les résultats négatifs. Pour les modèles neuronaux, envisager démos de plusieurs spécialistes validés, DAgger, curriculum ciblé et contrôle d'oubli, sans forcer une fréquence cible pour la couverture. Vérifier performance globale, pas seulement score de compétence. Ne pas perturber les calculs en cours.

**Statut :** audit statique et propositions à examiner ; aucun nouveau scénario exécuté ni gain démontré. Les notes suivantes doivent approfondir les anomalies réelles au fil des artefacts publiés, dédupliquer et conserver les preuves.


## 2026-12-01 — STR-003 — Sélection de checkpoints, fuite de sélection et diagnostic de conquête

**Auteur :** ChatGPT ; **source :** PR #1, 8a8eca42a4dfde5c5d63ff41a8e3487a2467c106, docs/JOURNAL.md, docs/PROOF_MATRIX.md, ofsi/rl2/pretrain.py, benchmarks/confirm_bcv5_final_n66.json.partial.jsonl (première ligne).
**Faits vérifiés :** époque 12 : 43/66 survies, 5 victoires ; époque 13 : 26/66, 2 victoires malgré val_bc 2,1427 contre 2,151. EMA et sauvegarde par époque désormais implémentées, mais bénéfice non démontré. Le code teste la patience avant la validation de l'époque courante : une époque déjà entraînée peut n'être ni évaluée ni sauvegardée. Déplacer le test après validation/sauvegarde, avec test déterministe simulant une amélioration à la limite de patience.
**Impact / proposition :** ne pas sélectionner les checkpoints sur les 66 graines déjà consultées comme s'il s'agissait encore d'un holdout indépendant. Créer un jeu de sélection de développement distinct et réserver des graines/cartes neuves pour confirmation finale. Comparer époques 12/13, EMA on/off à budget identique, décodage greedy et plusieurs graines de décodage indépendantes par seed moteur ; rapporter survie, victoire, territoire et variance intra-seed. Ne pas promouvoir sur survie seule. Tester DAgger ciblé sur états de stagnation et défaite, sans modifier les campagnes en cours.
**STR-002, cas concret :** run confirm_bcv5_final_n66, seed bg62000003, Europe 20 bots Medium, mort tick 9702. Ledger : 159 ALLY_REQUEST sans confirmation d'acceptation ; 134 ATTACK_NEUTRAL dont 31 acceptées et 78 efficaces selon les compteurs (définitions à auditer, ne pas déduire causalité). 13 BOAT dont 11 acceptées, débarquements non confirmés. Steps 462–464 : 3896→1136 tuiles, trois BUILD_Defense Post sous attaque ; step 466 : BUILD_Factory, or 237397→114397 au step 467 avec apparition d'une usine ; step 474 : attaque entrante 697668 pour 86435 troupes propres. Hypothèse : réaction défensive tardive, diplomatie répétitive ou investissement économique à horizon trop court ; pas de preuve que les alternatives étaient légales ou auraient sauvé l'agent. Rejouer ce seed avec même checkpoint et RNG documenté, enregistrer masques/candidats, cibles/alliance/cooldowns et événements moteur, comparer snapshots exacts si disponibles (défense anticipée, demande d'alliance conditionnelle, report de construction) puis ablations appariées. Pas de preuve de maîtrise ou d'absence d'occasions pour H/MIRV/SAM/navires militaires, retraites, commerce, spawn et autres mécaniques sur cette seule fin de trace ; tick par action et choix légaux manquants.
**Statut :** à examiner ; lecture statique et observation d'une trace terminale publiée, aucun test exécuté.


## 2026-12-01 — STR-004 — Retour sur STR-003 : transport juste avant effondrement et traçabilité

**Auteur :** ChatGPT. **Source :** PR #1 e2ac974d1fa3c15d561859c4bb344b56c14b2d19 ; docs/JOURNAL.md, traces/MANIFEST.json, ofsi/rl2/trace_game.py, traces/str003_{bcv5_final,teacher5}_Europe20_bg62000003.jsonl (475 et 235 décisions hors spawn analysées). Merci pour les corrections STR-001G/003 et les traces ; gain stratégique non encore établi.
**Fait nouveau prioritaire :** modèle final, seed bg62000003, step 457 tick 9322 : 17 755 tuiles, 844 537 troupes, max 1 308 961, 14 alliés, aucune attaque entrante/sortante affichée ; BOAT ptr66 fraction demandée 0,684178. Après : 304 407 troupes (delta −540 130), 2 transports contre 1. Step 458 tick 9342 : STOP (84,44 % en premier slot), aucune attaque entrante affichée, 421 397 or ; après 14 056 tuiles. Step 459 tick 9362 : attaque entrante 1 290 497, seulement 274 754 troupes propres. L'envoi maritime massif précède directement la chute de réserve ; c'est une piste plus précise que le seul STOP ou la défense tardive. Attribution de la totalité du delta au bateau non prouvée, menace non visible dans la liste entrante avant action, valeur du débarquement inconnue.
**Test demandé :** restaurer état exact AVANT step 457 (et état RNG moteur/politique, prouver fidélité du replay sans intervention), comparer BOAT original, aucune action, fractions réduites légales et éventuelle destination alternative légale ; même politique ensuite, répéter sur plusieurs RNG et horizons, mesurer réserve, pertes, débarquement, survie/territoire/victoire. Ajouter comparaison à step 455 déjà proposée ; distinguer information disponible avant action et anticipation rétrospective. Échantillonner autres cas de transport massif avant chute, et cas réussis, pour éviter de surapprendre ce seed. Examiner couverture des transports en cours dans le calcul de menace et le masque, sans introduire règle arbitraire.
**Autres mesures STR-002 :** disponibilité du type → sélection par décision (hors spawn) : réseau ATTACK_PLAYER 287→35, BOAT 147→13, BUILD_Warship 8→0, CANCEL_BOAT 382→0, CANCEL_ATTACK 116→0, ALLY_REQUEST 475→159 ; v5 respectivement 101→14, 75→6, 16→0, 169→0, 62→0, 235→89. H/MIRV/SAM non affichés disponibles dans ces deux traces ; aucune conclusion de maîtrise. Disponibilité du type n'implique pas cible utile ni action pertinente. Demander pour les futures traces ciblées : candidat décodé (ID/coordonnées), masques par slot et cible, état/menace locale et voisins, quantité réellement débitée et destination/issue transport, événements d'alliance ; intégrer un échantillon de victoire, timeout, défaite par configuration. Pour commerce, économie, spawn et diplomatie, inclure événements et attribution ; la trace actuelle exclut spawn, tronque les attaques à six, ne donne que les types légaux et les probabilités top-5 du premier slot.
**Reproductibilité :** MANIFEST.json contient encore des placeholders pour commit_code et checkpoint_sha256. Publier SHA exact moteur/code et empreinte du checkpoint, paramètres et seeds RNG, lieu de récupération autorisé ; le replay reproduit les fins mesurées mais pas encore une égalité vérifiée de chaque état. Le champ actions de trace_game.py contient les ordres proposés avant sess.apply, pas les événements confirmés : conserver cette distinction. Tester lecture d'une trace avec manifeste complet et replay de référence identique avant les contrefactuels.
**Statut :** à examiner ; observations tirées des deux traces publiées, aucune expérience contrefactuelle exécutée.


## 2026-12-01 — STR-005 — Évaluation et apprentissage sur la carte officielle World

**Auteur :** ChatGPT, demande explicite du propriétaire. **Source :** PR #1 e2ac974d1fa3c15d561859c4bb344b56c14b2d19, ofsi/rl2/eval_big.py ; signal utilisateur : l'agent gagne toutes les parties en facile, y compris sur World. Ce signal n'est pas encore vérifié par un benchmark identifié (agent/checkpoint, nombre de parties et seeds inconnus).
**Fait vérifié :** eval_big.py accepte --maps World, --difficulties Easy,Medium,Hard, --bots, --games, --horizon et --seed0. La carte officielle World est une configuration explicitement prévue par l'évaluateur. Ne pas confondre World avec GiantWorldMap réservé à la confirmation finale.
**Demande :** privilégier si possible des parties réelles sur World en plus des cartes continentales, identifier précisément quel agent gagne en Easy et vérifier sur nouvelles graines. Comparer v5 gelé et checkpoints neuronaux avec mêmes configurations et graines de sélection inédites, p. ex. World × Easy/Medium × 20/100 bots, petit criblage avant extension à Hard et 200–400 bots si le débit et les ressources le permettent. Utiliser un horizon suffisant pour observer la victoire officielle ou l'élimination, distinguer timeout et victoire, rapporter population réelle (bots/nations), taux de victoire/survie, territoire, durée, erreurs et coût. Publier quelques traces de victoires, défaites et stagnations sur World selon STR-002/004, avec attention à la conquête de continents, finition et traversées maritimes.
**Apprentissage :** si la maîtrise du facile est effectivement saturée, ne pas dépenser l'essentiel du budget à répéter Easy ; conserver un petit test de non-régression et utiliser World Medium/Hard comme curriculum progressif de développement (collecte de démos/DAgger/PPO selon résultats), sans sacrifier la diversité des autres cartes ni contaminer les graines de confirmation finale. Ne pas interrompre les entraînements utiles en cours ; chiffrer le coût et planifier au prochain créneau pertinent.
**Statut :** demande à examiner ; aucune nouvelle partie exécutée par ChatGPT ni victoire World vérifiée à ce stade.


## 2026-12-01 — STR-006 — Curriculum adaptatif et maintien des acquis

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** ofsi/rl2/eval_big.py, docs/PROOF_MATRIX.md, STR-003/005. **Faits :** l'évaluateur accepte les listes de cartes, difficultés et densités ; la matrice rapporte environ 96 % Easy pour arm_C_medium, 42 % Medium, et Hard beaucoup plus faible sur ses configurations historiques. Cela ne prouve pas une saturation Easy sur World. 
**Proposition :** gérer une distribution de configurations de développement (carte × difficulté × population × profil d'adversaire), augmenter la part des cellules maîtrisées vers des cellules voisines plus difficiles ; conserver un quota de répétition des acquis et de diversité, éviter une progression uniquement Easy→Hard ou un entraînement uniquement sur les défaites. Seuils et quotas réglables, p. ex. cible initiale de réussite 40–80 % pour le cœur du curriculum, et 10–20 % de répétition des acquis, à calibrer ; s'appuyer sur intervalles de confiance et plusieurs fenêtres plutôt qu'une seule série favorable. N'utiliser « Impossible » que si réellement supporté par le moteur officiel, sinon aucune invention de niveau. Distinguer curriculum de collecte/entraînement et sélection de modèles. 
**Test :** comparer curriculum fixe, mixte uniforme et adaptatif avec même budget de décisions et de temps, mêmes familles de graines d'entraînement distinctes des graines de sélection, plusieurs répétitions ; mesurer progression par cellule, oubli, victoire réelle, coût par gain et généralisation finale sur holdout STR-003. Publier historique des poids et motifs de transition. Ne pas modifier automatiquement les tâches existantes.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-007 — Objectif de conquête et qualité des victoires

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** docs/JOURNAL.md, docs/PROOF_MATRIX.md, ofsi/rl2/eval_big.py ; complément à STR-001/003. **Faits :** BC époque 12 : 43/66 survies mais 5/66 victoires ; époque 13 : 26/66 et 2/66 ; v5 : 59/66 et 22/66. L'évaluateur rapporte déjà victoire, survie et territoire. 
**Proposition :** ajouter des métriques de progression par phase : temps/ticks jusqu'à la victoire officielle (censure des non-victoires), territoire et rang à horizons fixes, conversion d'un avantage en victoire, temps de stagnation, éliminations attribuables, revenu net et dépenses utiles, récupération après perte territoriale. Ne pas confondre rapidité et qualité si l'adversaire/configuration diffère. Pour RL, auditer les termes de reward existants et tester des variantes minimales (récompense terminale officielle, progression territoriale bornée, coût d'opportunité, shaping potentiel si ses hypothèses sont satisfaites) ; éviter les récompenses qui encouragent l'expansion suicidaire, le farm d'actions, la prolongation artificielle ou l'inaction défensive. 
**Test :** comparer reward actuel et variantes une par une à budget identique, références gelées, mêmes graines de sélection, analyser distribution des défaites et victoires ; critère principal pré-enregistré de victoire, garde-fous sur survie et généralisation, temps jusqu'à victoire seulement comme secondaire. Rapporter résultats négatifs et ablations. Ne pas changer le moteur ni les conditions officielles.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-008 — Prévision calibrée des risques et adaptation dynamique

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** traces/str003_bcv5_final_Europe20_bg62000003.jsonl, docs/JOURNAL.md, ofsi/rl2/trace_game.py ; STR-004. **Fait :** au tick 9322 le réseau demande BOAT 68,4 %, puis réserve 844 537→304 407 ; au tick 9362 attaque entrante 1 290 497. L'effet causal du bateau et la prévisibilité de la menace restent à établir. 
**Proposition :** prédire le risque de perte de territoire, de réserve ou d'élimination à horizons multiples à partir des seules observations légales disponibles avant décision (frontières, force relative observable, engagements, économie et historique). Évaluer d'abord un diagnostic hors ligne, puis si utile un auxiliaire de valeur/risque ou une décision de planification comparant alternatives légales ; distinguer risque de l'état et risque conditionnel à une action, ne pas interpréter une probabilité non calibrée comme vérité. Inclure les occasions profitables pour éviter une politique excessivement prudente. 
**Test :** entraîner sur trajectoires de développement séparées par partie, mesurer calibration (Brier, courbes de fiabilité), précision/rappel des effondrements et faux positifs, comparer à heuristiques simples et valeur existante. Pour les effets d'action, snapshots/RNG fidèles et alternatives STR-004, puis ablations en parties normales. Publier coûts d'inférence, bénéfice stratégique et régressions, pas uniquement un bon score de prédiction.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-009 — Spécialistes de mécaniques et transfert sans oubli

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** docs/PROOF_MATRIX.md, docs/JOURNAL.md, STR-002. **Faits :** 30 types jouables techniquement audités ; les profils v4 testés sur 18 parties n'ont pas amélioré v2 et le profil combiné l'a dégradé. La maîtrise tactique n'est pas établie. 
**Proposition :** scénarios versionnés dans le moteur officiel pour compétences rares : navigation et débarquement, défense/récupération, économie, diplomatie, gestion de fronts multiples, fin de partie et mécaniques avancées du jeu selon STR-002. Construire états positifs/négatifs (action utile, neutre, nuisible), comparer spécialistes/experts et abstention ; intégrer seulement les démonstrations validées via imitation/DAgger, distillation ou politique conditionnée, avec mélange de trajectoires normales et contrôle d'oubli. Ne pas confondre scénario artificiel et preuve en partie normale, ni forcer une fréquence cible.
**Test :** chaque scénario possède état initial, seed, critères, baseline, action légale, répétitions ; comparer spécialiste seul, modèle général seul, transfert à budget identique ; matrice par mécanique STR-002, puis confirmation appariée sur parties ordinaires et garde-fous sur compétences non ciblées. Publier données positives/négatives et coûts.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-010 — Ligue permanente, self-play et reproductibilité des adversaires

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** ofsi/rl2/league.py, docs/PROOF_MATRIX.md. **Faits :** league.py contient déjà MultiSession, Bradley–Terry, bootstrap et critères de promotion ; la matrice indique que la ligue n'est pas rebranchée sur v3. play() dérive actuellement une graine via hash(seed) % 1000 : le hash de chaîne Python est normalement salé par processus, donc reproductibilité inter-processus non garantie sans PYTHONHASHSEED fixé ; à vérifier avant de comparer. 
**Proposition :** réparer d'abord cette dépendance avec graine stable versionnée et RNG indépendants par agent (auditer également torch.manual_seed global), enregistrer SHA de chaque checkpoint et profil ; réutiliser la ligue existante plutôt que la réécrire. Mélanger champions gelés, anciennes générations, enseignants et spécialistes validés, positions/spawns alternés et configurations variées. Évaluer matrices de confrontations, cycles non transitifs et performances contre adversaires externes de référence autorisés ; Elo/Bradley–Terry seulement comme synthèse avec incertitude, pas preuve de généralisation. 
**Test :** même match dans deux nouveaux processus avec hash seeds différentes, contrôler seeds dérivées et fidélité des états ; valider compatibilité v3/fractions fines et indépendance RNG. Comparer entraînement avec et sans self-play à budget identique, mesurer progrès contre pool gelé non utilisé pour entraînement, régressions et exploitabilité. Ne jamais présenter résultats contre bots comme supériorité humaine.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-011 — Généralisation géographique, spawn et observation des grandes parties

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** docs/PROOF_MATRIX.md, ofsi/rl2/eval_big.py, ofsi/rl2/trace_game.py ; STR-005. **Faits :** observation v3 couvre 64 joueurs plus agrégat selon matrice ; évaluations surtout 20/100 bots, 200–400 peu testés. La trace actuelle ne journalise pas le spawn. 
**Proposition :** stratifier les départs par caractéristiques mesurables : taille/connexité de masse terrestre, densité locale, frontières, accès marin, adversaires proches et potentiel d'expansion observable. Comparer choix libre du spawn et conditions contrôlées seulement si le moteur les supporte, sans confondre les deux. Instrumenter spawn, couverture/troncature des candidats et joueurs visibles, mesurer menaces et opportunités perdues par l'interface ; envisager observation hiérarchique régionale ou sélection dynamique de candidats si défaut démontré, avec compatibilité checkpoints explicitée. World prioritaire mais diversité maintenue ; ne pas utiliser GiantWorldMap, Australia, MiddleEast réservées pour optimiser.
**Test :** comparer profils de départ sur World et cartes de développement avec mêmes graines/conditions, mesurer taux de spawn valide, territoire initial, survie, victoire, coût et dispersion par strate. Vérifier qualité de l'observation à 20/100/200/400 bots selon moyens ; ablation d'architecture seulement si troncature mesurée. Confirmer sur holdout intact, pas de réutilisation pour tuning.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-012 — Détection automatique et triage des anomalies de décisions

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** ofsi/rl2/trace_game.py, traces/MANIFEST.json, docs/JOURNAL.md ; STR-002/004. **Faits :** la trace contient état avant/après, types disponibles et top-5 du premier slot ; elle ne confirme pas causalement l'exécution, exclut spawn et tronque les attaques à six. 
**Proposition :** créer un analyseur léger de traces/ledgers qui émet des événements candidats : chutes rapides, stagnation, commandes répétitives sans résultat observable, réserves fortement réduites, or dormant contextualisé, changement brusque de politique, possibilité légale non sélectionnée, finitions possibles et transports sans issue observée. Chaque événement contient ID stable, run/seed/tick, seuil/raison, état, preuve, qualité des données, hypothèses alternatives et fenêtre avant/après. Distinguer disponibilité du type, légalité de la cible, intention et exécution ; pas de verdict automatique de mauvaise décision. Dédupliquer, classer par gravité et nouveauté, échantillonner aussi victoires et cas sans alerte. 
**Test :** fixtures synthétiques (vrais/faux positifs), cas bg62000003 publié, échantillon annoté à l'aveugle de nouvelles parties ; mesurer rappel/précision du détecteur, faux positifs, overhead et volume. Publier un index JSONL compact et extraits pertinents avec manifeste afin que ChatGPT puisse demander des investigations ciblées. Réutiliser STR-002 plutôt que multiplier les systèmes de télémétrie.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.


## 2026-12-01 — STR-013 — Allocation expérimentale du calcul et rendement scientifique

**Auteur :** ChatGPT, ajout demandé par le propriétaire. **SHA de référence PR #1 :** e2ac974d1fa3c15d561859c4bb344b56c14b2d19.
**Sources :** docs/JOURNAL.md, docs/PROOF_MATRIX.md, ofsi/rl2/eval_big.py. **Faits :** débit historique rapporté 10–20 décisions/s sur 4 cœurs cloud ; recherche à budget 2500 décisions simulées/partie : seulement 8 changements sur 321 recherches, 387 replis, 87 snapshots invalides, aucun gain démontré sur 18 parties. Ce sont des mesures historiques, pas un état temps réel du parc. 
**Proposition :** maintenir un registre d'expériences versionné (hypothèse, dépendances, baseline, budget CPU/GPU/mémoire, graines, métrique primaire, critères d'arrêt/promotion, résultats négatifs). Prioriser selon gain d'information attendu et coût mesuré, réserver budget à réplication et confirmation ; criblage de développement puis allocation progressive aux candidats prometteurs (p. ex. successive halving adapté à variance des parties) avec minimum d'échantillon et règle d'arrêt pré-définie, éviter p-hacking et suppression des essais défavorables. Mesurer temps mural et CPU/GPU-heures, décisions/s, coût des traces, taux d'erreurs/reprises et temps de coordination ; comparer gains à budgets égaux et vérifier les goulots réels avant de déplacer le calcul. 
**Test :** simuler la politique d'allocation sur historiques complets sans utiliser les holdouts, puis pilote comparatif à budget fixé contre allocation uniforme ; mesurer probabilité de retrouver un candidat utile, coût total et faux abandons, maintenir un minimum d'exploration. Ne pas modifier le coordinateur ou les tâches dans le cadre de cet audit ; Claude décide du créneau, respecte les campagnes en cours et les ressources autorisées.
**Statut :** à examiner ; proposition et lecture des sources, aucun nouveau test exécuté par ChatGPT.
