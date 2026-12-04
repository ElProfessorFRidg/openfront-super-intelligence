# OpenFront SI — Strategy Studio, action inspector et entraînement ciblé

**Statut : spécification UX/technique et maquettes statiques, non implémentées.** Complément des plans Worker Manager, Dashboard scientifique et Research Center. Base d'inspection PR #1 : 1198ae6a1ace2ac2bc7f152321324748de852ede ; PR #2 : 3ac4aa05b380e21f388e6d6b6d91d14d8b7a305b. Les exemples ci-dessous n'établissent ni efficacité stratégique ni résultat réel. Le jeu reste le moteur officiel dans un environnement local/privé autorisé ; pas de déploiement ni d'entraînement lancé par ce document.

## 1. Maquettes SVG et contrat visuel

Les SVG 1280 × 800 sont des fichiers autonomes, modifiables et utilisables comme référence directe par les IA d'implémentation. Ce ne sont pas des screenshots réels ni des applications. Les cartes et chiffres sont fictifs. Liens relatifs :

| Écran | Maquette | Objectif |
|---|---|---|
| Inspecteur live | [01-action-inspector.svg](mockups/strategy-lab/01-action-inspector.svg) | Carte, flux d'actions, quantité/ratio, cible et statut de preuve |
| Strategy Studio | [02-strategy-studio.svg](mockups/strategy-lab/02-strategy-studio.svg) | Modifier une variante du parent, contrôler coût et protocole |
| Comparateur | [03-experiment-comparison.svg](mockups/strategy-lab/03-experiment-comparison.svg) | Criblage A/B, qualité/coût, détail par configuration |
| Entraînement ciblé | [04-targeted-training.svg](mockups/strategy-lab/04-targeted-training.svg) | Curriculum, budget réduit, entraînement et contrôle d'oubli |
| Microscope | [05-decision-branches.svg](mockups/strategy-lab/05-decision-branches.svg) | Alternatives issues d'un snapshot commun et rollouts comparables |

### Design system commun

- Fond sombre #0b1220, navigation #101a2b, panneaux #142033, bord #2c3c53, texte #e9f1fb, secondaire #9aafc9 ; accents bleu #69a7ff (sélection), vert #47d6aa (succès confirmé), ambre #ffcc75 (incertitude), rouge #ff838c (rejet/erreur), violet #ba9bff (alternative). Prévoir thème clair et contrastes WCAG AA vérifiés, pas seulement couleur pour les statuts. Police Inter/Segoe UI/Arial, tailles 12–26 px, marge 18–24 px, panneaux 12 px de rayon, grille responsive.
- Desktop : navigation latérale, carte principale + inspecteur, timeline/journal dessous. Mobile : navigation compacte, carte plein écran, inspecteur en tiroir, tableaux défilables, actions principales accessibles. Responsive réel à tester 360/768/1280/1920 px, clavier et focus visible. Les maquettes desktop ne définissent pas un layout fixe en production.
- Chaque écran a état loading, empty, stale/disconnected, partial, permission denied, error/retry et success. Badge « données fictives » uniquement dans la démo ; prod affiche fraîcheur, source, tick, versions. Les boutons ne font rien dans les SVG ; implémenter les handlers, confirmation et API selon specs.
- SVG pour graphiques, overlays et export ; Canvas/WebGL pour grandes cartes/énormes volumes si nécessaire, sans DOM par tuile. SVG export autonome avec légende, unités, date, hash du modèle/protocole, n et IC ; données brutes JSON/CSV. Palette couleurs joueurs persistante et distincte de celle des statuts, motifs/labels accessibles. Pas de flèches simulées comme trajectoires confirmées.

## 2. Faits de départ et limites à résoudre

