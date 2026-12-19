# Direction 6 : Pleine couleur

**Intention.** La couleur dit ce qu'est un objet avant qu'on lise un mot : corail pour ce qui est à traiter, bleu électrique pour ce qui tourne, menthe pour les machines, soleil pour créer, lilas pour les résultats.
Chaque type est un aplat mat de 24 px de rayon, posé sur un fond chaud, jamais imbriqué, lu de haut en bas en une seule colonne.
Gros chiffres ronds (3, 71 %, 18:47, 3/3), contrôles noirs ou blancs posés sur la couleur, icônes au trait épais, aucune illustration.

## Jetons (contrastes calculés, WCAG)
| Rôle | Valeur | Texte dessus | Rapport |
|---|---|---|---|
| À traiter | corail `#FF6A4D` (foncé `#C8432A`) | encre `#15172B` | 6,24:1 |
| En cours | bleu `#2E4BF0` (foncé `#1D2C99`) | blanc / `#DCE2FF` | 6,21 / 4,84:1 |
| Machines | menthe `#7DDBAE` (foncé `#2E8F66`) | encre | 10,61:1 |
| Créer | soleil `#FFC93C` (foncé `#B78A00`) | encre | 11,50:1 |
| Résultats | lilas `#C9B8FF` (foncé `#6B55C8`) | encre | 9,91:1 |
| Fond clair | crème `#F5EFE3`, champ `#FFFDF8` | encre / gris `#5E6072` | 15,42 / 5,41:1 (6,09 sur champ) |
| Fond sombre | encre bleu-noir `#0D1020`, surface `#1A1E33` | crème / `#A4A8C2` | 16,49 / 8,06:1 (7,01 sur surface) |
| Dock et rail | encre en clair, crème en sombre (le dock s'inverse) | `#B8BBD0` sur encre | 9,30:1 |
| Bouton voile sur bleu | blanc 16 % sur bleu = `#4F68F2` | blanc | 4,57:1 |

Les aplats sont les mêmes en clair et en sombre (identité) ; seuls fond, dock, rail et texte neutre basculent.
**Typo** : titres `ui-rounded` (SF Pro Rounded sur iPhone), 800 à 900, chiffres vedettes 64 à 96 px en chiffres tabulaires ; texte pile système 15 à 17 px ; empreintes en `ui-monospace`. Les captures Linux retombent sur Liberation Sans (pas de police arrondie dans le conteneur).
**Rayons** : blocs 24, feuilles 28, champs et boutons en pilule, pictogrammes ronds. **Espacements** : pas de 4 (8, 12, 16, 20, 24) ; marge d'écran 16, intérieur de bloc 20, 12 entre blocs ; colonne de texte décalée de 58 px pour s'aligner après le pictogramme.

## Composants
- **État** : rond d'encre 44 px (56 en tête de fiche) avec pictogramme au trait 3 px dans la teinte du bloc, plus le mot d'état en gras (Échouée, Hors ligne, En pause, Occupée, Libre). Jamais la couleur seule.
- **Bouton principal** : pilule noire pleine 48 px avec relief inférieur, qui s'enfonce à l'appui (échelle 0,96, ombre inversée) ; un seul par élément. « Autres actions » : rond voile 48 px avec « … », libellé accessible.
- **Créer** : rond soleil 58 px au centre du dock flottant, ouvre une feuille courte (tâche bleu, évaluation lilas, ordinateur menthe) ; « + » tourne en « × ». Sur PC, pilule soleil en tête du rail.
- **Vedette en cours** : anneau 120 px (trait 14) avec 71 %, heure de fin en 38 px ; sur PC, 71 % en 96 px, barre épaisse et pilule blanche « Suspendre ».
- **Dock** : pilule flottante 72 px, 5 destinations + Créer, onglet actif en pastille claire, badge corail « 3 ».
- **Interrupteur** 64 × 36 sur toute la largeur de la ligne « Accepte des tâches » ; désactivé à 40 % pour une machine hors ligne.
- **Contrôle segmenté** en pilule : onglet actif plein (noir en clair, crème en sombre).
- **Mouvement** : `transform` et couleur, 120 à 200 ms ; coupé sous `prefers-reduced-motion`.

## Ce que cette direction fait moins bien
- Densité : l'accueil iPhone fait 2,1 écrans ; les machines demandent un défilement, et la 3e ligne à traiter passe sous le dock à l'ouverture.
- Une couleur par type vaut une légende implicite : un nouveau type d'objet oblige à rouvrir la palette, et le corail plein peut fatiguer si la liste à traiter grandit.
- Les blocs vifs laissent peu de place à une seconde hiérarchie : l'élément choisi sur PC n'a qu'un contour d'encre pour se distinguer.
- La courbe du taux de victoire utilise des points intermédiaires illustratifs (seuls 0,59, 0,62 et 212/300 viennent du contenu).
