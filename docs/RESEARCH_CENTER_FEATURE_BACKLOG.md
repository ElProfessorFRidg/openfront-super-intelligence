# OpenFront SI — Backlog créatif : Research Center, Arena et Compute Lab

Statut : propositions à prioriser et à critiquer, non implémentées. Complète WORKER_MANAGER_V2_PLAN.md, DASHBOARD_SCIENTIFIC_V2_PLAN.md et la revue contradictoire. Les garde-fous P0 de WM2-REV-002 priment sur ce backlog. Ne pas tout construire d'un coup ; chaque idée doit prouver son utilité et respecter les contrats de provenance, leases, sécurité, quotas et limites locales. Priorités : A = fort intérêt après socle ; B = expérimentation ciblée ; C = confort ou recherche à différer. Le VPS reste coordinateur, pas machine de simulation.

## A. Research Studio : créer ses propres expériences sans code

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| R01 | Constructeur visuel de pipelines | Relier Collecte → BC → PPO → évaluation → décision avec des blocs ; compilation du DAG vers tâches allowlistées, validation des types d'artefacts et dépendances, simulation avant lancement. | A |
| R02 | Planificateur de campagnes | Définir une matrice maps × bots × difficulté × professeurs × seeds ; prévisualiser nombre réel de parties, décisions, heures PC et stockage ; distinguer combinaisons exploratoires et confirmatoires. | A |
| R03 | Expériences conditionnelles | Exemple : si le candidat franchit le seuil préspécifié, lancer la confirmation ; sinon suspendre ses descendants. DSL de conditions bornée, pas de code arbitraire ; vérifier incertitude et idempotence. | A |
| R04 | Analyse What-if avant lancement | Tester virtuellement budgets, nombre de PC, concurrence, répartition des shards ; afficher une fourchette d'ETA et hypothèses à partir des benchmarks de workload réellement disponibles. | A |
| R05 | Recherche adaptative d'hyperparamètres | Assistant successive halving/ASHA ou autre méthode validée, petits budgets puis augmentation ; visualisation des essais arrêtés, raisons et coût ; ne pas confondre budget court et performance finale. | B |
| R06 | Comparaison d'ablation guidée | Dupliquer une recette en ne changeant qu'une variable ; générer tableau de différences, conditions appariées et contrôles ; différencier effet isolé et interactions. | A |
| R07 | Présets partagés et versions | Recettes nommées (PPO stable, teacher, World long...), historique de révision, diff, favoris, clone privé ; figer version de recette dans chaque run. | A |
| R08 | Brouillons et panier de calcul | Préparer plusieurs expériences sans les lancer, les réordonner, voir le coût et soumettre le lot avec confirmation ; déduplication et dry-run. | A |
| R09 | Objectifs et budgets | Définir budget total heures/décisions, condition de fin, priorité et coût maximal ; contrôler l'admission et ne jamais promettre une victoire garantie. | A |
| R10 | Assistant de recherche IA | Brief structuré avec hypothèses, résultats, lacunes et tâches recommandées ; chaque suggestion présente preuve, coût, dépendances et risque ; approbation manuelle ou politique bornée explicitement autorisée, pas de shell distant. | A |

## B. Model Lab : comprendre ce que l'IA a réellement appris

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| M01 | Passeport du modèle | Carte de provenance imprimable, hash exact, architecture, taille, paramètres, datasets, version moteur, exposition réelle par carte/bots/difficulté, limites connues, date et liens de preuve. | A |
| M02 | Carte d'exposition interactive | Cliquer sur une carte → épisodes et décisions réellement vus par stage, difficulté et densité ; afficher zones jamais vues et configurations sous-représentées. Agrégats depuis manifests d'épisodes, pas déduits de la config seule. | A |
| M03 | Galerie des checkpoints | Parcourir la progression du même run, comparer checkpoint 10k/50k/100k ; figer chaque hash ; repérer régressions et choisir meilleur sur dev uniquement. | A |
| M04 | Model diff | Comparer deux checkpoints : archi, poids de paramètres, changements de recette, corpus, action space, distributions de sortie sur une suite d'états figés. Pas d'interprétation causale à partir des seuls poids. | B |
| M05 | Test de décision sur le même état | Sélectionner un snapshot officiel, voir actions proposées par plusieurs modèles/professeurs, cibles et ratios, top-k/probabilités si accessibles, masque et contraintes ; exécuter branches sur worker avec seed contrôlée. | B |
| M06 | Microscope d'erreurs | Regrouper défaites et anomalies : troupes épuisées, territoire bloqué, absence d'invasion, etc. Lier replay/logs et métriques ; cause présumée distincte d'effet attribué par instrumentation. | A |
| M07 | Couverture stratégique | Matrice des actions × situations : disponibles, proposées, sélectionnées, acceptées confirmées, effets observés et inconnus. Montrer condition/opportunités et non seulement fréquence ; ne pas forcer 32/32. | A |
| M08 | Généralisation / oubli | Comparer performance avant/après sur configurations de dev, stress, transfert ; détecter oubli catastrophique et spécialisations excessives, sans exposer holdout final aux choix de tuning. | A |
| M09 | Carte des forces et faiblesses | Petites fiches compétences (diplomatie, économie, défense, naval, etc.) fondées sur scénarios et métriques validés, avec n/IC ; aucune note subjective pseudo-scientifique. | B |
| M10 | Version « stable », « expérimental », « champion » | Alias par protocole avec historique et rollback d'alias ; jamais modifier le checkpoint immuable. Séparer meilleur contre bots, meilleur ligue, meilleure efficacité de calcul. | A |
| M11 | Export reproductible | Archive contenant manifestes, configs, hashes, résultats bruts disponibles, liens code/dataset et commandes autorisées ; réimport en quarantaine et vérification, pas de pickle inconnu chargé sur VPS. | A |

