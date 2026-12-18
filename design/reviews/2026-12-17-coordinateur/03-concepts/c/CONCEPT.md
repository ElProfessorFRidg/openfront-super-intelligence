# Concept C : « Fil unique »

Rôle : ui-layout-c. Gate G2, concept anonymisé avant critique (aucun nom d'auteur dans les maquettes).
Données : `03-concepts/CONTENU.md`, sans modification. Maquettes en niveaux de gris, une forme et un mot par état.
Sources : `build.js` (génère les HTML), `shoot.js` (captures et contrôles). Les maquettes sont responsives : le même fichier `E*.html` se rend à 390 px et à 1280 px.

## 1. Croquis (8 arrangements de l'écran d'ouverture)

```
K1 Accueil à sections        K2 Colonnes d'état          K3 Maître-détail
+------------------+         +------+------+------+      +--------+---------+
| 2 à traiter      |         |Traiter|Cours |Termin|      | liste  | détail  |
| [alerte]         |         | row   | row  | row  |      | tâches | tâche   |
| [En cours]       |         | row   | row  | row  |      |        |         |
| [Machines]       |         +------+------+------+      +--------+---------+
+------------------+         trop large à 390 px          cousin du concept B
cousin du concept A

K4 Barre de commande seule   K5 Fil chronologique        K6 Fil par état, ligne dépliable
+------------------+         +------------------+        +------------------+
| > rechercher     |         | 18:08 réussie... |        | 2 à traiter      |
| actions récentes |         | 17:40 échouée... |        | À traiter   (2)  |
|                  |         | 16:40 démarré... |        |  v ligne ouverte |
+------------------+         | 14:02 pause...   |        |  > ligne         |
vide à l'ouverture, T1 mal   +------------------+        | En cours    (1)  |
servi                        l'urgent est noyé           | Machines    (4)  |
                             par l'ordre du temps        | Terminé récemment|
                                                         +------------------+
K7 Tableau dense + volets    K8 Pile de cartes empilées
+--------------------+       +--------+
| table 9 colonnes   |       | carte  |
| volet bas détail   |       | carte  |  = U15 d'aujourd'hui
+--------------------+       +--------+
inutilisable à 390 px
```

Doublons éliminés : K1 et K8 (accueil à sections, déjà l'angle A), K3 (master-detail, angle B), K2 et K7 (ne tiennent pas à 390 px sans défilement horizontal). Restent K4, K5, K6. K4 et K5 sont absorbés par K6 : la barre de commande de K4 devient le champ du haut, le temps de K5 devient la colonne « quand » et le tri « récemment terminé ».

**Choix : K6, un fil unique par état dont chaque ligne se déplie sur place.**
1. Ce que fait Aubin (savoir, traiter, suivre) tient dans une seule colonne triée par urgence, donc le verdict, la cause et l'action sont à 0 ou 1 tap, sans changement d'écran.
2. Une ligne dépliée remplace à la fois le tiroir de tâche, la fiche machine, la fenêtre « Relancer sur » et la confirmation de pause : tout se passe dans la page, la position de défilement n'est jamais perdue.
3. Sur PC la même ligne devient une rangée de tableau à colonnes alignées (état, objet, machine, quand, action), donc la densité gagne ce que l'iPhone ne peut pas afficher.

## 2. Intention

Aubin ouvre l'app pour une question : « ça tourne, et que dois-je faire ? ». Le concept répond par une seule liste, triée par état dans l'ordre « à traiter, en cours, machines, terminé », où l'on n'ouvre jamais une nouvelle page pour agir. Les machines et les résultats ne sont pas des destinations séparées mais des **lentilles** sur le même fil : même composant de ligne, même geste d'ouverture, filtre différent.

## 3. Structure

- **Un seul composant : la ligne dépliable** (`details/summary`). Fermée : une glyphe d'état + son mot, un nom, deux ou trois valeurs, éventuellement une action rapide. Ouverte : un bandeau gris plein cadre (pas de carte dans une carte) avec la cause, les valeurs, les jauges, la courbe et les actions.
- **Fil (écran d'ouverture)** : verdict (« 2 à traiter » ou « Tout tourne », avec une ligne de décompte), barre « Afficher : À suivre » + « Créer une tâche », puis sections séparées par un filet noir : À traiter, En cours (avec « 3 évaluations en file » en une ligne), Machines (problèmes d'abord), Terminé récemment.
- **Ouverture par défaut** : la ligne la plus grave de « À traiter » est ouverte à l'arrivée. La cause et « Relancer » sont donc visibles sans rien toucher (y ≈ 415 px sur 844).
- **Lentille Machines** : les mêmes lignes de machine, bouton Pause ou Reprendre visible sur chaque ligne, « Ajouter un ordinateur » en tête, groupe « À mettre à jour ».
- **Lentille Résultats** : une liste récente de verdicts (duel, évaluations, expérience) avec filtre segmenté Tout, Évaluations, Duels, Parties, Modèles.
- **Plus** : vraies pages rares. Versions du code (ouvert par défaut quand une version est à approuver), Pilotage automatique, Journaux, Stockage et publication, Accès et jetons, Diagnostics ; Atelier (5 pages en lignes directes) ; Préférences ; Se déconnecter séparé.
- Mise en page PC : rail de 224 px à gauche (les 4 lentilles + les 8 entrées de Plus exposées), barre de commande en haut, fil en colonnes alignées sur 1056 px, détail ouvert en deux colonnes (texte à gauche, courbe ou choix de machine à droite).

## 4. Navigation

- **iPhone** : barre du bas à 4 entrées (Fil, Machines, Résultats, Plus), icône + mot, badge numérique uniquement sur Fil. Un champ « Rechercher ou agir » est toujours en haut (1 tap) ; il cherche pages, machines, tâches et actions (E6b). L'indicateur « En direct · 18:10 » est un bouton vers Diagnostics.
- **PC** : rail à gauche, Ctrl K, raccourcis `g` + lettre conservés (`g t` ouvre le Fil filtré sur les tâches, `g m` Machines, `g r` Résultats).
- **Le changement d'écran est l'exception** : agir sur une tâche, une machine, un résultat ou une version se fait sur place. On ne quitte la page que pour les pages de Plus et pour changer de lentille.
- **Tâches** n'est plus une entrée de premier niveau : la liste des tâches est le Fil, et le bouton « Afficher : À suivre » ouvre les regroupements `follow`, `running`, `ready`, `failed`, `done`, `fav`, `all` (clés `?g=` conservées).

## 5. Composants

| Composant | Rôle | Remarque |
|---|---|---|
| Ligne dépliable | Toute tâche, machine, résultat, version | Glyphe + mot, chevron, action rapide à droite (PC : toujours ; iPhone : sur les machines seulement) |
| Glyphes d'état | Forme + mot | Triangle plein Échouée, rond plein En cours et Occupée, cercle pointillé En file, anneau Libre, deux barres En pause, losange Hors ligne, carré plein Réussie, coche Tout tourne |
| Confirmation en place | Pause d'une machine occupée, approbation d'une version | Bloc noir plein, nomme l'objet et la conséquence, « Garder » comme sortie |
| Choix de machine en place | « Relancer ailleurs » | Liste à boutons radio, machine compatible présélectionnée, les autres grisées avec leur raison |
| Barre de commande | Navigation et actions | Champ toujours visible, résultats groupés Actions, Machines, Pages |
| Courbe simple | Suivi d'entraînement | Étiquette directe « Meilleur 0,62 » et « 0,59 », pas de légende |
| Jauge fine | Processeur, mémoire, GPU, VRAM, disque | Valeur écrite à droite |
| Zone dangereuse | Arrêter le worker, Révoquer | Séparée par un filet, jamais au survol seul |

## 6. Tâches (T1 à T6), comptées sur les maquettes

Un « tap » compte chaque appui, confirmation comprise. Départ : app ouverte sur le Fil (E1).

| Tâche | Budget iPhone | Concept C iPhone | Budget PC | Concept C PC | Chemin |
|---|---|---|---|---|---|
| T1 Voir si tout tourne | 0 tap, 0 défilement | 0 tap, 0 défilement | 0 clic | 0 clic | E1 : verdict à y = 139 px ; premier élément et sa cause avant y = 600 px |
| T2 Lire la cause | 1 tap | 0 tap (ligne ouverte par défaut) ; 1 tap si l'élément n'est pas le premier | 1 clic | 0 clic ; 1 si autre ligne | E1 |
| T2 Relancer | 2 taps | 1 tap ; 2 si l'élément n'est pas le premier | 2 clics (1 dans la ligne) | 1 clic (bouton dans la ligne, sans ouvrir) | Relancer |
| T2 Relancer ailleurs | 4 taps | 2 taps (Relancer ailleurs, Relancer sur MSI) ; 3 si la ligne est fermée | 4 clics | 2 clics ; 3 si fermée | E2. La machine proposée est déjà choisie, il n'y a pas de tap « garder » |
| T3 Voir l'entraînement | 1 tap | 1 tap (ligne « En cours ») | 1 clic | 1 clic | E3 : progression, fin estimée, courbe, jauges visibles sans défiler |
| T3 Résultat d'une éval | 2 taps | 2 taps (Résultats, ligne) ; 1 pour le duel le plus récent, ouvert par défaut | 2 clics | 2 clics | E5 |
| T4 Pause ou reprise | 2 taps libre, 3 occupée | 2 taps libre (Machines, Pause) ; 3 occupée (Machines, Pause, Mettre en pause) ; Reprendre : 2 | 2 ou 3 clics | 2 libre, 3 occupée | E4 |
| T5 Ajouter un ordinateur | 3 taps, 0 saisie | 3 taps (Machines, Ajouter un ordinateur, Créer le code), nom proposé en grisé | 3 clics | 3 clics | Bouton dessiné en E4 ; la feuille en 2 étapes n'est pas dessinée (compté d'après l'inventaire) |
| T6 Approuver une version | 3 taps | 3 taps (Plus, Approuver ea67dc90, Approuver ea67dc90 dans la confirmation) | 3 clics | 3 clics (Versions du code dans le rail, Approuver, confirmer) | E6 : Versions ouvert par défaut |

Honnêteté sur les comptes : les chiffres « 0 » et « 1 » reposent sur l'ouverture par défaut de la ligne la plus grave ; avec deux éléments graves, le second coûte un tap de plus. T6 n'est pas dans « À traiter » car `CONTENU.md` ne liste que 2 éléments à traiter ; si la version y était, le compte resterait 3 (ouvrir la ligne, Approuver, confirmer).

Autres pages : toutes à 2 taps de l'accueil (Plus, puis la ligne) ; les 5 pages de l'Atelier à 2 taps ; la recherche (1 tap + saisie) atteint tout.

## 7. Captures

`shots/` : `m-E1.png` à `m-E7.png` (390 × 844, pleine page, ×2), `d-E1.png` à `d-E6.png` (1280 × 800, ×1), plus `m-E6b.png` et `d-E6b.png` (barre de commande ouverte, requête « pause »).

| Écran | Contenu |
|---|---|
| E1 | Ouverture : 2 à traiter, 1 entraînement, 4 machines, terminés récents |
| E2 | Traiter l'échec de Éval it5 carte Monde : cause en entier, Relancer, choix de la machine en place |
| E3 | Suivi de l'entraînement : progression 212/300, fin vers 18:47, courbe, jauges de MSI, actions |
| E4 | Machines : liste, fiche de MSI ouverte, confirmation de pause, zone dangereuse |
| E5 | Résultats : duel Professeur contre aléatoire (A meilleur), Éval professeur, expérience D1 |
| E6 | Plus : versions avec approbation de `ea67dc90`, journaux, pilotage, stockage, atelier, préférences |
| E7 | Tout tourne (iPhone) : 0 à traiter |

Mesures faites par `shoot.js` sur les 15 captures : `scrollWidth` égal à `innerWidth` à 390 px et à 1280 px ; aucune erreur de console ; à 390 px, tous les boutons, liens et lignes ont au moins 44 px dans les deux directions (0 cible trop petite sur les 8 pages). Contrastes calculés : texte secondaire `#595959` sur blanc 7,0:1 et sur le gris des lignes ouvertes `#f1f1f1` 6,2:1 ; contour des champs `#767676` sur blanc 4,5:1. Pour la capture pleine page, la barre du bas est posée en fin de page par `shoot.js` (dans l'usage réel elle reste collée en bas).

## 8. Compromis (ce que ce concept fait moins bien)

- **Une page longue.** Sur iPhone le Fil dépasse 1 500 px dès qu'une ligne est ouverte (E1 mesure 1 522 px). Les machines sont en bas du Fil ; la lentille Machines existe pour éviter ce défilement, au prix d'une entrée de plus.
- **Ouvrir plusieurs lignes à la fois** fait grandir la page et déplace ce qui est dessous. Il n'y a pas de vue côte à côte pour comparer deux machines ou deux tâches sur iPhone.
- **Les comptes de taps favorables dépendent de l'ouverture par défaut** de la première ligne : si elle ne correspond pas à ce que cherche Aubin, il referme ou ouvre une autre ligne.
- **Les pages de Plus restent de vraies pages** (Journaux, Pilotage, Stockage, Atelier) : l'idée « pas de changement d'écran » ne vaut que pour agir sur les objets, pas pour administrer.
- **Une action rapide dans la ligne** (Pause, Reprendre, Relancer) est un bouton dans l'élément qui sert aussi à déplier ; sur un vrai code, il faudra séparer les deux zones tactiles pour éviter les appuis par erreur.
- **Le Fil mélange tâches, machines et résultats** : un utilisateur qui voudrait « toutes les tâches, triées par date » doit passer par « Afficher » ; la hiérarchie par état prime sur l'ordre chronologique.
- **Le PC gagne en densité mais perd la vue maître-détail** : on ne garde pas une liste fixe à gauche pendant qu'on lit un détail à droite.
- **Replay et duel**, sur iPhone : le détail d'un duel avec ses 60 paires reste un résumé de barres ; l'exploration plus fine (replay image par image) n'est pas dessinée.

## 9. Ruptures par rapport aux contraintes §9 et à l'architecture

| Point | Rupture ou limite |
|---|---|
| Arbre §4.1 | « Tâches » n'est plus une section : elle devient le Fil filtré. « Accueil » s'appelle « Fil ». 4 entrées au lieu de 5. Le libellé d'onglet « Accueil » et `g a` / `g t` sont à réaffecter (`g t` ouvre le Fil filtré sur les tâches) |
| §9.5 Barre d'onglets | 4 entrées (≤ 5), icône + mot, badge sur Fil uniquement : respecté ; icônes distinctes : respecté |
| §9.9 Contraste | Calculé pour le texte secondaire et les contours ; le thème sombre n'est pas dessiné |
| §9.11 Sept états | Non respecté : seuls l'état normal (E1 à E6) et « vide réel » de l'accueil (E7) sont dessinés ; premier chargement, erreur, hors ligne, lecture seule, données anciennes ne le sont pas |
| §9.12 Thèmes | Clair seulement, en niveaux de gris. Thème sombre non rendu (fil de fer) |
| §9.14 / §4.3 Ids | Non reproduits dans les fil de fer, sauf `#nt` sur « Créer une tâche ». À reprendre à l'implémentation : `#tabbar`, `#fresh`, `.drawer`, `.pc` etc. La table `ofsi-ack` et les clés `?g=` ne sont pas touchées |
| §4.3 imposée 5 | `tr.rw` : la liste de tâches n'est plus un tableau en `tr` mais des `details` ; à réécrire sur PC aussi |
| §3.2 À traiter | La version `ea67dc90` n'est pas dans « À traiter » dans E1 (le jeu de données ne compte que 2 éléments) ; elle est approuvée depuis Plus, avec le même nombre de taps |
| §9.6 Recherche | 1 tap depuis chaque écran : respecté (champ en haut de chaque écran) |
| T5 | Feuille d'ajout d'un ordinateur non dessinée |

## 10. Contenu ajouté, déduit ou illustratif (à ne pas prendre pour des données)

- La courbe de taux de victoire (E3) est un tracé illustratif qui finit à 0,59 avec un meilleur à 0,62, comme dans `CONTENU.md` ; les points intermédiaires sont calculés par `build.js`.
- E7 est un état hypothétique : la tâche échouée a été relancée (4 évaluations en file), PC salon est revenu en ligne et Portable Aubin a repris ; `cloud-ovh-1` dit « moteur réparé ».
- E2 : les raisons de non-compatibilité (cloud-ovh-1 « Moteur introuvable », Portable Aubin « En pause », PC salon « Hors ligne, moteur absent ») sont déduites des lignes machines de `CONTENU.md` ; MSI est la seule machine proposée.
- « Agent 3.3 » pour MSI et cloud-ovh-1, « Thème Système » dans Préférences, résultats de la recherche E6b : illustratifs.
- Libellés propres au concept, hors §3.3 : « Fil », « Terminé récemment », « Aujourd'hui », « Afficher : À suivre », « Problèmes d'abord » (retiré de l'écran final), « Dans Plus » (rail PC).
