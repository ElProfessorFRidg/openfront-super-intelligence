# Direction 8 : Interface de jeu

**Intention.** La console d'un jeu de stratégie bien fini : des boutons qu'on a envie d'enfoncer, des panneaux nets à liseré, quatre couleurs de factions (bleu roi, rouge, or, vert) qui portent des surfaces entières.
Le verdict est un bandeau d'état de mission, l'entraînement une campagne avec un objectif « 212/300 » et une barre segmentée, les machines des unités avec une pastille de forme propre à chaque état.
Le texte reste celui d'un outil : français normal, aucune « quête », aucun « niveau », densité d'outil.

**Jetons de couleur** (contrastes calculés, WCAG)
- Factions, communes aux deux thèmes (face / tranche) : bleu `#2648B8`/`#172E7A` (blanc 7,77:1) · rouge `#C3262E`/`#861A1F` (blanc 5,77:1, `#FFE4E2` 4,80:1) · or `#E2A21B`/`#9C6B05` (texte `#231800` 7,83:1) · vert `#23804A`/`#145530` (blanc 4,93:1).
- HUD (barre d'onglets, rail, onglets segmentés), ardoise dans les deux thèmes : `#1A2230` (clair) / `#0F141B` (sombre), texte `#FFFFFF` 15,96:1, secondaire `#C9D1DC` 10,37:1 / 12,0:1.
- Clair, parchemin : fond `#ECE3CF`, panneau `#FAF6EC`, liseré `#CDBF9F` ; encre `#1F1A12` 16,02:1, secondaire `#5E5341` 6,98:1 (5,90:1 sur le fond) ; états rouge `#A81F26` 6,74 · bleu `#2648B8` 7,20 · vert `#1D6B3E` 6,03 · or `#7D5600` 6,07.
- Sombre, ardoise : fond `#161B22`, panneau `#212833`, liseré `#3B4657` ; encre `#EEF1F5` 13,09:1, secondaire `#A3AEBD` 6,60:1 ; états rouge `#FF8A86` 6,52 · bleu `#8EADFF` 6,76 · vert `#6FD39A` 8,09 · or `#F2C14E` 8,84.
- Sur l'aplat bleu de la campagne : secondaire `#DCE4FF` 6,14:1.

**Typographie.** Titres et chiffres : `ui-rounded` (SF Pro Rounded sur iPhone), graisse 800 à 900, interlettrage serré ; corps : pile système ; codes et causes : `ui-monospace`. Chiffres tabulaires sur les scores et les jauges. Échelle : 44 (score), 30 à 40 (verdict), 26 (titre d'objet), 22, 18, 16, 15 (corps), 13,5 (secondaire), 11,5 (barre d'onglets).

**Formes et espacements.** Rayon 8 px pour les boutons, 4 px pour les panneaux, ronds pour les jetons ; bandeaux de mission et campagne en panneaux à angles chanfreinés de 14 px. Relief : tranche de 4 px plus sombre sous la face (deux aplats, aucun dégradé, aucune lueur) qui s'écrase à l'appui (`translateY(4px)`, 80 ms, coupé si `prefers-reduced-motion`). Espacements : marges latérales 16, écarts 8 à 12 entre panneaux, 22 entre sections.

**Règles des composants**
- Bouton principal : face de faction + tranche, 48 à 56 px de haut, un seul par élément. « Autres actions » : bouton carré neutre à liseré, 52 px.
- Jetons ronds de 48 px en relief, libellé dessous, pour les actions rapides (Suspendre, Journal, Relancer ailleurs, Classer).
- Pastilles d'unité, toujours suivies du mot : hexagone plein = Occupée / En cours, cercle plein = Libre, carré à deux barres = En pause, losange creux barré = Hors ligne, octogone à croix = Échouée, écusson coché = À approuver, cadran creux = En file, triangle = À mettre à jour.
- Élément à traiter : panneau à liseré avec bande de faction de 6 px à gauche ; la cause technique en encart monospace.
- Progression : 30 segments de 10 mises à jour (or sur bleu nuit), score « 212/300 » en gros, pourcentage en plaque or, heure de fin à droite.
- Interrupteur à levier (58 × 32, cible 44) pour la pause par machine ; passé « on », le rail devient or.
- Barre d'onglets façon barre d'actions : 5 destinations + « Créer » central en jeton or de 62 px qui dépasse de la barre ; onglet actif = plaque plus claire + soulignement or + gras (pas la couleur seule).
- Onglets d'un objet : contrôle segmenté sur ardoise, l'onglet actif est une plaque en relief.

**Ce que cette direction fait moins bien**
- Le relief et les plaques prennent de la hauteur : l'accueil iPhone montre le premier élément à traiter, la moitié du deuxième, pas le troisième.
- L'ardoise du HUD reste sombre en thème clair : contraste fort mais une interface moins « claire » qu'attendu.
- Les quatre couleurs de factions sont aussi les couleurs d'état : il faut tenir la discipline (bleu = action principale et activité, rouge = problème) sinon tout crie.
- Le parchemin peut paraître daté sur un écran mal calibré ; le gris-bleu pâle serait l'alternative.
- Sur PC, les entrées du rail font 34 à 40 px (densité souris), sous les 44 px du mobile.
- La courbe du taux de victoire utilise des points intermédiaires synthétiques (seuls 0,59 et le meilleur 0,62 sont dans le contenu).