- PR #1 : space.py déclare M_SUB=3 et interdit les doublons de type dans le modèle autorégressif, cinq fractions neuronales [5,15,30,50,80] %. TeacherV5 introduit des fractions dynamiques et des ablations neutral_mode/player_mode/boat_mode ; vérifier le décodeur effectif et la compatibilité des versions avant de modifier. Plusieurs fronts ne signifie pas automatiquement plusieurs ATTACK_PLAYER dans un même slot.
- env2.py décode les actions à partir d'un état/candidats communs puis transmet les intents au moteur. Une fraction demandée n'est pas forcément le débit effectif si plusieurs ordres se disputent les mêmes troupes. Le cache des candidats et la génération nuke à partir de la bombe atomique restent à auditer.
- adapter/state2.mts expose notamment troupes, maxTroops, or, unités, attaques entrantes/sortantes avec identifiants, joueurs et diplomatie ; adapter/viewer.mts possède des données d'unités (id/type/owner/tile/level/troops/health/targetTile/flags), stats joueurs et attaques. Réutiliser ces formats versionnés ; ne pas inventer de nouvelles sources lorsqu'une donnée existe déjà.
- Les intentions/décisions, motifs heuristiques, distribution de politique neuronale et acceptation causale ne sont pas automatiquement visibles dans ces snapshots. Instrumentation additive et tests requis. Un delta d'or ou de troupes ne prouve pas l'acceptation d'un ordre précis. Les événements moteur sont préférables ; si confirmation impossible, état inconnu. Pas de prétendue lecture des pensées d'un réseau.
- La PR #2 offre déjà une console de tâches et le stockage métriques/artefacts. Réutiliser et étendre les API existantes ; les changements de modèle/teacher et les nouveaux runners nécessitent versions compatibles et allowlist. Aucun bouton de shell arbitraire.

## 3. Inspecteur live — comportement exact (maquette 01)

### 3.1 Carte et sélection
Sélectionner un run, une partie/seed, puis le joueur ou modèle suivi. Par défaut, montrer notre IA, sa couleur persistante et les adversaires distincts. Survol pays : ID stable, nom si disponible, type (bot/nation/agent), territoire, troupes/capacité, or et relation, données réelles disponibles. Cliquer sur bateau/unité/attaque : ouvrir fiche, conserver sélection si déplacement ; signaler destruction/arrivée. Vue couches activables : attaques terrestres, transports, navires militaires, missiles, SAM et bâtiments, fronts, diplomatie, économie, frontières, cibles. Ne pas confondre transport et navire militaire. Tracé en pointillés pour ordre demandé, tracé observé si données de trajectoire ; direction et portée non inventées. Filtrer par joueur et type.
Timeline tick/décision/temps de jeu, pause du visionnage (pas du calcul), vitesse, scrub sur replay existant, bouton revenir au live, marqueurs événements ; visualisation des données retardées. Les actions peuvent survenir entre deux snapshots, conserver événements ordonnés. Demander replay seulement à la demande ; aperçu faible débit par défaut.

### 3.2 Inspecteur des actions
Pour chaque ordre de jeu : identifiant unique decision_id + ordinal + attempt, tick, agent/model hash, type/param, source, destination/cible IDs, état avant et version des masques. Afficher :
- Attaque neutre/ennemie : troupes disponibles avant, ratio demandé et base du ratio, nombre demandé, quantité effectivement débitée/engagée si confirmée, réserve projetée et observée (distinctes), ID attaque, cible, annulation/retraite, durée et effet observé. Plusieurs ordres au même tick : total demandé, total confirmé, risque de dépassement, pas d'addition de fractions si bases différentes.
- Bateau de transport : ID/ordre, origine ou port si connu, destination tuile/continent/composante terrestre, propriétaire cible, troupes demandées/embarquées/arrivées si mesurées, capacité/slots, position/vitesse/ETA si moteur les fournit ou estimation étiquetée, statut en route/débarqué/détruit/annulé/inconnu. Ne pas déduire une annulation de la seule disparition.
- Navire militaire : ID, propriétaire, position, ordre de mouvement, cible, niveau/santé/état si disponibles ; pas de troupes embarquées supposées.
- Missile dans le jeu : type, silo/source si accessible, cible, coût demandé/débité si confirmé, statut lancé/intercepté/impact/inconnu ; couverture SAM si état moteur disponible, effets observés et attribution distincte. Distinguer bombe A/H/MIRV et contraintes propres. Construire/upgrade/SAM/port/usine : tuile, niveau avant/après, coût, ID bâtiment, motif et statut.
- Diplomatie, dons, embargo : cible, ressources demandées/transférées si confirmé, état de relation avant/après, événements et résultat. STOP/spawn/cancel et toutes actions du registre versionné accessibles ; une action non utilisée n'est pas automatiquement non maîtrisée.
- Motif : code de règle + seuils si professeur instrumenté ; pour réseau, logits/probabilités top-k après masques et infos disponibles au modèle, score critic si pertinent, jamais inventer d'explication causale. Indiquer si action était interdite, non candidate, hors banque, budget insuffisant, ou autre raison réellement observée.

