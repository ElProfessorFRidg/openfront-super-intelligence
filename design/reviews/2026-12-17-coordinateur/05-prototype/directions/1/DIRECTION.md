# Direction 1 : Encre et couleur

Intention : la rigueur d'un quotidien bien composé (serif pour les chiffres et les titres, filets épais pour ouvrir une rubrique, filets fins entre les lignes) posée sur une couleur assumée, vert sapin et lin.
Le safran est l'unique accent franc : le « + » Créer, l'anneau de progression, le bouton principal en sombre. La couleur porte des surfaces entières (rail PC, dock, bloc vedette), pas seulement des pastilles.
Les chiffres qui décident sont grands et en serif (« 3 à traiter », « 71 % », « 18:47 », « 0,59 ») ; tout le reste est petit, en sans, et aligné à gauche.

## Jetons (contraste WCAG calculé, texte ≥ 4,5:1)
| rôle | clair | sombre |
|---|---|---|
| fond | lin `#ece5d3` | sapin `#0f2620` |
| surface relevée / creusée | `#f4efe2` / `#e1d9c3` | `#153228` / `#1b3b30` |
| encre / 2 / 3 | `#18231d` 12,9 · `#46504a` 6,7 · `#555c55` 5,0 (4,5 sur creusé) | `#f1ead8` 13,3 · `#c3c7b5` 9,2 · `#a1aa99` 6,6 |
| marque (bouton principal, vedette, rail, dock) | sapin `#15402f`, texte `#f3ecda` 9,9 | safran `#f0ad3e`, texte `#10261f` 8,2 |
| safran (« + », anneau) | `#f0ad3e`, texte `#10261f` 8,2 ; safran sur sapin 6,0 | idem, 8,2 sur fond |
| En cours / Réussie / Attention / Échec | `#1d4f99` 6,4 · `#1f6b3a` 5,2 · `#8a5200` 5,1 · `#b02a1c` 5,2 | `#9cc0ff` 8,6 · `#7fd69c` 9,1 · `#f0c068` 9,4 · `#ff9a8a` 7,8 |
| badge, pastille Échouée | blanc sur `#c4372a` 5,4 ; `#b02a1c` sur teinte 8 % 4,7 | |
| contour de champ, interrupteur éteint | `#7d7766` 3,6 (objet non textuel) | `#6f8a7d` 4,3 |
Filets : `#cfc5ad` / `#2a4a3e` (décoratifs). Filet de rubrique : 2 px d'encre.

Typographie : serif système (New York sur iPhone, Charter sur Mac ; Caladea sur la capture Linux) pour verdict 84/38, titres de page 36, chiffres vedette 24 à 72, graisse 700, approche −0,02 em. Sans système pour le reste (SF Pro sur iPhone ; Liberation Sans sur les captures, car Chromium Linux remplace les noms système par Inter) : 17/600 nom d'objet, 15–16 corps, 13 méta. Chiffres tabulaires partout. Mono uniquement pour l'erreur brute et l'empreinte de version.
Rayons : pilule pour tout bouton et champ, 12 px (bloc de code), 16 px (case machine), 22 px (vedette, feuille). Espacements : 4, 8, 10, 14, 16, 20, 28. Ombres : feuille, dock et bouton enfoncé uniquement.

## Composants
- Verdict : grand chiffre serif rouge d'état + « à traiter », date et « En direct » (disque plein + mot) au-dessus, filet épais en dessous.
- À traiter : numéro serif 1, 2, 3 ; pictogramme + mot d'état ; un bouton pilule plein (Relancer, Voir la machine) + bouton rond « Autres actions ». La version se valide par « Glisser pour approuver » ; un toucher ouvre la confirmation (même effet, jamais seulement le geste).
- Bouton : pilule 44 px (34–38 sur PC), relief interne en bas ; appuyé = plus sombre, descend de 1 px, ombre interne ; désactivé = 45 %.
- Vedette : bloc sapin, anneau safran 71 % avec 212/300 au centre, fin estimée et taux de victoire en serif, courbe miniature, « 3 en file » avec sa raison.
- Actions rapides (feuille de tâche) : 4 ronds de 58 px avec libellé dessous ; seul le principal est plein.
- Interrupteur « Active » par machine (pictogramme pause quand il est éteint) ; grisé si la machine est hors ligne.
- Dock flottant sapin, 5 destinations + « + » central safran qui ouvre la feuille Créer et devient « × ».
- Segments en pilule pour Résumé / Métriques / Journal / Configuration.
- États : triangle plein (Échouée), cercle barré (Hors ligne), cercle + deux barres (En pause), cercle + disque (En cours, Occupée), cercle vide (Libre), demi-disque (En essai), cercle pointillé (En file).

## Ce que cette direction fait moins bien
- Le vert sapin très présent peut fatiguer et fait entrer en concurrence la vedette et le bouton principal (même couleur en clair) ; en sombre, tous les boutons principaux safran se ressemblent.
- Plus de matière que les autres directions : 4 familles de couleur d'état + safran + sapin ; la rigueur repose sur la discipline des filets et des tailles.
- Sur PC, la colonne centrale est pleine à 800 px de haut : une 5e machine ou un 4e élément à traiter fera défiler.
- Le rendu final dépend de New York / SF : les captures Linux (Caladea, Liberation Sans) en donnent une idée approchée.
