# Direction 4 : État-major

**Intention.** Une affiche de poste de commandement : le verdict occupe un grand aplat mat (brique s'il y a à traiter, vert sapin quand tout tourne), en chiffres serif énormes.
La couleur porte des surfaces entières (verdict, entraînement vedette, groupe « À mettre à jour », choix de Créer), jamais de dégradé ni de lueur.
La progression est un territoire : une case par mise à jour (212 sur 300), conquis colonne par colonne, la case de front en ocre.

**Couleurs (clair).** Fond crème `#F2ECDF`, bloc `#FBF8F1`, encre `#1A1916` (14,93:1), texte secondaire `#5C564B` (6,18:1 ; 5,54:1 sur `#E8E0CF`).
Brique `#A93A1F` : crème `#FFF7EA` dessus 5,96:1, texte faible `#F6D9CB` 4,74:1, brique en texte sur crème 5,39:1. Champ sur aplat `#8B2E16` (7,90:1).
Vert sapin `#1D5B3B` : crème dessus 7,56:1, faible `#CDE3D3` 5,94:1. Ocre `#C8901E` : encre dessus 6,25:1 (jamais de texte ocre).
**Couleurs (sombre).** Fond encre `#131417`, bloc `#1D1F23`, texte `#F1E9DA` (15,27:1), secondaire `#A8A193` (6,43:1 sur bloc), brique en texte `#E0704F` (5,19:1), vert en texte `#74C295` (8,68:1), ocre `#D9A23A` (encre dessus 7,68:1). Les aplats brique et vert restent identiques ; le bouton principal s'inverse (crème, encre dessus 15,27:1). Rail PC : `#1A1916`, texte secondaire `#B5AD9C` (7,89:1).

**Typographie.** Chiffres : `ui-serif, "New York", Charter, Georgia` graisse 800, chiffres tabulaires (verdict 136 px, progression 72 à 92 px). Titres et texte : pile sans système (SF Pro sur iPhone, Segoe UI sur Windows ; Liberation Sans dans les captures Linux pour ne pas tomber sur Inter), titres 900 serrés (-0,03 em). Empreintes en monospace système.
**Formes.** Rayon des blocs 24 px, boutons 16 px, ronds 50 %. Espacement : marges 12 à 16 px, 10 px entre boutons, 26 px avant un titre de section. Icônes : un seul jeu SVG, grille 24, trait 2,6, extrémités carrées, angles vifs.

**Composants.**
- Bouton massif : 52 px (44 sur PC), ombre portée pleine de 4 px de la même matière, qui disparaît à l'appui (le bouton s'enfonce de 4 px). Secondaire : contour 2,5 px, même relief.
- Un élément à traiter : forme d'état + mot en encre, une méta, un bouton principal (Relancer, Voir la machine) + « Autres actions ».
- Glisser pour confirmer (version à approuver) : piste ocre, bouton rond encre ; un appui ouvre la même confirmation, rien n'est caché derrière le geste.
- Actions rapides rondes (56 px, libellé dessous) : Relancer ailleurs, Journal, Classer sur la tâche ; Suspendre, Annuler, Journal sur l'entraînement.
- Interrupteur de pause par machine (68 × 44 px, ocre quand en pause) ; pour une machine occupée il demande une confirmation.
- Onglets : contrôle segmenté en pilule, l'onglet actif est un bloc encre.
- Barre d'onglets : 5 destinations + « Créer » central (carré brique en relief) qui ouvre une feuille de 3 grands choix colorés. Sur PC, « Créer » en tête du rail (N).
- États : Échouée = triangle, Hors ligne = carré barré, À approuver = losange, Occupée/En cours = disque cerclé, Libre = cercle vide, En pause = cercle à deux barres, En file = trois traits. Toujours avec le mot.

**Ce que cette direction fait moins bien.**
- Le verdict coûte de la hauteur : le 3e élément à traiter passe sous la ligne de flottaison de l'iPhone (le 1er et le 2e, avec leurs boutons, sont visibles).
- Les ombres pleines et les aplats saturés fatiguent sur un usage long sur PC ; le style peut sembler « jouet » si on ajoute encore des couleurs.
- La serif d'affiche dépend des polices du système : rendu plus fade sous Linux (DejaVu Serif), Windows (Georgia) qu'avec New York sur iPhone.
- La courbe du taux de victoire est illustrative (seuls 0,59 et le meilleur 0,62 sont des données) ; le territoire devient illisible au-delà d'environ 600 mises à jour (il faudra agréger les cases).
- Le relief des boutons ajoute 4 px sous chaque contrôle et complique l'alignement dans les listes denses.

Écrans : `index.html?ecran=accueil|creer|tache|machines|pc&theme=clair|sombre` (et `&etat=ok`). Captures : `node capture.js` → `shots/`.
