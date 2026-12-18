# Refonte du coordinateur OpenFront SI : suivi

| | |
|---|---|
| Scope | Toute l'interface web du coordinateur : `distributed/coordinator/web/` (coque, 19 pages, tiroirs, palette, connexion). Le serveur Python, l'API, la base et les workers ne changent pas. |
| Mode | standard (autonome ; arrêt seulement avant une action irréversible ou un déploiement) |
| Branche du code | La production (Coolify, app `ofsi-coordinator`) est construite depuis `plan/worker-manager-v2`, commit `0999ff8` (v3.3, journal du 17/12 17:45). `main` ne contient pas le coordinateur. |
| Git de départ | branche de travail `claude/confident-cray-vgzrlt` replacée localement sur `origin/plan/worker-manager-v2` (`0999ff8`). Rien poussé. |
| Environnement | conteneur Linux, Python 3.13, Node 22, Playwright + Chromium. App lancée en local : `00-baseline/seed_server.py` (port 8791, données 100 % synthétiques issues des fixtures du dépôt). Aucun accès à la production utilisé. |
| Gate courant | G0, G1, G2 passés le 17/12 ; G3 passé le 18/12 (87/100, aucun bloquant) ; implémentation en cours |

## Modèles des sous-agents (demandé / réel)
| rôle | demandé par le skill | réel |
|---|---|---|
| ui-inventory | Haiku | haiku (agent general-purpose, rôle donné dans le brief) |
| ui-reference | Sonnet | sonnet (idem) |
| ui-auditor | Opus | opus (idem) |
| ui-ux-architect | Opus | opus (idem) |
| ui-layout-a, ui-layout-b | Opus | opus (idem) |
| ui-layout-c | Sonnet | sonnet (idem) |
| ui-critic | Opus | opus (idem) |
| 9 directions visuelles (hors skill, ajoutées à la demande d'Aubin) | non prévu | opus |
| ui-implementer (lots 0, 1, 2, 4, 5) | Sonnet | sonnet |
| ui-prototyper | Sonnet | opus (écart : le prototype prolonge la direction 5, construite par un agent Opus dont le contexte a été repris) |

Les 11 agents nommés du skill ne peuvent pas être enregistrés en cours de session : leurs rôles sont donnés à des agents génériques avec le modèle demandé. Écart : l'auditeur écrit lui-même `01-audit/AUDIT.md` (le rôle d'origine est en lecture seule).

## Preuves
- `00-baseline/shots/` : 19 pages × 3 tailles (390, 768, 1280) × sombre/clair, pleine page, plus le haut de page en sombre. `report.json` : 1 erreur JS de l'app, débordement horizontal de Studio à 768 px.
- `00-baseline/INVENTAIRE.md` : 19 routes, environ 100 actions, 8 clés de préférences, sélecteurs dont dépendent les tests.
- `01-audit/AUDIT.md` : 45 constats (aucun P0 strict), parcours T1 à T6 mesurés ; T1 à T4 réellement exécutés avec Playwright, T5 et T6 en partie déduits du code. `01-audit/REFERENCES.md` : seules Buildkite et WCAG 2.5.8 vérifiées en ligne, le reste étiqueté « non vérifié ».
- Tests existants sur l'interface de départ : 41 lancés, 39 passent, 2 ignorés. `test_ui_browser` (environ 60 assertions dans un vrai navigateur) passe : c'est le filet de non-régression.
- `00-baseline/states/` : tiroir de tâche, création de tâche, tiroir de machine, ajout d'ordinateur, palette, lecture seule, hors ligne.

## Limites connues
- Données de démonstration : 4 machines, 9 tâches. Pas de vrai worker connecté, donc pas de télémétrie qui bouge ni de console à distance réelle.
- Les états « installation du moteur », « mise à jour d'agent » et « campagnes » ne sont que partiellement peuplés.

## Décisions
- (G0) La cible est la branche réellement déployée, pas `main`.
- (G0) Audit limité à Chromium en émulation mobile : pas de vrai Safari ni d'iPhone. Zoom iOS, zones sûres et perte du jeton sont déduits du code.

- (G1) `02-architecture/ARCHITECTURE.md` : 5 sections par intention (Accueil, Tâches, Machines, Résultats, Plus), une seule source pour « À traiter », vocabulaire d'états unique, verbes « Classer » et « Reporter », budgets de taps T1 à T6. Anciennes routes redirigées.
- (G1) Défauts retenus pour les 3 questions ouvertes, à confirmer par Aubin : jeton via le trousseau seulement (pas de stockage durable), classement d'alerte local à l'appareil, partage du code d'ajout proposé.

- (G2) Trois structures distinctes rendues et capturées (`03-concepts/a|b|c/shots/`, 13 à 15 écrans chacune) : A accueil-verdict avec actions directes et feuilles ; B arbre machines → tâches en master-detail ; C fil unique à lignes dépliables. Anonymisées en X, Y, Z pour la critique (`04-critique/variantes/`, correspondance scellée). Manques communs relevés par les auteurs : feuille d'ajout d'ordinateur, états autres que « tout va bien », thème sombre.