## C. Arena : jouer, observer et confronter les modèles

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| A01 | Match sur mesure | Choisir carte, modèles, nations/bots, difficulté, position/seed, horizon et lancer en environnement local/privé autorisé ; simuler sur worker et observer depuis site. | A |
| A02 | Mode duel et mêlée | 1v1, free-for-all multi-modèles et équipes si moteur le supporte ; règles, places et seeds contrôlées ; distinguer ligue interne et performance contre bots. | B |
| A03 | Tournoi automatique | Round-robin, suisse ou ligue continue à budget borné ; appariement et anti-biais des positions ; classement avec incertitude, historique de rencontres et fiches adversaires. | B |
| A04 | Écran spectateur | Carte plein écran, minimap, légende, suivi du modèle, zoom, focus, timeline et statistiques ; mode « réalisateur » qui choisit automatiquement les événements importants (sur critères explicites). | B |
| A05 | Replays synchronisés A/B | Deux versions côte à côte, même seed/config ; synchronisation par tick ou décision, pause/avance/image, différence territoriale et événements ; divergences de trajectoire clairement visibles. | B |
| A06 | Timeline des moments clés | Marqueurs attaque dans le jeu, alliance, trahison, construction, élimination, changement de rang ; sélectionner événement pour revenir au snapshot correspondant. | B |
| A07 | Replays compacts et partage | Export replay versionné ou capture SVG/PNG d'une carte/stat ; clips d'événements si disponibles ; accès authentifié, quotas, encodage et rendu sur worker/client. | B |
| A08 | Éditeur de scénarios tactiques | Choisir état/snapshot validé et problème stratégique (encerclement, ressources, invasion, alliance) ; enregistrer seed, état et objectifs ; moteur officiel sans modification des règles pour benchmarks normaux. Scénarios artificiels séparés. | B |
| A09 | Contrefactuels | Depuis un snapshot, comparer décision réellement prise vs autres actions/ratios sur plusieurs suites de seeds ; montrer variance et coût, sans prétendre qu'un rollout court établit optimalité. | B |
| A10 | Défis de la semaine | Batterie de scénarios de dev renouvelés et budget fixé ; scores séparés par scénario, éviter que les tests deviennent un holdout contaminé. | C |
| A11 | Mode humain contre IA | Partie privée ou solo sur moteur compatible et avec autorisation ; collecter feedback et replay sur consentement ; aucune automatisation de parties publiques non autorisées ni classement humain revendiqué sur bots. | C |

## D. Data Lab : rendre visible et fiable le contenu des données

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| D01 | Explorateur de datasets | Distribution des maps, difficultés, actions, épisodes, enseignants, gagnants/perdants, durée et taille ; version, hash et provenance ; filtres et aperçu échantillonné. | A |
| D02 | Détecteur de mauvais dataset | Alerter sur mauvais teacher/params (ex. ally_mode), version incompatible, seeds dupliquées, démos invalides, NaN, labels/masks incohérents ; rapport avec exemples et validation. | A |
| D03 | Détecteur de fuites | Registre des splits et seeds, recouvrement par épisode et snapshots, verrouiller holdout final ; distinguer évaluation dev/confirmation. | A |
| D04 | Assistant de couverture | Repérer situations et mécaniques rares, proposer collecte ciblée ou scénarios ; coût et biais explicités, ne pas remplir artificiellement les données. | B |
| D05 | Diff de corpus | Comparer deux datasets par taille, diversité, distribution, win rate, professeur et qualité mesurée ; comparer métriques sur validation commune lorsque pertinent. | A |
| D06 | Versionner les transformations | Filtrage/pondération/échantillonnage traçables avec manifestes, seeds et hash de sortie ; prévisualiser impact sans écraser données sources. | A |
| D07 | Carte des échecs de collecte | Voir chunks manquants/corrompus, worker source, reprise d'un shard précis ; validation de checksum, déduplication et quotas. | A |
| D08 | Bibliothèque de scénarios et adversaires | Registre de profils et paramètres, état de validation, versions et provenance ; référencer depuis recettes et tournois. | B |

