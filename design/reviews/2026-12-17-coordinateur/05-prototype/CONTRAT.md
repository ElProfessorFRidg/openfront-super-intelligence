# Contrat fonctionnel et plan de migration

Le prototype (`05-prototype/directions/5/`) fixe l'apparence, la structure et les parcours. Il ne remplace pas le code : à l'intégration, **les modules existants gardent leur logique, leurs appels d'API et leurs identifiants** ; ce qui change est la coque, la feuille de style, l'accueil, les listes, les hubs et les textes. Rien de ce que fait l'interface actuelle n'est supprimé sans être listé ici.

Trois niveaux de traitement :
- **Réécrit** : nouvelle vue codée d'après le prototype (les appels d'API restent ceux de l'inventaire).
- **Restructuré** : module existant gardé, sa mise en page change (liste, fiche, onglets) pour suivre le prototype.
- **Repris tel quel** : module existant gardé avec toutes ses actions, monté dans la nouvelle coque ; seuls changent le style (nouveau `app.css`), le vocabulaire, le retrait de la prose d'aide et les corrections de débordement.

## 1. Les 19 pages

| Page existante | Nouvelle place | Traitement | Notes |
|---|---|---|---|
| Accueil (`home.js`) | Accueil | Réécrit | verdict, « À traiter » (module unique `todo.js`), En cours, machines |
| Entraînements (`training.js`) | fiche d'une tâche d'entraînement, onglet Métriques ; `#/entrainements` y mène | Restructuré | historique matériel et filtre Toutes / En cours / Terminées gardés dans la vue liste des entraînements, atteinte depuis Tâches |
| Tâches (`tasks.js`) | Tâches | Restructuré | liste en lignes sur iPhone, tableau `table.t` gardé sur PC ; recherche `#tq`, regroupements `#grp [data-g]` gardés ; tiroir à onglets gardé, présenté en feuille |
| Expériences (`experiments.js`) | fiche d'expérience (depuis une tâche et le regroupement « Par expérience ») ; interventions → À traiter | Restructuré | « Échecs définitifs » → Tâches › Échecs ; « Bloquées » → Tâches › En file |
| Comparateur (`compare.js`) | Résultats : Évaluations, Duels, Classement, Courbes, Carnet | Repris tel quel dans le hub | onglets `#ct [data-t]` et `#cv` gardés ; exports, préenregistrement, carnet, Pareto, ligue : inchangés |
| Parties (`arena.js`) | Résultats › Parties | Repris tel quel | replay, inspecteur, tournois, direct : inchangés ; correction du HTML brut affiché (U06) |
| Modèles (`models.js`) + Données (`data.js`) | Résultats › Modèles (filtre par type) ; stockage → Plus › Stockage | Restructuré | épingler, télécharger, copier l'empreinte, évaluer, stockage privé : gardés |
| Machines (`machines.js`, `shared.js`) | Machines | Restructuré | tuiles sur iPhone, liste avec jauges sur PC ; fiche à onglets ; toutes les actions du menu machine gardées (§2) |
| Journaux (`logs.js`) | Plus › Journaux ; onglet Journal des fiches | Restructuré | liste lisible sur iPhone ; filtres, « Plus ancien », pause, export, lien de la vue : gardés (`#lr #lq #lgf #lc`) |
| Versions (`versions.js`) | Plus › Versions du code ; À traiter | Restructuré | confirmation ajoutée sur Approuver et Révoquer (U05) ; déploiement des EXE et historique gardés ; correction du HTML brut (U07) |
| Pilotage (`pilot.js`) | Plus › Pilotage automatique | Repris tel quel | `#pmode` et ses valeurs gardés ; « Pourquoi chaque machine… » va sur la ligne machine |
| Campagnes, Calcul, Suivi, Studio, Stratégie (extensions) | Plus › Atelier | Repris tel quel | toutes les actions de l'inventaire §2.11 à §2.14 inchangées ; corrections de débordement (U09) ; toute extension inconnue du serveur atterrit ici |
| Diagnostics (`diag.js`) | Plus › Diagnostics ; aussi en touchant la fraîcheur | Repris tel quel | `.chk`, relancer, copier le rapport |
| Administration (`admin.js`) | éclatée : Plus › Accès et jetons, Machines › Révoquées, Plus › Stockage, fiche d'expérience, Pilotage › décisions | Restructuré | `#/admin` redirige vers Plus |

## 2. Actions (inventaire §2) : où elles vivent