### 3.3 États d'exécution et causalité
Pipeline proposed → selected → decoded → transmitted → accepted/rejected/unknown → effect_observed/unknown. Un état peut manquer ; ne pas transformer inconnu en rejet ou réussite. Distinguer exécution du moteur et efficacité tactique/stratégique. Corréler intent_id avec événement moteur, attackID/unitID si possible sans modifier les règles ; instrumenter adapter officiel et conserver une table de correspondance. Événements tardifs, annulations, collisions et plusieurs ordres doivent conserver identités et causalité. Afficher « demande 18 000 » si seul intent connu ; « embarqué 17 950 confirmé » uniquement avec preuve. Si moteur ne fournit pas accusé fiable, signaler inférence avec niveau de preuve et alternative plausible. Actions de contrôle du viewer ne changent pas la partie.

## 4. Strategy Studio — variantes simples et puissantes (maquette 02)

Le parent reste immuable. À partir d'une version de professeur ou recette, créer une variante nommée, sélectionner modules disponibles via schéma typé et versionné, afficher diff exact avec parent et aperçu du plan. Les paramètres nouveaux ne sont activables qu'après implémentation et validation ; griser ceux non supportés par ce modèle/worker. Ne pas prétendre modifier la compétence d'un réseau par interrupteur : distinguer règles du professeur, contraintes de politique à l'inférence (nouvelle variante évaluée séparément), récompenses et entraînement nécessaire. Presets partageables, reset, undo de brouillon, sauvegarde, export JSON, historique.