## E. Compute Lab : exploiter au mieux chaque PC

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| C01 | Passeport de performances par PC | Matrice par workload/map/modèle : throughput, p95, RAM/VRAM, durée de warmup, compatibilité, date du benchmark ; éviter un seul score CPU/GPU universel. | A |
| C02 | Vue des goulots | Graphe empilé moteur/collecte/IPC/inférence/train/I/O, suivi CPU par cœur, GPU compute, température et pagination ; expliquer pourquoi le GPU reste à 3 % au lieu de recommander aveuglément une carte plus puissante. | A |
| C03 | Simulateur d'allocation | Comparer 1 PPO, PPO+eval, 2 PPO et plusieurs shards CPU ; estimer débit global, marge OS et temps restant à partir de mesures ; lancer autotune explicite. | A |
| C04 | Mode « PC disponible 2 heures » | Déclarer fenêtre de disponibilité (secteur, horaire, utilisateur inactif), remplir avec tâches adaptées et checkpointables, drain avant échéance ; politique locale prioritaire. | A |
| C05 | Priorité instantanée à l'utilisateur | Bouton pause courte / je joue / je travaille, réduction de charge à la demande et reprise ; gestion locale même VPS offline, aucune collecte de contenu de session. | A |
| C06 | Carte de chaleur des ressources | Historique heure par heure, charge, débit et indisponibilité ; aide à choisir horaires de calcul et détecter gaspillage. | B |
| C07 | Cache intelligent | Précharger bundle/dataset/checkpoint probable sur PC autorisé et disponible, coût réseau/disque, hash et réutilisation ; cancel si tâche obsolète, ne pas concurrencer inutilement calcul. | B |
| C08 | Mode maintenance des PC | Retirer temporairement une machine de la planification, attendre checkpoint confirmé, réparer/update, réintégrer après canary ; historique et raisons. | A |
| C09 | Comparaison des profils d'énergie | Mesurer performances par joule si capteurs fiables, sinon consommation inconnue ; calibrer équilibré/high/extreme ; aucune estimation présentée comme mesure. | B |
| C10 | Diagnostic différentiel | Comparer ce qui a changé depuis dernier succès : proxy, driver, runtime, version, path, disque, température, paramètres ; recommandations et lien à incident similaire. | A |
| C11 | Assistant ajout ordinateur | QR/lien d'enrôlement à durée et droits limités, choix de profil et consentement, progression setup en direct ; jeton masqué et révocable, pas de secret dans QR permanent. | A |
| C12 | Inventaire fleet et mises à jour | Groupes PC par matériel/lieu autorisé, compatibilité, canal stable/canary, versions et mises à jour éligibles ; rollout et drain, pas de commande arbitraire. | A |
| C13 | Simulateur de capacité future | Ajouter fictivement un PC et comparer ETA sur workloads benchmarkés ; indiquer extrapolation et incertitude, pas de gain fictif de VRAM agrégée. | B |

## F. Interface, notifications et collaboration

| ID | Idée | Expérience utilisateur et piste d'implémentation | Priorité |
|---|---|---|---|
| U01 | Tableau de bord personnalisable | Widgets sélectionnables, disposition sauvegardée, profils opérateur/scientifique/spectateur ; limites aux requêtes et widgets lourds. | B |
| U02 | Palette de commandes | Ctrl+K pour retrouver modèle, tâche, PC, action, replay ; contrôles selon permissions, confirmation avant exécution coûteuse. | B |
| U03 | Vues à partager | Lien authentifié vers graphique/comparaison avec filtres, hash et date ; export snapshot SVG/HTML statique optionnel sans token. | A |
| U04 | Flux d'activité façon timeline | Changements de versions, tâches, modèles, résultats, pannes, réparations, décisions IA/humaines ; filtres et liens, événements durables dédupliqués. | A |
| U05 | Centre de notifications | Préférences par type, importance, digest ou immédiat, acquittement ; web push/e-mail seulement opt-in si supportés, éviter spam et secrets. | B |
| U06 | Carnet de recherche | Notes liées aux runs/figures, hypothèses, décisions, résultats négatifs et liens vers GitHub ; auteurs identifiés, historique et exports. | A |
| U07 | Boîte de propositions des IA | Claude/Codex/ChatGPT déposent suggestions structurées ; différences, votes consultatifs, acceptation/rejet par propriétaire, conversion en brouillon de campagne ; API permissions bornées. | B |
| U08 | Rapport de progression quotidien | Générer les changements significatifs et chiffres comparables, nouveautés techniques et expériences négatives, liens preuves ; pas de claim calcul non publié, afficher fraîcheur. | A |
| U09 | Mode présentation | Page plein écran pour suivre les PC et courbes live, sans commandes dangereuses ; plein écran spectateur et captures exportables. | C |
| U10 | PWA mobile | Site installable, lecture mobile, notifications optionnelles ; cache interface et dernier état daté, jamais accepter commande offline ambiguë. | B |
| U11 | Commandes rapides par lot | Sélectionner tâches/PC, pause/drain/retry compatibles, aperçu impact et confirmation, résultats par entité ; aucun arrêt sauvage global par défaut. | A |
| U12 | Historique et retour arrière | Annuler un brouillon/changement de priorité, retrouver paramètres antérieurs, restaurer alias modèle ; indiquer actions irréversibles, audit intégral. | B |
| U13 | Aide contextuelle | Explication accessible des métriques (KL, entropy, NLL, IC, throughput, etc.), limites et lien vers définitions ; pas de valeur seuil universelle inventée. | A |