- (G3, critique) `04-critique/CRITIQUE.md` : baseline 33, X 64, Y 74, Z 71 (scores indicatifs, tâches simulées sur captures). Retenu : Y = concept A, avec greffes de B et C. Décision et corrections dans `04-critique/SYNTHESE.md`.
- (17/12) Remarque d'Aubin : les candidats se ressemblent et ne sont pas des designs modernes variés. Exact pour le style : les concepts étaient des fils de fer gris, seule la structure variait. Ajout d'une étape hors skill : 4 directions visuelles haute fidélité sur la structure retenue (`05-prototype/directions/1..4`, brief commun `BRIEF.md`), choix laissé à Aubin avant le prototype complet.
- (17/12, second retour d'Aubin) « Tous pareils, design blanc moche, pas de boutons innovants pour faire premium ; proposer plein de styles ; structure correcte, à améliorer ; facilité d'accès pour créer appréciée. » Conséquences : `05-prototype/directions/BRIEF2.md` (couleur assumée, contrôles travaillés, « + » central pour créer, structure améliorable), 5 directions ajoutées (5 Noir carbone, 6 Pleine couleur, 7 Néo-brutaliste, 8 Interface de jeu, 9 Matière et profondeur), les 4 premières redirigées (la 1 quitte le blanc). La direction sobre de `05-prototype/DIRECTION.md` n'est plus la direction par défaut. Les interdits « look IA » d'Aubin sont assouplis seulement là où il demande ici plus d'audace (la 9 a droit au flou, limité à 3 surfaces).
- (17/12, choix d'Aubin) Les 9 directions sont rendues (`05-prototype/directions/1..9/shots/`). Aubin retient la 5 « Noir carbone » et la 9 « Matière et profondeur » et demande un mix : couleurs de la 5, design mêlé des deux, plus premium (ombres, translucide, détails), avec une auto-critique avant qu'il juge. Le mix est construit dans `05-prototype/directions/5/` (page unique adaptative et interactive). Les interdits flou, ombres et dégradés ton sur ton sont levés pour ce mix à sa demande.
- (17/12, critique à froid du mix) `04-critique/CRITIQUE-MIX.md` : 64/100, parcours réellement exécutés dans le prototype. 1 P0 (heure de fin rognée dans la fiche Entraînement sur iPhone), garde-fous manquants (Suspendre sans confirmation, Relancer ailleurs propose la machine en échec), contrôles morts, piège de focus. Corrections en cours dans `05-prototype/directions/5/`. G3 non atteint (seuil 85).
- (17/12, décisions d'Aubin) Bouton principal en citron ; fond presque noir avec lueur d'ambiance (pas de fond teinté) ; en thème clair, bloc « En cours » en version claire.
- Page d'essai privée créée pour Aubin (artefact claude.ai, maquette du mix, données de démonstration).
- (17/12) Prototype complet du mix dans `05-prototype/directions/5/` : 19 vues (5 sections, 8 sous-vues de Plus, 5 pages d'Atelier, connexion), 6 états, thèmes clair et sombre, iPhone et PC. Mesures de l'auteur : aucun débordement à 360, 390 et 430 px, cibles ≥ 44 px, contraste minimum 4,78:1 sur 2 500 textes, zéro erreur console sur le parcours scripté. Critique G3 indépendante en cours (`04-critique/CRITIQUE-G3.md`).
- (17/12, critique G3) `04-critique/CRITIQUE-G3.md` : 77/100 (seuil 85), 1 bloquant : la fiche machine du prototype n'offre ni installation ni réparation du moteur, et le menu machine de l'existant n'y a pas de place. T1 à T6 exécutés, tous dans leur budget. Cycle 2 de corrections lancé (dernier cycle autorisé). `05-prototype/CONTRAT.md` écrit : contrat fonctionnel, table « repris tel quel », contrat de tests, plan de migration en 7 lots.
- (18/12) Reprise après coupure : l'agent du prototype avait été arrêté par une limite d'usage avant d'écrire quoi que ce soit du cycle 2 ; fichiers intacts (version du 17/12 20:26, celle de la page d'essai). Cycle 2 relancé. Serveur de démonstration relancé. Inventaire des classes CSS existantes pour le portage : 109 classes utilisées, 218 styles en ligne (`06-implementation/classes-existantes.json`).
- (18/12) Consigne d'Aubin : « mets tout sur la branche que Coolify construit ». Arbre de travail avancé sur la tête de `plan/worker-manager-v2` (`dfb8d6ff`, agent 3.4 : ce commit ajoute `gamesLine` dans `shared.js` et `#gt` dans `machines.js`, à conserver dans la refonte). Revue de design commitée (`a74d55df`, 164 fichiers, 3 Mo de captures choisies dans `preuves/`, le reste des captures non versionné) et poussée sur `plan/worker-manager-v2`. Production vérifiée après la poussée : `/healthz` 200. Le code de l'interface sera poussé lot par lot, après tests et captures ; aucun déploiement Coolify n'est lancé par cette session sans demande d'Aubin.
- (18/12, G3 passé) `04-critique/CRITIQUE-G3-CYCLE2.md` : 87/100, aucun bloquant, T1 à T6 dans leur budget, 0 erreur, 0 débordement sur 19 vues × 2 thèmes × 4 largeurs, contraste minimum 4,76:1. Restes : 1 P1 (libellés de Plus tronqués, corrigé dans le prototype le 18/12 et vérifié à 360, 390 et 430 px), 6 P2 et 4 P3 à traiter pendant l'intégration (listés dans `CONTRAT.md`). Non vérifié : vrai iPhone, Safari, feuille de partage iOS. `CONTRAT.md` complété (propriété des fichiers par lot, préférences, critères d'acceptation).
- (18/12, lot 0 intégré) Fondation dans le vrai code : `app.css` remplacé, coque (dock, rail, recherche, sous-navigation, pages Plus / Atelier / Préférences), feuilles, vocabulaire, tuile machine, connexion. Vérifié par la session principale : captures indépendantes de l'app réelle regardées (`06-implementation/lot0/verif/`), 74 tests lancés, 2 ignorés, tous passent. Commit `7dc2d42e` poussé sur `plan/worker-manager-v2`. État intermédiaire : les pages gardent leur structure dans le nouveau style. Fragile : replis Safari écrits mais non vus ; deux barres d'onglets empilées dans Résultats ; formulaire de création très long ; badge du dock sans les versions à approuver.
- (18/12) Lots 1 (Accueil), 2 (Tâches), 4 (Résultats) et 5 (Plus) lancés en parallèle, chacun dans un worktree git isolé avec son propre serveur de démonstration (ports 8801, 8802, 8804, 8805). Lot 3 (Machines) après le lot 2.
- (18/12, lot 1 intégré) Accueil refait dans le vrai code, plus `todo.js` (source unique de « À traiter »). Branchement de la fondation fait par la session principale (`app.js` : badge du dock lu dans `todo.js` ; `live.js` : lecture du schéma v2 de `ofsi-ack`). Vérifié : captures de l'app réelle (`06-implementation/lot1/verif/`, verdict et bouton Relancer visibles sans défiler à 390 × 844, badge à 3), 74 tests, 2 ignorés, tous passent ; parcours de l'implémenteur 54/54 avec effets confirmés côté serveur. Commit `c77ca46d` poussé. Non fait : « Réparer le moteur » depuis la carte d'échec (dépend du lot 3). Incident : les worktrees isolés sont créés depuis `main` ; chaque implémenteur doit se replacer sur la fondation, les trois autres ont été prévenus.
- (18/12, lot 4 intégré) Résultats : cartes d'évaluation (taux, intervalle, barres par difficulté en français), carte de duel avec le nom des joueurs, « Créer une évaluation », filtre des modèles par type, tableaux en cartes sur iPhone, replay pilotable au doigt, HTML brut de Parties corrigé (U06), `compare.js` piloté par `?t=` (plus de double barre d'onglets). Vérifié par la session principale : captures de l'app réelle (`06-implementation/lot4/verif/`), 74 tests, 2 ignorés, tous passent. Limites : volet de détail PC non fait ; rapports Markdown et HTML non testables avec les données de démonstration (le serveur répond 400 faute de strates, comportement identique avant la refonte) ; glisser du replay au doigt réel non vérifié ; l'écart d'un duel s'affiche « Aléatoire moins Professeur » en négatif, à inverser dans les finitions.
- (18/12, lot 2 intégré) Tâches : liste en cartes sur iPhone et tableau sur PC, 8 regroupements, fiche à onglets avec bouton principal par état, bloc vedette pour une tâche active, formulaire de création en feuille (bouton Créer dans le pied, valeurs par défaut en grisé, « Créer en pause », mémoire `ofsi-form`), placement en choix unique avec « Première machine disponible », fiche d'expérience, Entraînements sans impasse. Vérifié par la session principale : captures et états de l'app réelle (`06-implementation/lot2/verif/`), 74 tests, 2 ignorés, tous passent ; parcours de l'implémenteur 36/36. Écarts assumés : placement par défaut « Première machine disponible » (avant : « meilleur ») ; sélection multiple de machines remplacée par un choix unique. Non vérifié : ligne « Bloque aussi » (aucune dépendance dans la démonstration).

## Blocages
Aucun.

## Prochaines actions
Audit, inventaire et références (en cours) → G0 → architecture (G1) → 3 concepts (G2) → critique et prototype (G3) → implémentation → QA (G4).
