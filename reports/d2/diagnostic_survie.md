# D2 — diagnostic de survie d'it4 (descriptif, 19/12)

Source : bruts D2 (`benchmarks/d2_it4_n1080.json`, `benchmarks/d2_v5_n1080.json`), script `ops/d2/diag_survie.py`, sortie `reports/d2/diagnostic_survie.txt`. Analyse **descriptive** après verdict : aucun test, aucune conclusion causale.

| mesure (1 080 parties par bras) | it4 | v5 |
|---|---|---|
| morts | 406 | 158 |
| morts en ≤ 150 décisions / ≤ 400 | 33 / 101 | 2 / 27 |
| territoire max observé, médiane (toutes parties) | 331 k tuiles | 505 k tuiles |
| villes construites par partie, médiane | 68 | 184 |
| attaques de joueurs par partie, moyenne | 151 | 206 |
| améliorations par partie, moyenne | 14 | 44 |

350 paires « v5 survit, it4 meurt » :
- la masse du lieu d'apparition est la même (médiane 0,493 contre 0,493), mais le lieu exact diffère presque toujours (5/350 identiques) ;
- it4 meurt **petit** : médiane de son territoire max 53 k tuiles, contre 340 k tuiles finales pour v5 sur les mêmes graines ;
- 316/350 morts ont des attaques reçues dans les 14 dernières décisions tracées ;
- juste avant la mort, it4 garde **beaucoup d'or non dépensé** (médiane 106 k) et 79 % de ses troupes max.

Hypothèse de mécanisme (à tester, pas démontrée) : it4 **sous-investit** (2,7 fois moins de villes, 3 fois moins d'améliorations, or thésaurisé), s'étend moins, reste petit et se fait éliminer quand il est attaqué. La différence porte sur l'économie et l'expansion plus que sur le choix d'apparition.

Corrélation trompeuse écartée : les parties où it4 rompt une alliance survivent plus (94 % contre 40 %), mais seules les parties longues ont l'occasion de rompre : c'est un biais de durée, pas un effet (E6 l'avait mesuré sans effet).

Conséquence pour la suite (CHALLENGES 19/12, proposition 2 précisée) : DAgger it5 avec sur-échantillonnage des états où l'élève a de l'or non dépensé et peu de villes par rapport au professeur ; critère pré-enregistré inchangé (survie non pire, victoires ≥ v5 − 5 pts, bloc neuf).