## G. Graphiques et outils scientifiques supplémentaires

- Vue « course des modèles » : progression des taux de victoire par budget de calcul ou décisions, courbes alignées sans extrapolation ; événements checkpoint et IC ; distinguer taux d'entraînement et évaluation indépendante.
- Matrice A/B par paire : couleurs pour victoire/défaite/égalité, cliquer ouvre la partie et sa provenance ; graines communes seulement si protocole le permet.
- Pareto qualité/coût : performance vs temps mur, ressources et énergie si disponible ; front de Pareto sous incertitude, éviter un score magique.
- Cartes de performance : heatmaps map/bots/difficulté et cartes de stress ; sélectionner une cellule crée une comparaison ou un brouillon d'expérience.
- Diagramme de flux des données : datasets -> runs -> checkpoints -> évaluations -> champion ; provenance et manque de données visibles, pas un arbre artificiel si plusieurs parents.
- Replay de courbes : curseur temporel commun, points d'inflexion et logs associés ; comparer avant/après événement sans conclure causalité.
- Dashboard configurable de métriques : sauvegarder la définition de chaque graphique, série, filtres, axes, fenêtre de lissage et thème ; SVG/PNG/CSV/JSON ; tests visuels et statistiques.
- Comparaison de scalabilité : throughput vs nombre d'envs/processus, rendement marginal et p95 ; associer au PC et version runtime/engine.
- Vue incertitude : taille d'échantillon, paires discordantes, effet minimal, IC ; calcul de puissance à partir d'hypothèses affichées, extension exploratoire vs protocole séquentiel valide.
- Inspecteur de budget : coût cumulé par campagne, données et décisions réutilisées, résultats négatifs compris ; pas de suppression des essais défavorables.

## H. Garde-fous et livraison

Dépendances : P0 cohérence baux et résultat canonique, sécurité service/runtime, updater, sauvegarde/reprise, compatibilité et provenance avant actions automatisées. Dashboard D0/D1/D2/D3 en priorité ; des prototypes lecture seule de graphes/registre/chronologie peuvent utiliser les artefacts vérifiés en parallèle sans changer le worker. Pas de live replay lourd sur le canal de contrôle. Stockage : agrégats et artefacts par hash, rétention/pins, budget CPU/RAM/disque/réseau explicite, pagination et virtualisation, payloads bornés. Ne pas mettre le dashboard en concurrence avec l'entraînement. Les graphiques peuvent être SVG pour les séries agrégées, Canvas/WebGL si très nombreuses, export vectoriel fidèle.
Chaque idée : mini-ADR, utilisateur cible, fréquence d'utilisation, dépendances, effort, critères mesurables, tests, possibilité de supprimer si faible valeur. Commencer par une tranche verticale testable (créer une comparaison, exécuter, suivre live, reprendre, exporter, retrouver modèle et preuve), puis élargir. Aucun chiffre/visuel mocké présenté comme réel. Nouvelles capacités d'IA non revendiquées sur la seule base du dashboard.
Proposer en revue collaborative une sélection de 10 fonctionnalités à plus forte valeur, une séquence de livraison et les idées à écarter/simplifier. Ce backlog n'autorise aucune mise en production ni interruption de calcul.

## I. Extension Strategy Lab
Le [plan Strategy Lab](STRATEGY_LAB_V2_PLAN.md) développe les idées de l'Arena et du Model Lab : inspecteur des transports/actions, quantités demandées vs confirmées, variantes configurables, conquête de composante terrestre, finition de voisins, micro-entraînement et scénarios. Il inclut 30 idées supplémentaires S01–S30 et cinq maquettes SVG concrètes. À prioriser avec les autres lots, sans multiplier les écrans avant validation du socle.
