# Direction 7 : néo-brutaliste

Intention : une console qui a l'air d'une affiche sérigraphiée, pas d'un tableau de bord. Contours noirs épais, aplats francs, ombres dures sans flou.
Ce qui se clique porte une ombre et s'enfonce à l'appui ; ce qui se lit n'en a pas. On sait sans réfléchir où toucher.
Trois couleurs, chacune avec un rôle : jaune = action à faire, cobalt = travail en cours, corail = problème. Le reste est encre et crème.

## Jetons
| Rôle | Clair | Sombre | Contraste texte |
|---|---|---|---|
| Fond | crème `#FFF1D6` | `#151412` | encre 16,50:1 / 15,42:1 |
| Papier (blocs) | `#FFFAEE` | `#201E1B` | encre 17,69:1 / 13,93:1 |
| Encre, contours, ombres | `#141414` | `#F4EAD6` | |
| Texte secondaire | `#5B5142` | `#B5AA96` | 6,96 sur fond, 7,47 sur papier / 8,03 et 7,25 |
| Jaune (actions) | `#FFD02E` + encre | `#E2B422` + `#151412` | 12,56 / 9,46 |
| Cobalt (en cours) | `#1F47E0` + blanc | `#2A4BD0` + blanc | 6,92 / 6,96 |
| Corail (problème) | `#FF7A5C` + encre | `#E5654A` + `#151412` | 7,19 / 5,52 |

Typographie : pile système (`-apple-system` sur iPhone, DejaVu Sans sur Linux), graisses 800 à 900, titres serrés (-0,035 em), chiffres tabulaires ; monospace système pour les empreintes, la cause d'échec et le matériel. Verdict 40 px, titre de bloc 19 à 22 px, corps 16 px, tampons 13 px.
Rayons : 2 px (tampons, interrupteurs, pastilles), 4 px (blocs, boutons), 6 px (haut des feuilles). Contours : 2 px (filets, tampons), 2,5 px (blocs, boutons), 3 px (bloc vedette, barre d'onglets). Ombres : 3, 4, 5 ou 6 px décalées en bas à droite, couleur de l'encre (crème en sombre).
Espacements : pas de 4 px ; marges d'écran 18 px, 14 px entre blocs, 30 px entre sections ; titres de section = mot + filet de 3 px.

## Composants
- Bouton : bord 2,5 px + ombre dure ; à l'appui il glisse de la longueur de l'ombre et l'ombre disparaît (80 ms, `transform` seulement). Désactivé : contour en tirets, sans ombre, texte gris. Hauteur 50 px (58 px pour l'action principale d'une feuille).
- Tampon d'état : rectangle à bord 2 px, icône + mot. Échouée = croix sur corail ; Hors ligne = cercle barré en négatif ; En pause = barres et contour en tirets ; Occupée = triangle sur cobalt ; Libre = coche ; En file = horloge ; À approuver = écusson coché sur jaune. La forme suffit sans la couleur.
- À traiter : bloc à bande d'état de 10 px à gauche, un bouton principal jaune + bouton carré « Autres actions » ; le bloc lui-même n'a pas d'ombre (pas cliquable).
- En cours : bloc vedette cobalt, pourcentage géant, barre en 20 blocs (30 sur PC) dont le bloc entamé est rempli en partie, heure de fin et taux de victoire en pied.
- Interrupteur carré par machine (piste jaune pleine = active, piste en tirets = en pause), absent pour une machine hors ligne. Mettre en pause une machine occupée devra passer par un glisser pour confirmer (non dessiné).
- Barre d'onglets : bandeau de 6 cases séparées par des filets ; case active en négatif ; « Créer » central est un carré jaune surélevé qui s'enfonce et pivote en croix quand la feuille Créer est ouverte. Badge corail carré sur Accueil.
- PC : rail papier avec le second niveau de Plus sous un filet, élément actif en négatif ; élément ouvert au centre = ombre retirée + liseré jaune ; détail à droite avec pied d'actions fixe (Suspendre jaune, Annuler corail).
- Courbe : trait cobalt 3,5 px, repères carrés (meilleur en jaune, actuel en cobalt), zone restante jusqu'à 300 en tirets. La forme de la courbe est illustrative : seules 0,59, 0,62 et 212/300 viennent de CONTENU.md.

## Ce que cette direction fait moins bien
- Densité : bords épais et grosses graisses coûtent de la place ; sur iPhone seul le premier élément à traiter et la moitié du deuxième tiennent sans défiler, et la colonne centrale du PC ne montre que le haut du bloc vedette.
- Fatigue : trois blocs jaunes à la suite crient tous pareil ; à surveiller si « À traiter » dépasse 3.
- La police large (DejaVu) rend « Configuration », « Stockage et publication » ou les libellés d'onglets justes en largeur ; sur iPhone, SF Pro est plus étroite et respire mieux.
- Ton peu sérieux pour certains : l'insolence graphique peut sembler moins « pro » qu'une direction sobre.
