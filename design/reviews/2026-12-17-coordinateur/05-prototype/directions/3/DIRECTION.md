# Direction 3 : App iPhone native

**Intention.** La console doit ressembler à une app Apple installée sur l'iPhone d'Aubin : listes groupées de Réglages, tuiles de Maison, anneau de Forme.
La couleur vient des couleurs système iOS employées franchement : un bandeau orange plein porte le verdict « 3 à traiter », un bloc bleu plein porte l'entraînement en cours.
Le reste est sobre et précis : fond gris système, blocs blancs (noirs en sombre), pastilles carrées colorées à glyphe blanc, une seule surface floutée, la barre d'onglets.

**Couleurs** (identiques en clair et en sombre pour les remplissages : variantes « contraste augmenté » d'iOS, texte blanc dessus)
- Bleu #0064D2 (blanc 5,59:1) · Orange #C93400 (5,28:1) · Rouge #D70015 (5,38:1) · Vert #248A3D (4,40:1, glyphes seulement) · Bleu canard #0071A4 (5,39:1) · Indigo #3634A3 (9,65:1) · Rose #C6005A (5,92:1) · Gris #6C6C70 (5,23:1).
- Clair : fond #F2F2F7, blocs #FFFFFF, texte #000, secondaire #6C6C70 (5,23:1 sur blanc, 4,69:1 sur fond), action #0064D2 (5,59:1 ; 5,01:1 sur fond ; 4,87:1 sur bouton gris), mots d'état rouge #D70015, orange #C93400, vert #1F7A35 (5,39:1). Texte des champs de recherche #545458 (5,89:1).
- Sombre : fond #000, blocs #1C1C1E, secondaire #98989F (5,94:1 sur bloc, 7,33:1 sur noir), action #0A84FF (4,66:1 sur bloc), #409CFF sur boutons gris (4,92:1), bouton plein #0A6CDB (blanc 5,02:1), rouge #FF6961 (6,03:1), orange #FF9F0A (8,28:1), vert #30D158 (8,42:1).
- Bandeau verdict : blanc sur orange 5,28:1, champ de recherche assombri (blanc 7,38:1).

**Typographie** : `-apple-system` (San Francisco) ; grand titre 34/41 gras, titre de section 22/28 gras, corps 17/22, secondaire 15/20, légende 13/18, onglets 10. Chiffres mis en avant en `ui-rounded` gras à chasse fixe (71 %, 18:47, 0,59). Les captures sont faites sous Linux : la pile retombe sur une Arial métrique, l'iPhone affichera SF.

**Rayons et espacements** : blocs de liste 10, tuiles machines 16, blocs vedettes 20, bandeau 24 en bas, pastilles 30 px rayon 7 (60 px rayon 14 en tête de fiche), boutons 44 px rayon 12, bouton de feuille 50 px rayon 14, contrôle segmenté en pilule 44 px. Retrait de page 16, séparateurs en retrait à 60 (alignés sur le texte), lignes de 44 à 76 px.

**Règles des composants**
- État = pastille de forme (croix, wi-fi barré, pause, puce, coche, bouclier) + mot coloré (« Échouée », « Hors ligne »…). La couleur ne porte jamais seule l'information.
- Élément à traiter : un bouton plein pleine largeur (Relancer, Voir la machine, Approuver) + un bouton rond « … » (libellé accessible « Autres actions ») qui ouvre le menu.
- En cours : bloc bleu, anneau de progression façon Forme, trois chiffres arrondis (fin, taux de victoire, meilleur). La file est une ligne grise juste dessous.
- Machines sur l'accueil : grille 2 × 2 de tuiles façon Maison. Sur l'écran Machines : interrupteur iOS « En service » par machine (désactivé si hors ligne), « Ajouter un ordinateur » en tête, groupe « À mettre à jour », « Révoquées » en fin.
- Barre d'onglets translucide (seule surface floutée) : Accueil (badge 3), Tâches, « + » central, Machines, Résultats, Plus. Le « + » ouvre une feuille mi-hauteur à trois grandes tuiles colorées : Créer une tâche, Créer une évaluation, Ajouter un ordinateur.
- Détail : feuille avec poignée sur iPhone (actions rapides en tuiles, contrôle segmenté, listes, bouton plein 50 px en bas) ; volet droit sur PC avec la même composition et Suspendre / Annuler collés en bas.
- PC : barre latérale iPadOS à pastilles colorées, sélection bleue pleine, « + » Créer en haut ; liste au centre ; détail à droite.
- Grand titre qui se réduit au défilement (barre compacte orange sur l'accueil). Appui : léger rétrécissement (scale .96) et assombrissement ; `prefers-reduced-motion` coupe tout.

**Ce que cette direction fait moins bien**
- Elle assume l'esthétique Apple : sur PC Windows, sans SF, elle perd de sa finesse, et elle ressemble à « une app iOS » plutôt qu'à une identité propre à OpenFront.
- Le bandeau orange est fort : avec 0 élément à traiter il doit passer au vert (« Tout va bien »), avec 8 il reste orange, donc la couleur dit peu de la gravité.
- « Autres actions » n'est qu'un « … » à l'œil (idiome iOS) : moins explicite qu'un bouton titré.
- Sur PC 1280 × 800, les tuiles machines passent sous la ligne de flottaison de la colonne centrale.
- La courbe du taux de victoire n'a que deux valeurs réelles (0,59 actuel, 0,62 meilleur) ; les points intermédiaires sont des données de démonstration.