| Groupe | Place | Dans le prototype |
|---|---|---|
| Créer une tâche (préréglages du serveur, « Vérifier les PC », « Créer en pause », mémoire des dernières valeurs) | bouton « + » › Créer une tâche ; Tâches › Créer une tâche ; fiche machine › Créer une tâche pour cette machine | formulaire dessiné ; les champs réels viennent de `GET /api/v1/console`, inchangés |
| Tâche : relancer, relancer ailleurs / déplacer / attribuer, priorité, version du code, suspendre, annuler, copier le lien, copier la configuration | fiche de tâche (bouton principal selon l'état, le reste dans « … », destructrices en fin de fiche) | dessiné |
| Machine : pause / reprise, renommer, mode et performances, console à distance, démarrage automatique (activer, désactiver, annuler la demande), versions en essai, redémarrer, arrêter, révoquer, mettre à jour l'agent, mise à jour automatique | interrupteur sur la tuile ; fiche machine et son menu « … » ; zone dangereuse en fin de fiche | dessiné (cycle 2) |
| Moteur : installer, réparer, suivre l'installation, annuler la demande | fiche machine › ligne Moteur ; accès direct depuis la cause d'un échec | dessiné (cycle 2) |
| Ajouter un ordinateur (jeton, code, envoi au PC, lien OFSI-Setup) | « + » ; Machines ; Plus › Accès et jetons | dessiné |
| À traiter : Classer (acquitter), Reporter 1 h / 24 h, Tout classer | Accueil | dessiné |
| Jetons : nouveau, afficher, révoquer (double confirmation), réautoriser ; machine révoquée : réautoriser | Plus › Accès et jetons ; Machines › Révoquées | dessiné (cycle 2) |
| Versions : approuver, mettre en essai, révoquer | Plus › Versions du code ; À traiter (approuver) | dessiné |
| Expérience : priorité, pause / reprise, annuler | fiche d'expérience | dessiné (cycle 2) |
| Stockage : ménage, publier maintenant ; artefact : épingler, télécharger, copier l'empreinte, évaluer | Plus › Stockage ; Résultats › Modèles | dessiné |
| Journaux : filtrer, plus ancien, pause, exporter, lien de la vue | Plus › Journaux | dessiné en partie ; repris tel quel |
| Comparateur, Parties, Pilotage, Stratégie, Studio, Campagnes, Suivi, Diagnostics, Calcul (inventaire §2.8 à §2.14) | leurs vues | repris tel quel |
| Global : recherche et commandes (Ctrl K, visible sur iPhone), `g` + lettre, `/`, `?`, actualiser, copier le lien de la vue, vues enregistrées, installer l'application, thème, notifications, se déconnecter | en-tête (recherche), menu du compte, Plus › Préférences | dessiné (cycle 2) pour les raccourcis ; logique existante gardée |

Lecture seule : la règle `admin-only` existante reste ; les boutons d'écriture sans cette classe relevés par l'inventaire (Acquitter les interventions, Créer le tournoi, Transformer, Vérifier et importer, Lancer la campagne, Ajouter la note) la reçoivent.

## 3. Préférences et données locales (aucune perte)
Clés gardées telles quelles : `ofsi-theme` (les valeurs `dark` et `light` déjà enregistrées restent valides ; nouveau défaut : `system`), `ofsi-fav`, `ofsi-last`, `ofsi-views`, `ofsi-ack`, `ofsi-notif`, `ofsi-notified`, `ofsi_tok` (session). Paramètres d'adresse gardés : `?g=`, filtres des journaux, `?t=`. Toutes les anciennes routes `#/<clé>` redirigent.

## 4. Contrat avec les tests existants
Gardés à l'identique : `#login #lf #tok #lerr`, `#app`, `#view`, `#tabbar`, `#nav`, `#fresh` (texte « ● En direct »), `#banner`, `#th`, `#out`, `#pal` et `.pal input`, `#nt`, `#grp [data-g]`, `table.t` et `tr.rw` (PC), `.drawer` et `[data-tab=…]`, `.chart svg`, `.tip`, `#lr #lq #lgf #lc`, `.chk`, `#ct [data-t=…]`, `#cv`, `#mc`, `#mb #db #vb`, `#pmode`, ids de l'arène, `.pc` avec `[data-act=fav]` et `[data-act=pc-menu]`, `#au`, `#fl`, `button[data-copy=…]`, chaînes `entrainements: ['Entraînements'` et `experiences: ['Expériences'` dans `app.js`.
Ruptures assumées (tests à réécrire dans le même lot) : onglets de l'Admin (`#at`, `#av [data-do=ack1|eprio]`, `#ep`) → À traiter et fiche d'expérience ; `#pw tr:has(.nm)` → ligne machine ; libellé « Activer le mode canari » → « Recevoir les versions en essai » ; bascule du thème (`#th` alterne, le défaut suit le système) ; statuts « Attribuée » et « Prête » → « Démarrage » et « En file ». Défaut préexistant à régler : le test attend `.pc [data-rt-state]`, absent du code.

## 5. Plan de migration (lots, fichiers, ordre)
Chaque fichier a un seul propriétaire. Un lot qui a besoin d'un changement dans un fichier d'un autre lot le demande, il ne l'écrit pas.

| Lot | Contenu | Fichiers possédés |
|---|---|---|
| 0. Fondation | nouveau `app.css` (jetons et composants du prototype + habillage de toutes les classes existantes, liste dans `06-implementation/classes-existantes.json`), coque (dock, rail, en-tête, recherche, routes, redirections, sous-navigation de section, hubs Plus et Atelier), feuilles et confirmations, vocabulaire, connexion, tuile et ligne de machine partagées | `index.html`, `app.css`, `js/app.js`, `js/ui.js`, `js/util.js`, `js/labels.js`, `js/live.js`, `js/api.js`, `js/charts.js`, `js/pages/shared.js`, nouveaux `js/pages/plus.js`, `js/pages/atelier.js`, et `css/*.css` créés vides |
| 1. Accueil | verdict, À traiter, En cours, machines | `js/pages/home.js`, nouveau `js/todo.js`, `css/home.css` |
| 2. Tâches | liste, fiche, création, placement, entraînements, expériences | `js/pages/tasks.js`, `js/operator.js` (en entier), `js/pages/training.js`, `js/pages/experiments.js`, `css/tasks.css` |
| 3. Machines (après le lot 2) | liste, fiche, moteur, mises à jour, ajout | `js/pages/machines.js`, `js/pages/fleet.js`, `css/machines.css` ; demande au lot 2 ses changements dans `operator.js` |
| 4. Résultats | évaluations, duels, parties, modèles | `js/pages/compare.js`, `js/pages/arena.js`, `js/pages/models.js`, `js/pages/data.js`, `js/stats.js`, `css/results.css` |
| 5. Plus | versions, pilotage, journaux, accès, stockage, diagnostics, atelier | `js/pages/versions.js`, `pilot.js`, `logs.js`, `admin.js`, `diag.js`, `campaigns.js`, `compute.js`, `governance.js`, `studio.js`, `strategy.js`, `css/more.css` |
| 6. Tests et finitions | tests navigateur, balayage des textes, icône et couleurs de la PWA | `distributed/tests/ui_browser_check.js`, `test_ui_browser.py` |

Ordre : 0 seul ; puis 1, 2, 4 et 5 en parallèle ; 3 après 2 ; 6 en dernier. Après chaque lot : tests existants, captures aux 3 tailles et 2 thèmes, zéro erreur de console.
Hors périmètre : serveur, API, base, workers. Seule exception envisagée, à faire valider par Aubin : les deux couleurs et l'icône du manifeste de la PWA, définies dans `realtime.py`.

### Préférences : précisions
- Le thème reste sous `ofsi-theme` (le prototype écrit `nc-theme`, clé de maquette qui n'est pas reprise).
- `ofsi-ack` passe à un schéma versionné `{v: 2, items: {clé: {t, début}}}` ; l'ancien format (clé → date) est relu et converti, jamais effacé.
- Dernières valeurs du formulaire de création : nouvelle clé `ofsi-form` `{v: 1, parScénario: {…}}`, sans aucun secret.
- Questions ouvertes de l'architecture, défauts appliqués et réversibles (Aubin en a été informé le 17/12, sans objection) : Q1 jeton confié au trousseau seulement (champ `type=password`, `autocomplete="current-password"`), pas de stockage durable ; Q2 classement d'une alerte calculée local à l'appareil ; Q3 « Envoyer au PC » par `navigator.share` quand il existe, sinon Copier.

### Critères d'acceptation de l'intégration
Budgets T1 à T6 de `02-architecture/ARCHITECTURE.md` §1 et contraintes §9 (1 à 14), mesurés sur l'application réelle avec les scripts de `04-critique/g3-cycle2/` adaptés : mêmes comptes d'actions que le prototype, 4 largeurs (360, 390, 430, 1280), 2 thèmes, états du §7. Le bouton « … » d'une machine garde `data-act="pc-menu"` (le prototype ne le porte pas, l'application si).

### Défauts du prototype à ne pas porter
Relevés par `04-critique/CRITIQUE-G3-CYCLE2.md` : Entrée dans la recherche doit lancer le premier résultat ; après une action qui retire l'élément, le focus va à l'élément suivant ; une confirmation lancée depuis une fiche ramène à la fiche ; réparer le moteur d'une machine occupée annonce la conséquence ; les libellés du hub Plus ne sont jamais tronqués (corrigé dans le prototype le 18/12).

## 6. Ce qui reste risqué
- Le prototype redessine tout à chaque action ; l'application met à jour en place par WebSocket. Les listes ne doivent pas se réordonner pendant qu'un élément est ouvert.
- Le verre dépoli n'a été vu que dans Chromium. À vérifier dans Safari sur iPhone ; repli sans flou prévu (`@supports`).
- 400 Ko de JavaScript dense : chaque lot est vérifié par les tests navigateur existants avant le suivant.