| Famille | Changements testables / paramètres | Vérification |
|---|---|---|
| Finition de petits voisins | Priorité d'un adversaire faible proche, seuil relatif de troupes/territoire, coût estimé, gains frontaliers, immunité/alliance, réserve et risque ; choix différer/finir/ignorer selon score | Conquête dans moteur, coût réel, temps, pertes, risque de contre-attaque, pas de simple « petit pays = attaquer » |
| Conquête de continent | Identifier composantes terrestres avec landComp/carte ; objectif de sécuriser la masse accessible, réduire frontières et accès ennemis, utiliser ports si nécessaire ; choix de région et estimation de coût | Part de composante contrôlée, temps, exposition, survie, progression globale ; définir régions/continents versionnés (landmass n'est pas toujours un continent géographique) |
| Attaques opportunistes | Exploiter un voisin engagé, attaqué par un autre, affaibli ou isolé si observable ; éviter risque d'épuisement et alliances coûteuses | Comparaisons appariées, réserves, efficacité et conséquences différées |
| Expansion neutre | Ratios fixed/dyn, seuils et cap d'envoi, cadence, arrêt temporaire, recherche de frontière et choix de spawn | Vitesse, réserves, territoire et survie |
| Gestion des troupes | Ratios fixes/discrets/continus si compatibles, réserve minimale, menace, régénération, budget global par décision, annulation d'attaque | Vérifier les règles officielles, ratios demandés/confirmés et somme des ordres |
| Multi-fronts | Budget total, nombre max de cibles, partage de troupes et urgence défensive ; étudier évolution M_SUB et répétition ATTACK_PLAYER seulement si moteur/modèle/protocole validés | Tests de légalité et conflits, coût et couverture ; checkpoints existants compatibles ou version nouvelle |
| Invasion maritime | Destination, port/source, transport, taille de composante, force cible, ratio, délais, annulation/échec ; comparer continent déjà accessible vs autre continent | Arrivée/occupation confirmées, coût/temps, survie et stratégie globale |
| Flotte militaire | Nombre, déplacements et protection du commerce/transport selon règles du moteur ; objectifs contextuels | Effets observés, coût d'opportunité, pas d'ordre aléatoire forcé |
| Défense | Réserve, positionnement bâtiments/SAM, menaces à plusieurs fronts, retraite, seuils dynamiques | Scénarios de défense et parties normales, éliminations |
| Diplomatie | Demande/acceptation/renouvellement/rupture, dons, coordination, embargos ; cooldown et score d'intérêt | Trafic utile, alliance effective, conséquences ; pas de spam ni trahison automatique aveugle |
| Économie | Arbitrage villes/ports/usines/upgrade/défense, or de réserve, retour observé sur investissement | Revenu/temps, coût, territoire et survie |
| Missiles du jeu | Choix type/cible/usage selon coût, protection et intérêt ; candidats propres à chaque type | Légalité, effet observé, budget, éviter répétition sans effet |
| Fin de partie | Identifier condition de victoire moteur, sécuriser avance, éviter risque excessif, finir ennemis utiles | Victoires réelles, timeout distinct, pas d'exploitation du benchmark |
| Adaptation | État tactique courant, changement de mode offensif/défensif/économique/naval, hysteresis et transitions | Comparaison à modes fixes et ablations, coûts de transition |

### Flux utilisateur
1. Parent exact (checkpoint/teacher+params+commit).
2. Choisir preset ou une règle, éditer valeurs validées avec unités et limites. Afficher config complète, diff, version et champs non modifiables.
3. Choisir test rapide (scénarios) ou parties normales appariées, cartes/bots/difficultés/seeds/horizon, nombre de répétitions, budget, workers.
4. Aperçu nombre de tâches et ETA avec incertitude, validations et avertissements (ex. variante change deux facteurs, risque de confondre les effets).
5. Sauver brouillon ou soumettre tâche autorisée. Après résultat : comparer, modifier variante ou étendre avec nouvelles seeds. Ne pas écraser le parent, enregistrer config hash.
6. Si amélioration crédible : validation indépendante, puis éventuel entraînement d'un modèle à partir des démonstrations. Pas de promotion automatique sur petit échantillon.

## 5. Micro-entraînement et scénarios ciblés (maquette 04)

Permettre de tester rapidement avec moins de décisions, moins de parties, cartes réduites ou bots moins nombreux ; ne pas utiliser les petits tests pour prétendre à une supériorité sur World. Permettre aussi des départs avec moins de troupes/or/territoire et des positions défavorables, uniquement dans les scénarios explicitement artificiels ou snapshots reproductibles. Ne pas confondre budget de calcul réduit et handicap d'état initial. Choisir par exemple 5k, 20k, 50k ou budget personnalisé, avec estimation basée sur débit réel. Les budgets sont exemples, pas seuils validés.

- Catalogue de situations : finir petit voisin, défendre encerclement, réserver forces, conquérir continent, traverser mer, établir tête de pont, gérer deux/trois fronts, se remettre d'une attaque, économie faible, alliance à risque, fin de partie, construction/naval/diplomatie. Chaque scénario a initialisation versionnée, seed, conditions exactes, métriques, limites, statut naturel/artificiel, split dev/confirmation. Éviter les scripts qui injectent des résultats gagnants. Les scénarios naturels issus de replays/snapshots officiels sont préférables quand reproductibles.
- Méthodes : BC avec démos de qualité, DAgger, PPO, exploration et autres méthodes compatibles ; choisir parent, freeze partiel éventuel si validé, dataset, mélange général/ciblé, récompense et paramètres versionnés. Ne jamais modifier reward/architecture en silence.
- Presets curriculum : faciles → difficiles, petites → grandes cartes, situation fréquente → rare, entraînement ciblé puis réintégration de parties générales. Seuils et règles de progression documentés, pas de choix sur holdout final.
- Tests avec « moins » : bas budget, moins de bots, modèle plus petit, actions sous-ensemble à titre d'ablation, départ avec moins de ressources ; chaque expérience est un facteur distinct. Restreindre les actions n'est pas équivalent à renforcer la compétence. Comparer à configuration complète à budget équivalent.
- Fine-tune depuis parent : checkpoint et optimizer/RNG/curriculum si reprise exacte, sinon warm-start étiqueté ; sauvegarde autonome, rollback de candidat, historique. Mesurer compétence ciblée ET qualité générale sur scénarios non utilisés pour tuning. Détecter oubli catastrophique ; conserver parent et modèles alternatifs.
- Permettre « entraîner uniquement cette compétence » dans l'UI sous forme de distribution de scénarios ou dataset, pas de garantie que les autres poids restent inchangés. Pour politique modulaire expérimentale, évaluer explicitement les interactions.
- Budget progressif : smoke test court pour exécution, screening exploratoire, budget plus grand pour signal crédible, confirmation indépendante. Montrer courbes et coût ; ne pas arrêter sur une perte de validation non comparable.

## 6. Comparateur d'expériences (maquette 03)

A/B ou factoriel : exemple référence, finition voisins seule, continent seul, les deux. Montrer table diff, hypothèse, protocole, seeds, cartes, difficulté, horizon, budgets et parent. Les mêmes configurations ne sont pas toujours les mêmes trajectoires (actions divergent). Résultats par paire et par strate, n, IC, écarts absolus, tests appariés si pertinents, métriques qualité/coût ; afficher inconclusif si n faible. Ne pas conclure sur simple 8/18 vs 6/18 sans incertitude. Si on étend, nouvelles seeds non utilisées et agrégation dédupliquée, protocole séquentiel valide ou étiquette exploratoire. Les chiffres du SVG sont fictifs, les cellules totalisent 18 parties par variante. Ajouter filtres, export SVG/CSV, accès replay d'une paire, différence exacte de config.
Graphiques spécifiques : distribution ratios par action/cible/menace ; courbe stock de troupes vs engagements ; heatmap fronts/cibles ; bilan logistique transports envoyés/arrivés/annulés avec inconnues ; efficacité d'expansion et conquête de composante ; dépenses et temps par mécanique ; rang, territoire et survie ; qualité par heure. Distinguer quantités demandées et confirmées, évènements non attribuables, taux calculés sur dénominateur explicite, et erreurs de couverture.

## 7. Microscope contrefactuel (maquette 05)

Choisir un snapshot moteur valide, état RNG, version et agent. Lancer les décisions A/B/C sur exactement le même état, afficher top-k si accessible, masques, ratio/quantité demandée, coûts, et ensuite rollouts sur workers. Documenter horizon, seeds et politique de suite (commune si test isolant première action, ou chaque agent si comparaison de politique entière). Éviter de comparer deux états différents ou de présenter une trajectoire comme vérité unique. Répéter selon variance. Instrumenter effets, survie, ressources, coût et durée, y compris inconnues. Afficher les résultats sur graphique et carte ; si snapshot invalide, refuser proprement, ne jamais reconstruire un état fictif en prétendant reproduire. Les branches ne modifient pas le run source.
Les snapshots doivent inclure ce qui est nécessaire à la reproductibilité (moteur, map, tick, état, RNG et agents), vérifier compatibilité/empreintes et coût. Si le moteur ne permet pas une restauration exacte, désactiver l'option correspondante ou marquer simulation approximative, jamais « appariée exacte ». Le planificateur existant a déjà des limitations de snapshot : auditer avant généralisation.

## 8. Idées supplémentaires détaillées à étudier

| ID | Fonction | Rendu / interaction | Implémentation et critères |
|---|---|---|---|
| S01 | Carte des fronts | Frontières surlignées, sélection d'un front, troupes engagées, danger estimé | Agrégats depuis état + attaques, estimation explicitée, pas de faux trajet |
| S02 | Tableau logistique | Lignes transport/navire, origine, cible, troupes et statut ; cliquer centre carte | IDs persistants, événements et dernier tick, arrivée/annulation distinctes |
| S03 | Ordres sortants empilés | Barres par action et réserve, total du tick, alerte dépassement | Même base de ratio ou bases explicites, revalidation séquentielle |
| S04 | Carte des opportunités | Surcouche candidats légaux, score du professeur et cible choisie | Scores versionnés, candidates réellement fournis au modèle vs état total |
| S05 | Analyse de pays faible | Comparer coût attendu et risque, afficher candidat ignoré ou priorisé | Heuristique testée, seuils modifiables, validation sur scénarios et parties |
| S06 | Objectifs territoriaux | Cliquer région, afficher % contrôlé et fronts restants ; créer brouillon scénario | Masques région versionnés, landmass vs continent, coût de calcul borné |
| S07 | Inspecteur de spawn | Carte des points de spawn candidats et raisons/score | Masques et candidats réels, lien avec résultats par seed ; pas de carte inventée |
| S08 | Chronologie de défense | Courbes menaces, réserves, constructions, retraites, élimination | Événements et état, lien replay, pas de causalité supposée |
| S09 | Détail économique | Revenu commerce/train/piraterie si disponible, dépenses confirmées par type | Instruments moteur, comptabilité partielle visible, pas de déduction trompeuse |
| S10 | Diplomatie en graphe | Nœuds joueurs, relations/alliances/embargos et historique | IDs, événements versionnés, mise à jour par delta, filtres pour centaines de joueurs |
| S11 | Ratios personnalisables | Curseur/valeur fixe, choix dynamique, preview réserves, diff parent | Paramètres compatibles, tests bornes, pas de changement de checkpoint caché |
| S12 | Modes tactiques | Frise offensive/défensive/navale/économie, raisons si tracées | Événements explicites de la règle ; réseau sans état de mode = inconnu |
| S13 | Carte des erreurs de légalité | Type, raison rejet, candidat périmé, version et fréquence | Compteurs proposés/transmis/rejetés/inconnus, test réel moteur |
| S14 | Analyse de l'absence d'action | Pourquoi aucune attaque/boat/build n'est proposée, masques et slots | Règles explicites ou scores ; pas de rationalisation de la pensée réseau |
| S15 | Historique d'une unité | Timeline lancement, déplacement, impact/arrivée/destruction | ID moteur et tick, événements manquants marqués |
| S16 | Comparateur d'allocations | A/B pour ratios, cibles et multi-fronts, barres de troupes | Protocole snapshot contrôlé ou parties appariées, budget explicite |
| S17 | Presets d'agressivité | Conservateur/équilibré/opportuniste, sliders de facteurs visibles | Config prof versionnée, évaluer plutôt que promettre le niveau |
| S18 | Défis générés à partir des défaites | Sélectionner replay, convertir état validé en scénario de dev | Pas de fuite holdout ; snapshots exacts et consentement données |
| S19 | Laboratoire de récompenses | Éditer facteurs allowlistés, preview décomposition, comparaison | Reward versionnée, vérifier exploit/reward hacking et qualité finale |
| S20 | Tests de généralisation rapides | Cases map nouvelle / bots plus nombreux / moins de ressources | Strates et seed, n faible étiqueté, résultat non comparable séparé |
| S21 | Tests de taille de modèle | Choisir petite/moyenne/grande architecture, coût et débit | Archi/hash différents, budget comparable, aucune promesse de vitesse |
| S22 | Replay d'entraînement échantillonné | Choisir épisode précis d'un PPO actif, sans bloquer collecte | Opt-in, quota, snapshots asynchrones, mesure overhead |
| S23 | Mode lecture pas à pas | Pause viewer, tick suivant/précédent, inspecter état avant/après | Replay uniquement ; pas de manipulation du run live sans contrôle autorisé |
| S24 | Détecteur de boucles | Ordres similaires répétés, cible identique, annulation répétée | Fenêtre/condition affichée, alertes dédupliquées, ne pas qualifier tout spam d'erreur |
| S25 | Rapport de compétence | Export SVG+Markdown des actions, coût, couverture et résultats | Données réelles, provenance, inconnus, IC, lien aux expériences |
| S26 | Bibliothèque de variantes | Favoris, clonage, tags, diff, comparer toutes variantes d'un parent | Manifestes immuables, filtre version/protocole, pas d'écrasement |
| S27 | Assistant facteur unique | Sélectionner un paramètre et valeurs, générer grille/ablations | Preview coût, graines, dépendances, limites et budget |
| S28 | Vue des gains et pertes | Gains ciblés vs généraux, coût, oubli et métriques divergentes | Ne pas réduire à score arbitraire ; critères préspécifiés |
| S29 | Jeu de scénarios reproductibles | Packs de situations, version, difficultés et critères | Hash état/seed, source naturelle/artificielle, split indépendant |
| S30 | Plan de validation automatique | Après smoke, proposer confirmation si signal utile et budget | Condition bornée, pas de promotion sans preuve ; approbation explicite |

## 9. Contrats de données et transport (propositions, non API existante)

Événement versionné minimal (JSON, champs optionnels si non observables) : schema_version, event_id, run_id, attempt_id, game_id, agent_id, model_sha, engine_sha, tick, decision_id, ordinal, event_type, action_type, intent_id, target_id, source_id, unit_id, ratio_requested, ratio_basis, troops_before, troops_requested, troops_confirmed, reserve_projected, reserve_observed, status, evidence_kind (engine_event / observed_delta / requested_only / unknown), reason_code, event_time, seq. Le payload exact peut être référencé par hash ou expurgé ; ne pas transmettre secrets ou données inutiles. Coût/or et autres types avec sous-schémas typés. Identifiants stables, déduplication sur événement/attempt, version de protocole et gestion événements tardifs.
Les événements critiques et résumés sont persistés ; les images et états complets ne saturent pas le WSS de contrôle. Snapshot initial + deltas séquencés, reconnect avec curseur, resnapshot si trou, quotas, débit adaptatif, priorité commandes/résultats, replay récupéré via HTTP et cache. Fréquence viewer réglable et mesurée ; chaque événement affiché avec tick, freshness et échantillonnage. Désactiver trace détaillée par défaut pour runs massifs ou échantillonner une partie sélectionnée ; benchmark avec/sans trace et fixer overhead acceptable après baseline.
Manifest variante : parent_sha, teacher/model/recipe, engine/code/obs/action-space version, mods et params, diff, schema, dataset, seed policy, scenario_pack, constraints, reward, budget, validation. Validation client ET serveur ET worker, pas de configuration arbitraire non supportée. Artéfacts : replay, action_trace, snapshot, comparison, scenario_manifest et training_manifest versionnés avec SHA et rétention. API proposée pour catalog/scenarios/variants/compare/replays/actions ; intégrer REST actuel et WSS sans casser les workers v1.4. Autorisations, caps locaux, idempotency key, leases et provenance obligatoires.

## 10. Implémentation progressive et tests

| Lot | Livrable | Gate |
|---|---|---|
| S0 | Inventaire observabilité moteur et contraintes action space | Table des actions/champs réellement observables, preuve et inconnues, tests instrumentation sans changer règles |
| S1 | Inspecteur lecture seule sur replay existant + SVG export | Afficher unités/attaques et quantités réellement disponibles, tests snapshot/timeline et rendu mobile |
| S2 | Intent trace et journal corrélé | Tests bateau/attaque/build/dons/annulation, plusieurs ordres, événements tardifs, refus sans preuve, overhead mesuré |
| S3 | Strategy Studio et variantes teacher | Schema/allowlist, diff et config immuable, criblage A/B et reprise, petits scénarios validés |
| S4 | Micro-entraînement/curriculum | Checkpoint parent préservé, budget, provenance, contrôle oubli et scénarios artificiels séparés |
| S5 | Comparateur avancé et branches | Statistiques reproductibles, SVG, snapshot exact ou refus, choix de politiques de suite et tests appariés |
| S6 | Temps réel et intégration Arena | WSS/fallback, charge, quotas, replay à la demande et mesure du coût sans ralentir la collecte |

S0/S1 peuvent démarrer en lecture seule après accord ; ne pas bloquer corrections P0 worker (baux, résultats, checkpoints, sécurité). Les autres lots dépendent du protocole et de la provenance ; implémentation sur branche dédiée après arbitrage. Tests unitaires decode ratios et collisions, intégration moteur officiel, scénarios avec quantité connue, vérification traces contre événements, reproductibilité, données manquantes, déconnexion/reconnexion et redémarrage, tests UI Playwright et régression SVG/exports ; tests de charge grandes cartes et centaines de joueurs, benchmark performance avec/sans instrumentation. Tests scientifiques appariés sur seeds, pré-enregistrement métriques, IC et validation indépendante. Aucun résultat de performance n'a été obtenu par ce document.

## 11. Instructions pour la revue des IA

Lire ce fichier et les cinq SVG, auditer le code des PR #1/#2 et leurs évolutions, proposer corrections et simplifications dans WORKER_MANAGER_V2_REVIEW.md. Vérifier particulièrement les ordres d'attaque et transport, la base de ratio, les conflits de ressources, les vrais événements moteur, la restauration exacte, les limites d'action-space, la distinction entre handicap et budget, les coûts du viewer, les paramètres réellement exécutables, la validité scientifique des ablations et la stratégie « terminer un petit voisin/conquérir un continent ». Ne pas supposer que ces règles sont meilleures : elles sont des hypothèses à tester. Présenter constat, hypothèse, méthode, effort, test et résultat effectif séparément. Préserver toutes contributions existantes. Aucun déploiement ou lancement de tâche demandé ici.
