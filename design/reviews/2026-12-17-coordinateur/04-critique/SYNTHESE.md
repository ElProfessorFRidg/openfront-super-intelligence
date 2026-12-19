# Synthèse après critique à l'aveugle : ce qu'on prototype

Correspondance levée après le verdict : X = concept C, **Y = concept A (retenu, 74/100)**, Z = concept B (71/100). Baseline 33/100. Scores indicatifs, tests de tâches simulés sur captures.

## Décision
On prototype le concept A (accueil = verdict, action là où le problème est signalé), avec les greffes demandées par le critique.

| Sujet | Décision | Origine |
|---|---|---|
| Écran d'ouverture | Verdict en titre, « À traiter » plafonné à 3 + « N autres », 1 bouton principal par élément, puis « En cours », puis une ligne par machine | A, corrigé |
| Barre d'onglets iPhone | 5 entrées : Accueil, Tâches, Machines, Résultats, Plus | critique, architecture |
| Détail d'un objet | Un seul modèle par plateforme : feuille pleine hauteur sur iPhone, volet de droite sur PC ; onglets Résumé, Métriques, Journal, Configuration (tâche) et Résumé, Performances, Journal, Mises à jour (machine) ; adresse propre | greffe de B |
| PC | 3 volets : rail (avec le second niveau de Plus visible), liste qui reste en place, détail à droite ; colonnes alignées dans les listes | greffes de B et C |
| Objets liés | Expérience, « Bloque aussi 3 évals en file », raison d'attente de la file | greffe de B |
| Section Machines | Liste, « Ajouter un ordinateur » en tête, groupe « À mettre à jour », « Révoquées » en fin | greffe de C |
| Recherche | Visible sur iPhone, propose aussi des actions | greffe de C |
| Version à approuver | Comptée dans « à traiter » quand elle attend une décision, rangée en dernier, « Reporter » possible | critique, architecture |
| Écartés | Dépli sur place (C) et arbre machines → tâches en accueil (B) | critique |

## Corrections obligatoires dans le prototype
1. « À traiter » : 3 éléments au plus + « N autres » ; un seul bouton principal par ligne sur iPhone (Relancer, Voir la machine, Approuver), le reste dans « Autres actions ».
2. Écrans à dessiner en plus : liste Tâches (regroupements, favoris, création avec valeurs en grisé), ajout d'un ordinateur en 2 étapes, états (chargement, tout va bien, relance échouée, hors ligne, lecture seule, données anciennes), thème sombre.
3. Confirmation d'approbation d'une version : empreinte, date, signature, résultat de l'essai, conséquence.
4. Zone dangereuse en fin de fiche, boutons de 44 px ; chevron sur toute ligne qui s'ouvre.
5. Relance sur une autre machine : machines en pause ou incompatibles grisées avec leur raison, « Première machine disponible » conservée, aucune reprise implicite.
6. Vocabulaire de l'architecture mot pour mot ; noms des joueurs à la place de A et B ; difficultés en français ; intervalle de confiance sur les évaluations.
7. Une liste ne se réordonne pas pendant qu'un élément est ouvert.

## Ce que le concept retenu fait moins bien que l'existant (assumé)
- Les jauges processeur, mémoire et disque de chaque machine ne sont plus visibles d'un coup d'œil : elles sont dans la fiche machine (1 tap) et sur la liste Machines du PC.
- L'activité récente quitte l'accueil : elle est dans Plus › Journaux et dans le journal de chaque objet.
- Les pages d'atelier (Campagnes, Calcul, Suivi, Studio, Stratégie) passent à 2 clics sur PC au lieu de 1.
