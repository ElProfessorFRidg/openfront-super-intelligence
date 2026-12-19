# Direction 2 : Salle de contrôle
Intention : un instrument de bord, pensé d'abord en sombre. Le noir charbon porte des plaques orange signal (verdict, touches d'action, Créer) et des plaques d'état pleines comme un tableau des départs.
Les chiffres sont en monospace aligné, les étiquettes en petites capitales discrètes, les contrôles ont une course physique (touches à arête, interrupteurs, glisser pour confirmer, jauges à graduations).
Aucun halo : couleurs franches et mates, filets fins, coins de 2 à 4 px. Le clair est un vrai tableau sur papier gris, avec le même dock et le même rail charbon.

## Jetons (contrastes calculés, WCAG)
| Rôle | Sombre | Clair |
|---|---|---|
| Fond / panneau / champ | #121212 / #1a1a1a / #232323 | #e4e3df / #efeeea / #f8f7f4 |
| Texte / secondaire / étiquette | #eceae4 15,6 / #b4b1aa 8,8 / #8f8c86 5,6 (5,2 sur panneau) | #161616 14,1 / #45443f 7,6 / #5c5b56 5,3 |
| Accent en texte | #f28c28 7,6 | #9a4300 5,2 (5,7 sur panneau) |
| Plaque orange (constante) | #f28c28, encre #141414 7,5, arête #b05d12 | idem |
| Plaques d'état (encre) | rouge #ee6a5e 6,0 · vert #5dba6a 7,6 · ambre #d9b33f 9,2, encre #141414 | rouge #b3261e 6,5 · vert #1e7036 6,1 · ambre #7d5e00 6,1, encre blanche |
| Dock et rail (constants) | #191919, texte #b0ada6 7,9, onglet actif #f5a04f 7,4 sur #242424 | idem |

Typographie : pile système (SF Pro sur iPhone) pour le texte, `ui-monospace` (SF Mono) pour chiffres, heures, empreintes et messages du moteur. Corps 16 px, titres 18 / 26 / 32-36 px en 700-800, étiquettes 11-12 px capitales +0,08 em.
Rayons : 2 px (plaques, segments), 3 px (touches), 4 px (champs, feuilles, verdict). Espacements : pas de 4 px (4, 8, 12, 16, 24). Cibles ≥ 44 px partout sur iPhone (vérifié par script), 52 px pour les actions de pied de feuille.

## Règles des composants
- Voyant : forme pleine + mot en capitales (carré = Échouée / Hors ligne, triangle = À approuver, rond plein = En cours / Occupée, anneau = Libre, deux barres = En pause, anneau fin = En file). Monté sur plaque dans les listes, nu dans le texte.
- Touche : arête inférieure de 3 px qui s'écrase de 2 px à l'appui (`transform`), une seule touche orange par élément ; désactivée = contour pointillé sans arête.
- Glisser pour confirmer : réservé aux actions sensibles (Approuver une version). La poignée se touche aussi : elle ouvre la confirmation (équivalent visible, rôle `slider` au clavier).
- Interrupteur à bascule : pause d'une machine, glyphe pause sur la piste, piste orange quand la pause est active.
- Jauge annulaire à 40 graduations (270°) pour la progression vedette ; barres segmentées pour tout le reste ; courbe en trait clair sur quadrillage fin, point courant orange, meilleur en pointillé.
- Onglets de fiche : contrôle segmenté encastré, l'onglet actif est une touche relevée soulignée d'orange.
- Dock iPhone flottant charbon : Accueil (badge 3), Tâches, touche Créer orange au centre (devient × et reste enfoncée quand la feuille est ouverte), Machines, Résultats, Plus.
- PC : rail charbon avec « Créer » en tête et le second niveau de Plus déplié, liste au centre, détail sur panneau à droite ; ligne ouverte = fond orange pâle + filet orange.
- Mouvement : 120 ms en `transform` / `opacity`, coupé par `prefers-reduced-motion`.

## Ce que cette direction fait moins bien
- Beaucoup d'orange : verdict + touches principales se disputent l'œil quand trois éléments sont à traiter (la plaque verdict est la plus forte).
- Le monospace prend de la largeur : messages du moteur sur 2 lignes, heures larges hors SF Mono (captures faites avec Liberation Mono).
- Les « Autres actions » en texte prennent 40 % de la ligne sur iPhone.
- La touche Créer n'est pas exactement au centre géométrique (6 emplacements, 2 à gauche, 3 à droite).
- Le glisser pour confirmer est un geste de plus qu'un bouton ; il ralentit volontairement l'approbation.
- Le dock et le rail restent charbon en thème clair : cohérent comme instrument, mais moins « clair » pour qui veut une page entièrement lumineuse.
