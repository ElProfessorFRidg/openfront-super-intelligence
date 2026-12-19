# Refonte de l'interface du coordinateur : rapport

17 au 19 décembre 2026 · branche `plan/worker-manager-v2` (celle que Coolify construit) · dossier `design/reviews/2026-12-17-coordinateur/`.

## Résumé

L'interface web du coordinateur a été refaite de bout en bout : structure, navigation, style, textes. Jusqu'au 18/12, seuls le dossier `distributed/coordinator/web/` et deux fichiers de test avaient changé. Le 19/12, à la demande d'Aubin (« fais tout »), le serveur a été touché sur deux points sans changer sa logique : l'icône et les couleurs de l'app installée, et les textes qu'il envoie à l'interface (accents, accords, durées). L'API, la base et les workers n'ont pas changé.

- **Avant** : 19 pages à plat rangées par module technique, 13 introuvables sur iPhone, un même problème affiché à 7 endroits, des pages cassées à l'écran, 95 % des contrôles trop petits pour le doigt.
- **Après** : 5 sections par intention (Accueil, Tâches, Machines, Résultats, Plus), un accueil qui dit d'abord combien d'éléments demandent une décision et permet d'agir dessus, un bouton « + » central pour créer, le design « Noir carbone » choisi par Aubin (noir, citron, lueur d'ambiance, thème clair assorti).
- **Mesure indépendante** sur l'application réelle, par deux agents qui n'ont ni conçu ni codé : 83/100 à la première passe, 86/100 à la seconde (interface d'origine : 33 ; maquette validée : 87). Aucun défaut critique à aucune des deux.
- **Ce qui n'a pas été testé** : un vrai iPhone, Safari, l'app installée sur l'écran d'accueil, de vraies machines. Tout a été vérifié dans Chromium, en émulation de téléphone, avec des données de démonstration.
- **Déployé le 19/12 à 12:17 UTC**, à la demande explicite d'Aubin, sur le commit `e49f9a2b`. Coolify indique l'application en marche et en bonne santé ; la production sert bien les nouveaux fichiers. L'interface connectée en production n'a pas été vérifiée par cette session (pas de jeton de production).

## Avant et après

Captures dans `preuves/` (données de démonstration, mêmes tailles d'écran).

| Écran | Avant | Après |
|---|---|---|
| Accueil iPhone | `preuves/avant-accueil-iphone.png` | `preuves/app-accueil-iphone-sombre.png`, `app-accueil-iphone-clair.png`, chargement : `app-chargement-a-froid.png` |
| Accueil PC | `preuves/avant-accueil-pc.png` | `preuves/app-accueil-pc-sombre.png` |
| Tâches iPhone | `preuves/avant-taches-iphone.png` | `preuves/app-taches-iphone-sombre.png`, `app-fiche-tache-iphone-sombre.png` |
| Machines | `00-baseline/shots/` | `preuves/app-machines-iphone-sombre.png`, `app-fiche-machine-iphone-sombre.png` |
| Résultats | `00-baseline/shots/` | `preuves/app-resultats-iphone-sombre.png`, `app-resultats-pc-sombre.png` |
| Versions, Journaux | `00-baseline/shots/` | `preuves/app-versions-iphone-sombre.png`, `app-journaux-iphone-sombre.png` |

Étapes intermédiaires : fils de fer des 3 structures (`preuves/concepts-fil-de-fer.png`), maquette validée (`preuves/maquette-*.png`, page d'essai privée sur claude.ai).

## Gains mesurés

Comptes d'actions sur iPhone (390 × 844, tactile). « Avant » : audit du 17/12 sur l'interface d'origine. « Après » : contrôle indépendant de l'application réelle (passe 1), rejoué par script. Un tap compte une confirmation.

| Tâche | Avant | Budget visé | Après (mesuré) |
|---|---|---|---|
| T1 Voir si tout tourne | 0 tap mais 2,4 écrans à défiler | 0 tap, 0 défilement | 0 tap, 0 défilement |
| T2 Lire la cause d'un échec | 3 taps, message tronqué | 1 tap | 0 tap (la cause est sur la carte) |
| T2 Relancer une tâche échouée | environ 7 taps, puis 2 à 3 pour acquitter ailleurs | 2 taps | 1 tap, l'élément disparaît seul |
| T2 Relancer sur une autre machine | environ 7 taps | 4 taps | 3 taps |
| T3 Voir l'entraînement en cours | 5 taps, 3 écrans, une impasse | 1 tap | 1 tap ; depuis la correction du 18/12, une ligne sous le verdict le donne sans défiler même avec 3 éléments à traiter |
| T3 Résultat d'une évaluation | 5 taps, page absente de la barre | 2 taps | 1 tap |
| T4 Pause d'une machine libre | 4 taps et un défilement | 2 taps | 1 tap, avec « Annuler » |
| T4 Pause d'une machine occupée | 4 taps | 3 taps | 2 taps, la confirmation nomme la tâche |
| T5 Ajouter un ordinateur | 4 taps et une saisie | 3 taps, 0 saisie | 3 taps, 0 saisie |
| T6 Approuver une version | 3 taps, sans confirmation | 3 taps avec confirmation | 2 taps, confirmation présente |

Autres mesures sur l'application réelle (passe 1, 33 routes × 4 largeurs × 2 thèmes) :

| Mesure | Avant (audit) | Après |
|---|---|---|
| Pages plus larges que l'iPhone | 3 (Studio 727 px, Diagnostics 567, Calcul 418) | 0 |
| Pages introuvables sur iPhone | 13 sur 19 | 0 (5 entrées, recherche visible, tout le reste dans Plus) |
| HTML brut affiché comme du texte | 2 pages | 0 |
| Actions sans confirmation sur les versions | approuver, révoquer | 0 |
| Contraste minimum du texte | non conforme en clair | sombre 4,96:1, clair 4,48:1 (un glyphe décoratif), texte réel ≥ 4,5:1 |
| Erreurs de console, requêtes en échec | non mesuré | 0 |
| Identifiants bruts à l'écran | environ 80 | 0 |
| « (s) », « n/d », tirets cadratins dans le texte rendu | présents partout | 0 |
| Champs sous 16 px (zoom iOS à la saisie) | tous | 0 sur téléphone |
| Constats de l'audit (45) | | passe 1 : 31 réglés, 9 partiels, 5 non revérifiés ; passe 2 : sur ces 5, 1 réglé (U07) et 2 toujours là (U34 tailles de texte, U36 contour des champs) |

Estimé, non mesuré : le confort réel au doigt, la lisibilité en plein jour, la vitesse perçue sur un vrai iPhone.

## Choix et alternatives rejetées

| Décision | Retenu | Rejeté, et pourquoi |
|---|---|---|
| Structure | A : accueil-verdict avec actions directes et feuilles (74/100 à la critique à l'aveugle), avec des greffes de B et C | B : arbre machines → tâches en deux volets (71), trop lourd sur iPhone. C : fil unique à lignes dépliables (64), actions trop cachées |
| Navigation | 5 sections par intention, anciennes adresses redirigées | Garder les 19 pages et seulement les restyler : ne règle ni l'éparpillement ni l'iPhone |
| Style | Mélange des directions 5 « Noir carbone » et 9 « Matière et profondeur », choisi par Aubin parmi 9 | Direction sobre d'origine (`05-prototype/DIRECTION.md`) et les 3 premiers fils de fer : jugés « blancs, tous pareils, pas premium » par Aubin |
| Bouton principal, fond, thème clair | Citron ; fond presque noir avec lueur ; bloc « En cours » en version claire | Bouton blanc, fond entièrement teinté, bloc sombre en thème clair (décisions d'Aubin du 17/12) |
| « À traiter » | Une seule source (`todo.js`), verbes « Classer » et « Reporter » | Les 7 emplacements et 3 verbes d'origine |
| Approuver une version | Glissière puis fiche de confirmation | Bouton simple : l'action engage toutes les machines |
| Pause d'une machine libre | Immédiate avec « Annuler » | Confirmation systématique : un tap de trop pour une action réversible |
| Placement d'une tâche | Choix unique, « Première machine disponible » par défaut | Sélection multiple et « meilleure machine » par défaut : **changement de comportement, à confirmer par Aubin** |
| Jeton de connexion | Trousseau du navigateur seulement | Stockage durable dans l'app : moins sûr (défaut retenu, à confirmer) |
| Tâche en cours sur téléphone | Une ligne sous le verdict quand 2 éléments ou plus sont à traiter | Laisser le bloc « En cours » sous l'écran (état de la maquette validée) : le budget T3 n'était pas tenu. **Ajout hors maquette, à confirmer par Aubin** |

## Ce qui a été gardé

Tout le fond technique : temps réel, bandeau hors ligne, tiroirs, liens profonds, favoris, vues enregistrées, raccourcis clavier, notifications, rôles admin et lecture seule, pages d'extension (Campagnes, Calcul, Suivi, Studio, Stratégie, rangées dans « Atelier »), exports, replay, clés de préférences existantes. Le contrôle indépendant n'a trouvé aucune fonction manquante dans ce qu'il a parcouru (inventaire non rejoué ligne à ligne en passe 1).

## Tests

- Suite automatique, relancée par la session principale après chaque lot et après chaque correction : 9 modules de l'interface (74 tests, 2 ignorés) plus `test_exe_install` (89 tests, 1 ignoré). Dernier résultat de cette suite ciblée, le 19/12 après les finitions : `Ran 163 tests, OK (skipped=3)`.
- Le test navigateur (`distributed/tests/ui_browser_check.js`) a gagné 11 vérifications : verdict égal au badge, relance en 1 clic, focus après action, approbation et révocation avec confirmation, 26 pages sans débordement à 390 px, recherche atteignable sur téléphone, anciennes routes, lecture seule sur 4 pages. Il a attrapé 4 défauts réels pendant le travail (événement à traiter invisible, actions en double au retour sur une page, bouton « Créer » visible en lecture seule, requête en erreur 404 après une correction).
- Suite complète du dépôt, relancée le 19/12 sur l'état final (interface, icône, textes du serveur) : 615 tests, 12 ignorés, 1 erreur. Cette erreur, `test_device_mode.test_describe`, vient de l'absence de PyTorch dans ce conteneur ; elle existait avant la refonte et ne concerne pas l'interface.
- L'intégration continue de GitHub ne lance pas le test navigateur (il y est ignoré) : un voyant vert là-bas ne dit rien de l'interface.
- Parcours rejoués par script sur l'application réelle : notes de chaque lot (`06-implementation/lot*/NOTES.md`), contrôle indépendant (`07-qa/`), vérification des corrections (`07-qa/corrections1/verif.js`, 19 contrôles ; `07-qa/corrections2/verif.js`, 15 contrôles).

## Contrôle indépendant

Passe 1 (`07-qa/QA-PASSE1.md`) : 83/100, aucun P0, 1 P1, 5 P2, 12 P3. Corrigés ensuite : la carte fantôme après relance (P1), la recherche (tâches introuvables, états bruts, verbes), la ligne brute d'installation, l'entraînement sous l'écran, un accord, la fermeture des confirmations.

Passe 2 (`07-qa/QA-PASSE2.md`, un autre agent, ses propres contrôles) : 86/100, aucun P0 ni P1, aucune régression, les six tâches dans leur budget. Elle a confirmé la correction de la carte fantôme en cherchant à la casser (relance hors de l'interface, tâche supprimée, nouvel échec après relance). Elle a aussi rejoué l'inventaire de l'interface d'origine sur 80 écrans sans trouver de fonction manquante, et mesuré le contraste dans 38 états de tiroirs et de feuilles (minimum 5,16:1). Elle a trouvé 2 P2 nouveaux, corrigés ensuite : au chargement lent, l'accueil restait vide puis affichait un compte partiel, jusqu'à « Tout tourne » pendant environ une seconde ; la fiche et la tuile d'une machine hors ligne ne disaient pas la même chose que l'accueil. Les petites finitions qu'elle listait (confirmations, recherche, messages brefs qui bloquaient les clics) sont corrigées aussi.

Ces dernières corrections sont vérifiées par la session principale (`07-qa/corrections2/verif.js`, 15 contrôles, dont le chargement ralenti), pas par une troisième passe indépendante : la règle d'arrêt est atteinte (deux passes, aucune anomalie majeure à la seconde).

## Régressions et changements de comportement

- Placement par défaut d'une nouvelle tâche : « Première machine disponible » (avant : « meilleure »).
- Choix d'une seule machine au lieu d'une sélection multiple.
- L'ancienne liste « à traiter » de la page d'accès n'existe plus : elle est à l'accueil ; les anciennes adresses y redirigent.
- Le tableau « Vue d'ensemble » des machines est supprimé ; ses mesures sont dans la fiche de chaque machine, onglet Performances.
- Le test navigateur dure environ 75 s au lieu de 30.
- Aucune régression fonctionnelle connue au moment d'écrire.

## Limites

- **Safari et iPhone réels non testés.** WebKit n'est pas disponible dans le conteneur. Les replis prévus (flou, hauteur d'écran, zones sûres) sont écrits et relus, pas vus. Le glisser de la glissière a été testé à la souris, pas au doigt.
- **Données de démonstration** : 4 machines et une dizaine de tâches synthétiques. Non vus faute de données : installation du moteur de bout en bout, apparition d'un nouvel ordinateur, groupe « à mettre à jour », feuille de partage iOS.
- **Textes venant du serveur** : corrigés le 19/12 (439 chaînes dans 26 fichiers Python, voir `06-implementation/textes-serveur/NOTES.md`). Restent sans accents : une dizaine de chaînes qu'un autre code compare mot pour mot (par exemple « machine en pause », lue par les workers), les valeurs d'état internes quand elles sont citées dans une phrase, et les textes de Stratégie et de Suivi qui viennent de fichiers de données partagés. Les lignes déjà enregistrées en base gardent leur ancien libellé.
- **Icône de l'app installée** : refaite le 19/12, avec des PNG pour l'iPhone. Non vue sur un vrai écran d'accueil. Si l'app est déjà installée, iOS garde l'ancienne icône : il faut la retirer puis la réinstaller depuis Safari.
- **Lisibilité** : échelle de tailles resserrée (rien sous 12 px hors libellés de la barre du bas) et contour des champs à 3:1 ou plus, faits le 19/12 ; vérifiés par mesure et par captures, pas par une passe indépendante.
- **Laissé tel quel, par choix** : la carte pleine largeur d'une machine dont le moteur a un problème (elle porte l'action), les quatre niveaux de navigation de Tâches sur téléphone (structure validée), les pages Stratégie et Suivi de l'Atelier (longues, réservées au développement), la raison d'attente d'une tâche en file (elle s'affiche quand le serveur la donne).
- La fiche d'approbation montre l'empreinte du bundle, pas « signature vérifiée » : l'API ne fournit pas cette information.
- Les scores sont indicatifs : ils viennent d'agents de contrôle, pas d'utilisateurs.

## Modèles utilisés

| Rôle | Demandé par le skill | Réel |
|---|---|---|
| Inventaire | Haiku | Haiku |
| Références | Sonnet | Sonnet |
| Audit, architecture, concepts A et B, critiques | Opus | Opus |
| Concept C | Sonnet | Sonnet |
| 9 directions visuelles (ajout demandé par Aubin) | non prévu | Opus |
| Prototype | Sonnet | Opus (écart : il prolonge la direction 5, faite par un agent Opus) |
| Implémentation, lots 0 à 6 | Sonnet | Sonnet |
| Contrôle visuel, passes 1 et 2 | Sonnet | Sonnet |
| Corrections après contrôle | Sonnet | session principale (écart : corrections ciblées) |

Les rôles du skill ont été donnés à des agents génériques avec le modèle demandé. Deux coupures par limite d'usage (17/12 au soir, 18/12 à 12:45 UTC) ; le travail a repris sans perte.

## Fichiers modifiés

Entre `dfb8d6ff` (avant la refonte) et la tête de la branche : 40 fichiers sous `distributed/`, environ 3 900 lignes ajoutées et 1 340 retirées.

- `distributed/coordinator/web/` : `index.html`, `app.css` (remplacé), `css/home.css`, `tasks.css`, `machines.css`, `results.css`, `more.css` (nouveaux), `js/app.js`, `ui.js`, `util.js`, `labels.js`, `live.js`, `charts.js`, `operator.js`, `todo.js` (nouveau), `js/pages/` : `home`, `tasks`, `training`, `experiments`, `machines`, `fleet`, `compare`, `arena`, `models`, `data`, `versions`, `pilot`, `logs`, `admin`, `diag`, `campaigns`, `compute`, `governance`, `studio`, `strategy`, `shared`, et `plus`, `atelier` (nouveaux).
- `distributed/tests/` : `ui_browser_check.js`, `test_ui_browser.py`.
- Serveur (19/12) : `realtime.py` (manifeste, icône, accords des alertes et de Diagnostics) et 26 fichiers de `distributed/coordinator/` pour les textes affichés, dont `store.py` (fonction `dur_fr`) ; 3 PNG d'icône dans `web/`. Tests adaptés mot pour mot dans 13 fichiers et une référence. Aucun fichier des workers.
- Revue : tout ce dossier (`00-baseline` à `07-qa`, `STATUS.md`, ce rapport).

Commits de code : `7dc2d42e` (fondation), `c77ca46d` (accueil), `dda2579e` (résultats), `c4f1b0c0` (tâches), `3be44a23` (plus), `3cdefdb7` (machines), `328d886d` et `9942674f` (coutures, finitions, tests), `b4297953` (corrections après la passe 1), puis le commit des corrections après la passe 2.

## Décisions qui restent à Aubin

1. Essayer la version déployée sur iPhone : c'est la première vérification sous Safari. En cas de problème bloquant, retour arrière possible par Coolify vers l'image du commit `dfb8d6ff` (interface d'origine).
2. Garder ou non le placement par défaut « Première machine disponible » et le choix d'une seule machine.
3. Garder ou non la ligne « tâche en cours » sous le verdict sur téléphone.
4. Garder ou non le nom « Réglages » pour l'onglet de configuration d'une tâche (raccourci pour que les quatre onglets tiennent à l'écran).
